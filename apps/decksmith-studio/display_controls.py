"""Discover and change display controls through the current GNOME session."""
from hashlib import sha256
import json
import re

from gi.repository import Gio, GLib

MUTTER = 'org.gnome.Mutter.DisplayConfig'
DISPLAY_PATH = '/org/gnome/Mutter/DisplayConfig'
COLOR_SCHEMA = 'org.gnome.settings-daemon.plugins.color'
A11Y_SCHEMA = 'org.gnome.desktop.a11y.applications'
ZOOM_SCHEMA = 'org.gnome.desktop.a11y.magnifier'
TEMPERATURE = 'night-light-temperature'
ZOOM_ENABLED = 'screen-magnifier-enabled'
ZOOM_FACTOR = 'mag-factor'
ROTATIONS = {
    'monitor_brightness': ('brightness', 'Monitor brightness'),
    'night_light_warmth': ('warmth', 'Night Light warmth'),
    'desktop_zoom': ('zoom', 'Desktop zoom'),
}
KEY_CHOICES = (
    ('Monitor brightness up', 'brightness', 5),
    ('Monitor brightness down', 'brightness', -5),
    ('Set monitor brightness', 'brightness_preset', 30),
    ('Night Light warmer', 'warmth', 2),
    ('Night Light cooler', 'warmth', -2),
    ('Toggle desktop zoom', 'zoom_toggle', 0),
    ('Zoom in', 'zoom', 2),
    ('Zoom out', 'zoom', -2),
)


def target_valid(target):
    return isinstance(target, str) and re.fullmatch(r'[0-9a-f]{64}', target) is not None


def action_valid(action):
    if not isinstance(action, dict) or action.get('type') != 'display':
        return False
    control, amount = action.get('control'), action.get('amount')
    if type(amount) is not int:
        return False
    fields = {'type', 'control', 'amount'}
    relative = amount != 0 and -20 <= amount <= 20
    if control in ('brightness', 'brightness_preset'):
        return set(action) == fields | {'target'} and target_valid(action.get('target')) and (
            relative if control == 'brightness' else 1 <= amount <= 100)
    if set(action) != fields:
        return False
    if control == 'zoom_toggle':
        return amount == 0
    return control in ('warmth', 'zoom') and relative


def key_label(action):
    control = action.get('control')
    amount = action.get('amount', 0)
    return next((label for label, kind, step in KEY_CHOICES
                 if kind == control and (kind == 'brightness_preset' or (step < 0) == (amount < 0))),
                'Display control')


def monitor_id(identity):
    # Bind to the observed connector and display identity. Identifiers exported
    # in a profile contain neither an EDID serial nor a device/bus path.
    return sha256(json.dumps(identity, separators=(',', ':')).encode()).hexdigest()


def state(available=False, active=False, text='Unavailable'):
    return {'available': available, 'active': active, 'text': text}


def clean_name(value):
    return ''.join(c for c in value if c.isprintable())[:80]


class Unavailable(ValueError):
    pass


class DisplayControls:
    def __init__(self, controls):
        self.controls = controls

    def monitors(self):
        serial, outputs = self.controls.prop(False, MUTTER, DISPLAY_PATH, MUTTER, 'Backlight')
        physical = self.controls.call(False, MUTTER, DISPLAY_PATH, MUTTER, 'GetCurrentState')[1]
        identities = {}
        for identity, _modes, properties in physical:
            connector, vendor, product, _serial = identity
            name = properties.get('display-name') or product or vendor or connector
            if connector in identities:
                raise Unavailable('Ambiguous monitor')
            identities[connector] = (monitor_id(identity), clean_name(name))
        result = {}
        for output in outputs:
            connector = output.get('connector')
            low, high, value = (output.get(key) for key in ('min', 'max', 'value'))
            if (connector not in identities or output.get('active') is not True
                    or not all(type(v) is int for v in (low, high, value))
                    or not low <= value <= high or high <= low):
                continue
            token, name = identities[connector]
            if token in result:
                raise Unavailable('Ambiguous backlight')
            result[token] = (connector, name, low, high, value)
        return serial, result

    def gnome_settings(self, schema_name, key):
        connection = self.controls
        has_gnome = connection.call(False, 'org.freedesktop.DBus', '/org/freedesktop/DBus',
            'org.freedesktop.DBus', 'NameHasOwner', GLib.Variant('(s)', ('org.gnome.Shell',)))[0]
        source = Gio.SettingsSchemaSource.get_default()
        schema = source.lookup(schema_name, True) if source else None
        if not (has_gnome and schema and schema.has_key(key)):
            raise Unavailable('Setting unavailable')
        setting = connection.setting(schema_name)
        if not setting.is_writable(key):
            raise Unavailable('Setting is managed')
        return setting

    def warmth(self):
        setting = self.gnome_settings(COLOR_SCHEMA, TEMPERATURE)
        if not self.controls.prop(False, MUTTER, DISPLAY_PATH, MUTTER, 'NightLightSupported'):
            raise Unavailable('Night Light unavailable')
        active = self.controls.color('NightLightActive') and not self.controls.color('DisabledUntilTomorrow')
        return setting, active

    def zoom(self):
        enabled = self.gnome_settings(A11Y_SCHEMA, ZOOM_ENABLED)
        factor = self.gnome_settings(ZOOM_SCHEMA, ZOOM_FACTOR)
        return enabled, factor

    def status(self, command, monitors=None):
        if command == 'display:warmth':
            setting, active = self.warmth()
            return state(True, active, f'{setting.get_uint(TEMPERATURE)} K')
        if command == 'display:zoom':
            enabled, factor = self.zoom()
            active = enabled.get_boolean(ZOOM_ENABLED)
            return state(True, active, f'{factor.get_double(ZOOM_FACTOR):g}x' if active else 'Off')
        prefix = 'display:brightness:'
        if command.startswith(prefix) and target_valid(command[len(prefix):]):
            if monitors is None:
                monitors = self.monitors()[1]
            output = monitors.get(command[len(prefix):])
            if output:
                _, _, low, high, value = output
                return state(True, True, f'{round((value - low) * 100 / (high - low))}%')
        return state()

    def capabilities(self):
        try:
            monitors = {token: f'{row[1]} ({row[0]})' for token, row in self.monitors()[1].items()}
        except (GLib.Error, Unavailable, ValueError):
            monitors = {}
        available = {'monitors': monitors}
        for name in ('warmth', 'zoom'):
            try:
                available[name] = self.status(f'display:{name}')['available']
            except (GLib.Error, Unavailable, ValueError):
                available[name] = False
        return available

    def execute(self, action):
        if not action_valid(action):
            raise ValueError('Unsupported built-in')
        control, amount = action['control'], action['amount']
        if control in ('brightness', 'brightness_preset'):
            self.adjust_brightness(action['target'], amount, control == 'brightness_preset')
            return
        try:
            if control == 'warmth':
                setting, _ = self.warmth()
                value = min(6500, max(1700, setting.get_uint(TEMPERATURE) - amount * 100))
                write = lambda: setting.set_uint(TEMPERATURE, value)
            else:
                enabled, factor = self.zoom()
                if control == 'zoom_toggle':
                    value = not enabled.get_boolean(ZOOM_ENABLED)
                    write = lambda: enabled.set_boolean(ZOOM_ENABLED, value)
                else:
                    value = round(min(8.0, max(1.0, factor.get_double(ZOOM_FACTOR) + amount / 10)), 1)
                    write = lambda: factor.set_double(ZOOM_FACTOR, value)
        except (GLib.Error, Unavailable) as error:
            raise Unavailable('Display control unavailable') from error
        self.controls.authorize()
        if not write():
            raise ValueError('Display setting denied')
        Gio.Settings.sync()


    def adjust_brightness(self, target, amount, preset):
        try:
            generation, outputs = self.monitors()
            selected = outputs.get(target)
        except (GLib.Error, Unavailable) as error:
            raise Unavailable('Display control unavailable') from error
        if selected is None:
            raise Unavailable('Display control unavailable')
        connector, _, low, high, value = selected
        base = low if preset else value
        delta = round((high - low) * amount / 100)
        if not preset and delta == 0:
            delta = 1 if amount > 0 else -1
        next_value = min(high, max(low, base + delta))
        if next_value != value:
            # Mutter uses the backlight generation to reject a stale connector
            # after hotplug. Keep a failed acknowledgement out of discovery errors.
            self.controls.call(False, MUTTER, DISPLAY_PATH, MUTTER, 'SetBacklight',
                               GLib.Variant('(usi)', (generation, connector, next_value)))


def discover():
    from system_controls import Controls
    return DisplayControls(Controls()).capabilities()
