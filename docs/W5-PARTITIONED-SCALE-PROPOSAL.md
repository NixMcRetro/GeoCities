# 🧭 W5 Partitioned-Scale and Local Evidence Supplement Proposal

**Status:** detailed implementation proposal and proposed preregistered synthetic demonstration protocol (3rd January 2027 AEDT) under `GEO62`. **No W5 implementation or demonstration has been executed.** No W3 implementation, schema or fixture is changed or reopened; W3 remains conditionally accepted research-only and unactivated. No package or model is installed, no new source/archive scan or retained-baseline rerun is performed, no real private evidence or frozen `R10/R3` target is accessed, and all existing `GEO59.1`, `R10/R3`, W3, W4 `G2`, infrastructure, preservation, production and substitution HOLD conditions remain in force.

The research basis, comparative software and standards assessment, resource and storage assessment, and local evidence discovery architecture are in [W5 research](W5-PARTITIONED-SCALE-RESEARCH.md). This proposal turns that research into a reviewable architecture direction, risk/failure-mode register, staged implementation recommendation and proposed synthetic demonstration protocol with measurable acceptance criteria. The protocol is proposed here for independent review and must be frozen with exact generator/seed/identity pins before any future implementation runs.

## 1. Executive Recommendation

Adopt a **hybrid immutable-segment and rebuildable-index** direction for a future W5 partitioned evidence store:

1. **Authoritative data:** immutable canonical JSONL segment files partitioned by deterministic fixed logical hash buckets, with explicit segment/partition/generation manifests and SHA-256 fixity. Canonical record bytes and content-derived identities remain the authority.
2. **Derived data:** a rebuildable SQLite metadata/reference/edge index and temporary verification tables with bounded caches and explicit temporary-space limits. Indexes and caches are disposable; they never define canonical identity or repair record bytes.
3. **Global verification:** two-level verification that treats partition-local PASS as necessary but insufficient, followed by a disk-backed global pass for duplicate IDs, dangling cross-partition references, cycles, multiple active corrections, contradictory active verdicts and global root equality.
4. **Incremental append-only generations:** new segments add records, corrections and retractions without rewriting earlier segments; a committed generation manifest pins the segment set and roots; old generations remain verifiable; derived indexes rebuild deterministically from committed segments.
5. **Durable bounded-memory operation on the N100:** single writer, bounded SQLite cache, bounded external merge fan-in, explicit scratch caps, staging on the same filesystem, fsync and atomic generation publication, quarantine of uncommitted debris, and no claim of physical power-loss durability until separately tested.
6. **Local evidence discovery remains a separate future candidate index:** exact raw URL/path preservation, separate derived lookup keys, provenance/capture-uncertainty fields, duplicate/conflict groups, cross-collection candidates and explicit unresolved/insufficient outcomes; candidate discovery is never historical adjudication, automatic selection or substitution.
7. **Standard-library Python plus local SQLite for W5.1:** DuckDB, zstd wheels, WARC/CDXJ libraries, OCFL/BagIt tooling, backup tools and graph libraries remain behind separate dependency/licence/benchmark approval gates.

The recommended next bounded implementation milestone is **W5.1**, a dependency-free synthetic partitioned-scale and streaming-disclosure demonstration with an independent verifier. It must not touch real archives, frozen studies, production reconstruction, browsing, services or infrastructure. W5.2 local metadata discovery preflight requires a separate owner decision after W5.1 review.

## 2. Proposed Partitioned Evidence Architecture

### 2.1 Logical Model and Determinism

Proposed logical concepts for the W5.1 research implementation (not a production schema activation):

| Concept | Proposed rule |
| --- | --- |
| Canonical record | Use the restricted no-float canonical JSON profile and content-derived record identity established by W3 1.1; W5 adds storage/envelope metadata in separate manifests/records, not by changing accepted W3 1.1 record semantics |
| Partition key | Stable content-derived key, for example record ID for record segments and explicit keys for derived edge/index rows; input order, worker assignment, CPU count and physical partition count do not determine record placement in the logical hash space |
| Logical bucket mapping | Deterministic hash prefix/modulo mapping over a pinned versioned hash domain and pinned bucket count; exact formula and boundary map are written in the layout manifest before data is generated |
| Physical segment | One or more immutable canonical JSONL files containing complete records assigned to a logical bucket; segment files have bounded size/count, sorted or canonical deterministic order, SHA-256 and byte count pins |
| Segment manifest | Pins segment ID, format/version, record count, canonical record root, file hash/bytes, bucket coverage, codec (if any) and producer/verifier rule identity |
| Partition manifest | Pins the bucket/boundary mapping, segment list per partition, partition root, counts, sizes and generation membership |
| Global generation manifest | Pins immutable predecessor generation ID (optional), complete segment set, global record count/root, global edge/reference root, layout root, canonicalisation/schema identifiers, input pins and commit state |
| Logical global record root | Deterministic root over sorted `(record_id, canonical_record_sha256)` pairs (or a frozen equivalent canonical representation) independent of partition count, segment grouping, compression and processing order |
| Layout root | Deterministic root over sorted partition/segment manifest entries and boundary mapping; changes if physical/logical layout changes even when the record set is identical |
| Global edge/reference root | Deterministic root over sorted edge/reference observations extracted from all records, independent of insertion/scheduling order |
| Derived SQLite index | Rebuildable mapping of record IDs, occurrence/reference targets, edge adjacency, generation membership and work queue; never the canonical byte authority; schema version and rebuild receipt recorded |

The exact canonical envelope and root formulas must be pinned with golden vectors before implementation evaluation. A processing-order permutation, segment reordering or change of partition count for the same logical record set and bucket rule must leave the logical global record root and edge root unchanged; the layout root must change only when layout inputs change, and must reproduce exactly when the same logical layout is rerun.

### 2.2 Bounded Algorithm Strategy

- **Input and canonicalisation:** stream records one at a time with strict UTF-8, duplicate-key rejection, no floats, record byte/item limits and immediate canonical validation; hash canonical bytes while writing bounded chunks. Never call whole-collection `json.load`, build a record-ID dictionary or hold all URLs/references in memory.
- **External sort/merge:** reuse bounded-chunk multi-pass merge with a pinned fan-in limit and explicit temp cap, or SQLite temporary tables with `PRAGMA temp_store=FILE` and bounded cache. Temp files must be owned, identified by attempt ID and removed/quarantined according to the recovery policy.
- **Reference and edge resolution:** stream all records once to emit compact sorted edge tuples, then external-merge target record IDs against edge targets to detect dangling references; shard or SQLite-index edges with bounded cache for graph state. Do not load the full adjacency list into Python objects.
- **Active-source graph:** build total incoming removal counts from sorted edge streams, then process a disk-backed zero-unresolved-incoming queue as described in [W5 research Section 6.4](W5-PARTITIONED-SCALE-RESEARCH.md). Detect leftover cycles, reject multiple active removal sources, preserve active/retired state for all records and produce deterministic counts; verify order-independence by shuffled input and segment regrouping controls.
- **Streaming disclosure:** iterate committed segments in deterministic order, rebuild each public record from the positive allowlist, assign public IDs from scope+ordinal, stream public records and registry/audit mappings to separate public and private outputs, then verify public bytes and disclosure receipt independently. Never load complete source/public record collections.
- **Index rebuild:** delete/rebuild derived SQLite index from committed segments in a fresh temp path, verify query results and count/root invariants, then atomically mark index generation; a corrupt/missing index never causes record rejection or repair.

### 2.3 Generation, Checkpoint and Publication Protocol

Proposed state machine for each write attempt:

1. **Preflight:** validate read-only source pins and no symlink/inside-source output; require new/exclusive output or owned generation path; check free bytes/inodes and explicit scratch quota; acquire non-blocking exclusive lock with owner/attempt metadata; detect live/stale lock.
2. **Staging:** create unique staging directory on same filesystem as final destination; write canonical segment temps with bounded buffers; record checkpoint state (input identity, generation, completed temp segments, hashes) in a small SQLite or canonical checkpoint journal; fsync segment data.
3. **Local validation:** verify every staged segment canonical bytes/hash/count/order; verify partition/segment manifest candidate bytes; reject partial/truncated/duplicate/noncanonical input immediately.
4. **Global validation and derived index:** run global duplicate-ID/dangling/cycle/active-source/contradiction checks and roots; rebuild/update derived SQLite index from staged committed records in temp database; verify index query invariants; never publish if any stage fails.
5. **Atomic commit:** write new generation manifest to temp, fsync, rename into immutable generation path or atomic commit marker on same filesystem, fsync directory, update current-generation pointer atomically if used, release lock. Readers accept only fully hashed committed manifests; uncommitted staging remains invisible.
6. **Recovery:** on restart inspect owned lock/staging/checkpoints and commit markers; previous committed generation stays valid; incomplete uncommitted staging is quarantined under a clearly labelled recovery record (no automatic deletion of unknown/source/evidence data); reusable temp only after verified identity match; corrupt checkpoint/manifest/segment fails closed; explicit bounded cleanup of owned temp after approval/policy.

The W5.1 synthetic demonstration must test injection at each declared transition (before/after temp write, fsync, rename, manifest write, index commit) with process termination and simulated `ENOSPC`/`EIO`; it must clearly distinguish process/fault simulation from physical power-loss guarantees.

### 2.4 Public Disclosure and Privacy Invariants

- Keep W3 1.1 positive-allowlist reconstruction, fresh public scopes, public ID derivation from scope+ordinal only, fixed public provenance/policy/reviewer vocabulary, public disclosure receipt and private-only audit mapping. Reject deprecated 1.0 projection.
- Stream public generation per record without retaining complete record collections; scan all public outputs for synthetic private markers, private IDs/source roots, forbidden fields and old projection markers; keep private audit mapping outside public output and Git.
- Partitioning is not a privacy proof: public graph topology, counts and semantic categories may still correlate. W5 prohibits real private disclosure and requires separate review before any real-data disclosure, with scope freshness and possible graph/aggregate minimization as future work.

## 3. Local Evidence Supplement Proposal

The full candidate discovery architecture is in [W5 research Section 7](W5-PARTITIONED-SCALE-RESEARCH.md). Implementation recommendation:

- Build local evidence discovery only as a **private, rebuildable candidate index** over already locally preserved sources, with explicit source/format adapter boundaries and no retrieval or automatic substitution.
- Preserve exact original URL/path spelling and raw bytes separately from derived lookup keys (casefold/SURT/percent-normalised variants), record provenance and archive/member/non-payload metadata without treating index timestamps or member mtimes as capture truth, retain duplicate/conflicting payload groups and source-affine relationships, and return explicit unresolved/insufficient outcomes.
- Treat WARC/CDXJ as candidate metadata formats only: preserve original URL field versus SURT key, archive digest/locator/timestamp metadata and revisit uncertainty; do not adopt pywb/OutbackCDX services or add WARC libraries in W5.1.
- No real collection metadata scan or private output is authorised in W5.1. A future W5.2 preflight over local sources requires separate owner approval, bounded read-only adapter scope, private output outside Git and public-safe aggregate review; it must not access frozen R10/R3 targets or retrieve external material.

## 4. Risk and Failure-Mode Register

Severity reflects potential preservation, privacy, correctness or resource impact; likelihood is planning judgement for a future W5 implementation. Every stop condition is fail-closed.

| ID | Risk / failure mode | Severity / likelihood | Prevention and detection controls | Stop condition / residual risk |
| --- | --- | --- | --- | --- |
| W5-R1 | Global memory still grows with records, edges or disclosure mapping | High / High | Streaming records, bounded SQLite cache, external merge fan-in, explicit chunk/cache limits, RSS and 30k-to-120k scaling measurement in synthetic protocol | Any RSS above hard budget or record-count-dependent memory growth stops demonstration; larger true full-collection memory remains unproven |
| W5-R2 | Partition-local PASS falsely accepted as global correctness | Critical / Medium | Explicit two-level verification; global duplicate/dangling/cycle/conflict/root pass; negative control where every partition is locally valid but global state invalid must reject | Any false acceptance of a local-only invalid generation stops and fails acceptance |
| W5-R3 | Duplicate record IDs across partitions or duplicate input replay | High / Medium | Global sorted ID pass, unique constraint in temp index, duplicate-ID negative corpus, idempotent replay identity for same segment/input | Any duplicate accepted silently or replay creating duplicate logical records stops; no overwrite |
| W5-R4 | Dangling cross-partition reference, cycle or multiple active corrections/contradictory reviews | Critical / Medium | Disk-backed global edge table/queue; exhausted-cycle leftover rejection; active-source propagation; contradictory active review checks; cross-partition negative controls | Any invalid graph accepted or valid chain misclassified blocks acceptance |
| W5-R5 | Partition skew, hot bucket, too many files/inodes or file-descriptor exhaustion | High / Medium | Fixed logical buckets, bounded physical grouping, explicit segment count/inode/file-descriptor caps, skew and empty/singleton partition scenarios | Exceeding inode/fd/segment budget or failing skew tests stops run; no dynamic rebalancing of canonical layout |
| W5-R6 | Temporary-storage amplification or disk-full failure | High / Medium | Preflight free bytes/inodes, per-run scratch cap, explicit temp dir, cleanup/quarantine; injected ENOSPC every write phase | Any partial/committed output after ENOSPC or scratch cap breach stops; source files must remain untouched |
| W5-R7 | Hard interruption leaves partial output or stale lock mistaken for committed state | Critical / Medium | Immutable generation markers, same-filesystem atomic rename/fsync, exclusive ownership lock with stale detection, staged state machine, kill tests before/after transitions | Any uncommitted generation visible as accepted or unrecoverable previous generation stops; power-loss guarantee not claimed |
| W5-R8 | Corrupt checkpoint, truncated segment, tampered manifest or stale/corrupt index silently repaired | Critical / Medium | Independent manifest/segment hashes, strict canonical parsers, fail-closed recovery, index rebuild from canonical bytes, tamper/truncation/corrupt-checkpoint corpus | Any silent repair, partial acceptance or index-over-segment authority fails; quarantine retained |
| W5-R9 | Nondeterministic ordering, partition count or compression changes logical root | High / Medium | Content-derived IDs, deterministic sort keys, canonical no-float bytes, separate logical and layout roots, shuffled/regrouped input controls, two independent runs | Any logical root difference for same record set stops acceptance; layout root documented if layout differs |
| W5-R10 | Accidentally changing accepted W3 schema/semantics or creating incompatible record identity | High / Medium | W5 modules separate; W3 1.1 assets preserved and not reopened; W5 envelope/version pins; compatibility/golden checks against W3 semantics | Any unapproved W3 change/schema activation or silent record identity drift fails review |
| W5-R11 | Privacy leakage in partitioned disclosure or streaming audit mapping | Critical / Medium | Positive allowlist per record stream; fresh scope; public ID/ordinal derivation; markers/private IDs/roots/old projection scans; private audit outside public output; independent verifier checks | Any marker/private field leakage or whole-collection disclosure load stops; graph correlation residual remains and prohibits real private disclosure |
| W5-R12 | Public graph correlation remains despite explicit disclosure controls | High / High | Scope rotation, review, limited allowed categories, possible future aggregation/graph minimization; no real private disclosure in W5 | Residual risk not solved by partitioning; real disclosure remains HOLD pending separate review |
| W5-R13 | Synthetic/public demo accidentally uses real URLs, private evidence or frozen R10/R3 targets | Critical / Low | Synthetic generator-only fixtures, invented `.test` values, no source archive paths, content scan, audit/access boundary checks, no private paths in public output | Any real/private evidence or frozen-study access stops immediately and is quarantined/reviewed |
| W5-R14 | Local discovery candidate treated as historical adjudication or automatic substitution | Critical / Medium | Separate candidate/evidence/decision layers; explicit candidate basis/uncertainty outcomes; no reconstruction integration in W5; docs and tests enforce no winner selection | Any script coupling candidate index to substitution/browsing policy fails scope review |
| W5-R15 | URL/capture-time overclaim in local discovery (casefold/SURT/mtime/index time as identity/truth) | High / Medium | Preserve original bytes and separate derived keys; explicit time kinds/precision/unknown; capture-time fields cannot be inferred from mtime/index timestamp; variable-case synthetic controls | Any collapse of original references or mtime-as-capture proof blocks acceptance |
| W5-R16 | Maintained tool/extension dependency, licence or security regression | Medium / Medium | No install in W5; explicit candidate/licence table; standard-library core; optional tools require separate approval, pinning and security licence review | Any unapproved install/bundling or GPL/AGPL/unknown-licence conflict stops; no dependency hidden in code |
| W5-R17 | Compression/codec change alters canonical bytes or portability | Medium / Medium | Hash uncompressed canonical bytes; codec recorded outside identity; optional compression only with cross-Python fallback; do not compare compressed bytes in deterministic roots | Any compressed-byte-derived identity or Python-version-dependent root fails; keep plain canonical baseline |
| W5-R18 | N100 thermal/IO/CPU or concurrent heavy work degrades host | Medium / Medium | Serial bounded synthetic runs, wall caps, single writer, moderate cache; no real full scan; user-approved maintenance window for later real work | Exceeding wall/resource caps or concurrent heavy load stops; no full-collection feasibility claim |
| W5-R19 | Filesystem path/symlink/race escape or source modification in staging/commit | High / Low | Explicit path resolution, symlink/parent-alias rejection, same-filesystem staging, ownership locks, source-read-only preflight, post-run source pin comparison | Any source change, path escape or symlink following fails; ordinary checks are not OS sandboxing |
| W5-R20 | Over-generalising synthetic success to full collection/production or hiding failed budgets | High / Medium | Synthetic-only reporting, explicit estimates versus measurements, two-run receipts, negative controls, stop conditions, independent review/owner gate | Any production/full-collection claim or hidden/reset failure fails review; future real use separately authorised |
| W5-R21 | Newly generated evidence/segments/receipts not backed up independently | Medium / Medium | Document that W5 planning and synthetic outputs are reproducible from public generator/code; future real local evidence requires backup/recovery rehearsal outside Git | Treating one N100 copy as independent preservation fails future real-data gate |
| W5-R22 | Scope creep into W5.2 real metadata scan, external retrieval or full CDXJ scan | High / Low | Explicit stage gate, synthetic-only W5.1 protocol, no source archive access, no network, no retrieval; owner approval by exception for expanded scope | Any unapproved real scan/retrieval/privileged operation stops immediately |

## 5. Proposed Synthetic Demonstration Protocol (Preregistration Draft)

This protocol is proposed for separate review and future implementation under W5.1. It has not been executed. Before any run, the exact protocol object, seeds, generator identity, fixture hashes, budgets and negative-control list must be frozen in a committed protocol file, analogous to W4 `G0`. Thresholds must not be changed after viewing results.

### 5.1 Boundaries and Synthetic Universe

- **Synthetic only:** invented `.test`-style references, invented payload digests derived from synthetic labels, invented provenance/collection names and `SYNTHETIC-PRIVATE-*` markers. No real GeoCities URLs, real archive hashes, private target identifiers, R10/R3 data, frozen W3/W4 fixtures or original archive bytes.
- **No real data access:** generator reads only frozen protocol/seed/template strings; output runs outside Git with new output directories; no network, no package/model installation, no source archive access, no production/browsing integration.
- **Proposed protocol identity:** `geocities.w5.partitioned-scale-synthetic-demonstration`, version `1.0`, proposed seed `geocities-w5-geo62-2027-01-03`. Exact generator/hash/canonical schema pins to be frozen before implementation evaluation.
- **Record families/properties:** synthetic canonical JSON records exercise observations, relationships/alternatives/conflicts, decisions, reviews/corrections/retractions and verification receipts, with content-derived IDs, backward-only supersession/retraction links, explicit cross-record reference targets and explicit capture/temporal uncertainty metadata. Include a mix of local references, cross-partition references, removals/corrections, duplicates, conflicts and optional near-maximum-size records. Exact envelope/schema strings and canonicalisation vectors are frozen in the protocol before run.
- **Deterministic generation:** a pinned seed/template derives all record IDs, payload digests, edge targets, cluster boundaries, insertion order and shuffled-order controls; expected roots/checks are generated separately and supplied only to scorer/independent verifier, not baked into producer input packets.

### 5.2 Corpus, Partition and Distribution Matrix

Records are deterministically synthesised with size mix and target average similar to the historical W3 average (about 1.8 KB) but actual canonical input bytes are measured for budgets rather than assumed. Each corpus is generated once deterministically; scenario layouts rearrange the same logical record set or add explicitly identified generations.

| Scenario | Records | Logical partitions | Distribution / dependency focus |
| --- | ---: | ---: | --- |
| W5-S1 | 30,000 | 1 | Uniform baseline; full logical global root and streaming baseline |
| W5-S2 | 30,000 | 4 | Uniform; same logical record set, logical root equal to S1, layout root differs |
| W5-S3 | 30,000 | 16 | Uniform; defines small-corpus memory baseline |
| W5-S4 | 30,000 | 64 | Uniform; many small partitions and file-count overhead |
| W5-S5 | 120,000 | 1 | Fourfold records in one partition; exposes record-count-dependent memory in monolithic layout |
| W5-S6 | 120,000 | 16 | Uniform; memory scaling comparison with S3 at same partition size |
| W5-S7 | 120,000 | 64 | Uniform; memory/file-count comparison with S4 at larger record volume |
| W5-S8 | 120,000 | 64 | Extreme skew: about 90% in one hot bucket, remaining spread with empty/singleton partitions; tests skew and queue/index locality |
| W5-S9 | 120,000 | 16 | Mixed cross-partition dependency density (target about half of edges crossing partitions) including long cross-partition correction chains |
| W5-S10 | 120,000 base + 20,000 incremental | 16 | Base generation plus append-only additions, corrections, retractions and retraction-of-corrections; verify old segments unchanged and incremental result equals independent rebuild |

The implementation may pin additional small correctness fixtures, but the frozen protocol must include at least the above coverage: multiple partition counts 1, 4, 16 and 64, 30k and 120k scales, uniform/skew/empty/singleton distributions, local and cross-partition references, and incremental update/retraction generations. Partition assignment, record sizes, synthetic identifiers, edge counts and scenario counts are not tuned from observed scores.

### 5.3 Required Positive Checks and Deterministic Controls

1. Re-verify every canonical record byte, content-derived ID, segment/partition/generation manifest hash, global record root, edge root and layout root; verify repeated runs and shuffled input/segment order produce identical logical roots.
2. Verify all positive scenarios PASS both independent local and independent verifier global checks; verify derived SQLite index can be deleted/rebuilt to the same logical query results and roots; verify no segment/manifest mutation.
3. Verify incremental generation S10 leaves all base segment bytes unchanged, produces expected active/superseded/retracted counts and global root equal to an independent from-scratch rebuild of the same final record set.
4. Verify partition metadata and source file pins are unchanged after every run; measure recovery/quarantine outputs deterministically; verify no leftover uncommitted staging is visible as a committed generation.
5. Verify public disclosure stream on synthetic private/ synthetic public records uses fresh scopes, valid receipts and public/private audit separation; all output scans clean.
6. Verify resource telemetry and artefact sizes against frozen budgets, with core and test-suite runtimes reported separately.

### 5.4 Required Negative and Adversarial Controls

Each negative control must fail closed with expected result and no partial committed publication:

- duplicate record ID across two different partitions/segments (local partitions individually valid);
- dangling cross-partition reference/target and reference to a non-existent record;
- cross-partition removal/correction cycle, self-link, multiple active corrections targeting one record, contradictory active review verdicts, and valid retract-of-retraction chain control;
- tampered segment byte, record hash mismatch, record-count/root mismatch, truncated final segment, malformed UTF-8, duplicate JSON key, floating-point value, unknown field, noncanonical JSON bytes and oversized record;
- partition boundary swap/relabel, missing/extra segment, manifest/receipt hash tamper, index generation mismatch, tampered global root and swapped layout root;
- checkpoint corruption/truncation, stale lock, partial temp segment, orphan staging directory, wrong generation pointer, and ENOSPC/EIO injected at every declared transition (process kill and injected exceptions separately labelled as simulations, not power-loss proof);
- symlink/parent-alias output or source path, attempted write/rename inside read-only source fixture, excessive open-file/fan-in request or path escape;
- privacy leak attempts: synthetic private markers in private fields/extensions/source locators, reappearance in public output, stale/reused scope check, deprecated 1.0 projection marker, missing allowlist field rejection, private audit placed inside public output;
- network-guard attempt in every core role (must be denied and recorded as attempt; core acceptance requires zero attempts);
- partition-local-only acceptance trap: a control that verifies each partition independently without global ID/edge/graph checks MUST reject on the invalid global fixtures, and MUST not be accepted as satisfying W5-AC4;
- index-as-authority trap: tampered/missing index must not change canonical record verification; verifier must rebuild/reverify from segments and reject tampered canonical bytes even when index bytes alone appear consistent.

### 5.5 Resource, Fault-Injection and Measurement Protocol

- Each core scenario and recovery test runs in a separate child process or clean run directory; use isolated output paths outside Git and source fixtures; record wall time, peak RSS (`RUSAGE`/equivalent), allocated persistent bytes, peak scratch bytes, file/inode counts, SQLite WAL/temp sizes and network attempt count.
- Fault injection uses deterministic test-only hooks at named phases plus process termination (`SIGKILL`) in a parent-supervised subprocess. Injected `OSError` values `ENOSPC`/`EIO` test application handling; they do not prove filesystem or hardware power-loss ordering.
- Run each deterministic core scenario twice from independently launched processes and compare canonical decisions/segments/manifests/roots byte for byte, excluding timing/resource telemetry and temporary paths. Run at least one shuffled-order/segment-regrouping control for logical-root invariance.
- Test suite (unit/adversarial/fault-injection) runtime is measured and reported separately from core scenario runtime. No dependency installation, model download, network retrieval, source scan or real baseline rerun is part of the protocol.

### 5.6 Proposed Measurable Acceptance Criteria

All criteria are frozen before implementation evaluation. A single failure fails the demonstration; no threshold is relaxed after results.

| ID | Area | Proposed measurable criterion | Evidence |
| --- | --- | --- | --- |
| W5-AC1 | Deterministic partitions and roots | All S1-S10 positive runs pass; same logical record set across layouts yields identical logical global record root and edge root; identical layout reruns yield identical layout root; shuffled/regrouped input does not alter logical roots | Two-run receipts, root comparison table, shuffled controls |
| W5-AC2 | Bounded memory | Peak RSS <= 256 MiB for every core scenario; 30k-to-120k same-layout RSS increase <= 1.25x or <= 32 MiB (whichever is larger); no collection-wide record/ID/edge/list load found in code review; no memory failure under 120k/skew scenarios | Resource telemetry, RSS table, code/test review |
| W5-AC3 | Storage amplification | Persistent committed segments/manifests/receipts/rebuilt index <= 2.5x canonical input bytes; peak temporary scratch <= 2.0x input; total peak allocated <= 4.0x input; all temp paths accounted and cleaned/quarantined per policy | Storage receipts, directory inventories, WAL/temp measurement |
| W5-AC4 | Global integrity and negative controls | All positive scenarios PASS; 100% of defined duplicate/dangling/cycle/multiple-active/contradictory/tamper/local-only-trap negatives reject; a partition-local-only checker must fail the global invalid fixtures; no false PASS | Negative corpus results, verifier mismatch log, partition-local control |
| W5-AC5 | Streaming canonicalisation and strict input | 100% canonical bytes/IDs match independent golden vectors; malformed/duplicate-key/float/oversize/non-UTF-8/noncanonical inputs reject before publication; no whole-file unbounded JSON parsing | Canonical vector tests, adversarial input results, bounded-read checks |
| W5-AC6 | Incremental updates and index rebuild | S10 old segments byte-identical; incremental final global root equals independent rebuild; active/retired counts and correction/retraction chains match; deleted/corrupt derived index rebuilds without root change; no silent overwrite | Generation manifests, before/after segment hashes, rebuild receipts |
| W5-AC7 | Checkpoint, interruption and recovery | Every declared transition kill/ENOSPC/EIO test leaves previous committed generation valid, exposes no partial generation, detects corrupt checkpoint/segment/manifest and resumes/quarantines idempotently; source fixtures unchanged | Fault-injection receipts, post-kill recovery outputs, source pin comparison |
| W5-AC8 | Atomic publication and fixity | Every manifest/segment/global receipt verifies; tampered segment/manifest/root/index rejected; readers ignore uncommitted staging; committed generation atomically switchable; independent recovery from canonical bytes passes | Tamper results, recovery verification, manifest hashes |
| W5-AC9 | Privacy and leakage | Streaming public disclosure produces valid fresh-scope public bundle/receipt/private audit; 0 synthetic private markers, private IDs, source roots, forbidden fields or deprecated projection markers in public outputs; public verifier PASS; private audit outside public output; no whole-collection disclosure load | Marker scan, public/private verifier receipts, RSS/memory check |
| W5-AC10 | Independent verifier and reproducibility | Independent standalone standard-library verifier (no producer imports) reproduces all roots, counts and negative decisions, rejects 100% of tamper/negative corpus, and two independently launched pinned runs are byte-identical excluding telemetry | Verifier source/import check, independent receipts, two-run comparison |
| W5-AC11 | N100 resource and operational safety | N100 core run wall <= 300 s per 30k scenario and <= 600 s per 120k scenario; test suite reported separately <= 300 s; network attempts 0; no writes outside output/temp policy; no symlink/path escape; serial bounded CPU/thermal use; source fixtures unchanged | Wall/RSS/storage/network receipts, environment manifest, filesystem checks |
| W5-AC12 | Scope, freeze and review gate | Protocol, seeds, generator and budgets frozen before run; synthetic only; no real archive/frozen-study/private evidence/network/package/model/infrastructure change; W3 1.1 unchanged/unactivated; public-safe results and independent review archive with SHA-256 manifest; owner/reviewer gate before any W5.2 or later real data | Protocol hash, generator/fixture pins, repository diff, review ZIP manifest, owner decision record |

Optional G2 calibrated-model criteria, W4 real-study evaluation and production/full-collection criteria remain **not applicable or HOLD** and cannot be claimed from W5.1.

### 5.7 Stop Conditions

Stop and fail the run/review if any of the following occurs: any global invalid generation accepted or local-only PASS treated as global PASS; any privacy marker/private identity/private path leakage into public output; any source/archive/frozen-study mutation or unapproved access; any network attempt or package/model installation; any uncommitted/partial output accepted; any corruption silently repaired; any previous committed generation lost; any peak RSS above hard cap or memory growth beyond memory criterion; any persistent/temporary storage budget breach; any non-deterministic logical root for the same record set; any change to W3 1.1 accepted implementation/schema or production/browsing/substitution activation; or any threshold/seed/fixture change after viewing results.

### 5.8 Limitations of the Proposed Demonstration

The demonstration uses invented records and bounded sizes; it does not establish full-collection capacity, real missing-reference rates, real archive extraction completeness, actual WARC/CDXJ coverage, human usability, production security or physical power-loss behaviour. Fault injection simulates application error paths, not disk firmware, LUKS/filesystem crash recovery or hardware failure. Synthetic privacy markers test implementation leakage paths, not whether a future real disclosure is ethically safe or free of correlation. Passing W5.1 would be evidence for a separate review of W5.2/local metadata work, not authorisation for real processing or production activation.

## 6. Staged Implementation Recommendation

### Stage 0: Independent Review and Owner Decision (current gate)

Independently review this research/proposal package, protocol, risk register, budgets and review archive. Decide whether to authorise a bounded W5.1 synthetic implementation. Do not implement W5 or start real archive processing before that decision. All holds remain.

### Stage 1: Recommended Next Bounded Milestone, W5.1 Synthetic Partitioned-Scale and Streaming-Disclosure Demonstration

Recommended only after Stage 0 approval:

- implement new W5 synthetic modules and tests separate from accepted W3 implementation, standard-library Python + SQLite only, no new dependencies/models;
- freeze protocol/generator/seed/fixture hashes/budgets before running; implement the scenario/negative corpus above, manifest/root/incremental/recovery/public-disclosure streaming mechanics and standalone independent verifier;
- produce public-safe synthetic fixtures/results, local and hosted CI evidence, acceptance matrix and self-contained independent review ZIP;
- do not read real archives or private metadata, modify W3, activate production/browsing/substitution, alter frozen studies, install packages/models, use network or change infrastructure.

### Stage 2: W5.2 Optional Read-Only Local Metadata Discovery Preflight (separate approval)

Only after W5.1 passes independent review and subject to a separate owner-approved exact preflight manifest:

- inspect a bounded, explicitly named local research collection metadata subset read-only, with no target publication, no external retrieval, no frozen R10/R3 data, no source mutation, no reconstruction integration and private output outside Git;
- implement only the candidate discovery index/adapter boundary agreed in review; report public-safe aggregate counts and limitations; treat absence as bounded-index absence and preserve unresolved/conflicting/insufficient outcomes;
- gate any broader local or WARC/CDXJ work on privacy, resource and preservation review.

### Stage 3: Optional Maintained Component Benchmarks and Future Full-Collection Architecture (separate approvals)

- Benchmark DuckDB, zstd/stdlib compression, warcio and optional packaging tools only under separate dependency/licence/security approval on synthetic fixtures; no runtime adoption from W5 planning alone.
- Full-collection partitioned architecture remains gated on installed planned 1 TB source and 2 TB working drives, owner-approved acquisition/source access, separate capacity/security/backup review and measured real-scale evidence. No full-collection download, extraction or production activation is authorised.

## 7. Review Package and Boundaries

Public-safe research, proposal, updated status/navigation docs and review archive receipts are to be published via GitHub; the self-contained external review archive includes the W5 documents, updated project records and SHA-256 manifest outside Git. All previous accepted milestones, frozen protocols, historical documentation, original archive bytes, backups and the seven untracked GEO58 drafts are preserved. No package installation, model download, destructive operation, privileged change or full-corpus processing is authorised. All existing HOLD conditions remain unchanged.
