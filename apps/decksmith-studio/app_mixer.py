"""Live application playback and a shortcut into the current layout draft."""
from concurrent.futures import ThreadPoolExecutor

from gi.repository import Adw, GLib, Gtk

import audio_targets
from audio_monitor import MONITOR
from deck_overview import StudioDialog, caption
from dial_model import effective
from i18n import gettext as tr


class AppMixer(StudioDialog):
    def __init__(self, shell):
        super().__init__(tr('App Mixer'), width=750, height=560)
        self.shell = shell
        self.editor = ed = shell.ed
        self.draft, self.page = ed.draft, ed.page
        self.page_data = self.draft.data['pages'][self.page] if self.draft else None
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.live = {}
        self.available = False
        self.reading = self.writing = False
        self.message = None
        self.volume_timer = 0
        self.pending_volume = None
        self.rows = {}
        self.shown = ((), ())

        self.destination_group = Adw.PreferencesGroup()
        self.body.append(self.destination_group)
        self.destination = Adw.ComboRow(title=tr('Assign to'))
        self.destination_group.add(self.destination)
        self.destination.connect('notify::selected', self.update_destination)
        self.slots = []
        if self.page_data is not None:
            self.slots = [('key', n) for n in range(len(self.page_data['keys']))]
            if ed.device_model == 'plus':
                self.slots.extend(('dial', n) for n in range(len(effective(self.draft.data, self.page))))
            name = getattr(ed.call, 'name', tr('Current Deck'))
            self.destination_group.set_title(GLib.markup_escape_text(
                tr('{deck} · {page}').format(deck=name, page=self.page_data['name'])))
            self.update_slots()
            current = (ed.control_kind, ed.key if ed.control_kind == 'key' else ed.dial_index)
            if current in self.slots:
                self.destination.set_selected(self.slots.index(current))
        else:
            self.destination_group.set_visible(False)

        self.status = caption(tr('Checking playback streams…'))
        self.body.append(self.status)
        self.groups = (Adw.PreferencesGroup(title=tr('Active apps')),
                       Adw.PreferencesGroup(title=tr('Recently active')))
        for group in self.groups:
            group.set_visible(False)
            self.body.append(group)
        self.connect('closed', self.stop)

    def start(self):
        MONITOR.add(self)

    def stop(self, *_):
        MONITOR.remove(self)
        self.cancel_volume()
        self.pool.shutdown(wait=False, cancel_futures=True)

    def update_slots(self):
        current = self.destination.get_selected()
        dials = effective(self.draft.data, self.page)
        labels = [tr('Key {number} · {label}').format(number=n + 1, label=self.page_data['keys'][n]['label'])
                  if kind == 'key' else
                  tr('Dial {number} · {label}').format(number=n + 1, label=dials[n]['label'])
                  for kind, n in self.slots]
        self.destination.set_model(Gtk.StringList.new(labels))
        if current < len(self.slots):
            self.destination.set_selected(current)
        self.update_destination()

    def update_destination(self, *_):
        selected = self.destination.get_selected()
        if selected < len(self.slots):
            hint = (tr('Press to toggle app mute.') if self.slots[selected][0] == 'key' else
                    tr('Turn for volume, press for mute. This page only.'))
            self.destination.set_subtitle(hint)
        for row in self.rows.values():
            row.assign.set_sensitive(self.can_assign())

    def can_assign(self):
        ed = self.editor
        return (not ed.closed and not ed.pending and ed.draft is self.draft and ed.page == self.page
                and self.destination.get_selected() < len(self.slots)
                and self.draft.data['pages'][self.page] is self.page_data)

    def assign(self, target, name):
        if not self.can_assign():
            self.status.set_text(tr('Choose a Deck and page in Studio, then reopen the mixer.'))
            return
        kind, index = self.slots[self.destination.get_selected()]
        self.draft.assign_app_audio(self.page, kind, index, target, name)
        self.shell.navigate('keys')
        select = self.editor.select_key if kind == 'key' else self.editor.select_dial
        select(index)
        self.update_slots()
        self.status.set_text(tr('Assignment staged. Use Save and Apply to update this Deck.'))

    def refresh(self):
        # AudioMonitor sends topology events and reconciles volume/mute while
        # this dialog is open. Coalesce reads if the audio server is busy.
        if self.closed or self.reading or self.writing:
            return
        self.reading = True
        future = self.pool.submit(audio_targets.app_playback)
        future.add_done_callback(lambda result: GLib.idle_add(self.read_complete, result))

    def read_complete(self, future):
        self.reading = False
        if self.closed or self.writing:
            return False
        try:
            self.live = future.result()
            self.available = True
        except Exception:
            # pactl may be disconnected or exceed its bounded command deadline.
            self.live = {}
            self.available = False
        cache = self.shell.recent_audio_apps
        for target, app in self.live.items():
            cache.pop(target, None)
            cache[target] = app['name']
        while len(cache) > 24:
            cache.pop(next(iter(cache)))
        if self.pending_volume:
            target, streams, _ = self.pending_volume
            if self.live.get(target, {}).get('streams') != streams:
                self.cancel_volume()
        self.render_rows()
        return False

    def render_rows(self):
        recent = self.shell.recent_audio_apps
        desired = (tuple(sorted(self.live, key=lambda key: (self.live[key]['name'].casefold(), key))),
                   tuple(key for key in reversed(recent) if key not in self.live))
        if desired != self.shown:
            for group, members in zip(self.groups, self.shown):
                for target in members:
                    group.remove(self.rows[target])
            visible = set(desired[0]) | set(desired[1])
            self.rows = {target: row for target, row in self.rows.items() if target in visible}
            for group, members in zip(self.groups, desired):
                for target in members:
                    if target not in self.rows:
                        self.rows[target] = MixerRow(self, target)
                    group.add(self.rows[target])
                group.set_visible(bool(members))
            self.shown = desired
        for target, row in self.rows.items():
            playing = self.live.get(target)
            row.sync(playing['name'] if playing else recent[target], playing)
        self.status.set_text(self.message or (
            tr('Audio service unavailable.') if not self.available else
            tr('Play audio in an app to see it here.') if not self.live else ''))
        self.status.set_visible(bool(self.status.get_text()))

    def queue_volume(self, target, percent):
        app = self.live.get(target)
        if not app or self.writing or self.closed:
            return
        if self.volume_timer:
            GLib.source_remove(self.volume_timer)
        self.pending_volume = (target, app['streams'], percent)
        self.volume_timer = GLib.timeout_add(170, self.flush_volume)
        self.render_rows()

    def cancel_volume(self):
        if self.volume_timer:
            GLib.source_remove(self.volume_timer)
        self.volume_timer = 0
        self.pending_volume = None

    def flush_volume(self):
        target, streams, percent = self.pending_volume
        self.pending_volume = None
        self.volume_timer = 0
        self.change(target, streams, percent=percent)
        return False

    def toggle_mute(self, target):
        app = self.live.get(target)
        if app and self.pending_volume is None:
            self.change(target, app['streams'], muted=not app['muted'])

    def change(self, target, streams, **value):
        if self.closed or self.writing:
            return
        self.message = None
        self.writing = True
        self.render_rows()
        future = self.pool.submit(audio_targets.set_app_playback, target, streams, **value)
        future.add_done_callback(lambda result: GLib.idle_add(self.write_complete, result))

    def write_complete(self, future):
        self.writing = False
        if self.closed:
            return False
        try:
            future.result()
        except Exception:
            self.message = tr('Could not change playback. Check that the app is still playing and try again.')
        self.refresh()
        return False


class MixerRow(Adw.ActionRow):
    def __init__(self, mixer, target):
        super().__init__(use_markup=False)
        self.mixer, self.target = mixer, target
        self.syncing = False
        self.name = ''
        self.level = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.level.set_size_request(132, -1)
        self.level.set_valign(Gtk.Align.CENTER)
        self.level.connect('value-changed', self.volume_changed)
        self.add_suffix(self.level)
        self.mute = Gtk.Button(valign=Gtk.Align.CENTER)
        self.mute.connect('clicked', lambda *_: mixer.toggle_mute(target))
        self.add_suffix(self.mute)
        self.assign = Gtk.Button(label=tr('Assign'), valign=Gtk.Align.CENTER)
        self.assign.connect('clicked', lambda *_: mixer.assign(target, self.name))
        self.add_suffix(self.assign)

    def volume_changed(self, scale):
        if not self.syncing:
            self.mixer.queue_volume(self.target, round(scale.get_value()))

    def sync(self, name, state):
        self.name = name
        self.set_title(name)
        pending = self.mixer.pending_volume
        editing = pending is not None and pending[0] == self.target
        active = state is not None
        self.level.set_visible(active)
        self.mute.set_visible(active)
        self.level.set_sensitive(active and not self.mixer.writing and (not pending or editing))
        self.mute.set_sensitive(active and not self.mixer.writing and not pending)
        self.assign.set_sensitive(self.mixer.can_assign())
        self.assign.update_property([Gtk.AccessibleProperty.LABEL], [tr('Assign {app}').format(app=name)])
        if not active:
            self.set_subtitle(tr('Inactive'))
            return
        self.syncing = True
        if not editing and not self.mixer.writing:
            self.level.set_value(min(100, state['percent']))
        self.syncing = False
        percent = pending[2] if editing else state['percent']
        volume = tr('{percent}%').format(percent=percent)
        self.set_subtitle(tr('Muted · {volume}').format(volume=volume) if state['muted'] else volume)
        self.level.update_property([Gtk.AccessibleProperty.LABEL], [tr('{app} volume').format(app=name)])
        self.mute.set_icon_name('audio-volume-muted-symbolic' if state['muted'] else 'audio-volume-high-symbolic')
        label = (tr('Unmute {app}') if state['muted'] else tr('Mute {app}')).format(app=name)
        self.mute.set_tooltip_text(label)
        self.mute.update_property([Gtk.AccessibleProperty.LABEL], [label])
