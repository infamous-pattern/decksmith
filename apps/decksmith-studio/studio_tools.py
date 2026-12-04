"""Focused review, style and inspection dialogs for the current workspace."""
import json

from gi.repository import Adw, Gtk, GLib

from deck_overview import StudioDialog, caption, row
from dial_model import effective
from find_controls import controls
from studio_edits import bindings, key_version, review, stage_keys, style_keys
from themes import BACKGROUNDS, COLORS, SIZES


def group(dialog, title):
    box = Adw.PreferencesGroup(title=GLib.markup_escape_text(title))
    dialog.body.append(box)
    return box


def button(dialog, label, handler):
    item = Gtk.Button(label=label, halign=Gtk.Align.START)
    item.connect('clicked', handler)
    dialog.body.append(item)
    return item


def review_changes(shell):
    ed = shell.ed
    dialog = StudioDialog('Review changes')
    active = getattr(ed.call, 'id', None)
    drafts = [(getattr(ed.call, 'name', 'Current Deck'), ed.draft)]
    if hasattr(shell.owner, 'shelf'):
        drafts.extend((device['name'], view.draft)
                      for device in shell.owner.devices if device['id'] != active
                      if (view := shell.owner.shelf.views.get(device['id'])) and view.draft.dirty)
    changed = False
    for name, draft in drafts:
        changes = review(draft)
        if changes:
            box = group(dialog, name)
            for title, subtitle in changes:
                row(box, title, subtitle)
            changed = True
    if changed:
        dialog.body.prepend(caption('Changes are staged separately for each Deck. Save and Apply saves the Deck open in Studio.'))
        if ed.save_button.get_sensitive():
            def save(*_):
                dialog.close()
                GLib.idle_add(ed.save_button.emit, 'clicked')
            button(dialog, 'Save and Apply this Deck', save).add_css_class('suggested-action')
    else:
        dialog.body.append(caption('There are no unsaved layout changes.'))
    dialog.present(ed)


def bulk_style(shell):
    ed = shell.ed
    draft, page = ed.draft, ed.page
    selected_page = draft.data['pages'][page]
    dialog = StudioDialog('Style keys')
    keys = group(dialog, selected_page['name'])
    selections = []
    for index, key in enumerate(selected_page['keys']):
        toggle = Gtk.CheckButton(active=ed.control_kind == 'key' and index == ed.key, valign=Gtk.Align.CENTER)
        label = f'Key {index + 1} · {key["label"]}'
        toggle.update_property([Gtk.AccessibleProperty.LABEL], [label])
        item = row(keys, label)
        item.add_prefix(toggle)
        item.set_activatable_widget(toggle)
        selections.append(toggle)
    appearance = group(dialog, 'Appearance')
    fields = {}
    for field, title, choices in (('label_color', 'Text color', COLORS), ('background_color', 'Background', BACKGROUNDS),
                                  ('size', 'Text size', SIZES)):
        selector = Adw.ComboRow(title=title, model=Gtk.StringList.new(['Keep current', *(name.title() for name in choices)]))
        fields[field] = (selector, tuple(choices))
        appearance.add(selector)

    def apply(*_):
        indexes = [i for i, toggle in enumerate(selections) if toggle.get_active()]
        style = {field: choices[selector.get_selected() - 1] for field, (selector, choices) in fields.items()
                 if selector.get_selected() > 0}
        if ed.draft is draft and not ed.pending and draft.data['pages'][page] is selected_page:
            style_keys(draft, page, indexes, style)
            ed.rebuild()
            ed.status.set_text('Key styles staged. Use Save and Apply when ready.')
        dialog.close()

    apply_button = button(dialog, 'Stage styles', apply)
    apply_button.add_css_class('suggested-action')

    def sync(*_):
        apply_button.set_sensitive(any(t.get_active() for t in selections)
                                   and any(widget.get_selected() > 0 for widget, _ in fields.values()))

    for toggle in selections:
        toggle.connect('toggled', sync)
    for selector, _ in fields.values():
        selector.connect('notify::selected', sync)
    sync()
    dialog.present(ed)


def page_reason(shell):
    ed, status = shell.ed, shell.status
    draft = ed.draft
    active = status.get('active_page')
    live = status.get('layout') == ed.device_layout and status.get('connected')
    valid = live and type(active) is int and 0 <= active < len(draft.saved['pages'])
    browsing = draft.data['pages'][ed.page]
    focus = status.get('automatic_pages') or {}
    app = focus.get('application')
    names = shell.search_vocab()[0]
    dialog = StudioDialog('Why this page?', height=310)
    box = group(dialog, 'Pages')
    row(box, 'Open in Studio', browsing['name'])
    row(box, 'Active on Deck', draft.saved['pages'][active]['name'] if valid else 'Unavailable')
    if browsing.get('application'):
        identity = browsing['application']
        row(box, 'Application assigned to this page', names.get(identity, identity))
    if not focus.get('available'):
        detail = 'Foreground application detection is unavailable.'
    elif app and valid and draft.saved['pages'][active].get('application') == app:
        detail = f'{names.get(app, app)} matches the active page’s saved rule.'
    elif app:
        detail = f'{names.get(app, app)} does not match the active page’s saved rule.'
    else:
        detail = 'There is no foreground application match. A Deck may also switch pages through a navigation key.'
    row(box, 'Automatic page switching', detail)
    if valid and active in draft.origins and draft.origins[ed.page] != active:
        def open_page(*_):
            dialog.close()
            ed.page = draft.origins.index(active)
            ed.rebuild()
            shell.navigate('keys')
        button(dialog, 'Open active page in Studio', open_page)
    dialog.present(ed)


def item_for(choice, layout):
    if choice.kind == 'dial':
        return effective(layout, choice.page)[choice.index]
    return layout['pages'][choice.page]['keys'][choice.index]


def live_map(shell):
    ed = shell.ed
    vocab = shell.search_vocab()
    dialog = StudioDialog('Quick control map')
    note = caption('Loading the Decks’ active pages…')
    dialog.body.append(note)
    dialog.present(ed)

    def loaded(profiles, unavailable):
        for device, layout, session in profiles:
            page = session.get('page')
            valid = session.get('connected') and type(page) is int and 0 <= page < len(layout['pages'])
            subtitle = layout['pages'][page]['name'] if valid else 'Active page unavailable'
            box = group(dialog, device['name'] + ' · ' + subtitle)
            if valid:
                shown = {(choice.kind, choice.index): choice for choice in controls(device, layout, *vocab)
                         if choice.page == page}
                for kind, slot_group in (('key', layout['pages'][page]['keys']),
                                         ('dial', effective(layout, page) if device['model'] == 'plus' else [])):
                    for index, slot in enumerate(slot_group):
                        choice = shown.get((kind, index))
                        summary = slot['label'] if choice else 'Empty'
                        details = ' · '.join(choice.details) if choice else ''
                        row(box, f'{kind.title()} {index+1} · {summary}', details)
        note.set_label('Saved controls on each Deck’s active page.' if profiles else 'Active pages are unavailable.')
        if unavailable and profiles:
            note.set_label(note.get_label() + ' Some profiles could not be read.')

    if hasattr(shell.owner, 'control_search_sources'):
        devices = list(shell.owner.devices)
        shell.load_studio_data(dialog, lambda: shell.read_live_profiles(devices), loaded)
    else:
        device, _, _ = shell.studio_profiles()[0][0]
        status = shell.status
        loaded([(device, ed.draft.saved, dict(status, page=status.get('active_page')))], False)


def where_used(shell):
    ed = shell.ed
    vocab = shell.search_vocab()
    current = (effective(ed.draft.data, ed.page)[ed.dial_index] if ed.control_kind == 'dial'
               else ed.draft.data['pages'][ed.page]['keys'][ed.key])
    targets = bindings(current)
    dialog = StudioDialog('Where used')
    note = caption('Loading profiles…' if targets else 'This control has no specific target to look up.')
    dialog.body.append(note)

    def loaded(snapshots, unavailable):
        count = 0
        for device, layout, _ in snapshots:
            options = [choice for choice in controls(device, layout, *vocab)
                       if targets & bindings(item_for(choice, layout))]
            if not options:
                continue
            box = group(dialog, device['name'])
            for choice in options:
                subtitle = f'{choice.page_name} · {choice.position}'
                if choice.details:
                    subtitle += ' · ' + ' · '.join(choice.details)
                def open_control(choice=choice):
                    dialog.close()
                    GLib.idle_add(lambda: shell.open_found(choice, vocab) or False)
                row(box, choice.label, subtitle, open_control)
                count += 1
        text = f'{count} assignment(s) with the same target.' if count else 'No matching controls.'
        note.set_label(text + (f' {unavailable} Deck profile(s) unavailable.' if unavailable else ''))

    dialog.present(ed)
    if targets:
        shell.load_studio_profiles(dialog, loaded)


def key_history(shell):
    ed = shell.ed
    draft, page, index = ed.draft, ed.page, ed.key
    dialog = StudioDialog('Key history', height=390)
    box = group(dialog, f'{draft.data["pages"][page]["name"]} · Key {index + 1}')

    def describe(key):
        from find_controls import action_details, plugin_details
        info = plugin_details(key.get('plugin')) or action_details(key['action'], *shell.search_vocab())
        return f'{key["label"]} · ' + (' · '.join(info) if info else 'No action')

    def show_version(label, version, layout=None):
        try:
            key = key_version(draft, page, index, version, layout)
        except (ValueError, KeyError, TypeError, IndexError) as error:
            row(box, label, str(error))
            return
        if key == draft.data['pages'][page]['keys'][index]:
            row(box, label, describe(key))
            return

        def restore():
            if ed.draft is draft and not ed.pending and ed.page == page and ed.key == index:
                stage_keys(draft, page, {index: key})
                ed.rebuild()
                ed.status.set_text('Key version staged. Use Save and Apply when ready.')
            dialog.close()

        item = row(box, label, describe(key))
        restore_button = Gtk.Button(label='Stage restore', valign=Gtk.Align.CENTER)
        restore_button.connect('clicked', lambda *_: restore())
        item.add_suffix(restore_button)

    row(box, 'Current draft', describe(draft.data['pages'][page]['keys'][index]))
    show_version('Last saved', 'saved')
    previous = button(dialog, 'Load previous backup', lambda *_: load())

    def load():
        previous.set_sensitive(False)
        call = ed.call

        def loaded(result):
            if not dialog.closed and ed.draft is draft:
                show_version('Previous backup', 'previous', json.loads(result[0]))

        ed.request(lambda: call('GetPreviousLayout'), loaded, 'No verified previous layout is available.')
    dialog.present(ed)


def rehearse(shell):
    ed = shell.ed
    dialog = StudioDialog('Rehearse layout', height=440)
    device = {'id': getattr(ed.call, 'id', ''), 'name': getattr(ed.call, 'name', 'Current Deck'), 'model': ed.device_model}
    layout = ed.draft.data
    options = [item for item in controls(device, layout, *shell.search_vocab()) if item.page == ed.page]
    if not options:
        dialog.body.append(caption('Assign an action or monitor to a control to rehearse this page.'))
        dialog.present(ed)
        return
    dialog.body.append(caption('Choose a control and a condition to preview what Decksmith would do.'))
    box = group(dialog, layout['pages'][ed.page]['name'])
    choices = Adw.ComboRow(title='Control', model=Gtk.StringList.new([f'{item.position} · {item.label}' for item in options]))
    index = ed.dial_index if ed.control_kind == 'dial' else ed.key
    choices.set_selected(next((i for i, c in enumerate(options) if (c.kind, c.index) == (ed.control_kind, index)), 0))
    box.add(choices)
    condition = Adw.ComboRow(title='Condition', model=Gtk.StringList.new(['Ready', 'Auto-Lock engaged',
                           'Deck disconnected', 'Homebridge unavailable']))
    box.add(condition)
    gesture = Adw.ComboRow(title='Gesture', model=Gtk.StringList.new(['Turn', 'Press']))
    box.add(gesture)
    result = row(box, 'Expected behavior')

    def update(*_):
        choice = options[choices.get_selected()]
        item = item_for(choice, layout)
        homebridge = any(key == 'homebridge' for key, _ in bindings(item))
        mode = condition.get_selected()
        summary = ' · '.join(choice.details) if choice.details else 'This control has no action.'
        gesture.set_visible(choice.kind == 'dial')
        if choice.kind == 'dial':
            from find_controls import action_details, plugin_details
            turn = gesture.get_selected() == 0
            dial_binding = item.get('plugin_rotation' if turn else 'plugin_press')
            homebridge = any(key == 'homebridge' for key, _ in bindings({'plugin': dial_binding}))
            names, labels, targets = shell.search_vocab()
            if turn and item['rotation'] == 'volume':
                target = item.get('audio_target', 'system')
                summary = 'Adjust volume · ' + targets.get(target, target)
            elif turn and item['rotation'] == 'brightness':
                summary = 'Adjust Deck brightness'
            elif turn and item['rotation'] in ('monitor_brightness', 'night_light_warmth', 'desktop_zoom'):
                from display_controls import ROTATIONS
                summary = ROTATIONS[item['rotation']][1]
            else:
                info = plugin_details(dial_binding) or (action_details(item['press'], names, labels, targets) if not turn else ())
                summary = ' · '.join(info) if info else 'This gesture has no action.'
        if mode == 1:
            summary = 'Auto-Lock holds actions until the session unlocks.'
        elif mode == 2:
            summary = 'A disconnected Deck cannot send this input.'
        elif mode == 3 and homebridge:
            summary = 'Homebridge actions are unavailable until the bridge is reachable.'
        elif choice.kind == 'key' and item.get('plugin'):
            if homebridge:
                summary = 'Homebridge · ' + summary.removeprefix('Homebridge · ')
            else:
                summary += ' · Display updates on the Deck.'
        result.set_subtitle(summary)

    for selector in (choices, condition, gesture):
        selector.connect('notify::selected', update)
    update()
    dialog.present(ed)
