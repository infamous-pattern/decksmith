"""Multi-Deck workspace for comparing pages and staging key copies."""
from uuid import uuid4

from gi.repository import Adw, Gdk, Gtk, Pango

from studio_edits import fit_pairs, occupied, plan_transfer


class StudioDialog(Adw.Dialog):
    def __init__(self, title, width=610, height=530):
        super().__init__(title=title, content_width=width, content_height=height)
        self.closed = False
        self.connect('closed', self.mark_closed)
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar())
        self.body = panel()
        self.scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        self.scroller.set_child(self.body)
        toolbar.set_content(self.scroller)
        self.set_child(toolbar)

    def mark_closed(self, *_):
        self.closed = True


def panel():
    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    for edge in ('top', 'bottom', 'start', 'end'):
        getattr(content, f'set_margin_{edge}')(16)
    return content


def row(group, title, subtitle='', action=None):
    item = Adw.ActionRow(use_markup=False)
    item.set_title(title)
    item.set_subtitle(subtitle)
    if action is not None:
        item.set_activatable(True)
        item.add_suffix(Gtk.Image.new_from_icon_name('go-next-symbolic'))
        item.connect('activated', lambda *_: action())
    group.add(item)
    return item


def caption(text):
    label = Gtk.Label(label=text, xalign=0, wrap=True)
    label.add_css_class('dim-label')
    return label


class DeckOverview(StudioDialog):
    def __init__(self, shell, snapshots, current_device, current_page):
        super().__init__('All Decks', 760, 650)
        self.shell = shell
        self.snapshots = {}
        self.pages = {}
        self.source = None
        self.target = None
        self.active_drag = None
        self.buttons = {}
        viewport = self.scroller.get_child()
        viewport.set_child(None)
        self.views = Gtk.Stack(transition_type=Gtk.StackTransitionType.NONE)
        viewport.set_child(self.views)
        self.views.add_child(self.body)
        self.current_device = current_device
        self.current_page = current_page
        self.status = caption('')
        self.body.append(self.status)
        self.actions = Gtk.Box(spacing=8)
        self.body.append(self.actions)
        self.open = Gtk.Button(label='Open in Studio')
        self.open.connect('clicked', self.open_in_editor)
        self.actions.append(self.open)
        self.copy = Gtk.Button(label='Copy key…')
        self.copy.connect('clicked', lambda *_: self.review_transfer())
        self.actions.append(self.copy)
        self.fit = Gtk.Button(label='Fit page…')
        self.fit.connect('clicked', self.fit_page)
        self.actions.append(self.fit)
        self.clear = Gtk.Button(label='Clear selection')
        self.clear.connect('clicked', self.clear_selection)
        self.actions.append(self.clear)
        self.cards = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, row_spacing=18, column_spacing=14,
                                 min_children_per_line=1, max_children_per_line=2, homogeneous=True)
        self.body.append(self.cards)
        for snapshot in snapshots:
            self.add_card(*snapshot)
        self.sync_selection()

    def add_card(self, device, layout, dirty):
        identity = device['id']
        self.snapshots[identity] = (device, layout)
        current = self.current_page if identity == self.current_device else 0
        self.pages[identity] = min(current, len(layout['pages']) - 1)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class('card')
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for edge in ('top', 'bottom', 'start', 'end'):
            getattr(inner, f'set_margin_{edge}')(12)
        card.append(inner)
        heading = Gtk.Label(label=device['name'], xalign=0)
        heading.add_css_class('heading')
        inner.append(heading)
        inner.append(caption('Unsaved changes' if dirty else 'Saved layout'))
        selector = Gtk.DropDown.new_from_strings([page['name'] for page in layout['pages']])
        selector.set_selected(self.pages[identity])
        selector.update_property([Gtk.AccessibleProperty.LABEL], [f'{device["name"]} page'])
        inner.append(selector)
        grid = Gtk.Grid(column_homogeneous=True, row_spacing=4, column_spacing=4)
        inner.append(grid)
        self.fill_grid(identity, grid)
        selector.connect('notify::selected', self.page_changed, identity, grid)
        self.cards.append(card)

    def fill_grid(self, identity, grid):
        while child := grid.get_first_child():
            grid.remove(child)
        self.buttons = {location: button for location, button in self.buttons.items() if location[0] != identity}
        device, layout = self.snapshots[identity]
        page = self.pages[identity]
        columns = 5 if device['model'] == 'mk2' else 4
        for index, key in enumerate(layout['pages'][page]['keys']):
            location = identity, page, index
            label = key['label'] if occupied(key) else f'Key {index + 1}'
            text = Gtk.Label(label=label, ellipsize=Pango.EllipsizeMode.END, max_width_chars=9)
            button = Gtk.Button(child=text, height_request=44, hexpand=True, tooltip_text=self.describe(location))
            button.update_property([Gtk.AccessibleProperty.LABEL], [self.describe(location)])
            button.connect('clicked', self.pick, location)
            self.buttons[location] = button
            grid.attach(button, index % columns, index // columns, 1, 1)
            if occupied(key):
                drag = Gtk.DragSource(actions=Gdk.DragAction.COPY)
                drag.connect('prepare', self.prepare, location)
                drag.connect('drag-end', self.end_drag)
                button.add_controller(drag)
            drop = Gtk.DropTarget.new(str, Gdk.DragAction.COPY)
            drop.connect('drop', self.drop, location)
            button.add_controller(drop)

    def page_changed(self, selector, _property, identity, grid):
        self.pages[identity] = selector.get_selected()
        if self.source and self.source[0] == identity:
            self.source = None
        self.target = None
        self.fill_grid(identity, grid)
        self.sync_selection()

    def key(self, location):
        identity, page, index = location
        return self.snapshots[identity][1]['pages'][page]['keys'][index]

    def describe(self, location, page_only=False):
        identity, page, index = location
        device, layout = self.snapshots[identity]
        here = f'{device["name"]} › {layout["pages"][page]["name"]}'
        if page_only:
            return here
        key = self.key(location)
        return f'{here} › Key {index + 1} · {key["label"]}' if occupied(key) else f'{here} › Key {index + 1} · Empty'

    def pick(self, _button, location):
        if not self.source or location == self.source:
            self.source, self.target = location, None
        else:
            self.target = location
        self.sync_selection()

    def clear_selection(self, *_):
        self.source = self.target = None
        self.sync_selection()

    def sync_selection(self):
        if self.source:
            message = self.describe(self.source)
            if self.target:
                message += ' → ' + self.describe(self.target)
        else:
            message = 'Choose a key to open it. Select a second key or drag to copy between Decks.'
        self.status.set_label(message)
        self.open.set_sensitive(self.source is not None)
        can_copy = bool(self.source and self.target and occupied(self.key(self.source)))
        self.copy.set_sensitive(can_copy)
        self.fit.set_sensitive(len(self.snapshots) > 1)
        self.clear.set_sensitive(self.source is not None)
        for location, button in self.buttons.items():
            (button.add_css_class if location in (self.source, self.target) else button.remove_css_class)('suggested-action')

    def open_in_editor(self, *_):
        location = self.target or self.source
        if location:
            self.shell.open_overview_key(self, location)

    def prepare(self, _source, _x, _y, location):
        self.active_drag = (str(uuid4()), location)
        return Gdk.ContentProvider.new_for_value(self.active_drag[0])

    def end_drag(self, *_):
        self.active_drag = None

    def drop(self, _target, token, _x, _y, location):
        if (self.views.get_visible_child() is not self.body or not self.active_drag
                or token != self.active_drag[0] or self.active_drag[1] == location):
            return False
        self.source, self.target = self.active_drag[1], location
        self.sync_selection()
        self.review_transfer()
        return True

    def show_panel(self, content, title, focus, *, remove=None):
        # Placement and review share one dialog. Closing a nested alert and its
        # parent in the same event can strand the older libadwaita dialog stack.
        if content.get_parent() is None:
            self.views.add_child(content)
        self.views.set_visible_child(content)
        self.set_title(title)
        if remove is not None:
            self.views.remove(remove)
        self.scroller.get_vadjustment().set_value(0)
        focus.grab_focus()

    def fit_page(self, *_):
        if self.views.get_visible_child() is not self.body or len(self.snapshots) < 2:
            return
        routes = [(identity, index, 0) for identity, (_, layout) in self.snapshots.items()
                  for index in range(len(layout['pages']))]
        source = self.source[0] if self.source else self.current_device
        if source not in self.snapshots:
            source = next(iter(self.snapshots))
        target = self.target[0] if self.target and self.target[0] != source else next(
            identity for identity in self.snapshots if identity != source)
        setup = panel()
        group = Adw.PreferencesGroup()
        setup.append(group)
        model = Gtk.StringList.new([self.describe(route, True) for route in routes])
        from_page = Adw.ComboRow(title='From page', model=model)
        to_page = Adw.ComboRow(title='To page', model=model)
        from_page.set_selected(routes.index((source, self.pages[source], 0)))
        to_page.set_selected(routes.index((target, self.pages[target], 0)))
        for chooser in (from_page, to_page):
            group.add(chooser)
        status = caption('')
        setup.append(status)
        actions = Gtk.Box(spacing=8)
        setup.append(actions)
        cancel = Gtk.Button(label='Cancel')
        proceed = Gtk.Button(label='Choose placement…')
        proceed.add_css_class('suggested-action')
        actions.append(cancel)
        actions.append(proceed)

        def sync(*_):
            source_deck, source_page, _ = routes[from_page.get_selected()]
            target_deck, _, _ = routes[to_page.get_selected()]
            nonempty = any(occupied(key) for key in self.snapshots[source_deck][1]['pages'][source_page]['keys'])
            same_deck = source_deck == target_deck
            status.set_label('Choose pages on different Decks.' if same_deck else
                             'The source page has no assigned keys.' if not nonempty else '')
            status.set_visible(same_deck or not nonempty)
            proceed.set_sensitive(nonempty and not same_deck)

        def place(*_):
            if proceed.get_sensitive():
                self.fit_placement(setup, proceed, routes[from_page.get_selected()], routes[to_page.get_selected()])

        cancel.connect('clicked', lambda *_: self.show_panel(self.body, 'All Decks', self.fit, remove=setup))
        proceed.connect('clicked', place)
        for chooser in (from_page, to_page):
            chooser.connect('notify::selected', sync)
        sync()
        self.show_panel(setup, 'Choose pages to fit', from_page)

    def fit_placement(self, setup, return_focus, source_location, target_location):
        source_device, source_page, _ = source_location
        target_device, target_page, _ = target_location
        source = self.snapshots[source_device][1]
        target = self.snapshots[target_device][1]
        destination = target['pages'][target_page]['keys']
        placement = panel()
        title = 'Fit page on another Deck'
        placement.append(caption(self.describe(source_location, True) + ' → ' + self.describe(target_location, True)))
        placement.append(caption('Choose a destination for each key. Page rules and dials stay with their Deck.'))
        placements = Adw.PreferencesGroup()
        placement.append(placements)
        choices = []
        names = ['Leave unplaced'] + [f"Key {slot+1} · {key['label']}" if occupied(key) else f'Key {slot+1} · Empty'
                                      for slot, key in enumerate(destination)]
        for slot, suggested in fit_pairs(source, source_page, target, target_page):
            key = source['pages'][source_page]['keys'][slot]
            selector = Adw.ComboRow(use_markup=False, model=Gtk.StringList.new(names))
            selector.set_title(f'Key {slot+1} · {key["label"]}')
            selector.set_selected(suggested + 1 if suggested < len(destination) else 0)
            placements.add(selector)
            choices.append((slot, selector))
        status = caption('')
        placement.append(status)
        actions = Gtk.Box(spacing=8)
        placement.append(actions)
        back = Gtk.Button(label='Back')
        proceed = Gtk.Button(label='Review placement…')
        proceed.add_css_class('suggested-action')
        actions.append(back)
        actions.append(proceed)

        def sync(*_):
            chosen = [selector.get_selected() for _, selector in choices if selector.get_selected()]
            duplicate = len(chosen) != len(set(chosen))
            status.set_label('Choose a different destination for each key.' if duplicate else
                             f'{len(chosen)} of {len(choices)} keys placed.')
            proceed.set_sensitive(bool(chosen) and not duplicate)

        def review_placements(*_):
            pairs = [(slot, selector.get_selected() - 1 if selector.get_selected() else len(destination))
                     for slot, selector in choices]
            self.review_transfer(source_location, target_location, pairs=pairs, placement=placement, resume=proceed)

        back.connect('clicked', lambda *_: self.show_panel(setup, 'Choose pages to fit', return_focus, remove=placement))
        proceed.connect('clicked', review_placements)
        for _, selector in choices:
            selector.connect('notify::selected', sync)
        sync()
        self.show_panel(placement, title, back)

    def review_transfer(self, origin=None, destination=None, *, pairs=None, placement=None, resume=None):
        previous = self.body if placement is None else placement
        origin = origin or self.source
        destination = destination or self.target
        if self.views.get_visible_child() is not previous or not origin or not destination:
            return
        source_device, source_page, source_slot = origin
        target_device, target_page, target_slot = destination
        source = self.snapshots[source_device][1]
        target = self.snapshots[target_device][1]
        plan = plan_transfer(source, source_page, target, target_page,
                             pairs if pairs is not None else [(source_slot, target_slot)])
        whole_page = placement is not None
        review = panel()
        review.append(caption(self.describe(origin, whole_page)))
        review.append(caption('→ ' + self.describe(destination, whole_page)))
        if plan.keys:
            review.append(caption(f'{len(plan.keys)} key(s) will change. Use Save and Apply in Studio when ready.'))
            if plan.replaced:
                replaced = ', '.join(f'Key {slot+1} ({label})' for slot, label in plan.replaced)
                review.append(caption(f'Replaces {replaced}.'))
        elif not plan.skipped:
            review.append(caption('The selected keys would not change.'))
        for warning in plan.skipped:
            review.append(caption(warning))
        actions = Gtk.Box(spacing=8)
        review.append(actions)
        cancel = Gtk.Button(label='Cancel' if plan.keys else 'Back')
        actions.append(cancel)
        previous_title = self.get_title()
        cancel.connect('clicked', lambda *_: self.show_panel(previous, previous_title,
                                                             resume or self.copy, remove=review))
        if plan.keys:
            stage = Gtk.Button(label='Stage copy')
            stage.add_css_class('suggested-action')
            actions.append(stage)

            def stage_copy(*_):
                stage.set_sensitive(False)
                first_slot = next(iter(plan.keys)) if whole_page else target_slot
                self.shell.open_overview_key(self, (target_device, target_page, first_slot), plan.keys)

            stage.connect('clicked', stage_copy)
        self.show_panel(review, 'Review page fit' if whole_page else 'Copy this key?', cancel)
