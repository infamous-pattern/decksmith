"""Labels for the Homebridge companion's read-only status observations."""
from i18n import gettext as tr


BRIDGE_LABELS = {
    'unknown': 'Unknown',
    'reachable': 'Reachable',
    'unreachable': 'Unreachable',
    'disabled': 'Disabled',
    'not_configured': 'Not configured',
}
DISCOVERY_LABELS = {
    'waiting': 'Waiting for discovery',
    'ready': 'Ready',
    'stale': 'Waiting for fresh results',
    'unavailable': 'Unavailable',
    'sign_in_required': 'Sign-in required',
    'disabled': 'Disabled',
    'not_configured': 'Not configured',
}


def connection_labels(data):
    if data is None:
        return tr(BRIDGE_LABELS['unknown']), tr(DISCOVERY_LABELS['waiting'])
    connection = data.get('connection')
    has_discovery = (data.get('available') or connection in ('connected', 'device_unavailable')
                     or data.get('device_count', 0) > 0)
    # Earlier companions report only whether the catalogue is fresh.
    if connection in ('disabled', 'not_configured'):
        bridge = discovery = connection
    else:
        bridge = 'reachable' if has_discovery else 'unknown'
        discovery = 'ready' if has_discovery else 'unavailable'
        if connection == 'authentication_required':
            discovery = 'sign_in_required'
    return (tr(BRIDGE_LABELS[data.get('bridge_status', bridge)]),
            tr(DISCOVERY_LABELS[data.get('discovery_status', discovery)]))


def assigned_operation(saved):
    operation = saved['action'].rsplit('.', 1)[-1]
    if operation == 'set':
        return 'on' if saved['settings'].get('targetValue') else 'off'
    if operation == 'brightness':
        return 'level'
    return operation


def replacement_operation(saved, dial):
    """Keep the effect of an existing supported action when its ID changes."""
    action = saved['action']
    settings = saved['settings']
    operation = assigned_operation(saved)
    if saved['schema'] == 2 and set(settings) == {'accessoryId'}:
        supported = ('level',) if dial else ('toggle', 'on', 'off', 'status')
        if operation in supported and action == 'com.infamous-pattern.openhomeb.' + operation:
            return operation
    if saved['schema'] == 1:
        if (not dial and action == 'com.infamous-pattern.openhomeb.set'
                and set(settings) == {'accessoryId', 'characteristicType', 'targetValue'}
                and settings['characteristicType'] == 'On' and type(settings['targetValue']) is bool):
            return operation
        if (dial and action == 'com.infamous-pattern.openhomeb.brightness'
                and set(settings) == {'accessoryId', 'characteristicType', 'turnOnWhenAdjusting'}
                and settings['characteristicType'] == 'Brightness' and settings['turnOnWhenAdjusting'] is False):
            return operation
    return None


def saved_accessory(catalog, identity):
    if (not catalog or not catalog['available']
            or catalog.get('discovery_status', 'ready') != 'ready'
            or catalog.get('bridge_status', 'reachable') != 'reachable'):
        return 'unknown', None
    exact = catalog.get('saved_accessory')
    if exact and exact['id'] == identity:
        return exact['status'], exact.get('item')
    matches = [item for item in catalog['items'] if item['id'] == identity]
    if len(matches) > 1 or (matches and matches[0].get('ambiguous')):
        return 'ambiguous', None
    if matches:
        return 'available', matches[0]
    # A capped legacy response cannot establish absence. The updated companion
    # returns an exact-ID observation for a saved assignment.
    if 'complete' not in catalog and len(catalog['items']) < 256:
        return 'missing', None
    return 'unknown', None


def accessory_label(catalog, saved, selected):
    if saved is None:
        if selected is None:
            return tr('Choose an accessory')
        return tr('Available in discovery') if catalog and catalog['available'] else tr('Availability unknown')
    status, item = saved_accessory(catalog, saved['settings'].get('accessoryId'))
    if status == 'available':
        if assigned_operation(saved) not in item['operations']:
            return tr('Assigned action unavailable')
        return tr('Available in discovery')
    return tr({
        'missing': 'Saved accessory missing from discovery',
        'ambiguous': 'Multiple entries for the saved accessory',
        'unsupported': 'Assigned action unavailable',
        'unknown': 'Availability unknown',
    }[status])
