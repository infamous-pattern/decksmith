# Fedora 45 acceptance for the dial display picker

On December 3, 2026, the maintainer confirmed that the visual dial picker worked
on the physical Stream Deck + after installing it on Fedora Workstation 45.

| Field | Value |
| --- | --- |
| Accepted desktop build | `1.5.2-e6b8defbacfe` |
| Candidate source snapshot | `0d76e868a8fb3471507827d83ca4869f733bba88` |
| App archive SHA-256 | `f1593d9e90751559d2f59c715fa12bcc718407b08cb8877227906980c0341ba3` |
| Rollback build | `1.5.2-29d52356d933` |

In **Keys & Dials**, the **Display** picker offers **Dual-arc**, **Single-arc**,
and **Classic bar**. The selected dial’s preview uses the same rendered touch
strip as the Deck preview. Selecting a style edits the draft, and **Save and
Apply** applies it to the physical device.

The installation check confirmed both Decks were ready and returned previews.
Their saved layouts, configuration and icons matched the verified pre-install
backup. The AI-server renderer check exercised all three styles in the exact
Fedora bundle and confirmed that selecting them left the saved profile intact.
The pre-merge VM matrix uses a portable bundle with the same Studio code.
