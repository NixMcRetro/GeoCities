# R10/R3 Phase 2 — independent target-truth preparation

2nd January 2027. **Status: frozen-input authentication, evidence packet,
masked-holdout preparation and private target-truth freeze are complete. M0–M4
have NOT been executed against the real sample. Stage A remains on hold pending
explicit approval and human/owner confirmation of the automated review
limitations below.** This document publishes privacy-safe aggregate results only.
Target URLs, identifiers, raw excerpts, payload digests, provenance records,
masking seeds, labels and private digests remain outside Git.

## 1. Frozen-input authentication

The frozen Phase 0 inputs were authenticated before evidence preparation by the
mandatory same-buffer hash/parse implementation:

- 200 unique targets, eight strata, 6,127 occurrences, largest target 4,925
  occurrences;
- frozen sample and registration digest pins matched;
- workspace manifest/summary pins and all three baseline audit-file pins matched;
- private sampler pin matched;
- frozen Phase 1 method/temporal fingerprints and study-plan commit verified by
  `frozen_configuration()`.

Authentication resources: 3.42 s wall, 1,183,456 KiB peak RSS, exit 0. No
M0–M4 or candidate method was invoked.

## 2. Evidence packet and independent reviewer workflow

The private reviewer packet outside Git contains:

- 200 target evidence packets (one per frozen sample target);
- 6,127 occurrence-provenance records with source-page/archive/member/role/reason
  metadata and explicit mtime-not-capture-time notes;
- a reviewer README/rubric and an unfilled labels template.

Each packet records occurrence counts/roles/reasons/provenance, target parsing
limitations, raw workspace capture metadata matching explicit independent evidence
criteria (exact URL, scheme-insensitive same host/path/query, same-host
path-case/directory-index, same-host basename case-fold), bounded raw source-page
context excerpts, authored meta-refresh observations (if any) and explicit
temporal/payload-evidence limitations. The packet contains **no M0–M4 code,
candidate outputs, methods, scores or rankings**. Raw archive member mtime is
labelled archive metadata, not capture time; authored meta-refresh is labelled
observation-only, not a dated alias. No capture dates, URL identity or payload
equality were invented.

### Reviewer workflow and independence limitation

- The candidate-generating session prepared evidence packets only; it did not
  assign final adjudication labels.
- A separate isolated evidence-only reviewer session consumed only the supplied
  packet/README/template, without candidate method code, candidate outputs,
  methods, scores or rankings. It assigned one allowed target label per target
  with confidence, rationale and unresolved notes.
- **Independence limitation:** this was a separate isolated automated review
  session, **not human independent adjudication**. The review attestation and
  limitations are retained privately. Owner/independent human confirmation of
  the frozen labels remains required before Stage A execution; the labels are
  frozen privately for Stage A preparation but are not represented as
  human-adjudicated truth.
- Recommended human workflow: inspect the same private evidence packet/packet
  hash, confirm or replace individual labels with rationale, then re-run the
  private freeze script to produce a new digest/receipt before Stage A approval.
  Do not merge candidate method outputs into truth labels.

### Evidence coverage (aggregate)

| Evidence coverage fact | Targets |
| --- | ---: |
| Frozen sample targets reviewed | 200 |
| Raw exact-URL captures | 0 |
| Scheme-insensitive same host/path/query captures | 0 |
| Same-host path-case/index candidates with conflicting payloads | 25 |
| Same-host basename candidates with one distinct payload | 6 |
| Same-host basename candidates with multiple distinct payloads | 7 |
| Targets with no raw-capture candidate evidence (includes unsupported refs) | 162 |
| Targets with unsupported/non-standard reference form | 25 |
| Targets with linked authored meta-refresh observation | 0 |
| Targets with at least one raw source-context excerpt | 196 |
| Raw capture records indexed | 77,519 |
| Authored meta-refresh observations indexed (workspace-wide) | 192 |

Of the 6 unique-payload same-host basename matches, 2 had multiple distinct
capture URLs with that payload and were conservatively labelled
`ambiguous/conflicting` by the reviewer; only 4 met the single-contextual-
candidate criterion. Evidence limitations: no independently dated
capture/alias evidence or payload-digest hints were available in the retained
workspace; exact URL availability is zero for this missing sample (as expected
for missing targets); absence of evidence is bounded to the retained workspace
and does not prove global historical absence. Source-context excerpts were
unavailable for 4/200 targets under bounded raw-text matching. No external
archive search, network fallback or archived-script execution occurred.

## 3. Masked holdout protocol preparation

A deterministic private masked-holdout truth set was prepared without executing
methods or altering the workspace:

- eligible unique-URL capture records: **70,389**;
- selected holdout truth records: **100** unique URLs, **100** unique payload
  digests and **100** unique source locators;
- withheld across **2** archives and **25** hosts (deterministic host-capped
  selection), total withheld payload bytes **1,987,108**;
- expected raw capture record count after disposable projection: **77,419**
  (from 77,519); workspace untouched;
- truth identity for each held-out record: `exact-url-evidence` with payload
  identity from captured bytes and temporal truth `undated-unknown` (archive
  mtime not capture date); masking seed and target truth stay private.

Projection protocol for later controlled evaluation: use a disposable read-only
candidate material projection with `excluded_locators` equal to the private
withheld locators; keep withheld URL/payload truth in a separate private store
never passed to the candidate process; never modify the retained workspace.
M0–M4 were not executed on the masked projection.

## 4. Target-truth label distribution and private freeze

Labels were frozen privately after the isolated evidence-only review. Only
aggregate distribution is published:

| Label | Targets | Confidence high / medium / low | Unresolved-note entries |
| --- | ---: | ---: | ---: |
| `exact-url-evidence` | 0 | 0 / 0 / 0 | 0 |
| `dated-alias-evidence` | 0 | 0 / 0 / 0 | 0 |
| `payload-only-different-url` | 0 | 0 / 0 / 0 | 0 |
| `contextual-only` | 4 | 0 / 3 / 1 | 4 |
| `ambiguous/conflicting` | 34 | 32 / 2 / 0 | 34 |
| `no-evidence` | 137 | 91 / 46 / 0 | 46 |
| `unknown` | 25 | 24 / 1 / 0 | 25 |
| **Total** | **200** | **147 / 52 / 1** | **109** |

Unresolved-note themes (aggregate): 34 ambiguous candidate URL/payload
resolution questions; 4 contextual-candidate identity questions; 25
unsupported/malformed-reference searchability questions; 46 `no-evidence`
entries note that aggregate same-basename captures on other hosts cannot be
assessed for relationship without URL/payload identity evidence. The remaining
91 entries have no unresolved note within the bounded packet. Private frozen
labels file, reviewer file, evidence packet and freeze receipt/digest are mode
`0600` outside Git; the target-label digest is withheld privately and is not
repeated in public documentation.

## 5. Resource measurements

| Step | Wall s | Peak RSS KiB | Exit | Notes |
| --- | ---: | ---: | ---: | --- |
| Mandatory frozen-input authentication | 3.42 | 1,183,456 | 0 | same-buffer hash/parse, no methods |
| Evidence packet + masked-holdout preparation | 7.89 | 920,532 | 0 | 200 packets, 6,127 provenance rows, 77,519 captures indexed |
| Redirect observation audit (private sidecar) | 35.29 | 925,780 | 0 | read-only; no methods |
| Private target-label freeze | 0.19 | 33,556 | 0 | validation + canonical private label file |
| Stage A read-only preflight | 3.43 | 1,183,204 | 0 | authenticated inputs + frozen digest; no methods |
| **Total** | **50.22** | **max 1,183,456** | **0** | sequential low-priority; no candidate generation |

Private evidence packet: 964,181 bytes target packets + 3,266,547 bytes
occurrence provenance; private masked-holdout file 110,427 bytes; private frozen
target labels 4,857 bytes; all mode `0600` outside Git. The redirect audit was
an existing read-only observation audit; it did not execute M0–M4. Stage A
read-only preflight explicitly executed zero candidate methods; its only effect
was writing a private preflight receipt.

## 6. Stage A readiness

- Stage A authenticated-input gate, staged candidate runner, two deterministic
  run comparison and final-receipt acceptance are ready. The candidate process
  receives only frozen input paths/digest pins and the private target-truth
  digest; it never receives target-label contents, candidate adjudication labels
  or the blinding key.
- Candidate-stage compute accounting includes outcome/ledger serialization
  (`artifact_serialization_included=true`); the final PASS stage receipt is
  written last and guarded. Incomplete artifacts without a valid final PASS
  receipt cannot be accepted; truncated, budget-exceeded, failed or mismatched
  runs create no accepted artifacts.
- Exact private Stage A instructions/config were generated and a read-only
  preflight confirmed input authentication, target-truth digest and output-path
  cleanliness with no candidate methods executed. Execution uses the existing
  external process-group watchdog (`run_with_watchdog`) with the existing
  computational limits: 1,200 s wall, 2 GiB peak RSS, 64 MiB payload reads,
  256 MiB scratch, 20 MiB private artifacts. Artifact serialization time is
  included in candidate compute accounting; adjudication time is excluded.
- **Readiness: prepared for explicit approval; Stage A has NOT been executed.**
  Remain on hold pending independent/owner confirmation of the automated
  evidence-review limitation/private frozen labels and separate Stage A
  execution approval. No real candidate generation, scoring, substitution or
  Phase 3 work has started.
