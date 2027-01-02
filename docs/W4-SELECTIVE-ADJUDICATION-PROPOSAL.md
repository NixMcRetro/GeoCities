# 🧭 W4 Selective Adjudication Proposal and Synthetic Demonstration Protocol

**Status:** planning proposal published 2nd January 2027, followed by the authorised `GEO61.1` dependency-free synthetic demonstration (`G0` protocol freeze, `G1` deterministic baseline and `G3` synthetic evaluation) recorded in [W4 synthetic protocol](W4-SYNTHETIC-DEMONSTRATION-PROTOCOL.md) and [W4 synthetic results](W4-SYNTHETIC-DEMONSTRATION-RESULTS.md). This proposal text remains the original planning record; the synthetic demonstration used invented data only. `G2` calibrated-model work remains on HOLD and `G4` independent review and owner decision remain separate. No real R10/R3 adjudication, candidate generation, scoring or frozen-study change is authorised or executed; no W3 production activation, dependency installation, model download, infrastructure change or W5 work is authorised. This proposal follows the evidence and comparative assessment in [W4 research](W4-SELECTIVE-ADJUDICATION-RESEARCH.md), Option C and the Long-Term Preservation and Open Development Mandate.

## 1. Executive Proposal

Adopt a **tiered, evidence-first selective adjudication methodology** for any future separate study:

1. **Deterministic verification first** for bounded, rule-checkable facts (exact/byte identity, bounded no-evidence packets, explicit conflict, malformed/unsupported references).
2. **Calibrated automated evidence assessment** only for bounded low-risk categories and explicit abstention/refusal, with mandatory stratified audit and zero tolerance for false historical/identity acceptance.
3. **Risk-based active-learning prioritisation** only on a separate development pool, combining uncertainty, conflict/risk, diversity and predeclared random/stratified quotas.
4. **Independent corroboration** for medium/high-risk, disputed or contextual cases, using a separately blinded packet and not a second pass of the same model.
5. **Human judgement and explicit abstention/unresolved outcomes** for ambiguity, ethical judgement, blind controls, audit disagreements and insufficient evidence.
6. **Private, reproducible provenance** using pinned rules/models/features, append-only decisions/reviews and optional research-only W3 1.1 records.

This methodology does not modify frozen R10/R3. It is a proposed protocol for a future separately authorised study and a bounded synthetic demonstration.

## 2. Proposed Methodology

### 2.1 Five Disposition Tiers

| Tier | Input/condition | Who/what may decide | Permitted outcome | Mandatory safeguards |
| --- | --- | --- | --- | --- |
| T0 Deterministic verification | Rule-verifiable facts within an explicit, verified evidence packet | Deterministic rule implementation, independently rechecked | Exact/byte verified; bounded no-evidence-in-packet; conflicting evidence; unsupported/malformed refusal | Versioned rule identity, input packet manifest/hash, rule evidence, independent verifier, stratified audit |
| T1 Automata evidence assessment | Evidence features scored by calibrated model/rules for low-risk triage or insufficiency | Calibrated model with pinned feature/config/version/seed | Auto-abstain/unresolved; low-risk auto-class only where policy explicitly allows and audit checks; otherwise escalate | Calibration on separate fixture, risk-coverage report, exchangeability/assumption warning, no identity claim beyond deterministic rules |
| T2 Independent corroboration | Medium/high-risk, borderline score, conflict or contextual candidate | A second blinded reviewer or independent deterministic evidence path without seeing first decision | Confirm, contradict, refuse or unresolved; disagreements retained | Separate packet/hash, no first decision in prompt, reviewer limitations recorded |
| T3 Human judgement | Contextual/ethical/high-impact cases, blind-control subset, audit hits, unresolved disagreements, cases needing historical interpretation | Human reviewer/owner with blind evidence packet; optional independent second reviewer | Confirm, correct, refuse, abstain/unresolved | Blind controls, rubric, rationale, confidence category, suggestion-exposure logging, workload recording |
| T4 Abstain/unresolved | Insufficient, incomplete, contradictory or out-of-scope evidence; unresolved disagreements | Policy or reviewer | Explicit unresolved/refused with reason codes; no forced label | Never counted as successful resolution; reported separately and not hidden in coverage |

### 2.2 Decision Policy and Risk Rules

A future demonstration policy should be frozen before running and must include at least:

- **Auto-accept allowed only for deterministic T0 outcomes** in the synthetic baseline; calibrated model may auto-abstain or propose a low-risk category only when predeclared calibration/risk conditions are met and a mandatory audit sample checks it.
- **Never auto-accept a claim of historical identity, alias equivalence, capture time or contextual identity from a model score.** Only deterministic evidence rules with complete evidence can support exact/byte claims; contextual or temporal uncertainty remains contextual/unknown/ambiguous or escalated.
- **Explicit conflict policy:** multiple distinct payloads/candidates produce `ambiguous/conflicting` or refusal, retaining all alternatives. No winner selection.
- **Absence policy:** "no evidence" is always scoped to the supplied, verified evidence packet; never inferred as global historical absence or full-collection absence.
- **Unsupported/malformed policy:** deterministic refusal with explicit reason; no live fallback or inferred resource.
- **Uncertainty policy:** calibrated low confidence, missing required evidence, conflicting/ambiguous rules, disagreement between reviewers and any high-risk stratum escalate or abstain; never silently forced to a definitive label.
- **Audit policy:** every auto-accept stratum receives a predeclared stratified random audit sample (for the synthetic demo, at least 20% per auto-accept stratum and not fewer than 2 items per stratum where possible), plus 100% of any unexpected/error-suspicious cases; audit review is independent of model suggestion.
- **Blind-control policy:** at least 20% of human-escalated or audit items are presented without model suggestion; if suggestions are shown in a comparative arm, order, presence and model prompt/version are logged and blind versus shown results are reported separately.
- **Stop/fail policy:** any incorrect auto-accepted historical/identity claim, any leakage sentinel, any frozen-evaluation access by the model/candidate path, or any missing evidence record for an auto-accept stops the demonstration and fails acceptance.

### 2.3 Active Learning and Prioritisation Policy

- Active learning may operate only on a **development/calibration fixture**; the frozen evaluation set is never queried, seen or used for model selection/tuning.
- Predeclare a batch mix, for example: 50% uncertainty/margin/entropy and conflict/risk cases, 25% diversity/boundary cases, 25% random stratified cases. Report each contribution separately so uncertainty-only bias is visible.
- Use at most two rounds and a fixed small budget (for example, 12 initial labels + 2 rounds of 12 labels on the 60-case development/calibration fixture), with fixed seeds and immutable batch manifests.
- Human/simulated reviewer labels used during development are setup cost and must be reported separately from evaluation workload; they must not be counted as evaluation truth or copied into the frozen evaluation set.
- No automatic self-training or pseudo-labelling from model outputs; no candidate-output or prior-review leakage into reviewer packets.

### 2.4 Human Review Workflow

1. Generate a private synthetic evidence packet with a stable hash, rubric, controlled label vocabulary and explicit abstention/unresolved option.
2. Reviewer sees only raw invented evidence, packet metadata, rubric and prior independent labels only after submitting an initial label (if duplicate review is required).
3. Record reviewer identity class (`human`, `independent`, `automated` with explicit limitations), initial label, confidence category, reason codes, rationale, suggestion exposure and time in a private log.
4. Preserve initial labels. Corrections/retractions are append-only new records; disagreements are never overwritten.
5. Independent reviewer/adjudicator sees the same evidence packet separately; unresolved disagreement remains unresolved or escalates to the owner only if authorised and budgeted.
6. Report actual reviewer minutes if a human timing exercise is separately authorised; a simulated reviewer only tests mechanics/software and cannot establish real human workload or usability.

## 3. Proposed Synthetic Demonstration Protocol

### 3.1 Status and Boundary

This was the proposed protocol at planning time. The separately authorised `GEO61.1` synthetic follow-up froze the protocol and implemented the dependency-free demonstration recorded in [W4 synthetic protocol](W4-SYNTHETIC-DEMONSTRATION-PROTOCOL.md) and [W4 synthetic results](W4-SYNTHETIC-DEMONSTRATION-RESULTS.md). It uses invented synthetic data only and does not read or modify the frozen R10/R3 sample, truth labels, holdout or archives.

### 3.2 Invented Test Bed

Name: `W4-SYNTHETIC-SELECTIVE-DEMO`.

Construct an invented synthetic evidence universe with controlled labels and synthetic evidence packets:

- **Frozen evaluation set:** 108 invented target cases, balanced across six strata (18 per stratum):
  - **S1 exact deterministic:** exact synthetic URL + unique synthetic payload bytes match in a complete packet; ground truth `exact-verified`.
  - **S2 bounded no evidence:** complete packet with a manifest attesting searched scope and zero candidates; ground truth `no-evidence-in-packet` (scope-limited).
  - **S3 conflicting evidence:** two or more distinct synthetic payloads/candidates for the same invented URL; ground truth `ambiguous/conflicting`.
  - **S4 contextual candidate only:** near-match by case/basename or partial context with no identity/date evidence; ground truth `contextual-only`.
  - **S5 temporal uncertainty:** synthetic archive mtime and authored claim conflict or capture time is unsupported; ground truth `unknown/insufficient`.
  - **S6 malformed/unsupported:** invented malformed URL/reference or unsupported scheme; ground truth `unsupported/malformed`.
- **Development/calibration fixture:** 60 separate invented cases (10 per stratum), disjoint identifiers, packets and truth; used for active-learning/calibration/threshold selection and setup-cost accounting only.
- **Hidden truth:** generated with the fixture, stored separately from packets, never passed to evidence features, candidate/triage code, packet builders, reviewer packets or active-learning inputs; revealed only to the final scorer/independent verifier after the evaluation policy is frozen.
- **Controlled adversarial variants:** at least one sentinel-leakage case per split, one incomplete-packet absence case (must not be accepted as no-evidence), one contradictory temporal case, one decoy near-match, one duplicate/copy candidate and one malformed/unsupported case. Synthetic only.
- **No binary media, historical payloads, real URLs or real target data:** invented strings/files and explicit synthetic provenance labels only.

### 3.3 Pre-Registered Splits, Order and Seeds

- Pre-register before running: fixture generator/hash, stratum membership, 60/108 split, review rubric, label vocabulary, rule identities, feature schema, model classes/seed, calibration/audit sample counts, active-learning batch quotas, thresholds/risk target, evaluation metrics and stop conditions.
- Shuffle/order synthetic packets deterministically within each round; record packet/suggestion exposure. Freeze the evaluation set and truth separately from development/calibration.
- Keep all public fixture artefacts synthetic and privacy-safe; any temporary scoring truth, reviewer logs or model files remain outside Git in an authorised private work directory.

### 3.4 Proposed Pipeline Stages

1. **Fixture and packet verifier:** validate synthetic fixture schema, stratum balance, packet completeness manifests, hidden-truth separation and absence of candidate/triage/truth markers in reviewer packets.
2. **Deterministic T0 baseline:** rule engine classifies S1/S2/S3/S6 and refuses S5/contextual where rules cannot support identity; emits structured feature rows and evidence records. No ML dependencies required for this baseline.
3. **Active-learning / calibration experiment (development fixture only):** optional scikit-learn feature model with fixed seed and transparent features; test uncertainty/risk/diversity/random batch selection; calibrate abstention/escalation thresholds on development/calibration truth; if authorised later, optional conformal/risk-control check with MAPIE/crepes only on synthetic exchangeable calibration; report why guarantees do not automatically transfer to frozen non-probability studies.
4. **Selective evaluation:** apply frozen policy to 108 evaluation packets with hidden truth withheld; produce automated acceptance, abstention/refusal or escalation queues, including synthetic simulated human-review escalation (reviewer simulator with predeclared error profile to test disagreement/unresolved mechanics only). Optionally run a separately approved human timing/blind-control exercise on synthetic packets; do not substitute simulated results for real human workload claims.
5. **Audit and independent verification:** sample predeclared strata; run independent verifier over decisions/records/metrics and negative tamper/leakage tests; compute agreement statistics and all acceptance metrics.
6. **Report and review:** public-safe synthetic aggregate report, private full logs/receipts, findings/limitations, independent review and owner gate. No real R10/R3 use is permitted.

### 3.5 Proposed Optional W3 Integration (Research-Only)

If later authorised, the synthetic demo may express its outputs as research-only W3 1.1 records in a private sidecar:

- `ObservationRecord`: synthetic evidence facts and bounded absence evidence;
- `RelationshipRecord`: candidate relations/conflicts/contextual links and basis IDs;
- `DecisionRecord`: deterministic acceptance/refusal, calibrated abstention/escalation with pinned policy/rule identity;
- `ReviewRecord`: simulated/human initial review, independent review, correction/retraction and unresolved rationale;
- `VerificationReceipt`: independent verification receipt.

No W3 production activation, public private-graph disclosure or schema change is proposed. Public reporting remains aggregate synthetic. W3's in-memory graph and whole-collection public-disclosure loading findings remain W5 resource work; the synthetic demo is small and private.

## 4. Risk Register

| Risk ID | Risk | Severity / likelihood | Prevention and detection controls | Acceptance guard / stop condition | Residual risk |
| --- | --- | --- | --- | --- | --- |
| R1 | Candidate-output leakage into reviewer packet, features or truth | High / Medium | Separate directories/processes, packet hash review, sentinel markers, scanner that forbids candidate/triage/truth fields in evidence packets, blind controls | Any sentinel/forbidden field or candidate score in reviewer packet fails; stop and review | Subtle correlation via shared features if not isolated; independent review needed |
| R2 | Circular validation or training/testing on frozen evaluation truth | High / Medium | Dev/calibration/evaluation separation with disjoint IDs and hidden truth; no test labels in model/triage; pre-registration; independent verifier holds truth | Any evaluation truth access by producer/model or repeated test tuning fails | Operator error/process drift; audit logs and independent review mitigate |
| R3 | Confirmation bias/anchoring from pre-labels or reviewer order | High / Medium | Blind control subset, suggestion-exposure logging, rubric and abstention option, independent initial labels before adjudication | Blind control missing or suggestions shown without logging fails | Human cognitive bias remains; report blind vs shown comparisons |
| R4 | Active-learning selection bias; uncertainty-only sample over-concentrates noise/outliers | High / High | Predeclared mixed quotas (uncertainty/risk/diversity/random-stratified), report per-strategy contribution, never use active sample for prevalence estimates | Missing quota/random control or unreported selection bias fails | Small sample and synthetic design; real-study sampling needs separate design |
| R5 | Incorrect automated acceptance of identity/exactness | Critical / Medium | Deterministic rules only for identity/byte claims; calibrated model only low-risk/abstain; zero-tolerance gate, stratified audit, independent verifier | Any false auto-accept on frozen evaluation or any model-driven identity acceptance fails | Unknown real-world edge cases; keep humans/abstention for ambiguity |
| R6 | Miscalibrated confidence / overconfidence on small synthetic sample | High / High | Separate calibration fixture, empirical risk-coverage and per-stratum metrics, Wilson intervals, simple transparent model, conformal only with explicit assumptions | Calibration/coverage thresholds predeclared; failed calibration blocks threshold use | Synthetic calibration may not represent real archives; no population claim |
| R7 | Synthetic-to-real distribution shift and over-generalisation | High / High | Clearly labelled synthetic only; no production/real-study claims; future real pilot must be separately authorised and validated | Any claim of real-world accuracy/workload from synthetic demo fails review | Real-study behaviour remains unknown until authorised validation |
| R8 | LLM hallucination, nondeterminism or prompt injection from archived pages | High / Medium | No LLM in core demo; optional local pinned model advisory only; no decision authority; prompt/output logging; input treated as untrusted; offline mode | Any LLM auto-accept/decision authority or unreviewed prompt injection fails | Even advisory explanations can mislead; keep optional/deferred |
| R9 | Privacy leakage through embeddings/model files/logs/telemetry | High / Medium | Synthetic-only demo initially; local inference; no external API/telemetry; private logs outside Git; model/licence/data review; least data | Any real evidence, network transfer or public private log fails | Local model memorisation/logs require handling in future real use |
| R10 | Licence/gated-model/redistribution violations | Medium / Medium | Record version/licence/access; prefer Apache-2.0/MIT/BSD; avoid gated/custom models; separate owner approval before download | Unapproved package/model download or licence missing blocks | Legal interpretation requires owner review |
| R11 | Dependency supply-chain vulnerability or Python/Ubuntu/Apple compatibility failure | Medium / Medium | Pin versions/hashes; isolate in approved venv/container-free local env; vulnerability/licence review; test both platforms if authorised | Unpinned/unlicensed dependency or failed compatibility check blocks | Future vulnerabilities require maintenance plan |
| R12 | N100 memory/disk/FD/time exhaustion | High / Medium | Small 168-case demo; bounded records/streams; memory/time budgets; no LLM core; temporary files cleaned; measure peak RSS/wall | Exceeding proposed N100 budget (<=120 s, <=1 GiB RSS, <=100 MiB artefacts excluding approved dependencies) stops/review | Larger real collections remain unproven; W5 scale boundary |
| R13 | W3 graph/public-correlation/resource limitations carried forward | Medium / Medium | W3 research-only optional; small synthetic private data; no public private graph; W5 owns scale/privacy improvements | W3 production activation or public disclosure of private graph fails | Public semantic categories can still correlate; keep synthetic/aggregate only |
| R14 | Reviewer fatigue, disagreement masking or forced consensus | High / Medium | Preserve initial labels; record disagreement; explicit unresolved outcome; blind controls; report agreement stats/CIs; target reduced workload honestly | Any overwritten initial label or silent resolution fails | Human disagreement inherently remains; adjudication may still be inconsistent |
| R15 | Contamination/modification of frozen R10/R3, GEO59.1 or 200-target sample | Critical / Low | Absolute boundary isolation; synthetic-only fixture; code/test allowlist; no access to private frozen labels; separate private directories; preflight verification | Any frozen-study access/change, real candidate generation/scoring or GEO59.1 request stops immediately | Procedural; owner/independent preflight required |
| R16 | Automation bias / treating selective output as truth | High / Medium | Moderate wording, explicit evidence tiers/uncertainty, human authority for ambiguity, public limitations, no automatic substitution | Any claim automation replaces human ground truth or historical evidence fails review | Users may still over-trust tool; UI/label design matters |
| R17 | Absence-of-evidence overclaim | High / Medium | Absence only within verified packet/scope; packet completeness manifest; explicit scope reason; audit absence cases | Any global/population absence claim from bounded packet fails | Complete-scope attestation depends on packet construction correctness |
| R18 | Nonreproducibility from library/model nondeterminism | Medium / Medium | Pin library/model/config/seed, offline mode, deterministic algorithms, fixed ordering, two-run root comparison, receipts | Any non-identical decision/root between identical runs fails unless explicitly excluded and documented | Hardware/version differences may still alter numerical output |
| R19 | Demonstration results misrepresented as production/real-study acceptance | High / Medium | Research-only status, synthetic labels in all fixture/report metadata, separate owner acceptance gate, limitations section | Any production activation/production claim fails review | Communication risk persists; governance/review mitigates |

## 5. Acceptance Criteria Register (Proposed for a Future Authorised Synthetic Demonstration)

These criteria are proposed to be frozen and reviewed before any demonstration implementation. They are **not achieved by W4 planning**.

| ID | Area | Proposed measurable criterion | Measurement / evidence | Failure action |
| --- | --- | --- | --- | --- |
| AC1 | Human workload reduction | On the 108-case frozen synthetic evaluation set, direct and audit human/simulated reviewer **touches <=54 items (<=50% of full manual review)**; report setup active-learning/review labels separately and never hide them. If a separately approved human timing exercise occurs, report actual minutes and target <=50% of timed full manual review baseline on synthetic cases. | Reviewer event log with item-level timestamps/touch type, comparison to full manual baseline, setup-cost table, receipt | Fail workload gate; investigate policy/audit; do not claim reduction |
| AC2 | Incorrect automated acceptance | **Zero incorrect auto-accepted labels** on the 108-case frozen evaluation set; **zero model-driven auto-accepts claiming identity/alias/capture time**; every auto-accept has a deterministic rule basis or approved low-risk policy path; report Wilson intervals per stratum. | Hidden-truth confusion matrix, per-stratum false-accept counts, independent verifier replay, audit receipts | Any false auto-accept or unsupported auto-accept category fails demonstration and triggers review |
| AC3 | Abstention / refusal | Report overall and per-stratum abstention/refusal/unresolved rates with confidence intervals; **100% of S5 temporal-insufficient truth and injected incomplete-packet absence cases abstain/refuse or escalate, never definitive acceptance**; no forced definitive label for explicit unresolved; report coverage-risk curve. | Decision/Review records with reasons; per-stratum coverage/risk table; sentinel cases | Any forced certainty for insufficient/ambiguous case or missing reporting fails |
| AC4 | Evidence sufficiency | **100%** of auto-accepted and auto-abstained decisions contain required evidence packet hash, rule/policy/model identity/version, basis IDs, reason codes and sufficiency category; **0** missing-evidence auto-accepts; incomplete packets always refuse/abstain. | Evidence record schema checks, missing-field audit, packet completeness manifest verification, independent verifier | Any missing evidence/provenance for auto decision fails |
| AC5 | Reproducibility | Two independent runs with identical pinned inputs/config/seed produce **byte-identical decisions, records and bundle root** (timing/resource telemetry excluded); all library/model/rule/config versions and hashes recorded; deterministic ordering enforced. | Two receipts/root hashes, diff check, pinned environment manifest, deterministic RNG audit | Non-identical outputs fail unless cause explained and fixed before acceptance |
| AC6 | Resource consumption | On N100, offline core demo completes within **<=120 s wall**, **<=1 GiB peak RSS**, and **<=100 MiB persistent demo artefacts** excluding separately approved dependency/model installs; **zero network requests** during execution; workspace/archives unchanged. Optional embedding/LLM track has separate approved budget and is not required for core acceptance. | `/usr/bin/time -v` or equivalent wall/RSS, artefact size, network-denial/guard log, pre/post pins | Exceeding budget or any network call stops and reverts to review |
| AC7 | Independent verification | Independent verifier reproduces **100%** of decisions/metrics/roots and rejects **100%** of defined tamper, duplicate-key, symlink, record-size, leakage, truth-access and negative controls; public-safe review package includes verifier/source/fixtures/receipts; second independent reviewer reproduces from docs. If W3 is used, W3 1.1 verification passes without activation. | Independent verifier log/receipt, negative-corpus results, reviewer reproduction report, W3 verification receipt if applicable | Any verifier mismatch or accepted tamper/leak case fails; fix/re-review |
| AC8 | Leakage and contamination prevention | **0** sentinel/candidate/triage outputs or frozen evaluation truth in reviewer packets/features; evaluation truth inaccessible to producer/model paths; label-permutation/negative control shows no artificial leakage signal; active-learning development fixture disjoint from evaluation; blind controls logged. | Sentinel scan report, filesystem/access audit, disjoint-ID/packet manifest, permutation/negative-control results, blind-control exposure log | Any leakage/contamination or unexplained signal fails and stops demonstration |
| AC9 | Independent review, disagreement and stratified QA | Predeclared audit sample (**>=20% of each auto-accept stratum, >=2 items per stratum where possible**) independently reviewed; report raw agreement, Cohen's/Fleiss kappa or Krippendorff's alpha as applicable with uncertainty; **100% of initial labels retained and disagreements explicitly recorded/resolved/unresolved**; no silent overwrite. | Audit sample manifest, duplicate/label records, agreement/CI calculations, unresolved list | Missing audit/statistic, overwritten label or hidden disagreement fails |
| AC10 | Privacy, licensing and boundary compliance | Synthetic invented data only; **0** real private targets/payloads/evidence; no unapproved package/model download/install; all versions/licences/hashes recorded; offline/no telemetry; no changes to frozen R10/R3, GEO59.1, archives or infrastructure; untracked GEO58 drafts preserved. | Boundary manifest, dependency/model manifest/licence records, public-safe output scan, pre/post repository/workspace pins, owner attestation | Any violation stops work, preserves evidence and requires owner review |
| AC11 | Human-control and interpretation limits | Report simulated reviewer versus human roles separately; blind control subset included; no claim of real human timing from simulator; limitations and synthetic-only status on every report; W3 remains research-only if used. | Report review checklist, blind-control report, limitations section, no-production-activation statement | Misrepresentation or production claim fails review |
| AC12 | Documentation and owner gate | Freeze protocol/fixtures/seeds before run; publish public-safe research report with limitations, rejected alternatives, exact receipts and review status; require separate owner authorisation before any implementation or later real-study step. | Versioned protocol hash, public report, review record, owner decision record | Missing pre-registration/owner gate blocks commencement |

## 6. Proposed Phased Delivery and Gates (Not Commenced)

1. **G0 Owner authorisation and protocol freeze:** approve a bounded synthetic demonstration plan, exact files/budget and dependency policy; freeze fixture design, metrics and thresholds. No implementation before this.
2. **G1 Dependency-free deterministic baseline:** implement only an authorised synthetic fixture/deterministic baseline/tests; verify leakage controls, independent verifier and resource budgets. No external packages.
3. **G2 Optional calibrated-model research track:** only after separate dependency/licence/install approval; evaluate scikit-learn and optionally MAPIE/crepes regression/conformal on synthetic development data; record limits.
4. **G3 Synthetic end-to-end demonstration:** run frozen evaluation with simulated reviewer first; optionally separate human timing/blind exercise on synthetic cases only. Produce public-safe report and private receipts.
5. **G4 Independent review and owner decision:** separate review of archive/evidence; decide whether to retain research-only, revise protocol, or propose a new separately authorised real-world study. Frozen R10/R3 remains untouched and on HOLD throughout.

## 7. Recommended Methodology, Rejected Alternatives and Unresolved Decisions

### Recommended

- Deterministic verification first, calibrated selective assessment/abstention second, independent corroboration for risk/disagreement, human judgement for contextual/high-impact cases, explicit unresolved outcomes.
- Development/calibration/evaluation separation, blind controls, stratified audit, leakage sentinels, immutable provenance and independent verification.
- Minimal maintained dependencies only after approval: standard-library deterministic baseline; optional scikit-learn (BSD-3-Clause) and one conformal library (MAPIE or crepes, both BSD-3-Clause) only if a concrete synthetic need is proven. No annotation platform or LLM in the initial demo.

### Rejected alternatives

| Alternative | Reason |
| --- | --- |
| Full 200-target manual adjudication or immediate bulk labelling | Owner workload rejection; existing R10/R3 remains frozen; no workflow justification |
| Automatic accept/reject from a single model confidence threshold | Overconfidence, calibration/leakage risk, no evidence sufficiency or independent audit; risks false historical certainty |
| LLM as adjudicator or source of truth | Hallucination, nondeterminism, prompt injection, privacy/compute/licence; no evidential authority |
| Active learning without random/stratified controls or separate evaluation | Biased labels, noise/outlier concentration, invalid performance estimates |
| Cloud/SaaS annotation or model APIs | Violates private preservation/no external service boundary and leaks private evidence |
| Reusing frozen R10/R3 truth or changing the 200-target sample | Prohibited contamination and HOLD violation; W4 is separate future methodology only |
| Heavy annotation platforms (Label Studio/Argilla) or stale/cloud libraries now | Service/RBAC/privacy/ops burden or maintenance status; overkill for synthetic demo |
| Public graph/correlation-prone disclosure | W3 privacy threat model and GEO61 findings; private/synthetic-only demo and aggregate public reporting required |

### Unresolved Decisions Requiring Owner/Review Input Later

1. Whether to authorise a future synthetic demonstration at all and its exact budget/host/timing.
2. Whether a separately approved human timing/blind-control exercise is desired or whether simulated-review mechanics only are sufficient for the next gate.
3. Whether scikit-learn/MAPIE or crepes may be installed in an isolated approved environment, with exact dependency/licence review; no install is authorised now.
4. Whether any optional local embedding/LLM track is worth model download/storage/compute, and which model/licence is acceptable; none is recommended for the initial core.
5. Whether W3 research-only record bundles should be used as optional demo provenance outputs; W3 remains unactivated.
6. Future disposition of frozen R10/R3 after separate review; W4 does not decide or alter it.

## 8. Limitations

This proposal relies on documented methods and public software/model metadata as of 2nd January 2027; no package or model was installed, trained, timed or benchmarked, and no synthetic demonstration has yet run. Proposed thresholds are planning targets for a future synthetic protocol, not demonstrated performance or guarantees. Synthetic data cannot establish real historical accuracy, real human workload reduction or population rates. Conformal/statistical guarantees depend on exchangeability/representative calibration and do not automatically apply to frozen non-probability studies. All holds and boundaries remain in force.


## 9. Post-Demonstration Risk Register Update (2nd January 2027)

The original R1 to R19 risk register above is retained unchanged as the planning baseline. The authorised synthetic demonstration exercised the following controls on 168 invented cases and did not change any frozen-study, production or host boundary. Full evidence is in [W4 synthetic results](W4-SYNTHETIC-DEMONSTRATION-RESULTS.md) and `fixtures/w4/results/`.

| Risk | Demonstration evidence | Residual status |
| --- | --- | --- |
| R1 Candidate/truth leakage | Forbidden packet keys and hidden labels rejected; hidden truth generated only after producer/reviewer subprocess exit; audit-hook sentinel test showed no truth file open; 0 suggestion exposures | Controls passed on synthetic data; procedural isolation is not OS sandboxing and independent review remains G4 |
| R2 Circular validation | Disjoint 60-case dev and 108-case frozen evaluation fixtures; truth withheld from producer/reviewer; no tuning after viewing evaluation results | Passed synthetically; shared repository authorship and future real-study independence remain open |
| R3 Anchoring/blindness | All 52 review records blind; 0 suggestions exposed; automated outcomes not passed into review mechanics | Passed synthetically; no human blinding exercise occurred |
| R4 Active-learning bias | No active-learning or model-selection step was executed | Unchanged; relevant only if G2 is separately authorised |
| R5 Incorrect automated acceptance | 0 incorrect automated acceptances; 0 incorrect definitive identity acceptances; 103/108 useful final coverage with 5 incomplete escalations | Passed synthetically; real-world edge cases remain unproven |
| R6 Calibration/overconfidence | No model or confidence score was used; optional G2 criteria reported not applicable | Unchanged on HOLD |
| R7 Synthetic-to-real shift | All 168 cases invented; public results and reports state synthetic-only limits | High residual; no real-study claim made |
| R8 LLM/prompt risk | No LLM, embedding or model installed, downloaded or called | Unchanged; deferred |
| R9 Privacy/telemetry | Synthetic-only data; zero network attempts in both official runs; hidden truth outside Git and absent from public results | Passed synthetically; no real-data privacy claim |
| R10/R11 Licence/supply chain | Python standard library only; no package or model installed; no external dependency added | Passed for this demonstration; future G2 requires separate review |
| R12 N100 resources | Both runs under 1 second wall, under 25 MiB peak RSS, 199,377 persistent artefact bytes and 0 network attempts against 120 s, 1 GiB, 100 MiB and 0 gates | Passed for synthetic scale; larger collections remain W5 and unproven |
| R13 W3 resource carry-forward | W3 not activated or changed; synthetic demonstration did not use W3 storage/graph code | Unchanged and carried to W5 |
| R14 Reviewer fatigue/disagreement | 40 evaluation simulated touches and 12 setup touches; 3 documented simulated disagreements preserved as unresolved-disagreement; actual human touches 0 | Mechanics passed; real human workload and fatigue remain unmeasured |
| R15 Frozen-study contamination | No R10/R3, GEO59.1, archive or real target access or modification; synthetic-only outputs | Passed; all holds unchanged |
| R16 Automation bias | Reports distinguish automated, reviewed, unresolved and synthetic statuses; no claim of truth authority | Communication risk remains; G4 review required |
| R17 Absence overclaim | Incomplete packets escalate; bounded absence only for complete attested packets; all-abstain control fails coverage | Passed synthetically; packet-scope construction remains a policy responsibility |
| R18 Nondeterminism | Two independent pinned runs produced byte-identical deterministic outputs and root `83a00491dd098ae8ef1c15270b1f64f2627dc4f412f3ce7064fcc4a0a4d2192e` | Passed on same host/version; cross-version reproducibility not claimed |
| R19 Production misrepresentation | Synthetic-only labels, explicit G2 HOLD and G4 gate, no production activation or real-study claim | Controlled by review and documentation; G4 external review remains pending |

## 10. Review Package and Next Gate

Public protocol, fixtures, producer, simulated reviewer, scorer, independent verifier, tests and public-safe results are committed in the repository. The self-contained external review archive includes the relevant W4 documentation, public fixtures, source modules, tests, public results and local/CI receipts outside Git; hidden synthetic truth and private run paths are excluded. `G4` independent review and owner decision remain pending. `G2` remains on HOLD, W5 is not commenced and all frozen-study, retrieval, infrastructure and production holds remain unchanged.
