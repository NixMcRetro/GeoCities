# 🗂️ GeoCities Research Register

1st January 2027, with GEO59 and GEO60 addenda 2nd January 2027. This durable working register keeps track of research
questions, sources, verified findings, unverified claims, reusable
functionality, candidate approaches, experiments, decisions, unresolved
questions and prioritised next actions so useful leads do not disappear into
chat history. It
complements [CURRENT-STATUS.md](CURRENT-STATUS.md), [ROADMAP.md](ROADMAP.md),
[SCOPE-ASSESSMENT.md](SCOPE-ASSESSMENT.md),
[HISTORICAL-ADDRESSING-AND-RESOLUTION.md](HISTORICAL-ADDRESSING-AND-RESOLUTION.md),
[HISTORICAL-COHERENCE.md](HISTORICAL-COHERENCE.md) and
[PRESERVATION-AUDIT.md](PRESERVATION-AUDIT.md). It is not a competing source of
truth for historical evidence; dated entries in the existing logs remain evidence.

## Research-First Operating Rule

Before substantial new functionality, review official specifications, relevant
upstream repositories/history/issues, academic web-archiving research, historical
GeoCities projects, the project's own private/public research and the owner's earlier
McRetro reconstruction work. Distinguish demonstrated capabilities from claims,
proposals and assumptions. Evaluate licence, maintenance, security, compatibility,
resource consumption, scalability, operational complexity and preservation fidelity.
Prefer adopting/adapting proven solutions over bespoke development, but do not adopt
a tool merely because it is popular or retain a component merely because effort was
already invested. Historical scripts are evidence, not executable instructions.

## 1. Research Questions and Current Status

| ID | Research question | Current status / evidence needed |
| --- | --- | --- |
| R1 | How should original URL identity, standards-compliant resolution, demonstrated aliases/redirects, byte-identical content, contextual inference and unresolved ambiguity be kept distinct? | Requirements and six-layer model recorded in HISTORICAL-ADDRESSING-AND-RESOLUTION; baseline resolver + regression fixtures exist; read-only meta-refresh evidence observation added; complete per-edge decision ledger and applied-evidence policies remain open |
| R2 | Which reference syntax and host/path variants actually occur, and which resolve/recover without false positives? | Aggregate test-bed census completed (HISTORICAL-ADDRESSING-AND-RESOLUTION); synthetic matrix added; real representative case inspection and false-positive measurements remain open |
| R3 | When are shared platform/external resources genuinely recoverable via aliases, archives or content matching? | Content-addressed payload sharing and metadata census exist; plan amended after CONDITIONAL GO and Phase 1 synthetic hardening complete (126 synthetic cases/21 families, 12 tests pass; explicit temporal policy, isolation/fingerprint/baseline-adapter and resource-watchdog tests); Phase 0 completed and independently reproduced with zero discrepancies on Geo24-JCN (integrity PASS before/after, aggregate baseline refreshed, deterministic 200-target/eight-stratum sample matched exactly; `docs/R10-R3-PHASE0-RESULTS.md`, `docs/R10-R3-PHASE0-VERIFICATION.md`); concrete Phase 2 proposal prepared (`docs/R10-R3-PHASE2-PROPOSAL.md`) and test-only adapter/scorer/staged A/B/C implementation with 14 synthetic tests (`docs/R10-R3-PHASE2-IMPLEMENTATION.md`); Phase 2 target-truth preparation complete: frozen inputs authenticated, 200 evidence packets/6,127 provenance records and 100 masked-holdout truth records prepared without M0 to M4, labels frozen privately after a separate isolated automated evidence-only review (human/owner confirmation remains required); aggregate labels 0 exact/dated/payload, 4 contextual-only, 34 ambiguous/conflicting, 137 no-evidence, 25 unknown (`docs/R10-R3-PHASE2-TRUTH-PREP.md`); Stage A on hold pending approval; real Phase 2 candidate generation/evaluation not executed; shared-resource catalogue with temporal/evidence confidence and measured false positives not yet implemented |
| R4 | How do neighbourhood, suburb, YAHOOID/vanity, username, regional host and multi-account identities relate over time? | Historical context and aggregate overlap candidates gathered; meta-refresh observations now classified read-only (192 elements/190 targets, 143 shape changes in Geo24) without time validity or automatic mapping; link/listing/profile/header evidence and time-validity model open |
| R5 | How should temporal reconstruction select coherent pages/resources without flattening versions or creating impossible composites? | Existing synthetic temporal-coherence policies/tests in HISTORICAL-COHERENCE and `tests/storage_*`; real-data review and browsable policy/UX remain open; time is a core requirement |
| R6 | Which timestamp evidence is reliable (capture, Last-Modified, TAR mtime, author/page claims, archive dates) and what systematic anomalies exist? | Local mtime/year audit exists; 1TB-reported ~50,000 shutdown-period timestamp anomalies not independently verified in the local subset; temporal evidence model open |
| R7 | How should overlapping archives, repeated observations, revisions, conflicts, archive-generated modifications and error pages be merged or kept separate? | Conflict/occurrence retention and source-affine policy implemented/tested; semantic equivalence (e.g. Yahoo tracking injection) remains separate from byte identity; destructive legacy merges rejected |
| R8 | How do case collisions, Unicode/legacy encodings, archive extraction quirks and Linux/macOS/Windows filesystems affect faithful reconstruction? | Some case/charset/encoded-path tests and observed counts exist; broad real-quirk fixture set, Unicode normalisation/folding study and OS/filesystem matrix remain open |
| R9 | How can authentic historical content be distinguished from injected ads/tracking, archive banners, shutdown/soft-404/error/placeholder pages, truncation or corrupt files? | Some synthetic framing/quarantine research exists in test-only trials; practical classification rules/evaluation and preservation of excluded originals remain open |
| R10 | What does the 604,346-missing-reference population consist of, and what are realistic recovery rates? | Reproducible manifest-only `missing-audit` computes 264,729 unique target strings, repeat/source-site spread, platform categories and exact reasons; plan amended after CONDITIONAL GO and Phase 1 synthetic hardening complete; Phase 0 baseline refresh/integrity verification/deterministic 200-target sampling complete and independently reproduced (`docs/R10-R3-PHASE0-RESULTS.md`, `docs/R10-R3-PHASE0-VERIFICATION.md`); concrete Phase 2 proposal prepared (`docs/R10-R3-PHASE2-PROPOSAL.md`), test-only adapter/scorer plus M0 union rule prepared with 14 synthetic tests (`docs/R10-R3-PHASE2-IMPLEMENTATION.md`), and target-truth preparation/private label freeze completed with aggregate labels 0 exact/dated/payload, 4 contextual-only, 34 ambiguous/conflicting, 137 no-evidence, 25 unknown (`docs/R10-R3-PHASE2-TRUTH-PREP.md`); Stage A and real Phase 2 candidate evaluation not approved/executed; independent human confirmation, candidate evaluation, unique-resource deduplication and false-positive/precision measurements remain open |
| R11 | What private browsing/navigation experience should expose these methods without overwhelming users or hiding uncertainty? | Existing host/site/URL/history/replay/missing/conflict/case/date/version views tested; neighbourhood/username browsing, better date/version selection, search, Jump/random exploration, retro-browser compatibility and uncertainty presentation open |
| R12 | What architecture scales to the full Archive Team collection and complementary sources on planned storage? | 1 TB source + 2 TB working accounting done; streaming/partitioned ingestion, compact indexes, selective/direct archive access, on-demand presentation, backup/recovery design and benchmarks open; drives not installed |
| R13 | Which complementary archives are independent, useful and accessible for targeted recovery? | Archive Team items/flagship sources reviewed; Restorativland/OoCities/geocities.ws/Arquivo.pt/Internet Archive leads noted; independence, coverage, access/licence and privacy conditions require targeted verification without bulk scraping. GEO55: Arquivo.pt Geocities CDXJ offline pilot completed (39/200 any hit; likely Archive Team-derived, independence not established); owner-reported ~704 GiB NAS inventory cross-checked against public IA metadata without payload hashing; IA Closing Crawl identified as genuinely complementary crawl lineage but access-restricted/terms need approval; GEO56.1 subsequently verified 28/28 records across 23 exact non-conflict targets (464,688 response bytes, all raw archive digest matches); 14 digest-conflict targets, variant-only targets and wider searches remain unapproved |
| R14 | Which upstream replay/indexing components are worth bounded comparative trials? | Metadata/licence review completed for pywb, ReplayWeb.page/wabac.js, warcio, OutbackCDX, oldweb-today, Internet Archive warc, ArchiveBox; no adoption decision; bounded synthetic comparison open if WARC/CDX archives are introduced |
| R15 | How should GeoCities research mounts, native OpenCode startup, non-destructive migration and independent backups persist safely across host reboots? | GEO49.1 release candidate `geo49-1.1.0` frozen with root-staged manifest-verified package/imports, transactional unit-state rollback, owned-vs-manual mount separation, approved storage UUID/device identity fail-closed, recursive direct-source protection, ACL/xattr/hardlink/nanosecond manifests, isolated OpenCode v2.7.0 continuation research/harness. **Gate 1 owner acceptance: PASS** at `ca8b845` (owner terminal `GEO49_GATE1_VERIFICATION_OK` and `GEO51_OLD_STORAGE_ISOLATION_OK` exit 0; 32/32 research trees read-only, 31/31 populated sampled/hashed plus one legitimately empty, two historical dangling links preserved, Desktop conversations and new Samsung attachment verified, old-state isolation verified). Post-candidate preflight direct-source ACL/dangling-symlink policy: 26 local tests and reported CI `53130811746` success at `5d0145b`, distinct from owner acceptance. Gate 2 cleanup complete and owner-accepted PASS on 2nd January 2027 (Ubuntu SSD 11% → 5%, roughly 25.75 GiB reclaimed; tmpfs 6% → 1%; Samsung healthy at 6%); GEO51 restart/crash/cold-boot validation remains deferred maintenance |

## 2. Sources and Bibliography Reviewed or Identified

### Owner/Project Work

- Owner repository `NixMcRetro/GeoCities`, historical branches `2022-archived` and
  `WIP-Ubuntu-22.04`, and project documents (HISTORICAL-COHERENCE, HISTORICAL-RULES,
  LEGACY-AUDIT, SCOPE-ASSESSMENT, PRESERVATION-AUDIT, storage trials).
- McRetro GeoCities Rebuild Worklog (available 1st January 2027): notes identical copies
  can reference different image versions; preserving source occurrences matters;
  identifies shared image hosts/paths and YAHOOIDS/neighbourhood structure.
- “Revisiting the GeoCities Archive” (mcretro.net, available 1st January 2027):
  confirms original-data-first design, SHA-256 content sharing with occurrence
  records, conflicts/versions/missing reports, no live-web fallback, TAR mtime not
  capture time.
- `https://mcretro.net/rebuilding-geocities-on-mac-os-12/` returned HTTP 404 on
  1st January 2027; older work remains represented in historical branches and docs.

### GeoCities Preservation Projects and Historical Infrastructure

- Archive Team GeoCities wiki/FAQ, patched torrent documentation and Academic
  Torrents dataset metadata (`2DC18F47AFEE0307E138DAB3015EE7E5154766F6`):
  collection provenance, access restriction and torrent availability.
- `despens/Geocities` (original reconstruction methodology; AGPL per repository;
  last public push 2019): Perl/Python/SQL/PostgreSQL normalisation, conflict work.
- One Terabyte of Kilobyte Age blog, especially “Resolving conflicts” (3288) and
  “Every Missing Image Has its Own Story” (3691): `www`/bare/`YAHOOIDS` copies can
  differ by Yahoo-injected tracking code and modification dates; `/pictures/` and
  shared platform image losses; case/URL conflict scale.
- GeoHoods, GeoCities historical summaries and FTC 1998 homestead application:
  neighbourhood/suburb/number addressing; 1999 Yahoo! vanity-URL migration;
  `.geo` suffix for name conflicts; account/identity changes over time.
- OoCities, Restorativland (`geocities.restorativland.org`), GeoCities.ws,
  DeletedCity, GifCities, Arquivo.pt GeoCities search, Internet Archive GeoCities
  special collection/crawl: potential public browsing/recovery leads. They are not
  assumed independent captures; several likely derive from the same Archive Team or
  Internet Archive crawl. Access/licence/privacy and durability remain to verify.
- tentcities methodology/findings: cross-mirror and nested-archive recovery claims
  are project-reported leads; direct access returned HTTP 403 from this host on
  1st January 2027. Not independently reproduced; no automatic adoption/extraction.

### GEO49 Infrastructure Upstream References (Reviewed 1st January 2027)

- systemd.unit(5), systemd.service(5), systemd.exec(5) latest manuals
  (freedesktop.org): `RequiresMountsFor=`, `Requires=`, `BindsTo=`, `After=`,
  `Type=oneshot`/`RemainAfterExit=`, `ExecStartPre=`, `Restart=on-failure`,
  `KillMode=`, `TimeoutStopSec=`, `User=`/`Group=`/`WorkingDirectory=`.
- bindfs(1) 1.18.4 (`https://bindfs.org/docs/bindfs.1.html`): strict `-r`,
  forced user/group, permission mapping, `--xattr-none`, FUSE `nodev,nosuid,noexec`.
- rsync(1) 3.5.2 (`https://download.samba.org/pub/rsync/rsync.1`): metadata
  preservation flags, `--checksum`, `--one-file-system`, `--fsync`, dry-run and
  refusal to use `--delete` for staging/backup.
- OpenCode official CLI/service/troubleshooting/config docs
  (`https://opencode.ai/docs/cli/web/`, `/troubleshooting/`, `/config/`):
  `serve` supported foreground mode, password behaviour, persistent DB/config/
  state paths, commands that list paths without starting a server.
- Owner-observed reboot/access results and 32 live bindfs command lines; no live
  system changes or secret reads were performed for this research.

### Web Archiving and Replay Software (Public Metadata Inspected)

| Component | Licence / maintenance observed | Relevance / provisional status |
| --- | --- | --- |
| webrecorder/pywb | GPL-3.0; active (2026-12-30) | Established WARC replay/rewriting and URL canonicalisation/SURT; candidate reference or future replay component, not adopted for manifest/static pilot |
| webrecorder/replayweb.page | AGPL-3.0; active (2027-01-01) | Serverless browser replay viewer; requires WARC/WACZ ecosystem; higher active-content surface; not adopted |
| webrecorder/wabac.js | AGPL-3.0; active (2026-12-30) | Browser archive replay client; same scope; not adopted |
| webrecorder/warcio | Apache-2.0; active (2026-12-09) | Streaming WARC/ARC library; useful only if WARC support is selected; not adopted |
| iipc/outbackcdx | Apache-2.0; active (2026-12-01) | CDX index server; candidate for large replay index if WARC/CDX architecture is chosen; not adopted |
| oldweb-today/oldweb-today | AGPL-3.0; last push 2024-10-31 | Emulated browser/old-web browsing; not compatible with current private safe static objective; not adopted |
| internetarchive/warc | GPL-2.0; last push 2022-03-07 | Python WARC reader/writer; not needed without WARC pipeline |
| ArchiveBox | MIT; active (2027-01-01) | Captures live URLs; not reconstruction of raw archived GeoCities collections; not adopted |
| ArchiveTeam/wpull, grab-site | Crawlers | Capture new sites; not replay/reconstruction; not adopted |

### Academic and Standards References Identified

- Ainsworth & Nelson, temporal coherence / composite Memento evaluation
  (arXiv:1402.0928) and sticky versus sliding target policies: temporal coherence is
  an evidence problem, not timestamp proximity alone.
- “Hashes are not suitable to verify fixity of the public archived web” (2023):
  root-page hashes do not prove stable resources or faithful reconstruction.
- Lin et al., “We Could, but Should We? Ethical Considerations for Providing Access
  to GeoCities and Other Historical Digital Collections” (CHIIR 2020): historical
  personal web content, ethics, raw WARC access and reconstruction limits.
- RFC 3986 URL syntax/resolution; WHATWG URL behaviour differences (browser
  tolerance of backslashes, spaces, encoding) require measured treatment;
  WHATWG HTML shared declarative refresh/meta-refresh parsing semantics (treated as
  parser-dependent, with non-standard historical syntax preserved explicitly rather
  than normalised); Memento RFC 7089 datetime negotiation/TimeMap concepts for
  future temporal UX.
- Existing project citations in HISTORICAL-COHERENCE/ARCHITECTURE (pywb, Wayback,
  Archive-It patch crawls, SolrWayback navigation tracking, tentcities) remain part
  of the evidence base; cited claims are not all independently re-verified.

## 3. Verified Findings and Evidence

- **GEO55 external archival evidence pilot (2nd January 2027):** public Arquivo.pt `Geocities.cdxj` acquired and independently SHA-256 verified (6,261,558,739 bytes; source index retained privately read-only on Samsung). Offline lookup of the frozen 200-target sample: 37/200 exact-URL targets (60 records) and 17/200 variant targets (50 records; 2 variant-only), union 39/200 any index candidate, 161/200 no hit in this index; 110 evidence rows, 98 unique source records, 69 matched URLs, 60 archive digests, 43 WARC filenames; 23 digest-conflict groups affecting 14 targets and 19 URLs (max 4 digests); 36 `warc/revisit` rows; CDXJ timestamps 2009 to 2010 with folder-derived conversion caveat. Frozen labels/sample/Stage A unchanged; no payload fetched. Owner-reported NAS inventory (~703.75 GiB; 7,909 files; 1,553 numbered 7z sets / 7,751 volumes, no gaps) cross-checked against public IA metadata without payload hashing: 29 small auxiliary IA entries absent, 11 meta.xml size differences (+56 B), 99 extra owner files including unverified 46.03 GiB plain `geocities-H-e`; no large numbered archive volume missing. Aggregate report: `docs/GEO55-EXTERNAL-EVIDENCE-PILOT.md`; detailed evidence private.

- **GEO56.1 bounded historical payload retrieval (2nd January 2027):** owner-approved 28 sequential HTTPS GET requests to the official Arquivo.pt original-payload endpoint for the 23 exact non-conflict targets / 28 records. All 28/28 records across 23/23 targets verified as raw original payloads: HTTP 200, expected Content-Type and payload magic, identity content encoding, raw Base32 SHA-1 matched each CDXJ archive digest, and independent SHA-256 was recorded and rechecked. 464,688 response body bytes were received and stored read-only (272,280 unique target bytes); five two-record targets were byte-identical and all versions were preserved separately; zero redirects, HTTP errors or suspected archive-generated responses occurred. Request controls: one attempt per record, at least 1 second spacing, 30 second socket timeout, 60 second request deadline, 4 MiB raw and 16 MiB decoded limits, no rendering, execution or embedded-resource loading. Frozen Phase 0/1 inputs, sample, truth labels and Stage A configuration were unchanged; no substitution or bulk download occurred. The 14 digest-conflict targets, variant-only targets and wider external searches remain outside approval. Aggregate report: `docs/GEO56-PAYLOAD-RECOVERY-PILOT.md`; detailed evidence private.

- **Test-bed aggregate counts verified (1st January 2027, Geo24-JCN):** 82,071 entries,
  77,521 regular files, 70,310 distinct payloads, 30,959 HTML pages plus 60 CSS
  (31,019 text sources), 604,346 missing references, 9,362 source-affine
  references, 978 conflicting URL keys, 27 hosts across all records (26 hosts in
  the selected text-source frame), and 592 sites in the summary's crude path
  grouping versus 2,350 candidate site groups using the browser's neighbourhood/
  username/directory heuristic.
- **Preservation milestone:** owner verified off-N100 copy of the initial private
  preservation package on MacBook Air: `GeoCities-preservation-2027-01-01.tar.xz`,
  SHA-256 `a932a83971098954bc7204927a126bddc404be84d249f5986753cbc9efee42ba`,
  tagged GREEN. The local N100 package was later refreshed with recovery metadata,
  a Git bundle through `abfa5f2`, aggregate reference/redirect/missing-audit
  evidence, private meta-refresh observation records, GEO49 private
  inventory/migration/backup artefacts and updated validation records
  (26,064,184 bytes, 566 checksums verified, SHA-256
  `5514675305000a9c88406491f651725aeb8b3001ffd0f99863936448c924b2c9`); the
  off-N100 copy establishes preservation of the core audit package, not backup of
  the original archives or permission to erase the N100, and the refreshed package
  is not yet separately off-N100.
- **Source recoverability:** four main-collection files are present in the public
  patched torrent; four supplement archives (17,523,763,033 bytes) are absent from
  it, access-restricted on Archive.org and not verified as publicly recoverable.
- **Reproducibility:** exact byte-identical rebuilds of Geo22-Pilot and Geo26C
  catalogue; `verify-workspace` validated Geo22-Objects and Geo24-JCN; fresh clone
  tests and CI recorded in CURRENT-STATUS/PRESERVATION-AUDIT.
- **URL/identity evidence:** census and temporal/shared-resource/identity findings
  in HISTORICAL-ADDRESSING-AND-RESOLUTION; new fixture tests pass.
- **Missing-target population (1st January 2027):** manifest-only `missing-audit` on
  Geo24-JCN (9.50 s, 1,104,764 KiB peak RSS) found 604,346 missing occurrences
  against 264,729 unique target strings; 71,779 repeated targets cover 411,396
  occurrences (192,950 referenced once; 21 >=500 occurrences; max 29,638). 30,290
  targets are referenced from multiple candidate source sites (241,213 occurrences;
  1,310 span >=5 sites, 312 >=10, max 2,233), 4,719 span multiple archives and 137
  multiple source hosts. Host categories: yimg 89 targets/59,644 occurrences;
  visit_geocities 14,623/29,562; www_geocities 78,475/169,611; bare_geocities
  534/955; pic_geocities 173/1,442; geocities_yahoo 175/637; regional_geocities
  343/1,733; other_external 140,325/291,392; invalid 29,982/49,349. Path prefixes:
  /pictures/ 89/15,084; /clipart/ 172/633; /images/ 1,430/4,188. Unique target
  reasons: not-captured 232,464; unsupported-url 32,207; conflicting-candidates 44;
  malformed-url 14 (483/53,090/16 occurrences respectively for the first three).
  These are candidate sharing/recovery leads and do not prove identity or
  recoverability.
- **GEO49.1 deployment hardening (1st January 2027):** release candidate
  `geo49-1.1.0` built with MANIFEST + pinned digest; root-controlled staged
  execution and isolated imports (`-I -P -B`), transactional unit state
  capture/restore and rollback prevalidation, manual-vs-owned research mounts,
  approved filesystem UUID/device identity verification, `BindsTo=srv-geocities.mount`,
  recursive direct-source permission/symlink protection, metadata manifests
  including xattrs/POSIX ACL xattrs/hardlinks/nanosecond mtimes, unconditional
  `/srv/geocities` backup rejection, and isolated OpenCode harness all
  synthetically tested (25 GEO49 tests total). Live preflight (temporary identity)
  PASS: 32 mounts, storage identity, access matrix, runtime metadata. Installed
  OpenCode version v2.7.0; upstream durable session/inbox/claim recovery is
  at-least-once and not exactly-once. Privileged deployment/live qualification
  pending owner approval.
- **GEO49 persistent recovery/migration package (1st January 2027):** private 32-entry
  research-mount inventory validated against live `/proc/self/mountinfo` (0
  failures; exact observed bindfs args); root-owned mount manager and unprivileged
  fail-closed preflight implemented with synthetic lifecycle/rollback tests;
  single owner-run staging installer/rollback and systemd unit templates validated
  by synthetic staging and unit syntax check; read-only metadata inventory found
  350,109 entries / 229,816 files / 26,992,259,290 bytes across 32 research mounts,
  529 repo entries / 34,625,959 bytes, and separate OpenCode runtime/config/data/
  state/cache areas; maintained rsync 3.5.2 synthetic copy+manifest verification
  passed; private canonical migration/cleanup plan recorded. No privileged install,
  activation, live mount operation, migration, deletion or reboot validation was
  performed.
- **GEO51 Gate 1 owner acceptance (1st January 2027): PASS.** Independent owner
  terminal markers `GEO49_GATE1_VERIFICATION_OK` and
  `GEO51_OLD_STORAGE_ISOLATION_OK` exited 0 at repository `ca8b845`; 32/32
  research trees readable/traversable/read-only, 31/31 populated trees sampled
  and hashed with the remaining tree legitimately empty, and both historical
  dangling symlinks preserved. Existing Desktop conversations/responses and a
  new Samsung-stored attachment verified; all five retained old-state
  directories had zero entries newer than the migrated service PID file.
  Historical attachments were not individually identified, but original
  temporary storage passed checksum-based migration verification. Frozen
  `geo49-1.1.0` package unchanged; hosted CI `53130811746` success at `5d0145b`
  is reported automated validation distinct from owner acceptance. Gate 2 remains
  HOLD pending independent off-N100 backups and separate approval.
- **Meta-refresh evidence (1st January 2027):** read-only `redirect-audit` on Geo24-JCN
  (55.06 s, 926,008 KiB peak RSS) scanned 30,959 pages and found 192 meta-refresh
  elements on 191 pages: 190 extractable targets and 2 delay-only/no-target; 4
  non-standard syntax forms (missing separator, colon, comma, leading-dot delay)
  preserved rather than normalised; target forms 170 absolute HTTP, 19 relative, 1
  root-relative; 37 resolve to captured resources (34 exact, 2 unique-case, 1
  directory-index) and 153 are not captured; 55 same-host, 2 bare/www-swap and 133
  GeoCities-vs-external host relations; 143 path-shape changes and 47 same-shape.
  Optional private JSONL observation sidecar outside the workspace held 192 records
  (SHA-256 `e24d62f36e794a6d5593cdabd682ba1b4bb546a722286b412c4b046534ad185d`), with
  no target followed or applied. `reference-audit` v2 verified 192 elements/190
  targets at 108.65 s, 926,508 KiB peak RSS.

## 4. Unverified Claims and Limitations

- Archive.org GeoCities items are currently access-restricted; checksum metadata
  matches local files but public direct download is not verified.
- Tentcities recovery ratios/methods and independent-source claims are self-reported
  or inaccessible (403) and not reproduced.
- Same-content or same-username overlaps are candidate evidence, not proof of site
  identity; HTTP redirect status/Location headers are absent from raw TAR sources.
- 1TB reports ~50,000 pages with incorrect 2009 shutdown-period timestamps; not yet
  independently quantified in this test subset.
- Current test bed is a small non-probability subset; counts do not extrapolate to
  the full collection. No full main-collection ingestion or capacity forecast.
- GEO49/GEO51 Gate 1 migration and cutover are owner-accepted on Samsung, and
  Gate 2 cleanup/removal is complete and owner-accepted on 2nd January 2027
  (owner confirmed backups and waived further backup audit/verification/creation
  for that cleanup). Reboot auto-recovery of managed units, OpenCode
  authentication persistence across systemd restarts and isolated-v2.7.0
  interruption qualification remain separate untested maintenance gates.
  Independent durable backup custody for restricted supplement archives and the
  refreshed package remains unconfirmed in the preservation audit and must be
  clarified by the owner before any N100 erasure decision; Samsung is not an
  independent backup. Preservation-area contents and underlying legacy home metadata require owner/root inventory.
- Planned 1 TB/2 TB drives are not installed; capacity estimates use nominal
  decimal units, estimated filesystem overhead and rounded historical counts.
- Local non-root test environment shows one pre-existing root-only permission error
  in catalogue-query tamper testing; hosted Ubuntu containers pass CI; unrelated to
  the latest reference-field changes.
- No private historical identities/URLs are reproduced in public research records;
  detailed evidence stays private and sanitised aggregates/methodology are public.

## 5. Reusable Existing Functionality

Content-addressed SHA-256 payload objects; stable source-member identity
(archive SHA-256 + member ordinal); occurrence/raw-name/manifest preservation;
`ArchiveDirectory` host/site/history/replay/missing/conflict/case/date/version
views; `verify-workspace` and `verify-browse`; SQLite catalogue/query adapter;
temporal/historical-coherence test-only policy/manifest/revision/redirect research;
dependency/shard collection trials; existing synthetic CI and regression fixtures;
legacy audit/rules evidence for case, host, merge and conflict warnings; GEO49
`geocities_rebuild/geo49/{mounts,preflight,install,migration}.py`, rendered
systemd unit templates, explicit owner-private mount inventory and private
inventory/migration-plan maps.

## 6. Candidate Approaches (Not Premature Commitments)

- Evidence-tier reference resolver: exact temporally appropriate match > demonstrated
  dated alias/redirect > source-affine duplicate > shared-resource catalogue with
  corroboration > explicit contextual inference > unresolved; every decision carries
  original reference, resolved target, method, evidence, confidence, time validity
  and reversal/revision record.
- Separate metadata layers/indexes: URL identity + capture/time + content hash +
  shared-resource catalogue + redirect/identity evidence + reconstruction decisions,
  rather than one flattened manifest.
- On-demand/streaming presentation and compact SQLite/sharded indexes for scale;
  avoid simultaneous full compressed source + extracted raw + duplicated static tree
  on the planned working drive.
- Hybrid architecture option: keep GeoCities-specific evidence/decision layer and
  compare/potentially integrate upstream replay/index components (pywb/outbackcdx/
  warcio/WARC-Memento) only after bounded evaluation; no automatic WARC conversion,
  new database/web server or rewrite.
- Browsing UX candidates: neighbourhood/suburb and username navigation, historical
  URL entry, linked-site navigation, explicit date/version selection with
  uncertainty, random/Jump exploration, search, retro-browser presentation modes
  with security preserved and archived scripts disabled by default.

## 7. Experiment and Result Log (1st January 2027 Checkpoint)

| Experiment | Result |
| --- | --- |
| Research mounts/preservation inventory, hashes and package | Completed; package copy off N100 verified by owner (PASS) |
| Fresh public clone and targeted tests | 42 tests passed (28.327 s); later expanded pilot tests |
| Geo22-Pilot and Geo26C reproducibility rebuilds | Byte-identical results/hashes |
| `verify-workspace` on Geo22-Objects / Geo24-JCN | PASS; 20.64 s / 146.98 s; exact record/payload/site counts |
| `verify-browse` on Geo22-Objects | PASS in 1.83 s |
| Geo24 manifest URL/reference/identity/shared-content census | Reproducible via `reference-audit`; Geo24 v2 run 108.65 s, 926,508 KiB peak RSS; aggregate findings recorded in HISTORICAL-ADDRESSING-AND-RESOLUTION |
| Meta-refresh evidence extraction/classification | `redirect-audit` fixture covers quoted/unquoted/non-standard syntax, base resolution, ambiguous/unique-case/exact/unresolved targets, private evidence sidecar and no-follow guarantees; Geo24 run 55.06 s, 926,008 KiB peak RSS, 192 records; 19 pilot tests pass in ~26.7 s |
| Missing-reference population profile | `missing-audit` manifest-only fixture covers repeated targets, cross-site/archive spread, platform categories/prefixes and aggregate-only output; Geo24 run 9.50 s, 1,104,764 KiB peak RSS, 264,729 unique targets; 20 pilot tests pass in 26.555 s |
| Raw reference preservation + URL/identity/temporal fixtures | 17 pilot tests pass in ~26.5 s; 36/37 catalogue query tests pass locally (one pre-existing root-permission test); fast CI passed at `4afde63` |
| GEO49 recovery/migration synthetic tests | 11 tests pass (mounts/preflight incl. direct-source mode/installer staging+rollback; migration manifests/rsync copy/backup precheck); 32-entry private inventory verified against live mountinfo; live read-only preflight PASS; rendered units pass systemd-analyse verify; read-only inventory recorded; no live changes |

## 8. Decisions and Rationale

1. Test-bed vs completion: current collection/pilot is a development/validation
   test bed; final success requires historically faithful, scalable reconstruction
   and preservation-safe private browsing, not merely current links working.
2. Preserve six layers and no blind collapsing/merging; content-identical bytes are
   not URL/site identity; current conservative ambiguity refusal stays baseline.
3. No live fallback, no archived script execution, no automatic destructive merge.
4. Keep private preservation package/audit as accepted milestone; do not rerun audit
   or recreate unnecessarily; off-N100 copy confirmed but originals remain unprotected.
5. Do not acquire full main collection now; planned drives make future expansion
   feasible with partitioned/streaming/on-demand architecture; require approval.
6. Defer unproven Geo41/collection/storage architecture unless concrete evidence/need
   requires it; reuse existing tested primitives.
7. Add only bounded, evidence-backed improvements with tests; preserve raw evidence
   and original references.
8. Treat meta-refresh observations as authored evidence only: never follow/apply
   them automatically, never normalise non-standard syntax silently, and keep TAR
   mtime distinct from unknown capture/validity time.
9. GEO49 uses maintained upstream tools (systemd units, bindfs, rsync) plus small
   stdlib verification/management scripts; privileged installation/service
   activation/migration/cleanup is strictly an explicit owner approval gate. Keep
   original sources until independent off-N100 backups are verified; Samsung on
   the same host is not an independent backup; no live service/VM interruption or
   secret access by the agent.

## 9. Prioritised Next Actions

1. **Preservation and Gate 2 cleanup complete:** Gate 1 migration is
   owner-accepted (1st January 2027). On 2nd January 2027 the owner confirmed
   independent off-device backups exist and waived further backup
   auditing/checksum verification/creation; the backup gate is satisfied. The
   hardened, root-staged cleanup and post-check were executed by the owner and
   accepted PASS (`GEO49_GATE2_APPLY_AND_POSTCHECK_OK`, exit 0), reclaiming
   approximately 25.75 GiB on the Ubuntu SSD (11% → 5%); tmpfs 6% → 1%; Samsung
   remains healthy at 6%. Root-only receipts remain private; see
   `docs/GEO49-GATE2-CLEANUP-PROPOSAL.md`. Reboot persistence and GEO51
   crash-recovery tests remain deferred maintenance, not blockers. Mainframe
   remains independent and untouched.
2. **Next substantive reconstruction task: missing-reference and shared-resource
   recovery study:** the aggregate unique/repeat/source-site/platform census is
   reproducible via `missing-audit`; the bounded research/experimental plan
   [R10-R3-RECOVERY-STUDY-PLAN.md](R10-R3-RECOVERY-STUDY-PLAN.md) was amended
   after independent CONDITIONAL GO review and Phase 1 synthetic hardening is
   complete (21 families, 126 labelled cases, explicit temporal policy,
   adversarial isolation, content-bound fingerprint, tested reconstruction
   baseline adapter, resource/watchdog tests). **Phase 0 is complete** on
   Geo24-JCN: host capacity preflight PASS, integrity verification PASS before
   and after with unchanged private pins, aggregate baseline refreshed, and a
   deterministic 200-target/eight-stratum sample frozen in a private
   registration/sample manifest outside Git; aggregate results are in
   `docs/R10-R3-PHASE0-RESULTS.md`, and independent reproducibility verification
   passed with zero discrepancies (`docs/R10-R3-PHASE0-VERIFICATION.md`). The
   concrete first [Phase 2 execution proposal](R10-R3-PHASE2-PROPOSAL.md),
   test-only [Phase 2 implementation](R10-R3-PHASE2-IMPLEMENTATION.md) (14
   synthetic tests, staged A/B/C protocol) and
   [Phase 2 target-truth preparation](R10-R3-PHASE2-TRUTH-PREP.md) are complete
   for preparation; labels are frozen privately after a separate isolated
   automated evidence-only review, with owner/human confirmation required.
   Stage A and real candidate evaluation remain on hold pending approval. Keep
   detailed evidence private and publish only permitted aggregate
   results/methodology. The plan defines
   evidence hierarchy, ground-truth isolation, synthetic/masked/adjudicated
   truth, negative controls, overflow/truncation, resource/page metrics,
   budgets and gates. On approval, investigate high-spread/high-repeat
   unresolved targets in private detail, build an evidence-graded
   shared-resource candidate catalogue from exact URL, content-hash and
   temporal/capture evidence. Keep aggregate-only publication and no automatic
   substitution.
3. **Evidence-based reference/redirect/identity ledger:** meta-refresh extraction/
   classification and an optional private JSONL observation sidecar are now
   implemented read-only; next extend to bounded link/directory/profile/list and
   future HTTP status/Location evidence, link candidate mappings with confidence,
   time validity and revision/reversal records, and pursue the complete per-edge
   reference decision ledger without automatically applying any inference.
4. **Shared-resource research:** build candidate catalogue from platform hosts/paths,
   hashes and temporal metadata; test `/pictures/`, `/clipart/`, `/images/`, Yimg/
   visit hosts and shared filenames; reject filename-only matches; measure precision.
5. **Temporal reconstruction:** investigate timestamp anomaly/evidence classes,
   extend synthetic temporal policies with real-quirk sanitised fixtures, define
   user-visible uncertainty and version selection without flattening.
6. **Case/encoding/authenticity:** real-derived sanitised case/Unicode/filename
   fixtures; archive-generated modification and error/placeholder classification
   preserving originals.
7. **Browsing UX and evaluation:** date/version selection, neighbourhood/username
   navigation, search/Jump, uncertainty display, retro-browser mode security review;
   define precision/recall/coherence/provenance/scalability metrics and compare
   candidate approaches on bounded subsets.
8. **Upstream bounded comparisons:** when appropriate, trial pywb/outbackcdx/warcio
   or WARC/CDX approaches against the GeoCities decision layer; no bulk adoption
   without licence/security/compatibility/maintenance review and measured benefit.
9. **Keep the research register current:** append verified experimental results,
   decisions, limitations and next actions at each meaningful checkpoint, and update
   CURRENT-STATUS/ROADMAP without duplicating equivalent documentation.

## 10. GEO59 Offline External Evidence Safety Census Addendum (2nd January 2027)

### Verified Findings

- **Baseline and preservation:** starting public head verified; prior GEO58.0 to GEO58.3 private integrity manifests PASS; read-only 6,261,558,739-byte Arquivo.pt `Geocities.cdxj` identity and mode unchanged; unchanged GEO55 lookup reproduced authoritative evidence and conflicts bytes and deterministic counts. No network retrieval, package installation, archive/frozen-study mutation, infrastructure/NAS/Mainframe access or archived-code execution occurred.
- **Context-bound comparator and review corrections:** `geocities_rebuild/geo59_safety.py` implements explicit-rule, fail-closed footer-context comparison preserving raw bytes and token spans; **27/27 synthetic tests** pass in `tests/test_geo59_safety.py`. Independent-review corrections added conservative legacy raw-text/plaintext (`iframe`, `noembed`, `noframes`, `noscript`, `plaintext`), mismatched raw-closing, malformed angle-bracket attribute and unclosed foreign-content (`svg`/`math`) refusal; 18 previously accepted synthetic cases are now refused. Rule v2 promotes observed numeric digit lengths and `us == t` into mandatory predicates and pins complete canonical rule identity by SHA-256, not only rule version. The GEO58.2 global-mask authored-reference false equivalence was reproduced and refused by the new rule. Across 39 preserved HTML payloads, 38 had one recognised terminal footer context and 1 was ambiguous (refused); bounded GEO58.1 within-target pair recheck gave **23** `verified_scoped_token_only_equal` and **1** `meaningful_difference`, with no new equivalence for the ambiguous payload. This remains bounded research evidence, not a production normaliser.
- **Whole-index metadata census:** two independent full runs on the authenticated index produced byte-identical summary JSON (temporary databases removed). Results: **18,338,146** physical and parseable standard-schema records (0 malformed/blank); **16,764,629** unique SURT keys; **17,336,608** unique original URLs; **18,314,059** unique URL/timestamp combinations; **14,816,505** unique archive digest identifiers; **4,045** WARC filenames; **18,338,146** unique locators; all timestamps valid 14-digit calendar values (2009: 14,550,749; 2010: 3,787,397); **317,220** revisits all with matching non-revisit digest identifiers; **233,655** exact-URL groups with multiple distinct digests covering **468,333** records; **192,941** SURT keys with both multiple URLs and multiple digests. Host/path/URL flags are candidate metadata groupings only; SURT keys lower-case and drop scheme, so no alias or payload identity is established.
- **Variant-only review:** **2** variant-only sample targets (**3** rows, all HTML; one casefold target with two same-digest rows and one fragment-strip target) and **2** associated non-exact conflict digests across **4** records (2 revisits, 2 non-revisit HTML) remain unresolved; no retrieval or historical alias evidence was added.
- **Validation pre-registration:** a private pinned random seed, protocol and deterministic manifest fixed before any outcomes define seven disjoint strata, exclusions of **740** URL spellings and **60** known digest identifiers, eligibility of clusters of one or two exact original URLs, quotas and analysis gates. Selection examined **17,335,439** clusters after skipping 804 clusters larger than two records and 365 overlapping clusters; it selected **32 clusters / 44 records** (all quotas met, zero shortfalls; **12 primary pair clusters: 6 S3 exact-byte controls and 6 S4 conflicting-digest exploratory pairs**; 16 single-record contexts; **38** distinct digest identifiers) from an eligible frame of **16,651,610** clusters; examined plus skipped counts reconcile to 17,336,608 unique original URLs, distinct from 16,764,629 SURT keys. A targeted multi-spelling single-SURT grouping test passed 13/13 checks. Independent checks verified **240** invariants including all 48 selected/linked source lines, exclusion non-overlap for selected and linked records, and cross-cluster digest independence.
- **Statistical correction:** protocol v1.1 (before any outcomes) corrected the unattainable v1 requirement of at least 5 token-only and 5 meaningful/other independent pairs with 0.80 thresholds: S4 supplies at most 6 mutually exclusive pairs and S3 supplies 6 exact-byte controls, not additional token-only pairs. The pilot now reports exact-byte controls, descriptive S4 endpoints and 16 single-record contexts with Wilson intervals, exact denominators, hard safety gate, >20% request attrition (9/44) and >50% refusal/ambiguity redesign triggers; no strong general safety or utility acceptance claim.
- **Proposed GEO59.1 gate and collector:** private unapproved packet records **44 unchanged** proposed sequential HTTPS GET requests (**40** selected primary plus **4** linked non-revisit originals for four S5 revisits; revisit records themselves are not direct request targets), **32** unique disclosed URLs, **34** unique timestamps, strict sequence/attempt/retry/redirect spacing/timeout/size/disk/metadata/scratch caps, cached provider terms to re-verify before execution, explicit privacy exposure, fail-closed collection and verification, blinded adjudication with frozen truth, hard false-equivalence/context/integrity/network gates, attrition reporting and no resampling. The manifest was regenerated only for documented protocol-v1.1/rule-v2 pins and timestamp; rows/order/count acknowledged unchanged. A private collector passed 10/10 synthetic tests (exact manifest authentication, endpoint restrictions, no redirects, zero retries, caps, exclusive output, verification/failure handling) and actual-manifest preflight with zero live requests. **No request was issued or approved.**

### Decisions, Limits and Next Actions

1. Treat the GEO59 context-bound comparator as a research-only fail-closed prototype; do not integrate it into production reconstruction, deduplication, temporal policy or version selection.
2. Keep all index counts as metadata-candidate evidence from one merged Arquivo.pt index; they are not historical aliases, verified payloads, population recovery rates or adjudicated browsing completeness.
3. GEO59.1 remains a separate, unapproved future retrieval gate. Independently review GEO59, the review-follow-up corrections and the private review package (protocol v1.1, approval packet, regenerated request manifest with unchanged rows, pinned rule v2, selector/verification implementation, collector and tests, aggregate receipts and integrity manifest), then seek explicit written owner approval for the exact new private request manifest SHA-256 before any network request. Any manifest change requires a new hash and new review.
4. R10/R3 Phase 2 frozen inputs, truth labels, masked holdout and candidate methods remain unchanged; Stage A, Stage A2, M0 to M4, human truth finalisation, holdout evaluation, scoring and reconstruction integration remain HOLD.
5. Preserve all private evidence, seeds, manifests, locators and payloads outside Git; publish only public-safe aggregate results and link the [GEO59 report](GEO59-OFFLINE-EVIDENCE-SAFETY-CENSUS.md).

## 11. GEO60 Strategic Roadmap, Feature Map and Architecture Addendum (2nd January 2027)

**Status:** review record accepted by the owner on 2nd January 2027 as the Option C balanced incremental direction with W1-W5 subject to documented implementation and approval boundaries. Its findings are retained below; unaccepted recommendations are not activated. Full report: [GEO60 strategic review](GEO60-STRATEGIC-REVIEW.md).

### Principal Findings

- The maintained end-to-end product is the bounded standard-library `international_pilot` workflow over three verified archives (82,071 entries, 70,310 payloads, 30,959 HTML plus 60 CSS text sources, 27 hosts, 604,346 missing references); catalogue/dependency/7z/native work is mostly experimental evidence and should not dominate the active roadmap.
- External GEO55 to GEO59 work is methodologically rigorous but covers a small bounded sample (37 exact-hit sample targets, 55 unique payloads) and is not integrated into reconstruction; source independence remains unresolved. GEO59.1 remains unapproved.
- The largest missing capability is a reversible, first-class evidence and uncertainty record linking original references, candidates, temporal context, decisions and reasons in the browser. The pilot's in-memory manifest is near its practical scale limit at the test-bed size.
- Bulk manual review of 200 R10/R3 labels conflicts with the owner's workload preference. Future methodologies should use deterministic evidence checks, selective risk-based adjudication, blind packets and stratified quality assurance rather than changing frozen R10/R3.
- Planning documents duplicate milestone prose and contain stale status (README progress, ARCHITECTURE checkpoint, RESEARCH-REGISTER Gate 2, backup wording); consolidate current truth and preserve historical evidence separately.
- Current N100 environment is adequate for bounded test-bed work (4 vCPU, about 15 GiB RAM, 432 GiB free on Samsung, Python 3.14.4/SQLite 3.46.1). Full-collection scalability remains unproven: capacity estimates show the current filesystem cannot simultaneously hold the 688.7 GB compressed corpus plus expanded/indexed working data, and no full-collection ingestion or benchmark has been run; planned 1 TB and 2 TB drives remain uninstalled and selective/partitioned approaches require separate measurement and approval.

### Proposed Questions, Decisions and Next Actions

- **Strategic path proposal:** balanced incremental delivery (Option C) over reconstruction-first or evidence-first, evaluated against the long-term preservation and open-development mandate; owner decision requested.
- **Long-term viability and reuse assessment:** raw bytes, static files, SHA-256 manifests and simple open formats are viable across five-, ten- and twenty-year horizons with stewardship; Python/runtime software, evidence and governance layers require versioned schemas, documented interfaces, licence/attribution records, backup/recovery rehearsal, newcomer documentation, negative-results preservation and succession planning. Reusable components (evidence/decision records, content-addressed occurrence/fixity manifests, fail-closed collector pattern, context-bound rule framework, safe static presentation model, streaming readers and verification receipts) should be designed for extraction but not extracted until stable, tested, documented, licence-clean and justified by a second use case; GeoCities-specific URL/identity rules and footer templates remain adapter/domain evidence.
- **Proposed work packages:** W1 planning/state consolidation; W2 reproducible private test-bed demonstration; W3 evidence and uncertainty records in the maintained pilot; W4 automation-first selective adjudication protocol proposal; W5 local-supplement and partitioned-scale design. No original-data processing, download, retrieval or deployment is authorised by these proposals.
- **Genuine owner decisions:** accept/revise strategic path; decide GEO59.1 separately; decide R10/R3 disposition; confirm durable off-N100 backup state before N100 erasure; approve/defer local supplement processing and hardware; decide whether obsolete experiments/tests may be archived from active maintenance.
- **Unresolved questions:** user-facing temporal/version uncertainty; minimum evidence before showing candidate alternatives; independent capture-time/source evidence; authenticity and archive-generated modification classification; reconstruction quality metrics beyond link counts; native scale boundary and backup verification.


## 12. GEO60 W1-W3 Follow-Up Addendum (2nd January 2027)

**Status:** W1 planning consolidation and W2 reproducible private test-bed demonstration are complete; the W3 architecture proposal was followed by GEO60.2 research-only standards review, specification, synthetic fixtures, producer, bounded read-only adapter, independent verifier and retained-baseline sidecar measurements recorded in Section 13. The W3 prototype remains unactivated. W4 and W5 remain on the roadmap without commencement. Option C, the Long-Term Preservation and Open Development Mandate and the W1-W5 sequence were owner-accepted on 2nd January 2027.

- **W1 planning consolidation:** published the [Glossary](GLOSSARY.md), [Licensing and attribution](LICENSING-AND-ATTRIBUTION.md), [Negative results and rejected approaches](NEGATIVE-RESULTS-AND-REJECTED-APPROACHES.md) and a current reading path in the [README](../README.md). Corrected stale/contradictory status statements without deleting historical evidence or untracked GEO58 drafts. Corrected the Arquivo.pt index description to **6,261,558,739 bytes and 18,338,146 records separately**, and replaced categorical impossibility wording with the accurate position that full-collection scalability is **unproven**: current free capacity cannot simultaneously hold the 688.7 GB compressed corpus plus expanded/indexed working data, and no full-collection ingestion or benchmark has been run.
- **W2 reproducible demonstration:** documented the deterministic public synthetic reproduction and read-only private verification baseline in [W2 reproducible test-bed demonstration](W2-REPRODUCIBLE-TEST-BED-DEMONSTRATION.md). The deterministic synthetic TAR.GZ source is 471 bytes with SHA-256 `0d10443bc85a0aeebb5450a1637f924f6c18d8d3585dd3e226757c7fa2fa6a93`; build/verify-workspace/reference-audit/redirect-audit/missing-audit/verify-browse all completed with exit 0; 5 entries produced 4 distinct payloads, 447 payload bytes, 420 stored bytes, 27 deduplicated bytes and 1 missing reference; verify-workspace PASS pins were manifest `1c4d4926b2ab329b9c91a56100c20569a4be1039d4e62c2925e25eff6522bd49` and summary `29dfe07155e53fcb9116b80a69fd8af1d87d2730aa16bd8f54d65e9f60f59b25`; `tests.test_international_pilot` passed 20 tests in 26.514 s. Read-only verification of the retained three-archive `Geo24-JCN` baseline passed with 82,071 records, 70,310 payload objects, 77,519 presentation files, 604,346 missing references and 9,362 source-affine references at unchanged manifest/summary pins; verify-workspace took 41.55 s at 926,004 KiB peak RSS and verify-browse took 12.84 s at 926,032 KiB peak RSS with 76 route checks. Detailed private W2 receipts/logs remain outside Git.
- **W3 architecture proposal:** [W3 evidence and uncertainty architecture proposal](W3-EVIDENCE-AND-UNCERTAINTY-ARCHITECTURE-PROPOSAL.md) reviews candidate standards (PROV-O/PROV-DM, OAIS, PREMIS, BagIt, OCFL, WARC, Memento, URI/WHATWG/HTML, RFC 3339/ISO 8601, JSON Schema, JCS) and proposes record families, interfaces, versioned schema direction, compatibility and migration policy, provenance/uncertainty semantics, independent-verification requirements and measurable acceptance criteria. **Proposal only:** no schema, store, UI, policy or architecture change is activated.
- **Open questions and limits:** the original open questions were taken up in GEO60.2 Section 13. Remaining limits include full ISO text/licence verification, optional maintained-validator conformance, production schema/UI integration, full-collection scale and a second concrete reuse case. No full-collection scale, production integration, GEO59.1 retrieval, frozen R10/R3 change or original-data mutation is authorised by W1-W3.

### Decisions, Limits and Next Actions

1. Review the W3 proposal and its open research questions before authorising any prototype; preserve it as proposal-only until then.
2. Keep all existing GEO59.1, R10/R3, preservation, infrastructure and production HOLD conditions unchanged.
3. W4 and W5 remain roadmap items and must not commence without separate owner approval and their documented gates.


## 13. GEO60.2 W3 Evidence Architecture Research and Research-Only Prototype Addendum (2nd January 2027)

**Status:** research-only specification, standards research, synthetic golden fixtures, producer, bounded read-only adapter, independent verifier and retained-baseline sidecar measurements are complete and **not activated**. No production schema, browsing behaviour, reconstruction substitution, frozen study, archive or workspace was modified, and no external retrieval occurred.

### Resolved Design Decisions

- **Identity and timestamps:** record identity is `rec:v1:` plus SHA-256 of canonical `{schema, schema_version, record_type, content}`; volatile creation timestamps and runtime timing are excluded from records and placed in separate reports. There is no `created_at` in records.
- **Append-only correction:** immutable records carry backward `supersedes` and `retracts` links only; `superseded_by` is not stored. Verifier derives retired state and rejects cycles, dangling targets and multiple active supersessions/retractions of the same target.
- **Canonical JSON:** restricted no-float RFC 8785-compatible profile with exact integer range, UTF-16 key ordering, ECMAScript string escaping, compact UTF-8 and LF lines. Producer and independent verifier implement it separately and compare test vectors.
- **Identifiers:** `occ:v1:` occurrence, `ref:v1:` reference with context, `sha256:` payload, `rec:v1:` evidence record and `bundle:v1:` bundle root identifiers, all derived deterministically from declared fields or content.
- **Public/private projection:** pinned `geocities.public-projection` 1.0 policy removes declared private fields, remaps internal record references in dependency order, creates distinct content-derived public IDs and pins the source bundle root. Public-only verification rejects private classifications/fields; source-bundle replay verifies exact projected identity set equality.
- **Bounded processing:** incremental manifest JSON stream, disk-backed SQLite occurrence/reference index, bounded-cache external merge sort and sidecar-only outputs; no workspace writes.
- **Evidence separation:** Observation, Relationship, Decision, Review and VerificationReceipt families plus six evidence layers, uncertainty statuses, explicit temporal kinds/precision/timezone/capture-claim flags and reason codes keep observations, evidence, uncertainty, policy decisions, review and historical claims separate.

### Research and Verification Evidence

- Standards and maintained implementations were checked through public pages/APIs on 2nd January 2027: PROV-O/PROV-DM (2013), ISO 14721:2025 edition 3, PREMIS 3.0, BagIt RFC 8493 (2018), OCFL 1.1.1 (2024), WARC ISO 28500:2017, Memento RFC 7089 (2013), RFC 3986, WHATWG living standards, RFC 3339, JSON Schema 2020-12, RFC 8785, and Python `rfc8785` 0.1.4, `jsonschema` 4.26.0, `bagit` 1.9.0 and `ocfl-py` 2.1.0. No package was installed or added; ISO full text/licence verification and running maintained validator compatibility remain limitations. See [W3 standards research](W3-STANDARDS-RESEARCH.md).
- Synthetic golden bundle contains **18 records across all five families** (7 Observation, 3 Relationship, 5 Decision, 2 Review, 1 VerificationReceipt) with root `b485300c9b6ffc82b030efe89df7428fc53248b73dc410f696044272e9943bad`; synthetic projection source and public bundle contain 2 records each; privacy markers are absent from public output and replay passes. Legacy 0.9 migration preserves input and is deterministic. Tests cover adversarial semantics/envelope/privacy/migration/payload/determinism/conformance failure cases; see [W3 prototype results](W3-RESEARCH-PROTOTYPE-RESULTS.md).
- Bounded read-only measurement against the retained three-archive baseline used separate sidecar outputs outside Git; exact aggregate record counts, bytes, wall times, peak memory, throughput and unchanged workspace pins are recorded in [W3 prototype results](W3-RESEARCH-PROTOTYPE-RESULTS.md).
- Hosted Ubuntu 26.04 compatibility run `53285659504` passed all six jobs (non-scale, near-ceiling, dense, expanded, larger and other) at code commit `4cb4ae2a9d146211eec91b3a92e0d27b4db71ff6`; discovered test modules increased to 83 and methods to 537. Subsequent documentation-only commits do not trigger compatibility CI.

### Decisions, Limits and Next Actions

1. Treat the W3 specification, schema, fixtures and modules as research-only evidence until separately reviewed and accepted.
2. Do not activate the schema in production, change existing browsing, perform automatic substitution, alter frozen studies or commence W4/W5 on the strength of synthetic conformance alone.
3. Keep private sidecar outputs, detailed logs and any source identities outside Git; public documentation reports only aggregate measurements and synthetic fixtures.
4. Remaining open questions: full ISO text/licence review, optional maintained-validator conformance, production integration/UI design, full-collection scalability and a second concrete reuse case. Existing GEO59.1, R10/R3, infrastructure, preservation and production HOLDs remain unchanged.

## 14. GEO60.3 W3 Independent Conformance, Privacy and Integrity Review Addendum (2nd January 2027)

**Status:** research-only adversarial review and targeted corrections complete; nothing activated in production, browsing, selection policy or frozen studies. Baseline review was published HEAD `a60608f134a235b3fa9ef4f269a9b8730b7ccbdb` / code commit `4cb4ae2a9d146211eec91b3a92e0d27b4db71ff6`; code corrections are in `db055fe0e5f5c2aac0fcdb3ce98cb69ebcb60534`.

### Findings and Corrected Decisions

- **Privacy:** the GEO60.2 public projection was withdrawn from default use because it retained private source record IDs, source bundle root hashes and private-derived occurrence/reference/payload IDs, and relied on field-name redaction insufficient for arbitrary string fields. New public disclosure profile uses `pubocc/pubref/pubpayload` IDs derived only from public scope/ordinal, positive allowlist sanitised records, fixed public provenance/policy/reviewer/vocabularies, canonical `disclosure-receipt.json`, public ID registry checks and a private-only audit mapping. Old schema/fixtures preserved; old public projection rejected by default. Full analysis: [W3 privacy threat model](W3-PRIVACY-THREAT-MODEL.md).
- **Canonical/conformance:** strict duplicate-key rejection and invalid UTF-8/BOM/constant/float rejection in producer/verifier/adapter; integer boundary checks; bounded manifest/record/schema/receipt reads; schema 1.1 with public reference types, restricted defines, temporal conditionals and no-float extensions. Restricted JCS profile remains explicitly not unrestricted RFC 8785; `jsonschema` 4.19.2 development validation accepted schema 1.1 and 28 synthetic fixture records; maintained `rfc8785` unavailable and not installed.
- **Evidence semantics:** family/status/tier maps, missing-reference constraints, source-affine limitations, temporal kind/precision/claim/timezone checks, manifest raw-byte provenance rule, decision basis requiring non-decision evidence, review verdict/reversibility link consistency, active contradictory review verdict rejection and receipt result/check/status consistency.
- **Append-only graph:** explicit active-source semantics; only active records' links retire targets; self/cycle/dangling/duplicate/multiple-active-replacement and contradictory active verdicts fail closed; correction-of-correction, retraction-of-correction, retraction-of-retraction, mixed and cross-family chains tested; no mutations or persisted forward pointers.
- **Migration/compatibility:** linked legacy 0.9 references remapped after ID recomputation; dry-run/atomic staging/partial-failure cleanup; extensions preserved; unknown envelope fields/duplicate keys/unsupported versions/forward/dangling/self/cyclic links rejected. Record schema 1.0 private fixtures remain preserved and valid; public disclosure uses schema 1.1 and separate disclosure bundle schema; old projection rejected rather than silently reinterpreted.
- **Resource/filesystem safety:** bounded record/item/manifest/receipt reads; multi-pass bounded fan-in external sort (`max_open_files`); atomic staging and cleanup; symlink/parent-alias/output-inside-workspace checks; adapter work SQLite removed before rename. Rigorous failure tests added. Retained-baseline measurement was not repeated because adapter record generation/output did not materially change; existing GEO60.2 measurements remain the only bounded real-sidecar baseline, with limitations documented in [GEO60.3 review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md).

### Verification Evidence and Next Actions

- Local W3 suite: **28/28 tests passed** (9 evidence, 12 verifier, 7 adapter) in 1.479 s; `tests.test_international_pilot`: **20/20** passed in 26.201 s; development conformance script: 17 canonical vectors and 28 schema-validated fixture records PASS.
- Hosted CI: Ubuntu 26.04 compatibility run `53290991868` passed all six jobs (non-scale plus near-ceiling, dense, expanded, larger and other) at code commit `db055fe0e5f5c2aac0fcdb3ce98cb69cbeb60534`; discovery reported 83 test modules / 545 test methods with partition checks passing. See [GEO60.3 review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md).
- Remaining limits: no real private disclosure/public projection test, no signing/key management or trusted timestamping, no full-collection scale/failure benchmark, scope reuse and public-value selection require procedural review, and public verifier cannot judge ethical appropriateness of allowed public values. Recommend keeping W3 research-only and performing further narrow review before any real-publication or production integration decision; W4/W5 remain uncommenced and GEO59.1/R10/R3/infrastructure/production holds unchanged.

## 15. GEO61 W3 Conditional Acceptance and W4 Selective Adjudication Research/Planning Addendum (2nd January 2027)

**Status (historical planning checkpoint; demonstration completion recorded in Section 16):** W3 has **conditional research-only acceptance** recorded; GEO61 W4 research and planning proposal were complete for independent review at this checkpoint. This section records the planning state before the separately authorised GEO61.1 synthetic demonstration; no real R10/R3 adjudication, candidate generation/scoring, frozen-sample change, W3 production activation, real private disclosure, dependency/model install/download or W5 work occurred.

### W3 Acceptance Record and Carried Findings

- ChatGPT independently reviewed the GEO60.3 archive: archive SHA-256 matched; all 30 internal manifest entries verified; 21/21 producer and verifier test methods passed; 17/17 canonical vectors passed; 28/28 schema fixture records validated with `jsonschema` 4.26.0; live GitHub HEAD and all six hosted CI jobs independently confirmed. Conditional research-only acceptance is recorded in [GEO60.3 review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md) Section 10.
- Additional findings: verifier graph processing retains record identities/relationships in memory, so strictly bounded memory independent of record count is not established; public disclosure generation loads complete record collections in memory; public graph structure and permitted semantic categories may still enable correlation; seven adapter tests and pilot regression were not independently rerun because the review archive lacked the required pilot implementation. Resource findings are carried to W5; W3 is not reopened unless a specific blocking defect emerges.

### W4 Research and Planning Findings

- [W4 selective adjudication research](W4-SELECTIVE-ADJUDICATION-RESEARCH.md) compares deterministic verification, weak supervision, calibrated tabular models, active learning/uncertainty sampling, selective prediction/abstention/conformal risk control, human-in-the-loop blind review, disagreement measurement, stratified QA, and local embeddings/LLMs. Findings: deterministic first; transparent calibrated assessment only for low-risk/abstention with audit; active learning only on separate development pool with random/diversity/risk quotas; independent corroboration for disputes/medium-high risk; human judgement/blind controls for ambiguity and ethics; explicit unresolved outcomes; never treat models or weak rules as ground truth.
- Maintained software/model assessment checked public metadata on 2nd January 2027 without installing/downloading/benchmarking: `scikit-learn` 1.10.0 BSD-3-Clause (2026-12-09) and `MAPIE` 1.6.0 BSD-3-Clause (2026-10-19) / `crepes` 0.9.1 BSD-3-Clause (2026-06-12) are candidate transparent/conformal libraries after approval; `modAL` PyPI name now refers to Apache-2.0 Modal cloud client (1.7.1, 2026-12-16) rather than classic active learning and is rejected; `small-text` 1.4.1 (2024), `snorkel` 0.10.0 (2024), `uncertainty-toolbox` 0.1.1 (2023) are older/deferred; `cleanlab` 2.9.0 Apache-2.0 optional later; `krippendorff` 0.11.0 is GPL-3.0-or-later and not adopted; annotation platforms Label Studio Community 1.23.2 Apache-2.0 (no RBAC in Community), Argilla 2.8.0 maintenance mode, doccano 1.8.6 MIT are deferred/rejected for initial synthetic demo. Local model metadata: `all-MiniLM-L6-v2` Apache-2.0, `bge-small-en-v1.5` MIT, `SmolLM2-135M-Instruct`/`Qwen2.5-0.5B-Instruct` Apache-2.0, `Phi-3-mini-4k-instruct` MIT, Llama-3.2/Gemma custom/gated; none downloaded/benchmarked and none recommended as decision authority. N100 (4 vCPU, ~15 GiB RAM, no GPU) suits lightweight deterministic/tabular work; Apple Silicon exact hardware/RAM unverified; no installs/downloads authorised.
- [W4 selective adjudication proposal](W4-SELECTIVE-ADJUDICATION-PROPOSAL.md) defines five tiers (deterministic verification, calibrated evidence assessment, independent corroboration, human judgement, abstain/unresolved), a proposed 60-case development/calibration + 108-case frozen invented synthetic demonstration protocol across six strata, blind/leakage/active-learning controls, a risk register (R1-R19) and proposed measurable acceptance criteria AC1-AC12: <=50% human touches, zero incorrect automated acceptance, explicit abstention/evidence-sufficiency/reproducibility/resource/independent-verification/leakage/privacy/licence gates. Proposed core resource budget on N100: <=120 s wall, <=1 GiB peak RSS, <=100 MiB artefacts, zero network. All are planning targets for a future authorised synthetic demo, not achieved results.
- W3 1.1 is assessed as capable of supporting a small private research-only synthetic demo mapping evidence to Observation/Relationship, policy/triage to Decision, reviews/disagreements to Review, verification to VerificationReceipt; no W3 production activation, schema change or private graph public disclosure is proposed. W3 in-memory graph/public-disclosure loading limits remain carried to W5.

### Decisions, Limitations and Next Actions

1. Keep W3 conditionally accepted research-only and unactivated; do not reopen W3 implementation unless a specific blocking defect emerges.
2. Independently review W4 research/proposal and decide whether to authorise a bounded synthetic demonstration under the proposed gates, dependency/model policy and budgets; do not implement or run it yet.
3. Keep frozen R10/R3, the 200-target sample, Stage A/A2/M0-M4, holdout and scoring unchanged and HOLD; W4 is a separate future-study methodology only.
4. Keep W5 uncommenced; carry W3 memory/graph/disclosure resource findings into W5. Preserve all private evidence and untracked GEO58 drafts outside/untouched.


## 16. GEO61.1 W4 Dependency-Free Synthetic Demonstration Addendum (2nd January 2027)

**Status:** G0 protocol freeze, G1 deterministic baseline and dependency-free G3 synthetic evaluation completed on 168 invented synthetic cases (60 development, 108 evaluation) under implementing commit `1410272681c07ff35b1eceb53879ab347b527d2c`. `G2` calibrated-model research remains on HOLD; `G4` independent review and owner decision remain pending. No real R10/R3 adjudication, candidate generation/scoring, frozen-sample change, GEO59.1 request, package/model install/download, network request, W3 activation/schema change, production integration, substitution, live fallback, infrastructure change or W5 work occurred.

### Frozen Package and Method

- [W4 synthetic protocol](W4-SYNTHETIC-DEMONSTRATION-PROTOCOL.md) freezes `fixtures/w4/protocol.json` (file SHA-256 `6f8efcc36afcc7aa6f323744a92c27013066afa33fee055d9d0f0aefb71410dd`; canonical SHA-256 `eed2796e15a6a190ce5f402405b89bfa33d7d2cdb79474e13ea8ad0516f6006f`), fixture manifest (`374703d1503fb5a0a88c4c313a5d0e2a5c8d6279a95ea3c83cf942bcdfba4904`), six strata and truth labels, deterministic rule priority, simulated blind reviewer profiles A/B, stratified audit/setup selection, workload accounting, controls, acceptance matrix and N100 resource limits.
- Public fixture packets and manifest are committed; hidden synthetic truth root hashes are recorded in the manifest but truth rows are generated separately after producer/reviewer subprocesses and passed only to scorer and standalone verifier. No hidden truth is committed or copied to public results.
- Standard-library implementation modules: `w4_netguard.py`, `w4_fixtures.py`, `w4_producer.py`, `w4_review.py`, `w4_scorer.py`, standalone `w4_verifier.py` (no imports of producer/reviewer/scorer/fixture/demo/guard modules) and orchestrator `w4_demo.py`; tests in `tests/test_w4_synthetic.py` and `tests/test_w4_verifier.py`.
- Reviewer workload separates 12 development setup touches from 40 evaluation simulated touches (24 stratified audit, 6 independent audit subset, 10 escalations), covering 29 unique evaluation cases with 11 repeat/independent touches and 0 actual human touches. Simulated touches are workload proxies, not measured human time.
- Controls include incomplete-packet escalation, reference-error refusal precedence, duplicate-copy non-conflict, misleading contextual non-replacement, contradictory temporal uncertainty, all-abstain baseline, label-permutation baseline, forbidden truth/stratum leakage rejection, duplicate-key/symlink/record-size rejection, audit-hook sentinel truth boundary, tamper-negative verifier tests and two independently launched pinned-run byte comparison.

### Results and Validation

- Public-safe [W4 synthetic results](W4-SYNTHETIC-DEMONSTRATION-RESULTS.md) and `fixtures/w4/results/` record 103/108 (95.37%, `9537` basis points) useful final coverage; per-stratum coverage 17/18 (94.44%) for S1 to S5 and 18/18 (100%) for S6. Automated decisions were also 103/108 correct with 0 incorrect automated acceptances, 0 incorrect definitive identity acceptances and 0 model-driven identity acceptances.
- The five incorrect final outcomes are incomplete S1 to S5 escalations (1 unresolved-disagreement each in S1, S4 and S5; 1 unresolved each in S2 and S3); S6 incomplete still refused unsupported/malformed due reference-error precedence. No incomplete absence misclassification occurred.
- Simulated review count: 40 evaluation touches <=54 and 52 total including 12 setup touches <=65; profile counts 11 reviewer-a and 41 reviewer-b; 0 suggestion exposures; all 52 review records blind and simulated. Escalation pairs agreed 2/5 and disagreed 3/5 (raw agreement 40%, Cohen's kappa 0/1 decimal `0.0000`); all 3 disagreements were preserved and finalised `unresolved-disagreement`. Audit primary agreement with automated outcomes was 24/24 and independent subset agreement 6/6 (both kappa 1/1, decimal `1.0000`).
- All-abstain control scored 18/108 (16.67%) and failed coverage; label-permutation control scored 14/108 (12.96%) for automated and final coverage and failed coverage. Evidence integrity had 0 missing required fields, 0 missing-evidence auto-accepts and 0 packet-hash mismatches.
- Independent verifier result `PASS` with all replay, receipt, role-boundary, network-log and leakage checks true. Negative tests rejected tampered decisions, missing required fields, evaluation, receipts, boundaries, network log, hidden truth, symlinks, duplicate JSON keys, oversized records, manifest hash tampering, injected packet truth keys and fixture symlinks. Audit-hook boundary test confirmed producer/reviewer did not open a sentinel truth path.
- Local tests: 21/21 passed in 4.015 s (test-suite time reported separately from core runtime). Two independently launched pinned runs had byte-identical deterministic root `83a00491dd098ae8ef1c15270b1f64f2627dc4f412f3ce7064fcc4a0a4d2192e` over 10 deterministic files; comparison `PASS`. Core run resource measurements were 601 ms and 580 ms wall, 24,680 KiB and 24,568 KiB peak RSS, 199,377 persistent artefact bytes and 0 network attempts, below the 120 s, 1 GiB, 100 MiB and 0 gates. Optional G2/ML criteria were reported not applicable, not passed.
- Hosted CI: Ubuntu 26.04 compatibility run [53298013815](https://github.com/NixMcRetro/GeoCities/actions/runs/53298013815) passed all six jobs (non-scale plus near-ceiling, dense, expanded, larger and other scale shards) with partition checks passing at code commit `1410272`; local discovery contains 85 test modules and 566 test methods. Follow-up run [53299077013](https://github.com/NixMcRetro/GeoCities/actions/runs/53299077013) at results commit `56995f6` also passed all six jobs.

### Risk Update, Limits and Next Actions

- [W4 proposal risk update](W4-SELECTIVE-ADJUDICATION-PROPOSAL.md) Section 9 maps R1 to R19 against demonstration evidence. Controls passed at synthetic scale; synthetic-to-real shift, human workload/fatigue, real-study independence, packet-scope policy, cross-version determinism and OS sandboxing limitations remain open or unaddressed. Procedural subprocess separation and socket monkeypatching are not OS sandboxing or a firewall.
- Recommended next gate is independent external review and owner decision (`G4`) of the public protocol/fixtures/code/tests/results and self-contained review archive outside Git. `G2` calibrated-model research remains HOLD pending separate dependency, licence and installation approval; W5 is not commenced. Do not convert synthetic success into real historical accuracy, real human workload, production readiness or frozen R10/R3 authorisation.

## 17. GEO62 W5 Partitioned-Scale and Local Evidence Supplement Research/Planning Addendum (3rd January 2027)

**Status:** research and planning only; complete for independent review. Public records: [W5 research](W5-PARTITIONED-SCALE-RESEARCH.md) and [W5 proposal](W5-PARTITIONED-SCALE-PROPOSAL.md). No W5 implementation, demonstration execution, real local metadata scan, package/model installation or download, network retrieval, source/archive/frozen-study change, W3 code/schema change, production/browsing/substitution activation, infrastructure/service change or W5.1 work occurred.

### W5 Research and Comparative Findings

- **W3 resource findings carried and addressed as design requirements:** verifier graph/identity memory growth and whole-collection public disclosure loading are not solved by ordinary bounded parsing alone; W5 proposes disk-backed global ID/edge/active-source verification and streaming per-record disclosure. Residual public graph correlation remains a known privacy risk not solved by partitioning, and real private disclosure remains prohibited.
- **Actual baseline reused:** W2 82,071-record verification at 926,004 KiB peak RSS / 41.55 s; W3 adapter 695,779 records / 1,198.42 MiB JSONL / 4.837x manifest / 837.88 s / 55,176 KiB RSS; W3 verifier 281.91 s / 46,880 KiB RSS; GEO59 6,261,558,739-byte CDXJ / 18,338,146 records / about 13.2 GiB peak temp SQLite / 14m27s run 1, 18m01s run 2 / ~2.2 GiB RSS. Estimates (about 546 GiB JSONL, ~325 million records and ~109 adapter-hours by naive full-collection linear scaling) are explicitly estimates, not measurements or full-collection feasibility claims.
- **Public-source software assessment (metadata/docs only, nothing installed or benchmarked):** SQLite upstream 3.55.0 (7th December 2026, public domain) versus observed N100 3.46.1; DuckDB 2.0.1 LTS (20th November 2026, MIT; support to at least October 2027; disk spilling, default memory limit 80% RAM); GNU coreutils 9.13 (23rd December 2026, GPL-3.0-or-later) while N100 `sort` observed as uutils coreutils 0.10.0; zstd CLI 1.5.7 observed and Python 3.14 `compression.zstd`, `zstandard` 0.26.0 (4th December 2026, BSD-3-Clause, not Python 3.12 baseline); `warcio` 1.8.2 (28th October 2026, Apache-2.0), `pywb` 2.12.0 (17th December 2026, GPL-3.0), OutbackCDX 1.1.1 (Apache-2.0, Java/RocksDB/CDXJ experimental); NetworkX 3.7 (21st September 2026, BSD-3-Clause), rustworkx 0.18.1 (30th July 2026, Apache-2.0), Kuzu archived 10th October 2025 (MIT); restic 0.20.0 (19th November 2026, BSD-2-Clause), Borg 1.4.5 (19th July 2026, BSD-3-Clause), OCFL 1.1.1 / `ocfl-py` 2.1.0 MIT / `bagit` 1.9.0 CC0/Public Domain; WARC ISO 28500:2017, CDXJ, OAIS ISO 14721:2025, PREMIS 3.0, BagIt RFC 8493, PROV-O/PROV-DM and restricted RFC 8785 profile.
- **Architecture findings:** choose immutable canonical segments in deterministic fixed logical hash buckets + rebuildable SQLite indexes + separate logical global root and layout root + disk-backed global verification + append-only generations + staged atomic commit/quarantine recovery + streaming public disclosure. Reject monolithic JSONL as full-collection store, SQLite/DuckDB as canonical byte authority, in-memory graph libs, Kuzu, backup tools replacing evidence storage, compressed bytes as identity, and partition-local-only correctness.
- **Local evidence supplement architecture:** separate private rebuildable candidate discovery index from evidence/decision/reconstruction layers; preserve exact original URL/path bytes separately from derived lookup keys; retain source/payload/occurrence provenance, explicit temporal uncertainty kinds, duplicate/conflict groups, source-affine and cross-collection candidates, bounded-index absence and unresolved/insufficient outcomes; treat WARC/CDXJ metadata as future adapter boundary, no retrieval, substitution or automatic adjudication.

### Proposed Protocol, Acceptance and Risk Register

- [W5 proposal](W5-PARTITIONED-SCALE-PROPOSAL.md) defines W5-R1 to W5-R22 risks and failure modes, proposed W5.1 staged implementation recommendation, and a proposed preregistered synthetic demonstration protocol on invented records only: 30,000/120,000 record corpora, 1/4/16/64 partitions, uniform/80-20/90% hotspot/empty/cross-partition mixed/incremental append-correction-retraction scenarios, positive/negative/fault-injection controls, independent verifier reproduction and streaming privacy disclosure tests.
- Proposed measurable criteria W5-AC1 to W5-AC12 include deterministic logical roots and layout roots, <=256 MiB peak RSS and bounded 30k-to-120k memory growth, <=2.5x persistent and <=2.0x temporary storage amplification relative to canonical input bytes, 100% global negative-control rejection, append-only incremental equivalence, interruption/ENOSPC/EIO/corruption recovery without partial publication, privacy/leakage zero findings, standalone verifier reproduction, N100 wall/resource/network limits and scope/review gates. All budgets are proposals, not achieved results.

### Decisions, Limitations and Next Actions

1. Keep W5 implementation and all real local metadata scans unexecuted; recommend independent review of GEO62 and an owner decision whether to authorise W5.1 dependency-free synthetic implementation.
2. Preserve W3 1.1 implementation and fixtures unchanged; W5.1 must be separate modules/protocol, standard-library Python plus local SQLite, with no package/model install, network, source archive access, frozen-study access or production integration.
3. Any W5.2 local metadata preflight requires separate explicit owner approval and bounded read-only scope; any W5.3 dependency benchmark or future full-collection architecture requires separate licence/dependency/capacity/security gates and installed planned drives.
4. All W4 `G2`/`G4`, W3 activation, GEO59.1, R10/R3, infrastructure, storage, backup, production, substitution and W5 scope holds remain unchanged. Preserve all historical records and untracked GEO58 drafts.
