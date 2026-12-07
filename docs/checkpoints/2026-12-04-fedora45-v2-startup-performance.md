# Fedora 45 V2 login startup and two-Deck performance

On December 4, 2026, the installed Fedora candidate `1.5.2-a83fadeb275e` from
`dd07c20db947ce89625258c05b17085cf2d2f4a7` was checked with both physical
Stream Decks connected on GNOME Wayland. The Stream Deck + and standard
15-key MK.2 had ready input and displays throughout the sampled checks.

## Login startup

After sign-out and sign-in on the same boot, a new graphical session and a
new Decksmith service invocation were observed. The service started 0.648
seconds after the graphical session was created. Studio stayed closed. Both
Decks reported ready after sign-in, and their saved layout hashes matched the
pre-login snapshot.

## Performance

Both Decks stayed connected with the same saved layouts and active pages.
Studio stayed closed. CPU and memory are from the Decksmith service and
Homebridge companion control groups, including their helpers. Preview times
measure local request and response. Physical input-to-visible timing still
needs a separate measurement.

| Workload | Mean combined CPU, % of one core | Peak Decksmith service memory | Peak companion service memory |
|---|---:|---:|---:|
| Five-minute background run after login | 4.923% | 75.92 MiB | 45.02 MiB |
| MK.2 previews, one request per second for 30 seconds | 5.606% | 76.86 MiB | 47.65 MiB |
| Plus key and touch-strip previews, one request per surface per second for 30 seconds | 4.691% | 77.79 MiB | 47.83 MiB |
| Alternating requests across both Decks at two per surface per second for one minute | 10.141% | 99.89 MiB | 48.63 MiB |

The five-minute background run and a separate 90-second check each observed
an active playback stream. The shorter run averaged 4.903% of one core.
The [signed 2.0.1 follow-up](2026-12-07-fedora45-2.0.1-acceptance.md#five-minute-quiet-idle)
completed the five-minute quiet-idle qualification on December 7. Both
30-second single-Deck preview samples on the December 4 build had no active
playback or non-Decksmith capture at the sampling points.

| Conditional preview | Requests | p95 round trip | Empty image replies |
|---|---:|---:|---:|
| MK.2 keys | 29 | 15.419 ms | 11 |
| Plus keys | 29 | 1.263 ms | 29 |
| Plus touch strip | 29 | 0.919 ms | 29 |

The alternating stress run returned a full frame on every request. The
daemon keeps a preview cache for one device and draft, so switching devices
replaces the cached frames. The single-device runs reflect Studio's selected
Deck workflow. These observations describe this candidate and workload.

See the [candidate acceptance](2026-12-04-fedora45-v2-candidate-acceptance.md)
and the [V2 roadmap](../ROADMAP.md#v2-next-steps--december-1-project-review).
