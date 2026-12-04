"""Edit shared and page-specific dial mappings without changing the active device."""
from copy import deepcopy
from audio_target_picker import AudioTargetPicker
from dial_display import DialDisplayPicker
from media_picker import MediaPicker
from gi.repository import Adw,Gtk
from display_controls import ROTATIONS as DISPLAY_ROTATIONS
from display_picker import DisplayPicker, sync_rows

ROTATIONS=['none','volume','brightness',*DISPLAY_ROTATIONS]
HOME_BRIDGE = len(ROTATIONS)
PRESSES=['none','mute_toggle','next_page','previous_page','media_play_pause','media_previous','media_next','push_to_talk','display']

from dial_model import defaults,effective,is_override,customize,revert,store

class DialControls(Gtk.Box):
    def __init__(self,owner,embedded=False):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=16)
        self.embedded=embedded;self.dialog=None
        self.owner=owner;self.data=effective(owner.draft.data,getattr(owner,"page",0));self.index=0;self.syncing=False
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=16)
        for side in ('top','bottom','start','end'):getattr(box,'set_margin_'+side)(0 if embedded else 20)
        self.append(box)
        self.scope_note=Gtk.Label(xalign=0);self.scope_note.add_css_class('caption');box.append(self.scope_note)
        self.scope_button=Gtk.Button();self.scope_button.connect('clicked',self.change_scope);box.append(self.scope_button)
        self.picker=Gtk.DropDown.new_from_strings(['Dial 1','Dial 2','Dial 3','Dial 4'])
        self.picker.connect('notify::selected',self.select);box.append(self.picker)
        preview = getattr(owner, 'touch_preview', None) if embedded else None
        self.display_picker = DialDisplayPicker(self.change_display, preview)
        box.append(self.display_picker)
        group=Adw.PreferencesGroup(title="Assignment");self.group=group;box.append(group)
        self.live_audio_row = Adw.ActionRow(title='Live audio', visible=False)
        group.add(self.live_audio_row)
        self.label=Adw.EntryRow(title='Touch-strip label');self.label.connect('changed',self.changed);group.add(self.label)
        self.rotation=Adw.ComboRow(title='Turn to adjust',model=Gtk.StringList.new(
            ['No action','Audio volume','Device brightness'] + [item[1] for item in DISPLAY_ROTATIONS.values()]))
        self.display_monitor = DisplayPicker(self.change_display_monitor)
        self.display_note = Adw.ActionRow(visible=False)
        self.rotation.connect('notify::selected',self.rotation_changed);group.add(self.rotation)
        self.target=AudioTargetPicker(self.target_changed);group.add(self.target)
        group.add(self.display_monitor)
        group.add(self.display_note)
        self.icon_refresh=Gtk.Button(label='Refresh application icon',halign=Gtk.Align.START)
        self.icon_refresh.connect('clicked',self.refresh_icon);group.add(self.icon_refresh)
        self.label_error=Gtk.Label(wrap=True,xalign=0);self.label_error.add_css_class('error');group.add(self.label_error)
        self.behavior=Adw.ExpanderRow(title='More behavior',subtitle='Adjustment step and accessory options')
        self.target_in_behavior = False
        from homebridge_picker import HomebridgePicker
        self.homebridge=HomebridgePicker(self.assign_homebridge,dial=True,rebind=self.rebind_homebridge);group.add(self.homebridge);self.homebridge.set_visible(False)
        self.remove_homebridge=Gtk.Button(label='Remove Homebridge assignment',halign=Gtk.Align.START)
        self.remove_homebridge.connect('clicked',self.clear_homebridge);group.add(self.remove_homebridge)
        self.step=Adw.SpinRow(title='Percent per tick',adjustment=Gtk.Adjustment(value=1,lower=1,upper=10,step_increment=1))
        self.step.connect('notify::value',self.changed);self.behavior.add_row(self.step)
        self.press=Adw.ComboRow(title='Dial press',model=Gtk.StringList.new(['No action','Toggle mute','Next page','Previous page','Media · Play / Pause','Media · Previous track','Media · Next track','Push to talk','Toggle desktop zoom']))
        self.press.connect('notify::selected',self.changed);group.add(self.press)
        self.media_player=MediaPicker(self.changed);group.add(self.media_player);group.add(self.behavior)
        appearance=Adw.PreferencesGroup();box.append(appearance)
        self.appearance_group=Adw.ExpanderRow(title='Appearance',subtitle='Font and colors');appearance.add(self.appearance_group)
        from theme_dialog import StyleRows
        self.style_rows=StyleRows(self.appearance_group,lambda:self.data[self.index].get('appearance',{}),self.style_changed,('font','size','label_color','background_color'))
        reset_style=Gtk.Button(label='Reset to theme');reset_style.connect('clicked',self.reset_style);self.appearance_group.add_row(reset_style)
        self.status=Gtk.Label(label='',wrap=True,xalign=0);box.append(self.status)
        self.apply=Gtk.Button(label='Done');self.apply.add_css_class('suggested-action');self.apply.connect('clicked',self.use);box.append(self.apply)
        self.picker.set_visible(not embedded);self.apply.set_visible(not embedded)
        self.select()
    def select(self,*_args):
        self.index=self.picker.get_selected();dial=self.data[self.index];self.syncing=True
        overridden=is_override(self.owner.draft.data,getattr(self.owner,'page',0),self.index)
        self.group.set_title('Assignment')
        if dial.get('plugin_rotation') or dial.get('plugin_press'):
            self.group.set_title('Assignment · Plugin assignment')
        self.scope_note.set_text('This page · Customized dial' if overridden else 'All pages · Shared dial default')
        self.scope_note.set_tooltip_text('Shared changes affect pages that have not customized this dial.')
        self.scope_button.set_label('Use shared settings' if overridden else 'Customize for this page')
        self.homebridge.sync(dial.get('plugin_rotation'),(self.owner.draft,getattr(self.owner,'page',0),self.index,overridden))
        self.remove_homebridge.set_visible(bool(dial.get('plugin_rotation')))
        self.homebridge.set_visible(bool(dial.get('plugin_rotation')))
        model=self.rotation.get_model();plugins=bool(getattr(self.owner,'has_homebridge',False) or dial.get('plugin_rotation'))
        if plugins and model.get_n_items()==HOME_BRIDGE:model.append('Homebridge · experimental')
        elif not plugins and model.get_n_items()>HOME_BRIDGE:model.remove(HOME_BRIDGE)
        self.label.set_text(dial['label']);self.rotation.set_selected(HOME_BRIDGE if dial.get('plugin_rotation') else ROTATIONS.index(dial['rotation']))
        self.media_player.select(dial.get('media_player',''))
        self.target.select(dial.get('audio_target','system'),inputs_only=dial['press']['type']=='push_to_talk')
        self.step.set_value(dial['step']);self.press.set_selected(PRESSES.index(dial['press']['type']))
        self.display_picker.select(self.index, dial.get('display_style', 'dual_arc'))
        self.syncing=False;self.validate()
        if hasattr(self,"style_rows"):self.style_rows.sync()
    def clear_homebridge(self,*_):
        self.data[self.index].pop('plugin_rotation',None)
        store(self.owner.draft.data,getattr(self.owner,'page',0),self.index,self.data[self.index])
        self.owner.draft.checkpoint();self.select();self.owner.render()

    def assign_homebridge(self,item,binding):
        from homebridge_picker import label,icon_png
        dial=self.data[self.index];dial['rotation']='none';dial['plugin_rotation']=binding
        dial['label']=label(item['name']);dial['step']=1
        dial.pop('display_target',None)
        dial.pop('target_icon_png',None)
        icon=icon_png(item['icon'],32)
        if icon:dial['target_icon_png']=icon
        store(self.owner.draft.data,getattr(self.owner,'page',0),self.index,dial)
        self.owner.draft.checkpoint();self.select();self.owner.render()

    def rebind_homebridge(self, binding):
        self.data[self.index]['plugin_rotation'] = binding
        store(self.owner.draft.data,getattr(self.owner,'page',0),self.index,self.data[self.index])
        self.owner.draft.checkpoint();self.select();self.owner.render()
        self.owner.status.set_text('Homebridge replacement staged. Save and Apply updates this Deck.')

    def change_scope(self,*_args):
        page=getattr(self.owner,'page',0);layout=self.owner.draft.data
        (revert if is_override(layout,page,self.index) else customize)(layout,page,self.index)
        self.owner.draft.checkpoint()
        self.data=effective(layout,page);self.select();self.owner.render()

    def rotation_changed(self,*_args):
        if self.syncing:return
        if self.rotation.get_selected()==HOME_BRIDGE:
            self.homebridge.set_visible(True);self.homebridge.set_expanded(True);return
        self.homebridge.set_visible(False)
        self.data[self.index].pop('plugin_rotation',None)
        rotation = ROTATIONS[self.rotation.get_selected()]
        if rotation in DISPLAY_ROTATIONS:
            self.syncing = True
            self.label.set_text(DISPLAY_ROTATIONS[rotation][1])
            self.syncing = False
            self.owner.refresh_display_controls()
        if rotation=='brightness':
            self.syncing=True
            self.label.set_text('Brightness')
            self.syncing=False
        elif rotation=='volume':
            # The target may already be selected while hidden by Brightness.
            # Entering audio mode must populate its label even without a
            # target selection notification. Reuse target artwork handling too.
            self.target_changed(self.target)
            return
        self.changed()
    def change_display_monitor(self, target):
        if self.syncing or getattr(self.owner, 'pending', False):
            return
        self.data[self.index]['display_target'] = target
        self.changed()

    def sync_display_rows(self):
        dial = self.data[self.index]
        item = DISPLAY_ROTATIONS.get(dial['rotation'])
        control = item[0] if item else dial['press'].get('control')
        sync_rows(self.display_monitor, self.display_note, getattr(self.owner, 'display_capabilities', None),
                  control, dial.get('display_target'))

    def target_changed(self,picker):
        if self.syncing:return
        index=picker.get_selected()
        if index>=len(picker.visible_items):return
        selected = self.rotation.get_selected()
        if selected < len(ROTATIONS) and ROTATIONS[selected] in DISPLAY_ROTATIONS:
            # Only the press uses audio here. Keep the display label and artwork.
            self.changed()
            return
        item=picker.visible_items[index]
        name=item.get('name') or item['label'].split(' · ',1)[-1]
        from text_labels import generated_label
        name=generated_label(name,'Audio')
        self.syncing=True
        self.label.set_text(name)
        self.syncing=False
        from applications import audio_icon_png
        icon=audio_icon_png(item['id'])
        self.data[self.index].pop('target_icon_png',None)
        if icon:self.data[self.index]['target_icon_png']=icon
        self.changed()
    def refresh_icon(self,*_):
        from applications import audio_icon_png
        icon=audio_icon_png(self.target.value())
        self.data[self.index].pop('target_icon_png',None)
        if icon:self.data[self.index]['target_icon_png']=icon
        self.changed()

    def style_changed(self,style):
        if style:self.data[self.index]['appearance']=style
        else:self.data[self.index].pop('appearance',None)
        store(self.owner.draft.data,getattr(self.owner,'page',0),self.index,self.data[self.index]);self.validate();self.owner.render()
    def reset_style(self,*_):self.style_changed({});self.style_rows.sync()

    def change_display(self, style):
        dial = self.data[self.index]
        if self.syncing or dial.get('display_style', 'dual_arc') == style:
            return
        if style == 'dual_arc':
            dial.pop('display_style', None)
        else:
            dial['display_style'] = style
        if self.embedded:
            store(self.owner.draft.data, getattr(self.owner, 'page', 0), self.index, dial)
            self.owner.render()

    def changed(self,*_args):
        if self.syncing:return
        target_icon=self.data[self.index].get('target_icon_png')
        appearance=self.data[self.index].get('appearance')
        display_style=self.data[self.index].get('display_style')
        plugins={k:v for k,v in self.data[self.index].items() if k in ('plugin_rotation','plugin_press')}
        if _args and _args[0] is self.rotation:plugins.pop('plugin_rotation',None)
        if _args and _args[0] is self.press:plugins.pop('plugin_press',None)
        previous = self.data[self.index]
        selected = self.rotation.get_selected()
        rotation = ROTATIONS[selected] if selected < len(ROTATIONS) else 'none'
        self.data[self.index]={'label':self.label.get_text(),'rotation':rotation,'step':round(self.step.get_value()),'press':{'type':PRESSES[self.press.get_selected()]}}
        if previous.get('rotation') != rotation and rotation == 'monitor_brightness':
            monitors = (getattr(self.owner, 'display_capabilities', None) or {}).get('monitors', {})
            if len(monitors) == 1:
                previous['display_target'] = next(iter(monitors))
        dial = self.data[self.index]
        if rotation == 'monitor_brightness' and previous.get('display_target'):
            dial['display_target'] = previous['display_target']
        if dial['press']['type'] == 'display':
            dial['press'].update(control='zoom_toggle', amount=0)
        dial.update(plugins)
        if display_style is not None:self.data[self.index]['display_style']=display_style
        if appearance:self.data[self.index]['appearance']=appearance
        if target_icon:self.data[self.index]['target_icon_png']=target_icon
        if self.press.get_selected() in (4,5,6) and self.media_player.value():self.data[self.index]['media_player']=self.media_player.value()
        if self.press.get_selected()==7:
            self.target.select(self.target.value(),inputs_only=True)
            self.data[self.index]['press']['target']=self.target.value()
        elif self.target.inputs_only:self.target.select(self.target.value())
        if self.target.value()!='system':self.data[self.index]['audio_target']=self.target.value()
        self.validate()
        if self.embedded:
            store(self.owner.draft.data,getattr(self.owner,'page',0),self.index,self.data[self.index])
            if _args and _args[0] is self.label:self.owner.history_group=('dial',getattr(self.owner,'page',0),self.index,'label')
            self.owner.render()
    def validate(self):
        from text_labels import valid_label
        valid=all(valid_label(dial['label']) for dial in self.data)
        dial = self.data[self.index]
        rotation = dial['rotation']
        audio_press = dial['press']['type'] in ('mute_toggle', 'push_to_talk')
        display_rotation = rotation in DISPLAY_ROTATIONS
        if display_rotation != self.target_in_behavior:
            if display_rotation:
                self.group.remove(self.target)
                self.behavior.add_row(self.target)
            else:
                self.behavior.remove(self.target)
                self.group.add(self.target)
            self.target_in_behavior = display_rotation
        self.target.set_title('Press audio target' if display_rotation else 'Audio target')
        self.behavior.set_subtitle('Adjustment step and dial press options' if display_rotation and audio_press
                                   else 'Adjustment step and accessory options')
        self.icon_refresh.set_visible(not display_rotation and self.target.value().startswith('app:') and (rotation == 'volume' or dial['press']['type'] == 'mute_toggle'))
        self.label_error.set_text('Use 1–24 visible characters. Emoji are supported.' if not valid else '')
        self.label_error.set_visible(not valid)
        self.media_player.set_visible(self.press.get_selected() in (4,5,6))
        self.target.set_visible(rotation == 'volume' or audio_press)
        self.display_picker.set_visible(not dial.get('plugin_rotation') and (
            rotation in ('volume', 'brightness', 'monitor_brightness') or (rotation == 'none' and self.press.get_selected() in (1,7))))
        steps = {'night_light_warmth': '100 K steps per tick', 'desktop_zoom': '0.1× steps per tick'}
        self.step.set_title('Device steps per click' if dial.get('plugin_rotation', {}).get('schema') == 2
                            else steps.get(rotation, 'Percent per tick'))
        self.sync_display_rows()
        if any(d['rotation'] == 'monitor_brightness' and not d.get('display_target') for d in self.data):
            self.apply.set_sensitive(False);self.status.set_visible(True);self.status.set_text('Choose a monitor for brightness.');return
        if any(d['press']['type']=='push_to_talk' and not d.get('audio_target','').startswith('input:') for d in self.data):
            self.apply.set_sensitive(False);self.status.set_visible(True);self.status.set_text('Choose a named microphone for push to talk.');return
        self.apply.set_sensitive(bool(valid));self.step.set_sensitive(self.rotation.get_selected()!=0 or bool(self.data[self.index].get('plugin_rotation')))
        self.status.set_visible(not valid or not self.embedded)
        self.appearance_group.set_subtitle('Custom style' if self.data[self.index].get('appearance') else 'Theme defaults')
        self.status.set_text(('Save and Apply sends your changes to the device.' if self.embedded else 'Done returns to Edit Layout. Save and Apply sends your changes to the device.') if valid else 'Labels need 1–24 visible characters. Emoji are supported.')
    def use(self,_button):
        for index,dial in enumerate(self.data):store(self.owner.draft.data,getattr(self.owner,'page',0),index,dial)
        self.owner.render()
        if self.dialog:self.dialog.close()

class Dials(Adw.Dialog):
    """Compatibility dialog using the same properties as the integrated canvas."""
    def __init__(self,owner):
        super().__init__(title='Dial controls',content_width=480,content_height=480)
        self.controls=DialControls(owner)
        self.controls.dialog=self
        self.set_child(self.controls)
        self.present(owner)

    def __getattr__(self,name):
        controls=self.__dict__.get('controls')
        if controls is not None:return getattr(controls,name)
        raise AttributeError(name)
