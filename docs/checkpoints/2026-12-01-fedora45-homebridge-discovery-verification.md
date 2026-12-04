# Fedora 45 verification for Homebridge accessory discovery

Verified the installed app and companion together on December 1, 2026.

| Field | Verified value |
| --- | --- |
| Decksmith build | `1.5.2-68909e4aa43a` |
| OpenHomeB companion | `ba06a65e427cd873` |
| Desktop | Fedora Workstation 45, Linux x86-64 |
| Candidate source | Working snapshot based on `b590c0c` |
| App archive SHA-256 | `9e7aced58ec01c1586d236a56f13d6401fec8fdc6742f1ad277add72545c7000` |
| Companion archive SHA-256 | `29dbedbcf70781bed8540baa0f4f579878e5825bb435209a674bc476198f9968` |
| Previous pair retained for rollback | App `1.5.2-8741b5a8694c`, companion `0dca0ee5c3656ef3` |

## Desktop verification

- Both services returned to active after installation, and both Stream Decks
  reconnected. Saved configuration and icons matched the verified pre-install
  backup after opening Studio. The login startup setting was preserved.
- In Studio, **Bridge reachability** showed **Reachable**, **Accessory discovery**
  showed **Ready** with 61 entries, and **Assigned accessory** showed
  **Available in discovery** for a saved key. The companion verified the saved
  ID directly. The inspection used read-only requests.

## Regression and installation checks

- The 257-accessory case was tested separately against a loopback Homebridge
  simulator with the packaged app and companion. The saved accessory showed as
  available beyond the picker's 256 entries and as missing after removal. The
  simulator recorded zero accessory writes.
- On the AI server, all 69 companion-gate checks passed from a clean source
  export. The native Studio picker check passed, and the full Studio suite had
  272 passes and one skip. The Gitea quality workflow includes the companion gate.
- Both package manifests verified, and a staged app upgrade, rollback and
  reinstall passed before the desktop install.

See the [companion checks](../openhomeb-runtime.md#companion-checks-from-a-clean-checkout)
and [Studio rebind guide](../openhomeb-runtime.md#replace-a-missing-accessory-in-studio).
