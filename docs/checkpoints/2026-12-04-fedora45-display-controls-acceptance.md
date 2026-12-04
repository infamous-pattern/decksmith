# Fedora 45 acceptance for the Display controls monitor picker

On December 4, 2026, James confirmed that the monitor picker looked right in
Decksmith Studio on his Fedora Workstation 45 desktop. This accepts the picker
layout when **Turn to adjust** is set to **Monitor brightness**. The **Monitor**
picker stays in the main assignment. A separately assigned audio press exposes
**Press audio target** under **More behavior**.

| Field | Value |
|---|---|
| Accepted Fedora build | `1.5.2-ac8e05ec611f` |
| Source snapshot | `409d1dc5883f1d330ebf8d6781731ff4cb114481` |
| Fedora archive SHA-256 | `40b06b86677a1e17d12e3fcbf20170df07de7b8f8386c2967dfab10215094d4c` |
| Rollback build | `1.5.2-a2e8a046aebd` |

Deployment verification confirmed both physical Stream Decks were connected and
ready, both saved layouts and their settings matched the backup, and the
installed build detected the DisplayPort LG, Night Light warmth, and desktop
zoom. The user's acceptance covers the picker appearance. Live brightness,
warmth, and zoom effects are separate checks.

See the [Display controls guide](../display-controls.md) for assignment steps.

## AI-server qualification

On December 4, 2026, all 12 guests passed staged installation, the native
Studio smoke test, and the Display controls checks. The GTK regression moved
the audio target into **More behavior** for a monitor dial with an audio
press, confirmed changing the press target preserves the monitor label, and
confirmed switching back to audio volume restores the normal audio picker.
The matrix also covered capability detection and saving the new assignments
with VirtualDeck profiles.

Eight guests ran the exact Fedora archive. Both Debian 13 guests and both
Pop!_OS guests ran portable build `1.5.2-603ac5487b9a` from the same source
snapshot because their glibc versions predate 2.43. Only the daemon and CLI
binaries differ between the bundles. All 12 guests were confirmed shut off
afterward.
