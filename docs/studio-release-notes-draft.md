# Decksmith 2.0.0 release notes draft

Release draft for the proposed 2.0.0 candidate. The publication date and
download links are pending.

## What’s new in Studio

- **Edit beside the Deck.** The Keys & Dials workspace keeps the device preview
  next to its settings. Select a control to edit it. Double-click a saved
  **Open application** key to launch it, or select the key and choose
  **Test Action**. Supported saved actions can also be tested from that button.
- **Preview your dial display.** Choose **Dual-arc**, **Single-arc** or
  **Classic bar** on the Stream Deck Plus. The selected dial previews the
  draft before you apply it.
- **Find a control across your Decks.** Press **Ctrl+K** for **Find Anything**.
  Search by label, action, target, page or Deck. Choose a result to jump to it,
  or use **Locate on Deck** to highlight the current control in the preview.
- **Copy keys between Decks.** Open **All Decks** to drag a key or choose
  **Copy key**. **Fit page** lets you pick two pages, place keys individually
  and review replacements and skipped keys. A staged transfer goes to the
  destination Deck's draft and can be undone in one step.
- **Review and recover edits.** Use **Studio tools** to style several keys,
  inspect active pages and target usage, rehearse a layout with simulated
  results, or stage a single-key restore. **Review changes** shows drafts
  across Decks. **Save and Apply** applies the selected Deck's draft.

## New controls and recovery

- **Read the system from a key.** Choose CPU, RAM, storage, network, GPU usage,
  or GPU memory. Use a number, a line graph, or a histogram and choose a color
  and bold weight. Pick an AMD, NVIDIA, or Intel GPU, with setup hints for
  missing tools. [System monitor guide](system-monitors.md)
- **Adjust your monitor from the Deck.** Use keys or a Plus dial for supported
  GNOME monitor brightness, Night Light warmth, and desktop zoom. A brightness
  dial selects the monitor, and an audio press action has its own target.
  [Display controls guide](display-controls.md)
- **Recover an optional Homebridge control.** Check bridge reachability,
  accessory discovery, and the assigned accessory separately. Review and stage
  a compatible replacement for a missing accessory while preserving the action
  and appearance. [Homebridge recovery](openhomeb-runtime.md#replace-a-missing-accessory-in-studio)

The [virtual touchscreen prototype](v2-control-feedback.md#try-the-touchscreen-preview)
remains an experimental source example. The Stream Deck + touch strip is
covered by the physical Deck workflows in Studio.

[View the Studio screenshots](interface-tour.md#redesigned-studio) ·
[Follow the User Guide](USER_GUIDE.md) ·
[Install and recover](install-decksmith.md)

## Qualification

The maintainer accepted the Studio workflows on Fedora Workstation 45 with a
physical Stream Deck Plus and standard 15-key MK.2, then verified **Fit page**
on both devices with candidate `1.5.2-75d76c381285`. All 12 AI-server VMs
passed the final chooser qualification. Eight ran the Fedora archive and four
ran a bundle from the same source with portable daemon and CLI binaries.
VM checks used virtual devices. The last published V1.5.2 release has its own
support and installation requirements. [Desktop and VM evidence](checkpoints/2026-12-03-fedora45-studio-workflows-acceptance.md#fit-page-chooser-acceptance) · [V1.5 release notes](v1.5-release-notes.md)

The GNOME display candidate separately passed staged install, native Studio,
and Display controls checks on all 12 VMs. The maintainer accepted the monitor
picker on Fedora 45. [Display controls evidence](checkpoints/2026-12-04-fedora45-display-controls-acceptance.md)

The maintainer then accepted Fedora candidate `1.5.2-a83fadeb275e` from
`dd07c20d` on both physical Decks and verified live LG DisplayPort brightness,
Night Light warmth, and desktop zoom. All 12 VMs passed with a portable build
from the same source. [V2 candidate acceptance](checkpoints/2026-12-04-fedora45-v2-candidate-acceptance.md)

A fresh Fedora 45 sign-in started Decksmith automatically with both Decks
ready and Studio closed. The same installed build completed the paired-device
performance observations. Both preview workloads with one selected Deck were
measured with playback paused.
[Fedora login and performance](checkpoints/2026-12-04-fedora45-v2-startup-performance.md)

The V2 candidate passed staged installation and Studio checks on all 12
AI-server guests. The maintainer accepted the V2 workflows on Fedora 45
with both physical Deck models. See the public release notes for the
download options and exact release scope.

The later signed 2.0.1 Fedora build passed the physical two-Deck check and
completed the five-minute quiet-idle follow-up.
[2.0.1 Fedora acceptance and quiet idle](checkpoints/2026-12-07-fedora45-2.0.1-acceptance.md)

## Proposed V2 downloads

| Download | Intended scope |
|---|---|
| Fedora x86_64 | Fedora Workstation 44 and 45, GNOME/Wayland, following exact-package qualification |
| Debian 13 x86_64 | Experimental GNOME preview |
| Ubuntu 26.04 x86_64 | Experimental GNOME preview |
| Pop!_OS 24.04 x86_64 | Experimental COSMIC preview |
| Portable Linux x86_64 | Experimental manual download for openSUSE Tumbleweed, Arch Linux and Omarchy |

The portable qualification on Arch and Omarchy used an isolated X11 display.
VM results cover virtual devices. Describe physical hardware and desktop
integration separately in the release support notes.

## Short announcement draft

The redesigned Decksmith Studio puts each Deck beside its settings. Find a
control across your Decks with **Ctrl+K**, preview three dial display styles,
and use **All Decks** to copy a key or fit a page onto another Deck. Review
every replacement before applying the destination layout.

## Release preparation

- [ ] Confirm the release version, date, supported platforms and download destinations.
- [ ] Build and sign the release artifacts. Verify the checksums, fresh install,
  upgrade with saved profiles, and rollback from the exact release artifacts.
- [x] Complete the five-minute quiet-idle follow-up on
  [signed 2.0.1](checkpoints/2026-12-07-fedora45-2.0.1-acceptance.md#five-minute-quiet-idle)
  with both Decks connected and no active playback observed.
- [ ] Open **About → User guide** in the release build and check its links and
  screenshots. Run the release VM matrix and verify the primary workflows on
  both physical Decks.
- [ ] Record a captioned walkthrough with sample profiles. Show the compact
  sidebar, search and highlight, then fit a page and review the destination
  draft before applying it. Add the final video and caption links to the tour.
- [ ] Review the release copy, screenshots, install instructions and support
  claims together before publication.
