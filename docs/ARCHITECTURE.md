# Reconstruction architecture and research

Checkpoint: 13th December 2026. Design proposals, not implemented features.
Sole target: Ubuntu Server 26.04.1 LTS (x86-64), with Ubuntu 26.04 container CI.
Deployment is private/local-only; Apache is preferred, not mandatory. The
repository is software only, not a public archive mirror.

## Preservation contract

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

## URL resolution (hypotheses to test)

- Hostnames are case-insensitive; paths must not be globally lowercased.
- Exact path/byte match first, then documented neighbourhood and Yahoo ID
  aliases, then evidence-supported case fallback. Multiple distinct candidates
  must produce a deterministic, documented ambiguity result, not a silent guess.
- Preserve percent-encoding and query semantics; distinguish literal '?' in an
  archived filename from the HTTP query separator. Test encoded separators,
  non-UTF-8 paths, trailing slash/index selection, nested directory case and loops.
- Treat server-generated indexes and tracking files as classifications, not
  deletion targets. Preserve historic symlink relationships as metadata.
- Derive golden fixtures from historical worklogs and both legacy branches;
  validate behaviour rather than blindly translating shell commands.

## Candidate storage design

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

## Serving

Prototype Apache static serving with case-only mod_speling versus a small
indexed resolver behind Apache (Unix socket or loopback). No open proxy,
public exposure, live-resource fetching, PHP/CGI execution or writable archive
mounts. Archived HTML/JS is untrusted even on a LAN: isolate browsing origins
from administration, offer a safe default mode, and prevent live-network
requests using browser/network isolation rather than relying solely on CSP.
Keep original payloads and optional rewritten presentation separate.

## Research references and questions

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

## Next gate

Complete the script-by-script audit of 2022-archived and WIP-Ubuntu-22.04;
map every operation to a replacement or justified retirement. Build synthetic
fixtures and storage benchmarks in CI before accessing real source data.
Hardware availability, source checksums, archive formats, expanded size and
backup capacity remain unverified. No machine changes or real-corpus trial
without explicit approval. The November handover is historical; its hardware
allocation snapshot must be rechecked, not assumed current.

## Phase 5 streaming boundary - 13th December 2026

The first strict USTAR adapter inventories caller-supplied sequential bytes against a pinned expected single-file TAR claim, preserving raw headers and duplicate occurrences. It returns only after complete stream fixity and EOF validation. No payload publication or replay backend. See [Phase 5](PHASE-5.md) for strict format subset, byte/member limits and later compressed, multipart, nested and durable publication gates. No real data authorised.
