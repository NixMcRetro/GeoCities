# 🔍 GEO59 - Offline External Evidence Safety Census and Validation-Sample Pre-Registration

**Status:** complete offline research package, prepared for independent review and public-safe publication (2nd January 2027). No retrieval was executed or approved. **GEO59.1 retrieval remains a separate, unapproved future gate.** Aggregate findings only; private URLs, payloads, digests, locators, validation seeds, request manifests, detailed provenance and evidence excerpts remain outside Git.

## Baseline, Scope and Integrity

- The starting public repository head was verified at `c402a5f4f778d78b0d304ae8ea040edae98ff4de`; the existing untracked GEO58 draft documents were preserved unchanged. This milestone adds only one research-only public module with synthetic tests and public-safe documentation.
- Prior GEO58.0, GEO58.0.1, GEO58.1, GEO58.2 and GEO58.3 private integrity manifests were rechecked and all listed files matched. The retained Arquivo.pt `Geocities.cdxj` index remained read-only mode `0400`, **6,261,558,739 bytes**, SHA-256 `5e5f302cc5e873bbddc82b8a24c1ea379e766d3026f31ee9ee99b50554407dc2`.
- All work was offline. No private-target HTTP, HTTPS, CDX, WARC, replay or external-research request was made; no package was installed; no original source archive, frozen R10/R3 input, validation seed, reconstruction policy or host configuration was modified; no NAS, Mainframe or infrastructure action occurred; no archived script was executed.
- No retrieval or endpoint preflight for GEO59.1 was performed. Its approval packet is prepared only.

## Method and Prior-Art Reuse

A private assessment reviewed existing project utilities and maintained upstream indexing, WARC and replay projects before implementation. The existing GEO55 `offline_lookup.py` utility was reused unchanged for the baseline regression. Targeted lookup tools do not expose whole-index digest, locator, conflict and revisit denominators, and installing upstream index/WARC/replay tooling was unnecessary and outside the offline scope. The whole-index census therefore uses Python standard-library streaming into a disk-backed SQLite working database with a 128 MiB cache, explicit 32 GiB temporary-storage cap, deterministic aggregate extraction and post-run temporary deletion. No full record-level copy is retained.

## GEO55 Baseline Regression

The unchanged GEO55 lookup was run into a fresh private output directory against the authenticated read-only index using the frozen 200-target sample and read-only labels. The reproduced evidence JSONL and conflicts JSON were byte-identical to the authoritative GEO55 files; every deterministic count matched the authoritative summary:

| Metric | Reproduced value |
| --- | ---: |
| Any index-hit targets | 39 / 200 |
| Exact-URL hit targets / records | 37 / 60 |
| Variant hit targets / records | 17 / 50 |
| Overlap (exact and variant) | 15 |
| Variant-only targets | 2 |
| No-hit targets | 161 |
| Evidence rows / unique source records | 110 / 98 |
| Unique matched URLs | 69 |
| Unique archive digest identifiers | 60 |
| Unique WARC filenames | 43 |
| Unique capture locators | 98 |
| Digest-conflict groups / targets / URLs | 23 / 14 / 19 |

Only runtime timing fields differed in the derived summary. **Baseline regression: PASS.**

## Context-Bound Safety Comparator and Offline Recheck

The GEO58.2 global substring mask was reproduced on a synthetic authored-anchor example and again returned a false near-duplicate outcome. That global mask remains unsuitable for generic reuse.

A new research-only public module, `geocities_rebuild/geo59_safety.py`, implements an explicit-rule, context-bound comparator with synthetic tests in `tests/test_geo59_safety.py`. Public code and tests embed only synthetic `example.invalid` rules; the observed historical footer template is retained privately outside Git. The comparator:

- authenticates raw SHA-256 and Base32 SHA-1 archive-digest identity before comparison;
- requires an explicit immutable rule, a single terminal footer marker, an exact terminal template match, expected token-shape occurrence counts and safe comment/raw-text/unclosed-tag context;
- preserves raw bytes, field values and spans, and never executes, renders or fetches content;
- returns `byte_identical`, `verified_scoped_token_only_equal`, `meaningful_difference`, `ambiguous` or `refused`, and makes no historical-time, origin-server authenticity, rendered-equivalence or preferred-version claim.

Synthetic validation covers byte identity, scoped footer-token-only equality, unmasked site identifiers, authored hyperlink/query/script/style/text/metadata token-shaped occurrences, multiple footers, moved/truncated/malformed templates, footer markers inside script, unclosed comment or unclosed tag/attribute, unexpected extra occurrences, identity mismatch, raw C1-byte sensitivity, original-byte preservation and explicit rule validation. **17/17 tests passed.**

An offline token-context census scanned **39** already-preserved external HTML payloads (32 GEO58.1 payloads and 7 GEO56.1 HTML payloads; all payload identities reverified and inputs unchanged; zero network events):

| Context or pair result | Count |
| --- | ---: |
| Recognised single terminal footer context | 38 / 39 |
| Ambiguous multiple-footer context | 1 / 39 |
| Absent or refused context | 0 / 39 |
| GEO58.1 pair outcome: `verified_scoped_token_only_equal` | 23 / 24 |
| GEO58.1 pair outcome: `meaningful_difference` | 1 / 24 |

The ambiguous GEO56.1 payload was refused rather than equated. All 38 recognised contexts had four numeric token fields, matching `us` and `t` values and the same observed 628-byte suffix length; these are dataset observations, not universal rules. The 23/24 pair result remains bounded to the conflict-enriched 14-target GEO58.1 sample and is not an independent or population estimate.

## Remaining Variant-Only and Associated Evidence

Offline review of the unresolved variant layer found:

- **2 variant-only sample targets and 3 rows**, all `text/html`: one target has two casefold rows sharing one digest at two timestamps/locators, and one target has one fragment-strip row.
- **2 associated non-exact conflict digests across 4 unique records**: two revisits and two non-revisit HTML directory-index originals for one casefold variant. They are outside the 32 exact-layer digest manifest and were linked only by digest, same-WARC and adjacency inference.
- All remaining relationships stay unresolved and candidate-only. The six required layers remain separate: recorded URL identity, standards-compliant resolution, demonstrated historical aliases, byte-identical content, probable intended resources and ambiguity. No historical alias, byte identity, anchor equivalence or payload retrieval is claimed.
- False-match risks include path case, fragments, host spelling, encoding, query handling, redirects, historical aliases and conversion-timestamp interpretation. Any future resolution evidence requires separate approval; none was executed here.

## Complete-Index Metadata Census

The authenticated index was streamed once per full run and verified in-buffer against expected byte count and SHA-256. Two independent full runs were performed; the deterministic summary JSON was byte-identical between runs, and the detail distributions matched (only runtime timing fields differed). The temporary database (about 13.2 GiB peak, within the 32 GiB cap) was removed after each run.

### Parseability and Source Denominators

| Check or population | Value |
| --- | ---: |
| Physical lines | 18,338,146 |
| Parseable standard-schema CDXJ records | 18,338,146 |
| Blank or malformed lines | 0 |
| Missing final newline | No |
| Valid 32-character Base32 archive digest shape | 18,338,146 |
| Valid 14-digit timestamp format and calendar value | 18,338,146 |
| Unique SURT index keys | 16,764,629 |
| Unique original URLs | 17,336,608 |
| Unique URL and timestamp combinations | 18,314,059 |
| Unique archive digest identifiers | 14,816,505 |
| Unique WARC filenames | 4,045 |
| Unique filename/offset/length locators | 18,338,146 |

These are distinct populations. A unique archive digest identifier is index metadata, not a verified payload body or unique historical resource. Every row reported the `Geocities` collection; no row contained a status field; all schemes were `http`. Recorded years are 2009 (14,550,749 records) and 2010 (3,787,397 records), with valid formatted timestamp bounds from 24th April 2009 to 20th October 2010. Index timestamps remain archive/conversion metadata and do not establish historical capture truth.

### MIME Groups and Relationship Structure

| MIME group | Records |
| --- | ---: |
| HTML (`text/html` plus `application/xhtml+xml`) | 5,773,776 |
| Image | 11,503,261 |
| Audio | 401,966 |
| Revisit (`warc/revisit`) | 317,220 |
| Application | 178,065 |
| Other text | 152,835 |
| Message | 5,428 |
| Video | 5,400 |
| Other | 195 |

Relationship summary:

- **Archive-digest repetition:** 1,999,937 digest identifiers occur on more than one record, covering 5,517,578 records; 1,567,287 digest identifiers occur at more than one original URL, covering 4,321,748 records. One digest occurs on up to 3,099 records and at up to 2,735 distinct original URLs.
- **Original-URL conflict:** 233,655 exact original-URL groups contain multiple distinct digests, covering 468,333 records; up to 4 distinct digests occur for one original URL. A further 766,667 exact original-URL groups have a single digest repeated across multiple records, covering 1,533,527 records.
- **SURT candidate keys:** 543,550 keys contain multiple original URLs, 393,063 contain multiple digests, and 192,941 contain both; one SURT key can hold up to 9 original URLs and 15 distinct digests. SURT keys lower-case and drop scheme, so these are metadata candidate relationships, never historical aliases or verified URL identity.
- **Revisit records:** 317,220 `warc/revisit` records cover 309,879 unique digests; all 317,220 have a matching non-revisit digest identifier in the index. Digest equality and adjacency support only an inferred revisit dependency; WARC reference headers remain uninspected and exact-root replay remains unverified.
- **Candidate host/path and URL-risk metadata:** main `www.geocities.com` records 16,973,623; regional or language subdomains 1,360,608; service hosts 2,941; Yahoo service hosts 273; other hosts 701. Candidate URL flags include 9,751,074 upper-case paths, 358,911 directory-index filenames, 317,220 trailing slashes, 40,279 percent-encoded URLs and 107 backslashes; query, fragment, space/control, empty-path and parse-error counts were zero. Shared path-prefix candidates include `/images/` 257, `/pictures/` 545 and `/clipart/` 2,911 records. These categories are metadata groupings only, not alias or resource-identity findings.

## Validation-Sample Pre-Registration and Proposed GEO59.1 Gate

A private pre-registered validation protocol, pinned private seed and deterministic selection manifest were fixed before observing any validation payloads or adjudication outcomes. No validation payload was retrieved and the manifest does not authorise retrieval. The sampling frame is metadata-only and cannot guarantee payload availability, content type or footer presence.

### Frame, Exclusions and Fixed Selection

The selector streamed the authenticated index once (18,338,146 parseable lines, zero malformed, SURT order monotonic, source SHA-256 matched), grouped exact original-URL clusters and excluded overlap with frozen/studied evidence. It examined **17,335,439** clusters after skipping **804** clusters larger than two records and **365** overlapping frozen/studied URLs; **683,829** examined clusters were unclassified. The examined plus skipped counts equal the census's **17,336,608** unique original URLs. Exclusions covered **740** URL spellings (200 frozen target URLs and studied/variant URLs) and all **60** known archive digest identifiers from prior evidence.

| Stratum | Frame clusters | Quota | Selected clusters | Selected records |
| --- | ---: | ---: | ---: | ---: |
| S1 single HTML, 2009 | 2,181,475 | 4 | 4 | 4 |
| S2 single HTML, 2010 | 661,287 | 4 | 4 | 4 |
| S3 repeated same-digest HTML pair | 77,847 | 6 | 6 | 12 |
| S4 conflicting-digest HTML pair | 215,467 | 6 | 6 | 12 |
| S5 revisit cluster | 292,647 | 4 | 4 | 4 |
| S6 variant-risk HTML single | 2,344,149 | 4 | 4 | 4 |
| S7 non-HTML single | 10,878,738 | 4 | 4 | 4 |
| **Total** | **16,651,610** | **32** | **32** | **44** |

All quotas were met with zero shortfalls. The **32** selected unique URLs and **44** selected records cover **38** distinct digest identifiers; **12** independent primary pair clusters come from S3 and S4. S5 selected **4** revisit records, all with one resolved linked non-revisit original each (4 linked originals; 0 without a linked original); no revisit record is a direct request target in the proposed gate. Selection preserved fixed stratum order and avoided repeated selected URLs or cross-cluster digest identifiers. Quotas, frame counts and exclusions are fixed; no resampling or backfilling is permitted after validation results.

### Proposed GEO59.1 Retrieval Gate

The private approval packet records the exact request manifest and its pins. Its public-safe envelope is:

- **Proposed requests:** **44** sequential HTTPS GET requests for the originally intended Arquivo.pt original-payload replay endpoint form, consisting of **40** selected primary records and **4** linked non-revisit originals for S5. Unique disclosed URLs are **32**; unique disclosed timestamps are **34**; URL/timestamp combinations are **44**. No network request, endpoint preflight or external disclosure occurred.
- **Proposed limits:** one attempt per request; retry limit 0; redirects never followed; at least 1 second between requests; 30 second socket timeout; 60 second request deadline; 900 second overall wall deadline; 4 MiB raw and 16 MiB decoded per-response ceilings; 8 MiB metadata cap; 184,549,376-byte aggregate raw cap; 192,937,984-byte total disk cap; 0-byte scratch cap. Expected duration is roughly 60 to 198 seconds under normal conditions, with caps taking precedence.
- **Provider and terms:** Arquivo.pt `/noFrame/replay` cached official terms and limits were reviewed earlier; they describe research/educational use, no commercial use, restrictions on modification, redistribution or forwarding, citation when reproducing content, and a documented 500 requests per 60 seconds per IP limit. Terms and limits must be re-verified using public documentation before any future execution. Exact host and path restrictions apply; no alternate endpoint, live-web fallback or embedded-resource request is allowed.
- **Privacy exposure:** requests expose the selected historical URL spellings and capture timestamps in the request path; they do not carry validation labels, comparator predictions, cluster identifiers, sample identifiers, evidence packets or bulk lists. Exact identities and the manifest hash remain private outside Git.
- **Predefined safety and utility gates:** any false-equivalence event, context false positive, identity-integrity violation or network-boundary violation is a hard safety failure. Missing or failed payloads are reported as attrition, never as successes or negative equivalence; refusals and ambiguous outcomes are reported separately and never counted as equivalence. Predefined utility evaluation uses exact denominators, Wilson 95% confidence intervals, minimum independent-class counts, minimum point-estimate thresholds, attrition limits and a refusal-rate redesign trigger fixed in the private protocol before outcomes. Blinded adjudication uses raw payload and index evidence without comparator predictions; labels are frozen before comparator outputs are joined.
- **Fail-closed handling:** exclusive new private output root; raw payload files read-only; metadata private; stop without retry on any mismatch, redirect, non-200 response, malformed or ambiguous encoding, size/cap issue or wall deadline; preserve failures and unattempted records; independent post-run verification; only approved aggregate results may be published. No payload may enter reconstructed sites, frozen R10/R3 data, Stage A/A2/M0-M4, holdout or scoring.
- **Approval decision:** explicit written owner approval is required for the exact private request manifest after independent review of GEO59 and the protocol. Any manifest change requires a new hash and new review. Until then, **GEO59.1 is unapproved and unexecuted**.

## Resource Measurements and Reproducibility

| Operation | Measured result |
| --- | --- |
| Index authentication | 6,261,558,739 bytes; SHA-256 matched; 4.88 s wall, 8,184 KiB peak RSS |
| GEO55 baseline regression | Exact evidence and conflicts bytes reproduced; deterministic counts matched |
| Safety synthetic tests | 17/17 passed |
| Safety census over 39 preserved payloads | 0.37 s internal (0.51 s wall); 32,540 KiB peak RSS; zero network events |
| Whole-index census run 1 | 866.85 s internal (14:27.25 wall); 2,218,484 KiB peak RSS; about 13.2 GiB temporary database; 98% CPU; exit 0 |
| Whole-index census run 2 | Independent full repeat; 1,080.77 s internal (18:01.15 wall, run alongside other local offline verification so not a clean standalone timing); 2,220,100 KiB peak RSS; summary JSON byte-identical; temporary database removed; exit 0 |
| Validation selection | 625.78 s wall (10:25.78); 27,640 KiB peak RSS; exit 0; zero shortfalls |
| Selection/request verification | 25.25 s wall; 22,480 KiB peak RSS; 221 checks passed; 48 source lines reverified; exit 0 |
| Proposed approval packet generation | 15.60 s wall; 22,196 KiB peak RSS; exit 0; no network request |
| Local non-scale unittest attempt | 484 tests: 462 passed, 2 failures, 4 errors, 16 skips; the six non-passing cases are pre-existing host-environment-sensitive tests (workspace path, non-root user, noexec temporary filesystem, executable-path assumptions), not GEO59 code; the 17 GEO59 tests passed |
| Hosted Ubuntu 26.04 compatibility | Run [53258842975](https://github.com/NixMcRetro/GeoCities/actions/runs/53258842975), run 272: all six jobs successful at exact code commit `ec51e471c07b3f77d1a2bfc77b9b615d3758a366` (non-scale, other, larger, expanded, dense and near-ceiling shards) |

The two census outputs preserve explicit source authentication, parseability, uniqueness, metadata, host/path risk and relationship denominators, with private detail separate from public aggregate prose. Both runs produced the same byte-identical summary JSON under the 32 GiB temporary-storage cap, then removed their temporary databases. No private payload text, URLs, digests, locators or seed values are published. Frozen study artefacts and holds are unchanged.

## Limitations, Holds and Next Step

- The census describes one merged Arquivo.pt index, not the whole historical GeoCities web, the Archive Team collection or independent sources. Index records, candidate relationships and digest identifiers are not verified payloads, historical truth, recovery success or population estimates.
- The safety rule is deliberately narrow, dataset-derived and research-only. Refusal and ambiguity remain safe precedence outcomes; none of this is a production normaliser, deduplicator, resolver policy or version-selection rule.
- **GEO59.1 is not approved and not executed.** Any bounded validation retrieval requires explicit owner approval of the exact private request manifest and protocol, including privacy exposure, endpoints, terms, caps, failure handling and independent blinded adjudication. Without that approval, no request may be issued.
- R10/R3 Phase 2 frozen inputs, truth labels, masked holdout and candidate methods remain unchanged. Stage A, Stage A2, M0 to M4, human truth finalisation, holdout evaluation, scoring and reconstruction integration remain **HOLD**. No reconstruction substitution, preferred version or production integration follows from GEO59.
