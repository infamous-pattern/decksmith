import io
import json
import time
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

from accessory_catalog import AuthenticationError, Catalog, describe, caption

def service(kind,chars):return {'type':kind,'uniqueId':'a'*64,'serviceName':'Example','serviceCharacteristics':chars}
def char(kind,value=0,write=True,fmt='bool',**extra):return {'type':kind,'value':value,'perms':['pr']+(['pw'] if write else []),'format':fmt,**extra}
class CatalogTests(unittest.TestCase):
 def test_lights_and_sockets_default_toggle(self):
  for kind in ('Lightbulb','Outlet'):
   i=describe(service(kind,[char('On')]))
   self.assertEqual(i['default'],'toggle');self.assertNotIn('level',i['operations'])
 def test_read_only_power_cannot_be_controlled(self):
  i=describe(service('Outlet',[char('On',write=False)]));self.assertEqual(i['operations'],['status'])
 def test_fan_has_independent_speed_capability(self):
  i=describe(service('Fanv2',[char('Active',fmt='uint8'),char('RotationSpeed',50,fmt='float',minValue=0,maxValue=100,minStep=8.3333)]))
  self.assertEqual(i['power'],'Active');self.assertIn('level',i['operations'])
 def test_camera_writable_properties_are_status_only(self):
  i=describe(service('CameraOperatingMode',[char('HomeKitCameraActive',1)]));self.assertEqual(i['operations'],['status'])
  self.assertIsNone(describe(service('CameraRTPStreamManagement',[char('Active',1)])))
 def test_sensor_status(self):
  i=describe(service('MotionSensor',[char('MotionDetected',1,write=False)]));self.assertEqual(caption(i),'Motion');self.assertEqual(i['operations'],['status'])
 def test_unknown_or_invalid_characteristics_are_not_actions(self):
  self.assertIsNone(describe(service('Unknown',[char('On')])))
  i=describe(service('Lightbulb',[char('On'),char('Brightness',50,fmt='float',minValue=0,maxValue=float('nan'))]));self.assertNotIn('level',i['operations'])
class DiscoveryStatusTests(unittest.TestCase):
 def setUp(self):
  self.catalog = Catalog('http://127.0.0.1:8581')
  self.catalog.token = 'fixture-token'
  self.catalog.expires = time.monotonic() + 300
  self.opener = Mock()
  patcher = patch('accessory_catalog.urllib.request.build_opener', return_value=self.opener)
  patcher.start()
  self.addCleanup(patcher.stop)

 def status(self):
  return self.catalog.read_status(self.catalog.snapshot()['available'])

 def test_http_failure_differs_from_a_transport_failure_and_empty_discovery(self):
  self.assertEqual(self.status(), {'bridge_status': 'unknown', 'discovery_status': 'waiting'})
  self.opener.open.side_effect = HTTPError(self.catalog.base, 503, 'Unavailable', {}, None)
  with self.assertRaises(HTTPError):
   self.catalog.refresh()
  self.assertEqual(self.status(), {'bridge_status': 'reachable', 'discovery_status': 'unavailable'})

  self.opener.open.side_effect = URLError('Connection refused')
  with self.assertRaises(URLError):
   self.catalog.refresh()
  self.assertEqual(self.status(), {'bridge_status': 'unreachable', 'discovery_status': 'unavailable'})

  self.opener.open.side_effect = None
  self.opener.open.return_value = io.BytesIO(b'[]')
  self.catalog.refresh()
  self.assertEqual(self.status(), {'bridge_status': 'reachable', 'discovery_status': 'ready'})
  self.assertEqual(self.catalog.items, [])
  with patch('accessory_catalog.time.monotonic', return_value=time.monotonic() + 15):
   self.assertEqual(self.status(), {'bridge_status': 'unknown', 'discovery_status': 'stale'})

 def test_authentication_failure_retains_http_reachability(self):
  self.opener.open.side_effect = HTTPError(self.catalog.base, 401, 'Sign-in required', {}, None)
  with self.assertRaises(AuthenticationError):
   self.catalog.refresh()
  self.assertEqual(self.status(), {'bridge_status': 'reachable', 'discovery_status': 'sign_in_required'})

 def test_exact_lookup_beyond_picker_limit_preserves_availability(self):
  fixtures = [dict(service('Lightbulb', [char('On')]), uniqueId=f'{n:064x}',
                   serviceName=f'Fixture {n:04d}') for n in range(257)]
  identity = fixtures[-1]['uniqueId']
  self.opener.open.return_value = io.BytesIO(json.dumps(fixtures).encode())
  self.catalog.refresh()
  snapshot = self.catalog.snapshot(identity)
  self.assertTrue(snapshot['available'])
  self.assertFalse(snapshot['complete'])
  self.assertEqual(len(snapshot['items']), 256)
  self.assertNotIn(identity, {item['id'] for item in snapshot['items']})
  self.assertEqual(snapshot['saved_accessory'], {
   'id': identity, 'status': 'available', 'item': describe(fixtures[-1]),
  })
  with patch('accessory_catalog.time.monotonic', return_value=time.monotonic() + 15):
   self.assertNotIn('saved_accessory', self.catalog.snapshot(identity))

 def test_empty_unsupported_and_duplicate_discovery(self):
  identity = 'a' * 64
  cases = (
   ([], 'missing'),
   ([service('Unknown', [char('On')])], 'unsupported'),
   ([service('Lightbulb', [char('On')]), service('Unknown', [char('On')])], 'ambiguous'),
  )
  for fixtures, status in cases:
   with self.subTest(status=status), patch.object(self.catalog, 'request', return_value=fixtures):
    self.catalog.refresh()
    snapshot = self.catalog.snapshot(identity)
    self.assertEqual(snapshot['saved_accessory'], {'id': identity, 'status': status})
    if status == 'ambiguous':
     self.assertTrue(snapshot['items'][0]['ambiguous'])


if __name__=='__main__':unittest.main()
