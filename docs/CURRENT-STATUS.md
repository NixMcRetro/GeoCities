# Current Project Status

15th December 2026 AEDT - Geo33 activation and Geo32 cumulative acceptance. This is the public, concise operational index. Earlier dated entries in other documents are retained as historical evidence; their branch names, pending results, approval statements, and next actions are not necessarily current. The [technical catalogue log](SQLITE-CATALOGUE.md) and independently inspected CI logs govern detailed engineering claims. The permanent private handover remains the separate continuity and evidence record; do not publish private links, original archive material, or inventories here.

## Operational Position

- Alpha, preservation-first, private/local reconstruction. A bounded, operator-approved real TAR.GZ pilot previously served HTML and assets; not unrestricted native ingestion, complete restoration, or production acceptance.
- Active development branch: `main` under NixMcRetro; human author and committer Nix McRetro. Preserve historical/recovery branches. No force-pushes or changes to historical branches.
- Sole target: Ubuntu Server 26.04.1 LTS x86-64; hosted tests use Ubuntu 26.04 containers. N100, existing services, disks, Apache and network configuration remain untouched under the current checkpoint. No original archive access/download or downloads over 100 MB without separate approval.
- Original compressed captures authoritative subject to provenance and fixity; Rebuild v5 comparison only. Preserve raw names, case, distinct occurrences, payloads, metadata and evidence. No archived-code execution, live-web fallback, production backend/decoder selection, public deployment, Stage D, or Phase 5F activation. Specialist containment diagnostics suspended, not waived.
- Work on disposable synthetic inputs; independently verify reconstruction, reference resolution, inventory, catalogue, seals, and recovery. Synthetic capacity profiles do not authorise native ingestion or establish hard quotas.


## Geo33 - Dedicated scale budget and near-ceiling pair (15th December 2026 AEDT)

Actual dedicated run [49448547597](https://github.com/NixMcRetro/GeoCities/actions/runs/49448547597) checked out `2771667a5c2db8bb94415b2b2de1fb9cc284322b`, entered the near-ceiling fixture about 15.5 minutes after checkout and was cancelled at approximately 20 minutes. Actual full run [49448547652](https://github.com/NixMcRetro/GeoCities/actions/runs/49448547652), same checkout, completed the near-ceiling fixture in approximately 10 minutes and the entire 408-test suite in 2206.164 s (406 passed, two existing skips). These observations are not controlled host timings. Increase the dedicated job timeout to 45 minutes to accommodate the existing workload, the additional opt-in v1/v2 paired renewal at 223,488 references, and hosted variance; reassess against actual logs. Keep all nine dedicated tests, all five baseline profiles, earlier pairs, full cumulative discovery, weekly/manual coverage, and all logical and physical limits. The new pair uses the same pinned published corpus and existing ordered reference/probe digest, semantic verification, fixity, allocation and timing assertions. No runtime schema, default, archive or native change. New CI results pending; do not claim acceptance until actual checkout and logs are inspected.

## Current CI Evidence

| Scope | Actual result | Run |
| --- | --- | --- |
| Cumulative accepted baseline, e7f7c70 | 406 tests, 404 passed, 2 capability skips, 0 errors; 1183.317 s | [49432446525](https://github.com/NixMcRetro/GeoCities/actions/runs/49432446525) |
| Dedicated attribution, 48b685e | 9 tests, 8 passed, 1 error; 673.097 s | [49435788561](https://github.com/NixMcRetro/GeoCities/actions/runs/49435788561) |
| Cumulative attribution, 48b685e | 407 tests, 404 passed, 1 error, 2 capability skips; 1381.064 s | [49435788417](https://github.com/NixMcRetro/GeoCities/actions/runs/49435788417) |
| Corrected near-ceiling fixture, a33c1f8 | 9/9 passed, 1009.097 s | [49439402206](https://github.com/NixMcRetro/GeoCities/actions/runs/49439402206) |
| Corrected cumulative fixture, a33c1f8 | 407 tests, 405 passed, 2 capability skips, 0 errors; 1136.153 s | [49439402198](https://github.com/NixMcRetro/GeoCities/actions/runs/49439402198) |

Exact tested commits: [e7f7c700](https://github.com/NixMcRetro/GeoCities/commit/e7f7c7003f20b8db11d1e7fbda59d5ab6427ca9c), [48b685e](https://github.com/NixMcRetro/GeoCities/commit/48b685e444738cda42173793033ead79a9a198f3), [a33c1f8](https://github.com/NixMcRetro/GeoCities/commit/a33c1f8d9aad2aec388cc870e0458bcaa43f699a). Recheck current main and actual run logs on restart. The sole new error was a correctly enforced retained single-archive missing-reference report guard; prior four fixtures passed. The corrected fixture keeps the intended count while replacing excess missing references with stable references. The two existing skips concern unavailable C compiler/liblzma development headers and unavailable/not-permitted fs-verity.

## Synthetic Capacity and Storage

| Profile | Verified text sources | Verified references | Corrected dedicated scale DB bytes |
| --- | ---: | ---: | ---: |
| Moderate | 528 | 1,696 | 1,732,608 |
| Larger | 4,160 | 29,824 | 30,019,584 |
| Expanded | 10,240 | 112,640 | 115,396,608 |
| Dense | 13,312 | 204,032 | 210,489,344 |
| Corrected near-ceiling | 13,824 | 223,488 | 230,633,472 |

Dense canonical events 85,900,483 B (64.00% of 128 MiB), largest event 458 B; DB ~200.71 MiB (78.40% of 256 MiB). Actual 1,558,528 postings, 80 distinct keys, 2,982 B distinct host/path vs 54,507,264 B repeated host/path, 14,052,511 B repeated source identity column. Complete dbstat allocation: refs 105,332,736 B, probes 78,778,368 B, unique refs index 18,149,376 B, other objects 8,204,288 B; no unattributed or freelist pages. Full-run allocation differed by 24,576 B. Dedicated dense sampled filesystem delta 988,708,864 B / 72,533 inodes; not a hard peak or quota. Synthetic target reuse is not representative native distribution.

Corrected near-ceiling verified: 13,824 / 14,000 sources, 223,488 / 225,000 references, 92,160 final missing, 1,714,176 postings / 80 distinct keys, 94,911,005 canonical input B and 230,633,472 DB B (219.95 MiB, 85.92% of 256 MiB). Fixture retained missing including recoverable 94,464 (single-archive report ceiling 100,000). Both runs exactly match logical counts, main DB pages and every dbstat object allocation; zero freelist/unattributed pages. Dedicated/full clean 110.964769/111.048522 s; incremental 142.812108/143.208432 s; filesystem sampled total 1,039,708,160/1,037,672,448 B, 74,581/74,418 inodes, not hard peak/quota. Existing count and byte ceilings unchanged. Dedicated scale timeout was 20 minutes at the measured cancellation; Geo33 candidate increases it to 45 minutes, pending CI.

## Geo33 Engineering Gates

1. Both corrected runs accepted from actual logs and exact checkout. Preserve all five scale profiles and existing cumulative tests; report every failure and do not bypass readiness checks. Preserve active CI instead of superseding it with a push that cancels the running workflow.
2. Activate the opt-in physical storage v2 candidate for validation from [detached draft cf4b9bb](https://github.com/NixMcRetro/GeoCities/commit/cf4b9bb40e7f595f64889591db139b0ad874e467). Default v1 remains unchanged; canonical event protocol 1, original identities and JSON preserved. Includes joined reference parity, tamper refusal, mixed-version recovery and a 29,824-reference paired renewal experiment with dbstat, timing and foreign-key diagnostics. Fast 46/46 and dedicated scale 9/9 accepted; paired 29,824-reference renewal measured 30,003,200 B (v1) versus 25,161,728 B (v2), 16.14% less, exact reference/probe and semantic parity. Full cumulative validation accepted: 408 tests, 406 passed, two unchanged capability skips, zero failures, exact checkout 50c9291. Both runs reproduced identical paired allocations. Dense paired renewal accepted in full CI: 210,464,768 B (v1) vs 179,326,976 B (v2), 14.79% saved; dedicated pair 210,489,344 vs 179,335,168 B (14.80%) completed before dedicated cancellation during near-ceiling fixture at approximately the 20-minute limit. Full 49448547652 passed 408 tests (406 pass, two capability skips), all five v1 baseline profiles and both pairs. Default remains v1; no native forecast.
3. Design an opt-in adaptive probe representation as a separate physical format candidate; retain v1/v2 readability, canonical event semantics, bounded scratch, exact logical probe order, keyset/impact parity, independent reparse and recovery. Isolated hybrid diagnostics are not full-store savings. Rebalance dedicated scale scheduling or budget from measured duration, preserving all fixtures and full coverage; do not claim cancelled suite passed. Consider near-ceiling v2 comparison separately, then evidence-led default selection.
4. Expand synthetic capacity only from measured evidence and explicit scope; native readiness, archive provenance, true historical fidelity, physical durability, containment and deployment remain gated.

## Documentation Map

| Document | Role |
| --- | --- |
| [README](../README.md), [agent instructions](../AGENTS.md) | Public overview, contributor and safety contract |
| [Current handover](HANDOVER.md), [roadmap](ROADMAP.md), [architecture](ARCHITECTURE.md) | Restart, decisions, direction; earlier sections historical |
| [Alpha](ALPHA.md), [SQLite catalogue](SQLITE-CATALOGUE.md), [benchmark plan](BENCHMARK-PLAN.md) | Pilot scope, current detailed engineering log and experimental methodology |
| [Phase 3](PHASE-3.md), [Phase 4](PHASE-4.md), [Phase 5](PHASE-5.md) | Historical implementation and assurance evidence; not current activation |
| [Phase 5E acceptance](PHASE-5E-ACCEPTANCE.md), [7z gate](7Z-DECODER-GATE.md) | Suspended specialist diagnostics and outstanding assurance requirements |
| [Kernel containment](KERNEL-CONTAINMENT.md), [kernel validation](KERNEL-VALIDATION-PLAN.md), [Geo16 integration](GEO16-CONTAINMENT-INTEGRATION.md) | Containment designs; no operational authorisation |
| [Geo16 native benchmark](GEO16-NATIVE-BENCHMARK.md), [Geo18 receipt review](GEO18-NATIVE-RECEIPT-REVIEW.md) | Historical bounded evidence, not current host capacity or native readiness |
| [Historical coherence](HISTORICAL-COHERENCE.md), [historical rules](HISTORICAL-RULES.md), [legacy audit](LEGACY-AUDIT.md) | Provenance and rules awaiting full adjudication; no automatic execution |
| [23rd November handover](HANDOVER-2026-11-23.md) | Preserved dated snapshot; its old operational instructions are superseded |

The complete permanent handover text review is now recorded as complete through the 842-paragraph revision inspected on 15th December 2026 AEDT; both comment endpoints returned zero threads. This is a historical record review, not independent re-execution or adjudication of every historical claim. No evidence records have been rewritten. Markdown-only status changes do not trigger the configured CI workflows. Update this index and the detailed catalogue log when a material checkpoint changes; do not duplicate evolving metrics across historical documents.

## Geo33 - Parallel cumulative CI candidate - 15th December 2026 AEDT

User approved removing duplicate scale execution and parallelising independent fixtures. Prior dedicated run [49459939161](https://github.com/NixMcRetro/GeoCities/actions/runs/49459939161), exact checkout `9b4ea7a69a246bb441a7709e7e4afcfcd4ae0475`, nine tests passed in 1127.998 s; near-ceiling paired v1/v2 230,608,896/201,191,424 B (12.76% reduction), larger 30,019,584/25,169,920 B, dense 210,464,768/179,326,976 B. Full compatibility was still repeating near-ceiling in user-provided live output. Candidate keeps exact fast allowlists, pinned oracle and pinned runtime packages for non-scale, weekly/manual full coverage, and all scale tests. Broad compatibility now invokes a reusable scale matrix (near-ceiling, dense, expanded, larger, other) alongside non-scale discovery; standalone scale remains manual only, removing redundant push/PR execution. Disjoint identity partition, discovery-error and required-method guards, new scale methods default to other; per-job timing and selected IDs, fail-fast false for scale. Local full discovery unchanged. No test assertions, runtime code, resource limits or storage defaults changed. First cumulative sharded CI and elapsed/runtime comparison pending; no speedup or acceptance claim yet. More runner setup and concurrency may increase aggregate billed minutes; hosted queue/variance not controlled.

## Geo34 - Parallel cumulative CI acceptance - 15th December 2026 AEDT

Original [49459939234](https://github.com/NixMcRetro/GeoCities/actions/runs/49459939234) exact checkout `9b4ea7a69a246bb441a7709e7e4afcfcd4ae0475`: 408 tests in 2436.678 s, 406 passed, two existing capability skips, zero failures. Parallel [49463551759](https://github.com/NixMcRetro/GeoCities/actions/runs/49463551759) exact PR merge checkout `dc990f31f111c848b579ff859ce1aa5e8216eac0`, identical tree to `ea90270bf7fd2fb126fb0d0b3dd1421b8d1adc0d`: all six jobs passed, identical 408 distinct test IDs to original log, no duplicates or omissions, same two skips. Workflow elapsed 2464 to 794 s (67.78% lower, 3.10x); summed job elapsed 2461 to 2012 s (18.24% lower). Not controlled host timings or billed minutes. Main fast-forwarded nonforce to the human-attributed candidate after active workflows completed; [PR #2](https://github.com/NixMcRetro/GeoCities/pull/2) reported merged. Independent [main cumulative validation](https://github.com/NixMcRetro/GeoCities/actions/runs/49465686676) must reconcile before further advancement. Main fast catalogue 46/46 and reconstruction 13/13 verified at exact checkout; no default or budget changes.

## Geo35 - Adaptive storage first comparative evidence - 15th December 2026 AEDT

Independent Geo34 main [49465686676](https://github.com/NixMcRetro/GeoCities/actions/runs/49465686676), exact checkout `ea90270bf7fd2fb126fb0d0b3dd1421b8d1adc0d`: 408 distinct test identities, 406 passed, two established capability skips; all six jobs successful, 475 s workflow elapsed. Targeted adaptive [49466847700](https://github.com/NixMcRetro/GeoCities/actions/runs/49466847700), exact checkout `033c4cd0662e2254ad1f5d58cebd8ea36db17ee7`: 47/47 in 5.972 s, no skips or failures. Adaptive v3 remains opt-in; v1 default and canonical protocol 1 unchanged.

First three-layout [larger fixture](https://github.com/NixMcRetro/GeoCities/actions/runs/49467570561/job/152279641221), exact checkout `d75196dd9a49fb8c00390070412390df3ecbd735`, 1/1 in 155.901 s. Same pinned synthetic corpus, 4160 sources, 29824 references, 205824 probes and 12288 missing references. All versions passed independent semantic reparse, identical ordered reference/probe digests, foreign-key integrity and retained publication fixity.

V3 database 16,928,768 B vs v1 30,003,200 B and v2 25,161,728 B (43.58% / 32.72% lower); all postings shared across 80 keys. Full timing, scratch, and caveats: [SQLite catalogue log](SQLITE-CATALOGUE.md#geo35---adaptive-storage-first-comparative-evidence---15th-december-2026-aedt). Cumulative run 49467570561 still active at this checkpoint, four jobs passed; dense and near-ceiling outstanding. Matched sparse/mixed/dense benchmark prepared, unexecuted. V1 remains default, limits and four-workflow architecture unchanged.

## Geo36 - Cumulative capacity acceptance - 15th December 2026 AEDT

[Geo35 cumulative run 49467570561](https://github.com/NixMcRetro/GeoCities/actions/runs/49467570561) completed successfully on exact checkout `d75196dd9a49fb8c00390070412390df3ecbd735`. All six actual checkout and partition logs reconciled against [Geo34 independent main](https://github.com/NixMcRetro/GeoCities/actions/runs/49465686676): 409 selected identities, 409 distinct, no omissions or overlaps, exactly one addition (`test_catalogue_queries.CatalogueQueriesTest.test_adaptive_probe_online_partition`), zero removals. 407 passed, two unchanged capability skips (C/liblzma development header availability and fs-verity), zero failures. Workflow elapsed 837 s; test durations: non-scale 131.530 s, other 147.510 s, larger 155.901 s, expanded 194.993 s, dense 438.074 s, near-ceiling 813.634 s. These results supersede the preceding in-progress checkpoint.

[Near-ceiling job](https://github.com/NixMcRetro/GeoCities/actions/runs/49467570561/job/152279641126): 13,824 sources, 223,488 references, 1,714,176 probes, 92,160 missing references; existing ceilings 14,000 sources and 225,000 references unchanged. V1 dependency SQLite allocation 230,633,472 B, v2 201,207,808 B; identical ordered reference/probe digests and independent semantic verification. Sampled whole-fixture consumption 1,039,671,296 B / 74,585 inodes (filesystem-wide, not hard peaks). Dense job also passed: 204,032 references, 1,558,528 probes, v1/v2 210,464,768/179,326,976 B. No near-ceiling v3 result asserted. Matched sparse/mixed/dense distribution candidate is staged for cumulative execution; 410 expected distinct identities, not yet accepted. V1 remains default, all caps and the four existing workflow definitions unchanged.

## Geo36 - Corrected cumulative and native synthetic acceptance - 15th December 2026 AEDT

Initial distribution run [49476351175](https://github.com/NixMcRetro/GeoCities/actions/runs/49476351175) failed one new test (three subtests): source-directory protection correctly refused overlapping synthetic archive and reconstruction directories. All existing tests passed or retained their two capability skips. Fixture-only correction `746575d8b7fcfca26adb384cc02472356d6dcdd3` separated source directories without weakening protection. [Corrected cumulative run 49478881005](https://github.com/NixMcRetro/GeoCities/actions/runs/49478881005) passed all six partitions at that exact checkout: 410 distinct test identities, 408 passed, two existing capability skips, no failures, omissions or duplicates. Relative to the initial distribution run no identities changed. Non-scale 235.143 s, other 98.682 s, larger 88.221 s, expanded 194.383 s, dense 604.021 s, near-ceiling 472.414 s.

Operator-reported native synthetic runs on the same pinned source tree, Ubuntu 26.04.1 LTS x86-64, Python 3.14.4 and SQLite 3.46.1, passed four selected methods. All 16 paired measurements matched corrected hosted logical and physical database allocation, per-object allocated bytes and ordered probe digests. Within each run the reference digests matched across versions; independently generated archive identities differ between runs. Native evidence is operator-supplied; no independent remote log reopening. Not full native suite, original archive ingestion, representative native distribution, or production acceptance.

| Synthetic profile | Sources | References | Probes | V1 bytes | V2 bytes | V3 bytes | Native test seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sparse | 256 | 2048 | 16384 | 2211840 | 1974272 | 1986560 | 12.192 (all three distributions) |
| Mixed | 256 | 2048 | 16384 | 2199552 | 1961984 | 1609728 | included above |
| Dense distribution | 256 | 2048 | 16384 | 2236416 | 1998848 | 1196032 | included above |
| Larger | 4160 | 29824 | 205824 | 30003200 | 25161728 | 16928768 | 185.418 |
| Dense capacity | 13312 | 204032 | 1558528 | 210489344 | 179335168 | not tested | 808.983 |
| Near-ceiling | 13824 | 223488 | 1714176 | 230633472 | 201207808 | not tested | 863.743 |

Native near-ceiling V1/V2 renewal 93.633/94.032 s, verified open 0.137/0.901 s, ordered probe traversal 9.825/9.610 s. Process lifetime peak RSS 161432 KiB; whole-fixture sampled consumption 1039695872 B and 74581 inodes; sampled renewal consumption 242401280/212975616 B. V1 zero freelist/unattributed bytes. Sequential versions, uncontrolled host/cache effects and filesystem-wide sampled deltas, not hard resource bounds. V1 default, third-posting promotion threshold, canonical protocol 1, four workflows and existing caps unchanged. Next evaluate paired dbstat payload/unused/freelist attribution and V3 at existing dense/near-ceiling profiles, with no source-preservation or independent verification relaxation. No native archive ingestion or deployment authority.

## Geo36 - Higher-capacity adaptive storage acceptance - 15th December 2026 AEDT

[Cumulative run 49533613543](https://github.com/NixMcRetro/GeoCities/actions/runs/49533613543) passed all six partitions at exact checkout `ed9ea60e94165976607ad126cab8b8d17ed5d79f`: 410 distinct test identities, 408 passed, two established capability skips, zero failures, no omitted, added or duplicated partition identities against the prior accepted run. Non-scale 132.090 s, other 98.882 s, larger 88.047 s, expanded 177.372 s, dense 484.727 s, near-ceiling 537.224 s. All 18 paired storage measurements passed; no new production code, workflow, default, threshold, protocol or ceiling changes.

| Profile | References | V1 bytes | V2 bytes | V3 bytes | V3 saving vs V2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dense capacity | 204032 | 210489344 | 179335168 | 117448704 | 34.51% |
| Near-ceiling | 223488 | 230608896 | 201191424 | 133017600 | 33.89% |

[Dense job](https://github.com/NixMcRetro/GeoCities/actions/runs/49533613543/job/152504050846): 13312 sources, 1558528 probes. [Near-ceiling job](https://github.com/NixMcRetro/GeoCities/actions/runs/49533613543/job/152504050760): 13824 sources, 1714176 probes. Each V3 has 80 shared keys and zero direct postings. Ordered reference/probe parity, independent semantic verification, FK and retained tree fixity passed within each matched run. Near-ceiling V1/V2 allocations differ from preceding run by 24576/16384 B respectively, in index allocation; no cross-run reference identity or exact allocation equality claim. V3 reductions against contemporaneous V1 44.20%/42.32%. Dense V1/V2/V3 renewal seconds 46.482/46.769/49.856; near-ceiling 52.165/52.347/56.086. Dense sampled renewal consumption 221818880/190664704/128745472 B; near-ceiling 242376704/212959232/144785408 B, five inodes each. Sequential uncontrolled cache/host, not hard peaks.

Expanded page accounting: all 18 comparisons have zero freelist and residual other-page bytes. Dense payload bytes 187377671/159688608/103534051, unused bytes 14935240/11580535/6029369. Near-ceiling payload 206495733/176165082/114395421, unused 15140968/16155804/9950802. Larger payload 26500082/22462919/15048010, unused 2371829/1584564/790066. Sparse V3 12288 B penalty is three additional empty B-tree pages, not a reason to complicate the format. Savings primarily reflect encoded payload reduction. V3 remains opt-in; native higher-capacity V3 replay outstanding, no extrapolation to original archives, no increase in limits or default/threshold changes. Existing four workflows preserved.
