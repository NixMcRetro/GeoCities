# 🏛️ Reconstruction Architecture and Research

This document records the working architecture, preservation contract and
research assumptions behind the reconstruction. It combines current design
constraints with dated experiment notes; read the current objective and
[Current Project Status](CURRENT-STATUS.md) first, and treat older sections as
evidence rather than automatic instructions.

**GEO60 architecture review (2nd January 2027; accepted direction, architecture proposal only):** the maintained end-to-end architecture is the bounded standard-library `international_pilot` stack: immutable content-addressed payloads, occurrence/provenance manifests, conservative reference rewriting, explicit conflict/missing records and private loopback browsing. The SQLite catalogue/query and dependency layouts, 7z/containment/native diagnostics and external GEO55-GEO59 evidence tooling are research tracks or private evidence layers, not production components. The largest architectural gap is a first-class, reversible evidence and uncertainty record linking original references, candidate outcomes and reconstruction decisions; next scale boundary is disk-backed streaming metadata with on-demand presentation rather than in-memory monolithic manifests. GEO60 [strategic review](GEO60-STRATEGIC-REVIEW.md) records the full architecture findings, accepted W1-W5 sequence and long-term viability assessment. Its architecture direction is to keep GeoCities-specific adapters separate from reusable evidence, fixity, verification and safe-presentation contracts; document and version schemas and interfaces; and make reusable components extractable only after they are stable, tested, licence-reviewed and justified by a concrete second use case, without premature framework-building. The [W3 evidence and uncertainty architecture proposal](W3-EVIDENCE-AND-UNCERTAINTY-ARCHITECTURE-PROPOSAL.md) developed the candidate record families, reusable interfaces, versioning, migration, provenance, uncertainty semantics and independent-verification acceptance criteria. GEO60.2 then completed research-only standards review, a minimal versioned specification ([W3 evidence record specification](W3-EVIDENCE-RECORD-SPEC.md)), synthetic golden fixtures, a research-only producer, a streaming read-only sidecar adapter and an independent verifier ([W3 prototype results](W3-RESEARCH-PROTOTYPE-RESULTS.md)). GEO60.3 adversarial review ([GEO60.3 review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md), [privacy threat model](W3-PRIVACY-THREAT-MODEL.md)) withdrew the correlation-prone 1.0 public projection and updated the specification/schema to 1.1 with separately scoped public disclosure identifiers, allowlist sanitisation, disclosure receipt/private audit separation, tighter semantic/graph/migration rules and bounded filesystem/resource handling. **The W3 prototype remains research-only: no schema, storage format, UI, browsing policy or production architecture is implemented or activated in the reconstruction path.** GEO61 recorded conditional research-only W3 acceptance and additional resource/correlation limits carried to W5; GEO61 W4 research/proposal recommends a separate research-only selective-adjudication workflow (deterministic verification, calibrated assessment/abstention, independent corroboration, human escalation and explicit unresolved outcomes) without implementing or activating any adjudication component or changing frozen R10/R3.

**GEO62 W5 research note (3rd January 2027; planning only, not activated):** [W5 partitioned-scale research](W5-PARTITIONED-SCALE-RESEARCH.md) and [W5 proposal](W5-PARTITIONED-SCALE-PROPOSAL.md) assess the resource limits carried from W3 and propose a future scale architecture: immutable canonical JSONL segments in deterministic fixed logical hash buckets, rebuildable SQLite metadata/reference/edge indexes with explicit temporary-space caps, separate logical global record root and layout root, disk-backed global active-source and cross-partition dependency verification, immutable append-only generations with staged atomic commit/quarantine recovery, and streaming positive-allowlist public disclosure. They also propose a private, rebuildable local evidence candidate discovery layer with exact original URL/path preservation, separate derived lookup keys, provenance, time-uncertainty fields, duplicate/conflict groups and explicit unresolved/insufficient outcomes, kept distinct from adjudication and automatic substitution. The proposal recommends standard-library Python plus SQLite for a future W5.1 synthetic demonstration only; DuckDB, compression wheels, WARC/CDXJ libraries, backup/format tools and graph databases remain uninstalled, unreviewed candidates or deferred options. **No W5 implementation, architecture activation, schema change, real local metadata scan, storage backend selection or production/browsing/substitution change is authorised or executed; W3 1.1 and all existing holds remain unchanged.**

## Controlling Long-Term Objective and Development Test Bed (1st January 2027)

The ultimate objective is a **historically faithful, practically browsable private
GeoCities reconstruction**, potentially incorporating the full Archive Team
collection and complementary sources. The current bounded source collection
(about 18 GB) is primarily a **research, development and validation test bed** for
that eventual archive. Successful private browsing of the current collection is an
interim milestone, not completion of the project.

Architecture and implementation priorities must be justified by evidence and
experimentation against these historical complexities:

- case-sensitive and case-insensitive URL and filesystem behaviour;
- filename collisions, historical directory naming, URL encoding and redirects;
- overlapping archives containing identical, complementary or conflicting material,
  and deciding what to merge, where and under what evidential conditions;
- distinguishing genuinely different historical versions from duplicate captures;
- temporal reconstruction (for example a 2004 page versus a 2007 page and changes
  to images, stylesheets, scripts and other dependencies over time), without
  indiscriminately flattening versions or creating misleading cross-period
  combinations;
- incomplete captures, responsible cross-source recovery and avoidance of false
  completeness;
- neighbourhood-based URLs, username-based URLs, aliases and historical site
  migrations;
- preservation of source provenance, capture dates, original paths and
  reconstruction decisions in a reversible, reproducible and auditable form;
- distinguishing authentic historical content from archive-generated
  modifications, error pages and placeholders.

Existing research in [HISTORICAL-COHERENCE.md](HISTORICAL-COHERENCE.md), the
bounded trial modules under `tests/storage_*`, [LEGACY-AUDIT.md](LEGACY-AUDIT.md),
[HISTORICAL-RULES.md](HISTORICAL-RULES.md), [PHASE-5.md](PHASE-5.md) and the
upstream review in [SCOPE-ASSESSMENT.md](SCOPE-ASSESSMENT.md) must be considered
before implementing new bespoke solutions. The current bounded pilot remains a
useful validation and regression test bed; it does not yet implement full temporal
or cross-collection reconstruction policy, and the larger collection is a future
expansion rather than a completed capability.

The eventual planned storage configuration is a dedicated **1 TB source/archive
drive** and **2 TB working/processing drive**. The current N100 filesystem is a
development platform, not the permanent capacity limit. The planned drives are not
installed; current versus future feasibility and storage accounting are documented
in [SCOPE-ASSESSMENT.md](SCOPE-ASSESSMENT.md).

**Historical architecture checkpoint (15th December 2026 AEDT):** see [Current Project Status](CURRENT-STATUS.md) and [SQLite catalogue](SQLITE-CATALOGUE.md). The bounded alpha uses content-addressed loose payloads, streaming SQLite metadata and independently pinned derived presentation/dependency seals in synthetic integration; no final backend selection. Dependency format v1 is current; source interning v2 is detached, opt-in and untested. Earlier proposals and observations below remain dated evidence; the controlling long-term clarification above supersedes any suggestion that the current pilot or one physical host is the final scope.

Checkpoint: 13th December 2026. Design proposals, not implemented features.
Sole target: Ubuntu Server 26.04.1 LTS (x86-64), with Ubuntu 26.04 container CI.
Deployment is private/local-only; Apache is preferred, not mandatory. The
repository is software only, not a public archive mirror.

## 🛡️ Preservation Contract

Keep original compressed collections immutable. Original captures, subject to
fixity and provenance verification, are the production source of truth.
Rebuild v5 is an independent historical comparison dataset only, never a
production base or automatic fallback. See [Phase 4](PHASE-4.md). Preserve original member path
bytes (including case and non-UTF-8 names), collection identifiers, timestamps,
links, archive offsets/member identities, and distinct variants. A source
manifest records published checksums separately from locally computed SHA-256;
a checksum mismatch is reported, never silently repaired. Verify the patched
torrent and WORKSHOP lists against authoritative metadata before assuming
completeness. No new collection downloads without explicit approval.

Separate byte-level identity from historical URL identity. Identical payloads
can share one derived object while retaining every source occurrence and path.
Never delete an original or discard a different payload. Keep mappings and
reconstruction rules versioned, reversible, and auditable.

## 🧩 URL Resolution (Hypotheses to Test)

**Updated 1st January 2027:** the controlling requirements and empirical findings
are in [Historical addressing, URL resolution and shared resources](HISTORICAL-ADDRESSING-AND-RESOLUTION.md).
The current pilot is a development/validation test bed, not a complete historical
identity or redirect resolver. Always keep original recorded URL identity,
standards-compliant resolution, demonstrated historical aliases/redirects,
byte-identical content, contextual inference and unresolved ambiguity separate;
never blindly collapse hosts, paths, protocols, case variants or historical
versions. Preserve original references and any inference provenance/confidence/reason.

- Hostnames are case-insensitive; paths must not be globally lowercased.
- Exact path/byte match first, then documented neighbourhood and Yahoo ID
  aliases, then evidence-supported case fallback. Multiple distinct candidates
  must produce a deterministic, documented ambiguity result, not a silent guess.
- Investigate numerator/relative/root/protocol-relative/absolute/base/CSS/frame/
  script references, HTTP/HTTPS and bare/www/regional/image-host variants,
  shared platform assets, encoded/space/backslash paths, redirect evidence
  (HTTP/HTML/meta refresh), and time-dependent username/homestead mappings.
- Preserve percent-encoding and query semantics; distinguish literal '?' in an
  archived filename from the HTTP query separator. Test encoded separators,
  non-UTF-8 paths, trailing slash/index selection, nested directory case and loops.
- Treat server-generated indexes and tracking files as classifications, not
  deletion targets. Preserve historic symlink relationships as metadata.
- Derive golden fixtures from historical worklogs, observed test-collection quirks
  and both legacy branches; validate behaviour rather than blindly translating
  shell commands. Content-addressed equality is not URL/site identity, and
  temporal mappings require dated evidence and confidence/reason records.

## 💾 Candidate Storage Design

Stream bounded archive batches into a resumable inventory and derived content
store. Evaluate ext4 hash-addressed loose objects, SQLite BLOB shards, packed
objects with offset indexes, and WARC with URL indexes. SQLite metadata is the
initial prototype; PostgreSQL is optional if measurement warrants it.
Use binary keys for original names and separate versioned lookup keys.
Check disk free space, inode availability, solid archive extraction overhead,
transaction durability and interrupted-run recovery before each real batch.
Do not assume file-count duplicate rates equal byte savings.

Benchmark identical synthetic inputs: bytes on disk (including index/WAL),
ingest throughput, peak RSS and temporary space, random/sequential read latency,
case-resolution performance, crash recovery and integrity verification. Record
tool versions and fixture hashes. Select storage only after comparison.

## 🌐 Serving

Prototype Apache static serving with case-only mod_speling versus a small
indexed resolver behind Apache (Unix socket or loopback). No open proxy,
public exposure, live-resource fetching, PHP/CGI execution or writable archive
mounts. Archived HTML/JS is untrusted even on a LAN: isolate browsing origins
from administration, offer a safe default mode, and prevent live-network
requests using browser/network isolation rather than relying solely on CSP.
Keep original payloads and optional rewritten presentation separate.

## 📚 Research References and Questions

- [Archive Team GeoCities wiki](https://wiki.archiveteam.org/index.php/GeoCities):
  collection history, correction releases and source identification.
- [McRetro worklog](https://mcretro.net/the-geocities-rebuild-worklog/) and
  [GeoCities posts](https://mcretro.net/search/?q=geocities): case-sensitive
  storage, neighbourhood and Yahoo ID handling, historical reconstruction tests.
- [One Terabyte of Kilobyte Age](https://blog.geocities.institute/):
  original normalisation, database and conflict resolution methodology.
- [TentCities](https://geocities.inertspace.com/): content hashing and deep
  archive archaeology; validate methodology before applying reported ratios.
- [Software Heritage object storage](https://docs.softwareheritage.org/devel/architecture/object-storage.html):
  separate content objects from logical directories.
- [OCFL 1.1](https://ocfl.io/1.1/spec/): fixity, logical paths and versioning.
- [pywb](https://github.com/webrecorder/pywb) and
  [OutbackCDX](https://github.com/nla/outbackcdx): URL indexes and replay.
- [SQLite small BLOB benchmark](https://sqlite.org/fasterthanfs.html):
  motivation for measuring small-file storage, not a guarantee.
- [Apache mod_speling](https://httpd.apache.org/docs/2.4/mod/mod_speling.html):
  case correction baseline and directory scan costs.

## 🚧 Next Gate

Complete the script-by-script audit of 2022-archived and WIP-Ubuntu-22.04;
map every operation to a replacement or justified retirement. Build synthetic
fixtures and storage benchmarks in CI before accessing real source data.
Hardware availability, source checksums, archive formats, expanded size and
backup capacity remain unverified. No machine changes or real-corpus trial
without explicit approval. The November handover is historical; its hardware
allocation snapshot must be rechecked, not assumed current.

## Phase 5 Streaming Boundary - 13th December 2026

The first strict USTAR adapter inventories caller-supplied sequential bytes against a pinned expected single-file TAR claim, preserving raw headers and duplicate occurrences. It returns only after complete stream fixity and EOF validation. No payload publication or replay backend. See [Phase 5](PHASE-5.md) for strict format subset, byte/member limits and later compressed, multipart, nested and durable publication gates. No real data authorised.

## Phase 5E Production Snapshot and Worker Boundary - 13th December 2026

Design requirements, not verified production implementation:

- Read-only file descriptors and final identity checks detect many changes but do not create immutable snapshots. Require independently protected immutable source bytes or a verified read-only snapshot with a trusted ownership/write-exclusion boundary before decoding originals. Pin reviewed manifest, collection/archive identity, exact volume order, sizes and digests; verify all volume bytes and compare snapshot identity before and after decode. No writes to originals. Report incomplete/missing claims rather than infer from filenames.
- Plan bounded descriptor windows/reopen counts for large multipart sets. Reopening requires protected snapshot identity and verified volume binding, never uncontrolled path resolution. Budget total read/seek work, output bytes, members and repeated solid decoding cumulatively. Restart at an archive boundary unless a later independently authenticated solid-block boundary is demonstrated.
- Separate trusted preparation and untrusted decoder. Current synthetic seccomp filter is a useful post-preload gate, not a complete isolation proof. Require least-privilege identity, no inherited unrelated descriptors, network isolation, private scratch with aggregate allocation quota, process-group/cgroup limits (memory, CPU, pids), bounded IPC and validated worker exit. Test kernel-enforced resource limits and supervisor interruption separately from logical counters. No new filesystem paths in the decoder; verify all output against parent-side bounds and identity.
- Phase 5F design: stage derived objects and occurrence records under a parent-owned transaction, validate complete archive/worker success, then publish atomically with a durable commit marker. Recovery must distinguish pre-commit debris from committed records, retain conflicting occurrences, and never treat partial IPC or child exit failure as successful output. Measure actual filesystem allocation, write amplification, cleanup and recovery at synthetic interruption boundaries; power-loss durability remains separate.
- Compare SQLite BLOB shards, packed objects, WARC and conventional ext4 using identical synthetic occurrence identities and payloads. No backend preference becomes a production decision without measurement, review and separately authorised native hardware trials.

Do not activate Phase 5F implementation until the relevant decoder identity, compatibility and containment gates have passed. No production snapshot or hardware work authorised here.

## Phase 5E Parent Validation Trial - 13th December 2026

Verified implementation 21518f7f9856c80ea750045afbd56ae003a1d96c, [CI 49001849608](https://github.com/NixMcRetro/GeoCities/actions/runs/49001849608): actual Ubuntu 26.04 job log, 163 tests / 120.994 s, OK. Independent LZMA1 encoded header succeeded without EOS (226 B input, 131 B output, 768 B logical work, 12 operations); mixed directory/empty regular file plus three streams succeeded (286 B input, 131 B output, 774 B logical work, seven operations). Both 98,700 KiB worker peak RSS. Raw directory name does not include libarchive's converted trailing slash. Encrypted multi-coder header rejected before coder interpretation; single AES rejection regression passed. Unsupported member LZMA rejected. Tiny CI observations, not N100 performance.

New synthetic-only parent validation requires normal exit, empty diagnostic, bounded UTF-8 JSON, no duplicate fields/nonfinite constants, exact result/occurrence schema, parent-known fixture sequence, identity pins, independent payload bytes/CRC/SHA-256 recalculation, size and cursor budgets, and explicit rejection-only schema for excluded codecs. Fixed external positive pins are from prior independently produced CI fixtures; changes in generator output must be reviewed, never automatically repinned. Parent reconstructs hand-authored inputs. Bytes are capped at 1 KiB, report at 64 KiB; no files published. Two new tests exercise failed exit, malformed/duplicate/oversized IPC, false identities, reordered records, altered bytes/digests and resource claims; 165 expected tests, CI pending. This validates synthetic protocol/data, not execution attestation: compromised worker could fabricate known fixture bytes or metrics; external fixture creation still occurs within trusted worker setup, and production descriptor binding, parent-side actual byte staging, aggregate cgroups/quota and exact non-EOS compressed consumption remain open. No production dependencies or backend selected; no originals, hardware or merge authorised.

## Phase 5E Trusted Preparation Separation - 13th December 2026

Verified implementation 661ca871617186a21cfd12601a9e0bfdf8b88d06, [CI 49002543667](https://github.com/NixMcRetro/GeoCities/actions/runs/49002543667): actual Ubuntu 26.04 job log, 165 tests / 130.542 s, OK; both adversarial parent tests passed. New trial separates independently generated fixture/oracle preparation into its own resource-capped process and private scratch root, with a bounded binary volume packet returned to the parent. Parent derives actual input pins, compares fixed positive fixture pins, and binds rejection-only reports to actual generated input (including random encrypted fixture). Parent seals the bounded packet in a Linux memfd against writes, growth and shrinkage, and passes it as decoder stdin; decoder verifies seals and exact packet extents. No generator executable environment in decoder. Disk multipart case uses parent-created read-only inherited regular volume descriptors; parent rechecks bytes after worker exit, existing worker block verification and final snapshot check retained. Two tests cover sealed write/truncate denial, unsealed and malformed packet rejection; 167 expected tests, CI pending. Preparation and decoder each retain existing per-process resource bounds and separate wall supervision; this is not aggregate cgroup accounting, and trusted preparation still precedes decoder seccomp for input/descriptor validation and library preload. Memfd is bounded tiny synthetic transport only, not a scalable production snapshot or proof of worker honesty. No originals, hardware, production backend or merge authorised.

## Phase 5E Serial Aggregate Accounting Trial - 13th December 2026

Verified implementation 5e3ac9af4f21091ff83bf4bd9bb1eadc44d406ce, [CI 49003384006](https://github.com/NixMcRetro/GeoCities/actions/runs/49003384006): actual Ubuntu 26.04 job log, 167 tests / 56.309 s, OK; sealed mutation and malformed/unsealed rejection tests passed. New synthetic parent ledger shares 25 s job wall deadline between stages, retains per-stage timeouts, charges waited-child CPU deltas (6 s cumulative acceptance cap), cumulative IPC (192 KiB), named scratch logical observations (256 KiB), named scratch + IPC allocated observations (1 MiB), 128 named entries per observation and 64 KiB sealed packet. Reports per-stage and aggregate observations, requires both stages for external acceptance, latches budget rejection, and rejects symlink/nonregular/aliased scratch entries. Four new tests (171 expected): cumulative cap exhaustion, shared deadline/stage order, scratch inventory, actual worker IPC rejection and fresh recovery. CI pending. CPU is post-reap serial RUSAGE_CHILDREN accounting, not live process-tree enforcement; named scratch is post-stage, unlinked generator temporary files are not observed, and allocations may exceed limits transiently. No aggregate RSS inference or kernel cgroup/quota claim. Production requires delegated cgroup v2 memory/pids/CPU controls and dedicated scratch capacity enforcement plus independent wall supervision; no host changes or cgroup writes authorised. No original data, production backend or merge authorised.

## Phase 5F Preparation - Parent-Owned Staging and Recovery Contract

13th December 2026 AEDT. Design only; Phase 5E remains active. Do not implement production publication or activate Phase 5F until the relevant decoder, snapshot and containment prerequisites are reviewed and passed.

A job identity should bind exact source manifest digest, collection/archive/role, ordered source occurrence identities, protected snapshot digest, decoder build and protocol version, and reviewed resource policy. Parent alone allocates a bounded staging namespace using generated identifiers (never raw archive names as paths); workers return bounded framed metadata and payloads to the trusted parent. Parent computes digests over actual received bytes, checks ordered raw name/time/size/CRC records, rejects duplicate ordinals and missing occurrences, and retains every distinct source occurrence even when payload bytes coincide. No accepted partial job.

Proposed state machine: reserved -> staging -> validated -> committed; terminal rejected/quarantined is distinct. Validate source and final worker exit/empty group, resource/IPC limits and complete archive fixity before marking validated. Stage records and content in an independently capacity-limited area; sync payload data and metadata, verify every referenced object exists and matches its pin, then publish a single backend-specific durable transaction or immutable commit marker. For filesystem marker trial, keep rename on one filesystem, use exclusive non-overwriting publication with concurrent-publisher conflict checks, fsync data and affected directories, and never infer atomicity across filesystems. A visible commit marker must bind complete staged state; readers ignore uncommitted records. Backend-specific crash ordering and guarantees require measurement, not assumption.

Recovery should inspect parent-owned bounded state and validate commit identity. Uncommitted data remains quarantined or reusable only after full validated identity match; never automatically delete originals, overwrite an existing committed identity, or discard conflicting occurrences. Restart at verified archive boundary; do not resume a solid stream from an unverified offset. Test interruption before and after every durable transition, malformed or missing commit records, duplicate publishers, quota exhaustion, partial worker output, stale manifest/snapshot, and corrupt payloads. Distinguish process-exit tests from actual power-loss guarantees. No real-data, native N100 or filesystem configuration work authorised.

Compare SQLite BLOB shards, append-only packed objects, WARC and conventional ext4 under identical synthetic occurrence manifests and payloads, reporting allocated bytes including index/journal, orphan bytes, write amplification, recovery/fixity, latency and throughput. No final backend selected.

## Geo8 Synthetic Storage Baseline - 13th December 2026 AEDT

Phase 5F preparation only, not activation. Test-only stdlib trial compares two SQLite BLOB shards (DELETE journal, FULL sync), uncompressed packed objects plus canonical index, uncompressed WARC 1.1 resource-frame prototype plus the same index, and per-occurrence generated filenames plus index. Identical 96 deterministic occurrences, under 2 MiB payload, raw name hex, case/duplicate conflicts, repeated and empty payloads, nanosecond metadata and SHA-256; no deduplication. All data lives in a fresh temporary directory. Reopen and verify every exact ordered occurrence, payload and metadata; SQLite integrity check, packed/WARC framing and contiguous coverage, filesystem no unexpected object. Sync files/directories at baseline; report persistent logical/allocated bytes including directories and indexes, count files and directories, elapsed write/verification times. This is a tiny clean-close baseline, not actual ext4/N100 benchmarking or WARC independent validator, no transaction equivalence across shards, no transient journal/peak allocation measurement, no crash recovery or physical write amplification claim. Hosted CI filesystem/clock timing not production estimates. Further tests must measure interruptions, recovery, corruption, concurrency, quotas and peak allocations; no storage backend selected. Existing source and decoder restrictions unchanged. One new test (192 expected including explicit skip), CI pending; diagnostic CI 49019443923 also pending at authoring.

## Geo8 Storage Corruption Rejection and Fresh Rebuild - 13th December 2026 AEDT

Separate the synthetic clean-close readback verifier from writer. For each of the four test backends, deliberately alter one nonempty occurrence's payload in a fresh temporary copy (SQLite row, packed/WARC payload offset, or generated filesystem object). Require full fixity verification to fail, refuse overwriting the existing corrupt namespace, verify a fresh clean namespace, and confirm original corrupt test state remains rejected. This exercises logical corruption detection and fresh rebuild, not automatic repair or production crash recovery, quarantine policy, power-loss or transactional guarantees. No originals or persistent production data. Two storage tests total, 193 suite tests expected including possible fs-verity skip. Baseline CI 49019546313 pending at authoring; this new CI pending. Phase 5E remains active.

## Geo8 Verified Storage Baseline and Publication Visibility Trial - 13th December 2026 AEDT

Actual Ubuntu CI [49019546313](https://github.com/NixMcRetro/GeoCities/actions/runs/49019546313), job 150777627903: 192 run / 104.290 s, 191 passed, one explicit fs-verity skip. [49019641852](https://github.com/NixMcRetro/GeoCities/actions/runs/49019641852), job 150777918133: 193 run / 109.684 s, 192 passed, one skip. All four clean-close and corruption/non-overwrite/fresh rebuild tests passed. Manifest ad33a357857ad13d2d0a92e3c797a7e28b86af3d9977cf3baada521e71b71518, 96 occurrences, 205776 payload bytes. Exact persistent allocation repeated in both runs: packed 241664 B (232173 logical, 2 files), SQLite 262144 B (258048 logical, 2 files), WARC 270336 B (263610 logical, 2 files), filesystem 421888 B (229255 logical, 97 files). First-run write/verify ms respectively 1.109/0.437, 5.043/7.454, 2.032/1.245, 23.936/2.302; not comparable transaction costs or production measurements. Packed smallest in this tiny fixture only. Fixed native diagnostic CI 49019443923 also verified: 191 run / 110.960 s, 190 passed, one skip; capped Python output matches native but does not prove consumption.

New test-only publication trial: parent-owned fixed synthetic stage names, exact ordered occurrence verification plus bounded per-file inventory, canonical job/manifest/backend/stage marker, fsync files and directory, exclusive same-filesystem hard link of closed prepared marker (atomic no-replacement visibility, unlike ordinary replacing rename), then fsync publication directory. Missing marker uncommitted; invalid marker/changed stage rejects; stage and candidate retained, no automated deletion/reuse. Fixed process-exit probes at staged/prepared/linked/synced boundaries, competing publishers (one winner, both stages retained), marker tamper and stage corruption; fresh second stage after interruption. Three new tests, 196 expected including explicit skip, CI pending. This is a trusted temporary synthetic namespace, not hardened against concurrent hostile mutations, not power-loss durability, actual ext4, live scratch quota, or production staging approval. The hard-link candidate and marker share inode, immutable by convention only; production immutable protection remains outstanding. No production backend selection, source data, host or merge. Phase 5E active; Phase 5F not activated.

## Geo8 Partial-Write Process Interruption - 13th December 2026 AEDT

Extend test-only publication exit matrix with interruption during backend writing, not only after a complete stage: SQLite after first shard committed/closed, packed and WARC after second frame flushed/synced before index, generated files after second file. Fixed synthetic exit 71, no marker, partial stage cannot form a valid marker, fresh separate stage succeeds and partial one remains retained. Normalise expected missing shard/index/invalid storage errors to rejection in marker validation. Five process-exit boundaries per backend (20 cases), four competing publisher cases and marker corruption tests. No simulated power loss, no actual kernel quota or hostile filesystem assurance, no production stage implementation. Initial publication CI 49020068740 pending at authoring; new CI pending, 196 tests expected including fs-verity skip. Phase 5E active.

## Geo8 Verified Publication and Size-Distribution/Retrieval Trial - 13th December 2026 AEDT

Actual Ubuntu 26.04 CI [49020068740](https://github.com/NixMcRetro/GeoCities/actions/runs/49020068740), job 150779313428: 196 run / 96.734 s, 195 passed, one explicit fs-verity skip. [49020144946](https://github.com/NixMcRetro/GeoCities/actions/runs/49020144946), job 150779555548: 196 run / 119.278 s, same counts. All 20 partial/staged/prepared/linked/synced process-exit cases across four backends passed in latter run; pre-link remains invisible, post-link visible and verified, both stages retained. Concurrent publication exactly one winner and marker/stage tamper rejected. This does not prove power-loss durability, kernel quota or hostile filesystem safety.

New test-only scaling trial: three fixed 192-occurrence distributions (tiny, around 4/8 KiB allocation boundaries, mixed up to 32 KiB), each below 2 MiB payload, all four backends, same ordered raw metadata/bytes, no deduplication. Full readback then 384 deterministic shuffled ordinal lookups per backend (every occurrence twice, including empty/repeated payloads); verify exact metadata, bytes and SHA-256 per lookup; report index/open setup separately, median/p95 and aggregate lookup times, persistent allocation. SQLite uses primary-key lookups on persistent read-only connections; packed/WARC load existing JSON index and retain file handle; filesystem loads index and opens each generated object per request. WARC frame validation included. Warm process/cache after full verification, not cold disk, URL resolution, equalised validation overhead or throughput on N100. No backend selected. One added test, 197 expected including explicit skip; CI pending. Phase 5E active, no Phase 5F activation or host/source changes.

## Geo8 SQLite Transient Rollback-Journal Observation - 13th December 2026 AEDT

Additional bounded test builds the fixed mixed synthetic SQLite fixture, samples clean persistent allocation, begins a DELETE-journal FULL-sync transaction on one existing shard, mutates same-length payloads in that shard, samples named files and journal before rollback, then verifies journal removal and all original synthetic occurrences after rollback. Reports observed logical/allocated journal bytes and total before/during/after namespace usage; one sample, not peak, physical write amplification, crash recovery or cross-shard atomicity. This deliberately modifies disposable fixture data only. No production database or host access. Scaling CI 49021075586 pending at authoring; new CI pending, 198 expected tests including explicit skip. Phase 5E active.

## Geo8 Closure and Geo9 Activation - 13th December 2026 AEDT

**Geo9 - Phase 5E: Storage Architecture and Production Readiness Gates.** This checkpoint supersedes earlier next-chat priorities, not the existing preservation and approval rules. Phase 5E remains active; Phase 5F is not activated.

Final Geo8 implementation head `49134ddde5bacef9b9a1399b772c42ddfcca3e0a`. Actual Ubuntu 26.04 logs verified: scaling `cb5f2d32618eacd61f50ff03a9dd6cadc3c188bb`, [CI 49021075586](https://github.com/NixMcRetro/GeoCities/actions/runs/49021075586), job 150782595387, 197 run / 116.518 s, 196 passed, one explicit fs-verity skip. Journal [CI 49021134775](https://github.com/NixMcRetro/GeoCities/actions/runs/49021134775), job 150782775185, 198 run / 103.066 s, 197 passed, one explicit skip, zero failures. All 4608 shuffled ordinal retrievals verified (384 per profile/backend). Persistent allocated bytes (packed / SQLite / WARC / individual files): tiny, payload 54176 B: 114688 / 131072 / 176128 / 716800; block-boundary, payload 917472 B: 978944 / 1032192 / 1044480 / 1110016; mixed, payload 1487592 B: 1552384 / 1585152 / 1613824 / 1830912. Median retrieval ns in same order: tiny 1623 / 18565 / 10249 / 21760; boundary 13004 / 23955 / 27902 / 25639; mixed 12062 / 23684 / 25187 / 24876. These are warm ordinal lookups including different validation costs, not production throughput or URL resolver. Packed leads this experiment only. SQLite mixed rollback sample: before/after allocated 1585152 B; during 1630208 B; journal 41552 logical / 45056 allocated bytes; journal removed, full original fixity verified. Not peak allocation, physical write amplification or cross-shard atomicity. Prior publication CI 49020068740 and 49020144946 verified 195 passed, one skip each; all 20 process-exit scenarios, concurrent winner, tamper rejection and stage retention verified, not power-loss durability.

Geo9 next steps, ordinary Chat, GitHub as primary public-safe record and existing private Drive handover/evidence in place:
1. Verify authenticated NixMcRetro, actual development head, draft PR #1 and activation CI; read all controlling docs and unresolved review threads/replies.
2. Review storage benchmark methodology and candidate tradeoffs, bounded synthetic URL-to-occurrence lookup (retain all duplicates, conflicts, raw name/case and timestamps; never silently choose/discard variants), compare retrieval and index costs, larger bounded synthetic distributions if useful. No backend selection solely from tiny CI results. WARC prototype lacks independent conformance validation; actual ext4/N100, cold reads, peak scratch/journal, physical write amplification and power-loss durability remain unverified.
3. Advance test-only native C ABI validation on Ubuntu 26.04, exact runtime/package/header/security/licence review, independent wider and multipart fixtures and constrained negative/recovery evidence; no production binding or weakened Python gate/seccomp. Explain package size and obtain required approval before new toolchain installation, use existing permitted disposable tools where possible.
4. Live delegated cgroup v2 memory/CPU/pids/whole-group termination, scratch byte/inode limits (including unlinked files) and actual scalable immutable snapshot enforcement are hard production blockers. Hosted CI fs-verity ENOTTY and read-only cgroup observation are unavailable/insufficient, not passes. Continue fail-closed capability/model tests and design a precise minimal isolated host validation plan, with risks, commands and rollback; seek explicit approval before any host, privileged, mount, storage, service or system change. No manual task now.
5. Durable parent staging, complete commit identity, recovery/quarantine, concurrent publication, immutable protection, capacity and crash/power-loss validation before production approval. Do not activate Phase 5F or select production decoder/backend until relevant gates passed and reviewed.

Preserve original-source-first approach; Rebuild v5 comparison only. Sole deployment target Ubuntu Server 26.04.1 LTS x86-64; dedicated N100 intended, not verified, private LAN Apache preferred. Synthetic only; no original archive downloads or downloads above 100 MB without approval, no archive execution, no production data or external SSD access, no privileges/host changes, no protected branch modification, no merge without explicit approval. Retain all original bytes, raw names, case, timestamps, URL identity, duplicate occurrences and variants. Public-safe evidence in GitHub, private evidence in existing Drive project, no duplicate handover or sharing changes. Report actual CI results only. This activation is a documentation-only commit; verify its CI separately.


## Geo9 URL Index Verification and Lookup Policy Trial - 13th December 2026 AEDT

Actual Ubuntu 26.04 [CI 49021960817](https://github.com/NixMcRetro/GeoCities/actions/runs/49021960817), job 150785466348: 201 tests / 61.004 s, 200 passed, one explicit fs-verity skip, zero failures. All three exact URL tests passed; 4608 verified payload retrievals. For each profile, 192 occurrences / 12 keys, 26 requests per index, 384 matches and two misses; JSON index allocated 8192 B, SQLite 20480 B including directory. Median lookup ns (tiny/boundary/mixed): JSON 234/238/202, SQLite 7559/7675/7613. JSON resident dictionary vs SQLite read-only query; tiny warm observations, not end-to-end latency or memory scaling. Packed payload store allocated 118784/978944/1552384 B; remains lowest in these profiles, no production selection.

New test-only lookup policy: separate hostname-insensitive key over explicitly synthetic literal ASCII http URLs, exact host/path/query before directly evidenced synthetic alias and explicitly enumerated case fallback. All matching ordinals retained, deterministic candidate groups and payload conflict flag, no winner, no recursive aliases, no escape or query case folding, no historical rule approval. Existing literal index and earlier policy request parser unchanged. Four policy tests and one cardinality/combined allocation test, 206 expected including possible skip; CI pending at authoring. Cardinality trial holds 192 tiny occurrences constant with 1/12/192 distinct keys, complete index validation plus bounded timed query sample, four payload stores and sum of separate index/store allocations (excludes shared parent; not integrated index or peak allocation). No real data, replay, networking, production backend, Phase 5F, hardware, privilege or merge authorised.


## Geo9 Temporal Capture Identity Gate - 13th December 2026 AEDT

Prior implementation 5853b6ce50608b3d1daa58c59cc8bea7b46f2656, actual Ubuntu 26.04 [CI 49022373254](https://github.com/NixMcRetro/GeoCities/actions/runs/49022373254), job 150786818776: 206 run / 143.040 s, 205 passed, one explicit fs-verity skip, no failures. All four lookup policy tests and cardinality test passed. At 1/12/192 distinct keys across 192 tiny occurrences, JSON index allocation 8192/8192/12288 B, SQLite 20480/20480/20480 B. Packed plus separate JSON index allocated 122880/122880/126976 B; packed plus SQLite 135168 B each. Hosted tiny measurements only, not production selection.

User identified distinct historical captures of the same URL, e.g. a 2001 site page and a 2009 closure-era capture. Existing synthetic metadata preserves member mtime, ordinal, URL and payload digest; it does not model independent capture chronology. Different payloads at different capture times are not inherently reconstruction conflicts. Existing non-temporal ambiguity flags remain conservative and are not evidence of contemporaneous conflict.

New design gate (not implemented): preserve each immutable occurrence and literal URL, separate versioned lookup key, and independent capture-time evidence. Store original timestamp representation, source and locator of evidence, meaning (capture vs HTTP Last-Modified vs member mtime vs archive packaging vs ingest), timezone/precision, and supported UTC instant or interval; absent/contradictory time evidence remains explicitly unknown or disputed. Never derive capture time from mtime, archive filename, collection year, closure date, WARC creation date or ingest time alone. WARC target capture time must be supported by provenance; do not invent a historical WARC-Date for derived records with unknown capture time. Preserve status, redirect target and response metadata if actually recorded; unknown is not 200 OK. Never fetch redirect destinations.

Proposed timeline index: lookup key plus capture-time evidence and stable occurrence identity; temporal order independent of ordinal, hash and ingestion order. Identical payloads at separate dates may share derived content but retain distinct observations. Same-time incompatible observations remain ambiguous; date intervals overlapping are not proof of simultaneity. Uncertain and undated variants remain discoverable outside the ordered timeline. No silent winner, deletion, destructive normalisation, or automatic latest/nearest default. An explicit as-of mode may return latest evidenced instant at or before the request, all ties; no future fallback, and disclose gaps and excluded undated/uncertain records. Exact date or time-range queries preserve precision; policy for overlapping ranges and cross-capture assets/redirects requires review. No mixing different dates invisibly, no live network, no archived code execution.

Next highest-priority synthetic gate: separate capture evidence types, timeline grouping, duplicate bytes across dates, different bytes across dates, same-time conflicts, out-of-order ingestion, missing/disputed/year-only timestamps, mtime differing from capture date, as-of no-future/ties, and date-aware link/asset selection design. Compare URL/time index allocation and lookup costs against existing storage trials. Real collection chronology and actual historical closure pages not verified; no originals, production host, decoder/backend choice, privileges, Phase 5F or merge authorised.


## Geo9 Synthetic Capture Chronology Trial - 13th December 2026 AEDT

Documentation activation fbf8fd03ff2cceaf7da529eaa2df7ae499ffbadd, actual Ubuntu 26.04 [CI 49022786459](https://github.com/NixMcRetro/GeoCities/actions/runs/49022786459), job 150788132195: 206 run / 91.613 s, 205 passed, one explicit fs-verity skip, zero failures.

New test-only bounded in-memory temporal model: immutable occurrence records, literal URL/raw name/mtime/payload digest, independent evidence meaning/raw/source/locator/precision, canonical UTC-second instants and explicitly UTC year intervals, opaque dates, absent evidence, conservative disputed claims. Non-capture timestamps never establish chronology; distinct or opaque-plus-precise capture claims remain disputed even if intervals overlap. Exact normalised-host lookup only, no alias/HTTP/replay integration. Ordered instant groups retain all ordinals and flag differing payloads within a single instant; successive different payloads are not globally treated as contemporaneous conflict. As-of explicitly returns latest evidenced instant no later than request, all ties, plus all excluded interval/unknown/disputed observations; no future fallback or implicit default. Half-open range returns exact instants and separately overlapping intervals, with undated/disputed records visible. Five synthetic tests: shuffled ingestion, repeated bytes across dates, different late variants, distinct asset URL, independent mtime, missing/disputed/year-only dates, range boundaries, as-of ties/no-future, invalid input/fixity. 211 expected including possible explicit skip, CI pending at authoring. This is an in-memory model using synthetic evidence labels, not authentication of actual capture evidence, a persistent index, general timestamp parser or replay policy. Next persistent temporal index and date-aware asset/redirect selection tests; no real collection chronology established. Phase 5E active; no originals, hardware, privileges, production backend/decoder choice, merge or Phase 5F activation.


## Geo9 Persistent Temporal Index Trial - 13th December 2026 AEDT

Verified implementation 878d525b8b22413168b3857bbf058b59d904de82, actual Ubuntu 26.04 [CI 49023748955](https://github.com/NixMcRetro/GeoCities/actions/runs/49023748955), job 150791252608: 211 run / 113.017 s, 210 passed, one explicit fs-verity skip, zero failures. All five capture chronology tests passed.

New synthetic-only SQLite metadata index, separate from payload storage, with original URL/name/mtime/evidence/digest metadata and derived normalised host, target, chronology state, fixed UTC bounds and ordinal. B-tree on host/target/state/start/ordinal supports explicit as-of and range lookups. Fresh stage only, DELETE journal and FULL sync, independent expected-record manifest and complete read-only reopen comparison, no overwrite. Query outputs checked against in-memory CaptureIndex; same-time ties and conflicts, overlapping intervals and unknown/disputed evidence retained. Three new tests: 28 fixed timeline/as-of/range requests including absent and hostname-case variants, query plan index use, 192 observations at 1/12/192 distinct URLs with bounded query samples, and altered metadata/manifest rejection with fresh stage and original retained. Report index allocation including manifest, write/setup verification and warm lookup time; no payload storage counted, no integrated backend selection. 214 expected including possible skip; CI pending. Trusted synthetic namespace and full expected records at reopen, not scalable authentication, hostile mutation protection, crash/power-loss or production replay. Next date-aware assets and redirects, temporal index scaling and manifest-bound publication. Phase 5E active; no originals, host, privileges, production backend/decoder choice, merge or Phase 5F activation.


## Geo9 Date-Aware Resource and Redirect Trial - 13th December 2026 AEDT

Verified implementation cd905bc0b508ff0bf503a1d2c2c41f7b3712c60a, actual Ubuntu 26.04 [CI 49024884504](https://github.com/NixMcRetro/GeoCities/actions/runs/49024884504), job 150794971911: 214 run / 61.767 s, 213 passed, one explicit fs-verity skip, no failures. All three persistent index tests passed. Ten observations: 28 queries, 28672 allocated B, median 57325 ns, p95 120210 ns. Density trial 192 observations at 1/12/192 distinct URLs: each 135168 allocated B, median mixed timeline/as-of/range query ns 261500/76763/52367, sample counts 3/36/144. Tiny warm measurements with unequal result cardinalities and query counts, not comparable production latency or payload storage.

New synthetic-only resource decision model: explicitly selected precisely dated page anchors lookup; default exact instant only, earlier fallback requires explicit bounded age window (trial cap 366 days, not a recommended production default); no future or undated fallback. Report earlier-outside-window, future-only, uncertain, missing, unknown response status and ambiguity; retain same-time duplicates and disclose selected time/age and excluded future/uncertain ordinals. Differing captured status or Location at the same instant is ambiguous even for equal payload digest. Response metadata is an explicit synthetic sidecar per occurrence, not inferred from payload or real HTTP evidence. Redirect trace is inert, synthetic absolute HTTP .invalid targets only, no relative resolution, network, parsing or execution; missing/unsupported Location, loops and hop bound terminate. Time may not move forward on redirect hops, total explicit earlier window retained. Five tests cover strict assets, explicit earlier opt-in, redirect termination, non-increasing redirect time, and invalid response evidence. 219 tests expected including possible skip; CI pending. No actual capture cohort/session identification yet, same instant does not prove same crawl, no guarantee of historical coherence, no serving or persistent sidecar integration. Next bind temporal/response metadata to payload manifest and publication, then compare time-index scaling; other production gates remain open. Phase 5E active; no originals, host, privileges, production backend/decoder selection, merge or Phase 5F.


## Geo10 Activation - Phase 5E: Temporal Provenance and Manifest-Bound Publication - 13th December 2026 AEDT

Geo9 implementation head b756e42c179a1f4786660324254b0b762f84f675; actual Ubuntu 26.04 [CI 49026238619](https://github.com/NixMcRetro/GeoCities/actions/runs/49026238619), job 150799292821: 219 tests / 110.470 s, 218 passed, one explicit fs-verity skip, zero failures. All five date-aware resource/redirect tests passed. Earlier verified milestones: 201 exact URL, 206 lookup precedence/cardinality, 211 capture chronology, 214 persistent temporal index, each with one explicit skip and no failures. No production selection. This activation is documentation-only; reconcile its own CI separately.

User identified successive captures of the same historical URL (e.g. 2001 vs 2009 closure-era). Preserve each occurrence, original literal URL, raw filename bytes, mtime, payload digest, independent capture-date evidence, precision and unknown/disputed states; different dates are not inherently conflicting. Exact-time resources by default, explicitly bounded earlier fallback only, no future or undated substitution. Inert redirect traces never move forward in time, stop at loops/limits/unsupported targets. Same instant is not proof of common capture cohort. Current trials are separate synthetic in-memory/SQLite models, not authenticated historical evidence, integrated persistent response sidecar, production replay or immutable publication.

Geo10 ordered priorities:
1. Reconcile branch, draft PR, CI and documentation; verify actual logs, review unresolved comments and replies.
2. Bind temporal evidence, response status/Location, occurrence provenance, cohort evidence and payload digest to an independently expected canonical manifest. Preserve raw evidence and unknown values; distinguish collection/source/archive/member IDs from crawl cohort IDs. Do not infer same cohort from timestamp, filename, year, or collection alone. Test same cohort, distinct cohort at same time, unknown/disputed cohort, repeated bytes, changed metadata, cross-occurrence swaps and missing records.
3. Integrate synthetic persistent temporal/response index with parent-validated payload staging, manifest-bound durable publication, read-only reopen, rejection/quarantine, interrupted and competing publishers. Preserve rejected artefacts; no deletion or overwrite, no claim of actual power-loss or hostile concurrent mutation protection.
4. Measure combined payload/index/provenance allocations and query costs across existing four backends, bounded differing URL/capture/cohort cardinalities. Include manifest and staging overhead, distinguish warm/cold and process interruption from power-loss; no production backend selection based solely on tiny hosted trials.
5. Continue unresolved target Ubuntu scalar C ABI and decoder exact-consumption gate, live delegated cgroup CPU/memory/PID/whole-group termination, scratch byte/inode including unlinked allocation, scalable immutable snapshots and actual filesystem enforcement, physical durability. Do not weaken fail-closed gates to make tests pass. No Phase 5F activation without review of gates.

Constraints unchanged: regular Chat, NixMcRetro GitHub identity only, develop-ubuntu-2604 branch, PR #1 draft/unmerged; main and historical branches untouched. Sole target Ubuntu Server 26.04.1 LTS x86-64, intended N100 unverified, private LAN Apache preferred. Originals authoritative, Rebuild v5 comparison only; synthetic work only, no original archive downloads or >100 MB downloads without explicit approval, no production hardware/SSD/mount/privilege/network/service changes, no archived code execution or live URL fetching. Explain any necessary package size/effects/risks/rollback before seeking approval. GitHub primary public-safe record; private Drive handover/evidence maintained separately in place. Australian English, Oxford commas, ordinal human-readable dates. No manual task currently; continue bounded safe synthetic work and report actual CI only.

## Geo10 Synthetic Temporal Provenance and Combined Staging - 13th December 2026 AEDT

Activation CI [49027207043](https://github.com/NixMcRetro/GeoCities/actions/runs/49027207043), job 150802443224, actual Ubuntu 26.04 log: 219 tests / 117.475 s, 218 passed, one explicit fs-verity unavailable skip, zero failures. NixMcRetro identity and draft PR #1 activation head verified; no unresolved inline review threads or private handover comments.

New test-only trial binds literal URL, raw filename, member mtime, payload size/SHA-256, raw temporal evidence and derived bounds, captured response status/Location, source collection/archive/digest/member identity and cohort claims (issuer, crawl ID, locator, raw evidence) into exact canonical JSON with a separate parent-supplied SHA-256. Unknown/disputed cohorts remain explicit, identical instants/payloads do not establish shared crawl identity. Same-cohort exact-time candidates are a separate conservative query, not a replacement for existing chronology or replay. Five tests include an independently assembled single-record oracle, shuffled input, changed time/response/source metadata, cross-occurrence provenance swaps, missing records, unknown/disputed cohorts, source identity collision and combined fresh staging/reopen for all four backends. The stage duplicates complete metadata in backend records and creates a separate verified SQLite temporal index; tampered index must reject and fresh stage retains the rejected stage. Combined allocation printed for tiny fixtures only. CI pending at authoring; no test result claimed yet. No commit marker integration, competing publisher/process-exit or hostile filesystem/physical durability assurance for this combined stage; no authenticated real provenance or production selection. Next integrate canonical marker with independently pinned complete stage, then adversarial publication tests and varied combined storage measurements. Remaining decoder/kernel/scratch/immutable gates unchanged; Phase 5E active, no originals, hardware, privileges, Phase 5F or merge authorised.

## Geo10 Verified Manifest and Publication Trials - 13th December 2026 AEDT

Initial 2612664410efeec94f29c260a90d804da2f297a6 CI [49027748028](https://github.com/NixMcRetro/GeoCities/actions/runs/49027748028), actual job 150804193933: 224 run / 113.645 s, four backend subtest errors (JSON tuple/list readback mismatch), one explicit fs-verity skip. Corrected 678b77e553aa27fbbbd5164574870363d121f03e CI [49027768318](https://github.com/NixMcRetro/GeoCities/actions/runs/49027768318), job 150804257851: 224 run / 61.521 s, 223 passed, one explicit skip, zero failures. All five manifest tests passed. Seven-occurrence combined stage allocation (payload, duplicated provenance, temporal index, manifest, directories): packed 49152 B, WARC 49152 B, SQLite 53248 B, files 73728 B. Logical bytes respectively 25813, 28120, 34908, 25665. No production inference.

Publication 56bdcb01ea5597a9a8ddb6a79847e16ae819dffe, CI [49027944000](https://github.com/NixMcRetro/GeoCities/actions/runs/49027944000), actual job 150804832042: 227 run / 64.684 s, 226 passed, one explicit fs-verity skip, zero failures. Three additional tests passed, including 24 exit scenarios (four backends x six boundaries), competing publishers, wrong parent pin and repinned corrupted temporal index. Partial/payload/staged/prepared invisible; linked/synced visible and independently verified. Both stages retained; corrupt marker never overwritten. No physical durability, hostile filesystem, automatic quarantine or production replay claim.

New combined scale trial: 192 synthetic occurrences per paired payload/URL/time/cohort profile (tiny 1/1/1, block-boundary 12/8/4, mixed 192/16/32), four backends, published unique-inode allocation including stage and marker, separate payload/index/manifest costs, 384 warm temporal as-of and 384 ordinal payload queries per combination with fixity/reference checks. Distinct cardinalities asserted; these paired profiles do not isolate causal effects. No integrated production cohort query or cold-cache claim, no hardware or original archive access. CI pending at authoring. Remaining target Ubuntu C ABI, decoder exact-consumption, live cgroup, scratch, immutable source and physical durability gates unchanged. Phase 5E remains active; no production backend selection, Phase 5F activation or merge.

## Geo10 Verified Combined Scaling - 13th December 2026 AEDT

Implementation bab8ae7c063c5e0b0af78effa297b1229d4c4cc2, actual Ubuntu 26.04 [CI 49028238529](https://github.com/NixMcRetro/GeoCities/actions/runs/49028238529), job 150805786639: 228 tests / 110.966 s, 227 passed, one explicit fs-verity skip, zero failures. All twelve profile/backend combinations verified, 4,608 warm temporal as-of queries and 4,608 ordinal payload retrievals. Published unique-inode allocation including marker and stage:

| Profile (URL/time/cohort cardinalities) | Original payload B | Packed B | SQLite B | WARC B | Files B | Manifest logical B | Temporal allocated B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| tiny (1/1/1) | 54176 | 585728 | 663552 | 647168 | 1204224 | 171959 | 131072 |
| block-boundary (12/8/4) | 917472 | 1449984 | 1519616 | 1515520 | 1601536 | 172215 | 131072 |
| mixed (192/16/32) | 1487592 | 2027520 | 2080768 | 2088960 | 2326528 | 172639 | 135168 |

Marker allocated once despite two names: 4096 B for packed/SQLite/WARC, 24576 B for generated files. Manifest allocated 172032/176128/176128 B, separate index 131072/131072/135168 B. Median warm ordinal retrieval ns packed/SQLite/WARC/files: tiny 2724/17826/7722/16205; boundary 9654/21543/18578/20000; mixed 9575/21422/17657/19509. Temporal as-of median range across four backends: tiny 153603-156447 ns; boundary 76346-78639 ns; mixed 70166-72630 ns. Separate timing, not end-to-end cohort/response resolution or cold-cache benchmark. Paired profiles confound payload distribution and cardinality. The tiny original payload is smaller than the manifest itself, motivating lossless normalised provenance and separate occurrence/content identity experiments; packed leads this trial only, no selected backend. WARC prototype has no independent conformance validation. No native ext4, peak allocation, physical write amplification or power-loss claim.

Scalar C ABI existing-toolchain gate implementation d569488f419e523ee61ab192a2bd781636e89c67, [CI 49028452167](https://github.com/NixMcRetro/GeoCities/actions/runs/49028452167) in progress at authoring. No new package installation. The latest verified log reports read-only cgroup v2 mount and fs-verity errno 25, both unavailable for live enforcement. A ResourceWarning for an unclosed SQLite connection appeared during the scale trial; close the new test's explicit corruption connection deterministically (other pre-existing tests may also emit warnings). New documentation/cleanup CI separate, pending. No production decoder/ABI, backend, real archive, N100, privileged or mount changes, Phase 5F activation or merge authorised.

## Geo10 Verified Lossless Normalisation and Persistent Cohort Queries - 13th December 2026 AEDT

Normalisation implementation 0b465216ce6772d8faeb3c4c89d31037775e78d2, actual Ubuntu 26.04 [CI 49031162740](https://github.com/NixMcRetro/GeoCities/actions/runs/49031162740), job 150815237676: 233 run / 75.143 s, 231 passed, two explicit skips, zero failures. All four new tests passed. Canonical original/normalised manifest bytes: tiny 171959/20469, boundary 172215/22197, mixed 172639/33256 (88.1%, 87.1%, 80.7% reductions). Matched stage allocation excluding publication marker, with unchanged temporal index:

| Profile | Packed original/normalised B | SQLite B | WARC B | Files B |
| --- | ---: | ---: | ---: | ---: |
| tiny | 577536/266240 | 655360/282624 | 638976/327680 | 1175552/868352 |
| block-boundary | 1441792/1130496 | 1511424/1187840 | 1507328/1196032 | 1572864/1265664 |
| mixed | 2019328/1720320 | 2072576/1757184 | 2080768/1781760 | 2297856/2002944 |

Persistent cohort index implementation 4bc237f64168de5f634730beb9b64f4792fafacb, actual [CI 49031290543](https://github.com/NixMcRetro/GeoCities/actions/runs/49031290543), job 150815650648: 235 run / 72.954 s, 233 passed, two explicit skips, zero failures. Both persistent query tests passed including response conflict, exclusions, wrong pin and semantic tamper. Integrated publication 1a5cc17b18ee168cdb1eda47fd20aecbf610ee77, CI 49031418003 pending at authoring. New matched published-layout trial compares full and normalised cohort format across same 12 profile/backend combinations, unique-inode total allocation including markers, compact index and manifest costs, 384 warm cohort and as-of comparisons and 384 compact ordinal retrievals per combination. No cold cache, physical durability or production throughput inference. CI pending. ResourceWarnings persist elsewhere; no production selection, real data, hardware, privilege, Phase 5F or merge. Next decoder-to-stage integration and retained quarantine after verified results.

## Geo11 Activation - Historical Coherence, Missing Asset Recovery and Decoder Integration - 13th December 2026 AEDT

Geo10 publication implementation 1a5cc17b18ee168cdb1eda47fd20aecbf610ee77, actual [CI 49031418003](https://github.com/NixMcRetro/GeoCities/actions/runs/49031418003), job 150816069452: 237 run / 156.063 s, 235 passed, two explicit skips, zero failures. All 24 process-exit cases and four backend publisher races, wrong format/pin and repinned corruption tests passed. Matched published layout implementation edf3148e165367c9d8f3ca37790227a45bfc6fd9, actual [CI 49031528886](https://github.com/NixMcRetro/GeoCities/actions/runs/49031528886), job 150816433836: 238 run / 131.383 s, 236 passed, two skips, zero failures. 12 combinations, 4608 cohort, 4608 as-of and 4608 ordinal comparisons. Total unique-inode published allocation (includes markers):

| Profile | Packed full/compact B | SQLite full/compact B | WARC full/compact B | Files full/compact B |
| --- | ---: | ---: | ---: | ---: |
| tiny | 585728/249856 | 663552/266240 | 647168/311296 | 1204224/872448 |
| block-boundary | 1449984/1114112 | 1519616/1171456 | 1515520/1179648 | 1601536/1269760 |
| mixed | 2027520/1708032 | 2080768/1744896 | 2088960/1769472 | 2326528/2011136 |

Compact SQLite temporal index file allocation 98304/98304/106496 B (tiny/boundary/mixed); cohort warm median range 201335-203498/47972-48894/39790-40201 ns. No native N100/ext4, cold cache, power-loss or production throughput claim. SQLite ResourceWarnings persist. Scalar C compiler/header and fs-verity skips remain, live cgroup/scratch/immutable and physical durability unverified.

User approved further synthetic historical-coherence/missing-asset research and development. Controlling new design and acceptance plan: [HISTORICAL-COHERENCE.md](HISTORICAL-COHERENCE.md) (research sources and limitations included). Preserve strict baseline, add sticky browsing target, explicit evidence-backed crawl windows, bounded static dependency graph and missing classification, cross-collection candidate discovery and separate reproducible reconstruction manifest; retain actual synthetic decoder-to-stage binding and quarantine as a key integration gate. Do not mistake candidate discovery, identical bytes or visual completeness for historical proof. No change to production safety constraints. Phase 5E remains active. Geo11 is the next chat, not Phase 5F. No source download, actual archive access/execution, N100/SSD/privilege/service/network changes, production choice or merge approved. GitHub remains authoritative; private Drive handover/evidence maintained in place. No manual task currently.

## Geo12 Closure and Geo13 Activation - 13th December 2026 AEDT

**Geo13 - Phase 5E: Integrated Reconstruction and Native Validation.** This is the next regular Chat handover, not Phase 5F activation. Latest implementation 909072aa2fb26deda5a4c718f3b298bb3613cbf7, documentation checkpoint 30b6d28bfc15c24550f2446f06d51f5b29006028. Actual Ubuntu 26.04 CI [49066299695](https://github.com/NixMcRetro/GeoCities/actions/runs/49066299695/job/150929306370), 303 tests / 201.714 s; [49066347316](https://github.com/NixMcRetro/GeoCities/actions/runs/49066347316/job/150929458733), 303 tests / 228.296 s. Each 301 passed, two explicit capability skips, zero failures and zero ResourceWarnings. Both decoder reconstruction methods passed, including actual fixed LZMA2 HTML->CSS->GIF decoded bytes, verified publication, independently pinned fixed synthetic capture evidence, recursive strict plan and persistent revision across all four backends, plus missing publication/cross-job/repinned claim rejection. All 40 process exits and 20 injected I/O faults passed again. Supersede pending CI statuses in preceding checkpoints and acceptance matrix; do not mistake this for native enforcement or real capture authentication.

Geo12 progressed from 275 verified methods at Geo11 closure to 303; corrected subprocess startup regression, persisted parent resource evidence and cross-job binding, added multipart source-manifest distinction, verified SQLite closure cleanup, expanded interruption and I/O failure recovery, bounded containment and scratch models and actual open-unlinked allocation observation, snapshot fixity/lifetime tests, descriptor/marker identity checks and integrated decoder-to-reconstruction bridge. The separate synthetic ingestion representation retains unknown capture dates/status; claims are fixture-only and independent of mtime, and derived reconstruction is not a replacement for the original. All four storage backends remain candidates. Three explicit historical policies remain unselected for production. Revision history preserves exact manifest bytes; old semantic reproduction requires corresponding source revision. Private historical evidence reviewed structurally (794 consecutive split TAR segments indicated in listing, conflicting historical counts; no current fixity/completeness claim). No original archive download or access.

Geo13 ordered priorities:
1. Verify authenticated NixMcRetro, branch head, draft PR #1, actual activation CI, all controlling documentation and unresolved review comments/replies. Complete outstanding full accumulated PHASE-5, 7Z-DECODER-GATE, HANDOVER and private handover review in bounded chunks; earlier full reviews of architecture, AGENTS, roadmap, historical coherence, kernel containment and November handover recorded. Do not claim complete review without reading. Existing private handover had no unresolved comments at closure inspection.
2. Extend actual decoded occurrence-to-reconstruction integration with independently expected evidence absence, conflicting claims, explicit URL mapping, payload/response/chronology uncertainty and revision provenance; retain all decoded members even if no historical claim is available. Reject repinned substitutions; preserve distinct original and derived identities; compare strict, historical and explicit restored modes without selecting a default. Avoid redundant model-only tests; prioritise distinct meaningful integration and verified evidence.
3. Prepare native read-only capability inventory on the confirmed existing Ubuntu installation. User approved testing there when ready (8d7f09311f685ebbe4c4b467dc3da1ce08b0106e); confirm actual target/OS/version/resources and safe temporary work location first. Existing tools, bounded unprivileged non-destructive synthetic fixtures only. Direct SSH unavailable in regular Chat; provide precise reviewed commands for user when needed. No native commands run yet. If compiler/headers or supported filesystem/delegation available, design bounded checks under actual isolation; do not treat mere controller visibility as delegation. No new installs, downloads, privileged cgroup/mount/quota configuration, service/network changes, original archive/SSD access, destructive operations or production deployment under this approval. Separately obtain approval with exact commands, effects, capacities, package sizes, risks and rollback for anything beyond this scope. Defer exhaustion/group-kill tests without safe isolation.
4. Resolve target scalar ABI/consumption, delegated CPU/memory/pids/group termination, enforced scratch bytes/inodes including unlinked allocations, scalable protected immutable source snapshots and physical durability in staged validation; two hosted capability skips remain. Use PHASE-5E-ACCEPTANCE.md and KERNEL-VALIDATION-PLAN.md, distinguish models, actual diagnostic evidence, native test and production proof. No Phase 5F activation until relevant gates passed and reviewed. No production backend/decoder/policy decision without explicit approval.

Constraints unchanged: regular Chat, GitHub primary public-safe technical record, existing private Google Drive handover and Historical Evidence maintained in place; NixMcRetro only, never michellesandell. develop-ubuntu-2604, draft PR #1 open/unmerged, no protected branch changes or merge. Sole target Ubuntu Server 26.04.1 LTS x86-64, intended N100 identity unverified, private/local-only, Apache preferred. Originals authoritative, Rebuild v5 comparison only. Preserve original bytes, raw names, case, chronology evidence, duplicates, variants, occurrences and provenance. No original archive downloads or >100 MB downloads without approval, no archived execution or live-web fallback. Australian English, Oxford commas, ordinal human-readable dates. No manual task currently. Activation documentation-only, actual CI to reconcile in Geo13.
