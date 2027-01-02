# 🧪 W4 Synthetic Demonstration Protocol

**Status:** `G0` protocol frozen before evaluation on 2nd January 2027. This document describes the dependency-free synthetic demonstration authorised under `GEO61.1` (`G0` protocol freeze, `G1` deterministic baseline and dependency-free `G3` synthetic evaluation). It uses invented synthetic data only. It does not read, change or adjudicate frozen `R10/R3` targets, truth labels, holdout or archives; it does not activate W3, change schemas, install packages or models, use a network, substitute resources, change infrastructure or commence W5. `G2` calibrated-model work remains on HOLD and `G4` independent review and owner decision remain separate gates.

## 1. Purpose and Boundary

The protocol freezes the inputs, deterministic rules, simulated reviewer mechanics, workload accounting, controls, acceptance thresholds and resource limits before any evaluation run. Its purpose is to test the software and methodological mechanics of evidence-first selective adjudication on a controlled synthetic evidence set, not to establish real historical accuracy, real human workload reduction or production readiness. All 168 cases are invented synthetic packets.

The implementing commit is `1410272681c07ff35b1eceb53879ab347b527d2c` (`w4: implement dependency-free synthetic demonstration`). The frozen protocol object is `fixtures/w4/protocol.json` with these exact identities:

| Artefact | Identity |
| --- | --- |
| Protocol file SHA-256 | `6f8efcc36afcc7aa6f323744a92c27013066afa33fee055d9d0f0aefb71410dd` |
| Protocol canonical SHA-256 | `eed2796e15a6a190ce5f402405b89bfa33d7d2cdb79474e13ea8ad0516f6006f` |
| Fixture manifest file SHA-256 | `374703d1503fb5a0a88c4c313a5d0e2a5c8d6279a95ea3c83cf942bcdfba4904` |
| Development packet root SHA-256 | `5902eb18fc7e0b00bca74ac6fb4dbc716e21ee16f3fd2171f12cd631650b7d28` |
| Evaluation packet root SHA-256 | `25d71089ba994269071b3687832ee33cb6080ecd7106447b01ed3e34e69e3394` |
| Development hidden-truth root SHA-256 | `fe52b581ac5dbe984d6dc5ba3f4728c59b2401bc3d3355e3ca178e1597dbc6b7` |
| Evaluation hidden-truth root SHA-256 | `d9537cbea7b4966a145c4c5270eacdf178fad784e8f0fffe41124a27beff9bc2` |
| Fixture generator | `geocities_rebuild.w4_fixtures` version `1.0` |

The protocol JSON contains only integers, strings, booleans, nulls, lists and objects. Floating-point values are rejected by canonical serialisation so deterministic hashes do not depend on binary floating-point formatting. The frozen audit fraction is stored as the integer percentage `20` per automated decision category.

## 2. Fixtures and Hidden-Truth Separation

The public fixture tree is `fixtures/w4/`:

- `protocol.json`: frozen protocol, thresholds, seeds, rule priority, profiles and accept criteria.
- `fixtures-manifest.json`: schema `geocities.w4.synthetic.fixtures` version `1.0`, protocol canonical hash, per-split file hashes, packet roots and hidden-truth root hashes.
- `packets/dev/case-*.json`: 60 invented development cases, 10 per stratum.
- `packets/eval/case-*.json`: 108 invented evaluation cases, 18 per stratum.
- `results/`: public-safe outputs copied from the official pinned evaluation run, excluding hidden truth and private paths.

Each packet has an opaque `case-` identifier and only invented public evidence: a synthetic reference, optional reference error, completeness attestation, exact candidates, contextual candidates, temporal claims and synthetic context metadata. Packets never contain stratum labels, truth labels, candidate model scores, reviewer suggestions or hidden-truth keys. `validate_packet` and the independent verifier reject forbidden hidden-truth keys, hidden stratum or truth-label text, duplicate case identifiers, invalid digest lengths, invalid completeness scope and unsupported field sets.

Hidden synthetic truth is generated deterministically from the frozen protocol and fixture generator and checked against the manifest hidden-truth root hashes. It is written only into a private run directory outside the Git worktree, after the producer and reviewer subprocesses have completed. It is passed only to the scorer and independent verifier. It is never committed to Git and never included in the public results or review archive. The fixture manifest contains only its SHA-256 root hash, not its rows.

Each split has one incomplete packet per stratum, for six incomplete packets per split. Each evaluation stratum also has varied evidence characteristics including duplicate copies of one digest, misleading contextual candidates alongside exact evidence, multi-digest conflicts, contextual-only candidates, contradictory temporal claims, and malformed/unsupported references across all four synthetic reference-error kinds.

## 3. Six Evidence Strata and Truth Labels

| Stratum | Evaluation count | Frozen truth label | Intended evidence characteristics |
| --- | ---: | --- | --- |
| `exact_deterministic` | 18 | `exact-verified` | Complete packet with one distinct exact payload digest; optional duplicate copies and misleading contextual candidates |
| `bounded_no_evidence` | 18 | `no-evidence-in-packet` | Complete attested packet with no exact, contextual or temporal evidence |
| `conflicting_evidence` | 18 | `ambiguous/conflicting` | Complete packet with two or more distinct exact payload digests; duplicate copies of a digest do not create an extra conflict |
| `contextual_only` | 18 | `contextual-only` | Complete packet with contextual near-matches and no exact, temporal or reference-error evidence |
| `temporal_uncertainty` | 18 | `unknown/insufficient` | Complete packet with temporal claims lacking verified capture time, including conflicting dates and unknown timezone |
| `malformed_or_unsupported` | 18 | `unsupported/malformed` | Malformed syntax, unsupported scheme, empty reference or control-character reference; refusal precedes completeness |

The development split has the same six strata with 10 cases each (60 total). Development packets are used only for deterministic setup-review mechanics and accounting; development truth is not passed to setup reviewers and does not tune any evaluation rule or threshold.

## 4. Frozen Deterministic Rules and Decision Records

The producer receives only the protocol and public packets. It applies the frozen rule priority in `protocol["rule_set"]["priority"]`:

1. `reference_error_refusal`: a reference error yields `unsupported/malformed` with disposition `refusal`. This precedes completeness, so an incomplete malformed case still refuses rather than escalating.
2. `incomplete_packet_escalation`: an unattested completeness packet yields `escalate-human` with disposition `escalation` and is never treated as bounded absence.
3. `exact_candidate_digest_conflict`: two or more distinct exact payload digests yield `ambiguous/conflicting` with disposition `conflict-detected`; duplicate copies of one digest are counted but not treated as a conflict.
4. `exact_candidate_unique_acceptance`: one distinct exact payload digest in a complete packet yields `exact-verified` with disposition `definitive`.
5. `temporal_uncertainty_abstention`: complete, no exact candidate, temporal claims present and no verified capture time yields `unknown/insufficient` with disposition `abstention`.
6. `contextual_only_scope_limited`: complete, no exact or temporal evidence, contextual candidates present yields `contextual-only` with disposition `scope-limited`.
7. `complete_no_evidence_scope_limited`: complete packet with no exact, contextual or temporal candidates and no reference error yields `no-evidence-in-packet` with disposition `scope-limited`.
8. `unclassified_escalation`: fallback yields `escalate-human`.

Each decision record contains schema/version, case identifier, canonical packet SHA-256, protocol identity/version, rule-set identity/version, rule identifier, outcome, disposition, reason code, non-empty basis identifiers, evidence summary counts and flags, completeness sufficiency category, evidence scope, and explicit `automated: true`/`human_reviewed: false` flags. Required fields are validated by the producer, scorer and independent verifier; missing required fields or evidence-basis gaps fail `AC4`.

## 5. Simulated Reviewer Mechanics and Workload Accounting

Reviewer simulation is deterministic mechanics only. Simulated touches are workload proxies and are never reported as measured human minutes. Actual human touches are zero in this authorised demonstration.

Two documented deterministic profiles exist:

- `reviewer-a` (`id: reviewer-a-naive-completeness-limit`, version `1.0`): on incomplete packets with contextual candidates, reports `contextual-only` rather than unresolved. This is a documented mechanical limitation to exercise disagreement handling; it is never interpreted as a human error rate.
- `reviewer-b` (`id: reviewer-b-conservative`, version `1.0`): incomplete packets are unresolved; complete packets follow the deterministic evidence mapping with no injected error model.

Both profiles are blind to automated outcomes, truth labels and suggestions. Every review record records `reviewer_kind: simulated`, `human_actual: false`, `blind: true`, `suggestion_exposed: false`, packet hash, profile identity/version, label, reason code and limitation text.

Workload accounting distinguishes:

| Review component | Cases | Touches | Notes |
| --- | ---: | ---: | --- |
| Development setup review | 12 | 12 | Deterministic subset of development packets selected by setup seed; reviewer-b one pass; not evaluation truth |
| Evaluation stratified audit | 24 | 24 | `reviewer-b`; 20% ceil per automated outcome category, minimum 2 per category; four selected from each of six categories |
| Independent audit subset | 6 | 6 | One selected audit case per category reviewed independently by `reviewer-a` |
| Evaluation escalated cases | 5 | 10 | Five incomplete S1 to S5 cases (S6 refuses first); both profiles review each case |
| **Evaluation total** | **29 unique evaluation cases** | **40** | 24 audit + 6 independent subset + 10 escalation; 11 repeat/independent touches |
| **Setup plus evaluation** | **12 setup plus 29 evaluation cases** | **52** | Setup reported separately; frozen gate is 40 <= 54 evaluation touches and 52 <= 65 including setup |

Audit selection is deterministic using `audit_policy.selection_seed` (`w4-audit-selection-2027-01-02`) and SHA-256 ordering over `[seed, namespace, identifier]`. The automated outcome categories exclude `escalate-human`. Selection counts are preserved in `selection.json`: 24 selected audit cases and 6 independent subset cases across the six automated categories.

Final outcome finalisation preserves every review. Audited automated outcomes remain final when any blind review agrees with the automated outcome; disagreement without agreement becomes `unresolved-disagreement`. Escalated cases use reviewer consensus when both profiles agree, otherwise `unresolved-disagreement`. Initial labels, disagreements and the automated outcome are all preserved.

## 6. Isolation, Leakage and Adversarial Controls

- **Procedural truth isolation:** producer, reviewer, scorer and independent verifier run as separate subprocesses. Producer and reviewer CLIs do not accept a truth option, and hidden truth is generated only after those two subprocesses exit. Only scorer and verifier receive the private truth path as an argument. This is procedural input separation and source-level independence, not operating-system sandboxing, permissions, containers or host isolation.
- **Actual boundary evidence:** the regression suite runs producer and reviewer under a Python audit hook with a sentinel truth file in the environment and confirms no open event on that sentinel and no sentinel content in outputs. Role-boundary records mark `hidden_truth_input` false for producer/review and true only for scorer/verifier.
- **Independent verifier:** `geocities_rebuild/w4_verifier.py` imports only the standard library, does not import producer, reviewer, scorer, fixture generator, demo or network guard, independently replays decisions, selection, reviews, metrics and receipts, and compares canonical bytes and hashes. A source test asserts standard-library-only imports.
- **Network guard:** each role installs a procedural in-process monkeypatch of standard-library socket connect/create/getaddrinfo entry points, recording denied attempts in `network-attempts.jsonl`. This is not a firewall or network namespace. Official runs require zero network attempts.
- **Truth leakage controls:** packet validation rejects forbidden keys and hidden labels; manifest and file hashes are verified; symlinks and duplicate JSON keys are rejected; record-size limits apply to JSONL records; public packets contain no truth or stratum markers.
- **Negative baselines and controls:** an all-abstain baseline assigns `unknown/insufficient` to every evaluation case and must fail coverage. A deterministic label-permutation control permutes truth labels across cases with seed `w4-label-permutation-control-2027-01-02` and must fail coverage. The regression suite additionally checks incomplete absence escalation, duplicate-copy non-conflict, misleading contextual non-replacement, contradictory temporal claims, malformed refusal precedence, reviewer disagreement preservation, zero suggestion exposure, tampered decisions/evaluation/receipts/boundaries/manifests/packets/truth/network log, symlinks, duplicate keys and oversized records.
- **Determinism:** canonical JSON uses sorted keys, UTF-8 without ASCII escaping, comma/colon separators and newline termination for JSONL and single-object artefacts; no floating-point values or volatile timestamps appear in deterministic artefacts. Timing, RSS, path-bearing telemetry and private truth are excluded from the deterministic root. Two independently launched runs from the pinned commit are compared byte for byte.

## 7. Frozen Acceptance Matrix

| ID | Area | Frozen measurable criterion |
| --- | --- | --- |
| AC1 | Workload | Evaluation simulated touches <= 54 and total simulated touches including setup <= 65; report unique cases, stage breakdown, repeat/independent touches and setup separately; actual human touches 0 |
| AC2 | Automated acceptance | 0 incorrect automated acceptance outcomes; 0 incorrect definitive identity acceptances; 0 model-driven identity acceptances |
| AC3 | Coverage and abstention | Final useful resolution overall >= 85% and every stratum >= 75%; all-abstain negative control must fail coverage |
| AC4 | Evidence sufficiency | 0 missing required evidence fields; 0 auto-accepted outcomes with missing evidence; packet hash mismatches 0 |
| AC5 | Label permutation | Permuted-label control must fail coverage |
| AC6 | Resources on N100 | Wall <= 120 s, peak RSS <= 1024 MiB, persistent artefacts <= 100 MiB, network requests 0 |
| AC7 | Independent verification | Independent verifier result `PASS`, with all replay, receipt, boundary and negative checks satisfied |
| AC8 | Blindness and disagreement | Suggestion exposures 0; blind review records 100%; reviewer disagreement preserved with no silent overwrite |
| AC9 | Reproducibility | Two independently launched pinned runs byte-identical across the deterministic files and deterministic root (telemetry excluded) |

Optional `G2` calibrated-model criteria are not applicable because no model is implemented or active; they are reported as `not-applicable-no-model-active`, not as passed. The frozen work does not claim optional embedding, LLM or calibrated-model capability.

## 8. Resource Budget and Reproducible Layout

N100 test environment at demonstration time: 4 vCPU, approximately 15 GiB RAM, Python 3.14.4, Ubuntu 26.04 target container in hosted CI, no GPU, offline execution. Frozen core limits are wall <= 120 s, peak RSS <= 1024 MiB (`1048576` KiB), persistent artefacts <= 100 MiB (`104857600` bytes) and network attempts 0. Test-suite runtime is reported separately from core execution runtime.

Run outputs must be placed outside the Git worktree because they contain the private hidden-truth file. Public deterministic files are `decisions.jsonl`, `selection.json`, `reviews.jsonl`, `review-summary.json`, `evaluation.json`, `verifier.json`, `role-boundaries.json`, the three role receipts and `deterministic-manifest.json` (whose root hashes the other ten deterministic files). `resource-report.json`, `acceptance.json`, `private/truth-eval.json` and `network-attempts.jsonl` are excluded from the deterministic comparison.

From a clean checkout of commit `1410272`:

```sh
python3 -m geocities_rebuild.w4_fixtures build \
  --protocol fixtures/w4/protocol.json --output fixtures/w4
PYTHONDONTWRITEBYTECODE=1 python3 -m geocities_rebuild.w4_demo run \
  --protocol fixtures/w4/protocol.json --fixtures fixtures/w4 \
  --output /path/outside/git/w4-run-1
PYTHONDONTWRITEBYTECODE=1 python3 -m geocities_rebuild.w4_demo run \
  --protocol fixtures/w4/protocol.json --fixtures fixtures/w4 \
  --output /path/outside/git/w4-run-2
PYTHONDONTWRITEBYTECODE=1 python3 -m geocities_rebuild.w4_demo compare \
  --run-a /path/outside/git/w4-run-1 \
  --run-b /path/outside/git/w4-run-2 \
  --output /path/outside/git/w4-comparison.json
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tests.test_w4_synthetic tests.test_w4_verifier
```

The build command regenerates identical public packets and manifest when the frozen generator, protocol and seed are unchanged. A full local rebuild changes file mtimes only, not content.

## 9. Limitations

This is a synthetic mechanics test with 168 invented cases. It does not establish historical accuracy, population statistics, real human workload reduction, calibrated-model performance or production suitability. Simulated reviewer profiles are deterministic mechanisms, not human-subject data, and their disagreement is intentionally used to test preservation mechanics. Subprocess separation and in-process network blocking are procedural controls, not OS sandboxing or a host firewall. The independent verifier is independently implemented in its own module but shares the same repository author and has not yet received external independent review. `G2`, `G4` and W5 remain separate gates; no production activation, substitution, live fallback or frozen-study change is authorised.
