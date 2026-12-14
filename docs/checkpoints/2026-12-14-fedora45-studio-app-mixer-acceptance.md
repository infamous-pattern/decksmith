# Fedora 45 acceptance for Studio App Mixer

On December 14, 2026, James confirmed that the App Mixer worked in the installed
Fedora Workstation 45 candidate. His setup had a physical Stream Deck Plus and
MK.2. The installation check verified ready input and displays on both Decks,
active Background controls, enabled login startup, and unchanged saved profiles.
The previous release and verified backups of the settings, profiles, and plugin
setup were retained for rollback.

| Field | Value |
| --- | --- |
| Accepted build | `2.0.1-6edd0c033621` |
| Candidate source snapshot | `dd4a2bf1b832b6aba7a5e2ef3b742364f616aa11` |
| Archive SHA-256 | `9d716a8d7011a3cab9e30ad6aada84a30e2b039cc87e02869ae51d1235ba5284` |
| Preserved rollback build | `2.0.1-7760cb06735c` |

## AI-server qualification

All 12 guests passed on December 14, 2026 and returned to the shut-off state.
The guest suite verified the archive, staged the installation, exercised live
app volume and mute in a disposable PipeWire graph, and confirmed that edits to
a retired stream were rejected. Studio's GTK tests verified that recently
active apps remain assignable, with draft app mute on a virtual MK.2 key and
draft volume and mute on a virtual Plus dial. The suite also exercised the
existing Studio, OpenAction settings and package management, Dial Counter,
System Information, and selected-output PipeWire checks.

| Guest | Archive | Result |
| --- | --- | --- |
| Fedora 45 | Fedora | Pass |
| Fedora 44 | Fedora | Pass |
| Fedora 44 fresh-installer target | Fedora | Pass |
| Debian 13 | Portable | Pass on recheck |
| Debian 13 fresh-installer target | Portable | Pass on recheck |
| Ubuntu 26.04 | Fedora | Pass |
| Ubuntu 26.04 fresh-installer target | Fedora | Pass |
| Pop!_OS COSMIC | Portable | Pass |
| Pop!_OS 24.04 fresh-installer target | Portable | Pass |
| openSUSE Tumbleweed | Fedora | Pass |
| Arch Hyprland | Fedora | Pass with the private PulseAudio fixture |
| Omarchy | Fedora | Pass |

The portable archive `2.0.1-cafe372d34ad` was built from the same source snapshot.
Its SHA-256 is
`85296219880b645bc95f02146555958f7bb42d0bd30ae03331240f37dc702c07`.

Both Debian guests initially stalled at volume readback in the private
PipeWire graph. Both passed the entire guest suite after the test linked its
silent streams explicitly. The archive and guest packages were unchanged.
Arch Hyprland used a signature-verified, version-matched Arch PulseAudio module
inside its disposable graph. Both Ubuntu guests kept their existing AppArmor
user namespace restriction.

The AI-server source checks passed Python tests, Rust formatting and Clippy,
installer shell syntax, VirtualDeck replay, and the dependency checks. A
bundled-provider Rust test initially returned `ConnectionRefused`. It passed
in isolation and on both workspace reruns, including the default-concurrency
run with 398 passed and 10 ignored.

The server run is under
`decksmith-test-host/manual-runs/studio-app-mixer-20261214.5TLwDr50`.
The consolidated result is `evidence/qualification.json` in the local
`decksmith-app-mixer-vm-matrix-20261214.gzsAkVXZ` evidence directory. The
original matrix and Debian reruns are retained separately.
