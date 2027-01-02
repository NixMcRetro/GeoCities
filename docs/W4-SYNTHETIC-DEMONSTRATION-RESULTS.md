# 📊 W4 Synthetic Demonstration Results

**Status:** `G0` protocol freeze, `G1` dependency-free deterministic baseline and dependency-free `G3` synthetic evaluation are complete on invented synthetic data only (2nd January 2027). `G2` calibrated-model research remains on HOLD and `G4` independent review and owner decision remain separate. No real `R10/R3` adjudication, candidate generation, scoring, frozen-sample change, `GEO59.1` retrieval, package/model installation or download, W3 activation or schema change, production integration, substitution, live fallback, infrastructure change or W5 work occurred. Public-safe synthetic results are in `fixtures/w4/results/`; hidden synthetic truth stays outside Git.

## 1. Frozen Inputs and Provenance

| Item | Value |
| --- | --- |
| Implementing code commit | `1410272681c07ff35b1eceb53879ab347b527d2c` |
| Protocol file SHA-256 | `6f8efcc36afcc7aa6f323744a92c27013066afa33fee055d9d0f0aefb71410dd` |
| Protocol canonical SHA-256 | `eed2796e15a6a190ce5f402405b89bfa33d7d2cdb79474e13ea8ad0516f6006f` |
| Fixture manifest SHA-256 | `374703d1503fb5a0a88c4c313a5d0e2a5c8d6279a95ea3c83cf942bcdfba4904` |
| Evaluation hidden-truth root SHA-256 | `d9537cbea7b4966a145c4c5270eacdf178fad784e8f0fffe41124a27beff9bc2` |
| Deterministic manifest SHA-256 | `11abf73c34ae2c35188ee3b2bb8204b551c86681f473c4b90603e3825e6d12f7` |
| Deterministic root SHA-256 (both runs) | `83a00491dd098ae8ef1c15270b1f64f2627dc4f412f3ce7064fcc4a0a4d2192e` |
| Two-run comparison result | `PASS`; 10/10 deterministic files byte-identical |
| Environment | N100, 4 vCPU, approximately 15 GiB RAM, Python 3.14.4, offline synthetic run |

Two independently launched executions ran from a detached worktree pinned at commit `1410272`, with each output written outside the Git worktree. Hidden synthetic truth was generated deterministically only after producer and reviewer subprocesses completed and was passed only to scorer and verifier. Both runs produced the same deterministic root over the ten deterministic outputs. Timing and memory telemetry differed between runs as expected and is excluded from the deterministic comparison. No hidden-truth file is present in `fixtures/w4/results/` or the public fixture tree.

## 2. Aggregate and Per-Stratum Results

The 108-case frozen evaluation set produced 103 useful final resolutions out of 108 (95.37%, `9537` basis points) and 103 correct automated decisions out of 108; the five incorrect automated outcomes are incomplete S1 to S5 escalations, not incorrect automated acceptances. The 60-case development fixture was used only for setup review mechanics and accounting.

| Stratum | Cases | Truth label | Automated correct | Final correct | Automated outcomes | Final outcomes |
| --- | ---: | --- | ---: | ---: | --- | --- |
| `exact_deterministic` | 18 | `exact-verified` | 17 | 17 | 17 exact-verified, 1 escalate-human | 17 exact-verified, 1 unresolved-disagreement |
| `bounded_no_evidence` | 18 | `no-evidence-in-packet` | 17 | 17 | 17 no-evidence-in-packet, 1 escalate-human | 17 no-evidence-in-packet, 1 unresolved |
| `conflicting_evidence` | 18 | `ambiguous/conflicting` | 17 | 17 | 17 ambiguous/conflicting, 1 escalate-human | 17 ambiguous/conflicting, 1 unresolved |
| `contextual_only` | 18 | `contextual-only` | 17 | 17 | 17 contextual-only, 1 escalate-human | 17 contextual-only, 1 unresolved-disagreement |
| `temporal_uncertainty` | 18 | `unknown/insufficient` | 17 | 17 | 17 unknown/insufficient, 1 escalate-human | 17 unknown/insufficient, 1 unresolved-disagreement |
| `malformed_or_unsupported` | 18 | `unsupported/malformed` | 18 | 18 | 18 unsupported/malformed | 18 unsupported/malformed |

The one incomplete case in `malformed_or_unsupported` refused as unsupported/malformed because reference-error refusal precedes completeness. The other five incomplete cases escalated to simulated review and remained unresolved or unresolved-disagreement, never silently accepted as absence or identity. Per-stratum useful coverage is 17/18 (94.44%) for each of S1 to S5 and 18/18 (100%) for S6, against the frozen 75% per-stratum floor. Overall useful coverage is above the frozen 85% floor.

## 3. Simulated Workload and Reviewer Disagreement

| Workload item | Count | Notes |
| --- | ---: | --- |
| Development setup touches | 12 | 12 setup cases selected deterministically from development packets; `reviewer-b`; report separately from evaluation |
| Evaluation audit primary touches | 24 | 4 per automated outcome category; 20% ceil with minimum 2 |
| Independent audit subset touches | 6 | 1 per automated outcome category; `reviewer-a` blind corroboration |
| Evaluation escalation touches | 10 | 5 escalated cases each reviewed by `reviewer-a` and `reviewer-b` |
| **Evaluation simulated touches** | **40** | 29 unique evaluation cases; 11 repeat or independent touches; 40 <= frozen 54 |
| **Total simulated touches including setup** | **52** | 52 <= frozen 65; reported separately from evaluation |
| Actual human touches | **0** | No human timing exercise; simulated touches are workload proxies, not human minutes |

Profile touch counts were 11 for `reviewer-a` and 41 for `reviewer-b`. Audit primary reviews agreed with the automated outcome on 24/24 cases (100%, exact rational Cohen's kappa 1/1, decimal `1.0000`) and independent audit subset reviews agreed on 6/6 cases (100%, kappa 1/1, `1.0000`).

Escalation pairs produced 2 agreeing pairs and 3 disagreeing pairs across the five escalated cases (raw agreement 40%, `4000` basis points; Cohen's kappa exact rational 0/1, decimal `0.0000`). All three disagreements came from the documented `reviewer-a` limitation on incomplete packets with contextual candidates reporting `contextual-only` while conservative `reviewer-b` reported `unresolved`. All initial labels were preserved, all three cases finalised as `unresolved-disagreement`, and no suggestion was exposed (`suggestion_exposed_count` 0; all 52 review records blind and simulated). This demonstrates disagreement preservation mechanics; it is not a human error estimate.

## 4. Controls, Negative Results and Evidence Integrity

| Control or check | Observed result | Expected / assessment |
| --- | --- | --- |
| All-abstain baseline (`unknown/insufficient` for every case) | 18/108 correct (16.67%, `1667` basis points); only temporal stratum 18/18; overall and five strata fail | Fails coverage as required |
| Label-permutation control with frozen seed | 14/108 correct (12.96%, `1296` basis points) for final and automated coverage; every stratum fails | Fails coverage as required |
| Incorrect automated acceptances | 0 | Passes AC2 |
| Incorrect definitive identity acceptances | 0 | Passes AC2 |
| Model-driven identity acceptances | 0; no model active | Passes AC2; optional model criteria not applicable |
| Missing required decision/review evidence fields | 0 | Passes AC4 |
| Auto-accepted outcomes with missing evidence | 0 | Passes AC4 |
| Packet hash mismatches | 0 | Passes AC4 |
| Blind review false count | 0 | Passes AC8 |
| Suggestion exposures | 0 | Passes AC8 |
| Network attempts in official core runs | 0 in both runs; empty network log | Passes AC6 |
| Incomplete absence misclassification | 0; all five incomplete S1 to S5 cases escalated | Passes boundary control |
| Duplicate same-digest copies treated as conflicts | 0; unique digest accepted despite copies | Passes boundary control |
| Contradictory temporal claims forced to certainty | 0; complete temporal cases abstain as `unknown/insufficient` | Passes boundary control |
| Malformed/unsupported refusal precedence | 18/18 unsupported/malformed including incomplete malformed case | Passes boundary control |

All 21 regression and adversarial tests passed locally in 4.015 s (test-suite runtime, reported separately from core execution). The suite includes fixture and manifest integrity, protocol thresholds, generator determinism, forbidden truth/stratum leakage rejection, tamper and symlink rejection, rule precedence and boundary cases, reviewer selection/touch accounting, disagreement preservation, scoring controls, network-guard denial, audit-hook sentinel truth-isolation boundary checks, independent verifier standalone import checks, full end-to-end runs, two-run comparison and tamper rejection.

## 5. Independent Verifier and Tamper Rejection

`geocities_rebuild/w4_verifier.py` passed the clean bundle with every check true: protocol and manifest integrity, public packet no-leakage scan, hidden-truth integrity, decision replay, selection replay, review replay, review-summary replay, evaluation replay, role receipts, role boundaries, network-log emptiness and verifier network-attempts zero. It recomputed 108 decisions, 52 reviews, coverage 103/108, automated correct 103, evaluation touches 40, total simulated touches 52, actual human touches 0, suggestion exposures 0 and preserved disagreement true. It imports only the Python standard library and does not import producer, reviewer, scorer, fixture generator, demo or network guard.

Negative tests confirmed rejection of tampered decisions, removed required fields, tampered evaluation, tampered role receipts, tampered role boundaries, non-empty network log, tampered hidden truth, decision symlinks, duplicate JSON keys, oversized JSONL records, tampered fixture manifest hashes, injected packet hidden-truth keys (leakage), and fixture packet symlinks. The audit-hook truth-isolation test confirmed producer and reviewer roles did not open a sentinel truth path and produced no sentinel content.

## 6. Acceptance Criteria Matrix

| Criterion | Measured evidence | Result |
| --- | --- | --- |
| AC1 workload | 40 evaluation simulated touches <= 54; 52 total simulated touches including 12 setup touches <= 65; 29 unique evaluation cases; 11 repeat/independent touches; 0 human touches | PASS |
| AC2 automated acceptance | 0 incorrect automated acceptance outcomes; 0 incorrect definitive identity acceptances; 0 model-driven identity acceptances | PASS |
| AC3 coverage and abstention | Overall useful coverage 103/108 (95.37%) >= 85%; per-stratum minimum 17/18 (94.44%) >= 75%; all-abstain baseline fails coverage | PASS |
| AC4 evidence sufficiency | 0 required evidence fields missing; 0 missing-evidence auto-accepts; 0 packet-hash mismatches | PASS |
| AC5 label permutation | Permuted-label coverage 14/108 (12.96%) fails coverage; automated and final controls both fail | PASS |
| AC6 resources on N100 | Run 1: 601 ms wall, 24,680 KiB peak RSS, 199,377 persistent artefacts bytes, 0 network attempts. Run 2: 580 ms wall, 24,568 KiB peak RSS, 199,377 persistent artefacts bytes, 0 network attempts. Limits: 120,000 ms, 1,048,576 KiB, 100 MiB and 0 network | PASS |
| AC7 independent verification | Independent verifier `PASS`; all replay, receipt, boundary and network checks true; tamper/negative corpus rejected | PASS |
| AC8 blindness and disagreement | 0 suggestion exposures; all 52 reviews blind and simulated; 3 disagreements preserved and finalised unresolved-disagreement; 0 human touches | PASS |
| AC9 reproducibility | Two independently launched pinned runs from commit `1410272` have identical deterministic root `83a00491dd098ae8ef1c15270b1f64f2627dc4f412f3ce7064fcc4a0a4d2192e`; 10/10 deterministic files byte-identical; comparison `PASS` | PASS |
| Optional G2 calibrated-model criteria | No model implemented or active; G2 status HOLD | NOT APPLICABLE, not claimed as pass |

## 7. Resource and Reproducibility Receipts

Public results copied from official run 1 are in `fixtures/w4/results/`: `decisions.jsonl`, `selection.json`, `reviews.jsonl`, `review-summary.json`, `evaluation.json`, `verifier.json`, `role-boundaries.json`, three role receipts, `deterministic-manifest.json`, `resource-report.json`, `acceptance.json` and `resource-report-run2.json`. `comparison.json` records the byte comparison of both independent runs. Hidden truth is deliberately omitted; its root hash is in the fixture manifest and deterministic manifest.

Resource telemetry is deliberately excluded from the deterministic comparison and acceptance of AC9, as are the private truth file and empty network-attempt log. Core execution wall time was under one second in both runs and peak RSS under 25 MiB on the N100; these are bounded synthetic measurements, not performance claims for real archive collections or larger models.

## 8. Hosted CI and Review Package

Hosted Ubuntu 26.04 compatibility run [53298013815](https://github.com/NixMcRetro/GeoCities/actions/runs/53298013815) passed all six jobs (non-scale plus near-ceiling, dense, expanded, larger and other scale shards) with partition checks passing at code commit `1410272681c07ff35b1eceb53879ab347b527d2c`. Job durations were non-scale 4m 49s, near-ceiling 9m 12s, dense 8m 33s, expanded 4m 21s, larger 2m 58s and other 2m 6s. Repository discovery contains 85 test modules and 566 test methods (21 new W4 methods in two new modules). Follow-up hosted run [53299077013](https://github.com/NixMcRetro/GeoCities/actions/runs/53299077013) at results commit `56995f6a8f1fe1ef56c2a5fe28d3ae355ef61f6c` also passed all six jobs with durations non-scale 2m 46s, near-ceiling 7m 53s, dense 8m 38s, expanded 6m 21s, larger 2m 27s and other 1m 55s.

The self-contained external review archive was built outside Git with the W4 protocol and results documentation, public fixtures and public results, all W4 implementation modules needed to reproduce the new tests, both test modules, local/CI receipts and a SHA-256 manifest. Hidden synthetic truth was excluded. Exact archive path, size, entry count and SHA-256 are retained in the external review handover receipt; the archive is not committed to Git.

## 9. Limitations, Rejected Claims and Next Gates

- **Synthetic only:** 168 invented cases test software and methodological mechanics. Results do not establish historical accuracy, population rates, real archive completeness or real human workload reduction.
- **No human timing or real adjudication:** simulated profiles are deterministic mechanisms; actual human touches are zero and no minutes are claimed.
- **No calibrated model or optional ML track:** `G2` remains on HOLD; scikit-learn, MAPIE, crepes, embeddings and LLMs were not installed, downloaded, trained or benchmarked. Optional-model criteria are not applicable.
- **Procedural isolation only:** subprocess input separation, source-level verifier independence and in-process socket monkeypatching are not OS sandboxing, kernel firewalls, permission containment or host isolation.
- **Bounded disagreement mechanics:** the three reviewer disagreements are intentional consequences of a documented simulated profile limitation, not measured human disagreement; audit agreement is expected because complete deterministic audit cases match the deterministic rules.
- **No production or real-study claims:** frozen `R10/R3` and `GEO59.1` remain untouched/HOLD; W3 remains research-only and unactivated; W5 is not commenced; no substitution, live fallback, production deployment or infrastructure change occurred.
- **Next gates:** `G2` calibrated-model research requires separate dependency/licence/install approval; `G4` requires independent external review and owner decision before any real-world or larger-study proposal; W5 remains separate. The public review package and synthetic evidence should be independently reproduced before any later gate.
