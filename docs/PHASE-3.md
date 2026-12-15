# Phase 3 - synthetic policy and storage prototype

**Status note (15th December 2026 AEDT):** Historical synthetic policy and storage experiments; no final backend selection. Current catalogue trials are separate bounded evidence. See [Current Project Status](CURRENT-STATUS.md) for controlling operational status. Dated entries below are preserved evidence, not current branch or approval instructions.

13th December 2026. Review only; no archive access, machine changes or storage
selection. See [historical evidence](HISTORICAL-RULES.md) and [benchmark plan](BENCHMARK-PLAN.md).

The initial typed catalogue in `geocities_rebuild/policy.py` contains five
candidate policies with branch/script/line and comment locators. The pinned
registry provides commit and blob identity. All candidates remain
review_required; this is not exhaustive adjudication of the 1,993 records.
Comment locators were inspected in the pinned sources, but runtime validation
checks reference existence and comment bounds, not comment text. No alias is
applied automatically. Exact synthetic request parsing keeps raw bytes, path
case, hostname identity, and query distinctions; encoded slash and traversal
are rejected. Yahoo IDs, index selection and recursive subtree equivalence
remain open for full resolver implementation.

Run from a disposable development environment:

    python3 -m unittest discover -s tests -v
    python3 -m geocities_rebuild.storage_benchmark

The standard-library generator is deterministic, with a hard 10,000-occurrence
and 64 MiB aggregate occurrence-payload cap. Both backends share a SQLite
occurrence catalogue, exact BLOB path/query index, and SHA-256 object identity.
Loose files use sharded names, fsync and atomic publication; SQLite BLOBs
use transactions and FULL synchronous rollback journalling. Each synthetic
benchmark runs in separate subprocesses and private temporary directories.
An abrupt process exit during a transaction is followed by idempotent resume
and complete fixity/metadata verification. This is not a power-loss test,
concurrent-writer implementation, or production archive importer.

CI prints PHASE3_BENCHMARK JSON for each backend. Metrics include manifest
digest, occurrence/unique bytes, post-close allocated/logical bytes and inode
count, ingest seconds, warm exact lookup and random read p50/p95, sequential
read time, Linux peak RSS (including corpus), integrity and crash/restart.
Single run per backend; no cold-cache controls, transient disk high-water,
fallback resolver timing, full filesystem/hardware metadata or sharding yet.
No performance claims until logs are read. CI is not an N100 measurement.
Packed storage, WARC, and conventional ext4 remain comparison candidates.

## First verified results - 13th December 2026

Tested commit: 75beba9d8627ac71913922ef66d0865fd1927b33.
[CI run 48980575837](https://github.com/NixMcRetro/GeoCities/actions/runs/48980575837):
both Ubuntu jobs completed successfully, 22 tests each. The two job logs
recorded the following single-run measurements (not N100 results).
Manifest SHA-256: b6f9359e71f79da04bccef3b324c2fa5105ed973fb6ba4b4735011fded9aa891.
Seed 42; 10,000 occurrences; 3,333 unique objects; 54,481,664 occurrence
payload bytes; 18,160,512 unique payload bytes.

| Metric | 24.04 loose | 24.04 BLOB | 26.04 loose | 26.04 BLOB |
|---|---:|---:|---:|---:|
| Allocated bytes | 28,237,824 | 21,475,328 | 28,241,920 | 21,475,328 |
| Logical file bytes | 20,777,856 | 21,467,136 | 20,777,856 | 21,467,136 |
| Inodes (incl. root/directories) | 3,592 | 2 | 3,592 | 2 |
| Ingest seconds | 4.513774 | 0.532993 | 1.704195 | 0.197944 |
| Occurrences/s | 2215.44 | 18761.99 | 5867.87 | 50519.33 |
| Warm exact lookup p50 (us) | 152.984 | 151.366 | 111.692 | 116.828 |
| Warm exact lookup p95 (us) | 169.533 | 169.503 | 131.810 | 135.819 |
| Random payload read p50 (us) | 33.205 | 16.855 | 13.340 | 8.266 |
| Random payload read p95 (us) | 41.111 | 22.764 | 18.157 | 11.939 |
| Sequential read seconds | 0.271737 | 0.141200 | 0.121885 | 0.063008 |
| Peak RSS (KiB) | 56,428 | 55,424 | 58,952 | 57,684 |
| Integrity | pass | pass | pass | pass |
| Process interruption / resume | pass | pass | pass | pass |

24.04: Python 3.12.3, SQLite 3.45.1, Linux 7.0.0-1020-azure.
26.04: Python 3.14.4, SQLite 3.46.1, Linux 7.0.0-1018-aws.
Do not compare absolute performance across runners as a controlled OS experiment.
The BLOB backend used approximately 24% less allocated space and ingested
approximately 8.5x as quickly within each runner; logical file bytes were
slightly higher for BLOB. Both retain identical occurrences and payloads.
These results are specific to this skewed, synthetic small-file workload
(14 repeated path templates, controlled duplicates, full durability settings).
No inference about actual collection deduplication, native ext4, SSD wear,
power loss, or full-scale capacity is justified. The catalogue is not a
production URL resolver: source member path and replay key need separate
fields, original host spelling needs separate retention, and alias,
index classification, and symlink/subtree adjudication remain unresolved.

Next: broaden corpus profiles and key distributions, repeat trials, capture
transient journal/temporary high-water, test missing/corrupt objects and
interruption boundaries, then compare packed objects, WARC, and conventional
ext4. No architecture selection or real-corpus trial yet.

## Platform scope decision - 13th December 2026

The user selected Ubuntu Server 26.04.1 LTS as the sole target. Future CI
and benchmark work target Ubuntu 26.04 only. Earlier Ubuntu 24.04 metrics
above are historical evidence, not an ongoing compatibility requirement.
The hosted runner OS is separate from the test container.

## Extended synthetic comparison - 13th December 2026

Four bounded profiles (collision-heavy, mostly-unique, tiny, mixed-media)
exercise controlled duplicate ratios and more varied URL keys. Each profile
is independently capped at 10,000 occurrences and 64 MiB aggregate payload.
Original source member bytes and archive identity are now separate from replay
path/query; original host spelling is retained alongside the normalised key.
The manifest digest changes because of the expanded provenance schema.

A third backend uses append-only packed bytes with SHA-256 indexed offsets in
the shared SQLite catalogue. Each append is synced before publishing metadata;
uncommitted bytes are retained and measured after restart, not silently
reclaimed. All stores are single-writer synthetic prototypes. Sampled allocated
DB/journal bytes immediately before commit are a lower bound on transient
usage, not an exhaustive temporary-space high-water. No native ext4 or N100
measurement, WARC, sharding, or production resolver yet. Run a profile via
`python3 -m geocities_rebuild.storage_benchmark --profile mixed-media`.
CI results must be inspected before performance claims.

## Verified extended results - 13th December 2026

Tested commit 92bbfd7a8cb5bc701480b2583d33a87a55bbf29a; [Ubuntu 26.04 CI run 48981626455](https://github.com/NixMcRetro/GeoCities/actions/runs/48981626455) passed 24 tests in 48.148 s. Python 3.14.4, SQLite 3.46.1, Linux 7.0.0-1018-aws. All 12 combinations passed full fixity and interrupted-process recovery; each verified 250 committed occurrences before resume. Manifest digests match within each profile. Full raw diagnostic JSON remains in the CI log.

| Profile | Backend | Allocated B | Logical B | Inodes | Ingest s | Exact p50 us | Payload p50 us | Sampled DB+journal B |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| collision-heavy | loose | 29339648 | 21875584 | 3592 | 1.707 | 170.15 | 16.00 | 4087808 |
| collision-heavy | blob | 22568960 | 22564864 | 2 | 0.207 | 169.41 | 10.11 | 22933504 |
| collision-heavy | packed | 21901312 | 21891968 | 3 | 0.805 | 174.74 | 30.97 | 4104192 |
| mostly-unique | loose | 72871936 | 54522880 | 9259 | 3.838 | 7.84 | 12.05 | 5656576 |
| mostly-unique | blob | 56385536 | 56377344 | 2 | 0.233 | 7.40 | 7.13 | 56385536 |
| mostly-unique | packed | 54579200 | 54563840 | 3 | 1.635 | 8.07 | 25.19 | 5693440 |
| tiny | loose | 26349568 | 6796800 | 5259 | 2.213 | 7.40 | 11.44 | 4816896 |
| tiny | blob | 7168000 | 7163904 | 2 | 0.137 | 7.07 | 6.13 | 7168000 |
| tiny | packed | 6815744 | 6809088 | 3 | 0.777 | 7.85 | 15.88 | 4829184 |
| mixed-media | loose | 62476288 | 47317120 | 7759 | 3.228 | 7.71 | 11.91 | 5206016 |
| mixed-media | blob | 48951296 | 48947200 | 2 | 0.245 | 7.44 | 6.98 | 48951296 |
| mixed-media | packed | 47362048 | 47349888 | 3 | 1.393 | 8.32 | 22.81 | 5242880 |

Profile manifest digests and payloads:
- collision-heavy: 54481664 occurrence bytes, 18160512 unique bytes; 110d39b6548016a4230e56a67d00f437e8d2297d6a85d728922b56063ef70429.
- mostly-unique: 54528000 occurrence bytes, 49075200 unique bytes; 8259564e768a906ea81a75682b7a8b110a70dfb3c6a7c21badcc1c860d53864a.
- tiny: 3968000 occurrence bytes, 1984000 unique bytes; f00e9430414f48034e40415b80845573f001ade95708e5b2a68217fff885ece5.
- mixed-media: 56153600 occurrence bytes, 42115200 unique bytes; 8a150190f347fc48c818de847d6d4b3e59fedf8a96671996f1b01316b12893d0.

Packed recovery unreferenced tail bytes: collision-heavy 54656; mostly-unique 54656; tiny 4032; mixed-media 30080. Packed storage used the least allocated bytes in all four profiles; BLOB was fastest for ingestion and warm random payload reads. These are single-run container observations, not native ext4 or N100 measurements. The packed implementation opens and syncs per object; no optimisation claims. Repeated crashes could accumulate unreferenced pack bytes; safe reclamation is unresolved. No backend selected. True temporary-space high-water, repeat trials, bounded shards, WARC, ext4, historical alias adjudication and all real-data gates remain open.
