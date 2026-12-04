#!/usr/bin/env python3
"""Source-only GTK/Wayland volume slider with an opt-in audio output."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time


class VolumePreview:
    def __init__(self):
        self.generation = 0
        self.active = None
        self.pending = None
        self.volume = 50

    def resume(self):
        self.revoke()
        self.active = self.generation
        return self.active

    def revoke(self):
        self.generation += 1
        self.active = None
        self.pending = None

    def request(self, generation, volume):
        if self.active is not None and generation == self.active:
            self.pending = min(100, max(0, volume))

    def apply(self, generation, write=None):
        if self.active is None or generation != self.active or self.pending is None:
            return False
        volume = self.pending
        self.pending = None
        self.volume = volume if write is None else write(volume)
        return True


def pulse_command(socket, *args):
    from audio_targets import command
    return command(f'--server=unix:{socket}', *args)


def output_nodes(socket):
    return json.loads(pulse_command(socket, '--format=json', 'list', 'sinks'))


def sample_clock():
    return time.clock_gettime(time.CLOCK_BOOTTIME), time.monotonic()


def fresh_sample(sample, now):
    # BOOTTIME counts time spent suspended; MONOTONIC does not.
    elapsed = now[0] - sample[0]
    awake = now[1] - sample[1]
    return 0 <= elapsed <= .5 and elapsed - awake <= .005


class FreshInputRequired(Exception):
    pass


class Lifecycle:
    SCREEN_SAVER = 'org.gnome.ScreenSaver'
    SCREEN_PATH = '/org/gnome/ScreenSaver'
    LOGIN = 'org.freedesktop.login1'
    LOGIN_PATH = '/org/freedesktop/login1'
    MANAGER = LOGIN + '.Manager'

    def __init__(self, Gio, GLib, revoke):
        self.Gio, self.GLib, self.revoke = Gio, GLib, revoke
        self.session = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.system = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        self.locked = self.sleeping = False
        self.subscriptions = [
            (self.session, self.session.signal_subscribe(
                self.SCREEN_SAVER, self.SCREEN_SAVER, 'ActiveChanged', self.SCREEN_PATH,
                None, Gio.DBusSignalFlags.NONE, self.changed)),
            (self.system, self.system.signal_subscribe(
                self.LOGIN, self.MANAGER, 'PrepareForSleep', self.LOGIN_PATH,
                None, Gio.DBusSignalFlags.NONE, self.changed)),
        ]

    def changed(self, _bus, _sender, _path, interface, _signal, parameters):
        active, = parameters.unpack()
        if interface == self.SCREEN_SAVER:
            self.locked = active
        else:
            self.sleeping = active
        # Both edges invalidate the previous drag, including a short cycle.
        self.revoke()

    def permits(self):
        if self.locked or self.sleeping:
            return False
        flags = self.Gio.DBusCallFlags.NO_AUTO_START
        try:
            locked, = self.session.call_sync(
                self.SCREEN_SAVER, self.SCREEN_PATH, self.SCREEN_SAVER, 'GetActive',
                None, self.GLib.VariantType.new('(b)'), flags, 200, None,
            ).unpack()
            if locked is not False:
                return False
            sleeping, = self.system.call_sync(
                self.LOGIN, self.LOGIN_PATH, 'org.freedesktop.DBus.Properties', 'Get',
                self.GLib.Variant('(ss)', (self.MANAGER, 'PreparingForSleep')),
                self.GLib.VariantType.new('(v)'), flags, 200, None,
            ).unpack()
            return sleeping is False
        except self.GLib.Error:
            return False

    def close(self):
        for bus, subscription in self.subscriptions:
            bus.signal_unsubscribe(subscription)


class AudioOutput:
    """Pin one local sink and its audio server for this prototype session."""
    def __init__(self, socket, target):
        from audio_targets import validate
        validate(target)
        if not target.startswith('output:'):
            raise ValueError('Choose an explicit output from --list-outputs.')
        self.socket = socket
        self.target = target.removeprefix('output:')
        self.server = self.server_identity()
        node = self.find()
        self.pin = self.identity(node)
        self.channels = self.levels(node)

    @staticmethod
    def identity(node):
        from shared_audio_native import identity
        return identity(node)

    def server_identity(self):
        info = self.socket.stat()
        return info.st_dev, info.st_ino

    def find(self):
        matches = [node for node in output_nodes(self.socket) if node['name'] == self.target]
        if len(matches) != 1 or self.server_identity() != self.server:
            raise ValueError('Audio output is unavailable.')
        return matches[0]

    def current(self):
        node = self.find()
        if self.identity(node) != self.pin:
            raise ValueError('Audio output changed.')
        return node

    @staticmethod
    def levels(node):
        volume = node.get('volume', {})
        channels = node.get('channel_map', '').split(',')
        if not volume or len(channels) != len(volume) or set(channels) != set(volume):
            raise ValueError('Audio output volume is unavailable.')
        levels = {channel: volume[channel]['value'] for channel in channels}
        if any(type(level) is not int or not 0 <= level <= 65536 for level in levels.values()):
            raise ValueError('The current output level is outside the preview range.')
        return levels

    @property
    def label(self):
        description = self.current().get('description')
        return description if description not in (None, '', '(null)') else self.target

    def read(self):
        levels = self.levels(self.current())
        # Keep the balance reference through a drag to zero and back.
        if max(levels.values()):
            self.channels = levels
        return round(max(levels.values()) * 100 / 65536)

    def write(self, percent, permit=lambda: True):
        if type(percent) is not int or not 0 <= percent <= 100:
            raise ValueError('Invalid volume.')
        if not permit():
            raise FreshInputRequired
        current = self.levels(self.current())
        if list(current) != list(self.channels):
            raise ValueError('Audio output channels changed.')
        if not permit():
            raise FreshInputRequired
        self.current()
        if round(max(current.values()) * 100 / 65536) != percent:
            peak = max(self.channels.values())
            value = round(percent * 65536 / 100)
            levels = [round(value * level / peak) if peak else value for level in self.channels.values()]
            pulse_command(self.socket, 'set-sink-volume', str(self.pin[0]), *(str(level) for level in levels))
        observed = round(max(self.levels(self.current()).values()) * 100 / 65536)
        if observed != percent:
            raise ValueError('Audio output did not confirm the requested level.')
        return observed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--list-outputs', action='store_true', help='List local outputs and exit')
    mode.add_argument('--output', metavar='output:NAME', help='Bind one local audio output for this run')
    args = parser.parse_args(argv)
    output = None
    model = VolumePreview()
    if args.list_outputs or args.output:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'apps/decksmith-studio'))
        socket = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}')) / 'pulse/native'
        try:
            if args.list_outputs:
                for node in output_nodes(socket):
                    print(f"output:{node['name']}\t{node.get('description') or node['name']}")
                return 0
            output = AudioOutput(socket, args.output)
            heading_text = f'Output · {output.label}'
            model.volume = output.read()
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            parser.exit(1, f'Could not open the selected local audio output. {error}\n' if isinstance(error, ValueError)
                        else 'Could not open the selected local audio output.\n')
    else:
        heading_text = 'Simulated output volume'

    import gi
    gi.require_version('Gtk', '4.0')
    from gi.repository import Gdk, Gio, GLib, Gtk

    app = Gtk.Application(
        application_id='cc.senecal.Decksmith.TouchscreenPreview',
        flags=Gio.ApplicationFlags.NON_UNIQUE,
    )

    def activate(application):
        display = Gdk.Display.get_default()
        if display is None or display.__gtype__.name != 'GdkWaylandDisplay':
            raise SystemExit('Start the touchscreen preview from a Wayland session.')
        window = Gtk.ApplicationWindow(
            application=application, title='Decksmith Touchscreen Preview',
            default_width=460, default_height=220,
        )
        panel = Gtk.Grid(column_spacing=16, row_spacing=16)
        for edge in ('top', 'bottom', 'start', 'end'):
            getattr(panel, 'set_margin_'+edge)(24)
        window.set_child(panel)
        heading = Gtk.Label(label=heading_text, xalign=0, wrap=True)
        heading.add_css_class('title-2')
        panel.attach(heading, 0, 0, 2, 1)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        scale.set_hexpand(True)
        scale.set_size_request(-1, 56)
        scale.set_value(model.volume)
        scale.set_sensitive(False)
        scale.update_property([Gtk.AccessibleProperty.LABEL], [heading_text])
        panel.attach(scale, 0, 1, 2, 1)
        resume = Gtk.Button(label='Enable slider')
        panel.attach(resume, 0, 2, 1, 1)
        applied = Gtk.Label(label=f'Applied {model.volume}%', xalign=0)
        panel.attach(applied, 1, 2, 1, 1)

        timer = None
        sample = None
        lifecycle = None

        def revoke(*_):
            nonlocal timer
            model.revoke()
            if timer is not None:
                GLib.source_remove(timer)
                timer = None
            scale.set_sensitive(False)
            scale.set_value(model.volume)
            resume.set_sensitive(window.is_active() and (
                lifecycle is None or not (lifecycle.locked or lifecycle.sleeping)))

        def enable(*_):
            if window.is_active():
                if output is not None:
                    if lifecycle is None or not lifecycle.permits():
                        applied.set_label('Waiting for an unlocked, awake session.')
                        return
                    try:
                        model.volume = output.read()
                    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                        applied.set_label('Output unavailable. Reopen the preview to bind it again.')
                        return
                    scale.set_value(model.volume)
                    applied.set_label(f'Applied {model.volume}%')
                model.resume()
                scale.set_sensitive(True)
                resume.set_sensitive(False)

        def commit(generation):
            nonlocal timer
            timer = None
            if generation != model.active:
                return GLib.SOURCE_REMOVE
            if not window.is_active():
                revoke()
                return GLib.SOURCE_REMOVE

            def permit():
                return (lifecycle is not None and lifecycle.permits() and window.is_active()
                        and generation == model.active and fresh_sample(sample, sample_clock()))

            try:
                if model.apply(generation, (lambda volume: output.write(volume, permit)) if output is not None else None):
                    applied.set_label(f'Applied {model.volume}%')
            except FreshInputRequired:
                revoke()
            except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                revoke()
                applied.set_label('Volume unconfirmed. Enable the slider to read the output again.')
            return GLib.SOURCE_REMOVE

        def changed(_scale):
            nonlocal timer, sample
            generation = model.active
            if generation is None or not window.is_active():
                return
            model.request(generation, round(scale.get_value()))
            if output is not None:
                sample = sample_clock()
            if timer is None:
                timer = GLib.timeout_add(40, commit, generation)

        monitors = display.get_monitors()
        handler = monitors.connect('items-changed', revoke)
        if output is not None:
            try:
                lifecycle = Lifecycle(Gio, GLib, revoke)
            except GLib.Error:
                applied.set_label('Session status is unavailable.')

        def close(*_):
            revoke()
            monitors.disconnect(handler)
            if lifecycle is not None:
                lifecycle.close()
            return False

        scale.connect('value-changed', changed)
        resume.connect('clicked', enable)
        window.connect('notify::is-active', revoke)
        window.connect('close-request', close)
        window.present()

    app.connect('activate', activate)
    return app.run([])


if __name__ == '__main__':
    raise SystemExit(main())
