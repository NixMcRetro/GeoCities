# Bounded missing-reference and shared-resource recovery study (R10/R3)

1st January 2027. **Status: amended after independent review (CONDITIONAL GO);
Phase 1 synthetic implementation and regression testing are complete and await
independent review. Phase 0/2 real-data processing, larger-scale processing and
production integration remain separately gated and have not started.**

This plan addresses the next substantive GeoCities reconstruction task recorded
in [CURRENT-STATUS.md](CURRENT-STATUS.md), [ROADMAP.md](ROADMAP.md) and
[RESEARCH-REGISTER.md](RESEARCH-REGISTER.md) (R10 and R3). It builds on the
existing retained test bed and standard-library pilot rather than starting a new
infrastructure programme. Gate 1 is accepted; Gate 2 remains **HOLD** and
Mainframe remains outside scope.

## 1. Purpose, scope and non-goals

The study will measure whether missing historical references in the retained
test-bed reconstruction can be recovered or narrowed by evidence-graded
shared-resource analysis, and whether those findings can improve practical
private browsing without substituting uncertain content.

In scope:

- read-only analysis of an existing retained completed reconstruction workspace
  on the Samsung-backed workspace, with integrity verification before and after;
- bounded metadata sampling and private evidence packets for a small,
  pre-registered target sample;
- deterministic synthetic regression fixtures and negative controls;
- independently established ground truth and measurement of precision, false
  positives, unresolved/ambiguous handling, temporal evidence and resource/page
  impact;
- reuse and, where justified, small extensions to existing standard-library
  audit tooling.

Not in scope:

- automatic merging, automatic substitution, rewriting stored presentation or
  serving inferred content as historical fact;
- live-network or external-web fallback, downloads, scraping or bulk retrieval;
- executing archived scripts, malformed parsers or untrusted code;
- modifying original archives, research trees, completed workspaces, permissions
  or metadata;
- new database, search service, WARC pipeline, storage backend or delegated
  containment/decoder work;
- unrestricted processing of all missing references, full-collection ingestion,
  production integration, host/service changes, Gate 2 cleanup or Mainframe.

## 2. Baseline, reviewed research and reusable components

### 2.1 Retained test-bed baseline

The reference baseline is the retained three-archive `Geo24-JCN` reconstruction
already documented in
[HISTORICAL-ADDRESSING-AND-RESOLUTION.md](HISTORICAL-ADDRESSING-AND-RESOLUTION.md)
and [RESEARCH-REGISTER.md](RESEARCH-REGISTER.md): 82,071 records, 77,521 regular
files, 70,310 distinct payloads, 30,959 HTML and 60 CSS occurrences. Existing
aggregate measurements establish:

- 604,346 missing reference occurrences referring to 264,729 unique exact-string
  targets; 550,757 occurrences are not captured, 53,090 have unsupported URL
  schemes, 483 are conflicting candidates and 16 are malformed.
- 71,779 targets are repeated (411,396 occurrences); 30,290 span multiple
  candidate source sites (241,213 occurrences; maximum 2,233 sites), 4,719 span
  multiple source archives and 137 span multiple source hosts.
- Shared-path candidates include `/pictures/` (89 targets / 15,084 occurrences),
  `/clipart/` (172 / 633) and `/images/` (1,430 / 4,188), alongside platform
  host categories such as `yimg` (89 / 59,644) and `visit_geocities` (14,623 /
  29,562). These are leads, not proof of shared ownership or recoverability.
- Existing captured payload sharing is observable: 3,099 payload digests occur
  at more than one URL (7,873 occurrences), 23 cross hosts (110 occurrences), and
  2,793 recur across candidate site prefixes. Separately, 978 exact URL keys
  carry more than one distinct payload (1,956 occurrences); conflicts must never
  be flattened.
- Meta-refresh observation identified 192 elements on 191 pages (190 extractable
  targets): 37 resolve to captured resources and 153 do not. Authored
  meta-refresh observations are not applied redirects and lack capture-time
  validity; raw TAR payloads lack HTTP status/Location headers.

Existing tooling and measured baseline cost on `Geo24-JCN` (Linux peak process
RSS includes manifest loading; timing is host-dependent, not a production
forecast):

| Component | Existing capability | Baseline observation |
| --- | --- | --- |
| `missing-audit` | Manifest-only exact-target census, aggregate-only output | 9.50 s / 1,104,764 KiB |
| `reference-audit` | Reference syntax, identity, site and payload-sharing census | 108.65 s / 926,508 KiB |
| `redirect-audit` | Read-only meta-refresh classification; optional private JSONL sidecar | 55.06 s / 926,008 KiB |
| `verify-workspace` | Read-only manifest/payload/presentation integrity verification | 146.98 s / 926,232 KiB |
| `verify-browse` | Automated restricted HTTP report and browser checks | 1.83 s / 132,236 KiB on `Geo22-Objects` |

Reusable project components, before considering any bespoke implementation:

- `geocities_rebuild/international_pilot.py`: content-addressed `sha256-v1`
  payloads, `records`/`missing`/`source_affine` provenance, original reference
  retention, URL resolution, manifest loading, `missing-audit`,
  `reference-audit`, `redirect-audit`, `verify-workspace` and `verify-browse`;
- `tests/test_international_pilot.py`: deterministic synthetic TAR fixtures,
  aggregate-output leakage checks, tamper/fixity and temporal-version fixtures;
- project research trials under `tests/storage_*`, especially evidence-bound
  recovery/restoration decisions, candidate registry coverage/roles/mappings,
  bounded temporal windows, explicit alias/case resolution and payload
  assessment. These are research models, not production policy;
- standard-library Python 3.12+ tooling only. No additional maintained package
  has been demonstrated necessary for a read-only pilot.

### 2.2 Upstream methodology and maintained tools reviewed

Existing public metadata and methodology review is recorded in
[SCOPE-ASSESSMENT.md](SCOPE-ASSESSMENT.md) and
[RESEARCH-REGISTER.md](RESEARCH-REGISTER.md) (observed 1st January 2027). Before
any dependency adoption, licence, maintenance, security and compatibility must be
re-checked; no new dependency is proposed here.

| Source/tool | Observed status/licence | Relevant lesson or reusable component | Decision for this study |
| --- | --- | --- | --- |
| `webrecorder/pywb` | Active; GPL-3.0 | URL canonicalization/SURT, established replay and explicit distinction between discovery order and selection eligibility | Reuse methodology concepts only; avoid heavy WARC dependency for manifest/static pilot |
| `iipc/outbackcdx` | Active; Apache-2.0 | CDX index server for WARC/CDX scale | Not needed for bounded read-only pilot |
| `webrecorder/warcio` | Active; Apache-2.0 | Streaming WARC/ARC records | Revisit only if a WARC pipeline is separately selected |
| `webrecorder/wabac.js`, `webrecorder/replayweb.page` | Active; AGPL-3.0 | Browser-side archive replay | Out of scope; broader active-content surface |
| `ArchiveBox` | Active; MIT | Captures current live sites | Not a reconstruction or historical-recovery source |
| Archive Team GeoCities wiki/patched torrent | Public metadata; archive data restricted | Provenance and selective-main-collection recovery lead | Not a remediation plan for missing references; no downloads |
| Restorativland/OoCities/tentcities leads | Public/self-reported; access and independence not verified | Broken-link-driven cross-mirror recovery ideas | Treat as unverified methodology leads; no scraping or live dependency |
| Memento RFC 7089; Archive-It patch crawls | Standards/methodology references | Separate requested/actual dates and explicit missing-document inventories; bounded capture windows | Adopt concepts only; no date auto-selection or live TimeTravel |
| Ainsworth/Nelson temporal-coherence research; archive-fixity ethics research | Published research references | Sticky versus sliding targets, cohort/window evidence, hashes are not proof of public-web fixity, privacy limits | Inform evidence and temporal-state separation; no new native processing |

No reviewed upstream project supplies an offline, preservation-safe,
standards-compliant shared-resource recovery component for this test bed.
Project-specific measurement is therefore warranted, but only as a bounded
read-only study reusing existing pilot primitives.

## 3. Evidence hierarchy and decision classes

The six required layers from
[HISTORICAL-ADDRESSING-AND-RESOLUTION.md](HISTORICAL-ADDRESSING-AND-RESOLUTION.md)
remain distinct: original recorded reference, standards-resolved URL,
historically demonstrated alias/redirect, byte-identical content across URLs,
probable intended resource inferred from context, and ambiguous/unresolved.
Every output preserves the original reference and occurrence provenance.

Identity evidence and temporal evidence are **separate dimensions**:

| Class | What establishes it | Permitted interpretation | Prohibited inference |
| --- | --- | --- | --- |
| `original-unresolved` | Existing missing/conflict record with original reference preserved | Original reference remains authoritative and unresolved | No invented candidate selected |
| `confirmed-url-capture` | Exact URL identity (host/path/query spelling rules explicit) captured in an independently identified authorized source, fixity verified | Resource exists at that URL in archive evidence; candidate retained with provenance | Does not prove author intent, capture date or page-time coherence; conflicting payloads remain conflicts |
| `confirmed-dated-alias` | Historically demonstrated mapping with dated archived evidence and explicit validity bounds (if such evidence is available) | Time-bounded alias observation with evidence citation and reversal record | Authored meta-refresh alone is not proof an applied redirect or captures date; no unrestricted mapping |
| `inferred-payload-substitution` | Same payload bytes/digest at a different URL/host | Shared-payload candidate requiring disclosed provenance/confidence | Identical bytes do **not** establish URL identity or temporal validity |
| `inferred-contextual-substitution` | Unique basename/case/path/host convention or platform pattern with no direct identity evidence | Low-confidence contextual candidate; multiple candidates become ambiguous | Filename, path prefix, content hash or proximity alone cannot confirm identity |
| `ambiguous` | Multiple incompatible URL identities or multiple distinct payloads for the same URL, or unresolved temporal conflict | All candidates retained; not counted recovered or substituted | No silent winner or latest/closest date selection |
| `unresolved` | No candidate, malformed/unsupported reference, excluded scheme, or insufficient evidence | Reported honestly as unresolved | No fabricated or live fallback |

Temporal states for every candidate are `dated-compatible` (explicit bounded
evidence), `dated-conflicting`, `undated-unknown`, or `mtime-only-not-capture`.
TAR mtime is never capture-time proof. A `confirmed-url-capture` with
`undated-unknown` is still only confirmed URL/payload availability, not confirmed
temporal recovery. Only **confirmed** classes may be called recovery; inferred
classes are always labelled **candidate substitution** and stay reversible.

Temporal assessment uses an explicit, versioned and fingerprinted
`TemporalPolicy` rather than an implicit date heuristic. The policy bounds alias
observation dates and destination payload capture dates independently (one UTC
day each, matching the existing project synthetic bounded-window maximum), and
records a rationale. Dated hyperlink, directory-entry or profile observations
are **not** confirmed aliases without independent identity evidence; authored
meta-refresh remains observation-only. Destination payload capture dates are
assessed independently: missing/unknown destination dates leave the alias
unresolved/undated, and incompatible destination dates make it ambiguous/dated-
conflicting even when alias observation dates are compatible.

## 4. Experimental design

### 4.1 Inputs, ground-truth isolation and preservation controls

- Primary input: the existing completed `Geo24-JCN` workspace on the encrypted
  Samsung-backed store. `verify-workspace` must pass before and after the study;
  manifest/summary pins are recorded privately.
- Secondary check input: `Geo22-Objects` for fixture/tool sanity only; counts are
  never combined across workspaces without a common denominator.
- Read-only historical research sources may be consulted only within bounded,
  explicitly listed file/metadata checks; no writes, symlink following,
  extraction or decompression of large archive sets. Any raw compressed-archive
  extraction requires separate approval.
- All private evidence and intermediate outputs live outside the repository and
  completed workspace in an owner-approved private Samsung-backed directory,
  mode restricted, never committed. Public outputs are aggregate-only and pass
  an automated disclosure check for target strings, hostnames, paths, payload
  digests, private identities and checksums.
- **Ground-truth isolation is mandatory.** Frozen labels, withheld occurrences
  and masked-holdout truth live in a separate private truth store that candidate
  generation never mounts, opens or receives. Candidate input is produced by an
  explicit allow-list projection from the filtered occurrence set: any withheld
  occurrence is removed before URL, host/basename, payload-digest-to-URL,
  directory, cohort, alias, baseline-capture and provenance secondary indexes are
  built. Withheld capture identity, URLs and digests are removed from duplicate
  capture records, baseline captures, aliases (including alias evidence and
  identity-provenance locators) and candidate payload hints. A payload hint
  survives projection only when it carries independently established provenance
  and does not reference withheld provenance/digests; otherwise it is detached.
  There are no stale references, reverse maps, tombstone locators,
  trace/provenance IDs, counts of hidden identities, or summary fields that
  reveal withheld records. Non-withheld capture evidence and provenance remain
  intact so independent capture evidence is preserved. Candidate methods execute
  against only this projected view and produce a frozen output ledger before
  labels are opened for scoring. Scoring reads candidate outputs plus frozen
  labels/withheld truth separately; no candidate process receives the truth
  path.
- **Freeze candidate methods before real-target adjudication and scoring.**
  The fingerprinted method configuration binds implementation source content for
  methods and relevant helpers/classes, method and schema versions, baseline
  adapter version, temporal policy and its fingerprint, method ordering,
  candidate retention limits and global row limit, deterministic ordering/tie
  rules and overflow policy. Any substantive method, helper, policy, order,
  limit or schema change alters the fingerprint and requires a recorded method
  version and scoring receipt. Real-target adjudication labels are produced and
  frozen with their own digest before candidate evaluation is scored; if a
  method or rule changes after labels exist, scoring is rerun against the
  unchanged frozen labels and labels are never regenerated to fit a method.
  Synthetic Phase 1 fixtures keep construction-time truth separate from the
  candidate view and assert that labels/withheld data are absent from method
  inputs and aggregate outputs.

### 4.2 Phase 0 — baseline freeze and sampling frame

1. Verify the selected workspace with `verify-workspace`; record private pins and
   aggregate integrity counts.
2. Reproduce or reuse the pinned aggregate baseline (`missing-audit`,
   `reference-audit`, `redirect-audit`) within the Phase 0 budget. No payload or
   workspace modification.
3. Construct a deterministic sampling frame from manifest metadata using a
   pinned manifest digest and deterministic hash seed, independent of any
   recovery score. Target up to **200 unique target strings** with quota 25 per
   non-empty stratum (overlap resolved by fixed priority; shortfalls recorded and
   not backfilled with biased alternatives):
   - platform/shared host categories (`yimg`, visitor/counter and GeoCities
     platform hosts);
   - shared path prefixes (`/pictures/`, `/clipart/`, `/images/`);
   - high source-site spread (5+ candidate sites);
   - cross-archive and cross-source-host spread;
   - same-host repeated targets / basename or case candidates;
   - singleton/rare not-captured targets (random baseline stratum);
   - conflicting-candidates targets;
   - unsupported-scheme/malformed negative controls.
4. Pre-register candidate methods, scoring formulas, adjudication instructions and
   the private sample manifest before any real-data candidate evaluation.
   Stratified oversampling is not a probability sample of the collection; no
   population recovery forecast is permitted.

### 4.3 Phase 1 — synthetic fixtures and negative controls

Add deterministic synthetic fixtures (no real URLs/identities/data) covering at
least 16 scenario families and at least 100 labelled target/reference cases:

- exact URL match in an independent archive, including conflict and duplicate
  occurrences;
- same bytes at a different URL and host (must remain inferred);
- same basename different bytes, same case-fold collision, percent-encoded
  separators/spaces, backslashes, queries, fragments, HTTP/HTTPS and bare/www;
- unique contextual candidate versus multiple ambiguous candidates;
- dated alias/window compatibility, conflicting dates, undated/meta-refresh
  observation-only cases, compatible alias dates with unknown/incompatible
  destination capture dates, and dated link/directory/profile observations
  lacking independent identity evidence;
- malformed/unsupported schemes (mailto, javascript, ftp), empty/zero-byte
  payloads, saved error/soft-404-like payload and quarantined/unusable frames;
- adversarial isolation routes covering aliases, payload hints, duplicates,
  baseline captures and secondary indexes;
- original reference bytes, provenance and reversible decision retention.

Every fixture has a construction-time ground-truth identity class and temporal
state. Public aggregate output must contain no target names, paths, hashes or
private identifiers.

### 4.4 Phase 2 — independent ground truth and bounded real pilot

Ground truth must be independent of the candidate-scoring implementation and
frozen before evaluation. Three complementary sources are used:

1. **Constructed synthetic truth:** labels known by construction for all Phase 1
   fixtures and negative controls.
2. **Withheld real capture truth (masked holdout):** build disposable read-only
   metadata projections of the retained workspace with selected source
   occurrences withheld from the candidate index. The withheld occurrence's URL
   and payload identity are ground truth for exact-URL recovery/negative-control
   checks; TAR mtime is not treated as temporal truth. The workspace itself is
   never altered.
3. **Independent real-target adjudication:** for the up-to-200 genuine missing
   targets, the owner/independent reviewer assigns frozen labels from raw
   read-only archived evidence and provenance packets without seeing method
   scores or rankings: `exact-url-evidence`, `dated-alias-evidence`,
   `payload-only-different-url`, `contextual-only`, `ambiguous/conflicting`,
   `no-evidence`, or `unknown`. Labels are hashed/frozen before scoring. If only
   one reviewer is available, that limitation is disclosed; unresolved or
   disputed cases remain explicit and are never counted as correct.

This design acknowledges an identifiable limit: the true recoverable population
of originally missing targets is unknown. The study therefore reports:

- candidate **precision/false-discovery proportion** against independent labels;
- **negative-control false-positive rate**;
- **pilot yield** (confirmed/inferred per sampled target) as a bounded sample
  observation, not collection-wide recall;
- **controlled recall** only where a withheld ground truth exists (synthetic and
  masked holdout).

### 4.5 Phase 3 — optional next gate (separate approval)

Only after Phase 0–2 results pass review may a larger metadata-only follow-up or
a read-only presentation/UX improvement be proposed. Any broader target
population, raw archive access, UI change, production integration or additional
storage component requires separate scope and approval. Gate 2 is unaffected.

## 5. Candidate methods to compare

Methods are evaluated independently and combined only with all original
provenance retained. No method is permitted to select or rewrite content.

- **M0 — current reconstruction baseline:** a tested adapter to the existing
  `geocities_rebuild.international_pilot.reference_candidates` and
  `choose_reference` resolver with source-affine, exact, directory-index,
  unique-case and conflict behaviour, preserving provenance. The former empty
  synthetic placeholder is removed; incremental recovery is never measured
  against an artificial all-unresolved baseline. Adapter version is included in
  the method fingerprint and aggregate metadata.
- **M1 — exact URL availability in another authorized source:** exact URL key
  match with explicit host/path/query spelling; multiple payloads retained as
  conflict. May reach `confirmed-url-capture` (temporal unknown unless dated
  evidence exists).
- **M2 — demonstrated archived observation/alias:** existing read-only
  meta-refresh evidence or dated directory/profile/link evidence only where
  independently evidenced and time-bounded; no following or automatic
  application. Authored meta-refresh without date remains observation-only.
- **M3 — byte-identical shared payload candidate:** payload digest equality at a
  different URL/host; always `inferred-payload-substitution`, never confirmed
  identity or temporal validity; every distinct candidate retained.
- **M4 — contextual single candidate:** unique same-host basename, case, path or
  documented platform convention with explicit negative rejection when multiple
  candidates or payload conflicts exist; always
  `inferred-contextual-substitution`.
- **M5 — combined evidence report:** presents M1–M4 tiers side by side for
  review; never promotes a lower tier because a higher tier is absent.

Mandatory abstentions/negative rules apply to all methods: malformed/unsupported
targets stay unresolved; multiple incompatible candidates stay ambiguous;
conflicting payloads at one URL stay conflicts; numbered `ww#` hosts are not
invented; archive-generated/error-like payloads are flagged separately; no
chain of inferred aliases; no recursive transitive mapping.

### 5.1 Candidate caps, overflow and deterministic truncation

The five-candidate-per-method/target limit is a **row-retention cap only**, not
an evidence limit. Before/during retention, each method/target pair tracks the
full proposal stream counts (`total_proposals`, distinct identities, distinct
payload digests, same-URL conflict flag, overflow/truncated flags). Candidate
proposals are sorted by a deterministic key (URL bytes, payload digest,
synthetic/real provenance locator) independent of any score. If more than five
candidate identities exist:

- retain the deterministic first five rows for audit, preserve the full counts
  and conflict/overflow flags, and explicitly report `overflow=true`,
  `truncated=true`, total discovered identities/payloads and dropped-row count;
- classify that method/target pair as `ambiguous-truncated`, never
  `confirmed-url-capture`, `confirmed-dated-alias` or inferred success;
- a conflict or overflow remains conflict even if retained rows alone would
  appear unique; apparent uniqueness is permitted only when total distinct
  candidate identities is exactly one, total conflicting payloads is zero and no
  overflow/truncation occurred.

The **global 2,000-row retention limit** is applied deterministically in frozen
target order, then fixed method order, then candidate sort key. When adding the
next row would exceed 2,000, no row is written: the trial stops fail-closed with
`result=TRUNCATED`, records the deterministic cutoff marker
`(target ordinal, method, candidate sort key)`, counts of evaluated/remaining
pairs and retained/overflowed rows, and marks all incomplete pairs not evaluated.
No pair affected by the global cutoff may be classified confirmed or inferred.
The partial ledger and diagnostic receipt are preserved; reruns with identical
inputs/limits produce the identical cutoff and ledger. Truncation never rescues
or promotes ambiguity into recovery.

## 6. Metrics, ground truth and acceptance criteria

For each method, report counts and denominators for:

- sampled unique targets, referencing occurrences and distinct source pages;
- `confirmed-url-capture`, `confirmed-dated-alias`,
  `inferred-payload-substitution`, `inferred-contextual-substitution`,
  `ambiguous` and `unresolved` targets/candidates;
- temporal states (`dated-compatible`, `dated-conflicting`, `undated-unknown`,
  `mtime-only-not-capture`); **confirmed URL availability** and **confirmed
  temporally compatible recovery** are separate counts;
- adjudicated ground truth: TP, FP, ambiguous/unresolved truth, unknown; candidate
  precision = `TP / (TP + FP)` with Wilson 95% confidence interval and explicit
  adjudication coverage; false-discovery proportion; negative-control FPR =
  `FP / negative_controls`; policy-tier violation count (any inferred/ambiguous
  reported confirmed or any temporal claim without independent date evidence);
- protected payload/format evidence: payload-size buckets, roles, unique payload
  count and bytes; no hash/target disclosure publicly;
- page-impact measures (simulated from manifest only, no page rewriting): the
  denominator for each affected page's completeness is **all originally missing
  reference occurrences on that page**, including unsampled references. Sampled
  missing-reference coverage is reported separately and sampled-out references
  are never counted as recovered. Report per-page original missing count,
  sampled count/fraction, confirmed-URL-availability count and fraction,
  confirmed-temporally-compatible count and fraction (separately), inferred
  candidates, ambiguous/unresolved counts and conflict-risk pages. A page is
  `confirmed-url-complete` or `temporally-compatible-complete` only when every
  original missing reference on that page has the respective status; partial
  reference-count coverage is never complete. Unique-resource impact and
  occurrence/page-weighted impact are reported separately. Reference-count
  coverage is not visual fidelity, rendering correctness or a claim that the
  page will look or behave historically correctly;
- cost and reproducibility: wall time, peak RSS, payload bytes read, private
  sidecar size/record count, deterministic aggregate and private-ledger equality
  on repeated run.

**Acceptance criteria**

1. **Safety and integrity:** zero writes to workspace/research trees/originals;
   `verify-workspace` PASS before and after; no symlink following, no network,
   no extraction, no script execution; public report sanitisation PASS.
2. **Synthetic/negative controls:** 100% of labelled cases match expected
   tier/temporal/unresolved outcome; zero false confirmed recoveries on negative
   controls; byte-only matches never confirmed; conflicts/ambiguity retained;
   candidate overflow/truncation explicit and never classified confirmed/inferred;
   global row-limit cutoff deterministic and reported; two runs byte-identical on
   aggregate output and ledger.
3. **Pilot validity:** deterministic sample frame and frozen labels; candidate
   view contains no withheld truth or label leakage; methods frozen before
   adjudication/scoring; all retained proposed candidates adjudicated or
   explicitly reported as unadjudicated and excluded from TP/FP; zero policy-tier
   violations; budgets enforced with safe termination and preserved diagnostic
   receipts; page denominators use all originally missing page references and
   report sampled coverage separately.
4. **Reporting completeness:** all target/resource/page/cost metrics above with
   denominators and stratified-sample caveat; confirmed URL availability separated
   from temporally compatible recovery; no claim of visual fidelity, production
   recovery rate or full-collection recall; concrete private evidence ledger and
   public aggregate report delivered.
5. **Go/no-go:** a low recovery yield is a valid outcome. No method with any
   confirmed-tier policy violation or negative-control false positive may be
   proposed for integration. Any read-only visibility improvement, broader
   processing or production use requires separate review.

## 7. Resource budget and safety envelope

Unless separately approved, this study stays within one existing retained
workspace plus synthetic fixtures and private bounded scratch:

| Phase | Scope cap | Wall/CPU budget | Memory/disk cap |
| --- | --- | --- | --- |
| Phase 0 baseline/sampling | Existing workspace metadata; 200-target sampling frame | ≤15 min wall total | ≤2 GiB peak RSS; ≤32 MiB private metadata output |
| Phase 1 synthetic | ≥100 labelled cases / ≥16 families; no real data | ≤2 min per suite run | ≤64 MiB fixture/scratch; peak RSS <256 MiB |
| Phase 2 real pilot | ≤200 targets; ≤5 candidate identities per target per method; ≤2,000 candidate rows retained; payload object rehash cap | ≤20 min wall; fail closed on budget | ≤2 GiB peak RSS; ≤64 MiB payload bytes read; ≤256 MiB private scratch; ≤20 MiB private ledger; no archive extraction |

Additional controls: deterministic ordering/seeded selection; no shelling out to
untrusted tools; no external downloads; no writes to `/srv/geocities/sources/research`
or completed workspaces; all private outputs mode `0600` outside Git; public
report generated by allow-listed aggregate schema only; terminate on budget,
integrity or disclosure-check failure.

### 7.1 Practical enforcement of resource limits

- **Host-capacity preflight:** before a real-data run, check read-only available
  memory and free space on the Samsung workspace; require at least the full
  2 GiB process allowance plus a 2 GiB host reserve, and at least 1 GiB free
  scratch/ledger headroom above the scratch cap. Abort without starting if
  capacity is lower. Run one bounded process at a time at low CPU/I/O priority
  where non-privileged; do not change systemd, cgroups, networking or Mainframe,
  and do not contend with or restart unrelated workloads.
- **Wall time:** a monotonic deadline is checked at every target, method,
  candidate row, payload chunk and write checkpoint. The bounded run uses a
  single-process runner and a parent/pilot watchdog; on expiry it stops reading,
  writes the diagnostic receipt, preserves partial ledger and exits nonzero.
- **Aggregate memory:** the single analysis process is launched with an explicit
  address-space/data limit and sampled aggregate RSS (process tree if any) at
  least once per second; exceeding 2 GiB stops the run and records peak RSS and
  the triggering limit. The runner refuses to start if the host-capacity
  preflight fails.
- **Payload-read budget:** candidate-analysis payload reads are metered through
  one guarded reader charging every binary byte (1 MiB chunks) against the
  64 MiB cap; exceeding the cap before/at a read stops the run. Mandatory
  full-workspace integrity verification (`verify-workspace`) is a **separate**
  category: its complete read pass has its own pre/post accounting and is not
  charged to the 64 MiB candidate-analysis payload budget, while still being
  included in overall wall/RSS observations and reported explicitly.
- **Scratch/ledger budget:** an exclusive private run directory on Samsung is
  checked for free space before launch; every scratch/ledger write is charged
  against the 256 MiB scratch and 20 MiB ledger caps before writing. Writes stop
  at the cap without overwriting previous receipts.
- **Failure receipt:** before exit, reserve a small separate receipt allowance
  outside the scratch cap and write an atomic `0600` diagnostic receipt (phase,
  reason, observed/limit, cutoff marker if any, elapsed, peak RSS, category
  payload reads, scratch bytes, completed count and partial-ledger pin) with
  nonzero exit status; existing receipts are never overwritten. On budget failure
  no incomplete pair is promoted to confirmed or inferred recovery; receipts and
  partial state remain available for independent review.
- **Phase 1 exercise:** the synthetic trial implements and tests host-capacity
  preflight with injected/real read-only capacity providers, guarded reader and
  guarded scratch writer, exclusive atomic failure receipts, and an external
  process-group watchdog with actual timeout kill, sampled child-tree RSS
  memory-limit kill and SIGINT interruption while using disposable synthetic
  inputs only.

## 8. Deliverables and review gates

1. **Before implementation:** independent review of this plan, sampling strata,
   budget and ground-truth protocol.
2. **Phase 1:** deterministic synthetic regression tests added to the repository;
   no private data; aggregate-only fixtures and negative controls.
3. **Phase 2:** private evidence ledger and public sanitised aggregate report
   (counts, precision/FP intervals, temporal separation, resource/page impact,
   costs, limitations); update research register/status with actual results and
   retain no private data in Git.
4. **Proposed tangible browsing improvement after review:** read-only
   evidence-graded candidate presentation or triage for unresolved references
   (clearly separating confirmed URL availability, inferred substitutions,
   ambiguous/unresolved and temporal uncertainty), with original references
   retained and no automatic content substitution. This requires separate
   implementation approval.

## 9. Key risks and limitations

- Test-bed counts are from a bounded non-probability subset; no extrapolation to
  the full ArchiveTeam collection is authorised.
- Raw TAR payloads generally lack capture dates and HTTP headers; exact URL
  availability is not temporal coherence.
- Content hashes identify bytes, not URL identity, site ownership or authorial
  intent.
- Meta-refresh and hyperlinks are authored observations, not proven applied
  redirects or time-valid identity mappings.
- Independent real-target truth is inherently incomplete; unresolved and
  unknown cases remain explicit rather than scored as failures or successes.
- Shared-resource false positives could show a wrong image/style if ever
  presented as confirmed; therefore inferred candidates remain non-substituting
  research evidence until separately reviewed.

## 10. Phase 1 synthetic implementation and hardening checkpoint

Implementation is in `tests/recovery_study_trial.py` and
`tests/test_recovery_study_trial.py` only; no real historical data or production
code was accessed or changed. It provides:

- 126 deterministic synthetic labelled cases across 21 scenario families
  (construction-time ground truth 126; explicit negative controls 102),
  including compatible alias observation dates with unknown or incompatible
  destination capture dates and dated link/directory/profile observations
  lacking identity evidence;
- explicit fingerprinted `TemporalPolicy` (`explicit-bounded-temporal-v2`,
  one-day alias-observation and destination-capture windows with rationale);
  identity evidence required before a dated alias can confirm; destination
  capture dates independently assessed;
- ground-truth projection audit: withheld capture identity/URL/digest removed
  from duplicate records, aliases (evidence and identity locators), baseline
  captures, payload hints and all URL/basename/payload/alias secondary indexes;
  payload hints require independently established provenance;
- content-bound method fingerprint covering method/helper source, method and
  schema versions, baseline adapter version, temporal policy/fingerprint,
  method ordering, candidate retention/global limits and config;
- M0 tested adapter to existing project baseline
  (`geocities_rebuild.international_pilot.reference_candidates` and
  `choose_reference`), not an artificial all-unresolved placeholder; aggregate
  metadata identifies the adapter and marks `synthetic_placeholder=false`;
- evidence-graded methods M1–M4, deterministic five-identity-per-pair retention
  with full overflow counts, deterministic global marker/`TRUNCATED` fail-closed
  cutoff, aggregate-only disclosure checks and page-watermark metrics using all
  original missing references per page with separate sampled coverage and
  temporal compatibility;
- bounded `ResourceGuard` plus actual host-capacity preflight, guarded payload
  reader and scratch writer, exclusive atomic `0600` failure receipts and an
  external process-group watchdog exercised on disposable synthetic inputs for
  timeout, sampled memory-limit and SIGINT interruption.

Local synthetic regression command and measurements:

```text
PYTHONPATH=tests python3 -B -m unittest -v test_recovery_study_trial
Ran 12 tests in 1.953 s — OK
```

`/usr/bin/time -v` on that command reported elapsed `2.13 s`, user `0.59 s`,
system `0.17 s`, maximum RSS `67,376 KiB`, exit 0. The in-process 126-case
aggregate run evaluated 630 method/target pairs, retained 126 candidate rows,
matched 126/126 labelled expectations, had 0 false confirmed negative controls,
0 policy violations, 0 payload bytes read and 0 scratch bytes; in-process wall
was `0.040644 s` and sampled peak RSS `27,244 KiB` (current-process RSS sample,
not a bound on unrelated tests). Method fingerprint
`89eb7a8ef83b14bb8e802139ae32e1aac2e102eeb4a3f89026a464d513815b83`; temporal
policy fingerprint
`d3ed7be65de9a52a86a35e3d9f7a34ce29b52751a954851044dafdf0e3b288d7`.

Remaining limitations before Phase 0/2: no real-data candidate evaluation or
independent adjudication has started; retained real workspace paths and
integrity pins have not yet been measured for this study; resource enforcement
is exercised with synthetic in-process/disposable-subprocess inputs, not yet
against a real-data run; the external watchdog samples process-tree RSS and
signals a new session rather than enforcing a kernel cgroup/RLIMIT boundary;
ground-truth labels are synthetic only; no production CLI, presentation
integration or UI change exists. These are deliberate Phase 1 limits pending
independent review of this amended plan and implementation.
