import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'apps/decksmith-studio'))
sys.path.insert(0, str(ROOT / 'examples'))
import touchscreen_preview as preview
from touchscreen_preview import VolumePreview


class TouchscreenPreviewTest(unittest.TestCase):
    def test_absolute_drag_keeps_latest_waiting_value(self):
        panel = VolumePreview()
        generation = panel.resume()
        for value in range(81):
            panel.request(generation, value)
        self.assertTrue(panel.apply(generation))
        self.assertEqual(panel.volume, 80)
        self.assertFalse(panel.apply(generation))

    def test_focus_or_display_change_discards_pending_work_and_old_callbacks(self):
        panel = VolumePreview()
        before = panel.resume()
        panel.request(before, 99)
        panel.revoke()
        self.assertFalse(panel.apply(before))
        self.assertEqual(panel.volume, 50)
        after = panel.resume()
        panel.request(after, 35)
        panel.request(before, 88)
        self.assertFalse(panel.apply(before))
        self.assertTrue(panel.apply(after))
        self.assertEqual(panel.volume, 35)

    def test_unconfirmed_write_is_consumed_without_replay(self):
        panel = VolumePreview()
        generation = panel.resume()
        panel.request(generation, 60)

        def fail(_):
            raise ValueError('unconfirmed')

        with self.assertRaises(ValueError):
            panel.apply(generation, fail)
        self.assertFalse(panel.apply(generation))
        self.assertEqual(panel.volume, 50)

    def test_short_suspend_invalidates_input_even_within_age_limit(self):
        self.assertTrue(preview.fresh_sample((20, 10), (20.1, 10.1)))
        self.assertFalse(preview.fresh_sample((20, 10), (20.2, 10.1)))
        self.assertFalse(preview.fresh_sample((20, 10), (20.6, 10.6)))


class AudioOutputTest(unittest.TestCase):
    def setUp(self):
        self.room = self.enterContext(TemporaryDirectory())
        self.socket = Path(self.room) / 'pulse'
        self.socket.touch()
        self.node = {
            'index': 4, 'name': 'selected', 'description': 'Selected Output',
            'properties': {'object.serial': '123'},
            'channel_map': 'front-left,front-right',
            'volume': {'front-right': {'value': 16384}, 'front-left': {'value': 32768}},
        }
        self.nodes = self.enterContext(patch.object(preview, 'output_nodes', return_value=[self.node]))
        self.command = self.enterContext(patch.object(preview, 'pulse_command', side_effect=self.set_values))
        self.output = preview.AudioOutput(self.socket, 'output:selected')

    def set_values(self, _socket, method, index, left, right):
        self.assertEqual((method, index), ('set-sink-volume', '4'))
        self.node['volume']['front-left']['value'] = int(left)
        self.node['volume']['front-right']['value'] = int(right)

    def test_explicit_sink_preserves_channel_balance_through_zero(self):
        self.assertEqual(self.output.read(), 50)
        self.assertEqual(self.output.write(0), 0)
        self.assertEqual(self.output.write(25), 25)
        self.command.assert_called_with(self.socket, 'set-sink-volume', '4', '16384', '8192')

    def test_missing_or_replaced_sink_never_writes(self):
        self.nodes.return_value = []
        with self.assertRaises(ValueError):
            self.output.write(60)
        self.nodes.return_value = [self.node]
        self.node['properties']['object.serial'] = '456'
        with self.assertRaises(ValueError):
            self.output.write(60)
        self.command.assert_not_called()

    def test_replaced_server_never_writes(self):
        previous = self.socket.with_suffix('.old')
        self.socket.rename(previous)
        self.socket.touch()
        with self.assertRaises(ValueError):
            self.output.write(60)
        self.command.assert_not_called()

    def test_lock_after_first_read_prevents_write(self):
        ready = iter((True, False))
        with self.assertRaises(preview.FreshInputRequired):
            self.output.write(60, lambda: next(ready))
        self.command.assert_not_called()

    def test_same_name_reconnect_during_authorization_prevents_write(self):
        def permit():
            self.node['properties']['object.serial'] = '456'
            return True

        with self.assertRaises(ValueError):
            self.output.write(60, permit)
        self.command.assert_not_called()

    def test_default_and_input_aliases_are_rejected(self):
        for target in ('default_output', 'input:selected'):
            with self.subTest(target=target), self.assertRaises(ValueError):
                preview.AudioOutput(self.socket, target)
        self.command.assert_not_called()
