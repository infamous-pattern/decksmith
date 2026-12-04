from copy import deepcopy
import unittest

from editor_model import Draft
from studio_edits import bindings, fit_pairs, key_version, plan_transfer, review, stage_keys, style_keys


def layout(model):
    count = 15 if model == 'mk2' else 8
    return {'model': model, 'pages': [
        {'name': name, 'keys': [{'label': 'EMPTY', 'action': {'type': 'none'}} for _ in range(count)]}
        for name in ('Home', 'Work')]}


class StudioEditTests(unittest.TestCase):
    def test_fit_reports_skipped_and_replaced_and_undoes_together(self):
        source = layout('mk2')
        target = Draft(layout('plus'))
        source['pages'][0]['keys'][4] = {'label': 'Overflow', 'action': {'type': 'mute_toggle'}}
        source['pages'][0]['keys'][5] = {'label': 'Volume', 'action': {'type': 'volume_up'}}
        source['pages'][0]['keys'][6] = {'label': 'Go', 'action': {'type': 'go_to_page', 'page': 1}}
        target.data['pages'][0]['keys'][4] = {'label': 'Mute', 'action': {'type': 'mute_toggle'}}
        target.checkpoint()
        original = deepcopy(target.data)
        plan = plan_transfer(source, 0, target.data, 0, fit_pairs(source, 0, target.data, 0))
        self.assertEqual(plan.replaced, [(4, 'Mute')])
        self.assertIn('Key 5:', plan.skipped[0])
        self.assertEqual(plan.keys[5]['action']['page'], 1)
        self.assertEqual(target.data, original)
        stage_keys(target, 0, plan.keys)
        self.assertEqual(target.data['pages'][0]['keys'][4]['label'], 'Volume')
        self.assertTrue(target.travel())
        self.assertEqual(target.data, original)

    def test_copy_requires_unambiguous_destination_page(self):
        source = layout('plus')
        target = layout('mk2')
        source['pages'][0]['keys'][0] = {
            'label': 'Work', 'follow_page_name': True, 'action': {'type': 'go_to_page', 'page': 1}}
        target['pages'][1]['name'] = 'WORK'
        plan = plan_transfer(source, 0, target, 0, [(0, 3)])
        self.assertEqual(plan.keys[3]['label'], 'WORK')
        target['pages'].append(deepcopy(target['pages'][1]))
        plan = plan_transfer(source, 0, target, 0, [(0, 3)])
        self.assertFalse(plan.keys)
        self.assertIn('uniquely name', plan.skipped[0])

    def test_history_and_style_preserve_surrounding_edit(self):
        original = layout('plus')
        original['pages'][0]['keys'][0]['action'] = {'type': 'go_to_page', 'page': 1}
        draft = Draft(original)
        draft.move_page(1, 0)
        draft.data['pages'][1]['keys'][1]['label'] = 'Other edit'
        draft.data['pages'][1]['keys'][0]['action'] = {'type': 'volume_up'}
        restored = key_version(draft, 1, 0, 'saved')
        self.assertEqual(restored['action']['page'], 0)
        stage_keys(draft, 1, {0: restored})
        style_keys(draft, 1, [0, 2], {'label_color': 'blue'})
        self.assertEqual(draft.data['pages'][1]['keys'][1]['label'], 'Other edit')
        self.assertEqual(len(review(draft)), 4)
        self.assertTrue(draft.travel())
        self.assertNotIn('appearance', draft.data['pages'][1]['keys'][0])

    def test_find_targets_are_scoped_by_kind(self):
        plug = {'provider': 'com.infamous-pattern.openhomeb', 'settings': {'accessoryId': 'display'}}
        self.assertEqual(bindings({'plugin': plug}), {('homebridge', 'display')})
        self.assertEqual(bindings({'action': {'target': 'display'}}), {('target', 'display')})
        self.assertEqual(bindings({'rotation': 'volume'}), {('target', 'system')})
