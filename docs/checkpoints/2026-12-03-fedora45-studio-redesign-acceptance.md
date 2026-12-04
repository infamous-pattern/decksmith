# Fedora 45 acceptance for the Studio redesign

On December 3, 2026, the maintainer confirmed that the redesigned Studio
candidate worked on the Fedora Workstation 45 desktop after installing and
trying it with the physical Stream Deck Plus and MK.2 available.

| Field | Value |
| --- | --- |
| Accepted desktop build | `1.5.2-29d52356d933` |
| Candidate source snapshot | `3405754bc1c0b0f64590ca25628286985552a27c` |
| App archive SHA-256 | `cb5d00d54233e7ef2648b19e017a2b2ce8beb9e2f88a54dd35f0efffd68b8cef` |
| Rollback build | `1.5.2-554c7ca9e3c5` |

The acceptance covers the deck-first Keys & Dials workspace, the searchable
assignment picker, single-click selection and double-clicking a saved app key.
Before the handoff, both connected Decks reported ready and returned preview
frames. The saved device layouts, configuration and icons matched the verified
pre-install backup, and Homebridge discovery returned ready.

The accepted desktop build called the explicit launch button **Run action**.
The follow-up candidate includes the requested **Test Action** label. Its
installation and native Studio checks run across the 12 AI-server VMs before
merging this milestone.
