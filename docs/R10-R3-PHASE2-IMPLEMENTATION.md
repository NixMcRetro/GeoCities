# R10/R3 Phase 2 — real-input adapter, M0 union rule and scorer implementation

2nd January 2027. **Status: test-only implementation prepared for independent
review; Phase 2 has NOT been executed against the real sample.** No real target
strings, archive contents, labels, candidate rows or aggregate scores were read
or produced. The frozen Phase 0 sample, Phase 1 methods/fingerprints, temporal
policy and approved study plan remain unchanged. Phase 2 execution remains
blocked on independent review and separate explicit owner approval.

Implementation files:

- `tests/recovery_study_phase2.py` — real-input adapter, M0 union rule, guarded
  candidate runner, private-ledger writer, blinded adjudication projection and
  scorer;
- `tests/test_recovery_study_phase2.py` — synthetic deterministic regression
  tests (no real URLs or data);
- existing frozen `tests/recovery_study_trial.py` is imported unchanged.

## 1. Frozen configuration preserved

`frozen_configuration()` refuses to continue unless the imported Phase 1
fingerprints equal the published frozen values:

- method fingerprint `89eb7a8ef83b14bb8e802139ae32e1aac2e102eeb4a3f89026a464d513815b83`
- temporal-policy fingerprint `d3ed7be65de9a52a86a35e3d9f7a34ce29b52751a954851044dafdf0e3b288d7`

It returns the method/schema versions, baseline adapter version, method order
`M0-baseline`–`M4-contextual`, per-target method cap 5 and global row cap 2,000.
Phase 2 budget is explicit: 1,200 s outer wall, 2 GiB peak RSS, 64 MiB candidate
analysis payload reads, 256 MiB scratch and 20 MiB private ledger. Host preflight
requires 4 GiB available memory (process cap + 2 GiB host reserve) and
1,363,148,800 bytes free disk (scratch + ledger + 1 GiB reserve). `verify-workspace`
integrity reads remain a separately accounted category.

## 2. Resolved M0 target-level union rule

A sampled target can occur in multiple source-occurrence contexts. The baseline
adapter's input includes `source_archive_sha256`, `source_encoding` and
`page_date`, so evaluating only one arbitrary occurrence would bias M0. The
resolved rule is:

1. **Extract contexts from the frozen sample.** For each sampled target, use its
   frozen `occurrence_ids` to find manifest missing-reference records. Validate
   that those IDs cover that target's occurrences and match
   `missing_reference_count`. Derive a context key from:
   - `source_archive_sha256` of the occurrence;
   - `source_encoding` from the source page record's `charset` when it names a
     valid Python codec, otherwise `"utf-8"`;
   - `page_date` only from an explicitly authorised per-occurrence date override
     (default `None`; TAR mtime is never used as capture/page date).
2. **Deterministically deduplicate and sort contexts** by
   `(source_archive_sha256, source_encoding, page_date is not None, page_date)`.
   Multiple occurrences with identical context keys yield identical M0 inputs
   and are evaluated once; context counts are retained for diagnostics.
3. **Invoke the frozen baseline adapter per distinct context.** Each context
   gets a frozen `MissingView` and the same filtered baseline capture index.
   The adapter object is constructed once per run (its index depends only on
   baseline captures); `view` is updated immediately before each resolution so
   temporal/path handling uses that context's fields. No adapter or resolver
   logic is duplicated or modified.
4. **Union proposals with the frozen merge function.** Proposals from all
   contexts pass through frozen `_merge_proposals`, whose key is
   `(proposed_class, candidate_url, payload_sha256, temporal, reason,
   observation_only)` and whose source locators are unioned and sorted. There is
   no score-based selection. Distinct candidate URLs/digests/tiers/temporal
   states/reasons remain distinct rows even if they share a URL or archive.
5. **Apply frozen retention/classification.** The merged stream is sorted by the
   frozen proposal key. More than five identities results in
   `overflow=true`, `truncated=true`, `dropped_count=total-5` and classification
   `ambiguous-truncated`; never a confirmed/inferred success. Per-URL payload
   conflicts are computed over the full merged stream and passed to frozen
   `_classify`. Because conflicting rows remain separate, differing context
   outcomes conservatively become ambiguous/conflicting rather than being
   silently collapsed to one context's answer.
6. **Map to denominators explicitly.** One target-level M0 outcome is stored for
   the target; occurrence-weighted metrics apply that target outcome to every
   occurrence of the exact-string target and report the largest-target share and
   leave-largest-target-out sensitivity separately. This is target-level
   weighting, not independent per-occurrence evaluation.

Synthetic tests cover: two occurrence contexts with competing archive-affine
payloads yielding `ambiguous` with both payloads/locators retained; a single
context yielding `confirmed-url-capture`; six conflicting candidates producing
`ambiguous-truncated` with one dropped row and five retained rows; deterministic
repeat equality; and aggregate context-count reporting (`single_context_targets`,
`multi_context_targets`, `total_occurrence_contexts`,
`max_contexts_per_target`).

## 3. Real-input adapter

- `validate_sample_manifest(registration, sample_manifest)` checks the registered
  schema/counts, unique targets/sample IDs, stratum counts, shortfalls, quota/max
  bounds and occurrence counts; returns aggregate-only summary.
- `sample_targets_from_manifest(sample, manifest, page_dates_by_occurrence=None)`
  maps frozen sample rows and occurrence IDs into `TargetSpec` objects with
  validated occurrence IDs and distinct M0 contexts. It does not open labels or
  truth files.
- `build_candidate_material(manifest, excluded_locators=(), quarantined_locators=(), soft404_locators=(), captured_at_by_locator=None)`
  converts only manifest payload records (records containing valid `sha256`,
  `size`, `archive_sha256`, `member_ordinal`, `url`) into the frozen
  `SyntheticCapture` representation. Source locator is `archive_sha256:member_ordinal`.
  Capture dates default to `None`; only explicit date overrides are accepted and
  TAR mtime is never used. Quarantine/soft-404/exclusions are explicit evidence
  sets. Invalid or duplicate payload records fail closed.
- `normalise_aliases(records)` validates authorised alias evidence; meta-refresh
  remains observation-only/unresolved; dated aliases require the frozen identity
  and date fields.
- `page_occurrences_for_sample(targets, manifest)` builds affected-page
  dictionaries containing **all originally missing references** on pages touched
  by sampled occurrences (including unsampled references), so page metrics keep
  the frozen all-missing denominator.
- Withheld projection mirrors frozen `project_candidate_view` for captures,
  aliases and payload hints. The runner accepts no target-label or truth-store
  parameter, and the candidate view never contains labels.
- **M3 payload-hint limitation:** the frozen `_valid_payload_hint` accepts only
  provenance locators prefixed `synthetic:independent:`. Real non-synthetic
  hints are rejected by the frozen method, so M3 abstains unless a future
  method-version change is separately approved and fingerprinted. Tests cover
  both accepted synthetic-independent and rejected real-like provenance.
- `run_candidate_study(...)` runs frozen `M0`–`M4` in frozen target/method/order
  under the existing `ResourceGuard`, with deterministic 5/2,000 caps, global
  fail-closed `TRUNCATED` cutoff marker, partial-ledger digest and atomic failure
  receipt on budget error. M5 remains a side-by-side report concept and does not
  create or promote candidates. Candidate payload reads are expected to be zero
  for metadata-only execution; any guarded payload read is metered.
- `write_private_ledger(...)` writes canonical private JSON with exclusive
  `0600` creation, no symlink/existing overwrite, and the 20 MiB cap.

## 4. Blinded adjudication and scorer

`blinded_adjudication_rows(ledger)` produces a review table containing only
`row_id` (deterministic ledger index), `target_ordinal`, `candidate_url`,
`payload_sha256` and `source_locators`. It omits method name, reason, proposed
class, temporal state, scores and rankings. Candidate labels are mapped by
`row_id` as `supported`, `contradicted` or `unknown-unadjudicated`; rows without a
label are explicitly counted as unadjudicated and excluded from TP/FP.
`blinded_adjudication_rows` output is private evidence and must not be published.

`score_phase2_study(...)`:

- requires complete target labels (`exact-url-evidence`,
  `dated-alias-evidence`, `payload-only-different-url`, `contextual-only`,
  `ambiguous/conflicting`, `no-evidence`, `unknown`);
- optionally verifies caller-supplied frozen target-label and candidate-label
  canonical SHA-256 digests before scoring, so labels/adjudication are frozen
  before scoring; digest values are not included in public output;
- requires exactly one outcome for every sampled target × frozen method pair;
- reports separately:
  - **target-level** counts/fractions by method and stratum (denominator 200 in
    the real pilot, or caller's target count);
  - **occurrence-weighted** counts/fractions with denominator exact-string
    occurrences, largest-target share, largest-target outcome summary and
    leave-largest-target-out sensitivity (denominator excludes the largest
    target); distribution is labelled dominated and non-independent;
  - **page impact** per method using all originally missing references on
    affected pages, sampled coverage separately, confirmed URL vs confirmed
    temporal compatibility separate, inferred/ambiguous/unresolved counts,
    complete pages only when every original reference is covered; private page
    reports only when explicitly requested;
  - **candidate metrics** per method: retained rows, row classes, substitution
    rows, all-row and substitution adjudication coverage, confirmed TP/FP,
    confirmed precision/FDP with Wilson 95% intervals, and inferred support
    precision/FDP (never reported as confirmed recovery);
  - **negative controls** for sampled S7 conflicting and S8
    unsupported/malformed strata: false-positive count/rate and false-confirmed
    count, with S8 non-unresolved counted as false positive;
  - **policy-tier violations** for truncated/overflow pairs promoted to
    confirmed/inferred, invalid temporal claims, confirmed claims on
    inferred-only/conflicting labels, or dated-alias claims without matching
    dated evidence; result is `VIOLATION` if any;
  - **M0 target-union summary** (aggregate context counts only, no identifiers);
  - public output is allow-listed aggregate-only: tests confirm no target
    strings, URLs, payload digests, source locators, sample IDs or candidate
    entries appear; collection-wide extrapolation and visual fidelity are
    explicitly false.

## 5. Tests and local results

Synthetic regression command and results (no real data):

```text
PYTHONPATH=tests python3 -B -m unittest -v test_recovery_study_phase2
Ran 9 tests in 0.089 s — OK
elapsed=0.28 s, user=0.24 s, sys=0.02 s, maxrss_kib=31,064, exit=0

PYTHONPATH=tests python3 -B -m unittest -v test_recovery_study_phase2 test_recovery_study_trial
Ran 21 tests in 2.043 s — OK
```

Covered: frozen configuration and budgets; private-ledger cap/exclusivity;
sample/registration validation, occurrence/context mapping, alias material and
withheld material; M0 cross-context conflict, single-context confirmation and
overflow; M1 exact, M2 meta-refresh observation-only and dated-alias confirmation,
M3 payload and non-synthetic-hint abstention, M4 contextual inference and
withheld-capture isolation; global truncation determinism, cutoff marker and
budget failure receipt; target/occurrence/leave-largest-out/page/candidate/
negative-control/policy metrics; blinded-adjudication projection; digest
enforcement; public aggregate sanitisation. Phase 1's 12 regression tests were
rerun unchanged and all passed.

## 6. Limitations for reviewer consideration

1. Test-only implementation; no production CLI, service integration or Phase 2
   report generator wrapper exists yet. Independent review and approval are
   required before any real-sample run.
2. No real labels, truth packets, alias evidence, payload hints or target
   adjudication files have been created; the scorer assumes reviewers provide
   frozen, hash-verified inputs. A real candidate run must not open label stores.
3. M3 cannot accept non-synthetic independently established real payload hints
   under the frozen Phase 1 validator; changing that requires a reviewed method
   version and fingerprint update.
4. M2 dated-alias evidence may be absent in raw TAR payloads (no HTTP dates or
   headers); it will legitimately abstain/observe only where evidence is absent.
5. Candidate labels are keyed by ledger row index; ledger ordering is frozen and
   the full ledger must be preserved. Blinded rows still contain private archived
   URLs/digests/locators and must stay in the private evidence store.
6. Policy-tier violation checks are conservative scorer checks; disputed or
   unknown target labels remain explicit and are not counted as TP/FP.
7. The M0 context override maps occurrence context deterministically but is
   itself subject to independent review before first real execution; any change
   to the rule or adapter must be recorded before labels/candidate freeze.

## 7. Acceptance criteria for independent review

1. **Frozen preservation:** Phase 0 sample/registration and Phase 1
   `recovery_study_trial.py`/plan fingerprints are unchanged; new module's
   `frozen_configuration()` verifies the published fingerprints.
2. **M0 union rule:** reviewer accepts the occurrence-context key, deterministic
   dedup/sort, frozen per-context adapter invocation, frozen merge/cap/classify,
   conservative cross-context ambiguity and occurrence-weight mapping; tests
   above pass.
3. **Blinding:** candidate runner accepts no truth/label store; labels are frozen
   and hashed before scoring; adjudication table strips method/score/ranking;
   scorer rejects digest mismatch/incomplete labels; unadjudicated rows are
   explicit and excluded from TP/FP.
4. **Metrics:** target-level, occurrence-weighted (including largest-target
   share and leave-largest-out), page-impact all-missing denominator, candidate
   precision/FDP with Wilson intervals, negative-control FPR and policy-tier
   violations are all reported separately with denominators; public output
   sanitisation tests pass.
5. **Resources/safety:** Phase 2 budgets (wall/RSS/payload/scratch/ledger), 5-row
   and 2,000-row caps, deterministic repeat/cutoff, failure receipts, private
   `0600`/outside-Git handling and zero writes to workspace/originals are
   enforced; no real-sample execution until separate approval.
6. **Tests/CI:** new targeted tests and existing Phase 1 tests pass locally and
   in hosted Ubuntu 26.04 CI before implementation is accepted.
