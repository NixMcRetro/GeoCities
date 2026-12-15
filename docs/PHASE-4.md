# Phase 4 - original-source-first reconstruction

**Status note (15th December 2026 AEDT):** Historical original-source provenance and comparison controls remain applicable; no new original access or unrestricted native ingestion. See [Current Project Status](CURRENT-STATUS.md) for controlling operational status. Dated entries below are preserved evidence, not current branch or approval instructions.

13th December 2026. Originals are the authoritative captured material, subject to fixity and provenance checks. Rebuild v5 is an immutable historical comparison dataset only; never a production base, automatic fallback or source of approved rules. No backend selected. Ubuntu Server 26.04.1 x86-64 only.

## First synthetic implementation

The standard-library source_inventory module separates metadata-only discovery, filename-based format hints, path-qualified multipart grouping and explicit per-volume verification. 7z numbering starts at 1, split uncompressed TAR at 0; contiguous observed numbering cannot prove the final volume exists. Unknown formats remain visible. Case and raw filesystem bytes are retained. Directory and file symlinks are not followed; special files are not read. Entry/depth and hashing limits fail closed. SHA-256 and optional legacy MD5 are reported separately from expected checksums; matching historical MD5 is not modern authentication. No checksum match means no verified source identity.

This is a synthetic-only library pilot, not a production CLI. Discovery is capped at 20,000 entries, retains results in memory and does not hash implicitly. Verification reads one explicitly selected file with a default 64 MiB budget; no archive parser or extraction is invoked. The caller must use a stable, independently protected read-only source mount for real data; ordinary read-only file opens may update atime and do not prevent concurrent mount or directory replacement. The before/after checks detect many but not all races. A bounded explicit expected-path-set comparison reports missing, extra regular files, wrong-type paths and present entries, without asserting manifest provenance. No manifest import, archive format signature validation, torrent piece verification, durable resume, or real data access is implemented. Do not use on actual collections without approval.

## Next gates

1. Versioned expected-volume manifest with evidence identity, collection and archive IDs, expected counts and lengths, missing/extra/conflicting records, pinned SHA-256 and historical checksum algorithm/value; separate observed metadata from claims. Parse publisher XML and torrent metadata as untrusted bounded input, without fetching content.
2. Durable per-volume inventory checkpoints and read-only preflight. Only resume against a validated stable source identity. Never silently trust a stale hash.
3. Format-specific synthetic adapters: 7z multipart and solid streams, ZIP, compressed TAR, nested archives. Stream to bounded derived storage, retain ordinal and raw archive member identity, preserve duplicates and timestamps; fail closed on unsupported extensions, links and special records. Compressed streams may need replay from an earlier safe boundary; no assumed cheap seek.
4. Compare bounded SQLite shards, packed objects, WARC and conventional ext4, including interruption and temporary-space costs. Optional segmented TAR offset index for independent historical comparison only.
5. Compare independently reconstructed and historical occurrence sets by exact logical identity, digest, timestamps and provenance; report differences and ambiguity, never automatically apply historical changes.

Run the existing test discovery in disposable fixture environments only. No historical scripts, archived web content, private evidence, hardware access or real source files are required. CI results must be verified separately.

## Expected-volume claim format v1

The new `source_manifest` module accepts bounded UTF-8 JSON bytes (16 MiB,
20,000 total volume claims, 4,096 raw bytes per path), rejects duplicate JSON
keys, duplicate paths/archive IDs/evidence IDs, unknown references, malformed
digests, unsafe paths, inconsistent part numbers, missing internal or final
parts relative to the declared count, mixed stems and unsupported formats.
A collection has an explicit original or historical-comparison role. Each
archive and volume points to an evidence ID, and evidence records pin the
SHA-256 of their source metadata. Exact input bytes are hashed to identify the
manifest version. Paths are canonical base64 of raw relative bytes, not decoded
or case-folded; ordinals are zero for single-file and split TAR, one-based for
7z volumes. Sizes are expected lengths; SHA-256 and MD5 are independent optional
claims. No claim is authenticated by this schema. A correct count does not
establish that the claimed collection is complete.

Metadata comparison reports missing, extra, wrong-type and wrong-size entries
separately from size matches. Explicit single-volume verification uses the
existing bounded reader and carries the manifest, collection and archive
identity and dataset role into its report; even a hash match does not establish
publisher provenance. This is a library pilot for synthetic fixtures, not a
production CLI, persistent checkpoint store or metadata parser. Publisher
XML and torrent metadata imports, independent provenance validation, and
durable resume remain next. Never import a private real manifest into Git.

Eight additional synthetic tests cover the claim model. CI must be inspected
before reporting their results. No real data or hardware access.

## Verified expected-volume claim baseline

Commit 536ff29745e49900bef41efb6e85f2ec63d1e91f: [Ubuntu 26.04 CI](https://github.com/NixMcRetro/GeoCities/actions/runs/48984379451) passed all 40 tests in 119.914 seconds, including all eight new claim tests. Actual job log inspected.

## Phase 4B - offline publisher metadata reader pilot

`publisher_metadata.py` adds a bounded Archive.org-style XML files/file reader
and strict canonical BitTorrent v1 metainfo reader. Both accept supplied bytes
only, retain a SHA-256 metadata identity, and explicitly make no authenticity,
completeness or payload fixity assertion. XML rejects DTD/entities, malformed
or duplicate paths/checksums and invalid sizes; its decoded UTF-8 names are
publisher identifiers, not proven raw local filename bytes. Torrent preserves
original byte components, file order, lengths, concatenated stream offsets,
piece length and piece digest claims, and hashes the exact original info
dictionary bytes. No torrent client, network, extraction or automatic alias.
Reject noncanonical bencode, duplicate keys, truncation, unsafe paths,
file/directory conflicts, incompatible piece counts and v2/hybrid metadata.
Limits: 16 MiB metadata, 20,000 file claims, 4,096 path bytes, 32 nesting levels,
300,000 structural nodes; strict v1 subset, not universal format support.

Seven synthetic tests are added; CI results not yet verified. Real publisher
XML dialects and patched torrent identity remain unverified. The legacy
000c script reconstructed omitted directory prefixes using filename heuristics
and emitted destructive repair commands; none are inherited. Explicit
publisher-to-torrent mapping, missing/contradictory checksum reporting,
conversion into expected-volume claims, and durable per-volume verification
checkpoints remain open. Never run historical scripts or put real metadata in Git.

## Verified Phase 4B baseline

Commit 3d53c758fac1a4f02a675f430d1ebe5ea192a454: [CI run 48984961417](https://github.com/NixMcRetro/GeoCities/actions/runs/48984961417)
passed 47 tests in 48.889 seconds on Ubuntu 26.04, including all seven metadata
reader tests. Actual job log inspected. No real metadata dialect validated.

## Phase 4C - explicit metadata reconciliation and checkpoint pilot

The new reconciliation module accepts independently supplied SHA-256 pins for
XML and torrent bytes, validates both, and compares explicit one-to-one
publisher/torrent path pairs. Even exact names require explicit mapping. It
retains unmapped rows and size disagreement, missing size and checksum
availability separately. Neither a matching size nor a metadata pin proves
payload fixity, completeness or publisher authenticity. No filename guessing,
automatic repair, or manifest promotion. Multiple publishers and reviewed
mapping registries remain next.

The checkpoint pilot records one successfully matched volume in a private
disjoint workspace, using a synced immutable JSON record, atomic no-overwrite
publication and directory fsync. Records bind exact manifest bytes, caller
snapshot ID, raw path, source root device/inode and volume device/inode,
size, mtime and ctime. Fresh hashing is default; explicit reuse requires an
independently validated immutable snapshot, and reports fresh_hash=false.
Metadata identity is not a content hash or proof of immutability. No caching
of missing, mismatched, unverified or observation-only results. Changed
identity requires a fresh hash. Interrupted hashes restart at that volume,
not mid-volume. Trusted private workspace and stable read-only source mount
are future real-data preconditions; this pilot does not establish mount
immutability, power-loss recovery or protection against hostile local writers,
bind-mount aliases or compromised checkpoint files. Unpublished temporary
records may remain after abrupt interruption. No production runner, batch
budget or checkpoint pruning yet.

Ten new synthetic tests added; verify CI before claiming success. Next:
test process interruption, add bounded batch orchestration and reconcile
multiple pinned publisher inputs into reviewed expected-volume claims;
then bounded synthetic archive stream adapters. No real data or host access.

## Phase 4D - bounded batches and process interruption

The checkpoint publisher now uses fsynced temporary bytes and single-link
atomic rename, serialized by a Linux advisory directory lock for cooperating
writers. This corrects the prior hard-link publication window: a process
exit between link and unlink could leave a valid final record with link
count two, rejected by the reader. The new approach assumes a private trusted
workspace; it is not a defence against noncooperating hostile writers. A
pre-rename process exit may leave an inert pending file, never reused.
Post-rename process exit can reuse the published record subject to identity
checks. Synthetic child-process tests terminate immediately before and after
rename; this is not a power-cut or filesystem crash durability test.

Bounded batch verification uses exact manifest SHA-256 and explicit snapshot
ID, deterministic manifest order and a scheduling cursor. Defaults: 32
attempts/64 MiB reservation; maxima 256 attempts/4 GiB reservation. Each
attempt reserves claimed length plus one byte (including failures/cache hits)
and caps the reader to claimed length; oversized claims are explicitly
deferred. A cursor does not certify earlier claims, and a byte budget smaller
than the next eligible claim can make no progress. Batch output is not a
durable run ledger; retries and checkpoint reuse remain explicit. Repeated
manifest parsing is acceptable for synthetic pilot but needs optimisation
before real-scale use.

Multi-publisher reconciliation accepts up to 32 pinned XML inputs, 16 MiB
aggregate XML, 20,000 aggregate publisher entries, and one pinned v1 torrent.
It reports conflicting same-algorithm digests and sizes, missing publisher
fields, unmatched rows and all mapped claims; no winner or automatic
manifest conversion. Six additional synthetic tests added; CI pending.
Phase 4C CI also pending at authoring; inspect both actual logs. Next:
reviewed conversion into versioned expected-volume claims, batch ledger and
storage limits, then synthetic archive stream adapters. No real data access.

## Phase 4E - reviewed manifest conversion and bounded ledger pilot

Phase 4D verified: commit 98ff39d94b542782a954a1a8ecbde8bca3bd7366, [CI run 48985726752](https://github.com/NixMcRetro/GeoCities/actions/runs/48985726752), actual job log: 63 tests in 46.744 s, OK.

The reviewed conversion recomputes pinned reconciliation and binds explicit reviewer, report digest, collection and complete archive groups to a version-1 expected manifest. Each promoted row must explicitly name a mapped publisher with matching size and SHA-256 or MD5; conflicting/unmapped rows cannot be promoted. The returned audit retains every claim, including unsupported SHA-1 and unmatched publisher rows. No automatic winner, count inference or authenticity claim. Caller must retain the audit privately; no persistent audit publisher yet.

The separate ledger uses one private dedicated directory with an atomically replaced JSON snapshot and one fixed pending file. Latest observations distinguish unattempted, deferred, missing, failed, observed-only, fresh and cached. Explicit retry indices; default schedules unattempted rows only. Each batch reserves size+1 per attempted volume, including cached and failed reads; deferred rows consume no read reservation. Exact manifest bytes, snapshot ID and root device/inode bind state; cache reuse explicitly requires an independently immutable snapshot and rechecks volume identity. Previous observations are not live certification. No automatic all-verified assertion. State has a canonical SHA-256 envelope for accidental corruption detection, not authentication against local writers. Max 32 MiB logical state budget including two-copy reservation, conservative per-row growth preflight, at most two files. No allocated-block or fsync/power-loss guarantee; committed accounting excludes interrupted/uncommitted work, latest row replaces previous observation rather than append-only history. Existing per-volume checkpoint API remains separate, not used by this ledger. Synthetic-only; no original archive or hardware access. Six new tests defined; inspect actual CI before claiming success. Phase 5 streaming still gated on tests and review.

Follow-up: reject any reviewed multipart group omitting a known torrent volume of the same raw stem, even if the proposed count is internally contiguous. Return canonical versioned audit bytes and SHA-256 (64 MiB output cap) binding the manifest, review and complete reconciliation. These bytes are for private caller-managed retention; no automatic write or download. One additional synthetic test, CI pending.

## Verified Phase 4E baseline

Initial commit 6246d9868b0e161d638c161afb42a51d6d1a3d61: [CI 48986497154](https://github.com/NixMcRetro/GeoCities/actions/runs/48986497154), 69 tests in 85.860 s. Follow-up 9e0f21da8c13ad025482cb743ab4be26e8660d03: [CI 48986646972](https://github.com/NixMcRetro/GeoCities/actions/runs/48986646972), 70 tests in 95.429 s. Both Ubuntu 26.04 job logs inspected, OK. Actual-source compatibility, independent snapshot validation, physical allocation, power-loss durability, append-only attempt history and private audit publication remain open. Phase 5A synthetic-only inventory may proceed.
