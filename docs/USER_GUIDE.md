# Decksmith user guide

This guide covers the redesigned Studio in development for the Stream Deck +
and standard 15-key Stream Deck MK.2. The interface was tested on Fedora 45
with both physical Decks and qualified in virtual machines. For the current
public V1.5.2 download and its supported setup, see [Install Decksmith](install-decksmith.md).
Check **About → Release** for the build you are using.
For other guides and troubleshooting, see the [documentation index](README.md).

## Workspace navigation

Choose a Deck in the header to work on its layout. The sidebar opens five
sections. Use **Alt+1** through **Alt+5** in that order. In narrow windows,
hover over the sidebar icons for their names.

| Section | Use it to |
|---|---|
| **Home** | Check connection and background controls, set startup and Auto-Lock, or adjust the selected Deck’s brightness. |
| **Pages** | Organize pages and default or application-based switching. Open **Layout appearance** for themes and shared defaults. |
| **Keys & Dials** | Edit the selected control beside the full Deck preview. |
| **Plugins** | Assign a built-in monitor or manage the optional Homebridge connection. |
| **About** | Check the release identifier or open [What’s New in V2](whats-new-v2.md) and the bundled user guide. |

The header also has **Find Anything** (magnifier), **All Decks** (grid), and
**Studio tools** (three dots). Studio follows GNOME’s light or dark appearance
and accent color. [See the workspace in the interface tour.](interface-tour.md#redesigned-studio)

Each Deck has its own pages, assignments and brightness. Selecting a device in
the editor does not change the other Deck's page. A new MK.2 starts with its own
default pages; it does not copy or resize the Plus layout. The MK.2 preview has
15 keys and no dials or touch strip. Page keys and Plus swipes navigate only the
device used; linked navigation is not part of V1.5. Foreground-app assignments
are resolved independently for each device.

On Home, apply brightness/device settings to the selected Deck. Start/Stop
background controls, login startup and Auto-Lock manage the shared service.
Stopping or quitting blanks both Decks; closing just the editor leaves them
running. A disconnected Deck retains its saved profile while the partner keeps
working. Before closing, check **Studio tools → Review changes** for drafts on either Deck.

Click a control once in the preview to edit it. To try a saved **Open
application** key, open its page on the connected and unlocked Deck. Then
double-click the key in Studio or select it and choose **Test Action**. This
launches the assigned application. **Test Action** also runs supported saved
key actions and dial presses. Hold the physical key to test push to talk. Ctrl+S saves, Ctrl+Z undoes and
Ctrl+Shift+Z redoes. Closing with unsaved changes offers Keep editing, Discard
and close, or Save and close.

Drafts survive tab changes and disconnection. Unlock or start background controls
to Save and Apply. Transparent key background uses the page color; it does not
make the physical display transparent. See [workspace behavior](workspace-ui.md).

Home and Plugins show the selected Deck’s current page summary. **Edit controls**
opens the full preview in **Keys & Dials**. The header shows **Draft changes**
for unsaved edits, **Saved layout** for a saved profile, and **Applied to device**
when the connected Deck confirms the saved profile is ready.

Use the search icon in the header or press **Ctrl+K** to open **Find Anything**.
Search for labels, actions, targets, page names, or Deck names. Results include
saved controls and unsaved edits retained in Studio. Choose a result to open its
Deck, page and control in **Keys & Dials**. **Locate on Deck** highlights the
selected key or dial in the on-screen Deck preview. The device stays on its live
page while you inspect another page in Studio.

### Work across Decks

Open **All Decks** with the grid icon. Each card shows a Deck’s page selector
and whether the profile has unsaved changes. Select a key and choose **Open
in Studio** to edit it.

**Copy one key.** Drag an assigned key to the destination, or select the source
key, select the destination key, and choose **Copy key**. Review the source,
destination and any replacement, then choose **Stage copy**.

**Fit several keys onto another Deck.**

1. Choose **Fit page** once both Deck profiles are available in **All Decks**.
2. Select **From page** and **To page** on different Decks, then choose
   **Choose placement**. The chooser starts with the pages shown in **All Decks**.
3. Choose a destination for each source key you want to place. When fitting a
   15-key MK.2 page onto the 8-key Plus, move any overflow into a free position
   or choose **Leave unplaced**.
4. Choose **Review placement** and check the replacements and skipped keys.
   **Cancel** returns to the same placements. From placement, **Back** returns
   to the page chooser so you can reverse the direction.
5. Choose **Stage copy** to open the destination draft. One **Undo** reverses
   the transfer. Choose **Save and Apply** when you want the destination Deck
   to use the draft.

A linked-page key needs a uniquely named matching page on the destination Deck.
The review lists keys whose links could not be matched. Page fitting copies key
assignments. The source layout, page rules and dials stay with their Decks.
[See the chooser, placement and draft review screens.](interface-tour.md#transfer-keys-and-review-changes)

### Inspect and review edits

Open **Studio tools** from the three-dot menu in the header.

- **Style keys** applies selected text and background settings to a set of keys
  on the page in one undoable edit.
- **Review changes** lists staged changes across Decks. **Save and Apply** saves
  the Deck currently open in Studio.
- **Quick control map** shows saved assignments on each connected Deck’s active
  page. **Why this page?** compares the page in Studio with the active page and
  shows any matching automatic page rule.
- **Where used** finds other assignments with the same target, such as an
  application, audio device, or Homebridge accessory.
- **Rehearse layout** explains what a draft control would do under a simulated
  condition. Dial turn and press are separate gestures. Rehearsal never runs a
  control.
- **Key history** compares the selected key with its last save or previous
  verified layout backup. A restore affects only that key and stays in the
  draft until you save.

## Start and edit

1. Open **Decksmith** from the application menu.
2. Start **Background controls** if they are stopped. Keep OpenDeck closed while
   Decksmith owns the Stream Deck.
3. Select the intended device, then choose **Keys & Dials**. The editor follows
   that device's current page. Use
   **Pages** to organize pages and application assignments.
4. Select a key in the preview on the left. Expand **Assign a control** to choose
   its action or monitor. Open **Appearance**
   for artwork, text placement/color, transparency, and background color.
5. Choose **Save and Apply** to send the draft to the device.

Search **Assign a control** by action or monitor name, such as `RAM`, `VRAM`,
or `launch`. Press Enter when one result matches.

Turning off **Edit keys** lets preview keys navigate between pages. It does not
turn the editor into a general launcher for every assigned desktop action.
Use the page menu to rename, duplicate, reorder, or delete pages. Page links track
renames. Key labels support mixed case, words that wrap, and up to 24 characters.
Page names support up to 24 visible characters, including emoji.

For dials, click a dial or its touch-strip section in the device preview. Its
rotation and press settings open beside the canvas, in the same editor as keys.
Use the searchable action chooser to find compatible actions. Key actions are
grouped by Audio, Media, Navigation, Applications, and General; dial actions are
grouped by Turn and Press. Changes join the layout draft immediately; **Save and
Apply** sends them to the device. Switching controls preserves edits, and Undo,
Redo, and Discard changes include dial edits. The touch strip shows the same rendered content as the physical device, scaled to
fit the preview. Saved, active layouts display the last image sent to the device;
unsaved layouts use the same Rust renderer with the latest known audio/brightness
state. Refresh runs in the background without blocking editing. The note below the
device distinguishes live, draft, disconnected and unavailable previews. New audio
targets that the device is not yet monitoring show -- until the layout is applied.
Invalid drafts retain the last valid touch-strip image with a clear status note;
Save and Apply stays disabled until the draft is valid.
Clicking an image section still selects its dial; it does not execute its action.
In **Display**, choose **Dual-arc**, **Single-arc**, or **Classic bar**. The
selected dial’s preview shows the draft style with the latest available readings.
Dual-arc separates configured volume from live audio activity. Single-arc shows
activity in the arc and the configured volume as a number. Apply the draft when
you’re ready to update the physical Deck.
See [Live audio meters](audio-meters.md) for details.
Dial settings start as shared defaults across pages. Select a dial, then choose
**Customize for this page** to change only that page. The editor shows **This page**
for an override; **Use shared settings** removes it and restores the latest shared
value. Editing **Shared settings** updates every page still inheriting that dial.
Overrides include the dial action, target, label, step and press settings. Undo/redo,
page duplication and layout export/import preserve them. **Save and Apply** makes
the draft active; switching pages then switches the dial actions and feedback
together. Existing layouts keep their assignments unchanged.

Selecting an audio target fills
the touch-strip label with its name; selecting Device brightness fills it with
Brightness. You can edit those labels afterward.

## Add a system monitor

In **Keys & Dials**, choose a key and search **Assign a control** for CPU,
Memory, Storage, Network, GPU usage, or GPU memory. **Plugins → Assign monitor…**
opens the same list filtered to monitors. Select a source for storage, network,
or GPU, then choose a number, line graph, or histogram under **Display**. Set
**Monitor color** or **Bold reading** and choose **Save and Apply**.
[GPU setup, sources, and reading status](system-monitors.md)

## Add a GNOME display control

For a key, choose **Assign a control → Display controls**. For a Plus dial,
use **Turn to adjust**. Choose **Monitor brightness**, **Night Light warmth**,
or **Desktop zoom**. For brightness, select the named **Monitor**. If you also
assign an audio action to the dial press, its own target appears under
**More behavior → Press audio target**. Choose **Save and Apply**.
[Availability and behavior](display-controls.md)

## Check or replace a Homebridge accessory

With the optional companion running, open **Plugins** to check **Bridge
reachability** and **Accessory discovery**. In **Keys & Dials**, expand
**Homebridge accessory** on the affected control to check its saved accessory.
If discovery is ready and the saved accessory is missing, review and stage a
compatible replacement before saving. A staged rebind preserves the control’s
action and appearance. [Homebridge setup and guided rebind](openhomeb-runtime.md#replace-a-missing-accessory-in-studio)

## Themes and icons

Open **Pages → Layout appearance → Themes and defaults** for Maker’s Mark, Dark, Light and High Contrast, shared fonts and color defaults. Existing custom styles remain until you choose
**Appearance → Reset to theme** on a control. For key artwork, choose
**Appearance → Icon library…** to search the 134-icon Tabler starter set or import
a local image. **Cancel** or **Escape** closes the picker without changing your
icon or pending edits. **Icon size** starts at 100%; use the compact minus/plus buttons
to adjust it in five-point steps between 10% and 100%, or type a valid percentage.
These changes preserve action assignments and join the normal
draft/undo/Save and Apply workflow. See [Appearance presets and local icons](appearance-and-icons.md)
for sharing, licenses and the link to download the full Tabler collection.

## Live control feedback

When a saved control needs attention, Studio identifies its target, problem and
next step. Amber key/dial warnings indicate unavailable or
unsupported targets. Failed actions briefly show red feedback; timeouts do not imply
success. Availability warnings recover automatically when the app/device returns.
The panel separates **Last attempt** failures from live availability, and unsaved
previews do not inherit saved-binding warnings. See [Everyday control feedback](control-feedback.md)
for the status meanings and safe checks.

## Adjust and assign app audio with App Mixer

1. In Studio, select the Deck and page you want to edit. Open **App Mixer**
   from the speaker icon in the header.
2. Start playback in an app to see it under **Active apps**. Move its volume
   slider or use its mute button. Studio applies these changes immediately
   to the app's playback streams. Browser tabs that share the same app
   identity share that setting.
3. To put the control on your Deck, choose a key or Stream Deck + dial from
   **Assign to**, then click **Assign** beside the app. A key toggles mute.
   On the Plus dial, turn for volume and press to toggle mute. The dial
   assignment applies to the current page.
4. Review the draft in **Keys & Dials**. You can use **Undo** to recover a
   replaced assignment. Choose **Save and Apply** when it is ready.

When an app's playback stream closes, the app moves to **Recently active**
and remains available for assignment. The list includes apps the mixer
has seen during this Studio session. Start playback again to bring back
the live volume and mute controls. If the list is empty, check that the
app is playing through the desktop audio service.

## Audio targets and volume

Choose Audio volume for a dial, or an Audio action for a key, then select its
Audio target. Installed audio apps are discovered at launch and refreshed while
the choices are visible. **Installed** means an app can be assigned in advance;
**Audio detected** means a matching playback stream exists. A saved missing target
stays unavailable rather than silently switching to another device or app.
Discovery includes a five-second recovery check and a manual refresh button.

An app-volume control changes its playback streams through Fedora. It does not
move the app or website's own volume slider. For example:

**YouTube volume → Brave app volume → Schiit Magni output volume**

Each stage affects what you hear. Adjusting Brave in Decksmith leaves YouTube's
slider unchanged and affects matching Brave streams, including other tabs.
Browser-based calling apps can share that same browser audio target. The
percentage on the touch strip is the selected audio target's level.

**System output** follows Fedora's default output device. When the Magni is the
default, System output and the named Magni control change the same setting.
Use App Mixer to adjust active apps individually.

Tap an audio touch-strip section to toggle its assigned target's mute state.
Horizontal swipes still change pages. Brightness-only sections ignore taps.
Named device sections and Select device keys have a bottom marker:

- Green: current default input or output.
- Gray: available, but not the default.
- Amber: unavailable or status unknown.

These markers identify the default device, not whether sound is playing. Apps
explicitly routed elsewhere may remain there when the default is changed.

## Push-to-talk

Assign **Microphone · Push to talk** to a key and select a named microphone.
To mirror it on a dial, choose **Dial press → Push to talk** and the same microphone
as its Audio target. Rotation can adjust microphone volume or have No action.

Hold a key or dial down to unmute; release to mute. Holds on either Deck can
share the same microphone: it remains open until the last valid hold ends, then
returns to Muted. Pressing Mute cancels all active holds; those original held
controls cannot reopen it until released and freshly pressed. The matching touch-strip section shows
**Muted / Live**. A push-to-talk key's marker uses green for live, gray for muted,
and amber for unavailable.

A touch-strip tap remains a mute toggle, not hold-to-talk. It can leave the mic
live until toggled or a push-to-talk hold is released. Saving an assignment does
not change the initial mute state. Check the displayed state before a call.
These controls affect Fedora's microphone source; the calling app's own mute
button is separate.

Page/layout changes and disconnects cancel holds belonging to that device; a
valid hold on the other Deck remains active. The microphone guard also
attempts to mute on lost heartbeats or background-process shutdown. An audio
service or operating-system failure can prevent that operation; the displayed
state comes from the audio service rather than assuming success.

## Media playback

Choose **Media · Play / Pause**, **Previous track**, or **Next track** on a key
or dial press. Then choose **Media player**:

- **Automatic:** initially prefers a playing player, then stays with the last
  successfully controlled player session, including while paused.
- **A named player:** controls only that app. If missing or unsupported, it does
  not fall back to another app.

Start the player and open/play media if it is not listed. Missing saved choices
remain marked Unavailable. A browser choice targets its exposed media session,
not a particular YouTube tab. Next/Previous behavior depends on the player's
playlist and supported commands.

Media actions and Audio Target volume controls use separate interfaces. Play/Pause
can work before an app exposes an audio stream for volume adjustment.

## Preserve your layout

The editor menu offers **Export layout…**, **Import layout…**, and
**Restore previous**. Export saves a portable `.decksmith` package. Imports load
as drafts: inspect them, then Save and Apply. Restore previous is one saved
previous layout, not a full version history. Undo/redo and key copy/paste operate
within the editor draft.

After an editor update, save open edits and close/reopen Decksmith to load the
new code. Restart Background controls only when the daemon itself was updated
or troubleshooting calls for it. Closing the panel does not stop background
hardware controls. Enable **Start Decksmith at login** on **Home** to start
background controls automatically when you sign in. The window stays closed;
opening the editor is optional. Changing this preference does not start or stop
the currently running controls. Existing installations keep their startup setting.

The optional GNOME panel menu opens Decksmith and starts or stops background
controls. See [desktop integration](desktop-integration.md) for installation.

Enable **Auto-Lock** under **Your device** to disable the Stream Deck controls
when your session locks. The display shows Locked and restores your page after
unlocking. If lock detection is unavailable, enabled controls stay locked until
it recovers or you turn Auto-Lock off. See [Auto-Lock](auto-lock.md).

The **Pages** sidebar in Edit layout keeps page names, assigned apps, and the default
page visible. Use **Add**, the up/down arrows, **Duplicate**, or **Delete** to manage
your pages and edit the selected page below the list. Key and dial settings appear
beside the device preview. Compact windows use smaller keys and an icon sidebar.
Hover over a sidebar icon for its label and keyboard shortcut. Changes remain in
your draft until **Save and Apply**.

To switch pages with your foreground application, open **Pages**,
select a page and choose an app under **Switch here for**, then **Save and Apply**. The GNOME extension
must be enabled. Unassigned apps select the chosen default page; manual navigation lasts
until the next app change. Select **Use as default page** in the Pages sidebar and
Save and Apply to change the default. See [automatic application pages](automatic-pages.md).

## More detail

- [Audio controls](audio-controls-foundation.md)
- [Media controls](media-controls.md)
- [Visual editor](visual-editor.md)
- [Layout packages](layout-packages.md)
- [Documentation index](README.md)
- [Remaining roadmap](ROADMAP.md)

### Audio icons and mute appearance

Each audio touch-strip panel shows a small device-type icon beside its label.
Microphones and apps have their own symbols; speakers and headphones are identified
when Fedora provides that information. Otherwise, a neutral audio symbol appears.
App dials can use their installed application icon. Select the target or use Refresh application icon, then Save and Apply. Missing artwork uses a common application symbol. Muted targets keep the normal border, show a red crossed-out icon, and replace
the volume percentage with red “Muted” text, including when mute changes outside Decksmith. Unavailable
targets show --. Unmuted input-device volume/Live readouts are green. The editor mirrors the physical strip's rendering.

The bar fill shows measured signal activity while the numerical percentage shows
configured volume. An empty bar means silence; a dash means measurement is
unavailable. Muted targets have no activity fill. Brightness retains its ordinary
set-value bar and percentage.

Brightness panels show a light-bulb icon beside the label, using the same style as
audio icons. The percentage and bar continue to show device brightness.

A thin line beneath the volume bar appears for explicitly assigned input/output
devices: green means the device is Fedora's current default, gray means it is not
the default, and amber means the default status could not be determined. This line
is not a sound-level meter and does not indicate whether audio is playing.

Audio activity fill is blue below 80, yellow from 80, orange from 90, and red from
95 on the normalized signal scale. These colors follow measured activity, not the
volume percentage; brightness stays blue.

## System controls

Key actions now include System control: Lock, Do Not Disturb, immediate Night Light, power profiles, Suspend, confirmed Reboot/Shutdown, and Bluetooth radio toggling. Configuration stays inline. See [System actions](system-actions.md) for behavior and state indicators.
Open [Display controls](display-controls.md) for monitor brightness, Night Light warmth, and desktop zoom.

### Editing context and diagnostics

Keys & Dials identifies the page and selected control in its heading. Unsaved preview means edits have not yet been sent to the device. Dial assignments identify All pages (shared defaults) or This page (an override); Appearance expands inline. Layout appearance settings affect all pages. About shows the installed build and Copy diagnostic information copies a compact status summary without layout contents, URLs or application targets.

Touch-strip titles are left-aligned with a consistent gap after the device icon. Status and percentage readouts remain centered. No Audio uses the same typography as the volume readout without a yellow outline; missing devices and failed actions retain their warning treatment.
