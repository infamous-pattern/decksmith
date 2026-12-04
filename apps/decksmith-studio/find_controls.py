"""Search one snapshot of the controls shown by Studio's saved profiles and drafts."""
from dataclasses import dataclass
import unicodedata
from urllib.parse import urlsplit

from gi.repository import Adw, Gdk, Gtk, Pango

from dial_model import defaults
from i18n import gettext as tr
from system_monitors import LABELS as MONITORS, monitor_kind


def normalized(value):
    return unicodedata.normalize('NFKC', value).casefold()


@dataclass(frozen=True)
class Control:
    device: str
    deck: str
    page: int
    page_name: str
    kind: str
    index: int
    label: str
    details: tuple[str, ...]

    @property
    def position(self):
        caption = tr('Dial {number}') if self.kind == 'dial' else tr('Key {number}')
        return caption.format(number=self.index + 1)

    @property
    def breadcrumb(self):
        return f'{self.deck} › {self.page_name} › {self.position}'


def action_details(action, names, labels, targets):
    kind = action.get('type', 'none')
    if kind == 'none':
        return ()
    if kind == 'display':
        from display_controls import key_label
        return (tr('Display controls'), key_label(action))
    details = [labels.get(kind, kind.replace('_', ' '))]
    desktop = action.get('desktop_id')
    if desktop:
        details.extend((names.get(desktop, desktop.removesuffix('.desktop')), desktop))
    target = action.get('target')
    if target:
        details.append(targets.get(target, target))
    if kind == 'open_website':
        try:
            host = urlsplit(action.get('url', '')).hostname
        except ValueError:
            host = None
        if host:
            details.append(host)
    if kind == 'system' and action.get('command'):
        from system_controls import LABELS
        details.append(LABELS.get(action['command'], action['command']))
    return tuple(dict.fromkeys(details))


def plugin_details(binding):
    if not binding:
        return ()
    kind = monitor_kind(binding)
    if kind:
        aliases = {'memory': 'RAM', 'vram': 'VRAM'}
        return tuple(filter(None, (MONITORS[kind], aliases.get(kind), binding['settings'].get('source'))))
    if binding.get('provider') == 'com.infamous-pattern.openhomeb':
        operation = binding.get('action', '').rsplit('.', 1)[-1]
        return (tr('Homebridge'), operation.replace('_', ' '))
    return (tr('Plugin'),)


def media_details(control):
    player = control.get('media_player')
    return (player.removeprefix('org.mpris.MediaPlayer2.'),) if player else ()


def controls(device, layout, names, labels, targets):
    result = []
    shared = (layout.get('dials') or defaults(layout)) if device['model'] == 'plus' else ()
    for page_index, page in enumerate(layout['pages']):
        context = (device['id'], device['name'], page_index, page['name'])
        for index, key in enumerate(page['keys']):
            details = plugin_details(key.get('plugin')) or action_details(key['action'], names, labels, targets)
            details += media_details(key)
            if details or normalized(key['label']).strip() not in ('empty', '', f'key {index+1}'):
                result.append(Control(*context, 'key', index, key['label'], details))
        if shared:
            overrides = page.get('dial_overrides') or (None,) * 4
            for index, default in enumerate(shared):
                dial = overrides[index] or default
                details = action_details(dial['press'], names, labels, targets) + media_details(dial)
                details += plugin_details(dial.get('plugin_rotation')) + plugin_details(dial.get('plugin_press'))
                if dial['rotation'] == 'volume':
                    target = dial.get('audio_target', 'system')
                    details += (tr('Audio volume'), targets.get(target, target))
                elif dial['rotation'] == 'brightness':
                    details += (tr('Device brightness'),)
                else:
                    from display_controls import ROTATIONS
                    if dial['rotation'] in ROTATIONS:
                        details += (tr('Display controls'), ROTATIONS[dial['rotation']][1])
                if details:
                    result.append(Control(*context, 'dial', index, dial['label'], tuple(dict.fromkeys(details))))
    return result


def matches(choices, query, active_device):
    tokens = normalized(query).split()
    if not tokens:
        return []
    ranked = []
    for choice in choices:
        label = normalized(choice.label)
        text = normalized(' '.join((choice.label, choice.breadcrumb, *choice.details)))
        if all(token in text for token in tokens):
            score = 10 * sum(token in label for token in tokens)
            score += 6 * (normalized(choice.page_name) in tokens) + (choice.device == active_device)
            ranked.append((score, choice))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [choice for _, choice in ranked]


class FindControls(Adw.Dialog):
    def __init__(self, active, choices, open_control):
        super().__init__(title=tr('Find Anything'), content_width=590, content_height=480)
        self.active = active
        self.choices = list(choices)
        self.open_control = open_control
        self.loading = False
        self.unavailable = 0
        self.closed = False
        self.connect('closed', self.closed_dialog)
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar())
        self.set_child(toolbar)
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        toolbar.set_content(content)
        for side in ('start', 'end', 'top', 'bottom'):
            getattr(content, f'set_margin_{side}')(16)
        self.search = Gtk.SearchEntry(placeholder_text=tr('Search labels, actions, pages, and Decks'))
        content.append(self.search)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        content.append(scroll)
        self.rows = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.rows.add_css_class('boxed-list')
        scroll.set_child(self.rows)
        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.add_css_class('dim-label')
        content.append(self.status)
        self.rows.connect('row-activated', self.activate_row)
        self.search.connect('search-changed', self.filter)
        self.search.connect('activate', self.activate_match)
        keys = Gtk.EventControllerKey()
        keys.connect('key-pressed', self.focus_results)
        self.search.add_controller(keys)
        self.filter()

    def closed_dialog(self, *_):
        self.closed = True

    def filter(self, *_):
        while (row := self.rows.get_first_child()) is not None:
            self.rows.remove(row)
        query = self.search.get_text().strip()
        found = matches(self.choices, query, self.active)
        for choice in found[:60]:
            row = Adw.ActionRow(title=choice.label or choice.position, subtitle=choice.breadcrumb,
                                use_markup=False, activatable=True, title_lines=1, subtitle_lines=1)
            row.choice = choice
            detail = ' · '.join(choice.details)
            if detail:
                label = Gtk.Label(label=detail, ellipsize=Pango.EllipsizeMode.END, max_width_chars=20)
                label.add_css_class('dim-label')
                row.add_suffix(label)
            row.add_suffix(Gtk.Image.new_from_icon_name('go-next-symbolic'))
            row.set_tooltip_text(f'{choice.breadcrumb}\n{detail}' if detail else choice.breadcrumb)
            self.rows.append(row)
        if self.loading:
            status = tr('Searching other Decks…')
        elif self.unavailable:
            status = tr('Some Decks are unavailable. Showing results from the profiles Studio could read.')
        elif not query:
            status = tr('Find a key or dial across your Decks.')
        elif not found:
            status = tr('No matching keys or dials.')
        elif len(found) > 60:
            status = tr('More results are available. Narrow your search to find a specific control.')
        else:
            status = ''
        self.status.set_text(status)
        self.status.set_visible(bool(status))

    def activate_match(self, *_):
        self.filter()
        row = self.rows.get_row_at_index(0)
        if row:
            self.activate_row(self.rows, row)

    def focus_results(self, _controller, key, _code, _state):
        if key == Gdk.KEY_Down:
            row = self.rows.get_row_at_index(0)
            if row:
                self.rows.select_row(row)
                return row.grab_focus()
        return False

    def activate_row(self, _list, row):
        self.close()
        self.open_control(row.choice)
