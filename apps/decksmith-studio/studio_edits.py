"""Explicit, undoable Studio draft operations."""
from copy import deepcopy
from dataclasses import dataclass

from editor_model import copied_key
from themes import validate_style


def occupied(key):
    return (key['action']['type'] != 'none' or bool(key.get('plugin') or key.get('icon_png'))
            or key['label'].strip().casefold() not in ('empty', ''))


@dataclass
class Transfer:
    keys: dict
    skipped: list
    replaced: list


def plan_transfer(source, source_page, target, target_page, pairs):
    keys, skipped, replaced = {}, [], []
    source_pages, target_pages = source['pages'], target['pages']
    origin = source_pages[source_page]['keys']
    destination = target_pages[target_page]['keys']
    for source_slot, target_slot in pairs:
        if target_slot >= len(destination):
            skipped.append(f'Key {source_slot + 1}: no space on the destination page.')
            continue
        stored = origin[source_slot]
        action = stored['action']
        link = source_pages[action['page']] if action['type'] == 'go_to_page' else None
        before = destination[target_slot]
        try:
            after = copied_key(stored, link, source_pages, target_pages)
        except ValueError as error:
            skipped.append(f'Key {source_slot + 1}: {error}')
            continue
        if before != after:
            keys[target_slot] = after
            if occupied(before):
                replaced.append((target_slot, before['label']))
    return Transfer(keys, skipped, replaced)


def fit_pairs(source, source_page, target, target_page):
    # Preserve the physical row and column. Surface overflow before copying.
    source_columns = 5 if source.get('model') == 'mk2' else 4
    target_columns = 5 if target.get('model') == 'mk2' else 4
    slots = len(target['pages'][target_page]['keys'])
    for index, key in enumerate(source['pages'][source_page]['keys']):
        if occupied(key):
            row, column = divmod(index, source_columns)
            yield index, row * target_columns + column if column < target_columns else slots


def stage_keys(draft, page, keys):
    draft.checkpoint()
    target = draft.data['pages'][page]['keys']
    for slot, key in keys.items():
        target[slot] = deepcopy(key)
    draft.checkpoint()


def style_keys(draft, page, indexes, style):
    validate_style(style)
    keys = {}
    for index in indexes:
        key = deepcopy(draft.data['pages'][page]['keys'][index])
        key.setdefault('appearance', {}).update(style)
        keys[index] = key
    stage_keys(draft, page, keys)


def key_version(draft, page, index, version, previous=None):
    saved_page = draft.origins[page]
    if saved_page is None:
        raise ValueError('This page has never been saved.')
    if version == 'saved':
        source, source_page = draft.saved, saved_page
    else:
        source = previous
        name = draft.saved['pages'][saved_page]['name'].casefold()
        matches = [i for i, item in enumerate(source['pages']) if item['name'].casefold() == name]
        if len(matches) != 1:
            raise ValueError('There is no uniquely matching page in the previous backup.')
        source_page = matches[0]
    key = deepcopy(source['pages'][source_page]['keys'][index])
    if version == 'saved' and key['action']['type'] == 'go_to_page':
        target = key['action']['page']
        if target not in draft.origins:
            raise ValueError('The saved key links to a page deleted from this draft.')
        target = draft.origins.index(target)
        key['action']['page'] = target
        if key.get('follow_page_name'):
            key['label'] = draft.data['pages'][target]['name']
    elif key['action']['type'] == 'go_to_page':
        plan = plan_transfer(source, source_page, draft.data, page, [(index, index)])
        if plan.skipped:
            raise ValueError(plan.skipped[0])
        key = plan.keys.get(index, draft.data['pages'][page]['keys'][index])
    return key


def review(draft):
    rows = []
    saved = draft.saved
    current = draft.data
    if [i for i in draft.origins if i is not None] != sorted(i for i in draft.origins if i is not None):
        rows.append(('Page order', 'Pages reordered'))
    for index, page in enumerate(saved['pages']):
        if index not in draft.origins:
            rows.append((page['name'], 'Page removed'))
    for page, origin in zip(current['pages'], draft.origins, strict=True):
        name = page['name']
        if origin is None:
            rows.append((name, 'New page'))
            continue
        old = saved['pages'][origin]
        if name != old['name']:
            rows.append((name, f'Renamed from {old["name"]}'))
        if any(page.get(field) != old.get(field) for field in ('default', 'application', 'background')):
            rows.append((name, 'Page settings changed'))
        for slot, (before, after) in enumerate(zip(old['keys'], page['keys'], strict=True), 1):
            if after != before:
                summary = (f'{before["label"]} → {after["label"]}' if before['label'] != after['label']
                           else f'{after["label"]} · settings changed')
                rows.append((f'{name} · Key {slot}', summary))
        if old.get('dial_overrides') != page.get('dial_overrides'):
            rows.append((name, 'Page dial settings changed'))
    for field, label in (('theme', 'Layout appearance'), ('dials', 'Shared dials')):
        if current.get(field) != saved.get(field):
            rows.append((label, 'Settings changed'))
    return rows or ([('Layout', 'Layout settings changed')] if draft.dirty else [])


def bindings(item):
    """Stable identifiers only. Display labels can refer to different targets."""
    result = set()
    for field in ('action', 'press'):
        action = item.get(field) or {}
        for key in ('desktop_id', 'target', 'url'):
            if action.get(key):
                result.add((key, action[key]))
    if item.get('rotation') == 'volume':
        result.add(('target', item.get('audio_target', 'system')))
    if item.get('media_player'):
        result.add(('player', item['media_player']))
    for field in ('plugin', 'plugin_rotation', 'plugin_press'):
        binding = item.get(field) or {}
        settings = binding.get('settings') or {}
        if binding.get('provider') == 'com.infamous-pattern.openhomeb':
            if identity := settings.get("accessoryId"):
                result.add(('homebridge', identity))
        elif isinstance(settings.get('source'), str) and settings['source']:
            result.add(('monitor', settings['source']))
    return result
