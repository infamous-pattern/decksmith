# Fedora 45 desktop acceptance for the signed V1.5.2 candidate

On November 24, 2026, the maintainer reported stable daily use on Fedora
Workstation 45 and approved merging the candidate's source changes.

## Accepted build

| Field | Value |
| --- | --- |
| Build | `1.5.2-c5adfda3e093` |
| Source | [`831411fabcb0308169a827c3eefc5e6827a9020c`](https://github.com/infamous-pattern/decksmith/commit/831411fabcb0308169a827c3eefc5e6827a9020c) |
| Bundle target | Fedora 44, Linux x86_64 |
| Physical test desktop | Fedora Workstation 45, GNOME Shell 51.1, Wayland |
| Build and signing | [GitHub Actions run 42857012345](https://github.com/infamous-pattern/decksmith/actions/runs/42857012345) |
| Archive SHA-256 | `b5edfcfa8d7c4ca8083876c4eb7ac32c8b16ff9ce6c727d25ece8f50eae4c629` |

## Verified scope

- The November 10 qualification verified signing and source provenance. A clean
  staged install and an isolated upgrade from public V1.5.1 passed. The upgrade
  and rollback preserved a test layout and startup enablement.
- During physical acceptance, the maintainer confirmed operation of Stream Deck
  Plus and MK.2, key and dial actions, audio, application-based page switching,
  session lock and unlock, device reconnect, and suspend and resume.
- Sign-out/sign-in startup testing remains deferred. Fedora 45 installation
  remains experimental. Running the public installer with `--experimental` on
  Fedora 45 selects the signed Fedora 44 V1.5.2 bundle.
- The accepted build is tied to the source commit above. The later V2 editor and
  touchscreen work has its own [qualification scope](../v2-control-feedback.md).

The [public V1.5.2 release](https://github.com/infamous-pattern/decksmith/releases/tag/v1.5.2)
uses the accepted signed files from this build.

The V1.5.2 tag resolves to the tested source commit. All seven release downloads
matched the retained files byte for byte and all six signed subjects passed
independent verification from the public URLs.
