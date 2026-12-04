"""Settings for Decksmith's read-only monitor keys."""
from functools import lru_cache
import os
from pathlib import Path
import re
import socket
import unicodedata

PROVIDER = 'com.infamous-pattern.system-monitor'
LABELS = {'cpu': 'CPU', 'memory': 'Memory', 'storage': 'Storage', 'network': 'Network',
          'gpu': 'GPU usage', 'vram': 'GPU memory'}
GPU_FILES = {
    'gpu': ('gpu_busy_percent',),
    'vram': ('mem_info_vram_used', 'mem_info_vram_total'),
}
GPU_VENDORS = {'1002': 'AMD', '10de': 'NVIDIA', '8086': 'Intel'}
GPU_TOOLS = {'nvidia': 'nvidia-smi', 'i915': 'xpu-smi', 'xe': 'xpu-smi'}
PCI_DEVICES = Path('/sys/bus/pci/devices')
SOURCES = {'storage': 'Local mount point', 'network': 'Network interface'}
DISPLAYS = {'number': 'Number', 'line': 'Line graph', 'histogram': 'Histogram'}
COLORS = {'default': 'Default', 'white': 'White', 'red': 'Red', 'orange': 'Orange',
          'yellow': 'Yellow', 'green': 'Green', 'blue': 'Blue'}
STYLE_DEFAULTS = {'display': 'number', 'color': 'default', 'bold': False}
DISPLAY_DESCRIPTIONS = {
    'number': 'Current reading',
    'line': 'Trend over the latest 30 samples',
    'histogram': 'How often readings fell into each of five ranges',
}


def is_monitor(binding):
    return bool(binding and binding.get('provider') == PROVIDER)


def monitor_kind(binding):
    if is_monitor(binding) and binding.get('schema') == 1 and binding.get('action') in LABELS:
        return binding['action']
    return None


def style_value(binding, field):
    default = STYLE_DEFAULTS[field]
    return binding['settings'].get(field, default) if monitor_kind(binding) else default


def set_style_value(binding, field, value):
    if value == STYLE_DEFAULTS[field]:
        binding['settings'].pop(field, None)
    else:
        binding['settings'][field] = value


def valid_style(field, value):
    if field == 'bold':
        return type(value) is bool
    choices = DISPLAYS if field == 'display' else COLORS
    return isinstance(value, str) and value in choices


def monitor_display(binding):
    return style_value(binding, 'display')


def set_display(binding, display):
    set_style_value(binding, 'display', display)


def valid_pci_address(address):
    return isinstance(address, str) and bool(re.fullmatch(r'[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]', address))


@lru_cache(maxsize=1)
def pci_gpu_names():
    for path in ('/usr/share/hwdata/pci.ids', '/usr/share/misc/pci.ids', '/usr/share/pci.ids'):
        try:
            lines = Path(path).read_text(encoding='utf-8', errors='replace').splitlines()
        except OSError:
            continue
        names = {}
        vendor = ''
        for line in lines:
            if line and line[0] not in '#\t ':
                vendor = line.split(maxsplit=1)[0]
            if vendor in GPU_VENDORS and re.match(r'^\t[0-9a-f]{4}  ', line):
                name = line[7:].strip()
                if name:
                    names[vendor, line[1:5]] = name
        return names
    return {}


def gpu_tool_available(tool):
    return any(path.is_file() and os.access(path, os.X_OK)
               for path in (Path('/usr/bin') / tool, Path('/usr/local/bin') / tool))


def gpu_driver(device):
    try:
        return (device / 'driver').readlink().name
    except OSError:
        return ''


def gpu_install_hint(address, pci_root=PCI_DEVICES):
    if not valid_pci_address(address):
        return ''
    device = pci_root / address
    try:
        vendor = (device / 'vendor').read_text().strip()
    except OSError:
        return ''
    if vendor == '0x10de':
        has_tool = gpu_tool_available('nvidia-smi')
        if gpu_driver(device) != 'nvidia':
            if has_tool:
                return 'Use the NVIDIA driver for this GPU to enable nvidia-smi readings.'
            return 'Install the NVIDIA driver for this GPU and its matching nvidia-smi utility.'
        if not has_tool:
            return 'Install the nvidia-smi utility that matches your NVIDIA driver.'
    if vendor == '0x8086' and not gpu_tool_available('xpu-smi'):
        return 'Install xpu-smi 2.x and the Intel Level Zero GPU runtime. On Fedora, install the xpu-smi package.'
    return ''


def gpu_sources(kind, pci_root=PCI_DEVICES):
    required_files = GPU_FILES.get(kind, ())
    if not required_files:
        return {}
    available, unavailable = {}, {}
    names = pci_gpu_names()
    for device in sorted(pci_root.glob('*')):
        address = device.name
        if not valid_pci_address(address):
            continue
        try:
            vendor = (device / 'vendor').read_text().strip().removeprefix('0x')
            device_id = (device / 'device').read_text().strip().removeprefix('0x')
            pci_class = (device / 'class').read_text().strip()
        except OSError:
            continue
        if vendor not in GPU_VENDORS:
            continue
        driver = gpu_driver(device)
        if not (pci_class.startswith('0x03')
                or (pci_class.startswith('0x12') and driver in ('amdgpu', 'nvidia', 'xe', 'i915'))):
            continue
        name = names.get((vendor, device_id), device_id)
        if ' [' in name and name.endswith(']'):
            name = name.rsplit(' [', 1)[1][:-1]
        label = f'{GPU_VENDORS[vendor]} {name} · {address}'
        tool = GPU_TOOLS.get(driver)
        if driver == 'amdgpu' and all((device / name).is_file() for name in required_files):
            available[address] = label
        elif tool and gpu_tool_available(tool):
            available[address] = label
        else:
            reason = f'requires {tool}' if tool else 'reading unavailable'
            unavailable[address] = f'{label} · {reason}'
    # Prefer a source with a backend for new keys. Saved choices stay selectable.
    return available | unavailable


def assignment(kind):
    settings = {}
    if kind == 'storage':
        settings['source'] = '/'
    elif kind in GPU_FILES:
        settings['source'] = next(iter(gpu_sources(kind)), '')
    elif kind == 'network':
        try:
            names = sorted(name for _, name in socket.if_nameindex()
                           if name != 'lo' and valid_interface(name))
        except OSError:
            names = []
        settings['source'] = default_interface(names)
    return {'provider': PROVIDER, 'action': kind, 'schema': 1, 'settings': settings}


def default_interface(names):
    try:
        routes = Path('/proc/net/route').read_text().splitlines()[1:]
        for line in routes:
            fields = line.split()
            if len(fields) > 1 and fields[0] in names and fields[1] == '00000000':
                return fields[0]
    except (OSError, UnicodeError):
        pass
    return names[0] if names else 'lo'


def valid_interface(name):
    return bool(re.fullmatch(r'[A-Za-z0-9_.-]{1,15}', name) and name not in ('.', '..'))


def settings_error(binding):
    kind = monitor_kind(binding)
    if kind is None:
        return None
    if not valid_style('display', monitor_display(binding)):
        return 'Choose Number, Line graph or Histogram for the monitor display.'
    if not valid_style('color', style_value(binding, 'color')):
        return 'Choose a monitor color from the list.'
    if not valid_style('bold', style_value(binding, 'bold')):
        return 'Set Bold reading on or off.'
    value = binding['settings'].get('source')
    if kind in GPU_FILES:
        return None if valid_pci_address(value) else 'Choose a GPU.'
    if kind not in SOURCES:
        return None
    if kind == 'storage':
        if (not isinstance(value, str) or not value.startswith('/') or len(value.encode()) > 1024
                or any(unicodedata.category(ch) == 'Cc' for ch in value)):
            return 'Enter an absolute local mount point, such as / or /home.'
    elif not isinstance(value, str) or not valid_interface(value):
        return 'Enter a Linux interface name, such as enp3s0 or wlan0.'
    return None
