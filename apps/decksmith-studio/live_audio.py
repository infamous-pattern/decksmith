"""Present an observed reading only for the active, applied control."""

def selected_audio(status, token, device, page, kind, index, dirty):
    audio = status.get('live_audio')
    if (not audio or not token or not device or status.get('id') != device
            or dirty or page is None or status.get('active_page') != page
            or not status.get('connected') or not status.get('input_ready')
            or not status.get('display_ready') or status.get('unavailable')
            or (status.get('auto_lock') or {}).get('locked')):
        return None
    if (audio['revision'] != token.get('revision')
            or any(status.get(key) != token.get(key)
                   for key in ('runtime', 'connection', 'binding'))):
        return None
    readings = audio['dials' if kind == 'dial' else 'keys']
    slot = str(index)
    if slot not in readings:
        return None
    state = readings[slot]
    if state is None:
        return 'Target unavailable'
    value = f"{state['percent']}%"
    return f'{value} · Muted' if state['muted'] else value
