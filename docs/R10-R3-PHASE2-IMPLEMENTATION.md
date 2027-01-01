# R10/R3 Phase 2 — real-input adapter, M0 union rule and scorer implementation

2nd January 2027. **Status: test-only implementation prepared for independent
review; Phase 2 has NOT been executed against the real sample.** No real target
strings, archive contents, labels, candidate rows or aggregate scores were read
or produced. The frozen Phase 0 sample, Phase 1 methods/fingerprints, temporal
policy and approved study plan remain unchanged. Phase 2 execution remains
blocked on independent review and separate explicit owner approval.

Implementation files:

- `tests/recovery_study_phase2.py` — real-input adapter, M0 union rule, mandatory
  frozen-input verification, guarded runner/pipeline, private-ledger writer,
  blinded adjudication projection, independent-truth negative-control scoring
  and scorer;
- `tests/test_recovery_study_phase2.py` — synthetic deterministic regression
  tests (no real URLs or data);
- existing frozen `tests/recovery_study_trial.py` is imported unchanged.

## 0. Initial independent-review corrections

The initial implementation review identified four concerns; all four were
confirmed and corrected before any real-data execution:

1. **Sequential blinded IDs/order:** replaced numeric `row_id`/ledger order with
   opaque 64-hex IDs derived from a private blinding key and canonical row,
   deterministically shuffled by a separate keyed order hash, with the
   opaque-ID-to-ledger-index mapping retained privately in
   `BlindedAdjudication.private_mapping` for the scorer only. `blinded_adjudication_rows`
   rows contain only `blinded_id`, target ordinal, candidate URL, payload digest
   and source locators; method name, reason, proposed class, temporal state,
   scores, rankings and ledger index are absent. Existing sequential keys are
   rejected by the scorer; tests confirm non-ledger order, opaque IDs,
   deterministic same-key repeat, different-key change and private mapping.
2. **Frozen sample authentication:** added mandatory
   `verify_frozen_phase0_inputs(...)`, which requires pinned SHA-256 values for
   both the frozen sample and registration, verifies workspace manifest/summary
   pins against registration, verifies all three baseline-file pins, verifies the
   frozen study-plan commit and configuration fields against the frozen
   fingerprints, and returns an immutable opaque `VerifiedFrozenInputs`
   capability. `run_candidate_study` accepts only that capability—plain dicts,
   hand-built objects and mutated capabilities are rejected. Tampered sample,
   baseline, registration/config and manifest tests fail closed before candidate
   generation.
3. **Negative-control truth:** removed automatic S7/S8 stratum-based negative
   control/false-positive classification. Negative truth is now derived solely
   from independently frozen target labels `no-evidence` and
   `ambiguous/conflicting`; S7/S8 membership is reported only as non-truth
   `stratum_slices`. An independently adjudicated positive in S7 is not
   automatically an FP; an S7 conflicting/ambiguous target or S8 no-evidence
   target is a negative control, and confirmed/inferred recovery claims on those
   controls count as false positives.
4. **End-to-end resource enforcement:** added guarded phase checkpoints and an
   integrated `run_phase2_pipeline(...)` using one `ResourceGuard` across input
   loading/authentication, candidate materialization, index construction,
   candidate generation, ledger serialization, blinding, adjudication and
   scoring. Tests inject budget failures at each phase and verify the phase in
   the atomic failure receipt, ledger presence/absence, and no false promotion.

## 1. Frozen configuration preserved

`frozen_configuration()` refuses to continue unless the imported Phase 1
fingerprints equal the published frozen values:

- method fingerprint `89eb7a8ef83b14bb8e802139ae32e1aac2e102eeb4a3f89026a464d513815b83`
- temporal-policy fingerprint `d3ed7be65de9a52a86a35e3d9f7a34ce29b52751a954851044dafdf0e3b288d7`

It returns method/schema versions, baseline adapter version, method order
`M0-baseline`–`M4-contextual`, per-target method cap 5 and global row cap 2,000.
Phase 2 limits are: 1,200 s outer wall, 2 GiB peak RSS, 64 MiB candidate/analysis
payload reads, 256 MiB scratch and 20 MiB private ledger. Host preflight requires
4 GiB available memory (process cap + 2 GiB host reserve) and 1,363,148,800 bytes
free disk (scratch + ledger + 1 GiB reserve). `verify-workspace` integrity reads
remain separately accounted. `verify_frozen_phase0_inputs` checks the
registration's `methods_frozen` fields against these exact frozen values and the
frozen study-plan commit `557db57cda26612fe2b548d8711e1c5ecb12a59a`.

## 2. Resolved M0 target-level union rule

A sampled target can occur in multiple source-occurrence contexts. The baseline
adapter's input includes `source_archive_sha256`, `source_encoding` and
`page_date`, so evaluating only one arbitrary occurrence would bias M0. The
resolved rule is:

1. **Extract contexts from the frozen sample.** Use frozen `occurrence_ids` to
   find missing-reference records; validate that IDs are unique, match the
   target, cover that target's occurrences and match
   `missing_reference_count`. Context key:
   - `source_archive_sha256` of the occurrence;
   - `source_encoding` from the source page record's `charset` when it names a
     valid Python codec, otherwise `"utf-8"`;
   - `page_date` only from an explicitly authorised per-occurrence date override
     (default `None`; TAR mtime is never used as capture/page date).
2. **Deterministically deduplicate and sort contexts** by
   `(source_archive_sha256, source_encoding, page_date is not None, page_date)`.
   Identical context keys are evaluated once; context counts are retained.
3. **Invoke the frozen baseline adapter per distinct context.** Each context gets
   a frozen `MissingView` and the same filtered baseline capture index. The
   adapter object is constructed once per run (its index depends only on baseline
   captures); `view` is updated immediately before each resolution so temporal
   and path handling use that context's fields. No adapter/resolver logic is
   duplicated or modified.
4. **Union proposals with the frozen merge function.** Proposals pass through
   frozen `_merge_proposals` keyed by `(proposed_class, candidate_url,
   payload_sha256, temporal, reason, observation_only)`, unioning/sorting source
   locators. No score-based selection. Distinct candidate URLs/digests/tiers/
   temporal states/reasons remain distinct rows.
5. **Apply frozen retention/classification.** The merged stream uses the frozen
   sort key; more than five identities gives `overflow=true`, `truncated=true`,
   `dropped_count=total-5` and `ambiguous-truncated`, never success. Per-URL
   payload conflict is computed over the full merged stream and passed to frozen
   `_classify`. Conflicting context outcomes conservatively become
   ambiguous/conflicting rather than being collapsed to one context's answer.
6. **Map to denominators explicitly.** One target-level M0 outcome is stored;
   occurrence-weighted metrics apply that target outcome to every occurrence of
   the exact-string target and report largest-target share and
   leave-largest-target-out sensitivity separately. This is target-level
   weighting, not independent per-occurrence evaluation.

Tests cover: competing archive-affine payloads across contexts yielding
`ambiguous` with both payloads/locators retained; single context yielding
`confirmed-url-capture`; six conflicting candidates producing
`ambiguous-truncated` with one dropped/5 retained; deterministic repeat and M0
context summary counts.

## 3. Mandatory frozen-input authentication and adapter

`verify_frozen_phase0_inputs(...)` requires non-optional 64-hex SHA-256 pins for
`expected_sample_sha256` and `expected_registration_sha256` (the owner-private
Phase 0 verification receipt contains the needed pins; values remain private).
It performs guarded streaming SHA-256 file reads, rejects symlink/non-regular
inputs, and verifies:

- registration schema, selected counts/strata/shortfalls/quota consistency and
  study-plan commit;
- registered `methods_frozen` against `frozen_configuration()` fingerprints,
  versions, order and limits;
- sample file digest against the mandatory pin, then structural validation;
- workspace manifest and summary digests against registration pins and PASS
  verify-workspace evidence;
- all required baseline pin filenames/digests (`missing-audit.json`,
  `reference-audit.json`, `redirect-audit.json`);
- optional private sampler file digest against `sampler_sha256`;
- parses the verified workspace manifest only after digest verification and
  derives `TargetSpec`/contexts before returning.

The returned `VerifiedFrozenInputs` is immutable and can only be created by the
verification function (private token check). `run_candidate_study` requires this
capability; there is no unverified candidate-generation path. `run_phase2_pipeline`
calls verification before candidate generation and validates target-label
freeze digest before candidate generation when supplied.

The adapter functions remain:

- `validate_sample_manifest` — structural schema/count validation (no longer
  treated as authentication by itself);
- `sample_targets_from_manifest` / `page_occurrences_for_sample` — occurrence
  mapping and affected-page all-original-missing-reference denominator;
- `build_candidate_material(..., guard=None)` — converts only valid manifest
  payload records to frozen captures; source locator `archive_sha256:member_ordinal`;
  capture dates default `None` unless explicitly supplied; TAR mtime never used;
  guard-checked across record loops;
- `normalise_aliases` — validates authorised alias records; meta-refresh remains
  observation-only; dated aliases require identity/date fields;
- withheld projection mirrors frozen `project_candidate_view`; candidate runner
  receives no label/truth-store parameter.

**M3 limitation:** frozen `_valid_payload_hint` accepts only
`synthetic:independent:` provenance; real non-synthetic hints are rejected and
M3 abstains unless a separately reviewed method-version change is approved.

## 4. Blinded adjudication, negative truth and scorer

`blinded_adjudication_rows(ledger, blinding_key)` returns a
`BlindedAdjudication` containing:

- shuffled `rows` with only `blinded_id` (opaque keyed SHA-256), target ordinal,
  candidate URL, payload digest and source locators; no method, reason, proposed
  class, temporal state, scores, ranking or sequential row index;
- `private_mapping` mapping opaque ID to ledger index and canonical row digest,
  retained privately for the scorer; and
- `ledger_sha256` binding the mapping to the frozen ledger.

The private blinding key must be at least 16 bytes, kept only with the scorer,
never in public output. Candidate labels map opaque `blinded_id` to
`supported` / `contradicted` / `unknown-unadjudicated`; sequential numeric keys
are rejected. Unlabelled rows are unadjudicated and excluded from TP/FP with
coverage reported.

`score_phase2_study(...)` requires `blinding=BlindedAdjudication`, verifies
`ledger_sha256` and every mapped row digest/index, requires complete target
labels, optionally verifies frozen target/candidate label SHA-256 digests, and
reports separately:

- **target-level** counts/fractions by method and stratum;
- **occurrence-weighted** counts/fractions with denominator occurrences,
  largest-target share, largest-target outcome summary and
  leave-largest-target-out sensitivity; labelled dominated/non-independent;
- **page impact** per method using all originally missing references on affected
  pages, sampled coverage separately, confirmed URL vs confirmed temporal
  separated; private page reports only on explicit request;
- **candidate metrics**: retained rows, row classes, all-row and substitution-row
  adjudication coverage, confirmed TP/FP, confirmed precision/FDP with Wilson
  95% intervals, inferred support precision/FDP (never called confirmed);
- **negative controls from independent truth only:** targets with frozen labels
  `no-evidence` or `ambiguous/conflicting`; false-positive = confirmed or
  inferred recovery claim on such controls, with per-label breakdown and
  confirmed/inferred separation. S7/S8 membership is reported in
  `stratum_slices` with truth-label counts and outcome classes, never
  automatically as FP/negative control;
- **policy-tier violations**: truncated/overflow promoted to confirmed/inferred,
  invalid temporal claims, confirmed claims on inferred-only/conflicting labels,
  or dated-alias claims without matching dated evidence; `VIOLATION` if any;
- **M0 target-union summary** aggregate context counts;
- public output is aggregate-only; tests confirm no target strings, URLs,
  digests, locators, sample IDs, blinded IDs or candidate entries appear.

## 5. End-to-end resource enforcement

`run_phase2_pipeline(...)` orchestrates the full sequence under one
`ResourceGuard`: mandatory input authentication (`input-loading-*`), candidate
materialization (`candidate-material`), index construction
(`index-construction`), candidate generation (`target-*:M*`), ledger
serialization (`ledger-serialization`), blinding (`adjudication-blinding`),
candidate adjudication provider (`adjudication`) and scoring (`scoring`). Each
phase calls the guard; the same 20-minute outer wall, 2 GiB RSS, 64 MiB payload,
256 MiB scratch and 20 MiB ledger caps apply. Budget failure stops fail-closed
and writes an atomic private failure receipt; candidate partial-ledger digest is
preserved and no incomplete pair is promoted. `run_candidate_study` also accepts
a shared guard so extracted components remain guarded; scoring and ledger writer
have optional guard hooks.

Provider callback note: the pipeline test uses a synthetic
`adjudication_provider(blinded_rows)` callback that returns labels keyed only by
opaque IDs after ledger serialization; it never receives the private mapping.
A real run still requires independent review/approval of the blinding key
custody and adjudication workflow before execution.

## 6. Tests and local results

Synthetic regression command and results (no real data):

```text
PYTHONPATH=tests python3 -B -m unittest -v test_recovery_study_phase2
Ran 12 tests in 0.766 s — OK
elapsed=0.96 s, user=0.82 s, sys=0.07 s, maxrss_kib=36,628, exit=0

PYTHONPATH=tests python3 -B -m unittest test_recovery_study_phase2 test_recovery_study_trial
Ran 24 tests in 2.719 s — OK
elapsed=2.92 s, user=1.29 s, sys=0.19 s, maxrss_kib=67,360, exit=0
```

Covered: frozen config/budgets/plan; private-ledger cap/exclusivity and guard;
sample/adapter mapping; mandatory pinned sample/registration verification,
tamper failures for sample/baseline/config, immutable verification capability
and runner rejection of unverified inputs; M0 cross-context conflict, single
context and overflow; M1 exact, M2 observation-only and dated-alias, M3 payload
and real-hint abstention, M4 contextual, withheld projection; 200-target global
2,000-row truncation determinism and candidate-loop budget receipt; opaque
blinded IDs, shuffled order, private mapping, wrong-key/sequential-key rejection
and public scoping; target/occurrence/leave-largest-out/page/candidate/
independent-negative-control/policy metrics; end-to-end pipeline success and
injected budget failures at input loading, index construction, candidate
generation, ledger serialization and scoring. Phase 1's 12 tests were rerun
unchanged and all passed.

## 7. Limitations for reviewer consideration

1. Test-only implementation; no production CLI/service integration or Phase 2
   report wrapper yet. No real labels, truth packets, aliases, payload hints or
   adjudication files have been created or opened.
2. Blinding key custody and private mapping retention must be reviewed; public
   output never contains blinded IDs or mapping. `BlindedAdjudication` rows still
   contain private candidate URLs/digests/locators and must remain private.
3. The real pipeline requires independent provision of the private Phase 0
   sample/registration digest pins from the owner-private verification receipt;
   structural validation alone is intentionally insufficient.
4. Negative-control inference requires independently frozen labels; unresolved
   or `unknown` labels are not negative truth. S7/S8 stratum slices are audit
   summaries only.
5. M3 cannot accept real non-synthetic payload hints under the frozen Phase 1
   validator; M2 dated evidence may be absent in raw TAR payloads. Both
   legitimately abstain rather than inventing evidence.
6. End-to-end tests use injected/recording guard failure phases; they demonstrate
   call coverage and fail-closed receipts, not a real 20-minute wall/RSS stress
   test. The production pipeline still requires external watchdog use and review.
7. Candidate-row adjudication ordering is deterministic from the private key; if
   key or mapping leaks, blinding is lost. Key rotation/custody is a review item.

## 8. Acceptance criteria for independent review

1. **Frozen preservation:** Phase 0 sample/registration and Phase 1
   `recovery_study_trial.py`/plan fingerprints unchanged; `frozen_configuration`
   verifies published fingerprints.
2. **M0 union rule:** reviewer accepts occurrence-context key/dedup/sort/frozen
   per-context resolution/frozen merge/cap/classify and occurrence-weight
   mapping; tests above pass.
3. **Mandatory verification:** `verify_frozen_phase0_inputs` requires both sample
   and registration digest pins; verifies baseline/manifest/summary/config/plan;
   returns immutable capability; runner/pipeline rejects unverified objects;
   tamper tests pass.
4. **Blinding:** opaque keyed IDs, keyed shuffled order, private mapping bound to
   ledger digest, sequential IDs rejected, scorer labels opaque IDs only, method
   scores/rankings absent from review rows and public aggregate.
5. **Negative truth:** FPR derived only from independently frozen negative labels
   (`no-evidence`, `ambiguous/conflicting`), not S7/S8 membership; per-label
   breakdowns and non-truth stratum slices reported.
6. **Metrics/resource:** target/occurrence/leave-largest-out/page/candidate/
   negative/policy metrics with denominators; end-to-end guarded phases including
   input loading, index construction, candidate generation, ledger serialization
   and scoring; deterministic failure receipts; public sanitisation tests pass.
7. **Tests/CI:** targeted tests and frozen Phase 1 tests pass locally and in
   hosted Ubuntu 26.04 CI before any real-sample execution; separate owner
   approval remains required.
