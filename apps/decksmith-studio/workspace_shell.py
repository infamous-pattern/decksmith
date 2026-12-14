"""Native workspace. One editor, one draft, no hidden duplicate previews."""
from concurrent.futures import ThreadPoolExecutor
import json

from gi.repository import Adw, Gtk, Gdk, Gio, GLib, Pango
from deck_overview import DeckOverview
from editor_model import Draft
from find_controls import FindControls, controls
from studio_edits import stage_keys
import studio_tools
from i18n import gettext as tr
from validation_announcements import ValidationAnnouncements
from scroll_cues import ScrollCues

SECTIONS=(('home',tr('Home'),'go-home-symbolic'),('pages',tr('Pages'),'view-list-symbolic'),
          ('keys',tr('Keys & Dials'),'input-dialpad-symbolic'),
          ('plugins',tr('Plugins'),'application-x-addon-symbolic'),('about',tr('About'),'help-about-symbolic'))
TIPS={'home':tr('Device status, startup and brightness.'),'pages':tr('Organize pages and assign applications.'),
      'keys':tr('Edit keys, dials and the touch strip.'),
      'plugins':tr('Manage Homebridge and assign system monitors.'),'about':tr('Project information, user guide and support.')}

class WorkspaceShell:
    def __init__(self,ed,owner,toolbar,header,outer,page_scroll,preview_scroll,mode_row,intro,theme_button,layout_menu):
        self.ed=ed;self.owner=owner;self.status={};self.section='home';self.changing_page=False;self.loading_layout=False
        self.find_pool = None
        self.locate_timer = 0
        self.located = ()
        self.locate_context = None
        # Preserve Editor's monitor-aware default size. A fixed 1280x860
        # workspace can exceed the logical work area under GNOME display scale.
        ed.set_modal(False);ed.set_transient_for(None)
        ed.add_css_class('decksmith-workspace')
        self.css=Gtk.CssProvider()
        self.colors();Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(),self.css,Gtk.STYLE_PROVIDER_PRIORITY_USER+4)
        # Move existing controls, never create a second draft or preview worker.
        ed.body.remove(page_scroll);ed.body.remove(preview_scroll)
        toolbar.set_content(None);ed.set_content(None)
        self.root=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.sidebar=nav=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8,width_request=176)
        nav.set_hexpand(False);nav.add_css_class('ds-sidebar');self.root.append(nav)
        self.brand=Gtk.Label(label='Decksmith',xalign=0);self.brand.add_css_class('title-3');self.brand.set_margin_bottom(24);nav.append(self.brand)
        self.nav={};self.nav_labels={}
        for name,label,icon in SECTIONS:
            b=Gtk.ToggleButton(tooltip_text=TIPS[name]+' · Alt+'+str(len(self.nav)+1));row=Gtk.Box(spacing=10)
            row.append(Gtk.Image.new_from_icon_name(icon));caption=Gtk.Label(label=label,xalign=0,hexpand=True,ellipsize=Pango.EllipsizeMode.END);row.append(caption);self.nav_labels[name]=(caption,label)
            b.update_property([Gtk.AccessibleProperty.LABEL], [label])
            b.set_child(row);b.add_css_class('ds-nav');b.add_css_class('section-'+name)
            b.connect('clicked',lambda _b,n=name:self.navigate(n));nav.append(b);self.nav[name]=b
        right=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,hexpand=True,vexpand=True);right.add_css_class('ds-main');self.root.append(right)
        top=Adw.HeaderBar();top.set_show_start_title_buttons(False);right.append(top)
        self.find_button = Gtk.Button(icon_name='system-search-symbolic', tooltip_text=tr('Find Anything · Ctrl+K'))
        self.find_button.update_property([Gtk.AccessibleProperty.LABEL], [tr('Find Anything')])
        self.find_button.connect('clicked', self.open_find)
        top.pack_start(self.find_button)
        self.all_decks_button = Gtk.Button(
            icon_name='view-grid-symbolic', tooltip_text=tr('All Decks'))
        self.all_decks_button.update_property([Gtk.AccessibleProperty.LABEL], [tr('All Decks')])
        self.all_decks_button.connect('clicked', self.open_all_decks)
        top.pack_start(self.all_decks_button)
        self.recent_audio_apps = {}
        self.app_mixer_button = Gtk.Button(icon_name='audio-volume-high-symbolic', tooltip_text=tr('App Mixer'))
        self.app_mixer_button.update_property([Gtk.AccessibleProperty.LABEL], [tr('App Mixer')])
        self.app_mixer_button.connect('clicked', self.open_app_mixer)
        top.pack_start(self.app_mixer_button)
        self.studio_menu = Gtk.MenuButton(icon_name='view-more-symbolic', tooltip_text=tr('Studio tools'))
        self.studio_menu.update_property([Gtk.AccessibleProperty.LABEL], [tr('Studio tools')])
        actions_popover = Gtk.Popover()
        action_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for edge in ('top', 'bottom', 'start', 'end'):
            getattr(action_list, f'set_margin_{edge}')(8)
        self.studio_buttons = {}
        for label, action in (
            ('Quick control map', studio_tools.live_map),
            ('Where used', studio_tools.where_used),
            ('Why this page?', studio_tools.page_reason),
            ('Rehearse layout', studio_tools.rehearse),
            ('Style keys', studio_tools.bulk_style),
            ('Key history', studio_tools.key_history),
            ('Review changes', studio_tools.review_changes),
        ):
            item = Gtk.Button(label=tr(label), halign=Gtk.Align.FILL)
            item.add_css_class('flat')
            item.connect('clicked', self.open_studio_tool, action)
            action_list.append(item)
            self.studio_buttons[label] = item
        actions_popover.set_child(action_list)
        self.studio_menu.set_popover(actions_popover)
        top.pack_start(self.studio_menu)
        device=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3)
        self.device_menu=Gtk.MenuButton(label='Stream Deck +',tooltip_text='Choose Device · current device. Independent multi-device control is planned.')
        pop=Gtk.Popover();info=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10)
        for edge in ('top','bottom','start','end'):getattr(info,'set_margin_'+edge)(14)
        info.append(Gtk.Label(label='Choose Device',xalign=0));self.device_info=Gtk.Label(label='Stream Deck +',xalign=0);info.append(self.device_info)
        info.append(Gtk.Label(label='One device at a time in this version.',xalign=0,wrap=True))
        pop.set_child(info);self.device_menu.set_popover(pop);device.append(self.device_menu)
        self.connection=Gtk.Label(label='Checking connection…',xalign=0,ellipsize=Pango.EllipsizeMode.END,max_width_chars=32)
        self.connection.add_css_class('caption');device.append(self.connection);top.set_title_widget(device)
        actions=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4)
        history=Gtk.Box(spacing=6,halign=Gtk.Align.END);self.saved=Gtk.Label(label='Loading…');self.saved.add_css_class('caption');history.append(self.saved)
        for b in (ed.undo_button,ed.redo_button):header.remove(b);history.append(b)
        actions.append(history);saves=Gtk.Box(spacing=6)
        for b in (ed.reset_button,ed.save_button):header.remove(b);saves.append(b)
        ed.reset_button.set_label('Discard');ed.reset_button.set_tooltip_text('Restore the last saved layout for this device.')
        ed.save_button.set_size_request(145,-1);ed.save_button.set_tooltip_text('Save and apply the layout · Ctrl+S')
        actions.append(saves);top.pack_end(actions)
        self.save_reason=Gtk.Label(label='Loading layout…',xalign=0,hexpand=True,ellipsize=Pango.EllipsizeMode.END)
        self.validation_speech=ValidationAnnouncements(GLib.timeout_add,GLib.source_remove,self.announce_validation)
        self.save_reason.set_margin_start(22);self.save_reason.set_margin_end(22)
        self.save_reason.set_size_request(-1,30)
        reason_slot=Gtk.Box(height_request=30);reason_slot.append(self.save_reason);right.append(reason_slot)
        self.banner=Adw.Banner();right.append(self.banner)
        self.stack=Gtk.Stack(vexpand=True,hexpand=True,hhomogeneous=False,vhomogeneous=False)
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self.columns=Gtk.Box(spacing=0,hexpand=True,vexpand=True)
        self.preview_scroll=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.AUTOMATIC,min_content_width=598,hexpand=False,vexpand=True)
        self.preview_host=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12,hexpand=True,valign=Gtk.Align.START)
        self.preview_host.add_css_class('ds-content');self.preview_scroll.set_child(self.preview_host)
        self.preview_scroll_host=ScrollCues(self.preview_scroll)
        self.preview_scroll_host.add_css_class('ds-deck-pane')
        self.columns.append(self.preview_scroll_host);self.columns.append(self.stack)
        right.append(self.columns);ed.body=self.stack
        # Existing page list + settings get their own persistent section.
        pagebox=page_scroll.get_child()
        if isinstance(pagebox,Gtk.Viewport):pagebox=pagebox.get_child()
        page_group=pagebox.get_last_child();pagebox.remove(page_group)
        page_content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=18,hexpand=True,vexpand=True);page_content.add_css_class('ds-content');page_content.add_css_class('section-pages')
        # Scroll the whole Pages form, not a clipped wrapper around its toolbar.
        wrapper=page_scroll.get_child()
        if isinstance(wrapper,Gtk.Viewport):wrapper.set_child(None)
        page_scroll.set_child(None)
        pagebox.set_size_request(-1,-1)
        page_content.append(pagebox)
        settings=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=18,hexpand=True,valign=Gtk.Align.START)
        settings.append(page_group)
        edit=Gtk.Button(label='Edit controls',halign=Gtk.Align.START,tooltip_text='Edit the selected page’s keys and dials.')
        edit.connect('clicked',lambda *_:self.navigate('keys'));settings.append(edit)
        page_content.append(settings)
        pages_scroll=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,hexpand=True,vexpand=True)
        pages_scroll.set_child(page_content);self.pages_scroll=pages_scroll
        self.stack.add_named(ScrollCues(pages_scroll),'pages')
        # Device and property controls retain their models and selections across tabs.
        left=ed.device_column.get_child();left.remove(mode_row)
        picker=Gtk.Box(spacing=10);picker.append(Gtk.Label(label='Page',xalign=0))
        self.page_picker=Gtk.DropDown.new_from_strings([]);self.page_picker.set_hexpand(True);self.page_picker.set_tooltip_text('Choose the page to edit. Unsaved changes are kept.')
        self.page_picker.connect('notify::selected',self.page_selected);picker.append(self.page_picker);left.prepend(picker)
        tools=Gtk.Box(spacing=8)
        header.remove(layout_menu);tools.append(layout_menu)
        header.remove(theme_button)
        appearance_group=Adw.PreferencesGroup(title='Layout appearance',description='Theme and shared defaults apply across all pages.')
        self.theme_expander=Adw.ExpanderRow(title='Themes and defaults',subtitle='Current appearance · Applies to all pages')
        appearance_group.add(self.theme_expander);settings.append(appearance_group)
        self.theme_controls=None
        theme_button.set_tooltip_text('Device colors, fonts and shared defaults. App colors follow GNOME.')
        left.insert_child_after(tools, picker)
        self.editor_extras=(tools,ed.key_tools_row)
        testrow=Gtk.Box(spacing=8);self.test_row=testrow;self.test=Gtk.Button(label=tr('Test Action'))
        self.test.connect('clicked',self.test_action);testrow.append(self.test)
        self.locate_button = Gtk.Button(label=tr('Locate on Deck'), tooltip_text=tr('Highlight the selected control in the Deck preview'))
        self.locate_button.connect('clicked', self.locate_selected)
        testrow.append(self.locate_button)
        self.test_note=Gtk.Label(xalign=0,wrap=True,hexpand=True)
        self.test_note.add_css_class('dim-label');testrow.append(self.test_note)
        # ScrolledWindow has a tiny natural height; explicitly give the editor
        # the remaining page space instead of clipping it to one row.
        preview_scroll.set_vexpand(True)
        key_outer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=16);key_outer.add_css_class('ds-content');key_outer.add_css_class('section-keys')
        self.context_heading=Gtk.Label(label=tr('Keys & Dials'),xalign=0,ellipsize=Pango.EllipsizeMode.END);self.context_heading.add_css_class('title-1');key_outer.append(self.context_heading)
        key_outer.append(testrow)
        # The assignment pane owns scrolling. A second outer scroller could
        # hide its bottom cue and controls on shorter displays.
        previous_viewport=preview_scroll.get_child()
        if isinstance(previous_viewport,Gtk.Viewport):previous_viewport.set_child(None)
        preview_scroll.set_child(None);ed.workspace.set_vexpand(True);ed.workspace.set_valign(Gtk.Align.FILL);key_outer.append(ed.workspace)
        ed.workspace.remove(ed.properties)
        property_content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12,hexpand=True,valign=Gtk.Align.START)
        ed.property_column=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.AUTOMATIC,vscrollbar_policy=Gtk.PolicyType.AUTOMATIC,min_content_width=0,propagate_natural_width=False,propagate_natural_height=False,hexpand=True,vexpand=True)
        ed.property_column.set_child(property_content)
        property_content.append(ed.properties)
        ed.property_scroll_host=ScrollCues(ed.property_column);ed.workspace.append(ed.property_scroll_host)
        self.stack.add_named(key_outer,'keys')
        ed.workspace.remove(ed.device_column)
        self.preview_host.append(ed.device_column)
        ed.device_column.set_size_request(-1,-1);ed.device_column.set_hexpand(True)
        self.device_summaries = []
        # Home presents existing service/settings controls below a compact summary.
        home=owner.home_content
        viewport=home.get_child()
        box=viewport.get_child() if isinstance(viewport,Gtk.Viewport) else viewport
        if isinstance(viewport,Gtk.Viewport):viewport.set_child(None)
        home.set_child(None)
        box.prepend(self.device_summary())
        title=Gtk.Label(label=tr('Home'),xalign=0);title.add_css_class('title-1');box.prepend(title)
        home.set_child(Adw.Clamp(maximum_size=740, child=box))
        home.add_css_class('section-home');self.stack.add_named(ScrollCues(home),'home')
        if hasattr(owner,'device_row'):owner.device_row.set_visible(False)
        if hasattr(owner,'editor_row'):owner.editor_row.set_visible(False)
        self.stack.add_named(ScrollCues(self.plugins()),'plugins')
        self.stack.add_named(ScrollCues(self.about()),'about')
        outer.remove(ed.status)
        ed.status.connect('notify::label',lambda *_:(ed.status.set_visible(ed.status.get_text() not in ('No unsaved changes','Unsaved changes')),ed.status.set_tooltip_text(ed.status.get_text())))
        footer=Gtk.Box(height_request=36);footer.append(ed.status);ed.status.set_ellipsize(Pango.EllipsizeMode.END);ed.status.set_lines(1)
        ed.status.add_css_class('ds-footer');ed.status.set_margin_start(18);ed.status.set_margin_end(18);ed.status.set_margin_top(10);ed.status.set_margin_bottom(10);right.append(footer)
        owner.toasts.set_child(self.root);ed.set_content(owner.toasts)
        # Main-window responsive rule replaces the former editor-only breakpoint.
        if hasattr(owner,'install_device_picker'):owner.install_device_picker(self)
        self.navigate('home')

    def device_summary(self):
        group = Adw.PreferencesGroup()
        row = Adw.ActionRow(title=tr('Deck controls'), subtitle=tr('Loading the current page…'))
        button = Gtk.Button(label=tr('Edit controls'), valign=Gtk.Align.CENTER)
        button.connect('clicked', lambda *_: self.navigate('keys'))
        row.add_suffix(button)
        group.add(row)
        self.device_summaries.append(row)
        return group

    def open_monitor_picker(self, *_):
        if self.ed.draft is None or self.ed.pending:
            return
        self.navigate('keys')
        if self.ed.control_kind != 'key':
            self.ed.select_key(self.ed.key)
        self.ed.action_catalog.open_search('monitor')

    def arrange(self,compact):
        # Scale only on window-width changes, never on tab or control selection.
        self.compact=compact
        (self.ed.add_css_class if compact else self.ed.remove_css_class)('ds-compact')
        self.sidebar.set_size_request(68 if compact else 176,-1)
        self.brand.set_visible(not compact)
        for caption,_ in self.nav_labels.values():
            caption.set_visible(not compact)
        self.preview_scroll.set_min_content_width(420 if compact else 598)
        self.ed.grid.set_column_spacing(16 if compact or self.ed.device_model=='mk2' else 28)
        self.ed.grid.set_row_spacing(14 if compact else 18)
        for key in self.ed.keys:
            key.preview_size=(56 if self.ed.device_model=='mk2' else 68) if compact else 84 if self.ed.device_model=='mk2' else 102
            key.get_layout_manager().layout_changed()

    def colors(self):
        css=''' .decksmith-workspace .ds-main {background: @window_bg_color; color: @window_fg_color;}
        .decksmith-workspace .ds-sidebar {padding: 22px 12px; background: @sidebar_bg_color; border-right: 1px solid alpha(@window_fg_color,0.1);}
        .decksmith-workspace .ds-nav {padding: 12px; min-height: 22px; border: none; box-shadow: none; font-weight: 500; background: transparent;}
        .decksmith-workspace .ds-nav:hover {background: alpha(@window_fg_color,0.08);}
        .decksmith-workspace .ds-nav:checked {background: alpha(@accent_color,0.14); box-shadow: inset 3px 0 @accent_color; font-weight: bold;}
        .decksmith-workspace .ds-nav:focus-visible {outline: 2px solid @accent_color; outline-offset: -4px;}
        .decksmith-workspace .dial-display-option:checked {background: alpha(@accent_color,0.14); box-shadow: inset 0 0 0 2px @accent_color;}
        .decksmith-workspace button.located-control {outline: 3px solid @accent_color; outline-offset: -4px;}
        .decksmith-workspace .ds-deck-pane {background: alpha(@window_fg_color,0.035); border-right: 1px solid alpha(@window_fg_color,0.1);}
        .decksmith-workspace .ds-content {padding: 22px;}
        .decksmith-workspace.ds-compact .ds-content {padding: 10px;}
        .decksmith-workspace .ds-footer {font-size: 12px;}
        .decksmith-workspace .ds-scrollbar {min-width: 12px; padding: 0;}
        .decksmith-workspace .ds-scrollbar range, .decksmith-workspace .ds-scrollbar trough {min-width: 12px; padding: 0; margin: 0;}
        .decksmith-workspace .ds-scrollbar slider {
            min-width: 5px; min-height: 32px; margin: 0; padding: 0;
            border: 3px solid transparent; border-radius: 999px; box-shadow: none;
            background-color: alpha(@window_fg_color,0.48); background-clip: padding-box;
        }
        .decksmith-workspace .ds-scrollbar slider:hover,
        .decksmith-workspace .ds-scrollbar slider:active {background-color: @accent_color;}
        '''
        self.css.load_from_data(css.encode())

    def plugins(self):
        intro = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        intro.append(self.device_summary())
        monitors = Adw.PreferencesGroup(title=tr('Built-in monitors'))
        row = Adw.ActionRow(title=tr('System readings'), subtitle=tr('CPU, memory, storage, network, GPU and GPU memory'))
        row.set_subtitle_lines(0)
        button = Gtk.Button(label=tr('Assign monitor…'), valign=Gtk.Align.CENTER)
        button.connect('clicked', self.open_monitor_picker)
        row.add_suffix(button)
        monitors.add(row)
        intro.append(monitors)
        import os
        connection = os.environ.get('DECKSMITH_PLUGIN_LAB_CONNECTION')
        if not connection:
            from pathlib import Path
            runtime=os.environ.get('XDG_RUNTIME_DIR')
            candidate=Path(runtime)/'decksmith-plugin-lab.json' if runtime else None
            managed=Path(os.environ.get('XDG_CONFIG_HOME',str(Path.home()/'.config')))/'systemd/user/decksmith-openhomeb.service'
            if candidate is not None and (candidate.is_file() or managed.is_file()):connection=str(candidate)
        if connection:
            from plugin_lab_page import PluginLabPage
            self.plugin_lab = PluginLabPage(connection, overview=intro)
            self.owner.connect('shutdown', lambda *_: self.plugin_lab.close())
            return self.plugin_lab
        page = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        page.add_css_class('section-plugins')
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        box.add_css_class('ds-content')
        heading = Gtk.Label(label=tr('Plugins'), xalign=0)
        heading.add_css_class('title-1')
        box.append(heading)
        box.append(intro)
        page.set_child(Adw.Clamp(maximum_size=740, child=box))
        return page

    def about(self):
        scroll=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER);scroll.add_css_class('section-about')
        clamp=Adw.Clamp(maximum_size=540);scroll.set_child(clamp)
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=18)
        for side in ('top','bottom','start','end'):getattr(box,'set_margin_'+side)(28)
        clamp.set_child(box)
        logo=Gtk.Picture.new_for_paintable(self.owner.logo_texture);logo.set_can_shrink(True);logo.set_content_fit(Gtk.ContentFit.CONTAIN)
        frame=Gtk.AspectFrame(ratio=1,obey_child=False);frame.set_child(logo)
        logo_clamp=Adw.Clamp(maximum_size=112,tightening_threshold=112,child=frame);box.append(logo_clamp)
        title=Gtk.Label(label='Decksmith');title.add_css_class('title-1');box.append(title)
        box.append(Gtk.Label(label='Open Control, Forged for Linux.'))
        group=Adw.PreferencesGroup();box.append(group)
        for title,detail in [('License','Apache-2.0'),('Appearance','Follows the current GNOME theme'),('Release',self.release_id())]:
            row=Adw.ActionRow(title=title,subtitle=detail);group.add(row)
        from panel import ROOT
        links = (
            (tr('What’s New in V2'), (ROOT / 'docs/whats-new-v2.md').as_uri()),
            ('User guide', (ROOT / 'docs/USER_GUIDE.md').as_uri()),
            ('Source code', 'https://github.com/infamous-pattern/decksmith'),
            ('Buy me a coffee', 'https://buymeacoffee.com/infamouspattern'),
        )
        for title, uri in links:
            b=Gtk.LinkButton(uri=uri,label=title,halign=Gtk.Align.CENTER);box.append(b)
        copy=Gtk.Button(label=tr('Copy diagnostic information'),halign=Gtk.Align.CENTER)
        copy.connect('clicked',self.copy_diagnostics);box.append(copy)
        notice=Gtk.Label(label='Elgato and Stream Deck are trademarks of Corsair Memory, Inc. Decksmith is an independent project and is not affiliated with, endorsed by, or sponsored by Elgato or Corsair.',wrap=True,xalign=0,max_width_chars=60)
        notice.add_css_class('dim-label');box.append(notice)
        return scroll

    def release_id(self):
        from panel import ROOT
        try:return json.loads((ROOT/'release.json').read_text())['id']
        except (OSError,ValueError,KeyError):return 'Development checkout'

    def copy_diagnostics(self,*_):
        import platform
        # Deliberately exclude layout contents, URLs, application identities and paths.
        status=self.status
        report={'release':self.release_id(),'system':platform.system(),
                'gtk':f'{Gtk.get_major_version()}.{Gtk.get_minor_version()}.{Gtk.get_micro_version()}',
                'connected':status.get('connected'),'display_ready':status.get('display_ready'),
                'controls_running':status.get('running'),
                'lock_detection':status.get('auto_lock',{}).get('available')}
        self.owner.get_clipboard().set(json.dumps(report,indent=2))
        self.ed.status.set_text('Diagnostic information copied. No layout or personal targets included.')

    def navigate(self,name):
        if name not in self.nav or getattr(self,'navigating',False):return
        self.navigating=True
        self.section=name
        for widget in getattr(self,'editor_extras',()):widget.set_visible(name=='keys')
        self.preview_scroll_host.set_visible(name == 'keys')
        for key,b in self.nav.items():
            b.set_active(key==name)
            caption,label=self.nav_labels[key]
            caption.set_markup('<b>'+GLib.markup_escape_text(label)+'</b>' if key==name else GLib.markup_escape_text(label))
        self.stack.set_visible_child_name(name)
        self.navigating=False
        self.sync()

    def search_vocab(self):
        from editor import ACTIONS, ACTION_LABELS
        names = {app.get_id(): app.get_display_name() for app in self.ed.apps}
        labels = dict(zip(ACTIONS, ACTION_LABELS))
        targets = {item['id']: item.get('name') or item['label'] for item in self.ed.audio_target.items}
        return names, labels, targets

    def can_open_tools(self):
        return not self.ed.pending and self.ed.draft is not None and self.ed.get_visible_dialog() is None

    def open_app_mixer(self, _button):
        if self.ed.get_visible_dialog() is not None:
            return
        from app_mixer import AppMixer

        mixer = AppMixer(self)
        mixer.present(self.ed)
        mixer.start()

    def open_studio_tool(self, _button, action):
        self.studio_menu.popdown()
        if self.can_open_tools():
            action(self)

    def studio_profiles(self):
        ed = self.ed
        if hasattr(self.owner, 'control_search_sources'):
            local, saved = self.owner.control_search_sources()
            drafts = {identity: view.draft for identity, view in self.owner.shelf.views.items()}
            drafts[self.owner.selected] = ed.draft
            return [(device, layout, drafts[device['id']].dirty) for device, layout in local], saved
        current = {'id': getattr(ed.call, 'id', ''), 'name': getattr(ed.call, 'name', 'Stream Deck +'),
                   'model': ed.device_model}
        return [(current, ed.draft.data, ed.draft.dirty)], []

    def read_saved_profiles(self, devices):
        snapshots, unavailable = [], 0
        for device in devices:
            identity = device['id']
            try:
                response = self.owner.transport('GetProfile', GLib.Variant('(s)', (identity,)))
                profile = json.loads(response[0])
                if profile['id'] != identity:
                    raise ValueError('Wrong device reply')
                snapshots.append((device, Draft(profile['layout']).data, False))
            except (GLib.Error, OSError, ValueError, KeyError, IndexError, TypeError):
                unavailable += 1
        return snapshots, unavailable

    def finish_profile_load(self, dialog, saved, done):
        self.load_studio_data(dialog, lambda: self.read_saved_profiles(saved), done)

    def load_studio_data(self, dialog, work, done):
        if self.find_pool is None:
            self.find_pool = ThreadPoolExecutor(max_workers=1)
        future = self.find_pool.submit(work)

        def ready(task):
            if not self.ed.closed and not dialog.closed:
                done(*task.result())
            return False

        future.add_done_callback(lambda task: GLib.idle_add(ready, task))
        dialog.connect('closed', lambda *_: future.cancel())

    def load_studio_profiles(self, dialog, done):
        local, saved = self.studio_profiles()
        if saved:
            self.finish_profile_load(dialog, saved, lambda remote, missing: done(local + remote, missing))
        else:
            done(local, 0)

    def read_live_profiles(self, devices):
        try:
            initial = json.loads(self.owner.transport('ListDevices')[0])
            profiles, missing = self.read_saved_profiles(devices)
            final = json.loads(self.owner.transport('ListDevices')[0])
            if initial['runtime'] != final['runtime'] or initial['generation'] != final['generation']:
                return [], True
            sessions = {item['id']: item for item in final['sessions']}
            return [(device, layout, sessions.get(device['id'], {}))
                    for device, layout, _ in profiles], bool(missing)
        except (GLib.Error, OSError, ValueError, KeyError):
            return [], True

    def open_all_decks(self, *_):
        if not self.can_open_tools():
            return
        ed = self.ed
        active = getattr(ed.call, 'id', '')
        local, saved = self.studio_profiles()
        dialog = DeckOverview(self, local, active, ed.page)
        dialog.present(ed)
        if saved:
            loading = Gtk.Label(label=tr('Loading other Decks…'), xalign=0)
            dialog.body.insert_child_after(loading, dialog.status)

            def loaded(snapshots, unavailable):
                for item in snapshots:
                    dialog.add_card(*item)
                dialog.sync_selection()
                if unavailable:
                    loading.set_label(tr('{count} Deck profile(s) unavailable.').format(count=unavailable))
                else:
                    dialog.body.remove(loading)

            self.finish_profile_load(dialog, saved, loaded)

    def open_overview_key(self, dialog, location, changes=None):
        ed = self.ed
        identity, page, index = location
        expected = dialog.snapshots[identity][1]

        def select():
            if ed.draft.data != expected:
                ed.status.set_text(tr('This Deck’s layout changed. Open All Decks again to refresh it.'))
                return
            ed.page = page
            ed.key = index
            ed.control_kind = 'key'
            if changes:
                stage_keys(ed.draft, page, changes)
            ed.rebuild()
            self.navigate('keys')
            self.locate_selected()
            if changes:
                ed.status.set_text(tr('Copy staged. Use Save and Apply when ready.'))

        def dispatch():
            if ed.pending or ed.draft is None:
                ed.status.set_text(tr('Studio is busy. Open All Decks again when it finishes.'))
            elif identity == getattr(ed.call, 'id', ''):
                select()
            elif not self.owner.choose(identity, locate=select):
                ed.status.set_text(tr('This Deck is unavailable. Open All Decks again to refresh profiles.'))
            return False

        dialog.connect('closed', lambda *_: GLib.idle_add(dispatch))
        dialog.close()

    def open_find(self, *_):
        ed = self.ed
        if not self.can_open_tools():
            return
        active = getattr(ed.call, 'id', '')
        vocab = self.search_vocab()
        local, saved = self.studio_profiles()
        choices = [choice for device, layout, _ in local for choice in controls(device, layout, *vocab)]
        dialog = FindControls(active, choices, lambda choice: self.open_found(choice, vocab))
        dialog.loading = bool(saved)
        dialog.filter()
        dialog.present(ed)
        dialog.search.grab_focus()
        if saved:
            def loaded(snapshots, unavailable):
                dialog.choices.extend(choice for device, layout, _ in snapshots
                                      for choice in controls(device, layout, *vocab))
                dialog.unavailable = unavailable
                dialog.loading = False
                dialog.filter()

            self.finish_profile_load(dialog, saved, loaded)

    def open_found(self, choice, vocab):
        ed = self.ed

        def select():
            device = {'id': getattr(ed.call, 'id', ''), 'name': choice.deck, 'model': ed.device_model}
            if choice not in controls(device, ed.draft.data, *vocab):
                ed.status.set_text(tr('This control changed. Search again to find its current assignment.'))
                return
            ed.page = choice.page
            ed.control_kind = choice.kind
            if choice.kind == 'dial':
                ed.dial_index = choice.index
            else:
                ed.key = choice.index
            ed.action_catalog.set_expanded(False)
            ed.rebuild()
            self.navigate('keys')
            self.locate_selected()

        if ed.pending or ed.draft is None:
            ed.status.set_text(tr('Studio is busy. Search again when it finishes.'))
        elif choice.device == getattr(ed.call, 'id', ''):
            select()
        elif not self.owner.choose(choice.device, locate=select):
            ed.status.set_text(tr('This Deck is unavailable. Search again to refresh the profiles.'))

    def control_context(self):
        ed = self.ed
        index = ed.dial_index if ed.control_kind == 'dial' else ed.key
        return ed.call, ed.page, ed.control_kind, index

    def locate_selected(self, *_):
        ed = self.ed
        if ed.draft is None or ed.pending or self.section != 'keys':
            return
        self.clear_locate()
        self.locate_context = self.control_context()
        _, _, kind, index = self.locate_context
        self.located = (ed.touch_buttons[index], ed.dial_buttons[index]) if kind == 'dial' else (ed.keys[index],)
        for widget in self.located:
            widget.add_css_class('located-control')
        GLib.idle_add(self.reveal_located, self.locate_context)
        self.locate_timer = GLib.timeout_add_seconds(4, self.expire_locate)
        label = tr('Dial {number}') if kind == 'dial' else tr('Key {number}')
        ed.status.set_text(tr('Showing {control} in the Deck preview.').format(control=label.format(number=index + 1)))

    def reveal_located(self, context):
        if self.located and self.locate_context == context:
            target = self.located[-1]
            visible, bounds = target.compute_bounds(self.preview_host)
            if visible:
                top = bounds.get_y() - 6
                bottom = bounds.get_y() + bounds.get_height() + 6
                self.preview_scroll.get_vadjustment().clamp_page(top, bottom)
            target.grab_focus()
        return False

    def expire_locate(self):
        self.locate_timer = 0
        self.clear_locate()
        return False

    def clear_locate(self):
        if self.locate_timer:
            GLib.source_remove(self.locate_timer)
            self.locate_timer = 0
        for widget in self.located:
            widget.remove_css_class('located-control')
        self.located = ()
        self.locate_context = None

    def page_selected(self,picker,_):
        if self.changing_page or self.ed.draft is None:return
        i=picker.get_selected()
        if i<len(self.ed.page_rows):self.ed.page_list.select_row(self.ed.page_rows[i][0])

    def can_control(self):
        return bool(self.status.get('connected') and self.status.get('display_ready') and not self.status.get('auto_lock',{}).get('locked'))

    def update_status(self,status):
        self.status=status
        text='Locked' if status.get('auto_lock',{}).get('locked') else 'Connected' if status.get('connected') else 'Disconnected'
        self.connection.set_text(text+' · '+('Controls running' if status.get('running') else 'Controls stopped'))
        ed=self.ed;name=getattr(ed.call,'name','Stream Deck +')
        if hasattr(self.owner,'caption'):self.owner.caption.set_text(name)
        else:self.device_menu.set_label(name)
        self.device_info.set_text(name+' · '+text)
        self.banner.set_title('Device locked · layout editing remains available' if text=='Locked' else 'Device disconnected · your layout remains available' if text=='Disconnected' else '')
        self.banner.set_revealed(text!='Connected')
        if status.get('workspace_only'):
            text='Detected' if status.get('detected') else 'Not detected'
            self.connection.set_text(text+' · Saved profile workspace');self.device_info.set_text(name+' · '+text)
            self.banner.set_title('Saved profiles only · physical controls stay with your current Decksmith service');self.banner.set_revealed(True)
        ed=self.ed
        # A preset changed outside the editor: refresh only a clean draft, once.
        if ed.draft is not None and not ed.draft.dirty and not ed.pending and status.get('layout') and status['layout']!=ed.device_layout and not self.loading_layout:
            self.loading_layout=True
            def loaded(data):self.loading_layout=False;ed.loaded(data)
            ed.request(ed.load_layout,loaded)
        self.sync()

    def sync(self):
        ed=self.ed
        if self.section!='keys':ed.key_tools_row.set_visible(False)
        self.sync_layout_state()
        if ed.draft is None:self.test.set_sensitive(False);return
        if self.theme_controls is None:
            from theme_dialog import ThemeControls
            self.theme_controls=ThemeControls(ed);ed.theme_dialog=self.theme_controls
            self.theme_expander.add_row(self.theme_controls)
        self.theme_controls.sync_from_draft()
        from themes import PRESETS
        theme=ed.draft.data.get('theme')
        self.theme_expander.set_subtitle((PRESETS[theme['preset']][0] if theme else 'Current appearance')+' · Applies to all pages')
        self.changing_page=True
        names=[p['name'] for p in ed.draft.data['pages']]
        model=self.page_picker.get_model()
        if [model.get_string(i) for i in range(model.get_n_items())]!=names:model.splice(0,model.get_n_items(),names)
        self.page_picker.set_selected(ed.page);self.changing_page=False
        active = self.status.get('active_page')
        saved_pages = ed.draft.saved['pages']
        detail = tr('Active page: {page}').format(page=saved_pages[active]['name']) if (
            self.can_control() and self.status.get('layout') == ed.device_layout
            and type(active) is int and 0 <= active < len(saved_pages)
        ) else tr('Device preview and assignments')
        for summary in self.device_summaries:
            summary.set_subtitle(detail)
        if ed.control_kind=='dial':
            from dial_model import effective
            label=effective(ed.draft.data,ed.page)[ed.dial_index]['label'];control=f'Dial {ed.dial_index+1}'
        else:
            label=ed.draft.data['pages'][ed.page]['keys'][ed.key]['label'];control=f'Key {ed.key+1}'
        caption=control if label==control else f'{control} · {label}'
        self.context_heading.set_text(f'{names[ed.page]} › {caption}')
        ed.form.set_title('Assignment')
        blocked = self.run_action_blocker()
        self.test.set_sensitive(blocked is None)
        hint = tr('Double-click to open this app.') if self.selected_app() else ''
        self.test_note.set_text(blocked or hint)
        self.test.set_tooltip_text(blocked or tr('Run the selected saved key action or dial press.'))
        reason=save_reason(ed.draft.dirty,getattr(ed,'layout_valid',False),ed.pending,
                           self.status,getattr(ed,'validation_error',None))
        enabled=reason is None
        ed.save_button.set_sensitive(enabled)
        text=reason or ('Ready to save profile · Ctrl+S' if getattr(ed.call,'workspace_only',False) else 'Ready to save and apply · Ctrl+S')
        self.save_reason.set_text(text);self.save_reason.set_tooltip_text(text)
        # Ordinary save state appears once, in the fixed header.
        self.save_reason.set_visible(bool(ed.draft.dirty and reason and not ed.pending))
        ed.save_button.set_tooltip_text(text)
        self.validation_speech.update(text if ed.draft.dirty and not ed.pending and not getattr(ed,'layout_valid',False) else None)
        from dial_model import effective
        key_names=tuple(key['label'] for key in ed.draft.data['pages'][ed.page]['keys'])
        dial_names=tuple(dial['label'] for dial in effective(ed.draft.data,ed.page)) if ed.device_model=='plus' else ()
        names=(key_names,dial_names)
        if getattr(self,'accessible_names',None)!=names:
            self.accessible_names=names
            for i,label in enumerate(key_names):
                ed.keys[i].update_property([Gtk.AccessibleProperty.LABEL],[f"Key {i+1}: {label}"])
            for i,label in enumerate(dial_names):
                for button in (ed.dial_buttons[i],ed.touch_buttons[i]):
                    button.update_property([Gtk.AccessibleProperty.LABEL],[f"Dial {i+1}: {label}"])

    def sync_layout_state(self):
        ed = self.ed
        enabled = ed.draft is not None and not ed.pending
        self.find_button.set_sensitive(enabled)
        self.locate_button.set_sensitive(enabled)
        self.all_decks_button.set_sensitive(enabled)
        self.studio_menu.set_sensitive(enabled)
        self.studio_buttons['Key history'].set_sensitive(enabled and ed.control_kind == 'key')
        if self.located and (self.section != 'keys' or self.locate_context != self.control_context()):
            self.clear_locate()
        state = layout_state(ed.draft, ed.pending, self.status, ed.call, ed.device_layout)
        self.saved.set_text(state)
        self.saved.set_tooltip_text(state)

    def selected_app(self):
        ed = self.ed
        if ed.control_kind != 'key' or ed.draft is None:
            return False
        key = ed.draft.saved['pages'][ed.page]['keys'][ed.key] if not ed.draft.dirty else None
        return bool(key and not key.get('plugin') and key['action']['type'] == 'open_application'
                    and key['action'].get('desktop_id'))

    def run_action_blocker(self):
        ed = self.ed
        if ed.draft is None or ed.pending:
            return tr('Wait for Studio to finish.')
        if not getattr(ed.call, 'actions_available', True):
            return tr('Live actions are unavailable in this workspace.')
        if ed.draft.dirty or not getattr(ed, 'layout_valid', False):
            return tr('Save edits to run an action.')
        if (not self.can_control() or not self.status.get('running')
                or not self.status.get('input_ready') or self.status.get('unavailable')):
            return tr('Wait for the device to be connected, unlocked and ready.')
        if self.status.get('layout') != ed.device_layout or self.status.get('active_page') != ed.page:
            return tr('Open this page on the device to run the action.')
        if ed.control_kind == 'key':
            from system_monitors import is_monitor
            key = ed.draft.saved['pages'][ed.page]['keys'][ed.key]
            if is_monitor(key.get('plugin')):
                return tr('Monitors show readings on the active device page.')
            if key['action']['type'] == 'none' and not key.get('plugin'):
                return tr('Assign an action to this key.')
            if key['action']['type'] == 'push_to_talk':
                return tr('Hold the physical key to test push to talk.')
        return None

    def run_saved_app(self, index):
        if self.section != 'keys' or self.ed.key != index or not self.selected_app():
            return False
        return self.test_action(None)

    def test_action(self,_):
        ed=self.ed
        if self.run_action_blocker():
            return False
        slot=ed.key if ed.control_kind=='key' else ed.dial_index+8
        args = GLib.Variant('(syy)', (ed.draft.saved_document, ed.page, slot))
        def done(_):ed.render();ed.status.set_text('Action requested. Live control feedback reports the result.')
        ed.request(lambda:ed.call('TestControl',args),done,
                   'Could not test this control. Check the device, saved page and audio target; push to talk must be tested on the physical device.')
        return True

    def announce_validation(self,message):
        if self.ed.get_mapped() and self.ed.is_active():
            self.save_reason.announce(message,Gtk.AccessibleAnnouncementPriority.MEDIUM)

    def cleanup(self):
        self.clear_locate()
        if self.find_pool is not None:
            self.find_pool.shutdown(wait=False, cancel_futures=True)
        self.validation_speech.close()
        if hasattr(self, 'plugin_lab'):self.plugin_lab.close()
        Gtk.StyleContext.remove_provider_for_display(Gdk.Display.get_default(),self.css)

def layout_state(draft, pending, status, client, device_layout):
    if draft is None:
        return tr('Loading layout…')
    if pending:
        return tr('Working…')
    if draft.dirty:
        return tr('Draft changes')
    token = getattr(client, 'token', None)
    if (token and status.get('mode') == 'permanent-service'
            and status.get('layout') == device_layout
            and status.get('running') and status.get('input_ready') and status.get('display_ready')
            and status.get('connected') and not status.get('unavailable')
            and not status.get('auto_lock', {}).get('locked')
            and all(status.get(field) is not None and status[field] == token.get(field)
                    for field in ('runtime', 'connection', 'binding'))):
        return tr('Applied to device')
    return tr('Saved layout')


def save_reason(dirty,valid,pending,status,error=None):
    """One consistent explanation for the button and the always-visible status line."""
    if pending:return 'Please wait for the current request to finish.'
    if not valid:return 'Cannot save: '+(error or 'Check the highlighted fields.')
    if not dirty:return 'No changes to save.'
    if status.get('auto_lock',{}).get('locked'):return 'Unlock your desktop to save and apply. Your draft is kept.'
    if status.get('workspace_only'):return None
    if not status.get('running',True):return 'Start Background controls on Home to save and apply. Your draft is kept.'
    if status.get('unavailable'):return 'Background controls are unavailable. Your draft is kept; retry after they reconnect.'
    if status.get('mode')=='permanent-service':
        if not status.get('connected'):return 'Connect this device to save and apply. Your draft is kept.'
        if not status.get('input_ready') or not status.get('display_ready'):return 'Wait for this device to finish reconnecting. Your draft is kept.'
    return None
