# Phase 3 - synthetic policy and storage prototype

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
