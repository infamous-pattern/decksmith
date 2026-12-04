# Interface tour

## Redesigned Studio

These screenshots show the development Studio with sample layouts for a
Stream Deck Plus and an MK.2. [Open the Studio User Guide.](USER_GUIDE.md)

### Edit a key or dial

**Keys & Dials** shows the full Deck beside the selected control’s settings.
For an audio dial, choose **Dual-arc**, **Single-arc** or **Classic bar** and
check the result in the touch-strip preview.

![Stream Deck Plus with Dial 1 selected and three display choices beside its touch-strip preview](images/decksmith-studio-keys-and-dials.png)

At narrower widths the sidebar collapses to icons. **Home** shows connection
and background control settings for the selected Deck.

![Home in a narrow window with a compact icon sidebar, Edit controls and device settings](images/decksmith-studio-home-compact.png)

### Find a control

Press **Ctrl+K** or click the magnifier to open **Find Anything**. Search by
label, action, target, page or Deck. Select a result to open its workspace.
**Locate on Deck** highlights its position in the Studio preview.

![Find Anything showing matches for volume on Home and Work pages](images/decksmith-studio-find-anything.png)

![The matching dial and touch-strip section outlined in the on-screen Stream Deck Plus](images/decksmith-studio-locate-on-deck.png)

### Transfer keys and review changes

The grid icon opens **All Decks**. To copy one key, drag it onto a destination
key or select both positions and choose **Copy key**. Choose **Fit page** to
place several keys from one page onto a page on another Deck.

![All Decks with a page selector and key grid for each Deck and Fit page available](images/decksmith-studio-all-decks.png)

Choose **From page** and **To page**, then **Choose placement**. When fitting a
larger page onto the Plus, move overflow into available positions or choose
**Leave unplaced**.

![Choose pages to fit with MK.2 Home as the source and Stream Deck Plus Home as the destination](images/decksmith-studio-fit-choose-pages.png)

![Placement list with one key assigned to a Plus slot and the remaining keys set to Leave unplaced](images/decksmith-studio-fit-placement.png)

Choose **Review placement** to see replacements and skipped keys. **Stage copy**
puts the reviewed changes into the destination draft.

![Review page fit shows the destination replacement and the keys that will remain unplaced](images/decksmith-studio-fit-review.png)

Open **Studio tools → Review changes** to see which Decks have drafts.
Select the destination in Studio and choose **Save and Apply** when ready.
[Follow the transfer walkthrough.](USER_GUIDE.md#work-across-decks)

![Review changes lists one draft key on Stream Deck Plus with Save and Apply this Deck available](images/decksmith-studio-draft-review.png)

### Set up live controls

- **System monitors** use the same key editor. Choose a metric, set the source
  when asked, and pick a number, line graph, or histogram. [Set up a monitor](system-monitors.md)
- **Display controls** let a key or Plus dial adjust brightness, Night Light
  warmth, or zoom when GNOME exposes that capability. [Choose a display target](display-controls.md)
- **Homebridge** separates bridge, discovery, and accessory status. Review a
  compatible replacement from the affected control. [Rebind an accessory](openhomeb-runtime.md#replace-a-missing-accessory-in-studio)

## Earlier interface captures

The screenshots below use demonstration layouts from earlier development
builds. Their labels and panel placement reflect those builds.

The editor includes 14 bundled font choices: Sans, Serif, Monospace, Roboto,
Open Sans, Lato, Montserrat, Oswald, Raleway, Poppins, Nunito, Merriweather,
Source Sans 3, and Viking Runes (decorative). The rune option converts letters
for display while preserving the original label text. Fonts work offline and
use the same renderer for the preview and physical device.
[Font sources and licenses](../assets/fonts/README.md).

The offline icon library includes **Rune Outline** and **Tabler** artwork. New
media and system assignments prefer Rune where available; existing saved artwork
is preserved. Outline icons follow the key's text color and page theme.
[Icon library and asset licenses](appearance-and-icons.md).

When launched with background controls stopped, Decksmith offers to start them
or continue without them. **Quit Decksmith**, **Stop Background controls**, and
normal system shutdown clear all keys and the touch strip. Closing only the
editor leaves background controls running.

**Home — device status, background controls, login startup and device settings.**

![Decksmith Home with device preview and background-control settings](images/decksmith-home.png?v=914df36b4fe4)

**Pages — organize pages, assign automatic switching and edit shared appearance.**

![Decksmith Pages with page selection and theme settings](images/decksmith-pages.png?v=3699dfce7f8b)

**Keys — assign actions, edit labels and customize artwork in the same window.**

![Decksmith key editor showing a Lock Desktop system action](images/decksmith-keys.png?v=398cb45aebf1)

**Dials — choose audio targets, rotation and press behavior, and touch-strip styling (classic bar shown).**

![Decksmith dial editor with audio assignment and touch-strip preview](images/decksmith-dials.png?v=e5c77595d635)

[View the earlier About page](images/decksmith-about.png?v=9f9747314fbe) or
[earlier Plugins page](images/decksmith-plugins.png?v=aa258fd1616f).

In the redesigned Studio, **Plugins → Connection setup** manages the
experimental Homebridge connection. Assign compatible accessories in **Keys &
Dials**. [See Homebridge setup and recovery.](openhomeb-runtime.md)

## Touch-strip gauge previews

These static examples show sample values from the renderer shared by Studio
and the physical Deck. See [live meters and release availability](audio-meters.md).

![Dual-arc volume and audio-activity gauges](images/decksmith-dial-gauges.png?v=0b74777f09e5)

![Muted microphone with a red crossed-out icon and red Muted text](images/decksmith-dial-gauges-muted.png?v=d8684d20ec65)

![Mixed dual-arc, single-arc and brightness styles](images/decksmith-single-arc-meter.png?v=50e23c1281bb)
