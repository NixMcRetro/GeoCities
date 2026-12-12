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
