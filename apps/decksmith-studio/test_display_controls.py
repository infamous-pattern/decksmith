"""Regression tests for the GNOME adapter and saved monitor identity."""
import unittest
from unittest.mock import Mock, patch

from display_controls import DisplayControls, Unavailable, action_valid, monitor_id
from shared_builtin import execute as execute_builtin
from system_controls import Controls


LG = ('DP-3', 'LG', 'UltraGear', 'test-display-one')
SECOND = ('DP-4', 'LG', 'UltraGear', 'test-display-two')


class MemorySettings:
    def __init__(self, values):
        self.values = values

    def get_uint(self, key):
        return self.values[key]

    get_double = get_uint
    get_boolean = get_uint

    def set_uint(self, key, value):
        self.values[key] = value
        return True

    set_double = set_uint
    set_boolean = set_uint

    def is_writable(self, key):
        return key in self.values


class FakeSession(Controls):
    def __init__(self, *, gnome=True, night_light=True):
        super().__init__()
        self.gnome = gnome
        self.night_light = night_light
        self.outputs = [LG, SECOND]
        self.brightness = {'DP-3': 100, 'DP-4': 150}
        self.writes = []
        self.events = []
        self.settings = {
            'org.gnome.settings-daemon.plugins.color': MemorySettings({'night-light-temperature': 4000}),
            'org.gnome.desktop.a11y.applications': MemorySettings({'screen-magnifier-enabled': False}),
            'org.gnome.desktop.a11y.magnifier': MemorySettings({'mag-factor': 2.0}),
        }

    def setting(self, schema):
        return self.settings[schema]

    def call(self, system, name, path, iface, method, args=None, timeout=1500):
        if method == 'NameHasOwner':
            return (self.gnome,)
        if method == 'GetCurrentState':
            return (35, [(identity, [], {'display-name': f'Test monitor {index + 1}'})
                         for index, identity in enumerate(self.outputs)], [], {})
        if method == 'SetBacklight':
            self.authorize()
            generation, connector, value = args.unpack()
            assert generation == 14, 'The display-layout revision is not the backlight revision'
            self.brightness[connector] = value
            self.writes.append((connector, value))
            return ()
        raise AssertionError(method)

    def prop(self, system, name, path, iface, key):
        self.events.append(key)
        if key == 'NightLightSupported':
            return self.night_light
        if key == 'Backlight':
            return (14, [{'connector': connector, 'active': True, 'min': 10, 'max': 210, 'value': value}
                         for connector, value in self.brightness.items()])
        raise AssertionError(key)

    def color(self, key):
        return {'NightLightActive': True, 'DisabledUntilTomorrow': False}[key]


class DisplayControlsTests(unittest.TestCase):
    def setUp(self):
        source = Mock()
        source.lookup.return_value.has_key.return_value = True
        lookup = patch('display_controls.Gio.SettingsSchemaSource.get_default', return_value=source)
        lookup.start()
        self.addCleanup(lookup.stop)

    def test_reads_capabilities_and_applies_only_to_bound_monitor(self):
        session = FakeSession()
        display = DisplayControls(session)
        token = monitor_id(LG)
        self.assertEqual(display.capabilities(), {
            'monitors': {token: 'Test monitor 1 (DP-3)', monitor_id(SECOND): 'Test monitor 2 (DP-4)'},
            'warmth': True, 'zoom': True})
        self.assertEqual(display.status('display:brightness:' + token)['text'], '45%')
        action = {'type': 'display', 'control': 'brightness', 'target': token, 'amount': 5}
        execute_builtin(action, None, None, controls=session, grant=lambda: session.events.append('grant'))
        self.assertEqual(session.writes, [('DP-3', 110)])
        self.assertEqual(session.events[-2:], ['Backlight', 'grant'])
        display.execute({**action, 'control': 'brightness_preset', 'amount': 30})
        self.assertEqual(session.brightness, {'DP-3': 70, 'DP-4': 150})
        self.assertEqual(display.status('display:brightness:' + token)['text'], '30%')

    def test_no_retarget_on_same_connector_and_no_write_after_revoke(self):
        session = FakeSession()
        token = monitor_id(LG)
        action = {'type': 'display', 'control': 'brightness', 'target': token, 'amount': -5}
        def revoke():
            raise ValueError('Stale action scope')
        with self.assertRaisesRegex(ValueError, 'Stale action scope'):
            execute_builtin(action, None, None, controls=session, grant=revoke)
        session.outputs[0] = ('DP-3', 'LG', 'UltraGear', 'new-monitor')
        with self.assertRaises(Unavailable):
            DisplayControls(session).execute(action)
        self.assertEqual(session.writes, [])

    def test_warmth_preserves_schedule_and_zoom_preserves_enabled_state_on_adjust(self):
        session = FakeSession()
        display = DisplayControls(session)
        with patch('display_controls.Gio.Settings.sync'):
            display.execute({'type': 'display', 'control': 'warmth', 'amount': 2})
            self.assertEqual(display.status('display:warmth')['text'], '3800 K')
            display.execute({'type': 'display', 'control': 'zoom', 'amount': 3})
            self.assertEqual(display.status('display:zoom')['text'], 'Off')
            display.execute({'type': 'display', 'control': 'zoom_toggle', 'amount': 0})
            self.assertEqual(display.status('display:zoom')['text'], '2.3x')
        self.assertEqual(session.settings['org.gnome.settings-daemon.plugins.color'].values,
                         {'night-light-temperature': 3800})

    def test_missing_or_unsupported_capabilities_and_invalid_settings(self):
        session = FakeSession(gnome=False)
        session.outputs.clear()
        self.assertEqual(DisplayControls(session).capabilities(),
                         {'monitors': {}, 'warmth': False, 'zoom': False})
        self.assertFalse(DisplayControls(FakeSession(night_light=False)).capabilities()['warmth'])
        self.assertFalse(action_valid({'type': 'display', 'control': 'brightness',
                                       'target': 'DP-3', 'amount': 5}))
        self.assertFalse(action_valid({'type': 'display', 'control': 'zoom_toggle', 'amount': True}))
        self.assertFalse(action_valid({'type': 'display', 'control': 'warmth',
                                       'target': monitor_id(LG), 'amount': 5}))


if __name__ == '__main__':
    unittest.main()
