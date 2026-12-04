"""Loopback-only fixtures for repeatable companion integration tests."""
import asyncio
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shlex
import sys
import tempfile
from threading import Event, Thread
import unittest
from unittest.mock import patch
from urllib.parse import unquote

import live_panel
from accessory_catalog import Catalog
from paced_host import BRIGHTNESS, SET


TARGET = 'a' * 64
MANIFEST = {'Actions': [
    {'UUID': SET, 'Controllers': ['Keypad'], 'States': [{}]},
    {'UUID': BRIGHTNESS, 'Controllers': ['Encoder'], 'States': [{}]},
]}


def panel_fixture(*, managed=False):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest = root / 'openhomeb-2.0.2/source/assets/manifest.json'
        manifest.parent.mkdir(parents=True)
        manifest.write_text(json.dumps(MANIFEST))
        with patch.object(live_panel, 'ROOT', root / 'runtime'):
            return live_panel.LivePanel(managed=managed)


async def until(predicate, seconds=5):
    async with asyncio.timeout(seconds):
        while not predicate():
            await asyncio.sleep(.02)


class FixtureHandler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def _json(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass  # The child can be stopped before reading an intentionally delayed reply.

    def do_POST(self):
        if self.path == '/api/auth/noauth':
            self._json(200, {'access_token': 'fixture-token', 'expires_in': 300})
        else:
            self._json(404, {})

    def service(self):
        identity = unquote(self.path.removeprefix('/api/accessories/'))
        return next((item for item in self.server.services if item['uniqueId'] == identity), None)

    def do_GET(self):
        if self.server.mode == 'offline':
            self._json(503, {})
        elif self.path == '/api/accessories':
            self._json(200, self.server.services)
        elif (item := self.service()) is None:
            self._json(404, {})
        elif self.server.mode == 'malformed':
            self._json(200, {})
        else:
            self._json(200, item)

    def do_PUT(self):
        if self.server.mode == 'rejectwrite':
            self.server.rejected_attempts += 1
            self._json(503, {})
            return
        item = self.service()
        if item is None:
            self._json(404, {})
            return
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        cell = next(c for c in item['serviceCharacteristics'] if c['type'] == body['characteristicType'])
        cell['value'] = body['value']
        self.server.puts += 1
        if self.server.mode == 'applied-no-reply':
            self.server.release.wait(timeout=5)
        self._json(200, item)


class CompanionCase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        binary = root / 'openhomeb'
        fixture = Path(__file__).with_name('test_fixture_plugin.py').resolve()
        binary.write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(str(fixture))} "$@"\n')
        binary.chmod(0o700)
        receipt = root / 'verification/build-receipt.json'
        receipt.parent.mkdir()
        receipt.write_text(json.dumps({'binary_sha256': sha256(binary.read_bytes()).hexdigest()}))

        server = ThreadingHTTPServer(('127.0.0.1', 0), FixtureHandler)
        self.server = server
        server.mode = 'normal'
        server.puts = server.rejected_attempts = 0
        server.release = Event()
        server.services = [{
            'uniqueId': TARGET, 'type': 'Lightbulb', 'serviceName': 'Fixture light',
            'serviceCharacteristics': [
                {'type': 'On', 'value': True, 'format': 'bool', 'perms': ['pr', 'pw']},
                {'type': 'Brightness', 'value': 40, 'format': 'int', 'perms': ['pr', 'pw'],
                 'minValue': 0, 'maxValue': 100, 'minStep': 1},
            ],
        }]
        thread = Thread(target=server.serve_forever, kwargs={'poll_interval': .05}, daemon=True)
        thread.start()

        def stop_server():
            server.release.set()
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

        self.addCleanup(stop_server)
        self.enterContext(patch.multiple('adjustment_host', BUILD=root, BINARY=binary))
        self.enterContext(patch.multiple(live_panel, BINARY=binary, TARGET=TARGET,
                                        BASE=f'http://127.0.0.1:{server.server_port}'))
        self.read_failed = False
        original = Catalog.one

        def read(catalog, identity):
            if self.read_failed:
                raise OSError('fixture unavailable')
            return original(catalog, identity)

        self.enterContext(patch.object(Catalog, 'one', read))
        self.addAsyncCleanup(self.close_panel)
        await self.open_panel()

    async def open_panel(self):
        self.panel = panel_fixture()
        await self.panel.start()
        await until(lambda: self.panel.snapshot()['ready'])

    async def close_panel(self):
        self.server.release.set()
        await self.panel.close()

    async def command(self, name):
        self.assertTrue((await self.panel.command({'command': name}))['ok'])
        await until(lambda: not self.panel.busy)
