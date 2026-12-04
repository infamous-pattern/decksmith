"""Capability and target rows shared by key and dial assignments."""
from gi.repository import Adw, Gtk


class DisplayPicker(Adw.ComboRow):
    def __init__(self, changed):
        super().__init__(title='Monitor')
        self.ids = ()
        self.update = False
        self.connect('notify::selected', self.selected, changed)

    def selected(self, _row, _param, changed):
        index = self.get_selected()
        if not self.update and 0 < index < len(self.ids):
            changed(self.ids[index])

    def sync(self, monitors, target):
        if monitors is None:
            subtitle = 'Checking GNOME for monitor brightness controls…'
        elif target and target not in monitors:
            subtitle = 'Saved monitor unavailable. Reconnect it or choose another monitor.'
        elif not monitors:
            subtitle = 'GNOME does not expose brightness for an active display.'
        else:
            subtitle = 'Monitor brightness'
        monitors = dict(monitors or {})
        if target and target not in monitors:
            monitors[target] = 'Saved monitor · unavailable'
        ids = (None, *monitors)
        labels = ['Choose a monitor', *monitors.values()]
        self.set_subtitle(subtitle)
        self.update = True
        if ids != self.ids or labels != [self.get_model().get_string(i) for i in range(len(ids))]:
            self.ids = ids
            self.set_model(Gtk.StringList.new(labels))
        self.set_selected(ids.index(target) if target in ids else 0)
        self.set_sensitive(any(key != target for key in monitors))
        self.update = False


def sync_rows(picker, note, capabilities, control, target=None):
    brightness = control in ('brightness', 'brightness_preset')
    picker.set_visible(brightness)
    note.set_visible(control in ('warmth', 'zoom', 'zoom_toggle'))
    if brightness:
        picker.sync(None if capabilities is None else capabilities['monitors'], target)
    elif control:
        feature = 'warmth' if control == 'warmth' else 'zoom'
        note.set_title('Night Light warmth' if feature == 'warmth' else 'Desktop zoom')
        if capabilities is None:
            note.set_subtitle('Checking this GNOME session…')
        elif not capabilities[feature]:
            note.set_subtitle('Unavailable in this desktop session.')
        elif feature == 'warmth':
            note.set_subtitle('Adjusts the temperature used when Night Light is on.')
        elif control == 'zoom':
            note.set_subtitle('Adjusts the magnification used when desktop zoom is on.')
        else:
            note.set_subtitle('Switches GNOME desktop zoom on or off.')
