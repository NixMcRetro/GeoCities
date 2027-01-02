# 🧭 Reconstruction Scope, Functionality and Upstream Assessment

1st January 2027. This document compares the current implementation with the
controlling long-term objective: a **historically faithful, practically browsable,
private GeoCities reconstruction**, potentially incorporating the full Archive Team
collection and complementary sources. The current bounded (~18 GB) collection is a
**research, development and validation test bed** for that eventual archive;
successful browsing of the current collection is an interim milestone, not project
completion. The test bed exists to investigate case/filesystem and URL behaviour,
collisions, redirects, overlapping archives and merge policy, distinct historical
versions and temporal reconstruction, dependency changes, incomplete captures and
recovery, aliases/migrations, provenance/decision reversibility and authenticity
classification. See the full objective clarification in
[CURRENT-STATUS.md](CURRENT-STATUS.md), [ARCHITECTURE.md](ARCHITECTURE.md) and
[AGENTS.md](../AGENTS.md).

This document also records source-recovery findings, current-versus-future storage
feasibility for the full Archive Team collection, necessary versus deferrable
engineering, prior/upstream research review, and the implementation completed this
checkpoint. The durable questions/sources/findings/decisions/actions register is
[RESEARCH-REGISTER.md](RESEARCH-REGISTER.md). This document supplements, rather than
replaces, [CURRENT-STATUS.md](CURRENT-STATUS.md),
[PRESERVATION-AUDIT.md](PRESERVATION-AUDIT.md),
[HISTORICAL-COHERENCE.md](HISTORICAL-COHERENCE.md) and [ROADMAP.md](ROADMAP.md).

**GEO60 note (2nd January 2027; accepted strategic direction, with storage and processing gates unchanged):** this document remains the dated 1st January 2027 baseline for scope, storage feasibility and upstream review. Later GEO58/GEO59 evidence, the owner-accepted Option C balanced incremental direction, the W1-W5 development sequence, feature matrix and architecture recommendations are consolidated in the [GEO60 strategic review](GEO60-STRATEGIC-REVIEW.md). W1 and W2 are complete, W3 is a proposal only and W4/W5 are not commenced; acceptance does not alter the storage analysis or authorise new processing, downloads or hardware changes. Full-collection scalability on accessible hardware remains unproven rather than inherently impossible; capacity estimates and future measured streaming/partitioned designs must be evaluated separately.

## 1. Current Implementation Against the Objective

### What Already Works

The bounded `international_pilot` supports:

- `build` from one pinned gzip TAR, `combine` from two gzip TARs, and `extend` adding
  one pinned BZIP2 TAR to a completed two-source base; this covers the verified
  three-archive baseline used for Geo24;
- immutable original-byte preservation in content-addressed
  `payloads/sha256/<prefix>/<digest>` objects, with separate occurrence metadata,
  raw filename hex, TAR headers, timestamps and duplicate occurrences retained;
- a derived static presentation tree with HTML/CSS reference rewriting, charset
  decoding, unresolved/missing-reference reporting, source-affine resolution and
  explicit conflict retention (no automatic selection between distinct payloads);
- private loopback-only serving with restrictive CSP, scripts disabled and a sandbox;
- read-only `--browse` views for host/site grouping, historical entry aliases,
  source-specific replay, paginated missing/conflict reports, case-collision groups,
  TAR member-time evidence and exact URL versions;
- `verify-browse` HTTP acceptance and the new read-only `verify-workspace` integrity
  check added on 1st January 2027 (Section 5).

Measured on the retained real two-archive reconstruction (`Geo22-Objects`):
13,126 records, 12,616 regular files, 9,773 distinct payloads, 605,839,517 logical
payload bytes, 52,913 missing references, 9,362 source-affine references. Verified
from retained evidence, the three-archive `Geo24-JCN` reconstruction contains
82,071 entries, 77,521 regular files, 70,310 distinct payloads, 30,959 HTML pages
plus 60 CSS (31,019 text sources), 592 sites under the summary's crude path
grouping (2,350 candidate site groups under the browser's path-shape heuristic),
and 27 hosts overall (26 hosts in the selected text-source frame), with 604,346
missing references and 978 conflicting URL keys. This is a substantive browsable
private test-bed collection for an interim milestone, not merely a synthetic demo
and not completion of the overall project.

### Gaps and Classification

| Gap | Classification | Assessment / action |
| --- | --- | --- |
| Original source archives are not backed up off the N100 | **Must-have to protect originals** | Backup of the four supplement archives (17.52 GB) is the highest preservation priority; see PRESERVATION-AUDIT |
| Inaccessible `/home/n100` entries, external SSD and private Drive handover | **Must-have information** | Owner read-only diagnostics in PRESERVATION-AUDIT Section 11 |
| Reconstruct/verify copied workspaces after a move or rebuild | **Must-have; completed** | Added `verify-workspace`, tested on synthetic and real output |
| Temporal reconstruction policy: distinguishing 2004/2007 versions, sticky target dates, coherent dependencies across periods and avoidance of misleading cross-period mixes | **Core long-term objective; not complete** | Current pilot reports exact URL versions/member mtime evidence and preserves occurrences but does not select or synthesise timelines. Existing bounded synthetic research in `tests/storage_*` and HISTORICAL-COHERENCE covers sticky target, windows, policies, manifests/revisions; next step is evidence-led fixtures and careful integration |
| Overlapping-archive merge/conflict policy, redirects, filename/directory case, URL encoding, neighbourhood/username aliases and migrations | **Core long-term research; partially modelled** | Pilot retains conflicts/duplicates and source-member provenance, reports case groups and path-shape site candidates; it does not auto-merge conflicting versions or assert historical aliases. Extend representative fixtures and policy evidence before broadening automatically |
| Archive-generated modifications, error pages and placeholders versus authentic source content | **Core long-term research; not complete** | Keep source bytes and provenance; use separate classification evidence. Existing synthetic payload/framing/soft-404 research is a starting point, not browser-proof classification |
| Reversible, auditable reconstruction decisions | **Core long-term requirement; partial** | Raw occurrence/payload manifests preserve source identity and original bytes; decision/revision persistence is modelled in synthetic tests but not yet integrated into the pilot presentation. Do not flatten or overwrite historical evidence |
| Representative regression fixtures from test-bed quirks | **Necessary next research practice** | Collect synthetic and sanitised/aggregate real-derived cases for discovered quirks; validate bounded subsets before large processing |
| Historical single-archive pilot manifests lack later fields | **Optional compatibility** | Existing legacy bounded outputs can be rebuilt with current code; old schema is not migrated. `verify-workspace` and `--browse` intentionally expect the current layout |
| Full Latecomer (xz TAR) and Santiago (ZIP) ingestion beyond the 10k/75k limits | **Optional scale enhancement** | Not needed for the existing three-archive browsing result; would require streaming/zip/xz support and new capacity approval |
| Main Archive Team collection (688.7 GB compressed, 7,855 files) | **Future expansion, not current requirement** | Not needed for the scoped test-bed milestone; planned 1 TB source + 2 TB working drives make it feasible later with partitioned/streaming/on-demand architecture (see Section 2) |
| Apache static serving instead of the Python loopback preview | **Optional deployment enhancement** | Current loopback server behind SSH forwarding already meets private-only browsing and is the verified baseline; Apache remains preferred only if a persistent LAN service is separately approved |
| Cross-collection missing-resource recovery, full-text/site search, richer historical navigation | **Future fidelity/usability research** | Missing references are already reported honestly; no live fallback. Temporal/cross-source recovery needs evidence-backed policies, not silent substitution |
| Stored-JavaScript execution or historical browser fidelity | **Deliberately not provided** | Preserved archives are untrusted; scripts remain disabled and sanitised presentation is preferred |
| Geo41D2B exact/folded union, Geo41D2C missing-ID shifts, Geo41E integration, V3 default promotion, more collection/query architecture | **Deferred unless a concrete need appears** | Retain code and evidence, do not treat as prerequisites for scoped browsing or the long-term objective absent evidence |
| Further Phase 5E containment/decoder/cgroup/fs-verity validation | **Deferred specialist assurance stream** | Suspended by owner scope; needed only when larger/more varied archive decoding is selected; keep gates documented and revisit for 7z/full-collection expansion |

### Conclusion Against the Objective

The current implementation meets the **bounded test-bed browsing milestone** for
the existing three-archive baseline when supplied with its verified source archives:
a private, preservation-safe static presentation, conflict/missing reporting and
verification. It is **not completion of the overall project**. Preservation actions
(package/original backups, inaccessible host inventory and replacement-host
validation) are urgent operational prerequisites, while the ultimate historically
faithful reconstruction still requires evidence-led work on temporal/version
policy, merge/alias/redirect rules, cross-source recovery, authenticity
classification and reversible reconstruction decisions, plus future larger-collection
architecture on the planned drives. New architecture should be driven by concrete
evidence and user-facing need, not by an assumed historical milestone sequence.

## 2. Full Archive Team Collection: Current and Planned-Storage Feasibility

### Storage Accounting (Decimal Versus Binary and ext4 Overhead)

The planned future configuration is a dedicated **1 TB source/archive drive** and a
dedicated **2 TB working/processing drive**. Those drives are not installed now;
current N100 root storage has about 401 GB free on a 466 GB filesystem and cannot
hold the 688.7 GB compressed collection. The following estimates distinguish the
nominal drive size, filesystem usable space and full extraction overhead.

| Quantity | Decimal / bytes | Binary estimate |
| --- | ---: | ---: |
| 1 TB nominal drive | 1,000,000,000,000 B | 931.32 GiB / 0.909 TiB |
| 2 TB nominal drive | 2,000,000,000,000 B | 1,862.65 GiB / 1.819 TiB |
| 1 TB ext4 usable, ~90 to 95% after reserved/journal/metadata | ~900 to 950 GB | ~838 to 885 GiB |
| 2 TB ext4 usable, ~90 to 95% after reserved/journal/metadata | ~1,800 to 1,900 GB | ~1,676 to 1,769 GiB |
| Patched main torrent (compressed, 7,855 files) | 688,701,020,706 B | 641.40 GiB |
| Four supplement archives (compressed) | 17,523,763,033 B | 16.32 GiB |
| Main torrent plus supplements (compressed) | 706,224,783,739 B | 657.72 GiB |
| Legacy reported apparent raw total, all collections (rounded, possible overlap) | ~911.61 GB | ~849.00 GiB |
| Legacy reported apparent raw main collection only | ~884.1 GB | ~823.38 GiB |

On the 1 TB source drive, the compressed main torrent plus supplements occupy
657.7 GiB, leaving roughly **180 to 227 GiB** of headroom at 90 to 95% filesystem
usability. That comfortably fits the verified compressed source corpus and leaves
reasonable room for checksum manifests and small indexes, but not a second full
extracted copy.

On the 2 TB working drive, the legacy raw expansion is approximately 849 GiB
apparent for ~39.6 million reported items (rounded historical counts, not a current
measurement). With ext4 allocation overhead: roughly 9.4 GiB for 256-byte inodes
and about 76 to 151 GiB of 4 KiB block slack depending on file-size distribution, plus
directory metadata: the full raw expansion may consume roughly **0.93 to 1.04 TiB**
of allocated space. That leaves roughly **0.6 to 0.8 TiB** of the usable 1.64 to 1.73 TiB
drive for indexes, temporary extraction, databases and derived output. It is
feasible for the raw collection and streaming indexes, but **not** for a naive
current-pilot-style duplicate of all raw payloads plus a full static presentation
tree plus a giant monolithic JSON manifest. The current monolithic pilot also
enforces 100,000-record and 2,000,000-reference limits, so the full collection would
not run through one monolithic workspace in any case.

### Value and Coverage of the Main Collection

- The main Archive Team snapshot is reported at roughly 38.3 million items /
  884.1 GB raw, against roughly 1.26 million items across the four supplement
  collections. The full main collection is therefore roughly an order-of-magnitude
  expansion in item count and likely adds many more pages, sites, original
  neighbourhoods and international hosts.
- The current three-archive reconstruction already provides 82,071 entries, 30,959
  HTML pages plus 60 CSS (31,019 text sources), 2,350 browser candidate site groups
  (592 under the summary's crude grouping) and 27 hosts overall. The four
  already-local supplement archives total 17.5 GB compressed and have not yet been
  ingested by the bounded pilot because of format and size limits; they are the
  natural first expansion before acquiring the main collection.
- Full main-collection acquisition would improve breadth and the chance that an
  arbitrary historical site is present, but it is not required for a useful scoped
  private browsing result, and historical Archive Team coverage remains incomplete
  and is not a probability sample. Even with the planned drives, download time,
  disc/network durability, file count and indexing time remain significant
  operational decisions requiring separate approval.

### Incremental, Direct and Upstream Indexing Options

- **Selective retrieval:** the patched torrent is multi-file; individual files or
  archive groups can be downloaded and extracted without the whole 688.7 GB. The
  retained torrent metadata and upstream seed/list indexes support locating and
  fetching a subset (for example a specific host or archive volume).
- **Direct archive access and bounded extraction:** keep compressed source archives
  on the 1 TB source drive; list members and extract only the selected archive
  volume, host or batch onto the 2 TB working drive; discard or re-extract
  temporary raw caches after indexing. This avoids holding a full raw expansion
  and full derived presentation simultaneously.
- **Streaming metadata index:** build a compact SQLite/per-shard location index by
  streaming archive member lists, payload hashes and URL/reference metadata,
  rather than retaining a monolithic JSON manifest for 38 million occurrences.
  Upstream seed/URL lists and gallery indexes (ArchiveTeam lists, Restorativland,
  Wayback/CDX) are useful discovery aids, not authoritative capture proof; they
  can identify candidates before selecting archive groups.
- **Bonuses and limits:** extraction of 7z volumes and TAR streams can be bounded
  and resumable; generic 7z decoding/containment is not yet production-qualified in
  this repository, and any future full expansion needs reviewed tooling,
  scratch/quota measurement and security treatment. No full extraction should be
  attempted solely to test the concept on current hardware.

### How the Current Architecture Can Accommodate the Larger Collection

The existing primitives are aligned with a later expansion and do not require a
rewrite: immutable content-addressed payloads, stable source-member identities
(archive SHA-256 + ordinal), incrementally extended base workspaces, raw occurrence
metadata, the SQLite catalogue/query adapter, resumable staging/publication and the
bounded `verify-workspace` integrity check. The planned evolution is:

1. Keep the complete compressed corpus on the 1 TB source drive and create bounded
   **partitioned workspaces/shards** (by source archive, archive volume group,
   host range or explicit batch) on the 2 TB working drive rather than one
   monolithic manifest.
2. Replace the scale-limiting pieces for full-collection mode with a streaming
   metadata index and on-demand/cached presentation generation, serving original
   payload bodies directly from the immutable object store instead of duplicating
   every asset into a second static tree.
3. Add a thin multi-workspace index/controller to the existing private browser when
   needed; keep the current `international_pilot` bounded workspaces and safety
   semantics as the unit of preservation and testing.
4. Reuse the existing Geo41 shard/collection design only where it solves concrete
   partitioned metadata/query needs; it is not a prerequisite for the current
   scoped browsing result.

**Decision:** the full main collection is **worthwhile as a future expansion** on
the planned 1 TB + 2 TB storage, and should not be dismissed because of the
temporary 401 GB root filesystem. It is **not required now** for the scoped useful
browsing result. First back up and use the existing 18 GB sources, then when the
planned drives exist and are approved, evaluate a selective-first or partitioned
full-main ingestion with streaming/on-demand architecture and measured capacity,
rather than attempting a monolithic extraction.

## 2A. Historical URL Resolution and Identity Research

Controlling requirements and empirical test-bed findings are recorded in
[HISTORICAL-ADDRESSING-AND-RESOLUTION.md](HISTORICAL-ADDRESSING-AND-RESOLUTION.md).
Key implications for the objective and roadmap:

- Current exact/case/index/charset/source-affine resolution is a conservative
  regression baseline, not a complete historical resolver. It does not yet
  implement evidence-based shared-resource catalogues, temporal alias mappings,
  username/neighbourhood identity recovery or a complete per-edge decision ledger,
  and it does not apply redirects. The new read-only `reference-audit` (Geo24:
  108.65 s, 926,508 KiB) and `redirect-audit` (Geo24: 55.06 s, 926,008 KiB) commands
  reproduce aggregate census and meta-refresh evidence observations on current
  workspaces, and manifest-only `missing-audit` (Geo24: 9.50 s, 1,104,764 KiB)
  profiles unique/repeated missing targets, source-site/archive spread and platform
  categories, all emitting aggregate-only stdout; `redirect-audit --evidence` can
  store private JSONL observation records outside the workspace.
- The retained three-archive corpus contains all required forms and conflicts in
  measurable quantities: mixed reference syntax (relative, root, absolute,
  protocol-relative, HTTPS, base/CSS/frame/script, percent/space/backslash),
  thousands of byte-identical assets across URLs/sites, hundreds of exact-URL
  conflict groups across archives, substantial missing platform/shared-resource
  paths (`/pictures/`, `/clipart/`, `/images/`, image/visitor hosts), and
  neighbourhood/username overlaps with meta-refresh evidence (192 elements on 191
  pages; 190 extractable targets, 37 resolving to captured URLs, 153 not captured)
  but no HTTP redirect headers in raw TAR. A read-only `redirect-audit` now
  extracts/classifies this meta-refresh evidence without following it.
- New synthetic regression fixtures now pin URL form resolution, original-reference
  retention, shared bytes versus URL identity, temporal version separation,
  neighbourhood/username/regional non-merging, raw meta-refresh preservation and
  meta-refresh syntax/classification/evidence-sidecar behaviour.
- Remaining URL/identity work is a core long-term research priority, not a reason
  to flatten or auto-merge historical identities. Any inferred substitution must
  preserve the original reference, provenance, confidence, reason and temporal
  validity, and remain reversible.

## 3. Source Recoverability (1st January 2027)

- Archive.org item metadata reports `access-restricted-item: true` and marks original
  GeoCities data files `private: true`; direct data-file HTTP requests returned
  `401 Authorization Required`. Public metadata and `_meta.txt` files remain
  readable, and ArchiveTeam's FAQ says restricted data access requires contacting
  the Internet Archive.
- The public patched GeoCities torrent has info hash
  `2DC18F47AFEE0307E138DAB3015EE7E5154766F6` (Academic Torrents dataset). The
  1,315,354-byte torrent metadata enumerates 7,855 files totalling
  688,701,020,706 bytes. Its paths/sizes include the four local main-collection files.
  The local mirrors-SpindleyQ file matched the first 12 full 16 MiB piece hashes
  (201,326,592 bytes) of the torrent; public tracker scrape reported active peers at
  audit time.
- The four supplement archives (`gc.tar.xz`, `2012-06-geocities-catchup.zip`,
  `archived_geocities_stuff_by_lord_nightmare.tar.gz`, `geocities.jcn-grab.tar.bz2`;
  17,523,763,033 bytes) are absent from the patched torrent, access-restricted on
  Archive.org, and no verified public mirror was found. They must be treated as
  irreplaceable on the N100 until a durable copy or authorised source is obtained.
- The torrent metadata is retained in the private package; it is not deliberately
  published to Git.

## 4. Necessary Versus Deferrable Engineering Stages

**Necessary next (operational, partly owner-assisted):**

1. Copy the private preservation package off the N100 and verify its sidecar and
   internal checksums.
2. Back up the four supplement archives (ideally all eight source archives) to
   durable media; confirm the inaccessible N100 locations with the Section 11
   diagnostics.
3. Run the documented clean-install reproduction and `verify-workspace` /
   `verify-browse` checks on a replacement host.
4. Maintain the narrow private browsing path and its regression tests.

**Necessary next for the long-term historically faithful objective (research and
test-bed work, bounded and evidence-led):**

- Build representative, deterministic regression fixtures from the test bed's
  discovered quirks: case/directory behaviour, collisions, URL encoding, redirects,
  duplicate/complementary/conflicting archives, missing resources, aliases and
  neighbourhood/username mapping, provenance and authentic-versus-archive-generated
  content.
- Extend the existing temporal-coherence research (`HISTORICAL-COHERENCE.md`,
  `tests/storage_*`) into explicit, auditable, reversible reconstruction policies:
  sticky requested dates, bounded coherent capture windows, dependency chronology,
  selected versus rejected occurrences and reasons, and preservation of predecessor
  manifests. Do not auto-select/flatten across periods by default.
- Investigate upstream archival methodology and established temporal replay
  practice (Memento/RFC 7089, pywb/Wayback replay lessons, Ainsworth/Nelson temporal
  coherence, tentcities cross-source discovery) before designing new bespoke
  mechanisms; reuse proven concepts where they fit the preservation contract.
- Define merge/conflict/alias policy from evidence and historical worklogs rather
  than silently adopting destructive legacy commands.
- Extend the current content-addressed/source-member architecture toward bounded
  partitions and a streaming metadata index so the same approach scales to the
  larger collection without a rewrite.

**Necessary only if a concrete browsing need appears:**

- Supporting xz TAR or ZIP input and bounded streaming/segmented ingestion for
  Latecomer/Santiago; this requires explicit capacity and scope decisions.
- Apache static serving or further host/site navigation improvements.
- Selective recovery of individual archive members from the patched torrent.

**Future expansion after the planned 1 TB source + 2 TB working drives are installed
and separately approved (not current priorities):**

- Full main ArchiveTeam collection ingestion using partitioned/streaming
  workspaces, compact metadata index and on-demand/cached presentation, without a
  monolithic manifest or duplicated full static tree.
- Supporting 7z volume-group extraction/containment, resumable partial ingestion
  and direct archive/object serving as needed for the expanded corpus.
- Capacity, I/O, indexing-time and durability benchmarking on the actual drives
  before a full download decision.

**Defer indefinitely unless needed for that expansion or concrete evidence:**

- Geo41D2B/D2C/E collection union, missing-ID shift and integration work.
- Storage V3 default promotion, further synthetic capacity profiles and physical
  schema work.
- Additional containment/decoder/7z/Phase 5E/5F work without a concrete archive
  format or ingestion requirement.

## 5. Implementation Completed on 1st January 2027

Added `geocities_rebuild/international_pilot.py` command `verify-workspace`:

- read-only verification of the manifest/summary aggregate relationship, archive
  pins and entry counts, unique source-member identities, payload layout paths,
  every content-addressed payload object's size and SHA-256 digest, exact payload
  and presentation file membership (including symlink and extra-file rejection),
  and missing/source-affine identities;
- returns aggregate counts plus manifest/summary SHA-256 pins suitable for transfer
  bookkeeping; does not re-extract archives, serve content, or write files;
- synthetic tamper-refusal coverage added to `test_international_pilot.py`.

Local verification results:

- `test_international_pilot`: 15 tests passed in 26.394 s, including a new
  representative temporal-version fixture (commit `e6f38e2`): 2004 and 2007
  captures of the same page and changed dependencies remain distinct, member times
  and digests are retained, and ambiguous same-URL dependencies remain conflicting
  rather than being silently mixed.
- Retained real `Geo22-Objects` workspace: PASS, 13,126 records, 9,773 payload
  objects verified, 12,616 presentation files verified, 52,913 missing references,
  20.64 s, 132,224 KiB peak RSS.
- Retained real `Geo24-JCN` workspace: PASS, 82,071 records, 70,310 payload objects
  verified, 77,519 presentation files verified, 604,346 missing references,
  manifest SHA-256 `c8b853c365689facdd7bb1ec1ded0dffb0cfed58dfba01b89641a3812579033e`
  and summary `8fd612388602e3829be2c858f0a75acf35c402dd75e8b5fe2e0bfe47937063f2`,
  146.98 s, 926,232 KiB peak RSS.
- `verify-browse` on the Geo22-Objects workspace: PASS in 1.83 s, 132,236 KiB peak
  RSS.
- GitHub Actions Ubuntu 26.04 `reconstruction-fast` (run 53074805344) and
  `catalogue-fast` (run 53074805289) both completed success at exact commit
  `b6298cf`; `reconstruction-fast` run 53075657086 also completed success at test
  commit `e6f38e2`.
- Commit `4afde63` retains the trimmed original reference in `missing` and
  `source_affine` decision records, displays it on missing detail pages and keeps
  catalogue regeneration consistent. New fixtures cover the URL-resolution matrix
  and neighbourhood/username/regional identity with meta-refresh evidence preserved
  but not executed. Local: 17 pilot tests passed in 26.620 s; 36/37 catalogue-query
  tests passed with only the pre-existing non-root chmod-0400 tamper error; Ubuntu
  26.04 reconstruction-fast (run 53077043563) and catalogue-fast (run 53077042384)
  both completed success at `4afde63`.
- Commit `fd87fc4` adds the read-only aggregate `reference-audit` command and
  aggregate-only fixture. Local 18 pilot tests passed in 26.338 s; Geo24-JCN audit
  completed in 108.42 s at 926,488 KiB peak RSS and is archived as aggregate evidence
  in the private package. Ubuntu 26.04 reconstruction-fast (run 53077892721) and
  catalogue-fast (run 53077892686) both completed success at `fd87fc4`; docs commit
  `afab136` updates the recorded results.
- Commit `eeae4c0` adds the read-only meta-refresh evidence command
  (`redirect-audit`) with parsing for standard/quoted/non-standard refresh syntax,
  target-form/host-relation/path-shape classification without following targets,
  optional exclusive private JSONL evidence outside the workspace, and aggregate-
  only stdout. Local 19 pilot tests pass in 26.300 s; Geo24-JCN run: 55.06 s,
  926,008 KiB, 192 elements/190 targets/37 resolved targets/143 shape changes;
  reference-audit v2 rerun: 108.65 s, 926,508 KiB, 192 elements/190 targets.
  Ubuntu 26.04 reconstruction-fast (run 53079250619) and catalogue-fast (run
  53079250526) both completed success at `eeae4c0`. The refreshed private package
  carries bundle through `abfa5f2`, audit aggregates, private redirect evidence,
  missing-audit output and GEO49 private recovery/migration artefacts
  (26,064,184 bytes, 566 checksums verified).
- Commit `66d2f0a` adds manifest-only `missing-audit`, finding 264,729 unique
  missing target strings across 604,346 occurrences: 71,779 repeated targets cover
  411,396 occurrences; 30,290 targets span multiple candidate source sites
  (241,213 occurrences; max 2,233 sites); 4,719 span multiple archives;
  platform/shared-prefix populations are quantified without emitting private target
  strings. Local 20 pilot tests pass in 26.555 s; Geo24 run 9.50 s at 1,104,764 KiB
  peak RSS. Ubuntu 26.04 reconstruction-fast (run 53079764162) and catalogue-fast
  (run 53079764127) both completed success at `66d2f0a`.
- GEO49 package committed at `c3ff625`, `3b75a76`, `4210cec`: unprivileged
  persistent mount/OpenCode systemd recovery, direct-source cutover mode and
  maintained-rsync migration/backup verification tooling documented in
  [GEO49 recovery and migration](GEO49-RECOVERY-AND-MIGRATION.md). Local 11
  synthetic tests pass; live read-only preflight PASS; full Ubuntu 26.04
  compatibility run `53092159038` completed success all six jobs at `4210cec`.
  The refreshed private package carries bundle through `abfa5f2`, audit
  aggregates, private redirect evidence, missing-audit output and GEO49 private
  artefacts (26,064,184 bytes, 566 checksums verified). Privileged deployment,
  live bindfs apply, migration and independent off-N100 backups remain untested/
  pending owner approval.

## 6. Upstream Projects and Existing Solutions Review

Public source metadata and documentation were inspected; no third-party repository
code was executed or added to this project. Licences and maintenance dates are as
observed on 1st January 2027 from public repository metadata/READMEs.

| Project / source | Licence / status observed | What it provides | Relevance / decision |
| --- | --- | --- | --- |
| [despens/Geocities](https://github.com/despens/Geocities) | Repository states AGPL; last pushed 2019-03-11 | Original GeoCities reconstruction scripts (Perl/Python/SQL/PostgreSQL) and One Terabyte of Kilobyte Age lineage | Historical ancestor; preserved in `2022-archived`. Does not provide modern safe private browser or Ubuntu 26.04 stack. Retain as reference, no dependency |
| [Archive Team GeoCities wiki](https://wiki.archiveteam.org/index.php/GeoCities) / patched torrent / Academic Torrents | Public torrent metadata; data access restricted on IA | Archive Team collection provenance and patched torrent (`2DC18F47...`) | Authoritative recovery source for selected main-collection files only; keep torrent metadata and checksums; not a replay frontend |
| One Terabyte of Kilobyte Age / `blog.geocities.institute` | Research/blog and historical scripts; linked to despens source | Historical analysis and reconstruction discussion | Reference only for provenance and known limitations (duplicates, conflicts, missing sites) |
| [Restorativland GeoCities Gallery](https://geocities.restorativland.org/) | Public third-party website; source not identified for local reuse | Browsable curated mirror/gallery | External, online dependency; not suitable for private local preservation or offline recovery; useful only as a public reference |
| [decibuild/Time-Surfer-Proxy](https://github.com/decibuild/Time-Surfer-Proxy) | GPL-3.0; last pushed 2025-08-26 | Go HTTP proxy for Wayback Machine and Restorativland browsing | Requires live external services; no raw ArchiveTeam reconstruction or local preservation; not adopted |
| [webrecorder/pywb](https://github.com/webrecorder/pywb) | GPL-3.0; active (2026-12-30) | Mature Python WARC replay toolkit | Heavy dependency and WARC-oriented; current project emits a static presentation/manifest, not WARC, and disables scripts; unnecessary for the scoped static pilot. Revisit only if WARC-native output is adopted |
| [webrecorder/replayweb.page](https://github.com/webrecorder/replayweb.page) | AGPL-3.0; active (2027-01-01) | Serverless browser-based WARC replay | Requires WARC/web-archive content and permits richer active replay surface; not needed and would expand security/compatibility scope |
| [InternetArchive/warc](https://github.com/internetarchive/warc) | GPL-2.0; last pushed 2022-03-07 | Python WARC reader/writer library | Only relevant if WARC output becomes a requirement; currently no need |
| [ArchiveBox](https://github.com/ArchiveBox/ArchiveBox) | MIT; active (2027-01-01) | Self-hosted live-URL web archiving system | Captures current websites, not private reconstruction/replay of historical ArchiveTeam TAR archives; not a replacement |
| [ArchiveTeam/wpull](https://github.com/ArchiveTeam/wpull) and [grab-site](https://github.com/ArchiveTeam/grab-site) | Public crawler projects | WARC web crawlers | Crawling tools, not archival replay/reconstruction; no adoption |

No reviewed upstream project supplies a turnkey, offline, preservation-safe private
browser for the preserved compressed ArchiveTeam sources with the project's safety
constraints. The current standard-library pilot remains the smallest adequate
implementation for the bounded test-bed milestone; the only upstream artefact
adopted for recovery is the public patched torrent metadata.

Established archival methodology and prior research already recorded in
[HISTORICAL-COHERENCE.md](HISTORICAL-COHERENCE.md) and
[ARCHITECTURE.md](ARCHITECTURE.md) must inform the long-term temporal objective:
sticky requested datetimes and separately recorded actual capture/resource dates
(Ainsworth and Nelson, sliding versus sticky target policies; routing/coherence
evaluation), Memento RFC 7089 datetime negotiation concepts, explicit separation of
discovery order from selection eligibility in pywb/Wayback-like replay,
WARC/fixity limitations (content hashes alone do not verify public archived web
fixity), tentcities cross-mirror discovery as unverified leads, and ArchiveTeam/IA
access restrictions. Reuse these concepts where compatible, but keep the project's
stricter provenance, reversibility, no-default-version-selection and
no-live-fallback rules.

## 7. Residual Limitations and Uncertainties

- The full main collection and the four supplement archives are not verified as
  publicly downloadable; only the patched torrent path for the four main-collection
  files is evidenced.
- Archive.org item access and torrent peer availability can change; periodic
  availability checks and durable local backup are necessary.
- Planned 1 TB and 2 TB drives are not installed; capacity figures in Section 2 are
  estimates using nominal decimal drive sizes, 90 to 95% ext4 usability and rounded
  historical item counts/sizes. Actual filesystem allocation, inode sizing, block
  slack and drive health must be measured on the installed hardware before a full
  collection download.
- The accessible mount set may omit additional `/home/n100` entries; owner
  diagnostics are required.
- This assessment does not claim independent browser completeness, historical
  capture-time fidelity, unrestricted native ingestion, or production readiness.
- Existing archival evidence, private scripts and accepted CI baselines remain
  unchanged; no destructive or privileged operation was performed.
