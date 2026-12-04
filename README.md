# Decksmith

**Open Control, Forged for Linux.**

Launch apps, tune a microphone, switch pages, and keep an eye on your system
from the controls under your fingertips. Decksmith is a native GTK4/libadwaita
app for **Stream Deck +** and the **standard 15-key Stream Deck MK.2**. Use one
or both, each with its own pages, controls, and brightness. Background controls
keep working when you close Studio. Core controls work without a cloud account.

[Install V2](#install) · [Explore the new Studio](#whats-new-in-v2) ·
[Documentation](docs/README.md) · [Report an issue](https://github.com/infamous-pattern/decksmith/issues)

## What’s new in V2

![Stream Deck Plus in the redesigned Keys & Dials workspace, with three dial display options and the selected dial's preview](docs/images/decksmith-studio-keys-and-dials.png)

- **Find and edit controls across your Decks.** Press **Ctrl+K** to find a key
  or dial by label, action, target, page, or Deck. **Locate on Deck** highlights
  it in the preview. Single-click to edit. On the active page of a ready Deck,
  double-click a saved **Open application** key to launch it, or use **Test
  Action** on a supported saved control. [Tour Studio](docs/interface-tour.md#redesigned-studio)
- **Copy keys and fit pages across Decks.** Drag or copy a key in **All
  Decks**, or use **Fit page** to pick which keys go where. Review replacements
  and skipped keys before staging the destination draft. Use **Review changes**
  to see what’s pending across your Decks. [Copy keys and fit pages](docs/USER_GUIDE.md#work-across-decks)
- **See what your machine is doing.** Put CPU, RAM, disk usage, network rates,
  GPU usage, or GPU memory on a key. Choose a number, line graph, or histogram,
  set its color and weight, and pick which AMD, NVIDIA, or Intel GPU to monitor.
  Studio shows setup hints when a GPU needs an additional tool.
  [Set up system monitors](docs/system-monitors.md)
- **Put your display on a dial.** Adjust a supported monitor’s brightness,
  change Night Light warmth, or adjust GNOME desktop zoom from a key or a Plus
  dial. Studio detects what your current desktop and monitor expose.
  [Set up display controls](docs/display-controls.md)
- **Tune audio with a live preview.** Choose **Dual-arc**, **Single-arc**, or
  **Classic bar** for an audio dial, and see the new style before you apply it.
  The dual-arc style shows both configured volume and audio activity.
  [See the dial styles](docs/audio-meters.md)
- **Recover an optional Homebridge assignment.** See bridge, discovery, and
  saved-accessory status separately. If an accessory goes missing, review and
  stage a compatible replacement while keeping the rest of the control intact.
  [Rebind an accessory](docs/openhomeb-runtime.md#replace-a-missing-accessory-in-studio)

## Core controls

- Build per-Deck pages, launch apps and websites, control media, and switch pages
  with the foreground app using the optional GNOME extension.
- Adjust application, output, microphone, and system-sound levels. Use mute,
  push-to-talk, and live audio activity feedback on the Stream Deck +.
- Make the layout yours with labels, images, themes, and bundled fonts. Choose
  per-device brightness, optional Auto-Lock, and background startup at login.

![Example Stream Deck Plus touch strip showing speaker, browser, and microphone audio alongside Deck brightness](docs/images/decksmith-dial-gauges.png)

[Read the V1.5 release notes](docs/v1.5-release-notes.md) ·
[Watch the earlier desktop tour](https://www.youtube.com/watch?v=wQgieOBo1VM) ·
[See the current Studio gallery](docs/interface-tour.md)

## Install

Choose a V2 download below and follow the [signed manual installation guide](docs/v2-verified-installation.md).
Run the installer as your regular desktop user. A prebuilt bundle does not require Rust.
The [one-command installer](docs/install-decksmith.md) remains available for V1.5.2 and the earlier previews.

Open **Decksmith** from your app menu, close any other Stream Deck controller,
and choose **Start** under **Background controls**. Use **Start Decksmith at
login** if you want controls available automatically. Existing layouts and
startup preferences are preserved when updating.

### Downloads and compatibility

Prebuilt downloads are per-user bundles for **Linux x86_64**.

| System | Availability |
|---|---|
| Fedora Workstation 44 and 45, GNOME/Wayland | **Supported.** [Decksmith 2.0.0](https://github.com/infamous-pattern/decksmith/releases/tag/v2.0.0) |
| Debian 13, GNOME/Wayland | [Experimental Debian V2 preview](https://github.com/infamous-pattern/decksmith/releases/tag/v2.0.0-debian-preview.1) |
| Ubuntu 26.04, GNOME/Wayland | [Experimental Ubuntu V2 preview](https://github.com/infamous-pattern/decksmith/releases/tag/v2.0.0-ubuntu-preview.1) |
| Pop!_OS 24.04, COSMIC | [Experimental COSMIC V2 preview](https://github.com/infamous-pattern/decksmith/releases/tag/v2.0.0-popos-preview.1) |
| openSUSE Tumbleweed, Arch Linux, and Omarchy | Experimental VM targets. [Portable Linux V2 preview](https://github.com/infamous-pattern/decksmith/releases/tag/v2.0.0-portable-preview.1) |

See [hardware support and qualification](docs/hardware-support-matrix.md) for
coverage and limits. Candidate VM results use virtual Decks. Studio checks on
Arch Linux and Omarchy used an isolated X11 display. Physical-device checks are
documented separately.
[Other development test platforms](docs/ROADMAP.md#os-testing-host-policy--october-10)

## Help and development

- **Using Decksmith** · [Studio user guide](docs/USER_GUIDE.md) ·
  [Audio targets and meters](docs/audio-controls-foundation.md) ·
  [Back up and recover a layout](docs/layout-packages.md)
- **Troubleshooting** · [Installation, USB access, and rollback](docs/installation.md) ·
  [Control status and feedback](docs/control-feedback.md)
- **Contributing** · [Development setup](docs/DEVELOPMENT.md) ·
  [Roadmap](docs/ROADMAP.md) · [Security reporting](SECURITY.md)

For bug reports, include your distro and desktop session, the build shown in
**About**, the Deck model, and the steps to reproduce. Remove private details
from any attached logs or screenshots.

## License and trademarks

Decksmith is [Apache-2.0](LICENSE). Bundled [fonts](assets/fonts/README.md) and
[icons](docs/appearance-and-icons.md) have separate notices. Elgato and Stream
Deck are trademarks of Corsair Memory, Inc. Decksmith is an independent project.

Decksmith is built with human design, review, and testing, with ChatGPT/Codex
assistance. [Support Decksmith](https://buymeacoffee.com/infamouspattern).
