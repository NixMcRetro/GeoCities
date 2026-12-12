# Phase 4 - original-source-first reconstruction

13th December 2026. Originals are the authoritative captured material, subject to fixity and provenance checks. Rebuild v5 is an immutable historical comparison dataset only; never a production base, automatic fallback or source of approved rules. No backend selected. Ubuntu Server 26.04.1 x86-64 only.

## First synthetic implementation

The standard-library source_inventory module separates metadata-only discovery, filename-based format hints, path-qualified multipart grouping and explicit per-volume verification. 7z numbering starts at 1, split uncompressed TAR at 0; contiguous observed numbering cannot prove the final volume exists. Unknown formats remain visible. Case and raw filesystem bytes are retained. Directory and file symlinks are not followed; special files are not read. Entry/depth and hashing limits fail closed. SHA-256 and optional legacy MD5 are reported separately from expected checksums; matching historical MD5 is not modern authentication. No checksum match means no verified source identity.

This is a synthetic-only library pilot, not a production CLI. Discovery is capped at 20,000 entries, retains results in memory and does not hash implicitly. Verification reads one explicitly selected file with a default 64 MiB budget; no archive parser or extraction is invoked. The caller must use a stable, independently protected read-only source mount for real data; ordinary read-only file opens may update atime and do not prevent concurrent mount or directory replacement. The before/after checks detect many but not all races. A bounded explicit expected-path-set comparison reports missing, extra regular files, wrong-type paths and present entries, without asserting manifest provenance. No manifest import, archive format signature validation, torrent piece verification, durable resume, or real data access is implemented. Do not use on actual collections without approval.

## Next gates

1. Versioned expected-volume manifest with evidence identity, collection and archive IDs, expected counts and lengths, missing/extra/conflicting records, pinned SHA-256 and historical checksum algorithm/value; separate observed metadata from claims. Parse publisher XML and torrent metadata as untrusted bounded input, without fetching content.
2. Durable per-volume inventory checkpoints and read-only preflight. Only resume against a validated stable source identity. Never silently trust a stale hash.
3. Format-specific synthetic adapters: 7z multipart and solid streams, ZIP, compressed TAR, nested archives. Stream to bounded derived storage, retain ordinal and raw archive member identity, preserve duplicates and timestamps; fail closed on unsupported extensions, links and special records. Compressed streams may need replay from an earlier safe boundary; no assumed cheap seek.
4. Compare bounded SQLite shards, packed objects, WARC and conventional ext4, including interruption and temporary-space costs. Optional segmented TAR offset index for independent historical comparison only.
5. Compare independently reconstructed and historical occurrence sets by exact logical identity, digest, timestamps and provenance; report differences and ambiguity, never automatically apply historical changes.

Run the existing test discovery in disposable fixture environments only. No historical scripts, archived web content, private evidence, hardware access or real source files are required. CI results must be verified separately.

## Expected-volume claim format v1

The new `source_manifest` module accepts bounded UTF-8 JSON bytes (16 MiB,
20,000 total volume claims, 4,096 raw bytes per path), rejects duplicate JSON
keys, duplicate paths/archive IDs/evidence IDs, unknown references, malformed
digests, unsafe paths, inconsistent part numbers, missing internal or final
parts relative to the declared count, mixed stems and unsupported formats.
A collection has an explicit original or historical-comparison role. Each
archive and volume points to an evidence ID, and evidence records pin the
SHA-256 of their source metadata. Exact input bytes are hashed to identify the
manifest version. Paths are canonical base64 of raw relative bytes, not decoded
or case-folded; ordinals are zero for single-file and split TAR, one-based for
7z volumes. Sizes are expected lengths; SHA-256 and MD5 are independent optional
claims. No claim is authenticated by this schema. A correct count does not
establish that the claimed collection is complete.

Metadata comparison reports missing, extra, wrong-type and wrong-size entries
separately from size matches. Explicit single-volume verification uses the
existing bounded reader and carries the manifest, collection and archive
identity and dataset role into its report; even a hash match does not establish
publisher provenance. This is a library pilot for synthetic fixtures, not a
production CLI, persistent checkpoint store or metadata parser. Publisher
XML and torrent metadata imports, independent provenance validation, and
durable resume remain next. Never import a private real manifest into Git.

Eight additional synthetic tests cover the claim model. CI must be inspected
before reporting their results. No real data or hardware access.
