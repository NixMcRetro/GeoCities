# Geo18: retained capture semantic review

**Status note (15th December 2026 AEDT):** Historical retained-capture review; unresolved assurance requirements remain open, and the specialist diagnostic campaign is suspended. See [Current Project Status](CURRENT-STATUS.md) for controlling operational status. Dated entries below are preserved evidence, not current branch or approval instructions.

14th December 2026. Phase 5E remains active.

The operator independently reopened all 29 C4B.2 artifacts (97,215 bytes). The complete export and original wrapper matched separately retained SHA-256 pins; eight embedded sources matched retained source bytes. Review confirmed the two positive stage executions, 20 permitted and 20 denied protected-open probes, zero terminal tasks or limit events, and the original cumulative eight-second deadline. Cumulative distinct retained artifact checks: 147. No new decoder run.

A private, read-only offline assessment was exercised against the exact retained bytes, preserving six snapshot observation intervals and two distinct release-write intervals. Four ordinary synthetic helper tests and ten negative actual-evidence mutation tests passed locally. Rejected cases included changed independent pins, cross-job substitution, deliberately repinned wrong job, reversed interval, deadline change, unsupported writable kill claim, worker identity mismatch, cleanup failure, watchdog sample bound, and live-authority flag. The original result is C4B3_BLOCKED; no native receipt or Anchor was emitted. The assessment is not full C4A replay, and private artifacts and implementation package stay outside GitHub. No new CI test result is claimed.

## Required before C4B.3/C4C acceptance

- Define a separately versioned interval-aware contract, with explicit snapshot begin/end, release-write begin/end, and independently observed reap/drain/transition ordering. Do not reinterpret historical snapshot times as atomic release timestamps.
- Capture actual watchdog ownership of the writable kill descriptor, binding mount/device/inode, access mode, watchdog process identity, and descriptor continuity to the owned leaf. The existing O_PATH identity reference and on-demand relative open are not that observation.
- Retain the bounded per-sample watchdog evidence, including initial and final observations, ordering, raw counters and resource/membership checks; the aggregate 37-sample report is not a complete series. Keep the same original deadline and sampling limits. Any future instrumentation must fail closed, preserve rejected evidence and not relax existing controls or authority gates.
- Review capture completeness and exact implementation hashes before a single justified fresh synthetic diagnostic trial; do not rerun already successful B-series or C4B.2 trials just to rehash.
- Independently pin and reopen a complete diagnostic-native receipt only when actual evidence satisfies the revised contract, rejecting missing or substituted observations. The C4B.2 retained evidence and blocked assessment remain historical capture-only, not live admission authority.

Keep the eight-second cumulative watchdog deadline, 15-second outer service limit, 64 KiB per-file service limit and existing resource policies. Stage D requires separate approval. No original archive access, production selection, live publication, Phase 5F, or merge. Private evidence remains in the existing private project folder; no private paths, raw observations or pins are published here.
