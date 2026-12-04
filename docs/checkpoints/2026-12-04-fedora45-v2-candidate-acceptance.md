# Fedora 45 acceptance for the V2 candidate

On December 4, 2026, James confirmed that both physical Decks worked on his
Fedora Workstation 45 desktop. He verified the actual display changes for LG
monitor brightness over DisplayPort, Night Light warmth, and GNOME desktop zoom.

| Field | Value |
|---|---|
| Accepted Fedora candidate | `1.5.2-a83fadeb275e` |
| Source snapshot | `dd07c20db947ce89625258c05b17085cf2d2f4a7` |
| Fedora archive SHA-256 | `5d4c926d6809b063b869487f66ba77483f8300ee4ad2c81495dee7ed3de77b77` |
| Physical devices | Stream Deck + and standard 15-key Stream Deck MK.2 |
| Rollback build | `1.5.2-ac8e05ec611f` |

Deployment verification confirmed that both Decks were connected and ready,
their key previews rendered, and the Plus touch-strip preview rendered. Both
saved layouts, settings, and imported icons matched the pre-install backup.
Studio opened from the candidate, and the Homebridge companion reported
reachability and discovery ready. The exact Fedora archive passed an isolated
upgrade and rollback rehearsal.

The AI-server matrix used portable candidate `1.5.2-041e9bff48ac` from the same
source snapshot. All 12 guests passed staged install, native Studio, and
Display controls checks using virtual Decks. The Rust, Python, VirtualDeck,
dependency audit, and Homebridge companion suites passed on the host.

This checkpoint covers the reported desktop use and live display controls.
The [roadmap](../ROADMAP.md#v2-next-steps--december-1-project-review) tracks
Fedora 45 login startup, matched two-Deck performance measurements, and
physical touchscreen input. [Release authenticity](../release-authenticity.md)
describes signed release qualification.
