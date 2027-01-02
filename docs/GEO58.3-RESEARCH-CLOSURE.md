# 🔍 GEO58.3 - Consolidated External Recovery and Methodology Closure

**Status:** Final public-safe research closure, accepted on reported evidence (2nd January 2027). This report consolidates GEO58.0 to GEO58.2, reconciles GEO55, GEO56.1 and GEO58 aggregates, validates interpretation boundaries and proposes a reusable methodology and next milestone. Aggregate findings only; private payloads, URLs, hashes, excerpts and detailed provenance remain outside Git. No network retrieval, package installation, archive mutation, reconstruction integration, commit or push occurred during compilation.

## Baseline and Integrity

- Repository baseline was verified at the accepted public commit before this documentation checkpoint.
- Existing GEO58.0, GEO58.0.1, GEO58.1 and GEO58.2 integrity receipts verified before consolidation.
- Reconciliation was performed directly against the authoritative private receipts and payload/evidence files; all reconciliation checks passed.
- Original private artefacts, frozen study inputs, truth labels, holdout data and public historical records were read only and not modified.

## Consolidated GEO58 Research Sequence

| Milestone | Scope | Verified Outcome |
| --- | --- | --- |
| **GEO58.0** | Offline investigation of the 14 exact targets with index digest conflicts | 14 exact conflict groups; 32 exact CDXJ records (28 revisits, 4 non-revisit HTML), 32 digest identifiers; 16 URL/timestamp tuples with 12 collisions; associated slice 76 rows, 64 unique records, 34 unique digests. No payload retrieval. |
| **GEO58.0.1** | Terminology correction and offline collector preparation | Revisit relationships qualified as **inferred** from digest/same-WARC/adjacency evidence; 32 requests cover 32 exact-layer digests, not all 34 associated digests; directory-index verification does not prove exact-root replay; indexed timestamps are not version order. Collector synthetic validation 9/9. |
| **GEO58.1** | Bounded conflict payload recovery under exact owner approval | **32/32** requests returned HTTP 200 and verified raw original payloads across **14/14** conflict targets; **494,226** payload bytes; **657,904** bytes across 36 recovery files including metadata; 0 retries, redirects or failures. |
| **GEO58.2** | Offline comparison of the 32 recovered payloads | **24** within-target pairs: 0 byte-identical; **23** differed only in attributed analytics-footer token fields after exact masking; **1** had meaningful textual plus associated resource-reference, embedded-script, metadata/date and token differences. Synthetic validation 11/11; zero network events. |

All versions remain independently preserved. No merge, preferred-version choice, identity collapse or historical chronology was inferred.

## Preserved Evidence Distinctions

- **Archive digest identity:** Base32 SHA-1 payload digest recorded in CDXJ metadata.
- **Raw payload identity:** independent SHA-256 and raw bytes; all 32 GEO58.1 payloads are distinct.
- **Masked equivalence:** exact equality after a narrow, evidence-scoped mask of two attributed analytics-footer token fields in 23 pairs; not semantic or historical identity.
- **Meaningful authored-content differences:** text, links, scripts, metadata or date clues outside the mask; one pair had these alongside the footer token change.
- **Historical authenticity:** archive digest agreement confirms consistency with the published archived payload digest, not original-server truth.
- **Historical chronology:** indexed timestamps and analytics token integers do not establish version order.
- **Inferred revisit dependencies:** digest equality, same-WARC identity and record adjacency only; WARC revisit reference headers were not inspected.
- **Directory-index payloads versus exact-root replay:** 28 directory-index originals and 4 exact non-revisit HTML payloads were verified; exact-root replay behaviour remains unverified.

## Corrected Combined External Recovery Summary

| Phase | Verified Aggregate Result |
| --- | --- |
| Index acquisition | Arquivo.pt `Geocities.cdxj`: **6,261,558,739 bytes** stored read-only. One interrupted initial range attempt (560 s, 161,431,552-byte prefix reused) plus **91** segmented chunk requests, all first attempt with **0** chunk retries, 16 workers, 1,381.374 s segmented elapsed. **92** total HTTP range attempts; **1,941.374 s** total timed. |
| Offline lookup | Frozen **200** targets: **39** any index hit (**37** exact, **17** variant, **15** both, **2** variant-only), **161** no hit in this index. **110** rows, **98** unique source records, **69** matched URLs, **60** archive digests, **43** WARC filenames, **98** locators. **23** digest-conflict groups across **14** targets and **19** matched URLs: **14** exact-layer and **9** variant-layer groups; 20 groups with two digests, 3 with four; 6 same-digest non-conflict groups. |
| GEO56.1 recovery | **28/28** requests, **28** records across **23/23** exact non-conflict targets, **23** unique payloads and archive digests, 21 WARC filenames. **464,688** response bytes; **272,280** unique payload bytes; **192,408** duplicate-record bytes across 5 byte-identical two-record targets. 0 retries, redirects or failures. |
| GEO58.0 conflict analysis | **14** exact conflict targets; **32** exact records (**28** revisits, **4** non-revisit HTML); **32** exact digests; **30** unique revisits with inferred dependency (28 exact plus 2 variant-only); associated slice **76** rows, **64** unique records, **34** unique digests. |
| GEO58.1 recovery | **32/32** requests and verified records across **14/14** conflict targets; **32** unique payloads and archive digests; **494,226** payload bytes; 36 recovery files and **657,904** bytes including metadata; 0 retries, redirects or failures. |
| GEO58.2 comparison | **32** payloads, **14** targets, **24** pairs: **0** byte-identical, **23** attributed analytics-token-only near-duplicates, **1** meaningful difference; 13/14 targets all versions masked-equal. |
| **Combined payload recovery** | **60** approved requests and stored record bodies (**28 + 32**); **55** unique payloads (**23 + 32**, zero cross-batch SHA-256 overlap); **5** duplicate records (GEO56.1 only); **37** exact-hit sample targets covered (**23** non-conflict plus **14** conflict). **958,914** total payload bytes transferred/stored; **766,506** unique payload bytes; **192,408** duplicate-record bytes. Recovery evidence trees excluding scripts/reports: **67** files, **1,256,542 bytes**. |

### Coverage versus Recovery Success

**37 of 37 exact-hit targets** in the frozen sample now have verified payload evidence from Arquivo.pt. This is **coverage of the index-hit target set**, not a population-wide recovery rate, overall GeoCities completeness or adjudicated reconstruction success. The 200-target sample is stratified and heuristic rather than probability-based, and the 14 conflict targets were selected specifically because of digest conflicts.

Remaining unresolved external evidence is explicit:

- **2 variant-only sample targets** (3 rows, all `text/html`: one with 2 casefold rows and one with 1 fragment-strip row) were not retrieved and remain unresolved.
- **2 associated non-exact conflict digests** across **4 unique records** (2 revisits and 2 non-revisit HTML) remain outside the 32 exact-layer digest identifiers and were not retrieved.
- **161 targets** with no hit in this index remain unresolved; absence here is not global historical absence.
- **28 exact revisit records** were not direct request targets; their originals were retrieved at directory-index variant URLs, while exact-root replay remains unverified.
- Arquivo.pt collection independence from Archive Team, OoCities or other GeoCities preservation sources is not established; source-level independence remains a provenance limitation.

## Corrections to Earlier Informal Summaries

1. **GEO55 stage timing and memory:** authoritative receipt values are exact lookup **13.234 s**, explicit variant lookup **12.985 s**, casefold lookup **13.645 s**, overall lookup **39.98 s**, and max RSS **24,948 KiB**. Earlier prose quoting 13.225 s, 12.970 s, 13.365 s or a 24,692 KiB child-grep maximum should not be used.
2. **GEO58.1 elapsed time:** authoritative timing log gives **69.37 s** wall and collector summary **69.237285 s** internal. A derived verification field contained a malformed parser prefix and should not be cited; original evidence is unchanged.
3. **Digest-conflict wording:** the 23 GEO55 digest-conflict groups comprise 14 exact-layer and 9 variant-layer groups across 14 targets and 19 matched URLs; they are not 23 exact-layer groups.
4. **Revisit dependency wording:** use **inferred revisit dependency**, not verified resolution; WARC reference headers remain uninspected.
5. **Coverage wording:** the 32 GEO58.1 requests covered the 32 exact-layer digest identifiers, not all 34 associated conflict digests.
6. **Combined totals:** 60 requests/record bodies represent **55 unique payloads plus 5 duplicate records**, not 60 unique payloads; **37 targets** are covered, not 39 any-hit targets, because the 2 variant-only targets remain unretrieved.
7. **Comparison scope:** 23/24 is a bounded within-sample pair count, not an independent-target or population recovery estimate; 12 of the 24 pairs come from two four-version targets.

## Interpretation Boundaries and Methodological Limitations

### Attributed Analytics Footer and Numeric Fields

All 32 payloads contain one analytics-footer marker, one occurrence of each of two history-server analytics URL patterns, and a constant 628-byte footer suffix after the marker. Both patterns occur at constant offsets after the marker; the normalised footer template is identical across all 32 payloads. The footer contains analytics script markup, matching numeric token pairs in every payload, a target-stable site identifier and eight suffix-value forms across the 32 payloads.

This strongly supports attribution to a shared **server-generated GeoCities/Yahoo analytics or visit footer**, but not independent proof of the origin server, injector layer or timestamp semantics. A hosting proxy, crawler wrapper or upstream archive conversion before digest calculation remains possible; the numeric fields may be opaque tokens rather than capture times. Preferred terms are **attributed server-generated analytics footer** and **attributed history-server visit/analytics token fields**.

### Exact Mask Scope and False-Equivalence Risk

The GEO58.2 mask applies case-insensitive substring patterns globally to raw bytes and reference/attribute values; it does not require the footer marker, context, single occurrence or element type. This is a **global substring masking safety defect** for reuse outside the verified footer context: a synthetic authored-link test where an authored reference differs only in masked token values is misclassified as token-only near-duplicate. Within the current 32 payloads the risk is bounded by verified single occurrences in the identical footer template, but the generic mask must not be reused without context-bound predicates, expected-count checks and fail-closed handling. Masked equality is not proof of historical, semantic or rendered identity.

### Encoding Uncertainty

Ten payloads declared `windows-1252`; four declared `iso-8859-1` (browser-mapped to `cp1252`); six were undeclared valid UTF-8; twelve required heuristic `cp1252` decoding. Fourteen payloads contain non-ASCII bytes and no payload needed a replacement character. Two payloads in one target contain one C1 byte each whose interpretation differs between `cp1252` and Latin-1; byte-level masked equality is unaffected, but punctuation semantics there remain uncertain. Encoding declarations are historical metadata and do not independently prove original authoring encoding.

### Inert HTML Parsing

The parser is a tolerant tokenizer, not a browser renderer or HTML5 DOM implementation. It does not model CSS layout, visibility, script execution, frames, embedded resources, DOM mutation, form state or browser tree repair. Feature differences are recorded as inert evidence; rendered appearance, navigation and behaviour were not evaluated.

### No Extrapolation from 23/24

The 14 conflict targets are conflict-enriched and non-random; all 32 payloads are `text/html` from one merged Arquivo.pt CDXJ collection with the same footer template. The 24 pairs are not independent because two four-version targets contribute 12 pairs. The generic mask can hide authored references in other contexts. The result supports only the bounded statement that, within this 14-target, 32-payload conflict sample, 23 pairs differed only in attributed analytics-footer token fields and one had additional meaningful differences. No population rate is claimed.

## Remaining Provenance Discrepancies

Public `warcit` documentation and source explain how directory-index records generate adjacent root-directory revisits, and the Arquivo.pt GeoCities paper describes folder-derived timestamps and removing revisits at merge because they would otherwise carry conversion timestamps. However, the observed merged dataset retains revisit records, all 28 exact revisits share one indexed timestamp, and 16 reference later indexed timestamps while 12 reference earlier ones. No inspected public source identifies the exact processing version, merge script or configuration. The discrepancy remains open; revisit header bytes remain uninspected and inferred dependencies are used throughout. Original-server authenticity, historical chronology, directory-index URL equivalence and exact-root replay behaviour remain unverified.

## Reusable Conflict-Handling Methodology Proposal

A six-layer research proposal is recommended without duplicating existing project utilities or integrating into production reconstruction:

| Layer | Responsibility | Reused Existing Capability |
| --- | --- | --- |
| 1. Immutable archival preservation | Preserve source bytes, duplicates, locators, headers and failures before interpretation | Source manifest verification, content-addressed payload/occurrence model, workspace verification, ledger/checkpoint receipt patterns |
| 2. Evidence-scoped comparison | Record decoder, parser, normalisation, exact mask version/context and raw/masked hashes; fail closed | Existing project text decoder, date-claim parser, inert HTML parser, reference/missing audits and stored-payload access |
| 3. Version relationship classification | Separate byte identity, digest identity, masked equivalence, formatting/encoding, meaningful text/reference/script/metadata differences, substantial difference and unresolved | Conflict-retention reconciliation patterns, explicit candidate/evidence status and read-only historical rule registry |
| 4. Uncertainty and provenance tracking | Track direct, inferred, unverified and ambiguous evidence with reversible rule versions | Pinned manifest/receipt conventions, canonical report pins, verification ledger patterns and existing review statuses |
| 5. Human review prioritisation | Prioritise unresolved variant-only, exact-root, mask-context, encoding, parser and material-difference cases without leakage | Pinned whole-group review pattern and private reviewer-packet separation; frozen R10/R3 truth and holdout stay untouched |
| 6. Future reconstruction policy | Subject to separate approval; no production or frozen Phase 2 integration now | Read-only historical views, candidate/evidence separation and selective access surfaces for later evaluation only |

Context-bound mask rules, negative authored-reference controls and provenance reversibility are prerequisites for any reuse beyond the current dataset. The GEO58.2 comparison script remains a private research prototype.

## Future Options and Recommended Next Milestone

| Option | Benefit | Uncertainty | Cost and Privacy | Prerequisites |
| --- | --- | --- | --- | --- |
| Broader offline analysis of existing external index | High structural coverage mapping; no new disclosure | Index-only, no payload inference | Low to moderate offline cost; no network | Offline scope approval; retained read-only index |
| Validation of token classification on separately designed sample | Highest direct test of generalisation and mask false-equivalence risk | New sample may differ by host, period, template or authored references | Small computation cost; new URL/timestamp disclosure to Arquivo.pt requires approval | Independent pre-registered sample; context-bound mask; exact approval |
| Remaining variant-only investigation | Closes specific unresolved gaps (2 sample targets; 2 associated digests) | Small non-representative set | Low offline cost; tiny retrieval only if later approved | Offline evidence review first; separate manifest/approval |
| Future integration into reconstruction research | Long-term potential for private browsing/version uncertainty | High policy, temporal and audit uncertainty | Moderate to high; internal private evidence | Separate design, tests and approval; frozen methods untouched |
| Human truth-review workload reduction | Potential Stage A readiness improvement | Must preserve reviewer independence and holdout validity | Moderate private review effort; no external disclosure | Separate protocol and approval; frozen labels/scores untouched |

**Recommended next milestone: GEO59 - Offline External Evidence Safety Census and Validation-Sample Pre-Registration.** This bounded offline milestone would extend read-only analysis of the existing index, perform an offline token-context safety census over existing private and local evidence, review remaining variant-only index records, and pre-register a separately designed validation sample and later retrieval approval packet. It would execute no retrieval, no production integration and no frozen-study change. **GEO59.1 retrieval remains a separate, unapproved future gate**: any bounded validation retrieval would require its own pre-registered manifest, context-bound fail-closed comparison rule, privacy review and explicit owner approval before any network request.

## Closure and Holds

R10/R3 Phase 2 frozen inputs, truth labels, masked holdout and candidate methods remain unchanged. Stage A, A2, M0 to M4, human truth finalisation, holdout evaluation, scoring and reconstruction integration remain HOLD. No new network retrieval, package installation, infrastructure change, NAS access, Mainframe access, archive mutation, commit or push occurred. GEO59 is proposed only and GEO59.1 is unapproved; no action beyond this documentation closure is authorised.
