# Develop Decksmith

Use a source checkout for development. For everyday use, install a
[signed release](install-decksmith.md).

## Build and check

Install [build dependencies](dependencies.md#building-from-source), then run
from the repository root:

```sh
cargo build --workspace --locked
./scripts/check.sh
```

The shared gate runs formatting, Clippy, Rust tests, an isolated D-Bus
regression, and dependency checks. See the [CI guide](ci.md) for requirements
and native Studio checks. For the optional Homebridge integration, run
`bash scripts/check_companion.sh` using the [clean-checkout test setup](openhomeb-runtime.md#companion-checks-from-a-clean-checkout).

## Try the virtual device

```sh
cargo run --locked -p decksmithctl -- virtual info
cargo run --locked -p decksmithctl -- virtual emulate < examples/input.jsonl
cargo run --locked -p decksmithctl -- virtual resolve < examples/triggers.jsonl
cargo run --locked -p decksmithd -- --virtual-once
```

The emulation and trigger commands take timestamped JSON lines. They run
without physical hardware and do not control a running desktop service.
See [trigger semantics](trigger-resolver.md) and the
[VirtualDeck hardware-in-loop decision](adr/0009-virtualdeck-hardware-in-loop.md).

## Find your way around the source

| Area | Location |
|---|---|
| Device geometry and raw event types | `crates/decksmith-core` |
| Device interface, VirtualDeck, and Linux HID adapters | `crates/decksmith-device` |
| Background controls, assignments, and rendering | `apps/decksmith-daemon` |
| GTK4/libadwaita editor | `apps/decksmith-studio` |
| Command-line client and virtual diagnostics | `apps/decksmith-cli` |
| GNOME panel and foreground-app integration | `extensions` |
| Runtime package and installation helpers | `packaging` and `scripts` |

Build a local bundle with `python3 scripts/build-bundle.py`. The builder bundles
documentation and assets listed in `packaging/runtime-files.txt` and records
the source and file hashes. Follow [staged installation and recovery](installation.md)
to try a bundle in isolation, and [release authenticity](release-authenticity.md)
for signed distribution.

[Contributing](../CONTRIBUTING.md) · [Technical architecture](TECHNICAL_ARCHITECTURE.md) ·
[Roadmap](ROADMAP.md)

The original design archive and provenance are kept in the source checkout
under `baseline/` and `docs/baseline-status.md`.
