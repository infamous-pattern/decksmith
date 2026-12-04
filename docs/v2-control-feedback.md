# V2 control feedback and touchscreen preview

## Read the selected audio control

In Studio, go to **Keys & Dials** and select an audio key or dial on the
connected Deck's active page. **Live audio** reports the observed volume and
mute state of that saved control's target. **Target unavailable** means the
audio service could not provide a current reading for that target.

The readout follows the applied layout, including a dial's page-specific
override. Finish edits with **Save and Apply** to see their live result.
When the service loses its active device context or the editor has unsaved
layout changes, the live row is hidden. The level reports the target’s
current setting, which can change independently of Decksmith actions.

## Studio key and touch-strip previews

Studio's device workspace polls for changes without transferring the image
again when its frame revision is current. Each revision belongs to one daemon
instance, device, draft, page and surface. Changes to device context, including
reconnect and resume, request a fresh frame. The daemon keeps only the latest
draft's key and touch-strip frames and uses the existing renderer. The original
preview method is available for older Studio and daemon combinations.

In three paired AI-server runs with two VirtualDecks, each 10-second sample
made 200 touch-strip requests and 10 key requests. Image replies fell from
51.46 MB to 0.59 MB. The two first frames matched the baseline pixel for pixel,
and the other 208 replies carried no image. Median daemon CPU during the
samples fell from 17.6% to 3.5% of one core. These measurements cover an
unchanged preview on a private D-Bus session with simulated devices.

On December 3, 2026, the maintainer verified the Fedora 45 candidate
`1.5.2-8d35cd28384a` with a Stream Deck Plus and MK.2. Studio redrew an
unsaved edit, followed page and device switches, and kept live monitor
readings current. Studio resumed updating after suspend and unlock, and
the Plus key and touch-strip previews updated after a same-port USB
reconnect. A read-only check confirmed fresh frames for both Decks after
wake. After the Plus reconnected, its prior revisions returned full key
and touch-strip frames, followed by zero-byte image replies when unchanged.
The same source snapshot passed staged installation, native Studio and
VirtualDeck checks across all 12 AI-server VMs.

## Try the touchscreen preview

This virtual touchscreen preview remains experimental. It is available from
the source checkout and runs separately from the Studio and background service.

Start the source-only example in a GNOME Wayland session with GTK 4 and
Python GObject bindings installed.

```sh
python3 examples/touchscreen_preview.py
```

Move the window to the touchscreen, choose **Enable slider**, and drag.
**Applied** shows the settled value of the simulated output. The panel keeps
the most recent waiting value during a drag. Losing focus, changing the
monitor list or closing the window cancels pending samples. Choose **Enable
slider** again after returning to the panel.

### Bind one local audio output

List the outputs, then pass the exact `output:NAME` from the list:

```sh
python3 examples/touchscreen_preview.py --list-outputs
python3 examples/touchscreen_preview.py --output 'output:NAME'
```

The preview starts with the selected output's current level. **Enable slider**
arms live volume changes, and **Applied** shows the level confirmed by the
audio server. The preview adjusts volume while preserving channel balance and
mute. Screen-lock, sleep and monitor-list transitions discard pending input.
After returning, choose **Enable slider** and make a fresh gesture. If the
audio server or selected output is replaced, reopen the preview to bind it
again. Closing the preview leaves the real output at its last applied level.
The example runs independently of the Decksmith service, profiles and the
VirtualDeck test adapter.

### Fedora 45 mouse qualification

On November 30, 2026, the maintainer tested the preview with a physical mouse
on Fedora 45 GNOME Wayland and one LG UltraGear DisplayPort audio output. The
starting level was 40%. The test wrapper held a pending 41% drag long enough
to perform each transition and counted volume write attempts.

| Desktop transition | Observed result |
| --- | --- |
| Lock and unlock | GNOME reported both transitions. The preview discarded the queued drag and made zero volume write attempts in the corrected trial. |
| Suspend and resume | The kernel recorded deep suspend and resume. The preview discarded the queued drag, and the LG output returned at 40%. |
| DisplayPort unplug and reconnect | GTK observed the monitor disappear and return. The queued drag was discarded, and the preview rejected the old audio binding after the output identity changed. |
| Fresh drag after reopening | The maintainer reopened the preview on the current output, enabled the slider, and applied 41% with a new mouse drag. Audio-server readback confirmed the change and exact restoration to 40%, with mute unchanged. |

The fresh-drag test let the first confirmed change through, then restored the
starting level when the window closed. The first lock trial's test guard blocked
an early write attempt. The corrected trial held the timer from the start and
observed zero attempts. Earlier isolated Wayland checks also covered simulated
lock, sleep, monitor-list changes and replacement of an audio output with the
same name. Physical touchscreen input remains the next qualification step
before portable layouts.
