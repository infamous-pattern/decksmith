import unittest
from types import SimpleNamespace
from workspace_shell import layout_state, save_reason
class SaveReasonTests(unittest.TestCase):
 def test_invalid_draft_explanation_survives_connection_changes(self):
  for status in ({'running':True},{'running':False},{'auto_lock':{'locked':True}}):
   self.assertEqual(save_reason(True,False,False,status,'Key 2 needs a URL.'),'Cannot save: Key 2 needs a URL.')
 def test_reason_clears_after_recovery(self):
  self.assertIn('Start Background',save_reason(True,True,False,{'running':False}))
  self.assertIsNone(save_reason(True,True,False,{'running':True}))
  self.assertIn('Unlock',save_reason(True,True,False,{'auto_lock':{'locked':True}}))
  self.assertIn('No changes',save_reason(False,True,False,{}))
  self.assertIn('wait',save_reason(True,True,True,{}))

class PermanentReadinessTests(unittest.TestCase):
    def test_disconnected_or_draining_permanent_device_preserves_draft(self):
        base={'mode':'permanent-service','running':True,'connected':False}
        self.assertIn('Connect this device',save_reason(True,True,False,base))
        base.update(connected=True,display_ready=True,input_ready=False)
        self.assertIn('finish reconnecting',save_reason(True,True,False,base))
        base['input_ready']=True
        self.assertIsNone(save_reason(True,True,False,base))

    def test_applied_status_requires_the_saved_profile_to_match_live_context(self):
        draft = SimpleNamespace(dirty=False)
        token = {'runtime':'instance', 'connection':2, 'binding':3}
        client = SimpleNamespace(token=token)
        status = dict(token, mode='permanent-service', layout='profile:device',
                      running=True, connected=True, input_ready=True, display_ready=True)
        def state(value=status, pending=False):
            return layout_state(draft, pending, value, client, 'profile:device')
        self.assertEqual(state(), 'Applied to device')
        self.assertEqual(state(dict(status, binding=4)), 'Saved layout')
        self.assertEqual(state(dict(status, display_ready=False)), 'Saved layout')
        self.assertEqual(state(dict(status, auto_lock={'locked':True})), 'Saved layout')
        self.assertEqual(state(dict(status, mode='saved-workspace')), 'Saved layout')
        self.assertEqual(state(pending=True), 'Working…')
        draft.dirty = True
        self.assertEqual(state(), 'Draft changes')
