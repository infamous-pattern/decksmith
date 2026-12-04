# GNOME display controls in Decksmith

Available in the development build. Studio detects the capabilities of the
current GNOME session and connected monitors.

In **Keys & Dials**, select a key and open **Assign a control → Display controls**.
For a Stream Deck Plus dial, open **Turn to adjust** and choose a display control.
Use **Save and Apply** to make the assignment active.

| Control | Keys | Stream Deck Plus dial |
|---|---|---|
| Monitor brightness | Brighter, dimmer, or a preset from 1% to 100% | Adjust a named monitor and see its reported brightness on the touch strip |
| Night Light warmth | Warmer or cooler | Adjust warmth in 100 K steps |
| Desktop zoom | Toggle, zoom in, or zoom out | Adjust magnification in 0.1× steps and optionally toggle zoom with the dial press |

**Monitor brightness** uses the range reported by GNOME for the selected display.
**Device brightness** controls the Stream Deck itself. Brightness assignments
remember the selected monitor on its connector. If its identity changes or it
is disconnected, the assignment becomes unavailable. Reconnect it or select a
new monitor in Studio. The brightness control requires GNOME's monitor backlight
interface and a display it reports as adjustable.

For a brightness dial, choose **Monitor** in the assignment. An audio target
appears only if you assign an audio action to the press. Set that independent
target under **More behavior → Press audio target**.

**Night Light warmth** changes the saved color temperature. Use the existing
**Night Light** system action when you also want to turn the effect on or off.
**Desktop zoom** uses GNOME's Magnifier. Zoom in and out adjust the saved
magnification, which takes effect when zoom is on.

Support depends on the GNOME session, its settings, and the monitor. A layout
can keep assignments for unavailable controls, including after importing it
on a different desktop. HDR, refresh-rate and other display-mode changes are
outside this first set of controls.

[Fedora picker acceptance and VM capability checks](checkpoints/2026-12-04-fedora45-display-controls-acceptance.md)
