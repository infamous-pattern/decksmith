# Fedora 45 desktop acceptance for Homebridge status and guided rebind

On November 30, 2026, the maintainer reported that the installed candidate was
working well on their Fedora desktop and approved merging the Homebridge status
and guided rebind changes.

| Field | Accepted candidate |
| --- | --- |
| Decksmith build | `1.5.2-8741b5a8694c` |
| Candidate source snapshot | `1a0d7a8fa506ab684fbe9d09c5f974da495e8f5e` |
| Build target | Fedora Workstation 45, Linux x86-64 |
| OpenHomeB companion | `0dca0ee5c3656ef3` |
| Archive SHA-256 | `88446ad6c00fa61d3f43166409d3bf00325934944abe6a8ad9fb80683ab5ce49` |
| Previous app build available for rollback | `1.5.2-40cdce622b70` |

## Desktop verification

- The candidate archive and pre-install settings backup passed integrity checks.
  After installation, saved settings and icons matched the backup, both Stream
  Decks reconnected, and desktop startup remained enabled.
- In Studio, **Bridge reachability** showed **Reachable**, **Accessory discovery**
  showed **Ready** with 61 discovered accessories, and **Assigned accessory**
  showed **Available in discovery** for an existing key. These checks used
  read-only requests.

## Missing-accessory qualification

- The packaged editor and companion were tested against a loopback Homebridge
  simulator. Studio suggested a unique compatible replacement, preserved the
  original on cancel, and saved the replacement only after **Save and Apply**.
  The simulator recorded zero accessory writes.
- The Studio tests and native GTK checks covered ambiguous matches, stale
  discovery, changes to the selected control during review, legacy key and dial
  bindings, and undo. The staged upgrade, rollback, and reinstall retained the
  saved layout.

See the [Studio rebind guide](../openhomeb-runtime.md#replace-a-missing-accessory-in-studio).
