# 🔍 GEO55: Offline External Archival Evidence Pilot (Aggregate Report)

2nd January 2027. This is a privacy-safe aggregate record. Raw index files,
target identifiers, detailed evidence rows, conflict lists and owner-generated
NAS inventory JSON remain private outside Git.

## Scope and Invariants

- No real M0 to M4, Stage A, Stage A2, holdout evaluation or scoring was executed.
- Frozen Phase 0 inputs, the 200-target sample, truth labels and Stage A
  configuration were not modified.
- No private target strings were sent to external services; lookup was offline.
- No individual matched payload was fetched.
- No infrastructure, service, NAS mount, USB transfer, package installation or
  Mainframe change was performed. External archival content is treated as
  untrusted data.

## 1. Arquivo.pt GeoCities CDXJ Source

- Official source: <https://arquivo.pt/datasets/cdxj/Geocities.cdxj>
- Retrieved 2nd January 2027 through the N100 research environment after metadata,
  terms, storage and resource preflight.
- Published directory metadata: 2022-12-04, approximately 5.8 GiB; HTTP
  `Content-Length` **6,261,558,739** bytes, supports byte ranges.
- No official checksum endpoint was listed; only HTTP ETag/Last-Modified were
  published. Local SHA-256 verified independently:
  `5e5f302cc5e873bbddc82b8a24c1ea379e766d3026f31ee9ee99b50554407dc2`.
- Acquisition was resumable via HTTP ranges: initial 560 s attempt captured a
  161,431,552-byte prefix; 16 workers completed the remaining 6,100,127,187
  bytes (91 chunks) in 1,381.374 s; whole wall approximately 34 min including
  retry/resume. Final source is stored read-only privately on Samsung.
- Arquivo.pt Terms and Conditions permit free educational/scientific/research
  access; commercial use and redistribution/forwarding are restricted. Used
  privately for preservation research.
- Lineage: Arquivo.pt reports ~280 GB WARC.gz, ~35M files, 2009-04-24 to
  2010-10-13; its published workflow unzips GeoCities directories and creates
  merged WARC files with folder-derived timestamps. Sample WARC filenames are
  `geocities-merged-*.warc.gz`. It likely overlaps Archive Team/OoCities/rescue
  copies; independence is not established.
- Upstream maintained tooling reviewed: `arquivo/replay-cdxj-indexing-tools`
  v1.8.0 (GPL-3.0) provides `cdxj-search`. Local installation was unavailable
  and package installation was excluded; the bounded pilot used existing GNU
  grep and Python standard library only.

## 2. Offline Lookup of the Frozen 200-Target Sample

Exact raw URLs were searched first; historically motivated variants and
case-insensitive lookup were separate stages. All matches are candidate indices
with payload unverified and no identity confirmation.

### Coverage

| Result | Targets | Records/rows |
| --- | ---: | ---: |
| Exact URL hit | 37 / 200 | 60 records |
| Variant hit | 17 / 200 | 50 records |
| Variant-only hit | 2 / 200 | included above |
| Any hit | **39 / 200** | **110 rows** |
| No hit in this index | **161 / 200** | None |

- **98 unique source records**, **69 unique matched URLs**, **60 unique archive
  digests**, **43 unique WARC filenames**, **98 unique capture locators**.
- 15 targets have both exact and variant candidates; 2 are variant-only.
- 36 evidence rows are `warc/revisit` records and require later dereference;
  MIME counts: 51 `text/html`, 36 `warc/revisit`, 17 `image/gif`, 4
  `image/jpeg`, 2 `audio/midi`.

### Separately Recorded Variant Rules

| Rule | Targets defined | Targets hit | Rows |
| --- | ---: | ---: | ---: |
| `directory_index_html` | 35 | 12 | 18 |
| `directory_index_htm` | 35 | 12 | 18 |
| `casefold_variant` | 200 | 7 | 13 |
| `fragment_strip` | 2 | 1 | 1 |
| `www_toggle` | 75 | 0 | 0 |
| `visit_host_alias` | 25 | 0 | 0 |
| `geo_suffix` | 11 | 0 | 0 |
| `directory_index_parent` | 3 | 0 | 0 |

These are lookup candidates, not automatic equivalence. No `www`/bare match was
found; hits concentrate on main `www.geocities.com` targets and directory-index
or case variants.

### Temporal Coverage and Conflict Preservation

- CDXJ record timestamps observed: `20090427104949` to `20101020060452`; 100
  evidence rows in 2009 and 10 in 2010; 4 targets span multiple years.
- Timestamp caveat: Arquivo.pt's conversion may assign folder-derived fixed
  timestamps; these are index timestamps, not verified HTTP capture dates.
- **29** multi-record or multi-digest groups; **23 digest-conflict groups**
  affecting **14 targets** and **19 matched URLs**. Six groups are multi-record
  same-digest; 20 have two distinct digests and 3 have four (max 4).
  Exact-layer digest conflicts: 14 groups; variant-layer: 9.
- Every matching record and conflict group is preserved in a separate private
  evidence dataset; no baseline truth label was changed.

### Host-Family and Frozen-Label Comparison (Read-Only)

| Target host family | Targets | Any hit | Exact hit | Variant hit | No hit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Main `www.geocities.com` | 75 | 39 | 37 | 17 | 36 |
| GeoCities Yahoo/service | 25 | 0 | 0 | 0 | 25 |
| Other external | 76 | 0 | 0 | 0 | 76 |
| Invalid/unsupported scheme | 24 | 0 | 0 | 0 | 24 |

| Existing frozen label (unchanged) | Targets | Any hit | Exact hit | Variant hit |
| --- | ---: | ---: | ---: | ---: |
| `ambiguous/conflicting` | 34 | 16 | 16 | 12 |
| `contextual-only` | 4 | 1 | 1 | 0 |
| `no-evidence` | 137 | 22 | 20 | 5 |
| `unknown` | 25 | 0 | 0 | 0 |

No hit in this index is proof of global historical absence; `no-evidence` and
`unknown` remain unchanged in the frozen baseline.

## 3. Runtime, Memory, Storage and Scaling

| Measurement | Result |
| --- | --- |
| Full lookup wall/user/sys | 39.98 s / 33.02 s / 3.86 s |
| Lookup max RSS | 24,948 KiB (child grep max 24,692 KiB) |
| Stages | exact 13.225 s (200 patterns); explicit variants 12.970 s (186 patterns); casefold 13.365 s (386 patterns) |
| Parse anomalies | 0 |
| Private evidence / conflicts / summary | 178,084 B / 42,682 B / 7,628 B |
| Source index | 6,261,558,739 B (~5.83 GiB), retained read-only |
| Samsung free after temporary cleanup | ~462.9 GB (~7% used) |

Synthetic scale check: 264,729 synthetic patterns over a 161 MB source-index
slice took 1.91 s and 495,600 KiB max RSS. A full-index exact lookup extrapolates
to roughly 70 to 80 s and ~0.5 GiB for pattern memory; larger variant pattern sets
may require chunking or approved `cdxj-search`. No 264k real-target
investigation was executed.

## 4. Owner-Reported NAS Inventory and Storage Constraints

The owner supplied an authoritative filesystem-metadata JSON inventory from the
Mac-visible NAS; detailed inventory and comparison remain private. It is
owner-reported possession, not verified archive completeness or content fixity.

- **7,909 files, 23 directories, 0 symlinks, 755,649,657,786 bytes (703.75 GiB)**.
- Archive Team torrent subtree 687.36 GiB; Latecomer 8.57 GiB; Santiago
  6.95 GiB; JCN 0.88 GiB.
- **1,553 numbered 7-Zip sets / 7,751 volumes**, all starting at `.001`, with
  **0 numbering gaps/duplicates**, total volume bytes 686,640,472,094
  (639.48 GiB).
- Anomaly to verify locally: an additional plain 46.03 GiB file named
  `geocities-H-e` sits beside the 357-volume `geocities-H-e.7z` set; not in
  current public IA metadata and not assumed duplicate or deletable.
- Public IA metadata comparison (11 items, metadata only): 7,808 unique owner
  paths matched; **29 small IA entries absent** (5,082,801 bytes total: archive
  torrent metadata, thumbnails, reviews/meta text and 3 tiny 7z path quirks);
  **11 `_meta.xml` files differ by +56 bytes** from current IA metadata (later
  IA updates likely); **99 extra owner files** (`.DS_Store`, AppleDouble,
  workshop/media/seed lists and the unverified plain H-e file). All owner
  numbered volume basenames exist in IA metadata except three tiny entries
  totalling 6,799 bytes; size/path matches are not hash proof.
- Existing decompression-free aids: Latecomer `gc.tar.txt` (71 MiB member
  listing), JCN `geocities.jcn-grab.txt` (5.2 MiB listing), candidate
  `manifest.txt` (554 KB), volume-level XML/torrent/JSON with published
  MD5/SHA-1/CRC32, workshop URL/seed lists, ZIP central directory for Santiago
  (published filecount 468,125), and 7z end headers for member/folder maps.
- Maintained tools reviewed: 7-Zip official `7zz` 26.07 (2026-12-30; local
  26.00), libarchive 3.8.12 (Ubuntu 3.8.5), py7zr 1.1.5 (LGPL-2.1; needs
  concatenation/multivolumefile), 7-Zip SDK and existing bounded synthetic
  project parser/virtual multipart code. Synthetic tests confirmed 7z CLI
  requires all numbered volume filenames present; sparse zero placeholders can
  permit listing but target solid-block extraction fails without all required
  packed bytes. Volume targeting must parse start header + trailing header
  volumes and folder/pack offsets to map member → solid block → volume range;
  do not infer from member order.
- Storage/access constraints: NAS is not mounted on N100 by default; owner can
  manually transfer selected files via temporary external USB; persistent
  indexes/data stay on Samsung SSD. macOS flags Arquivo.pt with a malware warning;
  do not disable/bypass macOS security protections. Continue direct verified
  acquisition via N100 and treat external archival content as untrusted.
- Complementary genuine coverage: IA GeoCities Closing Crawl (separate crawler
  lineage; 149 segments, 190M URLs/317M captures, 486k hosts; access/terms need
  approval), IA Wayback/CDX historical crawls, OoCities independent selected
  archive. GifCities, IA derivatives, Rife/Zenodo datasets and Restorativland
  derive from IA closing crawl/Archive Team and are not independent captures.
  Do not duplicate existing Archive Team/Latecomer/Santiago/JCN payloads.

## 5. Recommended Next Recovery Step (GEO55 Checkpoint)

1. **Targeted payload verification for hit candidates** (separate approval; not
   executed here): begin with the **23 exact targets without digest conflict**
   (18 single-record, 5 multi-record single-digest), fetch selected records,
   resolve `warc/revisit` references and verify payload SHA-256. Handle the
   **14 exact targets with digest conflicts** separately, preserving all
   versions and never auto-selecting a winner.
2. For the 161 no-hit targets, treat absence in this one index as unresolved;
   evaluate complementary IA Closing Crawl/CDX coverage only after access,
   terms and privacy approval.
3. Use NAS selective-volume/manifest workflow only when a verified candidate maps
   to an Archive Team/supplement member; avoid full extraction, redundant
   downloads or unnecessary duplication.
4. Keep this external-evidence layer separate from the frozen Phase 2
   labels/Stage A experiment; any future external-evidence reclassification must
   be separately recorded, not silently merged.
5. **Later GEO56.1 update (2nd January 2027):** the 23 exact non-conflict targets
   (28 records) were subsequently retrieved and verified under separate owner
   approval; all 28 raw payloads matched archive digests and expected content
   types. See [GEO56 payload recovery pilot](GEO56-PAYLOAD-RECOVERY-PILOT.md).
   The 14 digest-conflict targets, 161 no-hit targets and wider searches remain
   outside that approval.
