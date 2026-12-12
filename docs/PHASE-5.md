# Phase 5 - bounded archive streaming

13th December 2026. Original-source-first, synthetic only. No extraction to a filesystem, execution, network access, or real archive access.

## Phase 5A: strict USTAR inventory

The standard-library `tar_stream.inventory_ustar` accepts a caller-provided binary sequential stream at its beginning and an exact pinned v1 expected manifest. Only a single-file TAR with an expected SHA-256 and explicit byte length is accepted. SHA-256 and optional MD5 cover every stream byte, including header, padding and end blocks; no result is returned until the digest and exact EOF match. Historical-comparison role is retained, never promoted. This is an inventory adapter, not content storage, extraction, or proof of provenance. The caller supplies the stream; no filesystem opens, writes, callbacks or partial results. No checkpointing inside an archive; restart from its beginning.

Strict subset: POSIX USTAR regular files and directories only. Preserve raw 512-byte header, raw name/prefix-derived path, exact case and byte spelling, ordinal, header and payload offsets, size, seconds-resolution mtime and payload SHA-256. Duplicate occurrences and file/directory path collisions are not collapsed. Reject unsafe paths, links, devices, special types, sparse, GNU/PAX extensions, base-256 numeric size/mtime, malformed headers/checksums, nonzero padding and trailing data, missing two zero end blocks, unexpected EOF, and budget overrun. Directory names may retain a trailing slash; exactly one is removed only for path validation. Other header fields are retained as raw bytes, not interpreted. No claim of universal TAR compatibility. Non-UTF-8 bytes are deliberately retained without decoding. No compressed or segmented input adapter yet.

Hard cap 64 MiB stream bytes, 10,000 members; defaults 8 MiB/member and 32 MiB aggregate payload, configurable within stream cap. Reads request at most 64 KiB, plus one EOF probe; records are bounded in-memory, not a constant-memory index. The cap is logical input size, not RSS or physical disk measurement. Eight synthetic tests added; CI pending at authoring. Test byte-level duplicates, short reads, pin mismatch, paths/types, malformed headers, truncation, limits and empty archive.

## Next gates

- Validate the new actual CI log, then strengthen USTAR interoperability against generated standard-library fixtures and boundary cases.
- Compressed TAR: independent compressed-byte and expanded-byte caps, verify complete compressed stream and reject unexpected concatenation/trailing data; replay from safe boundaries after interruption.
- ZIP: preserve raw filename bytes and flags, duplicate members, enforce size/CRC/fixity and validate local/central consistency. No extraction.
- Nested archives: explicit lineage and cumulative depth/member/expanded-byte budgets.
- Multipart/solid 7z: reviewed dependency, exact order and fixity, bounded memory and staging; no assumed cheap random access.
- Derived publication: atomic and resumable content/object plus occurrence records, fail closed on partial archive failure. Compare SQLite shards, packed, WARC and ext4 before choosing storage.

No real archive, hardware, SSD or service access without explicit approval. Do not run legacy scripts or archived web code. Rebuild v5 is independent comparison only; no final backend selected.

Follow-up interoperability fixture uses Python's standard-library USTAR writer with a split name/prefix, non-UTF-8 byte, duplicate members, directory and block padding. Another test proves invalid manifest pin, absent archive SHA-256, missing archive ID and excessive claimed size are rejected before a source read. Two additional tests; CI pending.
