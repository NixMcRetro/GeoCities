# R10/R3 Phase 2 — first real recovery experiment execution proposal

2nd January 2027. **Status: proposal only; NOT approved and NOT executed.** The
M0 union rule and test-only real-input adapter/scorer are now implemented for
independent review in
[R10/R3 Phase 2 implementation](R10-R3-PHASE2-IMPLEMENTATION.md); no real-sample
execution, candidate generation, label adjudication or scoring has started. This
proposal implements the frozen
[R10/R3 recovery study plan](R10-R3-RECOVERY-STUDY-PLAN.md) and uses the
Phase 0 sample and methods already verified in
[Phase 0 results](R10-R3-PHASE0-RESULTS.md) and
[Phase 0 verification](R10-R3-PHASE0-VERIFICATION.md). Any change to methods,
scoring, temporal policy or limits requires a new recorded version and separate
approval; Phase 2 begins only after explicit owner approval.

## 1. Frozen scope and inputs

- Workspace: read-only `Geo24-JCN` retained reconstruction; `verify-workspace`
  PASS before and after with manifest/summary pins matching Phase 0.
- Sample: the pre-registered deterministic **200 unique targets** across eight
  strata (25 each), **6,127 missing-reference occurrences**; private registration
  and sample manifest remain outside Git and mode `0600`.
- Method configuration: frozen Phase 1 `recovery-methods-v2` /
  `recovery-study-schema-v2`, method fingerprint and
  `explicit-bounded-temporal-v2` temporal fingerprint verified in the Phase 0
  reproducibility receipt. Candidate retention cap **5 rows per target per
  method**; global retention cap **2,000 rows**; deterministic order is frozen
  sample target order, then fixed method order (`M0`, `M1`, `M2`, `M3`, `M4`),
  then candidate sort key. `M5` is a combined evidence report only and never
  promotes a lower tier.
- Temporal policy: alias-observation and destination-capture windows are each
  one UTC day, independently assessed; identity evidence and a destination
  capture date are required to confirm a dated alias; missing dates never
  confirm; TAR mtime is `mtime-only-not-capture`, never capture-time proof; raw
  meta-refresh observation alone is observation-only/unresolved.
- No workspace/original mutation, network fallback, archive extraction, archived
  script execution, automatic substitution, production integration or Mainframe
  access. All private evidence stays outside Git.

## 2. Sample concentration and reporting denominators

Target-level and occurrence-weighted results must be reported **separately**:

| Stratum | Targets | Referencing occurrences | Largest target occurrences |
| --- | ---: | ---: | ---: |
| S1 platform/shared host categories | 25 | 53 | 4 |
| S2 shared path prefixes | 25 | 4,995 | 4,925 |
| S3 high source-site spread | 25 | 513 | 111 |
| S4 cross-archive or source-host spread | 25 | 92 | 22 |
| S5 same-host repeated/basename-or-case | 25 | 64 | 10 |
| S6 singleton not-captured baseline | 25 | 25 | 1 |
| S7 conflicting candidates | 25 | 353 | 139 |
| S8 unsupported/malformed negative controls | 25 | 32 | 3 |
| **Total** | **200** | **6,127** | **4,925** |

One S2 target accounts for **4,925 / 6,127 = 80.39%** of occurrence weight;
the other 199 targets account for 1,202 occurrences. Therefore Phase 2 will
publish:

1. **Target-level metrics** with denominator 200 (weight 1 per target) and per
   stratum (25 each).
2. **Occurrence-weighted metrics** with denominator 6,127, explicitly labelled
   as dominated by one target and not representative of independent targets.
3. **Leave-largest-target-out sensitivity** for occurrence-weighted metrics
   (199 targets, 1,202 occurrences = 19.61%), alongside the largest target's own
   result and the S2 rest-of-stratum aggregate (24 targets, 70 occurrences).
4. **Page-impact metrics** using the denominator of **all originally missing
   references on every affected page** (including unsampled references), with
   sampled coverage reported separately; unsampled references are never counted
   as recovered.
5. No collection-wide, population-wide or full-collection recovery-rate
   extrapolation from this stratified, non-probability sample.

## 3. Blinded ground truth and label-freeze sequence

Three private stores are separated: (A) read-only workspace/candidate metadata,
(B) frozen truth/labels, and (C) scoring outputs. The candidate runner is never
given the truth-store path and never opens labels. All private stores are on
Samsung outside Git, directory `0700`, files `0600`, with SHA-256 pins in a
private run registration.

1. **Freeze run configuration and code.** Before any candidate or label work,
   freeze the real-input adapter/runner source hash, method/temporal fingerprints,
   scorer implementation hash, frozen sample manifest, workspace pins and
   budget. Mandatory pre-candidate verification must authenticate the frozen
   sample and registration against owner-private digest pins, all baseline pins,
   workspace manifest/summary pins and frozen configuration/study-plan commit;
   structural validation alone is insufficient. The adapter maps only authorized
   manifest/evidence metadata into the existing frozen Phase 1 data
   structures/functions; it does not alter method logic. For a target with
   multiple source-occurrence contexts, M0 is invoked through the frozen baseline
   adapter for each distinct relevant occurrence context (source
   archive/encoding/page date) and the deterministic frozen
   `_merge_proposals`/sort/cap/classify path is applied; the exact resolved rule
   and its regression tests are documented in
   [R10/R3 Phase 2 implementation](R10-R3-PHASE2-IMPLEMENTATION.md) and remain
   subject to independent review before approval. If a context cannot be
   represented faithfully, the pair abstains as unresolved and the limitation is
   reported rather than replaced by a heuristic.
2. **Build and freeze target truth labels before candidate generation.** An
   owner/independent reviewer receives raw read-only archived evidence and
   provenance packets for the 200 targets, without any candidate ledger, method
   ranking or score. Labels use the plan categories: `exact-url-evidence`,
   `dated-alias-evidence`, `payload-only-different-url`, `contextual-only`,
   `ambiguous/conflicting`, `no-evidence`, `unknown`. Labels and their digest are
   frozen before candidate generation; no method can open them. If only one
   reviewer is available, that limitation is disclosed; disputed/unknown cases
   remain explicit.
3. **Candidate generation (blinded to truth).** Run M0–M4 against a candidate
   view built from only authorized workspace metadata. The view contains no
   truth, labels, withheld truth entries or scoring data. Produce and freeze the
   complete candidate ledger (including overflow/truncation markers and source
   locators) before opening any label/truth store for scoring.
4. **Candidate-row adjudication before scoring.** Every retained candidate row is
   adjudicated against the already-frozen truth packets with method names,
   reasons, proposed classes, temporal states, scores and rankings hidden. Rows
   presented to the reviewer use deterministically shuffled opaque keyed IDs and
   never sequential ledger positions; the opaque-ID-to-ledger mapping and
   blinding key remain private to the scorer. Rows not supported by the frozen
   evidence or not covered by it are explicitly marked
   `unknown-unadjudicated`; they are excluded from TP/FP and reported in
   coverage. Labels/candidate adjudication are frozen and hashed before scoring;
   labels are never regenerated to fit a method.
5. **Scoring and reporting.** Only after all labels/adjudication are frozen,
   scoring opens the frozen stores and writes the private scoring receipt and
   sanitised public aggregate. A policy-tier violation or tampered pin stops the
   run and prevents method promotion.

## 4. Frozen method application (M0–M5)

| Method | Frozen role and Phase 2 application |
| --- | --- |
| `M0-baseline` | Uses the existing `international_pilot.reference_candidates` + `choose_reference` adapter; preserve source-affine, exact, directory-index, unique-case and conflict behaviour; no artificial unresolved baseline. |
| `M1-exact-url` | Exact URL key match among independently authorized captured payload occurrences with explicit host/path/query spelling; multiple payloads at one URL remain `ambiguous` conflict; may reach `confirmed-url-capture` (temporal unknown unless dated evidence exists). |
| `M2-dated-alias` | Uses only authorized dated alias evidence with independent identity evidence and bounded dates; raw meta-refresh is observation-only/unresolved; no following, chaining or automatic application. |
| `M3-payload` | Requires an independently established payload hint; searches byte-identical payloads at different URLs; always `inferred-payload-substitution`, never confirmed URL identity or temporal validity; all distinct candidates retained. With no independently established hint, the method abstains. |
| `M4-contextual` | Unique same-host basename/case/path candidate from captured metadata; multiple candidates/conflicts become ambiguous; always `inferred-contextual-substitution`, never confirmed. |
| `M5-report` | Side-by-side presentation of M1–M4 evidence tiers for review; creates no new candidate row, changes no classification and never promotes a lower tier because a higher tier is absent. |

Methods never read payload contents unless metered through the guarded reader;
the first metadata-only run expects candidate payload reads of 0 bytes. Mandatory
abstentions remain: malformed/unsupported references stay unresolved; numbered
`ww#` hosts are not invented; no inferred chain/transitive mapping; archive
artefacts/soft-404/error candidates are flagged separately if evidence exists.

## 5. Scoring definitions and separation of concepts

All metrics are reported per method (`M0`–`M4`) with denominators and explicit
adjudication coverage; no aggregate method score hides a policy-tier violation.

- **Classes:** `confirmed-url-capture`, `confirmed-dated-alias`,
  `inferred-payload-substitution`, `inferred-contextual-substitution`,
  `ambiguous`/`ambiguous-truncated`, `unresolved`, `not-evaluated-truncated`.
- **Confirmed URL availability:** count of confirmed-class outcomes
  (`confirmed-url-capture` or `confirmed-dated-alias`) regardless of temporal
  state. This proves archived URL/payload availability only, not author intent
  or time-compatible recovery.
- **Temporally compatible recovery:** subset of confirmed outcomes whose
  temporal state is `dated-compatible` under the frozen one-day policy. A
  confirmed URL capture with `undated-unknown`, `dated-conflicting` or
  `mtime-only-not-capture` is reported separately and **not** called temporal
  recovery.
- **Payload identity:** M3 candidates matched by SHA-256 at a different URL are
  always `inferred-payload-substitution`; digest equality is not URL identity,
  site ownership or temporal proof.
- **Inferred substitutions:** M3/M4 outcomes are reversible, never confirmed,
  never auto-substituted and reported separately from confirmed URL/temporal
  counts.
- **Target-level counts/fractions:** for each method, count each class and
  temporal state over 200 targets; report raw counts and fractions over 200 and
  per-stratum denominators (25). Overflow/truncated and not-evaluated pairs are
  explicit and never counted as success.
- **Occurrence-weighted counts/fractions:** map each target's method outcome to
  its reference occurrences and report counts/fractions over 6,127, clearly
  labelled as target-level results weighted by occurrence multiplicity, plus the
  4,925-target and leave-largest-out 1,202-occurrence sensitivity views.
- **Page metrics:** use `page_impact_metrics` semantics: for every affected page,
  denominator is all originally missing references on that page; report original
  count, sampled count/fraction, confirmed-URL count/fraction, confirmed-temporal
  count/fraction, inferred/ambiguous/unresolved counts, conflict-risk pages, and
  full-page completeness only when **all** original references are covered.
  Report distinct source pages and unique resources separately; no visual
  fidelity or rendering claim.
- **Candidate precision and FP:** for retained rows whose proposed class is a
  confirmed or inferred substitution, adjudicated rows are matched to frozen
  truth/evidence:
  - `confirmed-url-capture` TP only when frozen evidence supports exact URL and
    matching payload/source evidence; `confirmed-dated-alias` TP only when frozen
    dated-alias evidence supports the candidate URL/payload and bounded dates;
  - `inferred-payload-substitution` TP only when frozen
    `payload-only-different-url` evidence supports the candidate digest/URL;
    `inferred-contextual-substitution` TP only when frozen `contextual-only`
    evidence supports the candidate URL/context. These are **inferred-correct**,
    never confirmed recovery;
  - contradicted/no-evidence/wrong-tier rows are FP; `unknown`/not covered rows
    are `unadjudicated` and excluded from TP/FP with coverage reported;
  - observation-only/unresolved/ambiguous rows are reported as abstentions, not
    TP/FP candidate substitutions.
  Precision = `TP / (TP + FP)` with two-sided Wilson 95% interval (`z = 1.96`)
  and explicit adjudication coverage = adjudicated substitution rows / all
  retained substitution rows. False-discovery proportion is reported as
  `FP / (TP + FP)` where denominator > 0.
- **Negative controls:** negative truth is determined only by independently
  frozen target labels `no-evidence` and `ambiguous/conflicting`, not by S7/S8
  stratum membership. Each negative-control target is counted per truth label;
  a confirmed or inferred recovery claim on a negative-control target is a false
  positive (confirmed and inferred reported separately), with FPR =
  `FP_controls / negative_controls` and zero expected false confirmed recoveries.
  S7 and S8 membership is reported only as non-truth `stratum_slices` (target and
  label counts plus outcome classes), so an independently adjudicated positive
  in S7 is not automatically classified as a false positive.
- **Policy-tier violations:** any inferred/ambiguous/overflow/truncated outcome
  reported confirmed; any inferred/confirmed temporal claim without independent
  dated evidence; any byte-only match promoted to confirmed; any negative-control
  confirmed false positive. Must be zero; any occurrence stops promotion and is
  reported.
- **Candidate overflow/truncation:** >5 candidates for a target/method produces
  `ambiguous-truncated`, with total/retained/dropped counts and overflow flags;
  reaching global 2,000 rows stops fail-closed as `TRUNCATED`, records the
  deterministic cutoff marker, and marks all incomplete pairs
  `not-evaluated-truncated` (never confirmed/inferred).
- **Cost and reproducibility:** wall seconds, peak RSS, candidate payload bytes
  read, integrity-verification bytes (separate), scratch bytes, retained rows,
  private ledger bytes/records, completion/cutoff marker, and deterministic
  equality of two identical runs (aggregate excluding volatile timing/RSS fields
  and the complete ledger byte-for-byte). Raw private hashes/target strings never
  appear in public output.

## 6. Concrete execution sequence (after separate approval)

1. **Approval and freeze record.** Record owner approval, reviewer identity,
   frozen run/config/code hashes, method/temporal fingerprints, sample manifest
   hash, and Phase 0 input pins in a private registration; create an exclusive
   private run directory on Samsung (`0700`, files `0600`), failure-receipt
   reserve and private ledger path under 20 MiB. No truth labels are opened by
   the candidate process.
2. **Preflight and pre-integrity.** Run sequential low-priority host
   `host_capacity_preflight` (required memory `2 GiB process + 2 GiB host reserve`
   = 4 GiB available; required disk `256 MiB scratch + 20 MiB ledger + 1 GiB host
   reserve` = 1,363,148,800 bytes on Samsung); require manifest/summary pins equal
   Phase 0; run `verify-workspace` read-only and require PASS. Run the synthetic
   Phase 1 regression suite first (`12 tests`) and require PASS; abort on any
   failure.
3. **Independent target-truth freeze (before candidate generation).** Using
   read-only archived evidence and provenance only, assign/freeze the seven
   target labels for all 200 targets with no candidate ledger or scores visible;
   write only the canonical target-label digest to the private candidate-stage
   registration. Target-label contents/path are never passed to the candidate
   process. If raw payload bytes are needed, meter them through the shared
   Phase 2 guarded reader cap and record separately from candidate bytes. Stop
   if truth-store path is ever passed to a candidate process.
4. **Stage A — candidate generation and freeze.** Authenticate all frozen inputs
   and run the frozen M0–M4 candidate generation twice deterministically with
   only authorized candidate metadata, never target/candidate labels or the
   blinding key. Require both runs `PASS` with byte-identical outcomes and ledger;
   truncated, failed, budget-exceeded or mismatched runs create no accepted
   artifacts. Freeze candidate outcomes, ledger and stage receipt; then generate
   the blinded packet and scorer-private mapping from the frozen ledger using a
   separately held private key. Reviewers see only the blinded packet; the
   mapping/key remain with the scorer/owner.
5. **Stage B — independent adjudication.** Reviewer consumes only the
   authenticated blinded packet, assigns each opaque row `supported`,
   `contradicted` or `unknown-unadjudicated`, and freezes the complete labels and
   their canonical digest before scoring. Adjudication is external human/reviewer
   time and is not charged to computational resource limits. Key custody and
   private mapping retention are documented; any exposure restarts packet freeze.
6. **Stage C — authenticated scoring and report.** Require externally
   established frozen digests for sample/registration, candidate-stage receipt,
   candidate outcomes, ledger, blinded packet, private mapping, target labels and
   candidate labels; authenticate all bytes before parsing/scoring; verify stage
   receipt PASS/deterministic/config/pins and reject incomplete/inconsistent
   evidence. Apply remaining computational wall allowance (1,200 s total
   computational time minus candidate-stage compute; adjudication excluded) and
   memory/payload/scratch caps. Compute target-level, occurrence-weighted,
   leave-largest-out, per-stratum, page-impact, candidate-precision/Wilson,
   independent-truth negative-control, temporal, policy-violation and cost
   metrics. Publish only privacy-safe aggregate output; do not start Phase 3 or
   any substitution.
7. **Post-integrity and closeout.** Run read-only `verify-workspace` after scoring
   and require PASS with unchanged pins; close private dirs/processes; confirm
   no external/network access or writes to originals/workspace and Mainframe
   untouched. Any post-integrity failure invalidates the run and preserves all
   receipts.

## 7. Enforced limits and explicit stop conditions

Budgets (Phase 2 plan limits; no extension without new approval):

- Outer wall time **≤20 min (1,200 s)** for the whole Phase 2 execution
  (pre/post integrity, label/evidence preparation, both deterministic candidate
  runs and scoring); each candidate run receives the remaining deadline less a
  safety reserve, fail-closed.
- Peak aggregate process-tree RSS **≤2 GiB (2,097,152 KiB)**, sampled at least
  once per second by the external watchdog. The single outer wall includes all
  stages; integrity passes do not receive a separate extension.
- Candidate/Phase 2 analysis payload reads **≤64 MiB (67,108,864 bytes)** metered
  in 1 MiB chunks through `GuardedReader`; `verify-workspace` full integrity
  passes are a separate category accounted and reported separately, still
  within the outer wall/RSS limits.
- Private scratch **≤256 MiB (268,435,456 bytes)**; private ledger **≤20 MiB
  (20,971,520 bytes)**; all private files mode `0600` outside Git; writes are
  exclusive and atomic; existing receipts are never overwritten.
- Per-method/target candidate rows **≤5**; global rows **≤2,000**; deterministic
  retention/cutoff markers; no output past a cap.
- One bounded process at a time, low CPU/IO priority; no writes to
  `/srv/geocities/sources/research` or completed workspaces; no symlink
  following, extraction, live network, script execution or Mainframe access.

Stop conditions (fail closed, preserve partial ledger/receipts, no promotion):

- Host-capacity preflight FAIL; workspace pre/post `verify-workspace` FAIL or
  input pins/frozen sample differs from Phase 0.
- Method/temporal/config/code fingerprint, frozen sample, label-store or
  candidate-ledger pin mismatch/tamper; truth-store path exposed to candidate
  process; labels not frozen before candidate ledger or scoring; reviewer sees
  method scores/rankings before label freeze.
- Any wall/RSS/payload-read/scratch/ledger cap exceeded; watchdog timeout,
  memory breach or SIGINT; candidate overflow/truncation not explicitly flagged;
  global row cap reached (`result=TRUNCATED`); incomplete pair promoted.
- Policy-tier violation >0; negative-control confirmed FP >0; disclosure check
  detects private data in public output; attempted network/original write/
  symlink/extraction/script execution; Mainframe or unrelated service change.
- Determinism mismatch between the two candidate runs; post-integrity FAIL;
  inability to adjudicate a retained row without marking it explicit
  unadjudicated (coverage is reported, not silently dropped).

## 8. Approval gate

No Phase 2 execution is authorised by this document. Required before launch:
explicit owner approval of this sequence, the frozen real-input adapter/union
rule, budgets, reviewer/blinding arrangement and private evidence paths. Phase 3,
integration, browsing changes and any automatic substitution remain separately
gated.
