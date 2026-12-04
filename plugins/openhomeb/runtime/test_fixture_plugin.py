"""Deterministic OpenHomeB protocol peer for loopback companion tests."""
import argparse
import asyncio
import json
import urllib.error
import urllib.request
from urllib.parse import quote, urlsplit

from websockets.asyncio.client import connect


def update(settings, message):
    base = settings['homebridgeUrl']
    url = urlsplit(base)
    if url.scheme != 'http' or url.hostname != '127.0.0.1' or not url.port:
        raise ValueError('Test plugin requires the loopback fixture')
    headers = {'Authorization': 'Bearer ' + settings['_decksmithAccessToken']}
    payload = message['payload']
    action = payload['settings']
    target = base + '/api/accessories/' + quote(action['accessoryId'], safe='')
    if message['event'] == 'dialRotate':
        with urllib.request.urlopen(urllib.request.Request(target, headers=headers), timeout=3) as response:
            current = json.load(response)
        brightness = next(c['value'] for c in current['serviceCharacteristics'] if c['type'] == 'Brightness')
        kind, value = 'Brightness', max(0, min(100, brightness + payload['ticks']))
    else:
        kind, value = action['characteristicType'], action['targetValue']
    body = json.dumps({'characteristicType': kind, 'value': value}).encode()
    headers['Content-Type'] = 'application/json'
    with urllib.request.urlopen(urllib.request.Request(target, data=body, headers=headers, method='PUT'), timeout=3):
        return value


async def run(args):
    async with connect(f'ws://127.0.0.1:{args.port}', proxy=None) as socket:
        async def send(event, **fields):
            await socket.send(json.dumps(dict(event=event, **fields)))

        await send(args.registerEvent, uuid=args.pluginUUID)
        await send('getGlobalSettings', context=args.pluginUUID)
        settings = None
        async for raw in socket:
            message = json.loads(raw)
            event = message['event']
            if event == 'didReceiveGlobalSettings':
                settings = message['payload']['settings']
                await send('decksmithSettingsReady', payload={'session': settings['_decksmithSession']})
                await send('decksmithAuth', payload={'state': 'authenticated'})
            elif event in ('keyUp', 'dialRotate'):
                context = message['context']
                try:
                    value = await asyncio.to_thread(update, settings, message)
                except urllib.error.HTTPError as error:
                    error.close()
                    await send('showAlert', context=context)
                    continue
                except (OSError, ValueError, KeyError, StopIteration):
                    # Suppress completion when the fixture drops the reply to a write.
                    continue
                if event == 'dialRotate':
                    await send('decksmithBrightnessConfirmed', context=context, payload={'value': value})
                    await send('setFeedback', context=context, payload={'value': f'{value:g}%'})
                await send('showOk', context=context)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('-port', type=int, required=True)
    parser.add_argument('-pluginUUID', required=True)
    parser.add_argument('-registerEvent', required=True)
    parser.add_argument('-info', required=True)
    asyncio.run(run(parser.parse_args()))
