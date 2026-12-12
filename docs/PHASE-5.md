# Phase 5 - bounded archive streaming

13th December 2026. Original-source-first, synthetic only. No extraction to a filesystem, execution, network access, or real archive access.

## Phase 5A: strict USTAR inventory

The standard-library `tar_stream.inventory_ustar` accepts a caller-provided binary sequential stream at its beginning and an exact pinned v1 expected manifest. Only a single-file TAR with an expected SHA-256 and explicit byte length is accepted. SHA-256 and optional MD5 cover every stream byte, including header, padding and end blocks; no result is returned until the digest and exact EOF match. Historical-comparison role is retained, never promoted. This is an inventory adapter, not content storage, extraction, or proof of provenance. The caller supplies the stream; no filesystem opens, writes, callbacks or partial results. No checkpointing inside an archive; restart from its beginning.

Strict subset: POSIX USTAR regular files and directories only. Preserve raw 512-byte header, raw name/prefix-derived path, exact case and byte spelling, ordinal, header and payload offsets, size, seconds-resolution mtime and payload SHA-256. Duplicate occurrences and file/directory path collisions are not collapsed. Reject unsafe paths, links, devices, special types, sparse, GNU/PAX extensions, base-256 numeric size/mtime, malformed headers/checksums, nonzero padding and trailing data, missing two zero end blocks, unexpected EOF, and budget overrun. Directory names may retain a trailing slash; exactly one is removed only for path validation. Other header fields are retained as raw bytes, not interpreted. No claim of universal TAR compatibility. Non-UTF-8 bytes are deliberately retained without decoding. No compressed or segmented input adapter yet.

Hard cap 64 MiB stream bytes, 10,000 members; defaults 8 MiB/member and 32 MiB aggregate payload, configurable within stream cap. Reads request at most 64 KiB, plus one EOF probe; records are bounded in-memory, not a constant-memory index. The cap is logical input size, not RSS or physical disk measurement. Eight synthetic tests added; CI pending at authoring. Test byte-level duplicates, short reads, pin mismatch, paths/types, malformed headers, truncation, limits and empty archive.

## Next gates

- Validate the new actual CI log, then strengthen USTAR interoperability against generated standard-library fixtures and boundary cases.
- Compressed TAR: independent compressed-byte and expanded-byte caps, verify complete compressed stream and reject unexpected concatenation/trailing data; replay from safe boundaries after interruption.
- ZIP: preserve raw filename bytes and flags, duplicate members, enforce size/CRC/fixity and validate local/central consistency. No extraction.
- Nested archives: explicit lineage and cumulative depth/member/expanded-byte budgets.
- Multipart/solid 7z: reviewed dependency, exact order and fixity, bounded memory and staging; no assumed cheap random access.
- Derived publication: atomic and resumable content/object plus occurrence records, fail closed on partial archive failure. Compare SQLite shards, packed, WARC and ext4 before choosing storage.

No real archive, hardware, SSD or service access without explicit approval. Do not run legacy scripts or archived web code. Rebuild v5 is independent comparison only; no final backend selected.

Follow-up interoperability fixture uses Python's standard-library USTAR writer with a split name/prefix, non-UTF-8 byte, duplicate members, directory and block padding. Another test proves invalid manifest pin, absent archive SHA-256, missing archive ID and excessive claimed size are rejected before a source read. Two additional tests; CI pending.

## Verified Phase 5A

Initial commit 32ea9d67dc237cc225e89a7b59f67a5438001343: [CI 48987257920](https://github.com/NixMcRetro/GeoCities/actions/runs/48987257920), 78 tests in 151.398 s. Final commit 0dc54708f02b0c86973f92b9881216edb0152618: [CI 48987337763](https://github.com/NixMcRetro/GeoCities/actions/runs/48987337763), 80 tests in 97.331 s. Both actual Ubuntu 26.04 job logs inspected, OK.

## Phase 5B - bounded compressed USTAR

Shared strict USTAR parser now accepts either exact uncompressed size or bounded unknown expanded size. New standard-library gzip, bzip2 and XZ single-stream adapter checks exact compressed manifest size and SHA-256 (optional MD5), decoder integrity/EOF and full expanded USTAR end/padding before returning any inventory. Expanded SHA-256 is an observation, not a publisher claim. Member offsets refer to expanded bytes, not seekable compressed locations. Reject concatenated compressed streams, trailing bytes (including XZ stream padding), truncated/corrupt streams, malformed TAR and nonzero/unaligned expanded padding. No intermediate file, no output publication, no callbacks. Independent 64 MiB maximum compressed and expanded sizes, 64 KiB maximum read/decode requests, 64 MiB XZ decoder memory limit; existing member and payload caps retained. One extra byte may be probed at EOF/expanded cap. No claim of total process RSS or CPU-time bound, no real dialect compatibility. Restart from beginning on failure. Seven new synthetic tests, CI pending. Next ZIP, nesting, multipart/solid 7z and derived publication; no hardware or original-data access.

Follow-up: deterministic incompressible payload exercises multiple compressed input chunks with exact compressed, expanded, per-member and payload budgets across all three codecs. XZ memory-limit fixture uses a fast encoder preset to reduce test-side memory pressure while still declaring a dictionary requiring more than the 64 MiB decoder limit. Eight new tests total, CI pending.

## Verified Phase 5B

Initial e323b33447cd54e072eb58ed456ba78d58af51f3: [CI 48988777762](https://github.com/NixMcRetro/GeoCities/actions/runs/48988777762), 87 tests in 88.807 s. Final 496c5634007f55c4275ea90efc33a366288f3b60: [CI 48988872873](https://github.com/NixMcRetro/GeoCities/actions/runs/48988872873), 88 tests in 47.790 s. Both Ubuntu 26.04 actual logs inspected, OK.

## Phase 5C - strict sequential ZIP32 inventory

New standard-library reader validates exact manifest and archive SHA-256/optional MD5, then walks local records, bounded payloads, central records and end directory without seeking or extracting. Stored and raw DEFLATE only; CRC32 and exact expanded lengths checked independently. Raw local/central names and headers, flags, attributes, DOS timestamp fields, comments, offsets, duplicate occurrences and both ordinals retained; UTF-8 flag validated without transcoding raw names. Central records may reorder local records but must uniquely match their offsets, name and shared fields. Reject encryption, descriptors, ZIP64, extra fields, split disks, unsupported creator hosts, unsafe names, special Unix types, preambles, gaps and trailing bytes. Strict subset, not universal ZIP support; DOS timestamps do not establish UTC or original filesystem time. No partial results, no writes. 64 MiB archive cap, 64 KiB reads/decoder outputs, 10,000 members, 4,096-byte names, 8 MiB aggregate raw metadata, default 8 MiB/member and 32 MiB expanded payload. Returned in-memory records and process RSS are not the same as raw metadata budget. Nine new synthetic tests; CI pending. Next nested archive lineage and cumulative budgeting, then multipart/solid 7z. No original archives or hardware accessed.

Follow-up test validates central-directory reordering while preserving physical local order and distinct central ordinals; duplicate central references fail closed. Ten new tests total; CI pending.

## Verified Phase 5C

Initial 15be5da920da70d7fe29ba2e2c93f79215dc4569: [CI 48989253447](https://github.com/NixMcRetro/GeoCities/actions/runs/48989253447), 97 tests in 100.610 s. Final 45a5a19b467500991f8d4201f5a4b28f23173386: [CI 48989303023](https://github.com/NixMcRetro/GeoCities/actions/runs/48989303023), 98 tests in 81.099 s. Both actual Ubuntu 26.04 logs inspected, OK.

## Phase 5D - explicit bounded nested inventory

`inventory_nested` accepts a root pinned manifest and explicit ordinal-tuple-to-format selections, including all ancestor selections. Never auto-detect by suffix, recurse implicitly or collapse duplicate filenames/digests. Private parser capture is confined to selected regular members; public single-archive APIs have unchanged signatures. Parent must pass full archive validation before child parsing. Child bytes checked against parent member size/SHA-256, then an internal derived manifest (local observation, not publisher claim) binds parsing; its placeholder path is not an actual source filename. Results distinguish root expected manifest from parent-member observation; complete raw lineage edges retain parent archive hash, ordinal, path bytes, size and hash. Historical comparison role propagates unchanged. No result until all selected descendants succeed; no payload output, filesystem extraction, intermediate files or automatic fallback. Strict existing format subsets only.

Cumulative limits: 64 archives including root, depth 4 below root, 64 MiB archive input across all nodes, 64 MiB expanded work (TAR full expanded stream; ZIP expanded payload), 10,000 members, 16 MiB selected capture reservations across all nodes, 8 MiB aggregate raw ZIP metadata, default 8 MiB per member. Duplicate occurrences charged independently; parent member payload and nested processing intentionally count again at each level. Each node receives remaining budget; no reset per child. Conservative refusal if no remaining member slots even for empty archives. Captures are bounded logical bytes held in memory, with temporary copies and decoder allocations; not an RSS bound. One-byte EOF probes per archive and expanded-cap probes not included in successful accounting. Restart at root on failure. Seven new synthetic tests; CI pending. Next multipart/solid 7z dependency and resource evaluation; durable publication and real compatibility remain open. No original archives or host accessed.

Follow-up: explicitly label child-only derived manifest identity, parser archive ID and placeholder path separately from root source fields, retain public wrapper docstrings, test captures inside all three compressed root formats and rejection of invalid plans/input budgets before reading. Nine new tests total; CI pending.

## Verified Phase 5D

Initial 313d8748fd91b29046f66b65ef1bf01585d79332: [CI 48990597061](https://github.com/NixMcRetro/GeoCities/actions/runs/48990597061), 105 tests in 47.399 s. Final 659b6cf573e5bed227243a7647c04a231332020b: [CI 48990665761](https://github.com/NixMcRetro/GeoCities/actions/runs/48990665761), 107 tests in 96.885 s. Both Ubuntu 26.04 actual job logs inspected, OK.

## Phase 5E - first 7z preflight gate

`sevenzip_preflight.preflight_7z` checks a pinned single-file or multipart claim with exact canonical raw-path-to-stream mapping, sorted manifest ordinal order and per-volume size/SHA-256/optional MD5/EOF. Stream reads cross volume boundaries without writing a concatenated file; report logical offsets and SHA-256. Strict version 0.4 envelope: verify signature/start header CRC and bounded next-header extent/CRC, require end at exact logical EOF, retain signature bytes, classify only the outer next-header marker, not its decoded contents. No member listing, decode, solid detection, archive completeness/authenticity or safe decoder assertion. Empty streams, missing/extra/aliased streams, missing SHA-256, unknown header markers, extra bytes, unsupported versions and malformed extents fail closed. Hard limits 64 MiB total input, 256 volumes, 4 MiB next header and 64 KiB reads; one EOF probe per volume. Seven synthetic envelope tests; CI pending. No actual 7z decoding or third-party package installed. [Decoder gate](7Z-DECODER-GATE.md) records candidates, outstanding dependency/version/security checks and bounded worker design. Next verified virtual seek input and actual synthetic solid/non-solid fixture decoder experiments; no original data or hardware access.

## Verified Phase 5E first gate

Commit fbd3b8f098bcc2597d387ebcef4b52936d349b34: [CI 48992791336](https://github.com/NixMcRetro/GeoCities/actions/runs/48992791336), actual Ubuntu 26.04 log inspected, 114 tests in 84.805 s, OK.

## Phase 5E - immutable synthetic virtual seek input

`sevenzip_virtual.open_virtual_7z` accepts exact manifest paths mapped to immutable bytes only, verifies the same byte objects through the outer-envelope preflight, then returns a bounded cursor plus report. No mutable buffer, disk source, physical concatenation, filesystem operations or decoder. Caller mapping replacement cannot change the pinned byte objects; distinct identical volume occurrences retain their own ordinal. Reads cross boundaries and seek relative to start/current/end; explicit maximum 64 KiB per request, no read-all. Defaults/hard caps: 64 MiB input, 256 MiB cumulative decoder read bytes (rereads count), 100,000 successful read/seek operations including EOF/zero reads. Exceeding a work limit latches failure. Preflight pass and EOF probes accounted separately from decoder cursor work; invalid requests/tell/usage are not charged, no CPU/RSS or adversarial caller containment. Immutable in-memory fixture strategy, not a real filesystem snapshot adapter; input bytes and transient copies consume memory. Seven new tests, CI pending. Next actual-format synthetic 7z decoder trial with reviewed dependency, bounded worker and identity checks, plus future read-only disk snapshot adapter before actual archive approval.

## Verified virtual input baseline

Commit 56caaba0a9573e0fc6dff9e455342d05b06e41dd: [CI 48993690744](https://github.com/NixMcRetro/GeoCities/actions/runs/48993690744), actual Ubuntu 26.04 job log inspected, 121 tests in 97.767 s, OK. Synthetic immutable virtual input only; actual 7z decoding and resource containment remain next.

## Phase 5E - first actual-format decoder trial

Test-only synthetic LZMA2 7z fixtures and libarchive constrained worker added; see [decoder gate](7Z-DECODER-GATE.md) for dependency review, preliminary Debian probe, limits and unresolved identity/sandbox gates. New Ubuntu CI pending; no production decoder or disk-backed adapter selected.

## Verified first decoder trial - 13th December 2026

Implementation 43b2916e3053e6a36f5cf9fde52bd8aabdd6f9b9: [CI 48994812371](https://github.com/NixMcRetro/GeoCities/actions/runs/48994812371) actual Ubuntu 26.04 job log inspected, **126 tests in 100.741 s, OK**. Installed exact libarchive13t64 3.8.5-1ubuntu2.3 (397 kB actual package download); runtime libarchive 3.8.5. All five decoder tests passed. Solid/non-solid/multipart respectively: archive 158/188/158 B; decoded payload 131 B each; decoder input read work 284/344/284 B; two reads and two seeks each; reported worker peak RSS 98,656 KiB each (includes fixture generation and runtime), worker CPU 0.058536/0.058172/0.058408 s; decode wall 0.001104783/0.001067945/0.001122165 s. Both duplicate occurrences and the supplementary Unicode name matched expected converted identity, exact timestamps, independent CRC32 and SHA-256. Raw UTF-16 values are generator expectations, not decoder-extracted metadata. Negative CRC and read-cap tests failed closed. No production throughput inference, no complete sandbox, no candidate selected.

## Disk-backed virtual input pilot - 13th December 2026

Added sevenzip_disk.open_disk_virtual_7z: caller supplies exact manifest keys mapped to read-only regular single-link descriptors, synthetic evidence claims only. Cursor duplicates descriptors and uses pread; caller owns original fds. No path opens, writes, concatenation, or whole-volume copies. Reject writable/aliased descriptors and incorrect lengths or fixity. Derive fixed 64 KiB block SHA-256 values from the same sequential bytes checked by complete pinned per-volume preflight; independently recheck descriptor identity before/after reads and every full touched block before exposing requested bytes. Snapshot-key SHA-256 binds manifest, archive ID, ordinal/raw manifest path, descriptor identity and block digests. A full final verify_snapshot rereads all chunks under the physical-work cap; exact bytes returned are bound to pinned preflight even if metadata alone is unreliable. No simultaneous immutable filesystem snapshot, path identity, future stability, or publisher provenance claim; do not use against real archive or assume production-scale descriptor availability. Logical read/seek bounds retained; separate 256 MiB physical block work and 100,000 block-call hard caps, including final recheck. Preflight is separately accounted (complete logical bytes plus one EOF probe per volume). Six synthetic tests cover cross-block/volume access, mutation, independent digest failure, physical work, descriptor/fixity rejection and non-synthetic rejection. Added actual-format disk multipart worker mode, measuring allocated synthetic scratch blocks and rechecking full snapshot before returning results. Seven new tests expected (133 total), CI pending. Raw name parser/encoded header/sandbox and durable derived publication remain open.

## Verified disk input - 13th December 2026

Commit b62dfefda8bddbab6f3f35c38dbdb4af78a8760d, [CI 48995324230](https://github.com/NixMcRetro/GeoCities/actions/runs/48995324230): actual Ubuntu 26.04 log inspected, 133 tests in 100.778 s, OK. Disk multipart trial: 158 B input, 131 B decoded, 284 B logical read work, 442 B physical block work/10 calls including final recheck, 16,384 B allocated fixture volume blocks (not total scratch), 98,528 KiB peak worker RSS, 0.049844 s CPU, 0.001283906 s decode and recheck. Final snapshot recheck true. All six disk cursor tests passed. No production snapshot or throughput inference.

## Independent header metadata trial - 13th December 2026

Added strict synthetic-only sevenzip_header reader over paired verified cursor/preflight report. Independently parses plain headers and one inline Copy/LZMA2 encoded header stream with required decoded CRC, exact length/EOF, 4 MiB header cap and 8 MiB dictionary cap. Main streams restricted to one Copy/LZMA2 coder per folder, bounded packed/unpacked extents, substream counts/sizes/CRC claims. Raw UTF-16LE name bytes preserved by ordinal before conversion, including invalid surrogate sequences (flagged, not normalised); inline FILETIME and attributes retained as integers, empty file/directory flags recorded. Duplicate/unknown/external properties, anti-items, unsupported coders, malformed extents and oversized limits rejected. No member payload verification or filesystem path approval from metadata alone. Integrated independent metadata comparison before libarchive decoding of all existing synthetic regular-file cases, plus encoded header worker and seven parser tests; expected 141 tests, CI pending. Strict subset, not general 7z support; additional coders, external properties, encryption, mixed empty entries in decoder, independent external fixture oracle, sandbox and production snapshot remain open. Do not use on real data.
