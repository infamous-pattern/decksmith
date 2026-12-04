"""Inline accessory assignment. Discovery reads only; assignment edits the draft."""
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from gi.repository import Adw,Gtk,GLib,Gdk,GdkPixbuf
from homebridge_status import accessory_label, assigned_operation, connection_labels, replacement_operation, saved_accessory
from i18n import gettext as tr
from plugin_lab_client import LabClient

POOL=ThreadPoolExecutor(max_workers=1,thread_name_prefix='homebridge-discovery')
LABELS={'toggle':'Toggle on / off','on':'Turn on','off':'Turn off','level':'Adjust level','status':'Show status'}

def binding(item,operation):
    if operation not in item['operations']:raise ValueError('Unsupported capability')
    return {'provider':'com.infamous-pattern.openhomeb','action':'com.infamous-pattern.openhomeb.'+operation,'schema':2,'settings':{'accessoryId':item['id']}}

def label(name):
    from text_labels import generated_label
    return generated_label(name, 'Homebridge')

def icon_png(name,size=120):
    try:
        theme=Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
        icon=theme.lookup_icon(name,['preferences-system-symbolic'],round(size*.8),1,Gtk.TextDirection.NONE,0)
        source=GdkPixbuf.Pixbuf.new_from_file_at_scale(icon.get_file().get_path(),round(size*.8),round(size*.8),True)
        canvas=GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB,True,8,size,size);canvas.fill(0)
        pixels=source.get_pixels();channels=source.get_n_channels();stride=source.get_rowstride()
        tinted=bytearray()
        for y in range(source.get_height()):
            for x in range(source.get_width()):
                alpha=pixels[y*stride+x*channels+3] if channels==4 else 255
                tinted.extend((235,235,235,alpha))
        source=GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(tinted)),GdkPixbuf.Colorspace.RGB,True,8,source.get_width(),source.get_height(),source.get_width()*4)
        source.copy_area(0,0,source.get_width(),source.get_height(),canvas,(size-source.get_width())//2,(size-source.get_height())//2)
        ok,data=canvas.save_to_bufferv('png',[],[])
        return list(data) if ok else None
    except Exception:return None

class HomebridgePicker(Adw.ExpanderRow):
    def __init__(self,assign,dial=False,*,rebind=None):
        super().__init__(title='Homebridge accessory',subtitle='Choose a device and its supported action')
        self.assign=assign;self.dial=dial;self.items=[];self.visible=[];self.ops=[];self.saved=None;self.pending=False;self.syncing=False
        self.rebind = rebind
        self.context = None
        self.revision = 0
        self.review = None
        self.last_seen = None
        self.missing = False
        self.assignment_unverified = False
        self.replacement_choices = []
        self.catalog = None
        self.timer = None
        self.bridge_status = Adw.ActionRow(title=tr('Bridge reachability'))
        self.discovery_status = Adw.ActionRow(title=tr('Accessory discovery'))
        self.accessory_status = Adw.ActionRow(title=tr('Selected accessory'))
        for row in (self.bridge_status, self.discovery_status, self.accessory_status):
            self.add_row(row)
        self.show_status(None)
        self.search=Adw.EntryRow(title='Search accessories');self.search.connect('changed',self.filter);self.add_row(self.search)
        self.targets=Adw.ComboRow(title='Accessory',model=Gtk.StringList.new(['Refresh to discover devices']))
        self.targets.set_use_subtitle(True)
        self.targets.connect('notify::selected',self.select);self.add_row(self.targets)
        self.actions=Adw.ComboRow(title='Action',model=Gtk.StringList.new([]));self.add_row(self.actions)
        self.note=Adw.ActionRow(title='Choose an accessory and action',subtitle='Select Assign to key, then Save and Apply to update this Deck.' if not dial else 'Select Assign to dial, then Save and Apply to update this Deck.');self.note.set_subtitle_lines(0);self.add_row(self.note)
        self.note.set_use_markup(False)
        self.assign_label = tr('Assign to dial') if dial else tr('Assign to key')
        # Keep assignment visible in the chooser header instead of below the
        # expanded accessory settings; only refresh stays in the scrolling body.
        row=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8,margin_top=8,margin_bottom=8)
        self.refresh=Gtk.Button(label='Refresh accessories');self.refresh.connect('clicked',self.fetch);row.append(self.refresh)
        self.use=Gtk.Button(label=self.assign_label,valign=Gtk.Align.CENTER)
        self.use.set_tooltip_text('Stage this assignment; Save and Apply updates the selected Deck.')
        self.use.set_sensitive(False);self.use.connect('clicked',self.apply);self.add_suffix(self.use);self.add_row(row)
        self.connect('notify::expanded', self.sync_polling)
        self.connect('map', self.sync_polling)
        self.connect('unmap', self.stop_polling)
    def sync_polling(self, *_):
        if self.get_mapped() and self.get_expanded():
            if self.timer is None:
                self.timer = GLib.timeout_add_seconds(5, self.tick)
                self.fetch()
        else:
            self.stop_polling()
    def stop_polling(self, *_):
        self.revision += 1
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None
    def tick(self):
        self.fetch()
        return GLib.SOURCE_CONTINUE
    def show_status(self, selected):
        bridge, discovery = connection_labels(self.catalog)
        self.bridge_status.set_subtitle(bridge)
        self.discovery_status.set_subtitle(discovery)
        self.accessory_status.set_title(tr('Assigned accessory') if self.saved else tr('Selected accessory'))
        self.accessory_status.set_subtitle(accessory_label(self.catalog, self.saved, selected))
    def sync(self,saved,context=None):
        changed = context != self.context or saved != self.saved
        if saved != self.saved:
            self.last_seen = None
        if changed:
            self.revision += 1
        self.context = context
        self.saved=saved
        self.set_subtitle('Assigned · '+saved['action'].rsplit('.',1)[-1] if saved else 'Choose a device and its supported action')
        self.filter(preserve_selection=not changed)
        if (changed and self.assignment_unverified and self.catalog and 'complete' in self.catalog
                and self.get_mapped() and self.get_expanded()):
            self.fetch()
    def fetch(self,*_,replacement=None):
        if self.pending:return
        self.pending=True;self.refresh.set_sensitive(False);self.use.set_sensitive(False)
        revision = self.revision
        identity = (self.saved or {}).get('settings', {}).get('accessoryId')
        def work():
            return LabClient(Path(os.environ['XDG_RUNTIME_DIR'])/'decksmith-plugin-lab.json').catalog(identity)
        def done(f):
            try:data=f.result()
            except Exception:data=None
            GLib.idle_add(self.complete,data,replacement,revision)
        POOL.submit(work).add_done_callback(done)
    def complete(self,data,replacement=None,revision=None):
        self.pending=False;self.refresh.set_sensitive(True)
        if revision is not None and revision != self.revision:
            if self.get_mapped() and self.get_expanded():
                self.fetch()
            return False
        self.catalog = data
        self.items = data['items'] if data and data['available'] else []
        self.filter()
        if replacement is not None:
            self.finish_replacement(replacement)
        return False
    def guidance(self):
        data = self.catalog
        if not data or not data['available']:
            if data is None:
                return tr('Start Background controls on Home, then refresh accessories.')
            if data.get('bridge_status') == 'unreachable':
                return tr('Check the bridge, then use Reconnect on the Plugins tab.')
            return {
                'sign_in_required': tr('Sign in under Connection setup on the Plugins tab.'),
                'disabled': tr('Enable Homebridge on the Plugins tab.'),
                'not_configured': tr('Set up Homebridge on the Plugins tab.'),
            }.get(data.get('discovery_status'), tr('Refresh accessories to check discovery again.'))
        if self.assignment_unverified:
            return tr('Refresh discovery to verify the saved accessory. The assignment is preserved.')
        if not self.missing:
            return tr('Assign an accessory and action, then choose Save and Apply.')
        if not self.replacement_choices:
            return tr('No compatible replacement is available. The assignment is preserved.')
        if self.last_seen and data.get('complete', len(self.items) < 256):
            matches = [item for item in self.items if (item['name'], item['kind']) == self.last_seen]
            if len(matches) == 1 and matches[0] in self.replacement_choices:
                return tr('Possible replacement: {accessory}. Select it to review.').format(accessory=self.describe(matches[0]))
        return tr('Choose a replacement with the same action. Review it before saving.')
    @staticmethod
    def describe(item):
        return item['name'] + ' · ' + item['kind']
    def filter(self,*_,preserve_selection=True):
        query=self.search.get_text().casefold()
        previous = self.selected_item() if preserve_selection and self.missing else None
        selected_id = previous['id'] if previous else None
        saved_id = (self.saved or {}).get('settings', {}).get('accessoryId')
        status, saved_item = saved_accessory(self.catalog, saved_id) if self.saved else ('unknown', None)
        if saved_item is not None:
            self.last_seen = (saved_item['name'], saved_item['kind'])
        self.missing = status == 'missing'
        self.assignment_unverified = bool(self.saved and status in ('unknown', 'ambiguous'))
        self.operation = replacement_operation(self.saved, self.dial) if self.missing else None
        self.replacement_choices = []
        if self.missing and self.rebind and self.operation:
            counts = Counter(item['id'] for item in self.items)
            kind = self.last_seen[1] if self.last_seen and self.dial else None
            if self.dial and self.saved['schema'] == 1:
                kind = 'Light'
            self.replacement_choices = [
                item for item in self.items
                if counts[item['id']] == 1 and not item.get('ambiguous') and self.operation in item['operations']
                and (kind is None or item['kind'] == kind)
            ]
        choices = self.replacement_choices if self.missing else self.items
        if saved_item is not None and not any(item['id'] == saved_id for item in choices):
            choices = [saved_item, *choices]
        self.visible = [item for item in choices if not item.get('ambiguous') and (not self.dial or 'level' in item['operations'])
                        and query in (item['name'] + ' ' + item['kind']).casefold()]
        names = [self.describe(item) for item in self.visible]
        if self.missing:
            duplicates = Counter(self.describe(item) for item in self.replacement_choices)
            names = [self.replacement_name(item, duplicates) for item in self.visible]
            if self.visible:
                # The first row represents no selection, so the first real
                # accessory is never a default replacement.
                names.insert(0, tr('Choose a replacement'))
        self.syncing=True
        self.targets.set_title(tr('Replacement accessory') if self.missing else tr('Accessory'))
        self.targets.set_model(Gtk.StringList.new(names or [tr('No matching accessories')]))
        selected = selected_id if self.missing else saved_id
        self.targets.set_selected(next((n for n, item in enumerate(self.visible, start=int(self.missing))
                                        if item['id'] == selected), 0))
        self.syncing=False
        self.note.set_subtitle(self.guidance())
        self.select()
    def replacement_name(self, item, counts):
        name = self.describe(item)
        if counts[name] > 1:
            same = [choice for choice in self.replacement_choices if self.describe(choice) == name]
            width = next(size for size in range(8, 65, 8)
                         if sum(choice['id'][:size] == item['id'][:size] for choice in same) == 1)
            return name + ' · ' + item['id'][:width]
        return name
    def selected_item(self):
        index = self.targets.get_selected() - int(self.missing)
        return self.visible[index] if 0 <= index < len(self.visible) else None
    def select(self,*_):
        if self.syncing:return
        item = self.selected_item()
        self.show_status(item)
        self.ops=([o for o in item['operations'] if (o=='level')==self.dial] if item else [])
        if self.missing:
            self.ops = [self.operation] if item else []
        self.actions.set_model(Gtk.StringList.new([self.action_label(o, item) for o in self.ops]))
        self.actions.set_sensitive(not self.missing)
        old = assigned_operation(self.saved) if self.saved else None
        same=item and item['id']==(self.saved or {}).get('settings',{}).get('accessoryId')
        self.actions.set_selected(self.ops.index(old) if same and old in self.ops else 0)
        self.use.set_label(tr('Review replacement…') if self.missing else self.assign_label)
        self.use.set_sensitive(bool(self.ops) and not self.pending and not self.assignment_unverified)
    @staticmethod
    def action_label(operation, item):
        if operation == 'level':
            return tr('Adjust brightness') if item['kind'] == 'Light' else tr('Adjust fan speed')
        return tr(LABELS[operation])
    def apply(self,*_):
        item = self.selected_item()
        action = self.actions.get_selected()
        if self.pending or self.assignment_unverified or item is None or action >= len(self.ops):
            return
        if self.missing:
            self.review_replacement(item)
        else:
            self.assign(item, binding(item, self.ops[action]))

    def review_replacement(self, item):
        if self.review is not None or item not in self.replacement_choices or not self.get_mapped():
            return
        proposal = (self.revision, item, self.operation)
        counts = Counter(self.describe(choice) for choice in self.replacement_choices)
        dialog = Adw.AlertDialog(
            heading=tr('Replace missing Homebridge accessory?'),
            body=tr('Replacement: {accessory}\nAction: {action}\n\nThe replacement is staged in this draft. Save and Apply updates the assignment.').format(
                accessory=self.replacement_name(item, counts), action=self.action_label(self.operation, item)),
            body_use_markup=False,
        )
        dialog.add_response('cancel', tr('Cancel'))
        dialog.add_response('replace', tr('Stage replacement'))
        dialog.set_close_response('cancel')
        dialog.set_default_response('cancel')
        dialog.set_response_appearance('replace', Adw.ResponseAppearance.SUGGESTED)
        self.review = dialog

        def respond(_dialog, response):
            self.review = None
            if response != 'replace' or proposal[0] != self.revision:
                return
            if self.pending:
                self.note.set_subtitle(tr('Discovery is refreshing. Review the replacement again when it finishes.'))
                return
            self.fetch(replacement=proposal)

        dialog.connect('response', respond)
        dialog.present(self)

    def finish_replacement(self, proposal):
        revision, item, operation = proposal
        if (revision != self.revision or not self.get_mapped()
                or not self.get_expanded() or not self.is_sensitive()):
            return
        current = next((choice for choice in self.replacement_choices if choice['id'] == item['id']), None)
        if (current is None or self.operation != operation
                or current['name'] != item['name'] or current['kind'] != item['kind']):
            self.note.set_subtitle(tr('Discovery changed while reviewing. The assignment is preserved.'))
            return
        self.rebind(binding(current, operation))
