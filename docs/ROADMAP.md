# 🗺️ Reconstruction Roadmap

This roadmap keeps current, owner-prioritised work separate from the longer
trail of historical GEO milestones below. Proposals stay proposals until
evidence and approval say otherwise, and dated entries are historical records
rather than an automatic task list.

**Current priorities (3rd January 2027):** the 1st January 2027 owner checkpoint and
directive in [Current Project Status](CURRENT-STATUS.md), the
[research register](RESEARCH-REGISTER.md), [preservation audit](PRESERVATION-AUDIT.md),
[scope, functionality and upstream assessment](SCOPE-ASSESSMENT.md) and
[historical addressing requirements](HISTORICAL-ADDRESSING-AND-RESOLUTION.md)
supersede earlier roadmaps. The current bounded source collection is a **research,
development and validation test bed** for the ultimate objective: a historically
faithful, practically browsable, private GeoCities reconstruction potentially
incorporating the full Archive Team collection and complementary sources.

**GEO60 accepted strategic direction (2nd January 2027):** the [GEO60 strategic review](GEO60-STRATEGIC-REVIEW.md) reassesses the whole project after GEO59 and its corrective review. On 2nd January 2027 the owner **accepted Option C balanced incremental delivery, the Long-Term Preservation and Open Development Mandate and the W1-W5 development sequence**, subject to each package's documented implementation and approval boundaries. **W1 planning consolidation** and **W2 reproducible private test-bed demonstration** are complete; **GEO60.2 W3 research and research-only prototype** and **GEO60.3 independent conformance, privacy and integrity review corrections** are published (specification 1.1, withdrawn unsafe projection, sanitised disclosure profile, threat model, producer, independent verifier, tests and bounded read-only baseline measurements), conditionally accepted as a research-only baseline with additional resource/correlation findings carried to W5, and remain **not activated**; **GEO61 W4 selective adjudication research and proposal** (comparative methods/software/local models, proposed methodology, synthetic demonstration protocol, risk register and acceptance criteria) are published, followed by the authorised **GEO61.1 dependency-free synthetic demonstration** (`G0` protocol freeze, `G1` deterministic baseline and `G3` synthetic evaluation) complete on invented synthetic data only, with `G2` calibrated-model work on HOLD and `G4` independent review and owner decision pending; **W5 local supplement and partitioned-scale research and proposal** are complete for independent review only, with no implementation, demonstration or real local metadata scan executed; the proposed W5.1 synthetic implementation is the recommended next gate subject to review and owner approval, and full-collection work remains gated on installed planned drives and separate approval. The original review findings and rationale are retained below. It finds that the maintained end-to-end core is the bounded three-archive `international_pilot` workflow, while catalogue/storage/7z/native work is mostly valuable research evidence; external GEO55 to GEO59 evidence is rigorous but small and unintegrated; and planning documents contain duplicated or stale guidance. It recommended balanced incremental delivery: consolidate current planning truth (W1), stabilise a reproducible private test-bed demonstration (W2), research a reversible evidence and uncertainty layer (W3), propose an automation-first selective adjudication protocol for future studies without altering frozen R10/R3 (W4), and prepare local-supplement/partitioned-scale design without downloads or hardware assumptions (W5). Full-collection architecture remains gated on planned drives and approval; GEO59.1 remains a separate unapproved retrieval gate. The same review evaluates all alternatives against the long-term preservation and open-development mandate: transparent provenance, reproducible independent verification, non-destructive preservation, open documented formats and interfaces, modular replaceable components, explicit licensing/attribution, portable deployment on accessible hardware, newcomer documentation, long-term maintenance/backup/recovery, documented negative results and sustainability beyond the original maintainer. It assesses five-, ten- and twenty-year viability and identifies components that could later serve other historical web preservation initiatives, with extraction only after stabilisation, tests, documentation, licence review and a concrete second use case. These were proposed changes; the owner accepted the strategic path and W1-W5 sequence as recorded above, while existing accepted milestones and HOLD conditions remain in force and unaccepted recommendations are not activated.

**GEO61.1 W4 dependency-free synthetic demonstration complete (2nd January 2027):** the frozen [W4 synthetic protocol](W4-SYNTHETIC-DEMONSTRATION-PROTOCOL.md), 168 invented packets (60 development, 108 evaluation across six strata), deterministic producer, simulated blind reviewer mechanics, scorer, standalone standard-library independent verifier and 21 regression/adversarial tests were implemented at commit `1410272681c07ff35b1eceb53879ab347b527d2c`. Public-safe [W4 synthetic results](W4-SYNTHETIC-DEMONSTRATION-RESULTS.md) record 103/108 (95.37%) useful final coverage, 40 evaluation simulated touches (52 including 12 setup touches; 0 actual human touches), 0 incorrect automated acceptances, 0 missing required evidence fields, 3 preserved simulated disagreements, failed all-abstain (18/108) and label-permutation (14/108) controls, 0 network attempts and two independently launched pinned runs with byte-identical deterministic root `83a00491dd098ae8ef1c15270b1f64f2627dc4f412f3ce7064fcc4a0a4d2192e`. Core runs took 601 ms and 580 ms wall, 24,680 KiB and 24,568 KiB peak RSS, 199,377 persistent artefact bytes and 0 network attempts, under the frozen 120 s, 1 GiB, 100 MiB and 0 limits; local W4 tests passed 21/21 in 4.015 s and hosted Ubuntu 26.04 compatibility run [53298013815](https://github.com/NixMcRetro/GeoCities/actions/runs/53298013815) passed all six jobs (non-scale plus five scale shards) at code commit `1410272`; follow-up run [53299077013](https://github.com/NixMcRetro/GeoCities/actions/runs/53299077013) at results commit `56995f6` also passed all six jobs. Hidden synthetic truth stayed outside Git. `G2` remains HOLD, `G4` independent review and owner decision remain pending, W5 is not commenced, and no real R10/R3, GEO59.1, package/model, network, W3 activation/schema change, production integration or infrastructure change occurred.

**GEO62 W5 partitioned-scale and local evidence supplement research/planning complete (3rd January 2027):** published [W5 research](W5-PARTITIONED-SCALE-RESEARCH.md) and [W5 proposal](W5-PARTITIONED-SCALE-PROPOSAL.md). The package reuses actual W2/W3/GEO59/W4 measurements without rerunning the retained baseline or full CDXJ scan; compares SQLite, DuckDB, external sorting, compression, WARC/CDXJ tooling, graph libraries, content-addressed/backup tools and archival standards; proposes immutable canonical hash-bucket segments with rebuildable SQLite indexes, disk-backed global dependency/active-source verification, append-only generations, atomic commit/quarantine recovery, streaming public disclosure and a separate local candidate discovery architecture. It records W5-R1 to W5-R22 risks, a proposed preregistered synthetic protocol (30,000/120,000 invented records, 1/4/16/64 partitions, skew/cross-partition/incremental/fault-injection controls, W5-AC1 to W5-AC12 and proposed resource budgets) and a staged recommendation. **No W5 implementation or demonstration, real local metadata scan, package/model install, network retrieval, source/frozen-study change, W3 schema change, production activation or infrastructure change occurred.** All existing holds remain; recommended next gate is independent review and owner decision on a bounded W5.1 synthetic implementation. This is a Markdown-only documentation change; code baseline remains verified by hosted CI runs [53298013815](https://github.com/NixMcRetro/GeoCities/actions/runs/53298013815) and [53299077013](https://github.com/NixMcRetro/GeoCities/actions/runs/53299077013).

**Storage migration status (2nd January 2027):** Gate 1 is **owner-accepted PASS**
under the [GEO49.2 storage migration procedure](GEO49.2-STORAGE-MIGRATION.md)
(existing sources, repository, OpenCode config/sessions/attachments and
preservation materials are on `/srv/geocities`; owner terminal and Desktop
receipts recorded in [Current Project Status](CURRENT-STATUS.md) and
[GEO49 test results](GEO49-TEST-RESULTS.md)). The frozen `geo49-1.1.0` release
package is unchanged. **GEO49 Gate 2 cleanup is COMPLETE and owner-accepted PASS (2nd January 2027):**
the backup requirement was owner-confirmed satisfied/waived, the two dry-run
defects were corrected with regression tests, and owner execution reclaimed
approximately 25.75 GiB on the Ubuntu SSD (usage 11% → 5%); tmpfs 6% → 1%;
Samsung remains healthy at 6%. Root-only receipts remain private; see the
[GEO49 Gate 2 cleanup completion](GEO49-GATE2-CLEANUP-PROPOSAL.md). No further
backup audit, storage migration or infrastructure expansion is required. Automatic reboot
recovery and interrupted-work orchestration are deferred. Mainframe untouched;
privileged/destructive commands only with owner approval.

**GEO55 pilot result (2nd January 2027):** the offline Arquivo.pt Geocities CDXJ
pilot is complete and documented in
[GEO55 external evidence pilot](GEO55-EXTERNAL-EVIDENCE-PILOT.md). Of the frozen
200-target sample, 39 have at least one index candidate (37 exact-URL, 17
variant, 2 variant-only), 161 have no hit in this index, and 23 digest-conflict
groups affect 14 targets; no payload was retrieved and frozen study artefacts
are unchanged. Owner-reported NAS holdings (~703.75 GiB; 1,553 numbered 7z
sets / 7,751 volumes, no numbering gaps) were compared with public IA metadata
without payload hashing; no large numbered archive volume is missing. Targeted
payload retrieval and SHA-256 verification for the 23 exact non-conflict targets
was subsequently completed under GEO56.1; the 14 conflict targets remain
separate. No additional transfers, NAS mount or extraction without approval.

**GEO56.1 payload recovery complete (2nd January 2027):** specific owner
approval authorised 28 sequential HTTPS GET requests to the approved Arquivo.pt
original-payload endpoint for the 23 exact non-conflict targets / 28 records.
All **28/28 records across 23/23 targets** were retrieved and verified as raw
original payloads: HTTP 200, expected Content-Type and payload magic, identity
Content-Encoding, raw Base32 SHA-1 matched each CDXJ archive digest, and
independent SHA-256 was computed and rechecked. **464,688 response body bytes**
were received and stored privately (272,280 unique target bytes); five two-record
targets were byte-identical and all versions were preserved separately. Zero
redirects, HTTP errors or suspected archive-generated responses occurred.
Requests were restricted to HTTPS, at least 1 second spacing, retry limit 0 and
bounded response sizes/timeouts, with no rendering, execution or resource
loading. Frozen study artefacts and Stage A configuration were unchanged; no
substitution, bulk download or Mainframe change occurred. The 14 digest-conflict
targets, variant-only targets and wider external searches remain outside
approval. See [GEO56 payload recovery pilot](GEO56-PAYLOAD-RECOVERY-PILOT.md).

**GEO58 conflict recovery, comparison and research closure complete (2nd January 2027):** GEO58.0 and GEO58.0.1 investigated the 14 exact digest-conflict targets offline and prepared a fail-closed separate collector; revisit dependencies are inferred and exact-root replay remains unverified. Under owner approval, GEO58.1 recovered **32/32** verified payloads across **14/14** conflict targets (**494,226** payload bytes; 36 recovery files and **657,904** bytes including metadata; zero retries, redirects or failures). GEO58.2 compared all 32 payloads across **14** targets and **24** within-target pairs: **0** byte-identical, **23** differing only in attributed analytics-footer token fields after exact masking, and **1** meaningful textual difference with associated resource-reference, script/style, metadata/date and token differences. Synthetic validation passed 11/11 with zero network events. Reconciled GEO55, GEO56.1 and GEO58 totals are **60** approved payload requests and stored record bodies, **55** unique payloads, **37/37 exact-hit sample targets** covered, **958,914** total payload bytes, **766,506** unique payload bytes and **5** duplicate records (192,408 bytes). Two variant-only sample targets, two associated non-exact conflict digests, exact-root replay and merged-dataset revisit/timestamp provenance remain unresolved. Twelve payloads require heuristic cp1252 decoding with one C1-byte ambiguity; inert parsing does not model rendered layout or script execution. Qualified attribution: the footer evidence strongly supports a shared server-generated GeoCities/Yahoo visit-analytics footer, but does not independently prove origin server, injector layer or timestamp semantics. The GEO58.2 global substring mask has a safety defect outside the verified footer context; its 23/24 result is valid only for the bounded conflict sample, and context-bound, fail-closed comparison rules are required before wider reuse. The [GEO58.3 research closure](GEO58.3-RESEARCH-CLOSURE.md) consolidates findings, corrected statistics and a reusable six-layer methodology without production integration.

**GEO59 offline package complete (2nd January 2027):** the offline-only **GEO59 - Offline External Evidence Safety Census and Validation-Sample Pre-Registration** package is complete in the public-safe [GEO59 report](GEO59-OFFLINE-EVIDENCE-SAFETY-CENSUS.md). The unchanged GEO55 baseline regression reproduced authoritative evidence bytes; a new research-only context-bound comparator in `geocities_rebuild/geo59_safety.py` passed **27/27** synthetic tests after review corrections for legacy HTML contexts, complete rule-identity pinning and rule-v2 predicates (18 previously accepted synthetic cases now refused), blocked the reproduced global-mask authored-reference false equivalence and returned 38 recognised / 1 ambiguous context across 39 preserved HTML payloads (bounded GEO58.1 24-pair result: 23 scoped token-only and 1 meaningful difference). Whole-index census of the authenticated read-only index across two deterministic runs found **18,338,146** parseable records, **17,336,608** unique original URLs, **14,816,505** unique archive digest identifiers, **4,045** WARC filenames, **317,220** revisits and **233,655** exact-URL multi-digest candidate groups. Offline variant review confirmed **2** unresolved sample targets (**3** rows) and **2** associated non-exact conflict digests (**4** records). A private pinned-seed pre-registration selected **32 clusters / 44 records** across seven fixed strata with zero shortfalls (**12 primary pair clusters: 6 S3 exact-byte controls and 6 S4 conflicting-digest exploratory pairs**; 16 single-record contexts) from **16,651,610** eligible frame clusters, and all 48 selected/linked source lines were independently reverified (**240 checks**); exact-URL grouping reconciled to 17,336,608 unique original URLs. Protocol v1.1 corrected unattainable v1 statistical thresholds before any outcomes, and rule v2 pins complete canonical rule identity. The private unapproved GEO59.1 packet proposes **44 unchanged requests** (40 selected primary plus 4 linked non-revisit originals for 4 revisits; revisits are not direct request targets), 32 unique disclosed URLs and 34 unique timestamps with strict fail-closed, privacy, timeout, size and disk limits; only documented protocol/rule pins and timestamp changed in the regenerated manifest. The private collector passed **10/10** offline synthetic tests and actual-manifest preflight with zero live requests. **GEO59.1 retrieval remains a separate, unapproved future gate** requiring independent review of GEO59 and explicit owner approval of the exact request manifest; no network request, endpoint preflight, package installation, archive mutation, infrastructure change or reconstruction integration occurred. R10/R3 Phase 2 frozen inputs, truth labels, masked holdout and candidate methods remain unchanged; Stage A, A2, M0 to M4, human truth finalisation, holdout evaluation, scoring and reconstruction integration remain HOLD.

**R10/R3 task remains HOLD; GEO59 offline package complete above:** conduct a bounded, evidence-led
missing-reference and shared-resource recovery study from the existing test-bed
aggregate baseline (R10/R3). The [bounded research and experimental plan](R10-R3-RECOVERY-STUDY-PLAN.md)
was amended after independent CONDITIONAL GO review; **Phase 1 synthetic
implementation and hardening pass are complete** (21 families, 126 labelled
cases, explicit temporal policy, adversarial ground-truth isolation,
content-bound fingerprint, tested reconstruction-baseline adapter,
overflow/truncation, page metrics, host preflight, guarded I/O, atomic receipts
and external watchdog tests). **Phase 0 baseline verification and deterministic
sampling are also complete** on `Geo24-JCN`: host capacity preflight PASS,
integrity verification PASS before and after with unchanged private pins,
aggregate baseline refreshed, and a deterministic 200-target/eight-stratum
sample frozen in a private registration/sample manifest outside Git; see the
[aggregate Phase 0 results](R10-R3-PHASE0-RESULTS.md); the independent
reproducibility verification passed with zero discrepancies
([verification receipt](R10-R3-PHASE0-VERIFICATION.md)). The concrete first
[Phase 2 execution proposal](R10-R3-PHASE2-PROPOSAL.md) is prepared and the
test-only [Phase 2 implementation](R10-R3-PHASE2-IMPLEMENTATION.md) provides the
resolved M0 union rule, mandatory frozen-input authentication, blinded packet/
mapping, independent-truth negative controls and staged A/B/C execution with 14
synthetic tests (26 combined with frozen Phase 1 tests). **Phase 2 target-truth
preparation is complete** ([results](R10-R3-PHASE2-TRUTH-PREP.md)): inputs
authenticated, 200 private evidence packets/6,127 provenance records and 100
masked-holdout truth records prepared without M0 to M4, and target labels frozen
privately after a separate isolated evidence-only review (automated, not human;
owner/human confirmation remains required). **No M0 to M4 execution against the real
sample has started; Stage A remains on hold pending that confirmation and
separate explicit approval.** It defines
evidence tiers, synthetic/masked/adjudicated ground truth, resource and
page-impact metrics, negative controls, experiment boundaries and budgets. On
approval, inspect high-repeat/high-spread unresolved targets in private detail,
build an evidence-graded candidate catalogue using exact URLs, content hashes
and temporal/capture evidence, and measure precision, false positives and
temporal validity on bounded subsets. Do not auto-merge, follow live links,
mutate originals, publish private identities or start unrestricted processing.

**GEO49 infrastructure workstream (unprivileged preparation only):** see
[GEO49 recovery and migration](GEO49-RECOVERY-AND-MIGRATION.md), the
[GEO49.1 security review](GEO49-SECURITY-REVIEW.md),
[owner runbook](GEO49-OWNER-RUNBOOK.md),
[synthetic test results](GEO49-TEST-RESULTS.md) and
[production acceptance checklist](GEO49-ACCEPTANCE-CHECKLIST.md). Release
candidate `geo49-1.1.0` adds root-staged manifest-verified execution,
transactional install/rollback with preserved unit states, owned-vs-manual mount
separation, storage UUID/device identity verification, recursive direct-source
protection, ACL/xattr/hardlink/precise-time migration verification, isolated
interruption harness and independent recovery. Privileged installation/service
activation/cutover/rollback/reboot/migration/backup/cleanup remain gated on
explicit owner approval and live acceptance evidence. Preserve existing evidence
and originals; the Samsung SSD is not an off-N100 backup.

1. **Preservation independence:** the initial private preservation package has been
   copied off the N100 to MacBook Air and verified by the owner (PASS; hash recorded
   in the preservation audit). Do not rerun that audit; optionally copy the local
   N100 package refresh (26.1 MB, SHA-256 `55146753...`, carrying recovery
   metadata, Git bundle through `abfa5f2`, audit aggregates, private redirect
   observations and GEO49 private recovery/migration artefacts). Remaining blockers: run the
   targeted owner read-only diagnostics for unlisted `/home/n100` entries, external
   storage and the private handover; and establish durable off-N100 backup for the
   four supplement source archives (17.5 GB) and ideally all eight originals. The
   four main-collection files are recoverable via the public patched torrent while
   peers exist, but the four supplement archives are not verified as publicly
   recoverable. Do not treat the N100 as disposable until these are explicitly
   closed.
2. **Validate the test-bed baseline end-to-end:** reproduce the existing
   three-archive bounded reconstruction on a replacement host and run
   `verify-workspace` and `verify-browse`. This confirms the current working
   milestone and regression baseline; it is **not** completion of the overall
   project.
3. **Historical fidelity, addressing and temporal reconstruction research:** using
   the current test bed, build representative regression fixtures and bounded
   experiments for the historical complexities listed in the objective
   clarification and [historical addressing requirements](HISTORICAL-ADDRESSING-AND-RESOLUTION.md) -
   case and filename/URL collisions, relative/absolute/root/protocol-relative/base/
   CSS/frame/script references, HTTP/HTTPS and bare/www/regional/shared-host
   variants, shared platform assets, encoded/missing paths, redirects, overlapping
   archives and merge policy, distinct historical versions versus duplicate
   captures, temporal dependency changes and coherent page/resource selection,
   missing-capture recovery, neighbourhood/username identity, migrations and
   username changes, provenance/decision reversibility, confidence/reason records
   and archive-generated versus authentic content. Extend existing
   [HISTORICAL-COHERENCE.md](HISTORICAL-COHERENCE.md), `tests/storage_*` research
   and the new addressing regression matrix rather than inventing ungrounded
   policies. Never blindly collapse hosts, paths, protocols, cases or versions;
   preserve original references and temporal context, and do not publish
   misleading cross-period combinations or auto-merge sites. Research upstream
   archival methodologies (pywb/URL canonicalisation, Memento, GeoCities history
   and community research) and reuse proven approaches where appropriate.
4. **Larger-collection and storage expansion (future):** the full main Archive Team
   collection is not required for the current test-bed milestone, but the planned
   dedicated **1 TB source + 2 TB working** drives make it a worthwhile future
   expansion. Plan partitioned/streaming workspaces, compact SQLite/sharded
   metadata indexes, selective/direct archive access, on-demand/cached presentation
   and reuse of current content-addressed/source-identity primitives without a
   monolithic giant manifest or duplicate full static tree. The drives are not
   installed; no substantial download is authorised. See storage accounting and
   coverage/value analysis in [SCOPE-ASSESSMENT.md](SCOPE-ASSESSMENT.md).
5. **Evidence-dependent engineering only:** Geo41D2B exact/folded union, Geo41D2C
   missing-ID shifts, Geo41E integration, V3 default promotion, extra synthetic
   capacity profiles and collection-scale packaging are not automatic requirements;
   implement or promote only when concrete browsing/reconstruction evidence
   justifies them. Retain prior evidence and regression coverage.
6. Existing preservation, source-authority, private-only and approval gates remain
   unchanged.

See the [scope, functionality and upstream assessment](SCOPE-ASSESSMENT.md) and
[preservation audit](PRESERVATION-AUDIT.md) for evidence, recoverability details,
owner diagnostic commands, the implemented `verify-workspace` check and
current-versus-future storage feasibility.

## Scope of This Branch

This branch bootstraps an auditable modernisation of the historical
`despens/Geocities` pipeline. It is not yet a replacement for the complete
Archive Team restoration tools. The historical implementation stays on
`2022-archived` and must not be modified.

## Milestone 1: Small-Corpus Foundation

- Read-only preflight that rejects missing or unsafe source roots.
- A fixture with case collisions, unusual filenames and a symlink loop.
- Capped, non-destructive SHA-256 inventory, including original path bytes.
- Collision reporting without deleting or renaming files.
- A new-file-only manifest writer refusing output inside the source.
- CI on Ubuntu 26.04 using disposable fixture data (24.04 was tested historically).

The inventory has a default 10,000-entry cap and holds its records in memory.
It must not be used against the full collection.

## Revised Milestones (13th December 2026)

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

## Data Preservation Contract

- Treat originals as immutable.
- Never execute scripts from archived GeoCities pages.
- Never silently discard duplicate or conflicting versions.
- Destructive operations require a separately reviewed implementation,
  a dry-run report and explicit approval before use.
- Do not commit torrent contents, reconstructed sites, databases or secrets.

## Phase 2 Checkpoint: 13th December 2026

[Legacy script-level migration audit](LEGACY-AUDIT.md) and [benchmark plan](BENCHMARK-PLAN.md) recorded. Next: extract and adjudicate individual curated historical rules, implement deterministic synthetic benchmark corpus, and validate the first two storage candidates. No real archive data or machine changes. PR #1 diverged from main (README changed independently); reconcile on a review branch before any approved merge.

### Historical Rule Registry Checkpoint

[Evidence registry](HISTORICAL-RULES.md) implemented and source readback verified: 1,993 physical lines from ten pinned scripts. All review-only. Next: typed non-destructive candidate policy with per-rule evidence and synthetic acceptance tests; implement deterministic corpus and benchmark loose objects vs SQLite BLOBs. Semantic adjudication remains open. No real-data or host access.

## Phase 3 Initial Benchmark Checkpoint - 13th December 2026

[Phase 3 implementation and measured results](PHASE-3.md): five review-only
candidate policies, bounded deterministic corpus, shared manifest validation,
loose SHA-256 files and SQLite BLOB prototypes, and process interruption tests.
Both Ubuntu jobs passed on the first corrected benchmark commit. Historical
rule adjudication, full URL mapping, alternate backends, native N100
measurements, and all source/host access gates remain open.

## Platform Scope Decision - 13th December 2026

Ubuntu Server 26.04.1 LTS is the sole deployment target. Future CI uses an
Ubuntu 26.04 container only; Ubuntu 24.04 support is no longer required.
Preserve earlier benchmark results as historical observations. The hosted
runner OS is infrastructure, not a compatibility target.

### Expanded Phase 3 Comparison

Four synthetic profiles and append-only packed-object comparison added;
original member identity and original host spelling separate from replay keys.
Full historical rule review, bounded SQLite shards, WARC, conventional ext4,
true transient-space high-water and native N100 measurements remain open.

## Phase 4 - Original-Source-First Reconstruction

[Source discovery and verification pilot](PHASE-4.md). Original collections
are authoritative subject to integrity and provenance verification. Rebuild v5
is historical comparison only. Complete expected-volume manifests, durable
checkpoints and bounded format-specific ingestion before production storage
selection or any approved real-data trial.

## Phase 5A - Synthetic Streaming

[Phase 5](PHASE-5.md) begins with bounded sequential USTAR inventory bound to pinned manifest/volume SHA-256, retaining raw headers and occurrences. No extraction or backend commitment. Compressed TAR, ZIP, nesting, multipart/solid 7z, durable derived publication and storage comparisons remain next. Verify CI and preserve the original-data/hardware gate.

## Phase 5E - Identity and Resource Containment Checkpoint

[Decoder gate](7Z-DECODER-GATE.md) records actual identity/containment CI results and an independent 7zz generator trial. First independent trial exposed three failures; correction CI is pending at authoring. Keep encoded-header dialect support, empty entries, explicit rejection, aggregate resource containment and snapshot requirements open. [Architecture](ARCHITECTURE.md) records the proposed production boundary and Phase 5F atomic publication contract. Do not activate Phase 5F until relevant gates pass. No backend, real-data or hardware approval.

## Geo7 Closure / Geo8 Activation - 13th December 2026 AEDT

Verified implementation `f2039a601ca60951a2bbdd3c2e67bb6e2248188e`, [CI 49008679800](https://github.com/NixMcRetro/GeoCities/actions/runs/49008679800), actual Ubuntu 26.04 job 150742295072: 171 tests in 104.983 s, OK. All four serial budget tests passed (cumulative caps, deadline/order, scratch inventory, actual worker rejection and recovery). Prior verified implementations: 21518f7 (163 tests), 661ca87 (165), 5e3ac9a (167). Serial job observations include a native four-volume independent fixture with 0.162492 s waited-child CPU, 0.229211 s wall, 2,309 B IPC, 337 B named logical scratch, 36,864 B observed allocated storage, 230 B sealed packet; tiny CI data, not production or peak memory. No live aggregate kernel quota claim.

Next chat: Phase 5E remains active. Read complete controlling documents and review threads, verify authenticated NixMcRetro and current development head/CI. First design and test delegated cgroup v2 containment (memory/pids, CPU usage/deadline and whole-group termination), dedicated scratch capacity enforcement, and fail-closed capability detection using synthetic CI only. Do not alter actual host cgroups, mount points, storage, services or privileges. If CI cannot provide delegation, explicitly distinguish model/unit tests from live enforcement and record the blocker. Then develop scalable parent-owned immutable source snapshots, exact non-EOS compressed consumption evidence where feasible, and durable staging/recovery design for Phase 5F; no production ingest until gates and approval. Compare SQLite shards, packed storage, WARC and ext4 before backend selection. Retain all existing source preservation and provenance rules, synthetic-only access, no original archive downloads or downloads above 100 MB, no host/SSD/service/destructive actions, no execution of archived content, no protected history changes, no merge of draft PR #1 without explicit approval. GitHub remains public-safe primary record; private evidence stays in existing private Drive. Continue autonomously in ordinary Chat, minimal manual tasks, actual CI evidence only.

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

## Geo12 Acceptance Matrix and Verified I/O Fault Baseline - 13th December 2026 AEDT

Actual [CI 49065490844](https://github.com/NixMcRetro/GeoCities/actions/runs/49065490844/job/150926707505), 298 run / 194.186 s and [CI 49065535758](https://github.com/NixMcRetro/GeoCities/actions/runs/49065535758/job/150926855350), 298 run / 196.353 s: each 296 passed, two explicit skips, zero failures/ResourceWarnings. All 40 process exits, 20 injected I/O faults and four corrupt-visible-marker cases passed. Reopening CI 49065723294 and documentation CI 49065765133 pending at inspection (301 expected). New [Phase 5E acceptance matrix](PHASE-5E-ACCEPTANCE.md) consolidates verified synthetic/model evidence, actual unavailable capabilities and live production gates. Architecture reread in full; remaining complete accumulated phase/decoder/public and private handover review incomplete. PR #1 open/draft/unmerged, NixMcRetro verified. No production selection or Phase 5F activation; no original data, hardware, privilege or merge. Next reconcile actual reopening logs, complete remaining documentation review and prioritise meaningful remaining integration and separately approved isolated validation rather than treating more model tests as production readiness.

## Geo12 Closure and Geo13 Activation - 13th December 2026 AEDT

**Geo13 - Phase 5E: Integrated Reconstruction and Native Validation.** This is the next regular Chat handover, not Phase 5F activation. Latest implementation 909072aa2fb26deda5a4c718f3b298bb3613cbf7, documentation checkpoint 30b6d28bfc15c24550f2446f06d51f5b29006028. Actual Ubuntu 26.04 CI [49066299695](https://github.com/NixMcRetro/GeoCities/actions/runs/49066299695/job/150929306370), 303 tests / 201.714 s; [49066347316](https://github.com/NixMcRetro/GeoCities/actions/runs/49066347316/job/150929458733), 303 tests / 228.296 s. Each 301 passed, two explicit capability skips, zero failures and zero ResourceWarnings. Both decoder reconstruction methods passed, including actual fixed LZMA2 HTML->CSS->GIF decoded bytes, verified publication, independently pinned fixed synthetic capture evidence, recursive strict plan and persistent revision across all four backends, plus missing publication/cross-job/repinned claim rejection. All 40 process exits and 20 injected I/O faults passed again. Supersede pending CI statuses in preceding checkpoints and acceptance matrix; do not mistake this for native enforcement or real capture authentication.

Geo12 progressed from 275 verified methods at Geo11 closure to 303; corrected subprocess startup regression, persisted parent resource evidence and cross-job binding, added multipart source-manifest distinction, verified SQLite closure cleanup, expanded interruption and I/O failure recovery, bounded containment and scratch models and actual open-unlinked allocation observation, snapshot fixity/lifetime tests, descriptor/marker identity checks and integrated decoder-to-reconstruction bridge. The separate synthetic ingestion representation retains unknown capture dates/status; claims are fixture-only and independent of mtime, and derived reconstruction is not a replacement for the original. All four storage backends remain candidates. Three explicit historical policies remain unselected for production. Revision history preserves exact manifest bytes; old semantic reproduction requires corresponding source revision. Private historical evidence reviewed structurally (794 consecutive split TAR segments indicated in listing, conflicting historical counts; no current fixity/completeness claim). No original archive download or access.

Geo13 ordered priorities:
1. Verify authenticated NixMcRetro, branch head, draft PR #1, actual activation CI, all controlling documentation and unresolved review comments/replies. Complete outstanding full accumulated PHASE-5, 7Z-DECODER-GATE, HANDOVER and private handover review in bounded chunks; earlier full reviews of architecture, AGENTS, roadmap, historical coherence, kernel containment and November handover recorded. Do not claim complete review without reading. Existing private handover had no unresolved comments at closure inspection.
2. Extend actual decoded occurrence-to-reconstruction integration with independently expected evidence absence, conflicting claims, explicit URL mapping, payload/response/chronology uncertainty and revision provenance; retain all decoded members even if no historical claim is available. Reject repinned substitutions; preserve distinct original and derived identities; compare strict, historical and explicit restored modes without selecting a default. Avoid redundant model-only tests; prioritise distinct meaningful integration and verified evidence.
3. Prepare native read-only capability inventory on the confirmed existing Ubuntu installation. User approved testing there when ready (8d7f09311f685ebbe4c4b467dc3da1ce08b0106e); confirm actual target/OS/version/resources and safe temporary work location first. Existing tools, bounded unprivileged non-destructive synthetic fixtures only. Direct SSH unavailable in regular Chat; provide precise reviewed commands for user when needed. No native commands run yet. If compiler/headers or supported filesystem/delegation available, design bounded checks under actual isolation; do not treat mere controller visibility as delegation. No new installs, downloads, privileged cgroup/mount/quota configuration, service/network changes, original archive/SSD access, destructive operations or production deployment under this approval. Separately obtain approval with exact commands, effects, capacities, package sizes, risks and rollback for anything beyond this scope. Defer exhaustion/group-kill tests without safe isolation.
4. Resolve target scalar ABI/consumption, delegated CPU/memory/pids/group termination, enforced scratch bytes/inodes including unlinked allocations, scalable protected immutable source snapshots and physical durability in staged validation; two hosted capability skips remain. Use PHASE-5E-ACCEPTANCE.md and KERNEL-VALIDATION-PLAN.md, distinguish models, actual diagnostic evidence, native test and production proof. No Phase 5F activation until relevant gates passed and reviewed. No production backend/decoder/policy decision without explicit approval.

Constraints unchanged: regular Chat, GitHub primary public-safe technical record, existing private Google Drive handover and Historical Evidence maintained in place; NixMcRetro only, never michellesandell. develop-ubuntu-2604, draft PR #1 open/unmerged, no protected branch changes or merge. Sole target Ubuntu Server 26.04.1 LTS x86-64, intended N100 identity unverified, private/local-only, Apache preferred. Originals authoritative, Rebuild v5 comparison only. Preserve original bytes, raw names, case, chronology evidence, duplicates, variants, occurrences and provenance. No original archive downloads or >100 MB downloads without approval, no archived execution or live-web fallback. Australian English, Oxford commas, ordinal human-readable dates. No manual task currently. Activation documentation-only, actual CI to reconcile in Geo13.
