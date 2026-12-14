"""GTK regression for app mixer feedback and draft assignment on VirtualDecks."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import time
import traceback
from unittest.mock import patch

from check_studio_workflows_gtk import run
from dial_model import effective
from profile_client import transport
from profile_lab import ProfileLab
from gi.repository import GLib


APP = 'app:application.id=org.example.Player'


def exercise(service, output):
    app = ProfileLab()
    phases = iter(('open', 'volume', 'mute', 'stop', 'assign-dial', 'assign-key', 'done'))
    phase = next(phases)
    errors = []
    sound = {APP: {'name': 'Test Player', 'percent': 44, 'muted': False, 'streams': ((31, '31', '8'),)}}
    operations = []
    contexts = {}
    deadline = time.monotonic() + 30

    def edit(target, streams, **fields):
        assert target == APP and streams == sound[APP]['streams']
        operations.append(fields)
        sound[APP].update(fields)

    def saved(identity):
        return json.loads(transport('GetProfile', GLib.Variant('(s)', (identity,)))[0])['layout']

    def step():
        nonlocal phase
        try:
            assert time.monotonic() < deadline and service.poll() is None, f'Timed out in {phase}'
            ed = getattr(app, 'editor', None)
            if ed is None or ed.draft is None or ed.pending:
                return True
            mixer = ed.get_visible_dialog()
            if phase == 'open':
                plus = next(d['id'] for d in app.devices if d['model'] == 'plus')
                mk2 = next(d['id'] for d in app.devices if d['model'] == 'mk2')
                if app.selected != plus:
                    app.choose(plus)
                    return True
                contexts.update(plus=plus, mk2=mk2, plus_saved=saved(plus), mk2_saved=saved(mk2),
                                other_dials=effective(ed.draft.data, 1))
                ed.select_dial(2)
                ed.shell.app_mixer_button.emit('clicked')
            elif phase == 'done':
                assert saved(contexts['plus']) == contexts['plus_saved']
                assert saved(contexts['mk2']) == contexts['mk2_saved']
                assert operations == [{'percent': 63}, {'muted': True}]
                (output / 'app-mixer.json').write_text(json.dumps({'status': 'passed', 'audio_edits': operations}) + '\n')
                app.quit()
                return False
            elif phase == 'assign-key' and mixer is None:
                if app.selected != contexts['mk2']:
                    app.choose(contexts['mk2'])
                    return True
                ed.select_key(10)
                ed.shell.app_mixer_button.emit('clicked')
                return True
            else:
                if mixer is None or APP not in mixer.rows:
                    return True
                row = mixer.rows[APP]
                if phase == 'volume':
                    assert mixer.destination.get_selected() == ed.key_count + 2
                    row.level.set_value(63)
                elif phase == 'mute':
                    if mixer.writing or mixer.pending_volume or mixer.live[APP]['percent'] != 63:
                        return True
                    row.mute.emit('clicked')
                elif phase == 'stop':
                    if row.get_subtitle() != 'Muted · 63%':
                        return True
                    sound.clear()
                    mixer.refresh()
                elif phase == 'assign-dial':
                    if row.get_subtitle() != 'Inactive':
                        return True
                    assert not row.level.get_sensitive() and not row.mute.get_sensitive()
                    assert row.assign.get_sensitive()
                    history_before = len(ed.draft.undo_stack)
                    row.assign.emit('clicked')
                    dial = effective(ed.draft.data, ed.page)[2]
                    assert dial['audio_target'] == APP and dial['press']['type'] == 'mute_toggle'
                    assert effective(ed.draft.data, 1) == contexts['other_dials']
                    assert len(ed.draft.undo_stack) == history_before + 1
                    mixer.close()
                elif phase == 'assign-key':
                    assert len(mixer.slots) == 15 and mixer.destination.get_selected() == 10
                    history_before = len(ed.draft.undo_stack)
                    row.assign.emit('clicked')
                    assert ed.draft.data['pages'][ed.page]['keys'][10]['action'] == {'type': 'audio_mute', 'target': APP}
                    assert len(ed.draft.undo_stack) == history_before + 1
                    mixer.close()
            phase = next(phases)
            return True
        except Exception:
            errors.append(traceback.format_exc())
            app.quit()
            return False

    # Existing lab selector uses the DeviceClient, just like the header control.
    with patch('audio_targets.app_playback', side_effect=lambda: deepcopy(sound)), \
         patch('audio_targets.set_app_playback', side_effect=edit):
        GLib.timeout_add(90, step)
        app.run([])
    if errors:
        raise RuntimeError(errors[0])


if __name__ == '__main__':
    import check_studio_workflows_gtk
    with patch.object(check_studio_workflows_gtk, 'exercise', exercise):
        run(sys.argv[1], Path(sys.argv[2]))
