# Geo16 - native four-backend benchmark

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
