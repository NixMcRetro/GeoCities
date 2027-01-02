# 🛡️ Preservation, Reproducibility and Research Chronology Audit

**GEO49 Gate 2 completion (2nd January 2027):** the owner confirmed independent
off-device backups exist and waived further backup auditing, checksum
verification and creation; the historical 1st January backup status below is
retained as provenance. The owner executed the hardened cleanup and accepted
Gate 2 PASS (Ubuntu SSD usage 11% → 5%, approximately 25.75 GiB reclaimed;
tmpfs 6% → 1%; Samsung healthy at 6%). Root-only receipts remain private; see
the [GEO49 Gate 2 cleanup completion](GEO49-GATE2-CLEANUP-PROPOSAL.md).

**GEO60 clarification (2nd January 2027; accepted direction, with preservation holds unchanged):** the Gate 2 backup
waiver records that the owner confirmed the cleanup prerequisite and waived
further backup auditing/creation for that gate. It is not independent
verification that durable off-N100 copies currently exist for the four
restricted supplement archives or the refreshed local package. Do not declare
the N100 disposable until the owner explicitly confirms current backup status;
see the [GEO60 strategic review](GEO60-STRATEGIC-REVIEW.md) source and
preservation recommendations.

1st January 2027. This document is the authoritative preservation and reproducibility
record following the 1st January 2027 owner scope checkpoint. It records what exists,
what is only on the N100, what was experimentally verified, and what remains before
the N100 can safely be erased. Sensitive contents, private paths and raw historical
manifests stay outside Git; only sanitised technical findings are published here.

**Status: the N100 is not yet declared safe to erase.** The public repository is
recoverable from GitHub. The owner has copied an initial private preservation
package off the N100 to MacBook Air and verified its SHA-256
(`a932a83971098954bc7204927a126bddc404be84d249f5986753cbc9efee42ba`,
GREEN): **preservation package copy PASS**. Four supplement source archives are
not established as publicly recoverable, original archives still lack a confirmed
off-N100 backup, and part of `/home/n100` remains unreadable to the `geocities`
account. The local N100 package was refreshed after that copy with recovery
metadata, a Git bundle through commit `abfa5f2`, aggregate reference/redirect/
missing-audit evidence, private meta-refresh observation records, GEO49 private
recovery/migration artefacts and updated validation records (SHA-256
`5514675305000a9c88406491f651725aeb8b3001ffd0f99863936448c924b2c9`); it is not yet
separately off-N100.

**Source-recoverability update (1st January 2027).** Archive.org marks the GeoCities
items `access-restricted-item: true` and their original files private; direct
requests for data files return HTTP 401. The public patched GeoCities torrent
(`2DC18F47AFEE0307E138DAB3015EE7E5154766F6`, 688,701,020,706 bytes, 7,855 files)
contains the four main-collection files held locally, and its 1,315,354-byte
torrent metadata is retained in the private package. The four supplement archives
(Latecomer `gc.tar.xz`, Santiago ZIP and Lord Nightmare TAR.GZ, and JCN
`geocities.jcn-grab.tar.bz2`; 17,523,763,033 bytes total) are absent from that
torrent and no verified public mirror was found. Treat those four as irreplaceable
until a durable off-N100 copy or authorised source is established.

## 1. Method and Scope

Read-only inventory of all 32 mounted research directories, the public Git repository
and user-accessible locations on the intended Ubuntu Server 26.04.1 LTS x86-64 N100.
Inventory used filenames, sizes, permissions, timestamps, content hashes, archive
structure and sanitised aggregate results. No original research mount was modified.
Synthetic and reproducibility tests ran in disposable `/tmp/opencode` directories.
One private preservation archive was written to the account's local, Git-ignored
`.geocities-private/` directory; it is not part of the public repository. The owner
subsequently copied the initial package off-device to MacBook Air and verified its
SHA-256 as recorded in Section 6 (PASS); a later local N100 update appended recovery
metadata and remains available on the N100.

Observed software environment: Ubuntu 26.04.1 LTS, kernel 7.0.0-56-generic, 4 CPUs,
14 GiB visible RAM (16 GB physical), Python 3.14.4, SQLite 3.46.1, Git 2.53.0,
GNU tar 1.35, XZ Utils 5.8.3, 7-Zip 26.00, GCC 15.2.0, no system `sqlite3` CLI and
no `/usr/include/lzma.h`. No system packages were installed.

## 2. Accessible Research Inventory

All 32 entries under the read-only research mount tree were inventoried: 229,816
regular files, 26,992,259,290 bytes (25.14 GiB). Logical stage names below omit the
mount-specific random suffixes. Static reconstruction outputs and payloads account
for most files; source archives account for most bytes.

| Logical stage / directory | Files | Bytes | Nature |
| --- | ---: | ---: | --- |
| Geo21-Archives | 8 | 18,130,666,987 | Eight original source archives |
| Geo22-Pilot | 7,135 | 470,759,459 | Real single-archive pilot reconstruction |
| Geo22-Combined | 25,237 | 1,253,220,519 | Two-archive combined reconstruction |
| Geo22-Affinity | 25,237 | 1,250,323,034 | Source-affine variant |
| Geo22-Objects | 22,394 | 1,028,721,393 | Content-addressed payload variant |
| Geo22-Browse | 1 | 32,998 | Historical pilot script only |
| Geo23-Browse (two mounts) | 2 | 65,996 | Historical pilot scripts only |
| Geo23-Replay | 1 | 36,897 | Historical pilot script only |
| Geo24-JCN | 147,834 | 3,845,513,543 | Three-archive reconstruction (largest output) |
| Geo24-Chronology | 1 | 57,348 | Historical pilot script only |
| Geo24-Missing | 1 | 47,182 | Historical pilot script only |
| Geo25-Browse | 1 | 62,782 | Historical pilot script only |
| Geo25-Cases | 1 | 79,983 | Historical pilot script only |
| Geo25-Dates | 1 | 93,447 | Historical pilot script only |
| Geo25-Verify | 1 | 69,914 | Historical pilot script only |
| Geo26C | 3 | 535,465,744 | SQLite catalogue and completion report |
| Geo26D | 0 | 0 | Empty directory |
| Geo36-Native | 364 | 4,979,024 | Source snapshot plus native benchmark logs |
| Geo36-Adaptive | 361 | 4,947,419 | Source snapshot plus adaptive benchmark logs |
| Geo37-Distribution | 1 | 1,211 | Aggregate distribution log |
| Geo37-Probes | 2 | 87,934,620 | Aggregate log plus probe scratch SQLite database |
| Geo38-Selection | 31 | 1,248,508 | Selection log, private binding, code snapshot |
| Geo39-Batches | 6 | 67,278 | Batch plan logs, private plans, planner source |
| Geo39B-Synthetic | 344 | 2,939,924 | Synthetic qualification fixture, logs, receipts |
| Geo39C-Batch1 | 40 | 3,519,361 | Batch 1 evidence, receipts, two streams |
| Geo39D-Representative2-6 | 72 | 18,911,764 | Batches 2-6 evidence and two streams each |
| Geo39E-Challenge7-13-15 | 96 | 76,528,855 | Batches 7-13 and 15 evidence and two streams each |
| Geo40-Batch14 | 42 | 1,354,991 | Malformed singleton refusal evidence |
| Geo40D-SyntheticCapacity | 72 | 6,650,371 | Synthetic capacity qualification |
| Geo40E-HistoricalCapacity | 52 | 258,054,816 | Nine historical capacity databases and reports |
| geocities-native | 475 | 9,903,922 | Geo14-20 native diagnostics, scripts, logs, source |

Inaccessible or unverified locations:

- `/home/n100` is owned by another account with mode `0750`; the `geocities` account
  cannot read its top level. Its directory link count is 49, while 32 child
  directories are bind-mounted. Up to about 15 additional entries may exist under
  `/home/n100`; their names and contents cannot be determined without access.
- `/root`, `/var/lib/docker` contents and other users' homes are not readable.
- No external SSD or archive disk is mounted under `/media` or `/mnt` at audit time.
- The permanent private Google Drive handover and any N100-account private evidence
  were not accessible from this session.
- Mainframe infrastructure was neither inspected nor modified.

## 3. Research Chronology Reconstructed from Mounts and Git

Private `GeoXX` directory labels and public commit labels overlap but are not always
one-to-one; mapping below uses file contents, blob identity, commits and dates.

- **Geo14-20 native validation (13th-14th December 2026).** N100 capability and
  containment work: delegated cgroup lifecycle, scalar LZMA1EXT ABI, independent
  7zz oracle, disk/virtual cursor trials, watchdog and two-stage decoder receipts.
  `geocities-native` contains 475 files, including 334 non-Git file instances not
  present in commit trees: C launchers, supervisors, experiment pins, captured
  receipts and logs. Its `source` snapshot matches commit
  `7f18020ba960f9bc9b1442dc85b0f96fcf94aa9a` file-for-file (141 files) and is
  redundant. Live fs-verity and delegated cgroup limits remained unavailable or
  restricted; the specialist containment campaign was suspended, not waived.
- **Geo21 source acquisition and synthetic demo (14th December 2026).** The private
  `Geo21-Archives` directory holds eight source files (18.13 GB) from Archive.org
  items, including both SpindleyQ archives, the JCN grab, Latecomer, both Santiago
  files and two single-volume 7z extracts of `geocities/YAHOOIDS` TAR data. Public
  commits `54d7ae5` and `70e510f` use the same Geo21 label for the synthetic browsable
  demo; they are a separate line of work from the private archive staging directory.
- **Geo22 real bounded pilot and storage variants (14th December 2026).** The first
  script (`pilot.py` blob `7837696b...`, commit `b9f6649`) reconstructed the
  208,422,572-byte mirrors-SpindleyQ archive into 7,134 files: 3,694 entries, 3,565
  regular files, 3,486 distinct payloads, 231,670,740 payload bytes, 48 sites and
  14,305 missing references. Later iterations added two-archive combination
  (`46ca599`), source-affine resolution (9,362 affine references, 81 conflicts),
  content-addressed payload storage (605,839,517 logical bytes reduced to
  382,923,796 stored bytes) and browsing aliases. All historical `pilot.py` blobs
  exist in Git history.
- **Geo23-25 browsing, chronology and acceptance scripts (14th December 2026).**
  Mounts contain historical pilot scripts for browse/replay, case groups, date
  evidence, missing reports and verifier automation, without retained full outputs.
  Public commits `4acdbca` through `f058f31` implement the corresponding features.
- **Geo24 three-archive reconstruction (14th December 2026).** The JCN-inclusive
  three-archive run produced 82,071 entries, 77,521 regular files, 70,310 distinct
  payloads, 1,899,893,106 logical payload bytes, 30,959 HTML pages plus 60 CSS
  (31,019 text sources), 604,346 missing references, 483 missing-reference
  conflicts, 978 conflicting URL keys and 9,362 source-affine references across 27
  hosts (592 sites in the summary's crude grouping; 2,347 candidate site groups
  under the browser's path-shape heuristic). Its 259,799,730-byte manifest (SHA-256
  `c8b853c365689facdd7bb1ec1ded0dffb0cfed58dfba01b89641a3812579033e`)
  is the base for later catalogue and metadata studies.
- **Geo26 catalogue and missing stage records (14th December 2026).** `Geo26C`
  imported the Geo24 manifest into a 535,449,600-byte SQLite catalogue: 82,071
  records, 604,346 missing rows and 9,362 source-affine rows. `Geo26D` is empty;
  Geo26A/B and the reason for the empty D directory are not present in accessible
  mounts. Public documentation does not record Geo22-26 private outputs in detail;
  this audit reconstructs them from mounts and Git history.
- **Geo27-35 (14th-15th December 2026).** Public GitHub documentation, commits and
  CI record catalogue queries, resumable staging/publication, synthetic capacity
  profiles, adaptive storage v1/v2/v3 and cumulative CI. No dedicated Geo27-35
  directories exist in the accessible research mounts; raw native logs for those
  stages are absent here and may exist only in private off-mount records.
- **Geo36 adaptive/native synthetic capacity (15th December 2026).** Two mounts hold
  source snapshots matching commits `746575d8...` and `ed9ea60e...` plus benchmark
  logs. Earlier raw `source.tar.gz` and `code.tar` copies are redundant with Git.
- **Geo37 metadata distribution and probe multiplicity (15th December 2026).** The
  aggregate logs record 604,346 missing occurrences, 550,757 not-captured
  occurrences classified into 3,669,327 postings and 1,388,668 distinct keys;
  multiplicity groups 1/2/3+ are 994,214/226,984/167,470 keys and
  994,214/453,968/2,221,145 postings. The 87,932,928-byte scratch database holds
  only mode/host/path/count rows. The generating script was not found on the mounts
  or in Git.
- **Geo38 representative selection (15th December 2026).** A metadata-only selection
  chose 192 representative and 64 challenge sources from 31,019 text sources,
  41,438 historical missing occurrences, 97 conflicts and two malformed occurrences,
  totalling 10,066,868 logical payload bytes. The private selection binding is
  183,297 bytes; code snapshots match commit `7e311fcc...`.
- **Geo39 batches (15th December 2026).** Geo39A planned 15 whole-source batches.
  Geo39B qualified the integration on an invented fixture. Geo39C accepted batch 1,
  Geo39D accepted batches 2-6 (all 192 representative sources), and Geo39E accepted
  batches 7-13 and 15 (63 challenge sources). Combined accepted totals are 255
  sources, 46,225 references, 303,351 postings, 47,821,017 canonical event bytes and
  9,996,035 logical payload bytes. The non-Git planner, reader and qualification
  scripts exist only on the N100 mounts.
- **Geo40 refusal and physical capacity (15th-16th December 2026).** Batch 14 was
  adjudicated by strict refusal at reference ordinal 120: 119 prefix references,
  720 postings and 126,789 partial event bytes; it is retained as partial evidence,
  not an accepted complete reparse. Geo40D qualified the synthetic diagnostic on
  nine layouts. Geo40E measured the 255 accepted sources across nine V1/V2/V3
  databases (combined main bytes 51,113,984 / 44,064,768 / 33,120,256) and retained
  reports and databases.
- **Geo41-43 (16th December 2026).** Bounded dependency collection code and
  documentation are in Git only. The 1st January 2027 owner checkpoint explicitly
  makes these proposed stages optional rather than prerequisites for a useful
  scoped private browsing result.

Documented unsuccessful or rejected approaches remain valid evidence: the initial
native Geo14 oracle pin mismatch was a permissions/umask issue and was corrected; the
first Geo16 B6 external preparation STOP was corrected with inherited read-only null
stdin; the Geo36 distribution fixture initially failed because source and output
directories overlapped and was fixed in fixture-only commit `746575d`; the first
Geo39B launcher checksum parser consumed build-summary output and was corrected;
live fs-verity returned ENOTTY and delegated cgroup capability remained unavailable
in hosted CI; Stage D, Phase 5F and production deployment were never activated.
These items are not reopened by this audit.

## 4. Reconciliation with GitHub and Missing Artefacts

- The public repository is authoritative for code, documentation, tests and CI
  history. All five public refs (`main`, `2022-archived`, `WIP-Ubuntu-22.04`,
  `archive/main-pre-geo22-alpha` and `pull/1`, `pull/2` refs) are reachable. A fresh
  clone of `https://github.com/NixMcRetro/GeoCities.git` at
  `25da882e0a75fad683572cf0f2f8dfdd2c8de4b9` compiled and passed 42 targeted tests.
- All 15 historical `pilot.py` snapshots in Geo22-25 match Git blobs; they are not
  unique losses. The Geo38 and Geo39B `code` directories and `code.tar` copies match
  their stated commits file-for-file. The Geo36 and `geocities-native` source trees
  match Git commits exactly.
- **513 non-Git file instances (10,319,296 bytes; 307 unique contents,
  6,643,216 bytes) were found outside Git**, concentrated in Geo36-40 and
  `geocities-native`. They include private batch/selection bindings, receipts,
  observation streams, logs, synthetic fixtures, native experiment scripts, C
  launchers and captured native evidence. They are the main knowledge that exists
  only on the N100.
- Some accepted findings depend on these private artefacts: Geo39/40 evidence
  pins and streams, Geo37 probe aggregate derivation (generator script missing),
  Geo38 selection binding, and Geo14-20 native evidence. Public summaries alone are
  not sufficient to reconstruct or verify those exact historical runs without
  private evidence or fresh execution.
- Missing or unverified items: Geo26D is empty and Geo26A/B are absent; Geo27-35 raw
  native logs are absent from mounts; the Geo37 probe database generator is absent;
  the large Archive Team main collection is not present on accessible mounts (only
  the eight bounded source files); the permanent private Drive handover and the
  inaccessible `/home/n100` entries were not inspected.
- Hypothesis to test later: whether regenerating Geo39/40 from preserved original
  archives plus corrected path adapters and retained scripts reproduces the exact
  streams independently. This has not been attempted because it requires original
  archive access/ingestion approval and potentially long runs.

## 5. Artefact Classification

| Artefact | Classification | Evidence / disposition |
| --- | --- | --- |
| Public repository and all refs | Reproducible from GitHub; offline copy retained | Fresh clone verified at `25da882e`; Git bundle in private package |
| Four Geo21 main-collection source files (606,903,954 B: mirrors/unmangled SpindleyQ, two 7z sample pieces) | Recoverable via public patched torrent subject to peer availability; local copies still unique on N100 | MD5/SHA-1 match Archive.org metadata; paths/sizes present in patched torrent; local mirrors file matched first 12 full 16 MiB piece hashes (201,326,592 B); Archive.org HTTP data files restricted (401) |
| Four Geo21 supplement archives (17,523,763,033 B: Latecomer, Santiago ZIP, Lord Nightmare TAR.GZ, JCN) | Not established as publicly recoverable; treat as irreplaceable | MD5/SHA-1 match Archive.org metadata, but items are access-restricted with original files private and HTTP 401; absent from patched torrent; no verified mirror found |
| Geo22-Pilot reconstruction | Reproducible from originals and historical Git code; verified experimentally | Full 7,134-file, 464 MiB tree byte-identical on rebuild |
| Geo22-Combined/Affinity/Objects, Geo24-JCN outputs | Reproducible from originals and pinned Git code; not all re-run at full scale | Historical code blobs present; Geo22-Pilot mechanism validated; Geo24 4 GiB output not recreated |
| Geo26C catalogue | Reproducible from Geo24 manifest and historical builder; verified experimentally | Byte-identical 535,449,600-byte SQLite rebuild; not copied to private package |
| Geo26D | Temporary/empty or missing evidence | Zero files; stage explanation unresolved |
| Geo38 selection binding, Geo39 plans/receipts/streams, Geo40 refusal | Irreplaceable private evidence in practice; retained only on N100 | Streams and receipts independently hash-verified; two passes byte-identical; one copy retained in private package |
| Geo37 probe-counts database and aggregates | Derived metadata evidence; generator missing | Aggregate log retained; scratch database retained privately to avoid loss of method details |
| Geo36-40 logs, scripts, synthetic fixtures | Irreplaceable historical evidence or private procedure; retained | 513 non-Git instances; large generated DBs/sites omitted where reproducible |
| Geo40E nine historical capacity databases | Reproducible from retained streams, catalogue, scripts and pinned environment; reports retained | Report sizes, page counts and integrity independently checked against databases; databases not copied |
| Geo40D synthetic outputs and databases | Reproducible synthetic fixtures | Scripts, logs and checksums retained; large generated outputs omitted |
| Geo36/Geo39B code snapshots, `source.tar.gz`, `code.tar` | Redundant | Exact Git commit trees verified |
| `geocities-native` source snapshot | Redundant | Exact 141-file match to commit `7f18020b` |
| `7zz` copies, liblzma development package | Downloadable/pinned or redundant | One copy of 7zz and headers are in package as convenience; upstream pins recorded in existing decoder gate |
| `/home/n100` unlisted entries, external SSD, private Drive | Uncertain/inaccessible | Must be inventoried or explicitly accounted for before erasure |

## 6. Private Preservation Package

A private archive was created at the local ignored path
`.geocities-private/preservation-2027-01-01.tar.xz` (26,064,184 bytes; refreshed
1st January 2027 with recovery metadata, Git bundle through `abfa5f2`, aggregate
reference/redirect/missing-audit evidence, private meta-refresh observation records,
GEO49 private recovery/migration artefacts and updated validation records; exact
SHA-256 in the sidecar file), verified by extracting and checking all 565 entries.
**Off-N100 copy milestone (1st January 2027):** the owner copied the initial package
to MacBook Air as `GeoCities-preservation-2027-01-01.tar.xz` and verified SHA-256
`a932a83971098954bc7204927a126bddc404be84d249f5986753cbc9efee42ba`
(tagged GREEN); this is recorded as PASS and the audit is not repeated. The refreshed
local N100 package has SHA-256
`5514675305000a9c88406491f651725aeb8b3001ffd0f99863936448c924b2c9` and is not yet
part of that off-N100 copy.

The initial off-N100 package contains:

- all 513 unmatched non-Git research files, preserving relative directory structure;
- one copy of each of the 14 accepted private observation streams plus the batch-14
  partial refusal stream; the excluded second passes are byte-identical and their
  paths/hashes are recorded;
- the Geo37 probe database;
- the Geo24 base manifest, all derived summaries, checksum pins, the historical
  catalogue builder and the Geo26C completion report;
- a verified all-refs Git bundle of the public repository (through commit `abfa5f2`);
- Archive.org source provenance and checksums (originals not duplicated);
- `MANIFEST.tsv`, `CHECKSUMS.sha256` and validation records.

The subsequent local N100 refresh adds the source-recoverability audit, the patched
GeoCities torrent metadata and its SHA-256, aggregate reference-audit output, the
Git bundle through `abfa5f2`, aggregate reference/redirect/missing-audit output,
private meta-refresh observation records, GEO49 private inventory/migration/backup
plans and updated validation notes. Extraction of the refreshed local package
verified all 566 checksum entries with zero failures. The package deliberately excludes the 18.13 GB originals, the 535 MB
Geo26C catalogue (experimentally reproducible), the 259 MB reconstructed
sites/payloads and the 216 MB Geo40E databases (reproducible outputs); exact rebuild
instructions and pins are retained.

## 7. Experimentally Verified Reproducibility

| Experiment | Result |
| --- | --- |
| Fresh public clone from GitHub | HEAD `25da882e0a75fad683572cf0f2f8dfdd2c8de4b9`; compile all succeeded; 42 targeted tests passed in 28.327 s |
| Geo22-Pilot rebuild from `geocities-mirrors-SpindleyQ.tar.gz` using historical commit `b9f6649` code | 7,134 files, 464 MiB; manifest SHA-256 `cb87b62a...`, summary `e7476c26...` and full tree digest `3806b9b7e806e9acba2b3029c845fce04cf7775596e19ccd5774a80560a9d068` all identical; 11.06 s wall, 60,552 KiB peak RSS |
| Geo26C catalogue rebuild from Geo24 manifest using historical builder blob `10bc1f22...` | 535,449,600 bytes; SHA-256 `64e781d2c5b8f159d0836ec8c04eefca2851482e0053b9b76b89d0310676c014` byte-identical; 32.33 s wall, 30,332 KiB peak RSS |
| Geo39/40 evidence hashes | All 14 accepted observation streams and batch-14 partial stream match receipt digests; pass pairs byte-identical; totals match public gate values; all receipts self-consistent |
| Geo40E report-to-database consistency | All nine SQLite databases match reported main bytes, page counts and zero freelist; integrity check `ok` |
| Archive.org source integrity | All eight Geo21 files match published MD5 and SHA-1 metadata for the mapped items/paths; item access is restricted (HTTP 401 for original data files) |
| Patched torrent recoverability | 688,701,020,706-byte torrent metadata saved; four local files match torrent paths and sizes; local mirrors file matched first 12 full 16 MiB piece hashes (201,326,592 B); public tracker reported active peers at audit time |
| New `verify-workspace` command | 15 pilot tests passed in 26.394 s including temporal-version regression fixture; retained two-archive Geo22-Objects verified (13,126 records, 9,773 payload objects, 12,616 presentation files, 52,913 missing references) in 20.64 s at 132,224 KiB peak RSS; retained three-archive Geo24-JCN verified (82,071 records, 70,310 payload objects, 77,519 presentation files, 604,346 missing references, manifest SHA-256 `c8b853c3...`, summary `8fd61238...`) in 146.98 s at 926,232 KiB peak RSS |
| Browser acceptance | `verify-browse` passed on retained Geo22-Objects: 13,126 records, 52,913 missing references, 1.83 s, 132,236 KiB peak RSS |
| Code CI after `verify-workspace` push | Ubuntu 26.04 reconstruction-fast and catalogue-fast runs both completed success at exact commit `b6298cf`; reconstruction-fast also passed for temporal-fixture commit `e6f38e2` (run 53075657086) |
| Original-reference retention and addressing fixtures | Commit `4afde63`: `missing`/`source_affine` retain `ref`, missing detail displays it, catalogue regeneration stays consistent; 17 pilot tests pass in ~26.5 s; 36/37 catalogue-query tests pass locally (one pre-existing non-root permission test); reconstruction-fast run 53077043563 and catalogue-fast run 53077042384 both completed success |
| Reproducible aggregate reference audit | Commit `fd87fc4`: `reference-audit` emits aggregate-only census with synthetic fixture proving no private host/path output; 18 local pilot tests passed in 26.338 s; Geo24-JCN run 108.42 s, 926,488 KiB peak RSS, 1,057,027 parsed reference occurrences; reconstruction-fast run 53077892721 and catalogue-fast run 53077892686 both completed success; docs commit `afab136` skips CI |
| Meta-refresh redirect evidence audit | Commit `eeae4c0`: read-only `redirect-audit` with quoted/unquoted/non-standard syntax, no-follow classification, optional private exclusive JSONL sidecar and count-limit cleanup; reference-audit v2 distinguishes elements from extractable targets. Local 19 pilot tests passed in 26.300 s. Geo24-JCN: redirect-audit 55.06 s, 926,008 KiB, 192 elements/190 targets on 191 pages, 37 resolved targets, 143 path-shape changes, private evidence 192 records/245 KiB SHA-256 `e24d62f3...`; reference-audit v2 108.65 s, 926,508 KiB. reconstruction-fast run 53079250619 and catalogue-fast run 53079250526 both completed success at `eeae4c0` |
| Missing-reference population audit | Commit `66d2f0a`: manifest-only `missing-audit` with aggregate-only fixture covering repeat/source-site/archive spread, platform categories and no private leakage. Local 20 pilot tests passed in 26.555 s. Geo24-JCN: 9.50 s, 1,104,764 KiB, 604,346 occurrences, 264,729 unique targets, 71,779 repeated targets covering 411,396 occurrences, 30,290 multi-source-site targets (max 2,233 sites), 4,719 multi-archive targets. reconstruction-fast run 53079764162 and catalogue-fast run 53079764127 both completed success at `66d2f0a` |
| GEO49.1 deployment hardening release candidate | `abfa5f2`: root-staged manifest-verified package `geo49-1.1.0`, transactional unit-state rollback, owned-vs-manual mounts, approved storage UUID/device identity fail-closed, recursive direct-source protection, ACL/xattr/hardlink/nanosecond manifests, unconditional `/srv/geocities` backup rejection, isolated OpenCode v2.7.0 interruption harness. Existing 11 + 14 new hardening tests = 25 pass; live read-only preflight PASS with storage identity; rendered units verify; full Ubuntu 26.04 compatibility run `53095509784` completed success all six jobs at `abfa5f2`. No privileged install/activation/migration/backup/deletion/secret access/reboot validation |
| GEO49 persistent recovery/migration package | Commits `c3ff625`, `3b75a76`, `4210cec`: root-owned mount manager/preflight/installer/rollback and systemd unit templates plus maintained-rsync manifest/copy/backup tooling documented in GEO49-RECOVERY-AND-MIGRATION.md. Local 11 synthetic tests pass; live read-only preflight PASS; rendered units verify clean; private 32-entry inventory verified against live mountinfo; read-only metadata inventory and canonical migration/cleanup/backup plans recorded privately. Full Ubuntu 26.04 compatibility run `53092159038` completed success for all six jobs (non-scale plus all five scale shards) at `4210cec`. No privileged install, service/mount change, migration, deletion, secret access or reboot validation performed |
| Git tree identity | Geo36 sources, Geo38/Geo39B code snapshots and native `source` match stated Git commits file-for-file |

Theoretical but not experimentally revalidated here: Geo22-Combined/Affinity/Objects
and Geo24-JCN full reconstructions, Geo40E regeneration from streams, and Geo14-20
native capability experiments requiring cgroup/fs-verity facilities. They retain
exact code/input pins but should be rechecked on the replacement host when needed.

## 8. Clean-Install Reconstruction Instructions

Target: Ubuntu Server 26.04.1 LTS x86-64, dedicated unprivileged account, case-sensitive
ext4 workspace, read-only source archives, at least 4 GiB free scratch for the
bounded pilot and additional space for full multi-archive work.

1. Install a current Python 3.12+ (host had 3.14.4), Git, `ca-certificates`, `tar`
   and `unzip`. The alpha software itself needs only the Python standard library and
   SQLite 3.46.1; it does not need PostgreSQL or third-party Python packages.
2. Optional decoder/containment reproduction installs the reviewed CI packages:
   `libarchive13t64` (3.8.5-1ubuntu2.x floor `3.8.5-1ubuntu2.4`),
   `libseccomp2` (2.6.0 floor `2.6.0-2ubuntu5`), `liblzma5` (5.8.3 floor
   `5.8.3-1ubuntu0.1`), and optionally a C compiler with liblzma headers for the
   scalar ABI trial. Independent synthetic 7z tests use the pinned upstream `7zz`
   26.06 asset by `scripts/fetch_7z_oracle.py`; do not install the ESM-only distro
   package as a substitute.
3. Clone the public repository and configure the human identity:
   `git clone https://github.com/NixMcRetro/GeoCities.git`, then set
   `user.name "Nix McRetro"` and
   `user.email "15711297+NixMcRetro@users.noreply.github.com"` locally. The N100
   deploy key is a machine credential and was intentionally not copied; add a new
   deploy key to GitHub for a replacement host if pushing is required.
4. Compile and test:

   ```sh
   python3 -m compileall -q geocities_rebuild scripts tests
   PYTHONPATH=tests python3 -m unittest -v test_international_pilot test_catalogue \
     test_dependency_collection test_dependency_coverage \
     test_dependency_catalogue_coverage test_dependency_shard_observations \
     test_dependency_shard_store test_dependency_collection_queries \
     test_representative_dependency_trial test_geo21_demo
   ```

   The verified fresh-clone run passed 42 tests in 28.327 s. Full discovery is
   `python3 -m unittest discover -s tests -v`; the hosted suite partitions scale
   fixtures separately and is resource-intensive.
5. Restore the original source archives to a read-only directory. The four
   supplement archives must come from a durable off-N100 copy because Archive.org
   access is restricted; the four main-collection files can be restored from a local
   backup or selectively from the patched torrent (require owner approval for
   downloads over 100 MB). Verify the checksums listed below. Restore the private
   package from an off-N100 copy with `sha256sum -c CHECKSUMS.sha256` before
   unpacking into a private directory outside the public repository.
6. Reproduce the bounded pilot from a verified archive:

   ```sh
   git show b9f6649:geocities_rebuild/international_pilot.py > /tmp/pilot.py
   python3 /tmp/pilot.py build /path/to/geocities-mirrors-SpindleyQ.tar.gz \
     /tmp/pilot-rebuild --sha256 \
     06d5c0e0074911d0978381f35c72918bac84c3e6dc5be416bf58045e89ba7131
   ```

   Expected manifest SHA-256 `cb87b62a2fd15849c956eaa12da9144c4fe67374ad358443ba7e0d838c016685`,
   summary `e7476c26c13aa54a7a6cb0b1d94c46a715b4b83d549d7f4ec89ed7370d2d45d2`,
   and full-tree digest given in Section 7. Serve privately with the same script's
   `serve` subcommand on loopback; do not expose archived content publicly.
7. Rebuild the Geo24-derived catalogue when needed using the historical builder:

   ```sh
   git show 748ab93:geocities_rebuild/catalogue.py > /tmp/catalogue.py
   python3 /tmp/catalogue.py /path/to/Geo24-JCN/reconstruction /tmp/catalogue
   ```

   The verified result was 535,449,600 bytes with SHA-256
   `64e781d2c5b8f159d0836ec8c04eefca2851482e0053b9b76b89d0310676c014`.
8. For historical Geo37-40 audits, adapt the preserved private scripts' hard-coded
   `/home/n100/...` paths to the replacement layout, preserve independent pins and
   private permissions, and re-verify stream/receipt hashes before accepting output.
   Do not weaken refusal or coverage checks to force a pass.
9. After any rebuild or transfer of a completed current-layout reconstruction, run
   `python3 -m geocities_rebuild.international_pilot verify-workspace <workspace>`
   and compare reported manifest/summary digests with the expected pins. Also run
   `verify-browse <workspace>` to exercise the private browsing routes.
10. Original sources used by the bounded three-archive studies (all checksums matched
    Archive.org metadata at audit time; Archive.org data-file access is now
    restricted, so see the recoverability split above):

| Archive file | Bytes | SHA-256 | Archive.org item / path |
| --- | ---: | --- | --- |
| `geocities-mirrors-SpindleyQ.tar.gz` | 208,422,572 | `06d5c0e0074911d0978381f35c72918bac84c3e6dc5be416bf58045e89ba7131` | `2009-archiveteam-geocities-part1` / `ARCHIVES/geocities-mirrors-SpindleyQ.tar.gz` |
| `geocities-unmangled-SpindleyQ.tar.gz` | 337,243,769 | `1cc1d12ac99b698468738b3d7a758296f690ad00b70511ab345425f48382ffa3` | `2009-archiveteam-geocities-part1` / `ARCHIVES/geocities-unmangled-SpindleyQ.tar.gz` |
| `geocities.jcn-grab.tar.bz2` | 941,507,126 | `a71c706c38a6d7e59bdfa7514e608066139d01d927cf4e727af717b97873f4e9` | `geocities-jcn-pack` / `geocities.jcn-grab.tar.bz2` |
| `gc.tar.xz` | 9,124,340,888 | `df73641cbbf31f77484e9b0fad34f6720ba3b0ac3a50245386372dce399de1b6` | `archiveteam-geocities-latecomer` / `gc.tar.xz` |
| `2012-06-geocities-catchup.zip` | 6,941,621,798 | `2041015755d5bedf3d5c1252218fed78cbcdd2089f1281fcc0893018ff9255dc` | `archiveteam-geocities-santiago` / `2012-06-geocities-catchup.zip` |
| `archived_geocities_stuff_by_lord_nightmare.tar.gz` | 516,293,221 | `20b71c47abfa57f2fbff09ef7f187706e471e0164b42a7eda7c402d2d3ca8cd1` | `archiveteam-geocities-santiago` / `archived_geocities_stuff_by_lord_nightmare.tar.gz` |
| `geocities-d-n.7z.001` | 29,638,873 | `0ca5662463dac88a808b2beb9d87b1224dc80029a94ee100eeb2d12d2318fd5e` | `2009-archiveteam-geocities-part2` / `geocities-d-n.7z.001` |
| `geocities-G-e.7z.001` | 31,598,740 | `d75cb33049f7b8de82672a462b3694cc7806b907545ab1be5f9156a8560b862a` | `2009-archiveteam-geocities-part6` / `geocities-G-e.7z.001` |

## 9. Outstanding Preservation and Reproducibility Work

Priority before declaring the N100 disposable:

1. Initial private-package off-N100 copy is **PASS** (owner-verified on MacBook Air,
   SHA-256 `a932a839...`); do not repeat the completed audit. Optionally copy the
   refreshed local package (26.1 MB, SHA-256 `55146753...`) or retain its small
   recovery/audit/GEO49 additions separately; confirm the off-N100 copy remains
   intact.
2. Obtain owner/root inventory or explicit confirmation for the unlisted entries
   under `/home/n100`, the external SSD and the private Drive handover; determine
   whether any further unique research artefacts exist; run the targeted read-only
   diagnostics in Section 11.
3. Prioritise durable backup of the four supplement source archives
   (17,523,763,033 bytes; not established as publicly recoverable), and ideally all
   eight originals. The four main-collection files are recoverable via the public
   patched torrent only while peers remain available, so do not rely on that as the
   sole backup.
4. No main ArchiveTeam collection acquisition is required for a scoped useful
   browsing result now; retain the patched torrent metadata for selective recovery.
   The planned 1 TB source + 2 TB working drives would make future full-collection
   expansion potentially feasible with partitioned/streaming/on-demand
   architecture, but the drives are not installed and no download should start
   until capacity and plans are approved (see [scope assessment](SCOPE-ASSESSMENT.md)).
5. On a replacement host, repeat the clean-install reproduction and, when approved,
   revalidate the un-rerun Geo22/Geo24 and Geo40E paths and native capability gates.
6. Keep all private evidence outside Git; never commit original archives, raw
   manifests, streams or credentials.

## 10. Roadmap Revision After the Owner Checkpoint

The 1st January 2027 owner checkpoint and long-term objective clarification remain
controlling. The bounded current collection is a research, development and
validation test bed for an eventual historically faithful reconstruction potentially
incorporating the full Archive Team collection and complementary sources.
Preservation independence and a useful, private, preservation-safe test-bed
browsing milestone take precedence over speculative storage or collection
architecture, but the test-bed milestone is not the overall project completion.

- **P0: preserve and decouple from the N100:** complete the checklist in Section 9;
  maintain this audit and the private package; keep tested reconstruction
  instructions current.
- **P1: test-bed browsing milestone and long-term historical fidelity:** the
  existing `international_pilot` already builds and serves a private static site,
  retains raw payloads and occurrences, reports missing/conflicting references and
  supports browse/replay/case/date views from clean-install stdlib software. A
  read-only `verify-workspace` integrity check was added on 1st January 2027. Next
  work should validate the outcome end-to-end from preserved sources on a
  replacement host, then continue evidence-led research into temporal/version
  reconstruction policies, merge/alias/redirect behaviour, cross-source recovery,
  authenticity classification and reversible decision provenance using representative
  regression fixtures. The current working pilot is an interim test-bed baseline,
  not completion of the ultimate historically faithful reconstruction; full
  comparison and priorities are in [scope assessment](SCOPE-ASSESSMENT.md).
- **Deferred optional engineering:** Geo41D2B exact/folded union, Geo41D2C missing-ID
  shifts, Geo41E integration, further V3 storage optimisation/default promotion,
  additional large synthetic capacity profiles and collection-scale packaging are
  not required to deliver a scoped browsing result. Retain their code and evidence,
  but do not treat them as prerequisites. Revisit only with a concrete user-facing
  need and explicit approval.
- **Unchanged gates:** original-data reprocessing, downloads over 100 MB, service or
  host changes, production deployment, archived-code execution and public exposure
  still require separate approval. V3 remains opt-in; V1 remains default.

## 11. Owner Read-Only Diagnostics for Inaccessible Locations

These commands request only file metadata, names and checksums; they read no
archived page contents and make no changes. Run as the `n100` owner (or an
administrator where required), keep raw output private, and return only the
sanitised summary/names of additional artefacts to the project.

### 11.1 Minimal Information Required

1. Names and top-level metadata of any `/home/n100` entries not among the 32 mounted
   research directories, plus file counts/sizes for those extras.
2. Any additional `.torrent` files, checksum lists (`*files.xml`, `*.sha1`,
   `*.sha256`, `*.md5`) or copies of the eight source archives elsewhere under
   `/home/n100` or other storage, by filename/size only initially.
3. Confirmation of external/removable block devices (size, filesystem, label/UUID,
   mountpoint) without mounting anything.
4. Whether the permanent private Drive handover exists independently of the N100,
   its location type (mounted path or remote), and whether it contains original
   archives or private evidence not in the preservation package.
5. For any candidate backup copy of the eight originals, `sha256sum` results
   compared with the values in Section 8 (hash values only; no file contents).

### 11.2 Commands

```sh
# 1. List names only of /home/n100 entries that are not among the mounted dirs.
#    Output is private; return only the extra names/basic metadata.
comm -23 \
  <(find /home/n100 -mindepth 1 -maxdepth 1 -printf '%f\n' | LC_ALL=C sort) \
  <(findmnt -rn -o TARGET | sed -n 's#^/run/geocities-research/##p' | LC_ALL=C sort) \
  > /tmp/n100-unlisted.txt

# If the previous command printed names, inspect metadata/counts only for each:
while IFS= read -r name; do
  p="/home/n100/$name"
  echo "== $name =="
  stat -c '%F %a %U:%G %s %y' -- "$p"
  find "$p" -xdev -type f -printf '.' 2>/dev/null | wc -c
  du -sb -- "$p" 2>/dev/null
  find "$p" -maxdepth 2 -type f -printf '%s %P\n' 2>/dev/null | head -50
done < /tmp/n100-unlisted.txt > /tmp/n100-unlisted-summary.txt

# 2. Filename/size-only search for source archives, torrents and checksum files
#    under /home/n100 (no contents opened).
find /home/n100 -xdev -maxdepth 6 -type f \
  \( -iname '*.torrent' -o -iname '*files.xml' -o -iname '*.sha1' \
     -o -iname '*.sha256' -o -iname '*.md5' -o -iname 'gc.tar*' \
     -o -iname '*catchup*' -o -iname '*jcn*' -o -iname '*spindley*' \
     -o -iname '*lord_nightmare*' \) \
  -printf '%s %p\n' 2>/dev/null | LC_ALL=C sort -k2 \
  > /tmp/n100-candidate-source-files.txt

# 3. Read-only storage/mount inventory; do not mount or modify anything.
findmnt -rn -o TARGET,SOURCE,FSTYPE,OPTIONS > /tmp/storage-mounts.txt
lsblk -o NAME,SIZE,FSTYPE,UUID,LABEL,MOUNTPOINTS > /tmp/storage-blockdevices.txt
ps -eo user,pid,args | grep -Ei 'rclone|gdrive|googledrive|syncthing|nextcloud|drive' \
  | grep -v grep > /tmp/storage-sync-processes.txt

# 4. Optional administrator-only filename-only check of common other locations.
#    Review whether access is appropriate first; no contents are sent.
find /root /srv /opt /var/lib -xdev -maxdepth 4 -type f \
  \( -iname '*geocities*' -o -iname 'gc.tar*' -o -iname '*jcn-grab*' \
     -o -iname '*spindley*' -o -iname '*catchup*' \) \
  -printf '%s %p\n' 2>/dev/null | LC_ALL=C sort -k2 \
  > /tmp/other-source-files.txt

# 5. Hash any candidate backup copies against the Section 8 SHA-256 values.
#    Replace PATHS with the candidate copy paths; report hash matches only.
sha256sum -- PATHS
```

If any source archive or unlisted directory is found, the next step is to decide
whether it should be copied off the N100 or into the private package; do not paste
private filenames, archive lists or content into the public repository.
