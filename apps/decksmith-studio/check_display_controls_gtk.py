"""Exercise Display controls assignments against a private, two-Deck Studio."""
import json
import sys
from pathlib import Path
import time
import traceback
from unittest.mock import patch

from gi.repository import GLib
from check_studio_workflows_gtk import run
import check_studio_workflows_gtk
from profile_lab import ProfileLab
from profile_client import transport


def exercise(service, output):
    app = ProfileLab()
    deadline = time.monotonic() + 30
    available = {'monitors': {'a' * 64: 'Fixture LG (DP-3)', 'b' * 64: 'Fixture second (DP-4)'},
                 'warmth': True, 'zoom': True}
    results = []
    failures = []
    phase = 0

    def step():
        nonlocal phase
        try:
            assert time.monotonic() < deadline and service.poll() is None, f'Timed out in phase {phase}'
            editor = getattr(app, 'editor', None)
            if editor is None or editor.draft is None or editor.pending:
                return GLib.SOURCE_CONTINUE
            if phase == 0:
                editor.shell.navigate('keys')
                editor.action_catalog.set_expanded(True)
                editor.action_catalog.open_search('monitor brightness preset')
            elif phase == 1:
                assert editor.device_model == 'plus'
                if editor.display_capabilities != available:
                    return GLib.SOURCE_CONTINUE
                editor.action_catalog.open_search('monitor brightness preset')
                candidates = [b for b in editor.action_catalog.buttons if b.get_visible()]
                assert [b.get_label() for b in candidates] == ['Set monitor brightness'], (
                    editor.action_catalog.search.get_text(), [b.get_label() for b in candidates])
                candidates[0].emit('clicked')
                assert editor.display_monitor.get_visible() and editor.display_preset.get_visible()
                assert not editor.save_button.get_sensitive()
                editor.display_monitor.set_selected(1)
                editor.display_preset.set_value(40)
                assert editor.save_button.get_sensitive()
                action = editor.draft.data['pages'][0]['keys'][0]['action']
                assert action == {'type': 'display', 'control': 'brightness_preset',
                                  'target': 'a' * 64, 'amount': 40}
                editor.label.set_text('Evening brightness')
                assert editor.draft.data['pages'][0]['keys'][0]['action'] == action
                results.append('brightness key previews an explicit monitor and preset')
            elif phase == 2:
                editor.select_dial(0)
                controls = editor.dial_controls
                from dials import ROTATIONS, PRESSES
                controls.press.set_selected(PRESSES.index('mute_toggle'))
                controls.target.select('output:fixture')
                controls.rotation.set_selected(ROTATIONS.index('monitor_brightness'))
                assert controls.display_monitor.get_visible()
                assert controls.target.is_ancestor(controls.behavior)
                assert not controls.behavior.get_expanded()
                assert controls.target.get_title() == 'Press audio target'
                assert not controls.icon_refresh.get_visible()
                controls.behavior.set_expanded(True)
                controls.target.select('output:press-speakers')
                controls.target_changed(controls.target)
                assert controls.label.get_text() == 'Monitor brightness'
                assert editor.draft.data['dials'][0]['audio_target'] == 'output:press-speakers'
                controls.display_monitor.set_selected(2)
                assert editor.draft.data['dials'][0]['display_target'] == 'b' * 64
                controls.rotation.set_selected(ROTATIONS.index('volume'))
                assert controls.target.get_visible()
                assert not controls.target.is_ancestor(controls.behavior)
                assert controls.target.get_title() == 'Audio target'
                controls.rotation.set_selected(ROTATIONS.index('desktop_zoom'))
                controls.press.set_selected(PRESSES.index('display'))
                assert not controls.target.get_visible()
                controls.behavior.set_expanded(False)
                dial = editor.draft.data['dials'][0]
                assert 'display_target' not in dial
                assert dial['rotation'] == 'desktop_zoom' and dial['press']['control'] == 'zoom_toggle'
                editor.select_dial(1)
                controls.rotation.set_selected(ROTATIONS.index('night_light_warmth'))
                assert editor.draft.data['dials'][1]['rotation'] == 'night_light_warmth'
                editor.draft.validate()
                original = json.loads(transport('GetProfile', GLib.Variant('(s)', (app.selected,)))[0])
                assert original['layout'] != editor.draft.data
                editor.save_button.emit('clicked')
                results.append('dial rotations and zoom press validate without changing desktop settings')
            elif phase == 3:
                if editor.draft.dirty:
                    return GLib.SOURCE_CONTINUE
                saved = json.loads(transport('GetProfile', GLib.Variant('(s)', (app.selected,)))[0])['layout']
                assert saved['dials'][0]['press']['control'] == 'zoom_toggle'
                assert saved['pages'][0]['keys'][0]['action']['amount'] == 40
                editor.select_key(0)
                reduced = {'monitors': {}, 'warmth': False, 'zoom': False}
                # A fresh probe replaces capabilities without editing the saved target.
                with patch('display_controls.discover', return_value=reduced):
                    editor.display_probe = editor.icon_pool.submit(lambda: reduced)
                    editor.display_discovered(editor.display_probe)
                assert 'unavailable' in editor.display_monitor.get_subtitle()
                assert editor.draft.data['pages'][0]['keys'][0]['action']['target'] == 'a' * 64
                assert not editor.draft.dirty
                editor.draft.validate()
                results.append('saved brightness survives loss of capability and stays inactive')
                app.choose(next(d['id'] for d in app.devices if d['model'] == 'mk2'))
            elif phase == 4:
                if editor.device_model != 'mk2':
                    return GLib.SOURCE_CONTINUE
                editor.choose_display('warmth', -2)
                assert editor.display_note.get_visible()
                assert not editor.display_monitor.get_visible()
                editor.draft.validate()
                assert editor.draft.data['pages'][0]['keys'][0]['action']['control'] == 'warmth'
                results.append('MK.2 accepts display key actions')
                app.quit()
                return GLib.SOURCE_REMOVE
            phase += 1
        except Exception as error:
            traceback.print_exc()
            failures.append(error)
            app.quit()
            return GLib.SOURCE_REMOVE
        return GLib.SOURCE_CONTINUE

    GLib.timeout_add(280, step)
    with patch('display_controls.discover', return_value=available):
        app.run([])
    if failures:
        raise failures[0]
    assert len(results) == 4
    (output / 'result.json').write_text(json.dumps({'status': 'passed', 'checks': results}) + '\n')


if __name__ == '__main__':
    check_studio_workflows_gtk.exercise = exercise
    run(sys.argv[1], Path(sys.argv[2]))
