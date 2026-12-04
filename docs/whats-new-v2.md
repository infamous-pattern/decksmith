# What’s New in V2

## Three things to try

1. **Find a control.** Press **Ctrl+K** and search for a label, action, or
   page. Select a result to open its Deck and page in **Keys & Dials**. With a
   key or dial selected, choose **Locate on Deck** to highlight it in the preview.
   [Find Anything](USER_GUIDE.md#workspace-navigation)
2. **Copy a key to another Deck.** Open **All Decks** with the grid icon. Drag
   a key to its destination, or use **Copy key**. Review the replacement and
   choose **Stage copy**. Use **Fit page** to choose placements for several keys
   at once. **Undo** reverses the staged transfer. In the destination Deck’s
   editor, choose **Save and Apply** when ready.
   [Work across Decks](USER_GUIDE.md#work-across-decks)
3. **Put a live reading or display control on your Deck.** Select a key in
   **Keys & Dials**, then use **Assign a control** to add a CPU, RAM, or GPU
   monitor. Choose a number, line graph, or histogram. On a Stream Deck +,
   select a dial, then use **Turn to adjust → Monitor brightness** and pick
   a display supported by GNOME. [System monitors](system-monitors.md) ·
   [Display controls](display-controls.md)

## Upgrade from 1.5.2

1. In your current version of Studio, save any edits you want to keep on each
   Deck. Release any held push-to-talk key, stop **Background controls**, then
   close Studio.
2. Run `decksmith-manage backup` as your normal desktop user. Keep the printed
   backup path. The backup includes your saved configuration and imported icons.
3. Use the [release verification and installation instructions](release-authenticity.md#verified-installation-helper)
   for the 2.0.0 package. For a private candidate, follow the instructions
   supplied with that exact build. The installer keeps the previous release
   and retains your saved layouts and login startup preference.
4. Reopen Studio. Check the installed build under **About → Release**, then
   choose **Start** under **Background controls** on Home. Check that each Deck
   shows its expected page and responds to a familiar control.

## Roll back to the previous build

1. Save wanted edits, release any held push-to-talk key, stop **Background
   controls**, and close Studio. If Studio cannot open, run
   `systemctl --user stop decksmith.service`.
2. Run `decksmith-manage rollback`. It checks that the previous installed build
   can use the saved layout and keeps your configuration. If compatibility
   checks fail, see [Backup and recovery](installation.md#backup-and-recovery)
   before restoring the matching pre-upgrade backup.
3. Reopen Studio, check **About → Release** for the previous build, and start
   **Background controls**. Check the layout and a familiar control on each Deck.

If your shell cannot find `decksmith-manage`, use `~/.local/bin/decksmith-manage`.
For troubleshooting, **About → Copy diagnostic information** copies the build
and basic status. Review it before sharing.
