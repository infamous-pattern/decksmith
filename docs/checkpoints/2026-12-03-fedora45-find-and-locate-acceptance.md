# Fedora 45 acceptance for Find Anything and Locate on Deck

On December 3, 2026, the maintainer confirmed that **Find Anything** and
**Locate on Deck** worked with both the physical Stream Deck Plus and MK.2 on
Fedora Workstation 45.

| Field | Value |
| --- | --- |
| Accepted desktop build | `1.5.2-2e5859ebd12c` |
| Candidate source snapshot | `476643a25a823b739c1219d947ca8346d665d9a0` |
| App archive SHA-256 | `2ef21295867ecfbbe10133d37482a7f1bdea2a514f3ffacc1c15af19c10dc8ce` |
| Rollback build | `1.5.2-e6b8defbacfe` |

**Find Anything** opens results from saved profiles and Studio drafts directly
in Keys & Dials. **Locate on Deck** brings the selected control into view and
highlights it in Studio’s Deck preview.

The installation check confirmed both Decks were ready and returned previews.
Their saved layouts, configuration and icons matched the verified pre-install
backup. The packaged AI-server check used two VirtualDecks to verify saved and
draft results, the location marker, and off-page browsing. The pre-merge
12-VM matrix uses a portable bundle with the same Studio code.
