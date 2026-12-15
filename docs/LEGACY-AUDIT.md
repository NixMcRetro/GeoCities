# Legacy migration audit – 13th December 2026

**Status note (15th December 2026 AEDT):** Historical static audit, not permission to execute legacy code. Remaining detailed adjudication and provenance checks remain open. See [Current Project Status](CURRENT-STATUS.md) for controlling operational status. Dated entries below are preserved evidence, not current branch or approval instructions.

Static review, not execution. Baselines: [2022-archived](https://github.com/NixMcRetro/GeoCities/tree/7dbc1807692c909450c8b93bc9ee2827c819cd37) and [WIP-Ubuntu-22.04](https://github.com/NixMcRetro/GeoCities/tree/bc139883ffa584b838452b0cb40de6705e79f8fe). Every script/config/SQL path is mapped below; the long hand-curated lists were inspected for structure and representative operations, not individually adjudicated. No legacy program is approved for execution. Preserve licensing and attribution.

## Numbered pipeline

Paths relative to scripts/geocities.archiveteam.torrent/. All entries except 000b differ between branches; the 22.04 README explicitly records abandonment at GeoURLs (012), blocking 013.

| Legacy file | Purpose and hazard | Replacement / acceptance fixture |
|---|---|---|
| 000a-setup.sh | Ubuntu 12.04/22.04 packages, fixed paths, PostgreSQL 9.1/14, trust auth, superuser and reboot | Optional least-privilege installer and TOML, dependency preflight; no OS upgrade or service change by default |
| 000b-download-checksum-lists.sh | Eight Archive Team XMLs plus three supplement XMLs; writes into source; legacy HTTP | Explicit metadata acquisition into separate directory, HTTPS, approved network use, pinned manifest provenance |
| 000c-geo-torrent-checksums.pl | MD5 XML comparison, reconstructs LOWERCASE/UPPERCASE/NUMBER folders, generates rm/wget commands; shell interpolation, numeric classification questionable | Streaming verification, exact path mappings, structured missing/mismatch report; never repair in place; test digits, upper/lower, spaces, shell metacharacters, malformed XML |
| 001-decrunch.sh | Deletes zero-filled volumes and metadata in source, parallel 7z split volumes, -aou renames, deletes assumed duplicates | Classify zero-filled volumes; verify all parts, isolate each archive, bound RAM/temp space; retain duplicate member identities and errors |
| 002-untar.sh | Nested tar extraction, deletes intermediate tar on success, supplements xz/bz2/zip/gz | Safe stream or isolated staging with limits; verify extraction, preserve parent/member provenance; tar traversal, duplicate names, truncation, special files |
| 003-remove-symlinks.sh | 2022 extracts embedded Chronomex from YAHOOIDS then deletes symlinks; 22.04 moves Chronomex into 002, deletes links here | Record link target bytes, never follow unsafe links; discover nested archives; loops, dangling and external links |
| 004-normalize-tracking.pl | Overwrites tracking strings in every matching file, restores mtime, whole-file reads | Raw hash remains authoritative; optional derived fingerprint and safe replay transform; similar HTML and disguised extensions |
| 005-merge-geocities-www-geocities.sh | Moves bare host into www, saves conflicts; WIP changes conflict directory | Logical host alias with exact original host and collision provenance |
| 006-merge-YAHOOIDS-www.geocities.sh | Flattens two-level buckets, three merge passes, recursively deletes YAHOOIDS; WIP mixes conflict directory naming | Bucket mapping with verified depth and case; preserve two different captures and original bucket |
| 006a-more-merging.sh | Merges supplements and pic host; purges CR/LF and percent paths, deletes source trees; WIP uses named conflict paths | Versioned collection rules; preserve raw newline, escaped separator and every variant; review every manual exception |
| 006b-merge-regions.sh | Drops selected hosts as junk, collapses others into main; WIP reorganises conflict locations | Host-specific identity and explicit optional cross-host alias; excluded content classified, never destroyed; conflicting regional paths |
| 007-fix-filename-encodings.sh | Hundreds of site-specific convmv invocations and manual renames/deletions; WIP removes some destructive exceptions | Versioned evidence-backed encoding mappings; original bytes unchanged, UTF-8 presentation only; Latin-1, Windows-1251, CP1252, CP1253, KOI8-R, ambiguous sequences |
| 008-handle-questionsmarks.pl | Truncates query suffix, deletes generated index and identical variants, preserves different content, older mtime heuristic; exempts Yahoo search | Exact captured query mapping, separate literal question mark and encoded forms; queryless fallback only if justified; keep timestamps per occurrence |
| 009-case-insensitivity-dirs.sh | 2022 has 328 lines beginning rm, then SQL lowercase grouping; WIP drops purge list and scans whole work tree, helpers still hardcode geocities | Parent-aware case index; preserve removed-list evidence; test nested case collisions, last group, conflict collection boundaries |
| 010-symlink-cancer.sh | Curated recursive subtree deletions/renames, spam classification; WIP changes some paths | Compare subtree fingerprints and detect replay cycles; repeated path segments alone not evidence of duplication; keep all distinct content |
| 011-case-insensitivity-files.sh | SQL lower-name groups then destructive helper; WIP changes scan scope | Exact path first, evidence-backed fallback; same bytes vs different bytes, no arbitrary winner |
| 012-ingest.sh | Moves final trees; drops/recreates tables; file and URL/MIME ingest; WIP documents failure and reversion | Idempotent inventory/metadata transactions, persistent checkpoints, MIME detection with provenance, no production table drops |
| 013-indexes.sh | Queries candidate index files, deletes variants and tags homepage | Directory index classification, explicit selection rules, retain generated listings and conflicting user indexes |

## Shared helpers (identical blob hashes on both branches)

| Path under scripts/ | Replacement contract |
|---|---|
| GeoIngest.pl | Stream SHA-256 and optional legacy SHA-1; no whole-file reads or ambiguous concatenated identity keys. Retain collection, raw path, occurrence identity, mtime, size, agent; checkpoint atomic transactions. Test newline/pipe paths and interrupted batch. |
| GeoURLs.pl | URL mappings separate from occurrences, MIME assertions with agent/version, use GIO/libmagic only if benchmarked; no gvfs-info, no deletion of input list; robust final batch and error report. |
| filter-indexes.pl | Homepage/neighbourhood tags and slash aliases; legacy grouping appears flattened, smartmatch and destructive deletes. Test one/multiple indexes, generated vs user index, last group, exact four-digit home ID. |
| ingest-doubles.pl | Replace newline-delimited lists and decoded lowercase keys with raw BLOB keys and versioned lookup keys. Explicit transaction semantics, indexed grouping. |
| merge_directories.pl | Logical merge; preserve older/newer mtime observations instead of changing target; do not run shell-interpolated checksums or move/delete paths; test quotes, file-directory collisions, same bytes/different timestamps. |
| remove-double-dirs.pl | Group by parent-aware alias, preserve conflicts; legacy final group not flushed, potential no-progress loop; test empty and last group, bounded progress. |
| remove-double-files.pl | Legacy uppercase preference and earliest timestamp are hypotheses, not truth; empty/last group and literal dir bug; preserve case variants and timestamps. |
| proxy/proxy.py | Retire Python 2/Twisted forward proxy (live network fallback, missing hosts.json in trees, whole-file reads). Preserve exact → slash → case → case+slash ordering as a comparison fixture, not unconditional policy; historical host alias and MIME/mtime headers; reject ambiguity and external forwarding. |
| setup/neighborhoods.yaml | Preserve canonical neighbourhood/suburb spellings as attributed data; validate list and case aliases, do not assume exhaustive historical coverage. |

## SQL inventory (identical across both branches)

All paths below relative to scripts/sql/. The legacy separation of facts, URL mappings and inferred properties is valuable. Replace destructive schema creation with versioned migrations; no disabling integrity on live databases. SQLite prototype with foreign keys enabled per connection, binary paths, explicit unique occurrence key, versioned assertions and indexes; PostgreSQL optional.

| File | Migration mapping |
|---|---|
| create/README.txt | Bulk-load/index strategy: benchmark transaction sizes and deferred index build in disposable staging; validate before publication. |
| create/doubles.sql | Retire DROP TABLE and scratch text schema; scoped binary lookup index. |
| create/doubles-indexes.sql | Index canonical lookup key and exact name, test planner. |
| create/files.sql | Split content object from source occurrence; raw byte path, size, mtime, legacy agent/ID where useful. |
| create/files-constraints-indexes.sql | Unique occurrence identity and indexes by collection, path, object, timestamp; measure index cost. |
| create/props.sql | Versioned typed metadata assertions with provenance; multiple values allowed. |
| create/props-constraints-indexes.sql | Foreign keys and assertion indexes; do not copy all redundant indexes blindly. |
| create/urls.sql | URL/alias to occurrence mapping, many-to-many and explicit priority evidence. |
| create/urls-constraints-indexes.sql | Exact and fallback indexes; legacy missing semicolon and trigram extension prerequisites; use query plan tests. |
| do/dump-files.sql | Stream stable cursor or checkpointed rows, not pipe-delimited text. |
| do/find-doubles.sql | Indexed GROUP BY/HAVING or equivalent; explicitly sort by lookup key and stable tie-breaker, benchmark correlated query replacement. |
| do/find-indexes.sql | Classify index.htm/html variants by parent and explicit role; test mixed case. |
| do/nocase_url.sql | Return candidate set, not first arbitrary case match. |
| do/serve_file.sql | Join URL, occurrence, content and selected assertions; avoid ambiguous scalar subqueries; stream bytes with correct headers. |

Other root files: both READMEs are historical workflow evidence; 2022 sources.list is obsolete Precise repositories (retire, never install); .gitignore and AGPL licence/attribution retained as appropriate. No missing historical hosts.json should be fabricated.

## Source facts recovered from scripts

2022 README explicitly says Chronomex compressed inside main snapshot under diomedes.phear.cc; 003 gives YAHOOIDS/d/i/diomedes.phear.cc/~chronomex/geocities, while WIP 002 expects www.geocities.com/diomedes.phear.cc and marks this untested. Discover by member inventory, not fixed move. SpindleyQ archives are under ARCHIVES/ in the main torrent. Supplement archive names documented: gc.tar.xz, geocities.jcn-grab.tar.bz2, 2012-06-geocities-catchup.zip, archived_geocities_stuff_by_lord_nightmare.tar.gz. Source identity and published checksums still require verification; no download or execution.

2022 002 historical expanded measurements: Archive Team 38,334,585 items / 884.1 GB; Latecomer 670,494 / 15.5 GB; Santiago 509,730 / 9.5 GB; JCN 68,942 / 1.3 GB; Chronomex 34,960 / 601.5 MB; unmangled SpindleyQ 9,432 / 375.8 MB; mirrors SpindleyQ 3,694 / 232.2 MB. Sum 39,631,837 reported items and 911.6095 GB (rounded, possible nested overlap; not a current measurement). Old filesystem work peak reported 995 GB in 002. Ingest timing: GeoIngest main ~25h, GeoURLs ~74h, on old hardware; not a modern prediction.

## Remaining detailed audit gate

The script-level migration map is complete, but line-level rule extraction is not. Preserve all manual commands as inert attributed rule candidates with source branch, blob hash, line number, operation, scope and rationale. Prioritise 006a/006b/007/009/010; compare both versions, flag contradictory or removed rules, validate each against synthetic evidence before promoting. Do not execute or blindly import old destructive operations. No runtime equivalence or current source verification claimed.
