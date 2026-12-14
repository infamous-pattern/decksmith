from copy import deepcopy
import unittest
from unittest.mock import call, patch

from audio_targets import app_playback, set_app_playback
from dial_model import effective
from editor_model import Draft


APP = 'app:application.id=org.example.Music'
OTHER = 'app:application.id=org.other.Music'


def stream(index, app='org.example.Music', *, mute=False, event=False):
    props = {'application.id': app, 'application.name': 'Music', 'object.serial': str(index + 200)}
    if event:
        props['media.role'] = 'event'
    return {'index': index, 'client': index + 100, 'properties': props, 'mute': mute,
            'volume': {'front-left': {'value': 32768}}}


class MixerPlaybackTests(unittest.TestCase):
    def test_volume_and_mute_address_only_active_matching_playback(self):
        nodes = [stream(11), stream(12, mute=True), stream(13, 'org.other.Music'), stream(14, event=True)]
        with patch('audio_targets.listing', return_value=nodes) as listing, patch('audio_targets.command') as command:
            apps = app_playback()
            self.assertEqual(set(apps), {APP, OTHER})
            self.assertEqual(apps[APP]['percent'], 50)
            self.assertFalse(apps[APP]['muted'])
            self.assertTrue(all(c == call('sink-inputs') for c in listing.call_args_list))
            set_app_playback(APP, apps[APP]['streams'], percent=65)
            set_app_playback(APP, apps[APP]['streams'], muted=True)
        self.assertEqual(command.call_args_list, [
            call('set-sink-input-volume', '11', '65%'), call('set-sink-input-volume', '12', '65%'),
            call('set-sink-input-mute', '11', '1'), call('set-sink-input-mute', '12', '1')])

    def test_replacement_stream_and_invalid_volume_never_receive_the_old_write(self):
        nodes = [stream(11)]
        with patch('audio_targets.listing', return_value=nodes), patch('audio_targets.command') as command:
            initial = app_playback()[APP]['streams']
            nodes[0]['properties']['object.serial'] = 'replacement'
            with self.assertRaisesRegex(ValueError, 'playback changed'):
                set_app_playback(APP, initial, percent=80)
            with self.assertRaisesRegex(ValueError, 'Invalid app volume'):
                set_app_playback(APP, initial, percent=120)
            nodes.clear()
            with self.assertRaisesRegex(ValueError, 'playback changed'):
                set_app_playback(APP, initial, muted=True)
            command.assert_not_called()


class MixerAssignmentTests(unittest.TestCase):
    def layout(self, deck='plus'):
        key_count = 15 if deck == 'mk2' else 8
        page = {'name': 'Home', 'background': [0, 0, 0],
                'keys': [{'label': 'Empty', 'label_position': 'hidden',
                          'action': {'type': 'none'}} for _ in range(key_count)]}
        return {'version': 2, 'model': deck, 'pages': [page, deepcopy(page) | {'name': 'Other'}]}

    def test_key_assignment_is_undoable_on_both_decks(self):
        for deck in ('plus', 'mk2'):
            with self.subTest(deck=deck):
                draft = Draft(self.layout(deck))
                draft.assign_app_audio(0, 'key', 3, APP, 'Music')
                self.assertEqual(draft.data['pages'][0]['keys'][3], {
                    'label': 'Music', 'label_position': 'middle', 'action': {'type': 'audio_mute', 'target': APP}})
                self.assertEqual(draft.saved['pages'][0]['keys'][3]['action'], {'type': 'none'})
                draft.validate()
                self.assertTrue(draft.travel())
                self.assertFalse(draft.dirty)

    def test_new_dial_assignment_changes_only_the_current_page(self):
        draft = Draft(self.layout())
        shared = effective(draft.data, 0)
        draft.assign_app_audio(0, 'dial', 2, APP, 'Music')
        dials = effective(draft.data, 0)
        self.assertEqual(dials[2], {'label': 'Music', 'rotation': 'volume', 'step': 5,
                                   'press': {'type': 'mute_toggle'}, 'audio_target': APP})
        self.assertEqual(dials[:2] + dials[3:], shared[:2] + shared[3:])
        self.assertEqual(effective(draft.data, 1), shared)
        draft.validate()
        self.assertTrue(draft.travel())
        self.assertEqual(effective(draft.data, 0), shared)
