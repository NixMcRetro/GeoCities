# Geo16 - native four-backend benchmark

**Status note (15th December 2026 AEDT):** Historical operator-reported bounded measurements, not current N100 capacity or native ingestion readiness. No new hardware action authorised. See [Current Project Status](CURRENT-STATUS.md) for controlling operational status. Dated entries below are preserved evidence, not current branch or approval instructions.

13th December 2026 AEDT. Phase 5E, synthetic only. Operator-reported terminal summary, not independent access to native artifacts.


Operator-supplied complete terminal summary reports NATIVE_FOUR_BACKEND_BENCHMARK_PASS and GEO15_BENCHMARK_TRIAL_COMPLETE; service/log exit 0, collected not-found/inactive. Pinned native commit d94112d68460500607cdf84520e8c182dd68eddc / tree 7f18020ba960f9bc9b1442dc85b0f96fcf94aa9a verified before/after (141 files, 1789650 bytes). Three fresh-process repetitions of three existing methods: 60.595/60.640/60.949 s, nine executions (three distinct methods, overlap with earlier baseline not yet reconciled); twelve backend/profile summary records, all reported assertions passed. Raw manifests and raw log digests not independently read; wrapper-reported matched pins, not separate attestation. Kernel 7.0.0-44-generic, Python 3.14.4, SQLite 3.46.1. Service 183.314 s, CPU 170.943 s, reported memory peak 66M/swap 0B; cpu.max 100000 100000, memory.max 268435456, swap 0, pids.max 16; all terminal memory and pids events zero. No scratch quota or hostile-worker proof. Raw evidence retained privately. 

Closure commit CI [49093919129 / 151016435395](https://github.com/NixMcRetro/GeoCities/actions/runs/49093919129/job/151016435395) actual logs independently checked: checkout exactly 6a65eefaba07439991413dfefc2314690404c7a7, 305 tests in 116.488 s, 303 pass, two explicit capability skips (existing C toolchain/header and fs-verity), no failures/ResourceWarnings. Process-exit/publication tests passed; exact individual boundary/fault case totals not separately recounted here.

Packed lowest persistent allocation, fastest median raw writes, ordinal p95, and temporal/full/compact publication across all three profiles; higher-level query latency broadly similar. No backend chosen, no cold-cache or corpus extrapolation. Phase 5E remains active. Preserve earlier memory STOP and scratch uid_map EPERM STOP, fs-verity BLOCKED. Next reconcile detailed raw benchmark evidence if needed, review current decoder interfaces and design integration with atomic placement, protected controls, watchdog, resource accounting, fail-closed cleanup/publication; separately approved disposable guest plan for scratch quotas and verity, not N100 policy changes. Complete accumulated historical line-by-line review remains outstanding. No new native commands, original data, protected branches, production choice, Phase 5F or merge.


## Median measurements

192 occurrences per profile, fixed backend order, three fresh processes; warm repeated requests. Allocation bytes, write/publication milliseconds, p95 microseconds. All allocation ranges equal their medians across repetitions.

| Profile | Backend | Storage B | Write ms | Ordinal p95 us | Temporal B | Temporal publish ms | Temporal p95 us | Full B | Full publish ms | Compact B | Compact publish ms | Cohort p95 us |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| block-boundary | filesystem | 1110016 | 315.915 | 23.809 | 1601536 | 598.947 | 129.539 | 1601536 | 596.723 | 1269760 | 860.413 | 74.133 |
| block-boundary | packed | 978944 | 5.628 | 15.816 | 1449984 | 262.126 | 130.661 | 1449984 | 260.678 | 1114112 | 528.711 | 73.751 |
| block-boundary | sqlite-shards | 1032192 | 20.777 | 37.164 | 1519616 | 294.688 | 128.642 | 1519616 | 291.393 | 1171456 | 556.588 | 74.458 |
| block-boundary | warc | 1044480 | 9.241 | 37.138 | 1515520 | 274.169 | 128.313 | 1515520 | 278.353 | 1179648 | 537.957 | 74.051 |
| mixed | filesystem | 1830912 | 312.561 | 38.180 | 2326528 | 516.223 | 117.675 | 2326528 | 509.766 | 2011136 | 685.861 | 56.143 |
| mixed | packed | 1552384 | 7.360 | 30.047 | 2027520 | 176.817 | 118.149 | 2027520 | 176.700 | 1708032 | 353.160 | 56.758 |
| mixed | sqlite-shards | 1585152 | 22.745 | 42.695 | 2080768 | 210.753 | 117.719 | 2080768 | 219.002 | 1744896 | 377.708 | 56.152 |
| mixed | warc | 1613824 | 10.657 | 64.849 | 2088960 | 189.119 | 116.857 | 2088960 | 190.705 | 1769472 | 365.448 | 56.491 |
| tiny | filesystem | 716800 | 300.007 | 19.650 | 1204224 | 1485.870 | 300.397 | 1204224 | 1484.969 | 872448 | 2945.161 | 394.165 |
| tiny | packed | 114688 | 3.979 | 4.103 | 585728 | 1156.363 | 297.612 | 585728 | 1155.278 | 249856 | 2617.801 | 393.473 |
| tiny | sqlite-shards | 131072 | 18.380 | 18.870 | 663552 | 1186.473 | 299.795 | 663552 | 1182.708 | 266240 | 2654.011 | 392.331 |
| tiny | warc | 176128 | 6.508 | 21.250 | 647168 | 1160.687 | 300.137 | 647168 | 1161.008 | 311296 | 2625.757 | 392.231 |

Packed storage-only allocation reductions vs filesystem: 11.81%, 15.21%, 84.00%; full layout reductions 9.46%, 12.85%, 51.36%; compact reductions 12.26%, 15.07%, 71.36%. Raw write median ratios filesystem/packed 56.13x, 42.47x, 75.40x; full publication ratios 2.29x, 2.88x, 1.29x; compact publication ratios 1.63x, 1.94x, 1.13x. Do not equate raw writes with full publication. Packed block-boundary ordinal p95 min/median/max 15.764/15.816/26.570 us (overlaps filesystem range 23.755–23.893 us); three observations insufficient for confidence intervals. Maximum full publish range/median 4.22%, compact 2.24%; warm ordinal range/median up to 68.32%. Query latencies overlap or differ little, not universal packed win.

## Boundaries

Fixed order, no cache flush, tiny synthetic workload, no measured production write amplification, inode counts, transient journal/temporary peaks or physical durability in this summary. Different backend sync paths and metadata costs; no equivalence of physical durability inferred. No original archive access, no automatic rerun, no production backend or Phase 5F selection. Retain private raw min/median/max, pins and logs for audit. Earlier STOP evidence remains distinct.


## Geo16 retained benchmark evidence reconciliation PASS - 13th December 2026 AEDT

Operator read-only SHA-256 check returned OK for all eight retained artifacts and GEO16_RETAINED_EVIDENCE_VERIFIED. Independently parsed complete pasted summary and reproduced its exact SHA-256 6fd540664990d0fdc30e051a45f07d413166d6e2f0a575aa276b564fd4d7ddf5 (JSON bytes without terminal-added newline). Recomputed all 396 min/median/max values (12 backend/profile combinations x 11 metrics x three statistics), all exact at reported precision. All 36 backend/profile/repetition records per stage agree on 192 occurrences, 384 requests and respective payload/retrieved bytes; all 108 ordinal verification flags true (41472 requests), plus 27648 temporal/cohort requests reported. Storage and temporal manifest digests are distinct per profile and stable across all four backends and three repetitions, with temporal digests matching the three recorded manifest_pins entries. Normalised records expose ordinal verification and matched layouts, not separate manifest digest fields. No raw repetition log contents supplied; their checksum verification is operator-reported, not an independent rehash by Chat. No rerun.

| Profile | Payload B | Storage manifest SHA-256 | Temporal manifest SHA-256 |
| --- | ---: | --- | --- |
| block-boundary | 917472 | 556b2371b2318acb7ae19163fa872dfe7dc1728ad7c82fb65467820cf0b03d0e | 870c45dff4e324780b2befe9519b7596fbab5dd30d10b0ee8d9a2f92f1973164 |
| mixed | 1487592 | 48f7819c714969957073e6ecf07d9fc1ca14e64509f06914fbbb7154e5923347 | 832eefe94157fc67361f7b68359179e3d6732ac4c169cdd06b15b1a8f20c35db |
| tiny | 54176 | 82131bf193447a3cf5e35b9f660354ff5d558d74100a8a33e2b0ea75b4d79c6a | eff5944e4d2caca8c802e8f2cfa533712fb55ffaca16edc7089ba4bac54e70ff |

Raw storage: filesystem 193 regular files plus one directory; each alternative two files plus one directory. Full/compact published layouts: 197 unique files versus six per alternative, all profiles/repetitions. These file counts are not total filesystem inode consumption. Compact index allocated 98304/106496/98304 bytes; compact manifests 22197/33256/20469 bytes (block-boundary/mixed/tiny). Packed remains empirical frontrunner, no production choice. Prior statement that summary lacked file counts superseded by this detailed evidence; transient peak allocation, physical durability, complete hostile-worker isolation, scratch quota and fs-verity remain unresolved. Native benchmark accepted within synthetic scope, three distinct benchmark methods (overlap with previous 44 not yet independently reconciled). Historical line-by-line documentation review still incomplete.

Actual documentation CI [49094294251 / 151017618519](https://github.com/NixMcRetro/GeoCities/actions/runs/49094294251/job/151017618519) independently inspected: checkout aa078b83071da525ad82301593fd2125f69217fc, 305 tests in 186.627 s, 303 pass, two explicit capability skips, zero failures/ResourceWarnings. New documentation CI pending. Next review existing decoder interfaces and design integration, no new native runs or policy changes; separately approved guest plan remains required. Phase 5E active, PR draft/unmerged.
