import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'apps/decksmith-studio'))
from live_audio import selected_audio


class LiveAudioTest(unittest.TestCase):
    def setUp(self):
        self.token = dict(runtime='runtime', revision=3, connection=7, binding=5)
        self.status = dict(
            id='plus', runtime='runtime', connection=7, binding=5, active_page=2,
            connected=True, input_ready=True, display_ready=True,
            live_audio=dict(
                revision=3, keys={'0': dict(percent=64, muted=True)},
                dials={'0': None, '1': dict(percent=21, muted=False)},
            ),
        )

    def reading(self, kind='key', index=0, **overrides):
        arguments = dict(status=self.status, token=self.token, device='plus',
                         page=2, kind=kind, index=index, dirty=False)
        return selected_audio(**(arguments | overrides))

    def test_selected_slot_uses_its_own_reading(self):
        self.assertEqual(self.reading(), '64% · Muted')
        self.assertEqual(self.reading('dial'), 'Target unavailable')
        self.assertEqual(self.reading('dial', 1), '21%')
        self.assertIsNone(self.reading(index=3))

    def test_old_context_and_draft_never_receive_live_results(self):
        for field, value in (
            ('id', 'other'), ('runtime', 'previous'), ('connection', 6), ('binding', 4),
            ('active_page', 1), ('display_ready', False), ('input_ready', False),
            ('connected', False), ('unavailable', True), ('auto_lock', {'locked': True}),
        ):
            with self.subTest(field=field):
                self.assertIsNone(self.reading(status=self.status | {field: value}))
        old_profile = deepcopy(self.status)
        old_profile['live_audio']['revision'] = 2
        self.assertIsNone(self.reading(status=old_profile))
        self.assertIsNone(self.reading(page=None))
        self.assertIsNone(self.reading(dirty=True))
