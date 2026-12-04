# Quality gates and CI

The shared gate is scripts/check.sh; just check delegates to it. It runs formatting,
Clippy, all unit/integration tests and cargo-deny checks for advisories, license
allowlist, duplicate versions, wildcard requirements and unapproved sources.
RustSec data is refreshed on online runs; offline success is not current verification.

Use cargo-deny 0.20.2 on PATH or set `DECKSMITH_CARGO_DENY` to its executable.
The full gate requires Rust stable with rustfmt and Clippy, a C compiler,
pkg-config, libudev headers, and `dbus-run-session`. It runs without attached
hardware.

The Gitea `.gitea/workflows/quality.yaml` workflow uses manual dispatch and a
runner labeled `decksmith-linux`. It runs the shared gate and the
[Homebridge companion checks](openhomeb-runtime.md#companion-checks-from-a-clean-checkout).
The checkout action is pinned and its credentials are not persisted. The
AI-server VM qualification checks staged installation and native Studio
workflows independently of that workflow.

## Native Studio regression

The GTK workflow check, `apps/decksmith-studio/check_studio_workflows_gtk.py`,
runs with two VirtualDecks, an isolated D-Bus session and temporary profiles.
The page-fit case opens **Fit page** before selecting any keys, chooses source
and destination pages, confirms cancellation retains placement, then stages
the copy and confirms it is a single undoable draft edit. The final candidate's 12-VM qualification used
this check. [See the Fedora acceptance and VM results.](checkpoints/2026-12-03-fedora45-studio-workflows-acceptance.md#chooser-matrix-results)

The Display controls regression checks GNOME capability detection with
fixtures, monitor target selection, and separation of dial rotation from
an audio press target. [Display controls qualification](checkpoints/2026-12-04-fedora45-display-controls-acceptance.md#ai-server-qualification)

References:
- https://docs.gitea.com/usage/actions/quickstart/
- https://embarkstudios.github.io/cargo-deny/
