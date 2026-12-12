# Reconstruction roadmap

## Scope of this branch

This branch bootstraps an auditable modernisation of the historical
`despens/Geocities` pipeline. It is not yet a replacement for the complete
Archive Team restoration tools. The historical implementation stays on
`2022-archived` and must not be modified.

## Milestone 1: small-corpus foundation

- Read-only preflight that rejects missing or unsafe source roots.
- A fixture with case collisions, unusual filenames and a symlink loop.
- Capped, non-destructive SHA-256 inventory, including original path bytes.
- Collision reporting without deleting or renaming files.
- A new-file-only manifest writer refusing output inside the source.
- CI on Ubuntu 26.04 using disposable fixture data (24.04 was tested historically).

The inventory has a default 10,000-entry cap and holds its records in memory.
It must not be used against the full collection.

## Revised milestones (13th December 2026)

See [architecture and research](ARCHITECTURE.md) for design hypotheses.
The foundation is implemented but additional robustness tests are pending.
All subsequent milestones are open.

1. Audit every legacy script and SQL file in both historical branches; map
   historical behaviour to replacement tests or justified retirement.
2. Verify source collection manifests and checksum provenance, including
   patched torrent identity and WORKSHOP lists; no unnecessary downloads.
3. Benchmark ext4 loose objects, SQLite BLOB shards, packed objects and WARC
   on identical synthetic inputs before selecting a storage backend.
4. Stream inventories and safely extract bounded, resumable 7z/tar batches;
   reject traversal, link escapes, special files and decompression bombs.
5. Implement versioned path/URL mappings, evidence-based case fallback,
   neighbourhood aliases, Yahoo IDs, and non-destructive conflict resolution.
6. Implement the selected metadata/content store; PostgreSQL only if warranted.
7. Prototype Apache static versus indexed resolver, private LAN only.
8. With approval, assess hardware/storage, run bounded real-data trials, and
   validate throughput, recovery, fixity and historical URL behaviour.
9. Package repeatable installation, documentation and release after review.

## Data preservation contract

- Treat originals as immutable.
- Never execute scripts from archived GeoCities pages.
- Never silently discard duplicate or conflicting versions.
- Destructive operations require a separately reviewed implementation,
  a dry-run report and explicit approval before use.
- Do not commit torrent contents, reconstructed sites, databases or secrets.

## Phase 2 checkpoint – 13th December 2026

[Legacy script-level migration audit](LEGACY-AUDIT.md) and [benchmark plan](BENCHMARK-PLAN.md) recorded. Next: extract and adjudicate individual curated historical rules, implement deterministic synthetic benchmark corpus, and validate the first two storage candidates. No real archive data or machine changes. PR #1 diverged from main (README changed independently); reconcile on a review branch before any approved merge.

### Historical rule registry checkpoint

[Evidence registry](HISTORICAL-RULES.md) implemented and source readback verified: 1,993 physical lines from ten pinned scripts. All review-only. Next: typed non-destructive candidate policy with per-rule evidence and synthetic acceptance tests; implement deterministic corpus and benchmark loose objects vs SQLite BLOBs. Semantic adjudication remains open. No real-data or host access.

## Phase 3 initial benchmark checkpoint - 13th December 2026

[Phase 3 implementation and measured results](PHASE-3.md): five review-only
candidate policies, bounded deterministic corpus, shared manifest validation,
loose SHA-256 files and SQLite BLOB prototypes, and process interruption tests.
Both Ubuntu jobs passed on the first corrected benchmark commit. Historical
rule adjudication, full URL mapping, alternate backends, native N100
measurements, and all source/host access gates remain open.

## Platform scope decision - 13th December 2026

Ubuntu Server 26.04.1 LTS is the sole deployment target. Future CI uses an
Ubuntu 26.04 container only; Ubuntu 24.04 support is no longer required.
Preserve earlier benchmark results as historical observations. The hosted
runner OS is infrastructure, not a compatibility target.

### Expanded Phase 3 comparison

Four synthetic profiles and append-only packed-object comparison added;
original member identity and original host spelling separate from replay keys.
Full historical rule review, bounded SQLite shards, WARC, conventional ext4,
true transient-space high-water and native N100 measurements remain open.

## Phase 4 - original-source-first reconstruction

[Source discovery and verification pilot](PHASE-4.md). Original collections
are authoritative subject to integrity and provenance verification. Rebuild v5
is historical comparison only. Complete expected-volume manifests, durable
checkpoints and bounded format-specific ingestion before production storage
selection or any approved real-data trial.

## Phase 5A - synthetic streaming

[Phase 5](PHASE-5.md) begins with bounded sequential USTAR inventory bound to pinned manifest/volume SHA-256, retaining raw headers and occurrences. No extraction or backend commitment. Compressed TAR, ZIP, nesting, multipart/solid 7z, durable derived publication and storage comparisons remain next. Verify CI and preserve the original-data/hardware gate.

## Phase 5E - identity and resource containment checkpoint

[Decoder gate](7Z-DECODER-GATE.md) records actual identity/containment CI results and an independent 7zz generator trial. First independent trial exposed three failures; correction CI is pending at authoring. Keep encoded-header dialect support, empty entries, explicit rejection, aggregate resource containment and snapshot requirements open. [Architecture](ARCHITECTURE.md) records the proposed production boundary and Phase 5F atomic publication contract. Do not activate Phase 5F until relevant gates pass. No backend, real-data or hardware approval.

## Geo7 closure / Geo8 activation - 13th December 2026 AEDT

Verified implementation `f2039a601ca60951a2bbdd3c2e67bb6e2248188e`, [CI 49008679800](https://github.com/NixMcRetro/GeoCities/actions/runs/49008679800), actual Ubuntu 26.04 job 150742295072: 171 tests in 104.983 s, OK. All four serial budget tests passed (cumulative caps, deadline/order, scratch inventory, actual worker rejection and recovery). Prior verified implementations: 21518f7 (163 tests), 661ca87 (165), 5e3ac9a (167). Serial job observations include a native four-volume independent fixture with 0.162492 s waited-child CPU, 0.229211 s wall, 2,309 B IPC, 337 B named logical scratch, 36,864 B observed allocated storage, 230 B sealed packet; tiny CI data, not production or peak memory. No live aggregate kernel quota claim.

Next chat: Phase 5E remains active. Read complete controlling documents and review threads, verify authenticated NixMcRetro and current development head/CI. First design and test delegated cgroup v2 containment (memory/pids, CPU usage/deadline and whole-group termination), dedicated scratch capacity enforcement, and fail-closed capability detection using synthetic CI only. Do not alter actual host cgroups, mount points, storage, services or privileges. If CI cannot provide delegation, explicitly distinguish model/unit tests from live enforcement and record the blocker. Then develop scalable parent-owned immutable source snapshots, exact non-EOS compressed consumption evidence where feasible, and durable staging/recovery design for Phase 5F; no production ingest until gates and approval. Compare SQLite shards, packed storage, WARC and ext4 before backend selection. Retain all existing source preservation and provenance rules, synthetic-only access, no original archive downloads or downloads above 100 MB, no host/SSD/service/destructive actions, no execution of archived content, no protected history changes, no merge of draft PR #1 without explicit approval. GitHub remains public-safe primary record; private evidence stays in existing private Drive. Continue autonomously in ordinary Chat, minimal manual tasks, actual CI evidence only.
