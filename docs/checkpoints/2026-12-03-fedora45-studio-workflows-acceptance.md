# Fedora 45 acceptance for Studio editing workflows

On December 3, 2026, the maintainer tested the Studio candidate on Fedora
Workstation 45 with a physical Stream Deck Plus and MK.2 and confirmed it
worked well. This is the maintainer's acceptance of the candidate as a whole.

| Field | Value |
| --- | --- |
| Accepted desktop build | `1.5.2-148583a2915b` |
| Candidate source snapshot | `7956fb5cfad58dfd3864bf0ee49acacc0eee50f3` |
| App archive SHA-256 | `820a36332e2defbdd984f2333d893989c08fc29df8a2905d124837e4644503e7` |
| Rollback build | `1.5.2-2e5859ebd12c` |

The candidate adds All Decks, cross-Deck key copy, page fitting, bulk key
styling, draft review, single-key restore, a live control map, target usage,
page-rule inspection and layout rehearsal. The install check confirmed
both Decks were connected and returning previews and that both saved
layouts, settings and icons matched the pre-install backup.

## AI-server pre-merge qualification

The first pass completed on all twelve test guests. Eight passed with the
exact desktop archive, including the Fedora and Ubuntu guests and the three
rolling-release guests. Both Debian 13 guests passed with the portable
bundle `1.5.2-bcba6d030deb`. That bundle uses the same source snapshot and
has byte-identical runtime files apart from the daemon and CLI binaries.
The desktop archive requires glibc 2.43, so Debian 13 and Pop!_OS 24.04 used
the portable bundle.

Both Pop!_OS guests passed staged installation and the basic native Studio
smoke checks. Both timed out in the extended page-fit workflow on the first
pass and again with a longer timeout. The diagnostic run passed on COSMIC
under isolated X11. On the fresh Pop!_OS guest running Wayland, the page-fit
confirmation remained the visible dialog after the test selected Cancel.
Both diagnostics used libadwaita 1.5 and GTK 4.14. The intermittent result
holds the merge pending reliable page-fit confirmation and cancellation.

Server evidence directory:
`~/.local/share/decksmith-test-host/manual-runs/20261203-studio-workflows-matrix.lx1qeyed`.
The first pass, retries and diagnostics each leave all twelve guests shut off.

## Page-fit fix qualification

The follow-up candidate `1.5.2-4d40f911e1d1` (`ec63696ebcd0c98c263b50fa870f3fda2884e21a`) keeps key
placement and review in one dialog. Cancel returns to the same placements,
and Stage copy closes the dialog and stages the selected keys as a single
undoable edit. The GTK regression check waits for the dialog content to be
mapped before pressing its controls.

All twelve guests passed on December 3, 2026. Both Pop!_OS guests passed the
workflow three times in separate private sessions, including the Wayland
fresh-installer guest. Eight guests used the exact Fedora archive and four
used the portable archive `decksmith-1.5.2-7ebee0db09db.tar.gz`.
The two artifacts differ in their daemon and CLI binaries and have identical
remaining runtime files. All guests were confirmed shut off after testing.

Fedora archive SHA-256: `90dcc848735668b38b70b8759396ff671df10b6e8b8fd0c0fa48cf7ac3383dc4`.

Server evidence directory: `~/.local/share/decksmith-test-host/manual-runs/20261203-page-fit-final-matrix.Q3iYMHXb`.
The original desktop acceptance above applies to `1.5.2-148583a2915b`.

## Fit page chooser acceptance

On December 3, 2026, the maintainer confirmed that the new **Fit page**
chooser works with both physical Decks on Fedora Workstation 45. This build
opens the source and destination page chooser directly from **All Decks**.
The maintainer tested it after installation on the desktop with a Stream Deck
Plus and an MK.2.

| Field | Value |
| --- | --- |
| Accepted desktop build | `1.5.2-75d76c381285` |
| Candidate source snapshot | `576c3ddee4811a04a2074d6b19979bbfb230f737` |
| App archive SHA-256 | `dada76aae1812ddc0264263139a36d4386b86e9541c43d4a0ae4f1b2bc754490` |
| Rollback build | `1.5.2-4d40f911e1d1` |

### Chooser matrix results

All twelve AI-server VMs passed with source `576c3ddee4811a04a2074d6b19979bbfb230f737`.
Eight guests used the exact accepted Fedora archive. Both Debian 13 and both
Pop!_OS guests used the portable archive
`decksmith-1.5.2-a876deaa797e.tar.gz` from that source. The portable
daemon and CLI use a compatible glibc baseline. The remaining runtime files
match the desktop archive byte for byte.

All guests exercised Fit page directly from All Decks, page selection,
cancellation with placements retained, and staging as one undoable draft.
Both Pop!_OS guests passed the workflow three times in separate private
sessions. All twelve guests were shut off afterward.

Server evidence directory: `~/.local/share/decksmith-test-host/manual-runs/20261203-fit-page-chooser-matrix.WDDQeyiR`.
