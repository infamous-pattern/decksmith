# Decksmith

## Control your Stream Deck on Linux

Launch apps, tune your audio, and keep an eye on your system from the keys and
dials on your desk. Decksmith is a free, open-source Linux app for the
**Stream Deck +** and **standard 15-key Stream Deck MK.2**. Set up one or both
in Studio. Your controls keep working after you close the editor.

**[Install on Fedora](docs/install-decksmith.md)**
· **[Try the demos](https://infamous-pattern.github.io/decksmith/)**
· [Other downloads](#downloads-and-compatibility)
· [Give feedback](#give-feedback)

## See Decksmith in action

### Copy a key between Decks

Copy a favorite key from one Deck to another in **All Decks**. Review the
destination draft, then choose **Save and Apply**. For a full page, **Fit page**
lets you choose the placement and review replacements before you apply them.

[![Copy a Browser key from a Stream Deck + to a Stream Deck MK.2](docs/demos/media/copy-between-decks.png)](https://infamous-pattern.github.io/decksmith/media/copy-between-decks.mp4)

[Play the captioned clip](https://infamous-pattern.github.io/decksmith/media/copy-between-decks.mp4) · [Try copying a key](https://infamous-pattern.github.io/decksmith/#copy-between-decks) · [Copy keys and fit pages](docs/USER_GUIDE.md#work-across-decks)

### Find a control and see where it sits

Press **Ctrl+K** in Studio and search by label, action, target, page, or Deck.
Open a result and choose **Locate on Deck** to highlight its position in the
Studio preview.

[Try Find Anything and Locate on Deck](https://infamous-pattern.github.io/decksmith/#find-and-locate) · [Tour Find Anything](docs/interface-tour.md#find-a-control)

### Pick a dial display that works for you

On the **Stream Deck +**, choose **Dual-arc**, **Single-arc**, or **Classic bar**
and preview the style before you apply it. Dual-arc shows the volume setting and
audio activity together.

[Try the three dial styles](https://infamous-pattern.github.io/decksmith/#dial-display-styles) · [Explore the dial displays](docs/audio-meters.md)

The demos use sample layouts and readings. I use a Stream Deck + and an MK.2
side by side on Fedora and checked both devices on 2.0.1.
[Fedora test record](docs/checkpoints/2026-12-07-fedora45-2.0.1-acceptance.md)

## Studio App Mixer preview

Open **App Mixer** from the speaker icon in Studio to adjust volume or mute
individual apps that are playing audio. Apps the mixer has seen stay available
for assignment during the Studio session, even after they stop playing.

Use **Assign** to put app mute on a key or volume and mute on a Stream Deck +
dial. Turn the dial to adjust volume and press it to toggle mute. Choose
**Save and Apply** to put the assignment on your Deck.

I tested the App Mixer on Fedora 45 with both Decks connected. This development
candidate also passed the 12-VM test matrix. The signed downloads below are for
the current 2.0.1 release.

## What else can you put on a key or dial?

- **Build pages for the way you work.** Launch apps and websites, control
  media, and use the optional GNOME extension to switch pages with the
  foreground app. Use **Test Action** in Studio to try supported saved
  controls. [Studio user guide](docs/USER_GUIDE.md)
- **Keep system stats in view.** Put CPU, RAM, disk, network, GPU usage, or
  GPU memory on a key as a number, line graph, or histogram. Choose which AMD,
  NVIDIA, or Intel GPU to watch, with setup hints for missing tools.
  [System monitor guide](docs/system-monitors.md)
- **Reach for a dial to adjust sound or light.** Control app, output, or
  microphone volume and mute. On supported GNOME setups, adjust monitor
  brightness, Night Light warmth, or desktop zoom.
  [Audio controls](docs/audio-controls-foundation.md) ·
  [Display controls](docs/display-controls.md)
- **Reconnect a Homebridge control.** The optional Homebridge integration shows
  bridge, discovery, and accessory status. Guided rebind helps you replace a
  missing accessory while keeping the rest of the assignment.
  [Homebridge recovery](docs/openhomeb-runtime.md#replace-a-missing-accessory-in-studio)

## Downloads and compatibility

Decksmith 2.0.1 ships signed per-user bundles for **Linux x86_64**.

| System | Status | Download |
| --- | --- | --- |
| Fedora Workstation 44 and 45, GNOME/Wayland | Supported | [One-command install](docs/install-decksmith.md) · [Signed Fedora bundle](https://github.com/infamous-pattern/decksmith/releases/tag/v2.0.1) |
| Debian 13, GNOME/Wayland | Experimental | [Signed Debian preview](https://github.com/infamous-pattern/decksmith/releases/tag/v2.0.1-debian-preview.1) |
| Ubuntu 26.04, GNOME/Wayland | Experimental | [Signed Ubuntu preview](https://github.com/infamous-pattern/decksmith/releases/tag/v2.0.1-ubuntu-preview.1) |
| Pop!_OS 24.04, COSMIC | Experimental | [Signed Pop!_OS preview](https://github.com/infamous-pattern/decksmith/releases/tag/v2.0.1-popos-preview.1) |
| openSUSE Tumbleweed, Arch Linux, and Omarchy | Experimental VM targets | [Signed portable preview](https://github.com/infamous-pattern/decksmith/releases/tag/v2.0.1-portable-preview.1) |

Run the installer as your regular desktop user. Open **Decksmith** from your
app menu, close any other Stream Deck controller, and choose **Start** under
**Background controls**. Updates preserve your layouts and startup preferences.

[Verify, install, or roll back](docs/v2-verified-installation.md) ·
[Hardware support and testing](docs/hardware-support-matrix.md)

## Give feedback

What did you put on your first key? What worked well, and where did you get
stuck? Please open a GitHub issue so I can keep track and follow up. For a bug,
include your distro, desktop session, Deck model, Decksmith build from **About**,
and what you did before it happened.

[Report a bug](https://github.com/infamous-pattern/decksmith/issues/new?template=bug_report.md) ·
[Suggest a feature](https://github.com/infamous-pattern/decksmith/issues/new?template=feature_request.md) ·
[Share general feedback](https://github.com/infamous-pattern/decksmith/issues/new?template=general_feedback.md)

## Contribute

Tell us how an experimental build works on your distro, make a confusing
setup step clearer, or help build Studio. Documentation and some tests can be
worked on without a physical Deck.

[Contribution guide](CONTRIBUTING.md) ·
[Development setup](docs/DEVELOPMENT.md) ·
[Roadmap](docs/ROADMAP.md) ·
[Security reporting](SECURITY.md)

## About this project

Decksmith is an independent project licensed under
[Apache-2.0](LICENSE).
Bundled [fonts](assets/fonts/README.md)
and [icons](docs/appearance-and-icons.md)
have separate notices. Elgato and Stream Deck are trademarks of Corsair Memory, Inc.

For transparency, I use ChatGPT and Codex to help with the code, debugging,
and documentation. I decide what to build, new features, and what gets tested
on my own Decks.

[Documentation](docs/README.md) ·
[Support Decksmith](https://buymeacoffee.com/infamouspattern)
