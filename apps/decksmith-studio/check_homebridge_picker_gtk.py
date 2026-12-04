"""Native picker check using fixtures only; no Homebridge writes."""
import gi
gi.require_version('Gtk','4.0');gi.require_version('Adw','1')
from gi.repository import Adw,Gtk,GLib
import homebridge_picker
from homebridge_picker import HomebridgePicker,binding,label,icon_png
calls=[];replacements=[];errors=[]
items=[{'id':'a'*64,'name':'Office Socket','kind':'Socket','icon':'power-plug-symbolic','operations':['toggle','on','off','status']},
 {'id':'b'*64,'name':'Fan','kind':'Fan','icon':'weather-windy-symbolic','operations':['toggle','on','off','level','status']},
 {'id':'c'*64,'name':'Motion','kind':'Motion sensor','icon':'motion-sensor-symbolic','operations':['status']}]
catalogue={'available':True,'items':items}
class FixtureClient:
 def __init__(self,path):pass
 def catalog(self, accessory_id=None):return catalogue
homebridge_picker.LabClient=FixtureClient
app=Adw.Application(application_id='cc.senecal.Decksmith.PickerCheck')
def activate(app):
 global window,key,dial
 window=Adw.ApplicationWindow(application=app,default_width=700,default_height=700)
 box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL);window.set_content(box)
 group=Adw.PreferencesGroup();box.append(group)
 key=HomebridgePicker(lambda i,b:calls.append((i,b)),rebind=replacements.append)
 dial=HomebridgePicker(lambda i,b:calls.append((i,b)),dial=True,rebind=replacements.append)
 group.add(key);group.add(dial)
 for p in (key,dial):p.complete({'available':True,'items':items});p.set_expanded(True)
 window.present();GLib.timeout_add(200,check)
def wait_for_refresh(picker):
 loop=GLib.MainLoop()
 def tick():
  if picker.pending:return GLib.SOURCE_CONTINUE
  loop.quit();return GLib.SOURCE_REMOVE
 check_id=GLib.timeout_add(20,tick)
 timeout_id=GLib.timeout_add_seconds(4,lambda:loop.quit() or GLib.SOURCE_REMOVE)
 loop.run()
 if picker.pending:GLib.source_remove(check_id)
 else:GLib.source_remove(timeout_id)
 assert not picker.pending

def respond(dialog, response):
 def buttons(widget):
  if isinstance(widget,Gtk.Button):yield widget
  child=widget.get_first_child()
  while child:
   yield from buttons(child)
   child=child.get_next_sibling()
 button=next(b for b in buttons(dialog) if b.get_label()==dialog.get_response_label(response))
 button.emit('clicked')

def check_rebind():
 global catalogue
 key.search.set_text('')
 original=items[0]
 saved={**calls[0][1],'action':'com.infamous-pattern.openhomeb.off'}
 key.sync(saved,('page',0))
 key.complete(catalogue)
 replacement=dict(original,id='d'*64)
 another=dict(original,id='e'*64)
 catalogue={'available':True,'items':[items[2],replacement]}
 key.complete(catalogue)
 assert key.note.get_subtitle().startswith('Possible replacement: Office Socket')
 assert key.visible==[replacement] and not key.use.get_sensitive()
 key.targets.set_selected(1)
 assert key.ops==['off']
 key.apply()
 assert key.review and 'Turn off' in key.review.get_body()
 respond(key.review,'cancel')
 assert not replacements and key.saved==saved

 key.complete({'available':True,'items':[replacement,another]})
 assert not key.note.get_subtitle().startswith('Possible replacement')
 assert key.targets.get_model().get_string(1)!=key.targets.get_model().get_string(2)
 key.apply()
 assert replacement['id'][:8] in key.review.get_body()
 key.sync(saved,('page',1))
 respond(key.review,'replace')
 assert not key.pending and not replacements and not key.use.get_sensitive()

 key.complete(catalogue);key.targets.set_selected(1);key.apply()
 catalogue={'available':True,'items':[original,replacement]}
 respond(key.review,'replace')
 wait_for_refresh(key)
 assert not replacements and key.saved==saved
 assert key.note.get_subtitle().startswith('Discovery changed')

 catalogue={'available':True,'items':[replacement]}
 key.complete(catalogue);key.targets.set_selected(1);key.apply()
 catalogue={'available':False,'items':[replacement],'discovery_status':'stale'}
 respond(key.review,'replace')
 wait_for_refresh(key)
 assert not replacements and key.saved==saved and not key.use.get_sensitive()

 catalogue={'available':True,'items':[replacement]}
 legacy={'provider':saved['provider'],'action':'com.infamous-pattern.openhomeb.set','schema':1,
         'settings':{'accessoryId':saved['settings']['accessoryId'],'characteristicType':'On','targetValue':False}}
 key.sync(legacy)
 key.complete(catalogue);key.targets.set_selected(1);key.apply()
 respond(key.review,'replace')
 wait_for_refresh(key)
 assert replacements==[binding(replacement,'off')]

 # A legacy brightness dial can rebind to a light with brightness control.
 # A fan with level control is a different action.
 light=dict(items[1],id='f'*64,kind='Light',name='Desk Light')
 legacy_dial={'provider':saved['provider'],'action':'com.infamous-pattern.openhomeb.brightness','schema':1,
              'settings':{'accessoryId':saved['settings']['accessoryId'],'characteristicType':'Brightness',
                          'turnOnWhenAdjusting':False}}
 catalogue={'available':True,'items':[items[1],light]}
 dial.sync(legacy_dial)
 dial.set_expanded(True)
 wait_for_refresh(dial)
 assert dial.visible==[light] and not dial.use.get_sensitive()
 dial.targets.set_selected(1);dial.apply()
 assert 'Adjust brightness' in dial.review.get_body()
 respond(dial.review,'replace')
 wait_for_refresh(dial)
 assert replacements[-1]==binding(light,'level')

def check_partial_catalog():
 key.search.set_text('')
 original=items[0]
 saved=binding(original,'off')
 key.sync(saved, ('partial',0))
 partial={'available':True,'complete':False,'items':[items[1],items[2]]}
 key.complete(partial)
 assert key.accessory_status.get_subtitle()=='Availability unknown'
 assert not key.missing and not key.use.get_sensitive()
 key.apply()
 assert not key.review

 key.complete(dict(partial,saved_accessory={'id':original['id'],'status':'available','item':original}))
 assert key.accessory_status.get_subtitle()=='Available in discovery'
 assert key.selected_item()==original and not key.missing

 missing=dict(partial,saved_accessory={'id':original['id'],'status':'missing'})
 key.complete(missing)
 assert key.missing and key.replacement_choices==[items[1]]
 assert not key.use.get_sensitive()
 key.complete(dict(missing,items=[dict(items[1],ambiguous=True)]))
 assert key.missing and not key.replacement_choices

 key.complete({'available':True,'items':[dict(items[1],id=f'{n:064x}') for n in range(256)]})
 assert key.accessory_status.get_subtitle()=='Availability unknown'
 assert not key.missing and not key.use.get_sensitive()

def check():
 try:
  if key.pending or dial.pending:return True
  assert key.ops[0]=='toggle';key.apply();assert calls[-1][1]['action'].endswith('.toggle')
  key.search.set_text('Motion');assert key.ops==['status'];key.apply();assert calls[-1][1]['action'].endswith('.status')
  assert len(dial.visible)==1 and dial.ops==['level'];dial.apply()
  saved=calls[-1][1];dial.sync(saved)
  assert dial.accessory_status.get_title()=='Assigned accessory'
  assert dial.accessory_status.get_subtitle()=='Available in discovery'
  dial.complete({'available':True,'items':[items[0]],'bridge_status':'reachable','discovery_status':'ready'})
  assert dial.bridge_status.get_subtitle()=='Reachable'
  assert dial.discovery_status.get_subtitle()=='Ready'
  assert dial.accessory_status.get_subtitle()=='Saved accessory missing from discovery'
  dial.complete({'available':True,'items':[dict(items[1],operations=['status'])]})
  assert dial.accessory_status.get_subtitle()=='Assigned action unavailable'
  dial.complete({'available':False,'items':items,'bridge_status':'reachable','discovery_status':'sign_in_required'})
  assert dial.bridge_status.get_subtitle()=='Reachable'
  assert dial.discovery_status.get_subtitle()=='Sign-in required'
  assert dial.accessory_status.get_subtitle()=='Availability unknown'
  dial.complete(None);assert dial.saved==saved and not dial.use.get_sensitive()
  assert dial.timer is not None
  dial.set_expanded(False);assert dial.timer is None
  assert len(calls)==3
  check_rebind()
  check_partial_catalog()
  assert len(calls)==3
  assert label('Main_LED’s')=='Main LED s'  # Matches the accepted Unicode label policy.
  assert icon_png('weather-windy-symbolic')
  print('PASS: native key/dial pickers, explicit rebind, ambiguity, stale discovery, and changed control protection',flush=True)
 except Exception as e:
  import traceback
  traceback.print_exc();errors.append(repr(e))
 app.quit();return False
app.connect('activate',activate);app.run(None)
if errors:raise SystemExit(str(errors))
