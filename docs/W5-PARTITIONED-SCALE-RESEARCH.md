# 🧱 W5 Partitioned-Scale and Local Evidence Supplement Research

**Status:** research and comparative engineering assessment completed 3rd January 2027 (AEDT) under `GEO62` and the accepted Option C balanced incremental delivery path. This is a **research and planning package only**. It does not implement or execute a W5 demonstration, change W3 or any accepted schema, process real local archives or private targets, activate a storage backend, install a package or model, retrieve external material, change infrastructure or services, activate production reconstruction, or alter frozen studies. All existing `GEO59.1`, `R10/R3`, W3, `G2`, W4, infrastructure, persistence, backup and production HOLD conditions remain in force.

This document records the research evidence, comparative software and standards assessment, resource and storage assessment, proposed partitioned architecture and local evidence discovery design. The accompanying [W5 proposal](W5-PARTITIONED-SCALE-PROPOSAL.md) contains the detailed implementation proposal, failure-mode register, staged recommendation and proposed preregistered synthetic demonstration protocol. Neither document is an implementation, an acceptance result or a production architecture decision.

## 1. Purpose and Boundary

W3 established a research-only canonical evidence record contract and a bounded streaming adapter and verifier on the three-archive `Geo24-JCN` test bed. Independent review conditionally accepted that work as a research-only baseline and identified resource limitations that W3 deliberately did not solve: verifier graph processing and public disclosure generation retain collection-wide state in memory, the public graph can still carry correlation risk, and abrupt interruption and full-collection behaviour are unverified. W5 must determine how a future evidence and reconstruction system could handle much larger workloads without weakening canonical identity, provenance, privacy, fixity, independent verification or historical fidelity.

The current N100 is a **development platform**, not the eventual capacity limit. The planned dedicated drives (1 TB source/archive and 2 TB working/processing) are not installed. The full Archive Team collection is not present, has not been decoded or scanned for W5, and no full-collection or full-CDXJ benchmark is authorised. All new scale claims in this package are therefore requirements, comparisons and explicitly labelled estimates, not measurements of a new system.

No new measurement of the retained W3 baseline was run. Existing actual measurements recorded in [W2](W2-REPRODUCIBLE-TEST-BED-DEMONSTRATION.md), [W3 results](W3-RESEARCH-PROTOTYPE-RESULTS.md), [GEO59](GEO59-OFFLINE-EVIDENCE-SAFETY-CENSUS.md) and [GEO60](GEO60-STRATEGIC-REVIEW.md) are reused with their original limits. Environment identification was limited to read-only version, memory, CPU and disk observations; no source archive was opened or modified.

## 2. Evidence Baseline and W3 Resource Findings

### 2.1 Actual Measurements Reused as Evidence

These are historical local measurements on the bounded N100 test environment. They are not projections for the full collection and are not measurements of any W5 implementation, because no W5 implementation exists yet.

| Workload | Scope | Actual observed result |
| --- | --- | --- |
| N100 environment | Host and runtime identification | 4 vCPU, 15,249 MiB visible RAM (about 11,254 MiB available during the W5 check), 4,095 MiB swap, Python 3.14.4, SQLite 3.46.1, `sort` reported as uutils coreutils 0.10.0, zstd CLI 1.5.7, GNU tar 1.35, Ubuntu 26.04.1 target, `/srv/geocities` ext4 with 469 GiB total and 429 GiB available during the W5 check |
| W2 retained workspace verification | 82,071 records, 70,310 distinct payloads, 77,519 presentation files, 604,346 missing references | `verify-workspace` PASS in 41.55 s wall at 926,004 KiB peak RSS; `verify-browse` PASS in 12.84 s wall at 926,032 KiB peak RSS; manifest and summary pins unchanged |
| W3 adapter | 695,779 JSONL evidence records from 82,071 occurrences and 613,708 relationship records | 1,256,636,124 bytes (1,198.42 MiB) records JSONL; 4.837 times the 259,799,730-byte input manifest; 837.88 s wall at 55,176 KiB peak RSS; 830.4 records/s and 1.43 MiB records/s; temporary SQLite and merge chunks removed |
| W3 independent verifier | Same 695,779 records | 281.91 s wall at 46,880 KiB peak RSS; 2,468.1 records/s and 4.25 MiB records/s; SQLite temporary index removed; PASS |
| GEO59 whole-index census | 6,261,558,739-byte Arquivo.pt CDXJ, 18,338,146 records | Run 1 14m27s wall at 2,218,484 KiB peak RSS and about 13.2 GiB peak temporary SQLite; run 2 18m01s wall at 2,220,100 KiB peak RSS; byte-identical aggregate summaries; temporary database removed; 32 GiB temporary cap |
| W4 dependency-free synthetic demonstration | 168 invented cases | Core runs about 0.6 s wall, about 24 MiB peak RSS, 199,377 artefact bytes, 0 network attempts; mostly useful for reproducibility/isolation comparison rather than scale |

### 2.2 W3 Findings Carried Into W5

| W3 finding | Why it remains a scale problem | W5 research direction |
| --- | --- | --- |
| Verifier memory grows with record identities and graph relationships | SQLite reference checks are disk-backed, but graph/reversibility processing retains collections in memory; correctness may still pass at 82k entries while memory is not record-count-independent | Move all record-ID membership, edge, active-source state and cycle checks to disk-backed tables or sorted external passes with explicit bounded caches; verify memory growth on synthetic 30k and 120k record corpora before any real use |
| Public disclosure generation loads complete record collections in memory | A collection-wide list of records, mappings and IDs prevents bounded generation even when individual records are small | Build disclosure generation as a streaming partitioned pipeline: per-record positive allowlist rebuild, streamed ID registry and audit mapping, streamed public/private digests, no whole-collection list; keep public scope and private audit separation |
| Residual public graph correlation | Scoped public IDs and allowlist rules remove private-derived identifiers but do not prove that graph shape, counts or allowed semantic categories cannot correlate with known historical sites | Do not treat partitioned generation as a privacy fix for graph correlation; retain explicit disclosure review, scope rotation, aggregation options and prohibition on real private disclosure in W5 |
| Staging directories can survive a hard kill | Atomic rename protects completed outputs, but hard interruption leaves uncommitted debris and there is no recovery sweep | Design explicit generation commit markers, staged state machine, bounded quarantine/recovery and tests for kill, ENOSPC, EIO, truncated segments and corrupt checkpoints |
| Monolithic JSONL expansion is storage-heavy | 1,198.42 MiB JSONL for 82k occurrences expands at 4.837 times manifest size; a naive full-collection scaling would be large | Partition immutable canonical segments, make indexes rebuildable, compare plain versus optional compressed segments and avoid a single monolithic hand-edited manifest |
| No full-collection or power-loss proof | Existing bounded baseline, temporary SQLite measurements and synthetic tests do not establish full-collection, multi-process, concurrent-writer or physical power-loss behaviour | Keep W5 synthetic and bounded; distinguish process-kill/EIO simulation from hardware/filesystem power-loss guarantees; gate any real local or full-collection work separately |

## 3. Research Method and Sources Checked

Public research-source consultation was conducted on 2nd and 3rd January 2027 using official project documentation, standard and RFC pages, PyPI and project release pages, and maintained repository documentation. No package was installed, no external code was executed, no third-party data was copied, no private target was disclosed and no network retrieval or large scan was performed. The local environment check used only read-only version and capacity commands.

Observed source limitations:

- ISO full texts are paywalled or restricted; WARC ISO 28500:2017 status and edition were confirmed from public ISO catalogue metadata and previews, not full-text licence review. OAIS ISO 14721:2025 and W3 standards were already checked in [W3 standards research](W3-STANDARDS-RESEARCH.md); W5 reuses that public metadata and does not claim new ISO full-text review.
- Version dates and release metadata are observations on the stated dates; maintenance status can change and must be rechecked before any adoption.
- The search did not execute benchmarks or compatibility tests of DuckDB, zstd bindings, warcio, pywb, OutbackCDX, restic, Borg, OCFL tools or graph libraries. Suitability statements are research assessments anchored in published capabilities and licences.
- The N100 `sort` identity is observed as uutils coreutils 0.10.0, not GNU coreutils 9.13. The GNU manual was consulted as an upstream reference, but the local utility is a different implementation and cannot be assumed to have identical edge behaviour.

## 4. Standards and Formats Assessment

W5 builds on the standards review in [W3 standards research](W3-STANDARDS-RESEARCH.md) and adds standards relevant to partitioned evidence, fixity, incremental publication and hypothetical local WARC/CDXJ discovery. Design use is conceptual unless explicitly stated; no standard conformance or certification is claimed.

| Standard or specification | Observed version/status | W5 relevance | Decision and limits |
| --- | --- | --- | --- |
| WARC | ISO 28500:2017 edition 2, confirmed current in 2023; IIPC WARC 1.1 public specification | Future WARC local evidence discovery: record headers, block digest, WARC-Date, revisit and locator semantics | Retain as format target for an optional future read-only adapter; do not adopt a WARC runtime now or treat archive dates/digests as verified capture time or payload identity |
| CDXJ | Webrecorder CDXJ specification (latest public page) and IIPC/OpenWayback CDXJ work; CDXJ is a URL-keyed WARC index | Local evidence discovery metadata: original URL, timestamp, digest, locator and optional JSON fields | Treat as a candidate discovery input only; preserve original URL spelling separately from SURT lookup keys; index timestamps are metadata, not historical capture proof |
| OAIS | ISO 14721:2025, edition 3 (CCSDS 650.0-M-3, December 2024), replacing ISO 14721:2012; prior W3 check | Separation of immutable sources, metadata, derived views, fixity and receipts | Conceptual reference only; no OAIS conformance or certification claim |
| PREMIS | PREMIS Data Dictionary 3.0, Library of Congress maintenance activity | Object/event/agent/rights, fixity and provenance concepts for receipts and segment events | Conceptual mapping in existing W3 fields; no full PREMIS registry, XML serialisation or dependency |
| BagIt | RFC 8493, October 2018 | Package-level payload/tag manifests, checksum manifests and transferable fixity receipts | Future export/package option; W5 partitioned store is not a BagIt bag and does not add `bagit` runtime dependency |
| OCFL | OCFL 1.1.1 patch release (1.1 series, November 2024 announcement) | Versioned immutable object layout, logical paths and fixity concepts | Inspirational for append-only storage and future export; not adopted as an operational layout or `.well-known` service |
| W3C PROV-O / PROV-DM | W3C Recommendations, 30th April 2013 | Provenance entities, activities, derivations and bundles for segment and generation lineage | Existing plain JSON provenance fields remain; no RDF/OWL/JSON-LD dependency |
| Restricted JCS profile | RFC 8785 (June 2020) restricted by the project to no-float exact integers, UTF-16 key order and deterministic escaping | Canonical record identity, streaming verification and root reproducibility | Preserve the restricted W3 profile and independent producer/verifier implementations; do not claim unrestricted RFC 8785 conformance |
| RFC 3986 / RFC 3339 / RFC 9557 / Memento RFC 7089 | Published specifications; WHATWG living standards are mutable | URL spelling vs resolution layers, temporal fields, capture/version metadata | Keep original reference bytes and resolution separate; record time kind/precision/uncertainty; standards parsing does not prove historical identity |

## 5. Comparative Software Assessment

The comparison asks whether a maintained upstream component can replace custom code without harming historical fidelity, privacy, independent verification or N100 operability. None of these components is installed or adopted by this planning milestone.

| Candidate | Observed version/date and licence | Maintenance and compatibility notes | Dependency, security, portability and storage notes | N100 suitability and W5 decision |
| --- | --- | --- | --- | --- |
| SQLite via Python `sqlite3` | Upstream 3.55.0, 7th December 2026, public domain; observed N100 runtime 3.46.1 bundled with Python 3.14.4 | Very active; long-established WAL, recursive CTE, `WITHOUT ROWID`, backup API and incremental blob interfaces; local runtime is older than upstream and must be compatibility-tested against required pragmas/features rather than assumed current | No added package; single-file or temporary DB; bounded with `cache_size`, `temp_store=FILE`, explicit temp limits; `WITHOUT ROWID` can bloat secondary indexes and cannot use incremental blob API; WAL `synchronous=NORMAL` guarantees database integrity but external files still need their own fsync/commit ordering | **Selected primary engine** for disk-backed reference/edge index, temporary verification state, checkpoints and transactions; not the authoritative serialization of record bytes |
| DuckDB | 2.0.1 LTS, 20th November 2026, MIT; 2.0 LTS support announced to at least October 2027 | Active, fast analytical SQL, documented disk spilling, external sorting and temp directory controls; newer 2.0 LTS line | Additional wheel/binary dependency not installed; default `memory_limit` is 80% of RAM (about 12.8 GiB on N100) and must be explicitly lowered; compressed columnar storage is not a transparent canonical record format; COPY/Parquet/extension features require review | **Optional future benchmark or analytical accelerator only** after dependency/licence/security approval; not selected for the authoritative store or first W5.1 implementation |
| GNU coreutils `sort` / local uutils `sort` | GNU coreutils 9.13, 23rd December 2026, GPL-3.0-or-later; observed N100 `sort` is uutils coreutils 0.10.0 (local build) | Both offer external sort options such as buffer size, temp directory, batch size and compression program, but behaviour and option edge cases differ between implementations | External process adds portability, licence, locale/collation and error-handling variance; GNU `sort` buffer is a starting size and can grow for long records; not a stable library API | **Not selected as core**; Python standard-library external merge (existing W3 pattern) or SQLite temp ordering is preferred; shelling out to a different `sort` is not a portable contract |
| Python standard-library external merge and canonical JSON | Python 3.14.4 observed; project supports Python 3.12+ | Stable, well-understood `heapq`, `hashlib`, `json`, `tempfile` and controlled fan-in patterns already verified in W3; no new dependency | Explicit control of memory, record limits, fan-in, temp cleanup and canonical no-float profile; slower than compiled engines at large scale until measured | **Selected for W5.1 bounded external merge and streaming canonicalisation**, benchmarked against SQLite ordering during synthetic demonstration |
| zstd / optional segment compression | zstd CLI 1.5.7 observed, reference library dual BSD/GPLv2, RFC 8878; Python 3.14 has `compression.zstd`; `zstandard` 0.26.0, 4th December 2026, BSD-3-Clause | Active upstream; `compression.zstd` is standard library on observed Python 3.14 but is not in Python 3.12/3.13, so a Python 3.12+ baseline cannot require it; `zstandard` wheels add a dependency | Compression reduces storage but creates codec-version/CPU/temporary-space trade-offs; compressed bytes are not the canonical identity; must hash uncompressed canonical bytes and record codec/dictionary/parameters | **Optional derived cache/segment compression only**; W5.1 scenario may compare plain versus optional stdlib/CLI zstd on synthetic data only after portability handling; never hash compressed bytes as canonical identity |
| WARC/CDXJ tooling: `warcio`, `pywb`, `OutbackCDX` | `warcio` 1.8.2, 28th October 2026, Apache-2.0; `pywb` 2.12.0, 17th December 2026, GPL-3.0; OutbackCDX 1.1.1, Apache-2.0 (Java 17/RocksDB; README marks CDXJ experimental requiring index version 5) | All active, but pywb/OutbackCDX are replay/index services with server/Java/RocksDB operational and licence review implications; warcio is a focused streaming library | No installed dependency; local test bed is mostly compressed TAR, not WARC; WARC/CDXJ is relevant to future local evidence discovery metadata, not required for W5.1 synthetic records | **Defer adoption**; define a read-only WARC/CDXJ metadata adapter boundary for a separately approved local-evidence stage; prefer `warcio` if a future dependency is approved; reject adopting a running pywb/OutbackCDX service or writing a bespoke WARC parser without review |
| Graph libraries: NetworkX, rustworkx, Kuzu | NetworkX 3.7, 21st September 2026, BSD-3-Clause; rustworkx 0.18.1, 30th July 2026, Apache-2.0; Kuzu v0.11.3 MIT, repository archived 10th October 2025 | NetworkX and rustworkx are maintained graph libraries but primarily in-memory graph APIs; Kuzu is archived/unmaintained and therefore rejected for new adoption | In-memory graphs recreate the W3 memory finding; Rust extension adds build/wheel/security burden; archived graph database is not a durable maintenance bet | **Rejected for W5.1 core**; use disk-backed SQLite/streamed edge algorithms and independent verification; revisit maintained embedded graph engines only after a concrete measured need and licence/ops review |
| Content-addressed/backup tools: restic, Borg, desync, OCFL/BagIt tooling | restic 0.20.0, 19th November 2026, BSD-2-Clause; Borg 1.4.5, 19th July 2026, BSD-3-Clause; `ocfl-py` 2.1.0 MIT and `bagit` 1.9.0 CC0/Public Domain from W3 research; desync is an active casync-alternative content-defined chunk store (not selected) | Active backup tools solve chunk deduplication, encryption and repository snapshots; OCFL/BagIt solve versioned/package preservation structure; none provides the project's evidence record semantics, candidate/decision separation or independent W3/W5 verifier | Backup tools introduce key/repository operations, chunking parameters and non-canonical chunk boundaries; a per-object SHA-256 loose store plus occurrence metadata is already implemented and independently verifiable; OCFL/BagIt better suited to later export/receipt packaging than an online high-churn evidence index | **Do not replace the project's content-addressed payload store**; retain SHA-256 payload objects + occurrence provenance and rebuildable metadata indexes; keep OCFL/BagIt as optional future packaging/receipt choices with separate review |
| Transaction/checkpoint helpers | Standard-library SQLite transactions and filesystem primitives (`os.replace`, `fsync`, `fcntl`) observed; no third-party lockfile/database adopted | Avoids extra service/dependency and keeps failure semantics inspectable; SQLite is already local | Must implement explicit directory fsync, lock/ownership, staging naming and recovery policy; Python/OS primitives are not a distributed consensus system | **Selected**: local single-writer staged transaction protocol with SQLite metadata/checkpoints and explicit quarantine; no daemon/database service |

### 5.1 Comparative Conclusions

1. **Reuse SQLite and Python standard-library primitives first.** They are already local, zero-install, independently auditable in source and adequate for the synthetic scale gate. The likely bottleneck is not SQL engine speed alone but record expansion, repeated canonical verification and whole-collection memory; those must be fixed at the data-flow level.
2. **Keep DuckDB, zstd wheels, WARC/CDXJ libraries, OCFL/BagIt tooling and backup tools behind separate approval gates.** They are useful comparators or future adapters, not prerequisites for W5.1. Their licences vary (including GPL-3.0 pywb and GPL-3.0-or-later GNU sort) and must be reviewed before any bundling or runtime dependency.
3. **Do not adopt archived or in-memory-only components for scale storage.** Kuzu is archived, NetworkX/rustworkx recreate in-memory graph risk, and service/database daemons conflict with the private, low-maintenance N100 posture.
4. **No new upstream component replaces the evidence contract.** Canonical record bytes, content-derived identities, append-only corrections, positive-allowlist public disclosure and independent verification remain project-defined open contracts; storage engines are replaceable behind them.

## 6. Partitioned-Scale Architecture Comparison

### 6.1 Requirements

A scale architecture must provide:

- deterministic partition boundaries that do not depend on processing order, filesystem order, worker scheduling or memory limits;
- cross-partition reference resolution without assuming partition-local correctness implies global correctness;
- global uniqueness of record IDs and correct global append-only graph state, including cross-partition cycles, multiple active corrections and contradictory active reviews;
- streaming canonicalisation and verification with bounded record buffers and explicitly bounded caches rather than collection-wide Python collections;
- append-only incremental additions, corrections and retractions that preserve older hashed records and produce deterministic derived views;
- durable checkpoints, resumable processing, atomic publication and rejection/quarantine of incomplete outputs;
- recovery from interruption, disk-full/injected I/O failure, truncated segments and corrupt checkpoints without silently losing or overwriting committed state;
- partition-level and global fixity, with independent reproduction of roots and receipts;
- reproducible results independent of processing order and physical partitioning where the logical record set is identical;
- efficient storage and rebuildable indexes where canonical bytes remain the authority and indexes can be discarded/rebuilt without changing logical outcomes;
- a local evidence discovery interface that separates candidate discovery from historical adjudication, automatic selection or substitution.

### 6.2 Partition Boundary Options

| Option | Determinism and skew | Cross-partition and global implications | Assessment |
| --- | --- | --- | --- |
| Source archive or collection partition | Deterministic by source ID, natural provenance locality, but strongly skewed by archive size and uneven capture density | Cross-source candidates and shared payloads become cross-partition by default; global uniqueness and reference checks still required | Good for ingestion locality and cache, insufficient as the only logical record layout; use as input batch metadata rather than sole boundary |
| URL prefix or lexicographic URL range | Deterministic raw-byte or canonical-byte ranges, useful for URL lookup locality, but heavily skewed by hosts/neighbourhoods and path prefixes | Case/encoding variants and identical URLs in different collections require exact-key and variant indexes; global uniqueness still required | Useful for a derived discovery lookup index, not ideal as sole evidence-record partition because of skew and mutable boundary choices |
| Fixed logical hash buckets of stable record identity | Uniform for well-distributed content hashes, deterministic, order-independent, supports arbitrary physical grouping; simple hash-prefix mapping | Cross-partition references are normal, so global edge/ID passes are required; hot buckets still possible because keys are content-derived rather than random | **Primary evidence-record partition strategy**; fixed logical bucket count/boundary map pinned in a layout manifest; physical partition count can group buckets without changing logical identity |
| Dynamic size-balanced partitions | Balances files but boundaries depend on input order/record sizes and learned distribution; changing inputs move records between partitions | Breaks reproducibility and complicates incremental additions unless boundaries are frozen; cross-partition checks remain | **Rejected as primary** for canonical evidence store; acceptable only for local UI/cache shards regenerated from canonical records |
| Random or writer-assigned partitions | Non-deterministic across runs/workers | Impossible to reproduce layout roots or make independent recovery deterministic | Rejected |

**Selected direction:** fixed logical hash buckets over a stable content-derived key, with an immutable **layout manifest** pinning hash domain, bucket count, assignment rule and physical grouping. Logical record identity, canonical bytes and the **global record root** remain independent of partition count and layout; the **layout root** additionally pins the partition/boundary arrangement. This separates "what records exist" from "how they were physically arranged" and makes both independently reproducible.

### 6.3 Storage Representation Options

| Option | Strengths | Weaknesses and risks | W5 assessment |
| --- | --- | --- | --- |
| Monolithic canonical JSONL bundle (W3 pattern) | Simple, deterministic, already independently verified, easy recovery by hash | Single-file growth, no true incremental partition replacement, collection-wide disclosure/graph memory in current implementation, large storage expansion | Retain as small-fixture reference and regression baseline, not scale target |
| Immutable canonical segment files + rebuildable SQLite metadata/edge index | Canonical bytes remain explicit and independently hashable; segments append-only; indexes disposable/rebuildable; partition boundaries explicit; SQLite fits N100 | More files/manifests; needs global ID/edge passes, checkpoint/recovery logic and index rebuild cost; SQLite temp/index storage amplification must be measured | **Recommended W5.1 authoritative representation** |
| SQLite database as authoritative record store | Single-file transaction/query convenience, BLOB/table indexes, atomic transactions | Canonical bytes become database-encoded; independent verifier needs SQLite compatibility; large-WAL/index growth, schema migration, database corruption/locking and backup complexity; harder to export/verify without SQLite | Rejected as authoritative canonical store; SQLite is a derived index/transaction engine, not record authority |
| DuckDB/Parquet columnar authoritative store | Fast analytical scans/compression and spill | Non-canonical columnar encoding, external dependency/extension and migration burden; updates/retractions and independent canonical verification more complex | Rejected as authoritative store; optional benchmark/derived analytical view only |
| Compressed canonical segments (zstd/gzip/lzma) + rebuildable index | Reduced persistent bytes, streaming decompression possible | Compression codec/version and CPU/temp trade-offs; compressed bytes cannot define canonical record identity; Python 3.12+ portability requires fallback; corruption/truncation handling more complex | Optional derived/transport layer after plain-segment W5.1 measurement; can be evaluated as synthetic variant without changing logical roots |

### 6.4 Global Correctness and Bounded Graph Verification

Partition-local verification is necessary but not sufficient. W5 proposes a two-level verification model:

1. **Per-segment and per-partition verification:** canonical bytes, record schema/profile, content-derived IDs, per-segment counts/hashes, partition manifest consistency and local indexes. A PASS here means only local well-formedness.
2. **Global verification pass over the union of committed segments:** stream all record IDs and reference/removal edges through bounded external sort or SQLite temporary tables to detect cross-partition duplicate IDs, dangling targets, cycles, multiple active corrections, contradictory active review verdicts, duplicate definitions and global root mismatch. A failure at this level rejects the entire generation even if every partition passed locally.

A disk-backed active-source algorithm can avoid in-memory adjacency maps:

- build a temporary global edge table keyed by `(source_record_id, target_record_id, relation_kind)` using external sort or SQLite inserts with bounded cache;
- compute per-target total incoming removal-source count and per-node existence from streamed record IDs;
- process nodes from those with zero unresolved incoming removal sources using a disk queue/worklist, propagating active/inactive state while decrementing unresolved targets; detect cycles by leftover nodes, reject multiple active incoming removals, and derive active/superseded/retracted counts;
- stream active record IDs back against a sorted record stream to classify families/statuses and compute global roots without keeping every record in Python memory.

The exact SQL/algorithm and proof obligations must be exercised by the synthetic demonstration; this research compares the approach and does not claim implementation. Complexity is linear in records plus edges with disk-backed sorting/indexing, bounded memory by configured cache and chunk sizes, and explicit temporary-space budgets.

### 6.5 Incremental Updates, Publication and Recovery

Immutable segments are added in generations. A generation is a manifest listing committed segments and their partition/bucket assignment; old segments and old generation manifests remain unchanged. Derived SQLite indexes and aggregate views are rebuildable from committed segments and are never the authority. Processing order, worker partition count and retries must not change canonical record bytes, sorted global record root or global edge root. The physical layout root may change when layout changes and is reported separately.

Proposed durable state machine:

- **Preflight:** verify read-only inputs/pins, free-space/scratch bounds, output is new and not inside source/readonly roots, no symlink or path-alias escape; acquire exclusive ownership lock.
- **Stage:** write canonical segment files into a same-filesystem staging directory with bounded buffers and per-segment hashes; write temporary segment metadata and checkpoints; fsync file data before declaring a segment staged; updates are idempotent for the same input identity.
- **Verify staged generation:** re-read staged segments, verify canonical bytes/hashes/counts, run global ID/edge/graph checks, rebuild/update indexes, compute global and layout roots; never publish on partial verification.
- **Commit:** write generation manifest to a temp file, fsync, atomically replace/link to a new immutable generation path or atomic directory rename, fsync affected directories, then release lock. Readers only accept generation manifests whose commit marker and all referenced segment hashes verify.
- **Failure/recovery:** on failure keep previous committed generation usable; any partial staging remains uncommitted and is quarantined or cleaned only under explicit recovery rules; validate stale lock ownership; detect and report corrupt checkpoints, truncated segments and ENOSPC debris. Process-kill and injected EIO/ENOSPC tests are not proof of physical power-loss ordering; filesystem-specific durability must be separately tested before real use.
- **Index rebuild:** if derived SQLite index is missing/corrupt/from unsupported version, rebuild from canonical segments and prove rebuilt query results/roots; never repair a segment from an index.

### 6.6 Public Disclosure at Scale

Public disclosure should remain a separate derived output, not a mode of storage. Proposed approach:

- stream private records by partition, apply the existing positive allowlist and fixed public vocabularies per record, derive public IDs from a fresh public scope and ordinal only, and write public records in deterministic sorted order;
- stream the public ID registry, public record count/root and disclosure receipt without loading complete source collections; keep source-to-public audit mapping in a private-only streamed file outside the public directory;
- verify with an independent public verifier from public bytes alone, plus separate private audit verification; retain all W3 1.1 privacy rules and reject old 1.0 projection formats;
- accept that scaling privacy generation does not eliminate residual graph/semantic correlation; W5 prohibits real private disclosure and requires explicit disclosure review, scope freshness, possible aggregation/mixing review and no public private graph publication. Partitioning must not silently introduce private-derived IDs, source roots, locators or private counts.

## 7. Local Evidence Supplement Architecture

### 7.1 Purpose and Separation of Layers

The local evidence supplement is a future bounded discovery facility over **already locally preserved research collections**. It does not fetch external material, adjudicate historical identity, select a version or substitute resources. Candidate discovery is a separate layer from evidence adjudication and reconstruction policy:

1. **Immutable local sources:** original compressed archives, any local WARC/CDXJ metadata, existing content-addressed payload objects and occurrence manifests remain read-only authorities; no new acquisition happens in W5.
2. **Read-only format adapters:** stream metadata without executing archived code or rewriting originals; TAR/ZIP/WARC/CDXJ adapters report source identity, occurrence locator, raw path/URL bytes, digest metadata and explicit limitations.
3. **Rebuildable local evidence discovery index:** a private SQLite/derived index mapping exact original URL/path spelling, occurrence identity, payload identity, provenance, temporal claims and candidate relations. It is not authoritative over raw bytes and can be rebuilt from adapters.
4. **Evidence records and decisions:** W3/W5 evidence records retain observations, relationships, conflicts, uncertainty and future authorised decisions separately. No automatic winner selection, alias equivalence or capture-time assertion emerges from a discovery hit.
5. **Reconstruction presentation:** only separately authorised policy may later consume evidence; W5 does not integrate discovery into browsing or substitution.

### 7.2 Candidate Evidence Model

| Field or concept | Required preservation | Explicit non-claim |
| --- | --- | --- |
| Exact original URL or path spelling | Raw bytes and original encoding/case/query/fragment preserved; lossless hex or UTF-8 with raw-byte fallback; separate exact key and derived lookup keys | Casefold, percent-decoding, SURT or standards resolution is a derived lookup aid, not historical alias proof |
| Occurrence identity | Source collection/archive pin, member ordinal, source locator and raw path; repeated occurrences retained separately even with identical payload bytes | Occurrence equality is not URL/host identity or capture-time identity |
| Payload identity | SHA-256 of raw payload bytes where available; archive digest (for example CDXJ/WARC SHA-1/Base32) recorded as provenance metadata, not conflated with modern SHA-256 | Byte equality across URLs or collections does not prove intended resource identity |
| Archive and collection provenance | Source archive/collection identifier, format, locator, adapter/rule version and immutable source pin | A candidate hit is not a recovered or historically verified resource |
| Capture-time uncertainty | Separate fields for archive member mtime, CDXJ/index timestamp, authored claim, inferred period and unknown; precision/timezone/source recorded; no default conversion to capture time | Index or member timestamps do not establish capture time or temporal coherence |
| Duplicates and conflicts | Group by payload digest and by original-URL/variant lookup; preserve all distinct payload candidates and multiplicities; conflict group is candidate evidence only | Do not collapse conflicting payloads, choose nearest date or hide duplicates |
| Source-affine relationships | Record same-source candidate basis, policy/rule identity and provenance as a conservative relation only | Source-affine resolution is not historical alias or capture proof |
| Cross-collection candidates | Return candidates across local collections with collection provenance, match basis and uncertainty; never silently merge collections or assume independent copies | Cross-collection hit is not independent verification or population completeness |
| Unresolved/insufficient outcomes | Explicit `no-evidence-in-bounded-index`, `ambiguous`, `conflicting`, `unsupported-format`, `temporal-uncertain` and `refused` outcomes with reason codes | Absence in a local index is bounded index absence, never historical global absence |

### 7.3 Local Discovery Queries and WARC/CDXJ Compatibility

Proposed query contracts (future implementation target, not implemented now):

- exact original spelling lookup with optional clearly labelled derived variants; results always include match basis and raw spelling;
- occurrence/payload lookup showing all local occurrences and distinct payload digests for a candidate key, plus conflicts and temporal metadata categories;
- bounded source/index coverage query reporting what local collections are indexed, adapter versions, scan completeness and known exclusions, so an empty result can be labelled bounded absence rather than global absence;
- explicit candidate record output containing original reference, derived lookup key/rule, provenance, uncertainty and status, separate from any W3 decision/review record.

WARC/CDXJ support should be a separate metadata adapter boundary:

- parse strictly, stream records with record/line/size limits, reject duplicate keys and malformed timestamps, preserve unknown fields only in a controlled extension map if needed, never execute payloads or follow live links;
- retain CDXJ exact URL field separately from its SURT/URL lookup key; treat WARC-Date/CDXJ timestamps as archive metadata with kind/precision; treat revisit records as inferred relationships unless linkage is independently verified; retain locator/offset/SHA-1/Base32 digest as provenance, not verified content identity unless payload bytes are actually hashed where authorised;
- compare maintained `warcio`/pywb/OutbackCDX capabilities before any future parser decision; no package is installed now; local test-bed sources are mostly TAR/BZIP2/XZ/ZIP, so the first local metadata adapter in any future approved stage should target existing local formats and only then optional WARC/CDXJ fixtures.

### 7.4 Privacy and Operational Constraints for Local Discovery

- The index is private-derived and stays outside Git; public output may report only aggregate synthetic counts and limitations. Exact URLs, target lists, digests and locators must not be published.
- Any future public disclosure must use the W3 1.1 positive-allowlist/scoped-ID/audit pattern, not a sanitised copy of the raw discovery index; residual graph correlation still requires review.
- No live network lookup, external index query, retrieval, source mutation, source code execution or substitution is part of W5. Any local archive metadata processing beyond synthetic fixtures requires separate owner approval and a bounded preflight.
- Query results must remain candidate discovery, with explicit unresolved/insufficient statuses; no automatic resource selection or reconstruction policy is authorised.

## 8. Resource and Storage Assessment

### 8.1 Actual Versus Estimated Distinction

Actual measurements in Section 2.1 are observed on bounded local data. All full-collection and W5 future costs in this section are estimates or budgets derived from those observations, not measured results.

### 8.2 Scale Estimates From Existing Measurements

The W3 retained baseline produced 1,198.42 MiB of canonical JSONL for 82,071 occurrences and 604,346 missing references (695,779 records total). The average is approximately 1,806 bytes per record. Scaling linearly by record count is only an illustrative estimate because full-collection reference rates, record sizes, source formats and duplication differ and are unknown.

| Scenario | Records/scale assumption | Estimated plain canonical JSONL | Estimated time at W3 adapter rate | Interpretation |
| --- | --- | ---: | ---: | --- |
| W5 synthetic small corpus (proposed) | 30,000 synthetic records at similar average size | about 54.2 MB (~51.7 MiB) | tens of seconds to low minutes depending on index/sort passes | Fits comfortably in current N100 free space; suitable for memory baseline |
| W5 synthetic large corpus (proposed) | 120,000 synthetic records at similar average size | about 216.7 MB (~206.7 MiB) | several minutes per full build/verify pass | Fourfold record increase over small corpus tests memory boundedness and partition effects without approaching collection scale |
| Full main collection naive linear illustration | Roughly 38.3 million reported items vs 82,071 occurrences, about 467x | Roughly 325 million records and about 546 GiB (~586 GB) JSONL if reference rate and record size were similar | About 109 hours for the W3 adapter rate alone (837.88 s x 467) before additional verification/indexing passes | Clearly a naive estimate, not a claim about actual record count; shows monolithic JSONL amplification is unsuitable and full-collection needs compact/partitioned/optional compressed representation plus on-demand views |

These estimates are deliberately conservative and labelled. The real full-collection record distribution is unknown, and an evidence design that emits one record per reference at monolithic size could be operationally impractical even on planned drives.

### 8.3 Storage Budget Context

From [scope assessment](SCOPE-ASSESSMENT.md), the future 1 TB source drive has roughly 0.82 to 0.86 TiB usable after ext4 overhead, and the 2 TB working drive roughly 1.64 to 1.73 TiB; the compressed main torrent is 641.40 GiB and supplements 16.32 GiB, while raw expansion including allocation overhead may consume roughly 0.93 to 1.04 TiB on the working drive, leaving roughly 0.6 to 0.8 TiB for indexes, temporary work and derived output. That future drive is not installed. The present `/srv/geocities` has about 429 GiB available, enough for bounded synthetic work and small research fixtures but not a full-collection raw expansion plus duplicate evidence JSONL.

W5 therefore recommends:

- immutable canonical segments with rebuildable metadata indexes rather than storing duplicate presentation trees or a second full JSONL copy;
- partition-local files of bounded size instead of millions of per-record files, to control inode/directory overhead;
- explicit per-run temporary-space caps and cleanup/quarantine rules before real-scale runs;
- optional derived compressed segments only after a synthetic storage/CPU measurement and with uncompressed bytes defining identity;
- treating the 1 TB/2 TB drives as future capacity requiring separate installation and approval, not as available W5 storage.

### 8.4 Proposed Synthetic Demonstration Budgets

The detailed protocol in the [W5 proposal](W5-PARTITIONED-SCALE-PROPOSAL.md) proposes the following bounded targets, to be frozen before any W5 implementation demonstration:

| Resource | Proposed budget for W5.1 synthetic demonstration | Rationale |
| --- | --- | --- |
| Corpus sizes | 30,000 and 120,000 invented records, including varied record sizes up to a bounded maximum | Fourfold increase exposes record-count-dependent memory without approaching real-collection scale |
| Partition layouts | 1, 4, 16 and 64 logical partitions; uniform, 80/20 skew, 90% hotspot/empty and mixed cross-reference distributions | Exercises boundary determinism, skew, empty/singleton partitions and cross-partition dependencies |
| Peak RSS | <= 256 MiB per core run; increase from 30k to 120k same layout <= 1.25x or <= 32 MiB, whichever is larger | Strict bounded-memory target, far below N100 15 GiB and existing ~0.9 GiB pilot operations; tests growth rather than just small absolute value |
| Wall time | <= 300 s per 30k configuration and <= 600 s per 120k configuration on N100; test suite measured and reported separately | Configurations are bounded and run serially; not a full-collection performance claim |
| Persistent artefacts | <= 2.5x canonical input bytes for segments, manifests, receipts and rebuilt index | Forces explicit storage accounting; plain segments plus index should fit comfortably before compression is considered |
| Peak temporary scratch | <= 2.0x canonical input bytes, separate from committed output; total peak allocated <= 4.0x input | Reflects external-sort/SQLite temporary amplification; scratch removed/quarantined per protocol |
| Network attempts | 0 | Same offline preservation posture as W3/W4 |
| Core versus tests | Core demonstration runtime and test-suite runtime reported separately | Avoids conflating correctness tests with scale measurements |
| Output limits | New output directory outside read-only source/worktree; explicit free-space/inode preflight; no symlink/path escape | File-system safety and reproducibility requirement |

These are proposed budgets, not achieved results. If an implementation cannot meet a budget, the protocol fails or returns to review; it must not tune thresholds after viewing results.

## 9. Local Resource Safety and Failure-Mode Themes

Detailed risks are in the proposal register. Key N100 constraints and controls:

- **Single heavy process, low concurrency:** 4 vCPU and 15 GiB RAM are adequate for bounded synthetic work; avoid parallel workers multiplying SQLite/sort memory or thermal load. Default to one orchestration process and bounded SQLite cache (for example 16 to 64 MiB), explicit temp directory, `PRAGMA temp_store=FILE`, `PRAGMA synchronous=FULL` or measured WAL policy, no unbounded reads.
- **Disc space and inodes:** preflight available bytes/inodes and per-run quota; fail closed on ENOSPC; leave previous generation; bound open files/fan-in and output segment counts; use one file per logical segment/partition, not one file per record.
- **Thermal/IO behavior:** expected bounded runs are seconds to minutes, not continuous full-collection scans; serial execution and explicit wall caps reduce heat and avoid concurrent heavy scans; no claim about sustained throughput until measured.
- **Crash and corruption:** process kill and EIO/ENOSPC injection are testable without privilege; actual power loss, filesystem journaling, LUKS behaviour and hardware faults require separate controlled tests and cannot be inferred from Python tests.
- **Independent recovery:** canonical segment bytes and manifests are sufficient to rebuild indexes and verify roots; operational recovery uses verified read-only copies of segments/manifests, not a single mutable database; backup of new receipts and segments must be handled separately in future real use.

## 10. Research Findings and Open Questions

### 10.1 Findings

1. W3's bounded adapter already demonstrated disk-backed SQLite indexing and bounded external merge at low RSS, but its verifier and disclosure paths still hold collection-wide state; scale work belongs in new W5 modules and protocols, not in reopening accepted W3 implementation.
2. A monolithic JSONL bundle is an excellent canonical reference format but a poor full-collection storage/processing target: 4.837x manifest expansion and linear single-file/disclosure growth make partitioning, rebuildable indexes and optional derived compression necessary.
3. SQLite is the best default maintained local engine for W5.1 because it is already present, zero-install, public domain and supports disk-backed transactional state; DuckDB is an optional benchmark, not a first dependency, and archived/in-memory graph engines are unsuitable.
4. Deterministic fixed hash buckets plus separate global record root and layout root provide order-independent reproducibility while allowing physical partition changes; global verification must explicitly re-check duplicate IDs, cross-partition references, cycles and conflicting active sources rather than trusting partition-local PASS.
5. Durability claims must be scoped: staged writes, fsync/atomic rename and manifest commit can be tested under injected faults, but physical power-loss and cross-filesystem semantics remain unverified until separately tested.
6. Local evidence discovery is best treated as a private, rebuildable candidate index with exact raw URL/path preservation, separate derived matching keys, explicit provenance/temporal uncertainty and unresolved outcomes, never as adjudication or substitution.
7. WARC/CDXJ standards and maintained tools are relevant future adapters, but local test bed is mainly TAR and no WARC/CDXJ dependency is justified for W5.1 synthetic work.

### 10.2 Open Questions Requiring Implementation Evidence or Owner Decision

1. Should the first W5 implementation be strictly standard-library Python plus SQLite, with DuckDB/compression/WARC libraries deferred to optional later benchmarks? This proposal recommends yes.
2. What fixed logical bucket count and segment size limits should be frozen for W5.1, and should physical partition count be independent from logical buckets? Proposal recommends fixed logical hash buckets plus explicit layout manifest and synthetic multi-layout verification.
3. What checkpoint/recovery policy should apply to hard-killed staging directories on the N100: quarantine for explicit inspection, bounded automatic cleanup of verified uncommitted temporary files, or both? Recommendation: quarantine uncommitted staging, no automatic deletion of unknown source/evidence, bounded cleanup only for explicitly owned staging with validated markers after review.
4. Should optional compression be evaluated in W5.1 synthetic demonstration or deferred until after plain-segment storage results? Proposal includes only synthetic storage comparison, no production codec decision.
5. What local collection metadata may be inspected in a future W5.2 preflight, under what owner approval, privacy separation and output location? None is authorised now.
6. How should future public disclosure aggregate or suppress graph structure to reduce residual correlation while preserving useful evidence? Requires privacy review beyond W5.1 streaming mechanics.

## 11. Limitations

- No W5 implementation, synthetic demonstration or real local metadata scan has been executed; all new architecture, budgets and acceptance criteria are proposals.
- No benchmark of DuckDB, zstd bindings, warcio, pywb, OutbackCDX, restic, Borg, OCFL/BagIt tools or graph libraries was run; research uses public documentation and metadata observations.
- Actual measurements are from bounded test-bed and prior GEO59, W2, W3 and W4 workloads, not full collection; linear scaling estimates are illustrative and may materially differ.
- No full ISO text/licence review beyond public metadata and previews; no legal advice; no package or model adoption.
- Procedural filesystem/recovery tests cannot prove physical power-loss durability or OS-level isolation.
- No real private disclosure, frozen R10/R3 access, GEO59.1 retrieval, production activation, automatic substitution, infrastructure change or W5.1 code is authorised by this research.
