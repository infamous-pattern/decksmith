"""Native display choices and the selected dial's rendered touch-strip segment."""
import math

import cairo
import gi
gi.require_foreign('cairo')
from gi.repository import GObject, Graphene, Gtk

from i18n import gettext as tr


STYLES = {
    'dual_arc': (tr('Dual-arc'), tr('Separate arcs for volume and audio activity')),
    'single_arc': (tr('Single-arc'), tr('Audio activity arc with a numeric volume reading. Brightness uses its setting arc.')),
    'bar': (tr('Classic bar'), tr('Compact horizontal level bars')),
}


def draw_sample(_area, cr, width, height, style):
    cr.set_source_rgb(.12, .14, .17)
    cr.paint()
    cr.translate(width / 2, height / 2)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    if style == 'bar':
        cr.set_line_width(4)
        for y, length, color in ((-4, 17, (.35, .66, 1)), (5, 13, (.34, .84, .58))):
            cr.set_source_rgb(.26, .29, .33)
            cr.move_to(-14, y)
            cr.line_to(14, y)
            cr.stroke()
            cr.set_source_rgb(*color)
            cr.move_to(-14, y)
            cr.line_to(-14 + length, y)
            cr.stroke()
        return

    cr.set_line_width(3)
    start, end = .75 * math.pi, 2.25 * math.pi
    arcs = ((11, .70, (.34, .84, .58)),)
    if style == 'dual_arc':
        arcs += ((6, .55, (.35, .66, 1)),)
    for radius, value, color in arcs:
        cr.set_source_rgb(.26, .29, .33)
        cr.arc(0, 1, radius, start, end)
        cr.stroke()
        cr.set_source_rgb(*color)
        cr.arc(0, 1, radius, start, start + (end - start) * value)
        cr.stroke()


class DialPreview(Gtk.Widget):
    """Scale one quarter of the existing texture without copying or polling it."""

    def __init__(self, picture):
        super().__init__(width_request=152, height_request=76, halign=Gtk.Align.START,
                         valign=Gtk.Align.CENTER, accessible_role=Gtk.AccessibleRole.IMG)
        self.picture = picture
        self.index = 0
        picture.connect_object('notify::paintable', DialPreview.refresh, self)

    def select(self, index):
        self.index = index
        self.update_property([Gtk.AccessibleProperty.LABEL], [tr('Dial {number} preview').format(number=index + 1)])
        self.queue_draw()

    def refresh(self, *_):
        self.queue_draw()

    def do_snapshot(self, snapshot):
        texture = self.picture.get_paintable()
        if texture is None:
            return
        width, height = self.get_width(), self.get_height()
        snapshot.push_clip(Graphene.Rect().init(0, 0, width, height))
        snapshot.append_texture(texture, Graphene.Rect().init(-self.index * width, 0, 4 * width, height))
        snapshot.pop()


class DialDisplayPicker(Gtk.Box):
    def __init__(self, changed, touch_preview=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        title = Gtk.Label(label=tr('Display'), xalign=0)
        title.add_css_class('heading')
        self.append(title)
        tiles = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, activate_on_single_click=False,
                            homogeneous=True, min_children_per_line=1, max_children_per_line=3,
                            column_spacing=8, row_spacing=6)
        tiles.update_property([Gtk.AccessibleProperty.LABEL], [tr('Touch-strip display style')])
        self.append(tiles)
        self.buttons = {}
        first = None
        for style, (label, description) in STYLES.items():
            tile = Gtk.ToggleButton(tooltip_text=description)
            tile.add_css_class('dial-display-option')
            tile.update_property([Gtk.AccessibleProperty.LABEL], [label])
            if first is None:
                first = tile
            else:
                tile.set_group(first)
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            sample = Gtk.DrawingArea(content_width=54, content_height=29)
            sample.set_draw_func(draw_sample, style)
            content.append(sample)
            content.append(Gtk.Label(label=label))
            tile.set_child(content)
            tile.connect('clicked', self.choose, style, changed)
            self.buttons[style] = tile
            tiles.append(tile)
        self.preview = None
        if touch_preview is not None:
            row = Gtk.Box(spacing=10)
            self.preview = DialPreview(touch_preview.picture)
            row.append(self.preview)
            note = Gtk.Label(xalign=0, wrap=True, hexpand=True, max_width_chars=25)
            note.add_css_class('dim-label')
            row.append(note)
            touch_preview.note.bind_property('label', note, 'label', GObject.BindingFlags.SYNC_CREATE)
            self.append(row)

    def choose(self, button, style, changed):
        button.set_active(True)
        changed(style)

    def select(self, index, style):
        self.buttons[style].set_active(True)
        if self.preview is not None:
            self.preview.select(index)
