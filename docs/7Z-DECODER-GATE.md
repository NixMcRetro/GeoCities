# Phase 5E - 7z decoder dependency and resource gate

13th December 2026. Synthetic-only design review, not a decoder installation or real archive trial. Current preflight uses the standard library and checks only the outer envelope and pinned volume bytes. No dependency or storage backend selected.

## References and candidates

- [Upstream 7z format specification](https://github.com/ip7z/7zip/blob/main/DOC/7zFormat.txt): little-endian signature header and encoded/plain next headers. Header CRC is not member integrity; a solid folder may share one packed stream across multiple members.
- [7-Zip SDK C API](https://github.com/ip7z/7zip/blob/main/C/7z.h): indexed file identity and UTF-16 name access are promising; the extraction API caches the unpacked solid block, so allocation may be governed by block size rather than individual member size. Do not approve this path without allocator and block bounds.
- [libarchive](https://github.com/libarchive/libarchive): streaming entry APIs and custom input callbacks make it the first candidate to prototype. Verify seek behavior, original UTF-16 name identity, duplicate ordinal mapping, attributes, CRC enforcement, encrypted/header handling, and exact library version before adoption. A converted pathname is not a raw-name record.
- [py7zr API](https://py7zr.readthedocs.io/en/latest/api.html): seekable input and custom writer factory are promising for bounded derived output. Verify ordinal identity, filename transformation, codec memory, dependencies, duplicate names and worker behavior before selection; factory alone is not a resource sandbox.
- [Ubuntu package index](https://packages.ubuntu.com/search?keywords=7zip): 26.04 offers 7zip in universe. Check installed version and applicable [Ubuntu security notices](https://ubuntu.com/security/notices) before any execution. CLI listing and name-based stdout extraction are not sufficient authoritative per-occurrence interfaces; CLI may be useful as an independent synthetic oracle only.

## Next implementation gates

1. Read-only virtual seek stream over explicitly mapped, independently verified volumes; no concatenated physical archive. Revalidate source identity or use an independently protected immutable snapshot between fixity and decode. Bound aggregate read/seek operations, reopen count and replay bytes; do not assume cheap seek in a solid folder.
2. Generate tiny single-volume and multipart solid/non-solid archives in disposable fixture CI using an explicitly reviewed dependency and version. Include duplicate names, raw UTF-16 edge cases, empty files/directories, timestamps, attributes, unsupported codecs, encrypted headers, damaged CRCs, missing/reordered parts and oversized dictionary/block declarations. The current hand-authored envelope fixtures are not decoder compatibility evidence.
3. Decode sequentially by occurrence, not filename; preserve raw name code units before any text conversion. Require independent CRC/member/size observations and explicit unsupported-feature failures. No filesystem extraction or arbitrary archive-driven paths. Never execute archived payloads.
4. Use a separate constrained worker with no network, private scratch, read-only inputs, capped address space/CPU/wall time/process count, bounded IPC and derived output, process termination and cleanup tests. Measure peak RSS, actual disk allocation, replay and throughput; do not equate logical limits with OS enforcement. Fail closed on child crash or any ambiguity. Restart at independently verified safe archive/solid-block boundary only.
5. Compare decoder results to known fixture payloads and independent oracle; retain dependency version, build provenance and resource evidence. Require native N100 resource validation and explicit original-source approval before production. No backend selected.

## Virtual input pilot

An immutable bytes-only virtual cursor now provides the verified synthetic input boundary. Full per-volume preflight is performed before exposing reads; cursor uses the exact same immutable byte objects, no concatenated disk file. Rereads and read/seek calls are bounded, budget exhaustion is terminal. This does not implement disk file identity checks, OS sandbox, or real-format decoder compatibility. Use the pilot only for small synthetic fixtures; a disk-backed immutable snapshot adapter is a separate production prerequisite. New CI pending.

Virtual input CI verified: 121 tests in 97.767 s, [CI 48993690744](https://github.com/NixMcRetro/GeoCities/actions/runs/48993690744). This does not verify any decoder or real source. Next: review exact dependency and implement constrained actual-format synthetic trials per gates above.
