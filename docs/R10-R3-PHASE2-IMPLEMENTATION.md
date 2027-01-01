# R10/R3 Phase 2 — staged adapter, adjudication and scoring implementation

2nd January 2027. **Status: test-only implementation prepared for independent
review; Phase 2 has NOT been executed against the real sample.** No real target
strings, archive contents, labels, candidate rows or aggregate scores were read
or produced. Frozen Phase 0 sample/registration, Phase 1 methods/fingerprints,
temporal policy and approved study plan are unchanged. Phase 2 remains blocked
on independent review and separate explicit approval.

Implementation files:

- `tests/recovery_study_phase2.py` — authenticated frozen-input verification,
  real-input adapter, resolved M0 target-level union rule, candidate runner,
  private artifact/ledger writers, blind packet/mapping freeze, independent
  adjudication freeze helper, staged scoring and privacy-safe aggregate output;
- `tests/test_recovery_study_phase2.py` — synthetic deterministic regressions
  (no real URLs or data);
- frozen `tests/recovery_study_trial.py` imported unchanged;
- `run_synthetic_combined_pipeline(...)` is retained only as a synthetic
  integration-test harness and is not the real execution protocol.

## 1. Frozen configuration and limits

`frozen_configuration()` refuses to run unless imported Phase 1 fingerprints
match the published frozen values:

- methods: `89eb7a8ef83b14bb8e802139ae32e1aac2e102eeb4a3f89026a464d513815b83`
- temporal policy: `d3ed7be65de9a52a86a35e3d9f7a34ce29b52751a954851044dafdf0e3b288d7`

It returns method/schema versions, baseline adapter version, method order
`M0-baseline`–`M4-contextual`, candidate cap 5 per target/method and global cap
2,000 rows. Limits are 1,200 s total computational wall across candidate stage
and scoring stage (adjudication time excluded), 2 GiB peak RSS, 64 MiB
candidate/analysis payload reads, 256 MiB scratch and 20 MiB private artifact /
ledger cap. Host preflight requires 4 GiB available memory and 1,363,148,800
bytes free disk. Verification enforces the frozen study-plan commit
`557db57cda26612fe2b548d8711e1c5ecb12a59a` and registration `methods_frozen`
fields against current configuration.

## 2. Mandatory frozen-input authentication (same bytes hashed and parsed)

`verify_frozen_phase0_inputs(...)` requires mandatory pinned SHA-256 values for
the sample and registration; structural validation alone is insufficient. It
also verifies:

- registration schema, study-plan commit and frozen configuration;
- sample content digest and structural/sample consistency;
- workspace manifest and summary pins, PASS verify-workspace evidence and
  consistent registered pins;
- all three baseline-file pins (`missing-audit.json`, `reference-audit.json`,
  `redirect-audit.json`);
- optional sampler digest when the private sampler path is supplied.

`_read_bytes_guarded(path, guard, phase)` opens with `O_NOFOLLOW`, requires a
regular file via `fstat`, reads the file once into memory, hashes exactly those
bytes with guard checkpoints and returns `(bytes, digest)`.
`_read_authenticated_json(path, expected_digest, ...)` verifies the digest of that
returned buffer and only then parses JSON from the same buffer; it never
re-opens the path between hashing and parsing. Registration and sample use this
helper; manifest is read once, its bytes are retained and parsed only after pin
checks; summary/baseline bytes are authenticated before use. Regression tests
mutate the file on disk immediately after the authenticated read and confirm the
parsed object comes from the already-authenticated bytes; digest mismatch on
non-JSON bytes fails at digest check before parsing.

The verifier returns an immutable `VerifiedFrozenInputs` capability constructed
only by the verifier. `run_candidate_study` accepts only that capability; plain
dicts and hand-built/attacker-constructed capability attempts are rejected.

## 3. Resolved M0 target-level union rule

Occurrence contexts are derived from frozen sample `occurrence_ids`; validate
unique IDs, target match, complete occurrence coverage and count. Context key is
`(source_archive_sha256, source_encoding, page_date)` where encoding is the
source page `charset` only if it names a valid Python codec else `"utf-8"`, and
page date is only an explicit authorised occurrence override (default `None`;
never TAR mtime). Contexts are deduplicated/sorted deterministically.

For each distinct context, invoke frozen `ReconstructionBaselineAdapter` against
the same filtered baseline captures; adapter index is built once and its `view`
updated per context. Proposals are unioned through frozen `_merge_proposals`
(provenance locators unioned/sorted; no score selection); distinct candidates,
tiers, temporal states or reasons remain separate rows. Frozen sort/cap/classify
is applied: >5 identities become `overflow=true`, `truncated=true`,
`dropped_count=total-5`, `ambiguous-truncated`; per-URL conflicts over the full
stream go through frozen `_classify`. Differing context outcomes therefore
become conservatively ambiguous/conflicting rather than selecting one context.
One target-level outcome maps to all occurrences for occurrence-weighted metrics
with largest-target share and leave-largest-target-out sensitivity reported.
Tests cover cross-context conflict, single-context confirmation, overflow cap and
determinism.

## 4. Real-input adapter and candidate material

- `validate_sample_manifest` checks structural/count consistency (not
  authentication by itself).
- `sample_targets_from_manifest` maps frozen sample occurrence IDs to targets and
  validated M0 contexts.
- `build_candidate_material(..., guard=None)` converts only valid manifest
  payload records into frozen captures; source locator
  `archive_sha256:member_ordinal`, explicit quarantine/soft-404/exclusion sets,
  capture dates only from explicit overrides (never mtime), guard-checked over
  record loops.
- `normalise_aliases` validates authorised alias evidence; meta-refresh remains
  observation-only/unresolved; dated aliases require identity/date evidence.
- `page_occurrences_for_sample` keeps every originally missing reference on
  affected pages as page denominator.
- Withheld projection mirrors frozen `project_candidate_view`; candidate runner
  receives no truth labels or candidate adjudication labels.
- Frozen M3 limitation remains: `_valid_payload_hint` accepts only
  `synthetic:independent:` provenance; real non-synthetic hints are rejected and
  M3 abstains unless a separately reviewed method-version change is approved.

## 5. Minimal staged execution protocol

The combined pipeline is retained only as a synthetic integration-test harness.
Real execution is staged so candidate generation never receives target truth
or candidate adjudication labels, and no candidate-label digest is computed
on-the-fly before scoring.

### Stage 0 — prior independent target-truth freeze

The owner/independent reviewer freezes the seven-category target labels before
candidate generation using `freeze_target_truth(target_labels, output_path)`.
It writes canonical private JSON (no newline) so file digest equals canonical
label-content digest, and returns that digest. Only the digest is passed to
Stage A; target-label contents/path are never passed to candidate generation.

### Stage A — candidate generation and candidate freeze

**A1 candidate generation:** `run_candidate_stage(...)` requires the frozen
sample/registration digests, `expected_target_labels_sha256` (mandatory digest
only), and candidate artifact paths. It accepts no target labels, candidate
labels or blinding key. It authenticates all frozen inputs, executes the two
preregistered deterministic candidate runs with the frozen runner, and requires
both to be `PASS` with identical outcomes and ledger. A `TRUNCATED`,
`BUDGET_EXCEEDED`, `FAILED` or mismatched run writes no accepted candidate
artifacts and cannot be promoted. On success it freezes:

- candidate outcomes artifact (`.json`, `0600`, exclusive);
- candidate ledger artifact (`.json`, `0600`, exclusive);
- candidate-stage receipt containing deterministic run flag, target-truth
  digest, frozen input pins, configuration, candidate outcomes/ledger digests,
  M0 context counts and candidate-stage computational time/RSS/payload/scratch.
  Candidate compute accounting includes outcome/ledger serialization
  (`artifact_serialization_included=true`); the final receipt is written last
  and guarded. Incomplete artifacts without a valid final PASS receipt cannot be
  accepted, and Stage C rejects any non-PASS/truncated stage receipt.

**A2 blinded packet freeze:** `freeze_blinded_packet(...)` authenticates the
candidate-stage receipt/outcomes/ledger against externally supplied digests and
uses the private blinding key only after candidate results are frozen. It writes:

- blinded packet artifact: shuffled opaque rows only (`blinded_id`,
  target_ordinal, candidate URL, payload digest, source locators), no method,
  reason, proposed class, temporal state, score or row sequence;
- scorer-private mapping artifact: opaque-ID mapping to ledger index/row digest
  and ledger canonical digest (private, never given to reviewers);
- candidate-freeze receipt with digests of outcomes, ledger, packet and mapping.

**Key custody and private mapping:** blinding key is at least 16 bytes, generated
and held only by the owner/scorer or designated private custody; it is never in
candidate or adjudication receipts/public output. Blinding mapping is retained
privately for scoring only and can be kept in an owner-only private store; if
the key is destroyed after freeze/scoring, the private mapping still permits
scoring integrity checks. Reviewers receive only the blinded packet file/digest.
If key/mapping exposure is suspected, discard the packet/mapping and restart
Stage A2 with a new key; do not reuse compromised IDs.

### Stage B — independent adjudication (time excluded from compute caps)

1. Reviewer consumes only `load_blinded_packet(blinded_packet_path,
   expected_blinded_packet_sha256)`, which authenticates packet bytes before
   parsing and accepts only the blinded row schema.
2. Reviewer assigns each opaque row one of `supported`, `contradicted` or
   `unknown-unadjudicated` from frozen raw evidence; unadjudicated is explicit.
3. `freeze_candidate_adjudication(...)` authenticates the packet digest, requires
   labels to cover exactly all blinded rows with valid values, and writes
   canonical private label JSON (file digest equals canonical labels digest).
4. Only that frozen candidate-label digest plus blinded packet digest goes to
   Stage C. Adjudication is an external human/reviewer interval; its wall time is
   not charged to the 1,200 s computational limit or RSS guard. Stage A receipt
   records candidate computation time; Stage C subtracts it from the total
   computational wall allowance.

### Stage C — authenticated scoring and privacy-safe output

`run_scoring_stage(...)` requires **mandatory externally established digests**
for sample, registration, candidate-stage receipt, candidate outcomes, ledger,
blinded packet, private mapping, target labels and candidate labels (no optional
digests). Before parsing any scoring artifact, it reads and authenticates all
artifact bytes into immutable buffers; digest mismatch fails before parse. It
re-authenticates frozen workspace/sample inputs and checks:

- candidate-stage receipt is `PASS`, deterministic two runs, matching frozen
  configuration/input pins/target-truth digest/outcomes and ledger digests;
- target labels match external digest and cover verified targets completely;
- candidate labels match external digest and cover exactly all blinded packet
  rows; malformed/missing/extra labels rejected;
- mapping covers exact packet row IDs, ledger indices/row digests match ledger,
  and mapping ledger digest matches canonical ledger;
- outcomes contain complete fields, cover all target/method pairs via scorer,
  and contain no `not_evaluated`; truncated/failed candidate evidence rejected;
- blinded/private mapping digest checks bind ledger, packet and labels;
- remaining computational wall = 1,200 s minus candidate-stage compute time
  (adjudication excluded); RSS/payload/scratch limits remain enforced; private
  failure receipt written on guard failure;
- aggregate output contains no target strings, URLs, payload digests, locators,
  sample IDs, blinded IDs, labels, mapping or candidate entries. Optional
  `aggregate_output_path` writes private `0600` JSON and returns its digest; only
  independently reviewed aggregate fields may be published.

## 6. Negative-control and metric semantics

Metrics remain separated: target-level by method/stratum; occurrence-weighted
with largest-target share and leave-largest-target-out; page impact using every
originally missing reference on affected pages; candidate precision/FDP with
Wilson 95% intervals and adjudication coverage; policy-tier violations; M0
context summary.

Negative controls use only independently frozen target labels:

- `no-evidence` = **confirmed absence of evidence**;
- `ambiguous/conflicting` = **ambiguity/conflicting evidence**.

The two categories are reported separately in `truth_categories` and
`by_truth_label`, with confirmed/inferred false positives and abstentions counted.
Negative-control FPR requires independent negative truth; S7/S8 stratum
membership is only a non-truth `stratum_slices` audit view and never
automatically produces a false positive. Tests cover an independently positive
S7 target, S7 ambiguous target, S8 no-evidence target and S8 unknown target.

## 7. Tests and local results

```text
PYTHONPATH=tests python3 -B -m unittest -v test_recovery_study_phase2
Ran 14 tests in 1.145 s — OK
elapsed=1.38 s, user=1.12 s, sys=0.09 s, maxrss_kib=42,072, exit=0

PYTHONPATH=tests python3 -B -m unittest test_recovery_study_phase2 test_recovery_study_trial
Ran 26 tests in 3.066 s — OK
elapsed=3.30 s, user=1.58 s, sys=0.21 s, maxrss_kib=67,376, exit=0
```

Covered: frozen config/plan/budgets; authenticated file read/parse same-buffer
and tamper rejection; mandatory sample/registration/baseline/config pins;
immutable verified-input capability and runner gate; sample/adapter mapping;
M0 cross-context conflict/single-context/overflow; M1 exact, M2 observation-only
and dated alias, M3 payload/real-hint abstention, M4 contextual, withheld
projection; 200-target 2,000-row deterministic truncation and Stage A rejects
truncated run with no artifacts; staged A/B/C successful flow with opaque packet,
mapping, frozen labels, external digest pins, privacy-safe aggregate; missing
labels, wrong digests, tampered mapping, truncated receipt, exhausted compute
allowance and scoring budget failure reject/stop as required; negative-control
truth categories; synthetic combined harness phase failures. Frozen Phase 1's
12 tests were rerun unchanged and all passed.

## 8. Limitations for independent review

1. Test-only implementation; no production CLI/UI/service integration. No real
   sample, labels, truth packets, aliases, payload hints or adjudication labels
   were opened or created.
2. Stage A/B/C functions are Python APIs with artifact files, not yet a locked
   owner terminal wrapper; independent review should approve exact invocation
   scripts, paths, permissions and key custody before any real run.
3. Blinding key and private mapping remain sensitive; packet rows contain
   private URLs/digests/locators. Only aggregate output is publishable after
   disclosure review. Mapping/key loss or exposure invalidates blinding.
4. Frozen M3 rejects real non-synthetic payload hints; M2 dated evidence may be
   absent from raw TAR payloads. Both abstain honestly; no method change is made.
5. M0 target union rule and adapter remain subject to independent approval.
6. Stage C operating-system/process isolation and external watchdog invocation
   require separate review; tests inject guard failures and verify phase/receipt
   behavior, not a full 20-minute wall/RSS stress trial.
7. Scorer/public aggregate tests cover synthetic data; no claim of
   collection-wide recall, visual fidelity or temporal validity beyond evidence.

## 9. Acceptance criteria for independent review

1. Frozen Phase 0 sample/registration and Phase 1 methods/plan unchanged;
   `frozen_configuration()` verifies published fingerprints and plan commit.
2. Same-buffer authentication: authenticated bytes cannot change between hash
   and parse; mandatory sample/registration/baseline/config pins verified;
   unverified runner inputs rejected.
3. Blinding: opaque keyed IDs, shuffled packet order, scorer-private mapping
   bound to ledger, no method/score/ranking/sequential IDs in reviewer packet;
   sequential/incomplete labels rejected; key custody and private mapping
   retention documented.
4. Staged protocol: Stage A has no truth/label/key inputs, requires prior
   target-truth digest, runs two deterministic PASS runs, rejects
   truncated/failed/mismatched runs without accepted artifacts; Stage B consumes
   only blinded packet and freezes complete labels; Stage C requires all external
   digests, authenticates all bytes before parse/scoring, rejects inconsistent
   evidence, subtracts prior compute time and excludes adjudication time.
5. Negative controls distinguish confirmed absence of evidence (`no-evidence`)
   from ambiguity (`ambiguous/conflicting`); S7/S8 are slices only.
6. Metrics/resource: target/occurrence/largest-target/page/candidate/negative/
   policy metrics with denominators, privacy sanitisation, deterministic cutoff,
   guards/failure receipts and tests pass locally and in hosted Ubuntu 26.04 CI.
7. Separate explicit owner approval remains required before any real-sample
   execution.
