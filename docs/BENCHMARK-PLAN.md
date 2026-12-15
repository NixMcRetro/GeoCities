# Storage and resolver benchmark plan

**Current benchmark position (15th December 2026 AEDT):** [Current Project Status](CURRENT-STATUS.md) and [SQLite catalogue](SQLITE-CATALOGUE.md) record actual synthetic measurements and the next paired v1/v2 renewal trial. The original experimental design below remains relevant; its early no-results statement is historical. Use exact pinned identical inputs, independently compare semantic results, report allocated bytes and sampled scratch/inodes, and distinguish uncontrolled sequential timings from causal improvements. No native or backend-selection inference.

Status: proposed experiments, not results. Use synthetic deterministic data only until separately approved. No external archives or hardware changes. Sole target Ubuntu Server 26.04.1; future CI uses Ubuntu 26.04 containers only, not native N100 performance evidence. Earlier 24.04 results remain historical observations.

## Experiment design

Generate a fixed-seed corpus with manifest of occurrence IDs, raw path bytes, expected SHA-256, timestamps and type. Start with 10,000 occurrences in CI (cap generated payloads at 64 MiB); optional 100k/1m tiers only after explicit capacity approval, with measured size estimates. Include many tiny HTML/GIF-like inert bytes, some larger payloads, controlled duplicate-by-byte and duplicate-by-count distributions, and different same-path captures. No real archived HTML or network access.

Compare identical objects/occurrences across:
1. Ordinary ext4 tree baseline (only representable unique paths; retain collision accounting separately).
2. SHA-256 sharded loose files plus SQLite metadata.
3. SQLite BLOB content store (single DB and bounded shards as distinct variants).
4. Append-only packed objects with offset/length and hash index.
5. WARC response/resource records with a URL index, explicitly distinguish reconstructed records from historical HTTP captures.

Do not assume all candidates have equivalent functionality; compare preservation completeness and report missing features. Use raw path BLOB keys (not SQLite NOCASE for Unicode), explicit separately versioned aliases, content and occurrence tables with foreign keys. Record repeated archive member ordinal, source archive identifier, parent member provenance, observed mtime and optional legacy hash. Commit publication only after payload fixity verified; no automatic deletion.

## Golden fixture matrix

| Fixture | Expected result |
|---|---|
| Same path exact case, distinct captures | Both occurrences retained; explicit preferred variant or ambiguity |
| Photo.gif / PHOTO.GIF, different bytes | Exact hits distinct; mixed-case request ambiguous |
| Same bytes at different paths/mtimes | One derived object, every path/mtime retained |
| Athens/olympus vs Athens/Olympus | Evidence-backed neighbourhood alias only; test nested names |
| Yahoo username mixed case, bucket a/b | Scope fallback to documented alias; retain original bucket |
| www vs bare host, regional host collision | Exact host first; no unconditional regional collapse |
| Literal question mark, %3F, HTTP query | Different request/member semantics; no blind truncation |
| %2F, %252F, dot segments | No double-decode or path traversal |
| Raw invalid UTF-8, CP1251/Latin-1, Unicode normalization | Raw bytes round-trip; inferred alias separately |
| CR/LF, pipe, quote, whitespace | No line-delimited loss or shell expansion |
| Directory vs file at same logical path | Preserve both; deterministic conflict |
| index.htm/html + generated sorted listings | Classify, retain; user index not silently overwritten |
| Tracking-only HTML differences | Different raw hashes; optional derived equivalence |
| Actual symlink loop and repeated copied subtree | Record links without following; repeated name not sufficient to dedup |
| Nested 7z/tar/zip, duplicate members | Stable member ordinal; bounded extraction and every occurrence |
| Truncated archive, traversal, links, special nodes, expansion limit | Reject/quarantine with reason, no outside writes |
| Empty and final collision groups | Correct group flush |
| Interrupted write/transaction/restart | No committed dangling content, idempotent resume |
| Missing object / corrupt payload | Fixity failure, no silent fallback |

## Metrics and gate

Capture OS/kernel/filesystem, versions, CPU/RAM, storage type, corpus seed and manifest digest, exact command, wall/CPU time, peak RSS, temporary-space high-water mark, allocated/logical bytes (DB/WAL/index included), inode counts, throughput, p50/p95 random read and sequential throughput, exact/fallback URL lookup, integrity and recovery outcomes. Repeat three times where practical; distinguish warm from cold cache without privileged cache dropping. Report medians and spread, not unsupported extrapolation. CI is bounded and fails on correctness; timing is diagnostic. Real N100 trials require capacity, permissions, source safety, and independent backup checks. Select a backend only after correctness and measured cost trade-offs. Prefer the simplest backend satisfying recovery, performance and storage budget.

## First implementation

Implement deterministic corpus generator and shared manifest validator, then loose-object versus SQLite BLOB benchmark with a common metadata layer. Add packed and WARC candidates only when first comparison is reproducible. No benchmark has been run at this checkpoint. Do not alter the pilot scanner's safety cap.
