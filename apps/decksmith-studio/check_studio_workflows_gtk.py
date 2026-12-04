"""Exercise draft tools on two isolated Deck profiles with real GTK dialogs."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import traceback

from profile_lab import ProfileLab
from profile_client import transport
from gi.repository import Adw, GLib, Gtk


def descendants(widget, kind):
    child = widget.get_first_child()
    while child is not None:
        if isinstance(child, kind):
            yield child
        yield from descendants(child, kind)
        child = child.get_next_sibling()


def run(binary, output):
    if os.environ.get('DECKSMITH_ISOLATED_TEST') != '1':
        raise SystemExit('Isolated test required')
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch, (output / 'daemon.log').open('w') as log:
        service = subprocess.Popen([binary, '--profile-lab', str(Path(scratch) / 'profiles'), '--seconds', '60'],
                                   stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(60):
                try:
                    transport('ListDevices')
                    break
                except GLib.Error:
                    if service.poll() is not None:
                        raise RuntimeError('Virtual profile service stopped')
                    time.sleep(.1)
            else:
                raise RuntimeError('Virtual profile service unavailable')
            exercise(service, output)
        finally:
            service.terminate()
            service.wait(timeout=5)


def exercise(service, output):
    app = ProfileLab()
    deadline = time.monotonic() + 40
    failure = []
    phase = 0
    context = {}
    checks = []

    def profile(identity):
        return json.loads(transport('GetProfile', GLib.Variant('(s)', (identity,)))[0])['layout']

    def respond(dialog, label):
        panel = dialog.views.get_visible_child()
        next(b for b in descendants(panel, Gtk.Button) if b.get_label() == label).emit('clicked')

    def step():
        nonlocal phase
        try:
            assert time.monotonic() < deadline and service.poll() is None, f'Timed out in phase {phase}'
            ed = getattr(app, 'editor', None)
            if ed is None or ed.draft is None or ed.pending:
                return True
            shell = ed.shell
            dialog = ed.get_visible_dialog()
            # libadwaita 1.5 can report a dialog before its sheet content maps.
            # A synthetic response at that point can be lost before the UI opens.
            if dialog is not None and not dialog.get_child().get_mapped():
                return True
            if phase == 0:
                source = app.selected
                target = next(d['id'] for d in app.devices if d['model'] == 'mk2')
                context.update(source=source, target=target, original=profile(target))
                # Use an unsaved label so a stale or saved-source copy fails.
                ed.draft.data['pages'][0]['keys'][0] = {
                    'label': 'Draft source & key', 'action': {'type': 'audio_mute', 'target': 'system'}}
                ed.rebuild()
                shell.all_decks_button.emit('clicked')
            elif phase == 1:
                if context['target'] not in dialog.snapshots:
                    return True
                source = (context['source'], 0, 0)
                target = (context['target'], 0, 0)
                dialog.prepare(None, 0, 0, source)
                assert not dialog.drop(None, 'foreign token', 0, 0, target)
                assert dialog.drop(None, dialog.active_drag[0], 0, 0, target)
                context['overview'] = dialog
            elif phase == 2:
                assert dialog is context['overview'] and dialog.get_title() == 'Copy this key?'
                assert any('Draft source & key' in label.get_label()
                           for label in descendants(dialog.views.get_visible_child(), Gtk.Label))
                respond(dialog, 'Cancel')
            elif phase == 3:
                assert dialog is context['overview'] and dialog.get_title() == 'All Decks'
                assert profile(context['target']) == context['original']
                dialog.clear.emit('clicked')
                assert dialog.source is None and dialog.target is None and dialog.fit.get_sensitive()
                dialog.fit.emit('clicked')
            elif phase == 4:
                assert dialog is context['overview'] and dialog.get_title() == 'Choose pages to fit'
                setup = dialog.views.get_visible_child()
                origin, destination = descendants(setup, Adw.ComboRow)
                proceed = next(b for b in descendants(setup, Gtk.Button) if b.get_label() == 'Choose placement…')
                default_destination = destination.get_selected()
                destination.set_selected(origin.get_selected())
                assert not proceed.get_sensitive(), 'Fit must reject pages on the same Deck'
                destination.set_selected(default_destination)
                assert proceed.get_sensitive()
                checks.append('fit_starts_without_key_selection')
                respond(dialog, 'Choose placement…')
                assert dialog.get_title() == 'Fit page on another Deck'
                placement = dialog.views.get_visible_child()
                selectors = list(descendants(placement, Adw.ComboRow))
                assert len(selectors) > 1
                selectors[0].set_selected(0)
                context.update(placement=placement, source_selector=selectors[0])
                respond(dialog, 'Review placement…')
            elif phase == 5:
                assert dialog is context['overview'] and dialog.get_title() == 'Review page fit'
                assert any('will change' in label.get_label()
                           for label in descendants(dialog.views.get_visible_child(), Gtk.Label))
                respond(dialog, 'Cancel')
            elif phase == 6:
                assert dialog is context['overview'] and dialog.get_title() == 'Fit page on another Deck'
                assert dialog.views.get_visible_child() is context['placement']
                assert context['source_selector'].get_selected() == 0
                assert profile(context['target']) == context['original']
                checks.append('fit_cancel_restores_placement_without_writes')
                respond(dialog, 'Back')
                assert dialog.get_title() == 'Choose pages to fit'
                respond(dialog, 'Cancel')
            elif phase == 7:
                assert dialog is context['overview'] and dialog.get_title() == 'All Decks'
                dialog.pick(None, (context['source'], 0, 0))
                dialog.pick(None, (context['target'], 0, 0))
                dialog.copy.emit('clicked')
            elif phase == 8:
                assert dialog is context['overview'] and dialog.get_title() == 'Copy this key?'
                respond(dialog, 'Stage copy')
            elif phase == 9:
                if app.selected != context['target'] or dialog is not None:
                    return True
                actual = ed.draft.data['pages'][0]['keys'][0]
                assert actual['label'] == 'Draft source & key', (ed.status.get_text(), actual['label'])
                assert profile(context['target']) == context['original']
                assert json.loads(ed.call('GetStatus')[0])['active_page'] == 0
                assert app.shelf.views[context['source']].draft.dirty
                assert len(ed.draft.undo_stack) == 1
                checks.extend(('cross_deck_copy_from_draft', 'copy_cancel', 'invalid_drag_token', 'page_fit_preview',
                               'source_preserved', 'no_saved_or_active_page_change'))
                shell.studio_buttons['Style keys'].emit('clicked')
            elif phase == 10:
                if dialog is None or dialog.get_title() != 'Style keys':
                    return True
                next(descendants(dialog.body, Adw.ComboRow)).set_selected(2)
                next(b for b in descendants(dialog.body, Gtk.Button) if b.get_label() == 'Stage styles').emit('clicked')
                assert ed.draft.data['pages'][0]['keys'][0]['appearance']['label_color'] == 'white'
                assert 'appearance' not in ed.draft.data['pages'][0]['keys'][1]
                assert len(ed.draft.undo_stack) == 2
                checks.append('scoped_bulk_style_with_one_undo')
            elif phase == 11:
                if dialog is not None:
                    return True
                shell.studio_buttons['Review changes'].emit('clicked')
            elif phase == 12:
                if dialog is None or dialog.get_title() != 'Review changes':
                    return True
                groups = [group.get_title() for group in descendants(dialog.body, Adw.PreferencesGroup)]
                assert len(groups) == 2
                dialog.close()
                checks.append('review_includes_shelved_draft')
            elif phase == 13:
                if dialog is not None:
                    return True
                shell.studio_buttons['Key history'].emit('clicked')
            elif phase == 14:
                if dialog is None or dialog.get_title() != 'Key history':
                    return True
                next(b for b in descendants(dialog.body, Gtk.Button) if b.get_label() == 'Stage restore').emit('clicked')
                assert ed.draft.data['pages'][0]['keys'][0]['label'] != 'Draft source & key'
                assert profile(context['target']) == context['original']
                checks.append('restore_one_key_as_draft')
            elif phase == 15:
                if dialog is not None:
                    return True
                shell.studio_buttons['Rehearse layout'].emit('clicked')
            elif phase == 16:
                if dialog is None or dialog.get_title() != 'Rehearse layout':
                    return True
                condition = next(c for c in descendants(dialog.body, Adw.ComboRow) if c.get_title() == 'Condition')
                condition.set_selected(1)
                result = next(r for r in descendants(dialog.body, Adw.ActionRow) if r.get_title() == 'Expected behavior')
                assert 'Auto-Lock' in result.get_subtitle()
                checks.append('lock_rehearsal')
                dialog.close()
            elif phase == 17:
                if dialog is not None:
                    return True
                shell.studio_buttons['Quick control map'].emit('clicked')
            elif phase == 18:
                if dialog is None or dialog.get_title() != 'Quick control map':
                    return True
                groups = list(descendants(dialog.body, Adw.PreferencesGroup))
                if not groups:
                    return True
                assert len(groups) == 2
                assert all('Draft source & key' not in r.get_title()
                           for r in descendants(dialog.body, Adw.ActionRow))
                checks.append('map_uses_saved_profiles')
                dialog.close()
            elif phase == 19:
                if dialog is not None:
                    return True
                shell.studio_buttons['Why this page?'].emit('clicked')
            elif phase == 20:
                if dialog is None or dialog.get_title() != 'Why this page?':
                    return True
                labels = {r.get_title() for r in descendants(dialog.body, Adw.ActionRow)}
                assert {'Open in Studio', 'Active on Deck', 'Automatic page switching'} <= labels
                checks.append('page_reason_separates_editor_and_live')
                dialog.close()
            elif phase == 21:
                if dialog is not None:
                    return True
                shell.all_decks_button.emit('clicked')
            elif phase == 22:
                if dialog is None or context['source'] not in dialog.snapshots:
                    return True
                assert not dialog.source and not dialog.target and dialog.fit.get_sensitive()
                dialog.fit.emit('clicked')
                context.update(overview=dialog, undo_count=len(ed.draft.undo_stack))
            elif phase == 23:
                assert dialog is context['overview'] and dialog.get_title() == 'Choose pages to fit'
                origin, destination = descendants(dialog.views.get_visible_child(), Adw.ComboRow)
                from_index, to_index = origin.get_selected(), destination.get_selected()
                origin.set_selected(to_index)
                destination.set_selected(from_index)
                respond(dialog, 'Choose placement…')
                assert dialog.get_title() == 'Fit page on another Deck'
                respond(dialog, 'Review placement…')
            elif phase == 24:
                assert dialog is context['overview'] and dialog.get_title() == 'Review page fit'
                respond(dialog, 'Stage copy')
            elif phase == 25:
                if dialog is not None:
                    return True
                if ed.status.get_text() != 'Copy staged. Use Save and Apply when ready.':
                    return True
                assert len(ed.draft.undo_stack) == context['undo_count'] + 1
                assert ed.draft.data['pages'][0]['keys'][0]['label'] == 'Draft source & key'
                assert profile(context['target']) == context['original']
                checks.append('fit_does_not_save_and_is_one_undo')
                shell.studio_buttons['Where used'].emit('clicked')
            elif phase == 26:
                if dialog is None or dialog.get_title() != 'Where used':
                    return True
                groups = list(descendants(dialog.body, Adw.PreferencesGroup))
                if not groups:
                    return True
                assert len(groups) == 2
                assert sum(r.get_title() == 'Draft source & key'
                           for r in descendants(dialog.body, Adw.ActionRow)) == 2
                checks.append('where_used_matches_target_across_drafts')
                dialog.close()
            else:
                (output / 'result.json').write_text(json.dumps({'status': 'passed', 'checks': checks}, indent=2) + '\n')
                app.quit()
                return False
            phase += 1
            return True
        except Exception as error:
            failure.append(error)
            traceback.print_exc()
            app.quit()
            return False

    GLib.timeout_add(90, step)
    app.run([])
    if failure:
        raise failure[0]


if __name__ == '__main__':
    run(sys.argv[1], Path(sys.argv[2]))
