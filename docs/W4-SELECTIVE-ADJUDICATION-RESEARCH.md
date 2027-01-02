# 🔬 W4 Selective Adjudication Research and Comparative Assessment

**Status:** research and planning only (2nd January 2027), under the accepted Option C balanced incremental delivery path, the Long-Term Preservation and Open Development Mandate and the W3 research-only conditional acceptance recorded in [GEO60.3 review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md). **This document does not implement or execute a demonstration, does not modify frozen R10/R3 studies or the 200-target sample, does not generate real candidates or scores, does not activate W3 in production, and does not commence W5.** All software and model findings below are public-document research; no package or model was installed or benchmarked on the N100 or Apple Silicon hosts. This research record remains historical; the separately authorised `GEO61.1` dependency-free synthetic demonstration is recorded in [W4 synthetic protocol](W4-SYNTHETIC-DEMONSTRATION-PROTOCOL.md) and [W4 synthetic results](W4-SYNTHETIC-DEMONSTRATION-RESULTS.md).

## 1. Purpose and Boundary

The owner does not want to manually adjudicate all 200 frozen R10/R3 Phase 2 targets. The problem is therefore not "how can automation become ground truth?" but:

> How can deterministic checks, transparent evidence assessment, selective abstention, targeted independent corroboration and stratified quality assurance reduce human review workload while keeping evidence sufficiency, disagreement, provenance and failure modes visible?

The existing R10/R3 protocol remains frozen and on HOLD. Its 200-target sample, truth labels, masked holdout, Stage A/A2, M0-M4 methods and scoring are unchanged. W4 designs a **separate future methodology** and a synthetic demonstration plan only; it does not propose to retrofit adversarial automation into frozen evidence.

## 2. What the Existing Evidence Shows

- **GEO59/GEO60 external evidence:** bounded Arquivo.pt index and 55 verified payloads covering 37/37 exact-hit sample targets; rigorous conflict and provenance discipline, but no population completeness and no automated historical identity proof. Index hits and byte matches are evidence leads, not automatic historical equivalence.
- **GEO60.2/GEO60.3 W3 prototype:** research-only append-only evidence records, explicit uncertainty/refusal statuses, content-derived identity, strict canonical JSON, private/public disclosure separation and an independent verifier. It does **not** replace human judgement or establish capture times, authenticity or semantic truth. Public graph/semantic categories can still support correlation in some settings.
- **GEO60.3 independent acceptance findings carried forward:** verifier graph processing retains record identities/relationships in memory; public disclosure generation loads complete record collections; public graph structure/permitted semantic categories may still enable correlation; the external archive review did not rerun adapter or pilot regression tests because the required pilot implementation was absent. These resource findings go to W5; they are not W4 blockers for a small synthetic protocol, but they prohibit claiming bounded collection-wide processing.
- **R10/R3 truth preparation:** 200 private evidence packets were reviewed by an isolated automated evidence-only reviewer, not human independent adjudication. Aggregate labels included 137 no-evidence, 34 ambiguous/conflicting, 4 contextual-only, 25 unknown and 0 exact/dated/payload; 109 retained unresolved notes. This shows why a single forced label or a confidence-only score would be scientifically misleading: many targets are legitimately unresolved or conflict-driven.

## 3. Established Approaches and Literature

The assessment draws on established active learning, selective prediction, human-in-the-loop annotation and measurement literature rather than inventing a new framework:

| Approach | Established basis and relevance | What it can and cannot establish |
| --- | --- | --- |
| Deterministic verification and rule checks | Existing project evidence rules; BagIt/PREMIS-style fixity and provenance checks; archival verification practice | Can establish bounded facts such as byte identity, exact URL occurrence in an explicitly supplied workspace, malformed/unsupported syntax and conflict presence; cannot prove unobserved historical absence outside the supplied evidence |
| Weak supervision / programmatic rules | Snorkel-style weak supervision and rule-voting literature; active learning for data quality control survey (ACM JDIQ, 2024) | Rules and votes are evidence features or weak labels, never gold labels; correlated rules can create false confidence |
| Active learning / uncertainty prioritisation | Active learning surveys and uncertainty sampling; evidence-based uncertainty sampling (Data Mining and Knowledge Discovery, 2016); epistemic versus aleatoric uncertainty (Machine Learning, 2021) | Prioritises which cases to inspect; selection is biased, can over-concentrate outliers, and cannot be treated as an unbiased random sample without separate audit |
| Selective prediction / abstention | Chow reject option; Geifman and El-Yaniv selective classification; "The Art of Abstention" (ACL 2021); machine learning with a reject option survey (Machine Learning, 2024) | Explicitly trades coverage for lower selective risk; risk-coverage reporting is required; probability statements are population/calibration dependent and never guarantee an individual label |
| Conformal prediction / risk control | Angelopoulos and Bates conformal introduction; MAPIE/crepes conformal methods | Can provide distribution-free coverage/risk statements under explicit exchangeability/assumption conditions; frozen non-probability samples and adaptive reuse can violate those assumptions, so do not claim population guarantees for R10/R3 |
| Human-in-the-loop annotation and researcher judgement | Archival research and evidence-only review practice; OAIS/PREMIS provenance; human-in-the-loop workflows; selective labelling (EMNLP 2023) | Provides contextual judgement, ethics and accountability; can be slow, inconsistent, anchored by suggestions and biased by workload; requires blinded packets, duplicate controls and disagreement recording |
| Independent review, disagreement and adjudication | Inter-annotator agreement literature: Cohen's kappa, Fleiss' kappa, Krippendorff's alpha; LREC 2026 comparison of IAA metrics; BMC Medical Research Methodology 2016 | Measures agreement rather than truth; chance-corrected statistics require suitable design; preserve unresolved disagreements rather than forcing consensus |
| Stratified quality assurance | Stratified sampling and acceptance sampling/audit practice; Neyman allocation principles; ACM JDIQ active-learning quality-control survey | Estimates error rates by stratum and guards against biased active-learning selection; requires predeclared strata, random seeds and sample sizes; audit labels must not silently become training data |
| Reproducible decision provenance | W3 1.1 evidence records; W3C PROV-O/PROV-DM; OAIS/PREMIS concepts | Records inputs, rule/model versions, evidence, decisions, reviews and verification; does not by itself prove truth or privacy safety |

## 4. Comparative Assessment of Adjudication Methods

| Method | Human workload effect | Evidence quality / main strength | Main failure modes | Privacy and provenance | Recommendation for W4 |
| --- | --- | --- | --- | --- | --- |
| Sequential full manual review of every target | Highest | Deep contextual judgement; no automation bias | Owner bottleneck, fatigue, inconsistent application, 200-target burden | Private packets; human rationale | Keep only as benchmark/baseline for synthetic test, not the default future method |
| Deterministic rules only | Large reduction for exact/fixity/malformed/conflict cases | High precision on narrow facts; fully reproducible; cheap on N100 | Cannot judge contextual/historical intent; absence only within supplied scope; rule gaps | Local, deterministic, auditable | **First line**, with explicit refusal/abstention for out-of-scope cases |
| Weak supervision / rule votes / heuristics | Moderate to high | Cheap triage; transparent feature creation | Correlated rules, false certainty, rule leakage/overfitting | Local, version rules and votes | Use as features/evidence only, not labels or ground truth |
| Tabular calibrated ML on structured evidence features | Moderate; prioritisation plus selective acceptance | Cheap on N100/Apple Silicon; reproducible with pinned seeds; risk-coverage measurable | Feature leakage, overfitting, calibration drift, spurious patterns, tiny sample; model confidence is not historical proof | Local; pin model/feature/config versions; avoid raw private text if possible | **Core research-only triage candidate** on synthetic demo, with calibration and audit |
| Active learning / uncertainty and risk sampling | Reduces labels needed for development | Finds informative/conflicting/rare cases efficiently | Biased sample, outlier/noise concentration, iterative confirmation bias, evaluation contamination if reused | Local; log selected batches and model snapshots | **Use in development pool only**, with predeclared random/stratified quota; never mutate frozen evaluation/truth |
| Selective prediction / abstention / conformal risk control | Reduces direct decisions by explicitly abstaining | Makes coverage-risk trade-off measurable; calibrated thresholds possible | Exchangeability violations, poor calibration, over-trust in confidence, reject ambiguity masquerading as correctness | Local; pin calibration set and alpha/threshold; report coverage and risk | **Mandatory explicit abstention and risk-coverage reporting**; conformal only under declared synthetic/valid calibration conditions |
| Local embeddings / sentence-transformer retrieval | Aids similarity/diversity/ranking, not final labels | Maintained local CPU/Apple Silicon candidate; no external API; small models feasible | Semantic similarity is not historical identity; embedding drift/versioning; model licence/storage; potential memorised text | Process locally, no network at inference, model hash/licence pin | Optional research comparator/feature after approval; not authority; defer from minimal synthetic core |
| Local small language model (LLM) | Could assist extraction/explanation but not reliably reduce adjudication | Runs offline via CPU/Metal; can normalise or summarise text; some Apache-2.0/MIT models | Hallucination, nondeterminism, prompt injection from archived pages, compute/memory cost, subtle anchoring and false explanations | Local only; no telemetry/network; never send private content externally; model weights/licence approved separately | **Not in initial minimal synthetic demo**; evaluate only as a pinned optional comparator, never a decision authority |
| Maintained annotation UI (Label Studio/Argilla/doccano) | Convenient for larger multi-reviewer studies | Configurable forms, export, metadata, multi-user workflows | Service/database/security burden, telemetry/network, role-based access gaps, operational overhead on N100; some maintenance uncertain | Self-host only; private network; access controls | **Defer**; for small synthetic demo use blinded static packets and append-only review logs; revisit only for an authorised larger study |
| Two independent reviewers + disagreement adjudication | High for selected subset | Detects systematic/rater disagreement; supports audit and calibration | Expensive; not independent if same model/method/training; forced consensus hides uncertainty | Separate blinded packets; record reviewer kind/limitations | **Targeted** on high-risk, calibration/audit subset and unresolved disagreements |

## 5. Human Review Bottleneck Model

The methodology should distinguish five disposition paths and not collapse them into one label:

1. **Deterministic verification:** fully rule-verifiable facts within explicitly bounded evidence, such as byte-identical payload matches, exact URL occurrence in a verified packet, malformed/unsupported syntax, or explicit conflict detection. These can be auto-classified only under a pinned rule/policy and remain auditable.
2. **Automated evidence assessment:** calibrated scoring of structured evidence features or candidate confidence for triage/provisional labels. It may auto-accept only low-risk categories inside a pre-registered risk threshold, with mandatory stratified human audit; it never establishes historical truth by itself.
3. **Independent corroboration:** a second evidence path or isolated reviewer/model must examine medium/high-risk or disputed cases without seeing the first decision. This is evidence corroboration, not merely another sample from the same biased model.
4. **Human judgement:** contextual, ethical, temporal or ambiguous cases requiring a person's judgement, blind control cases, calibration/QA samples, unresolved disagreements and any high-impact claim.
5. **Abstain or leave unresolved:** insufficient, contradictory, out-of-scope or unverifiable evidence. Unresolved is a valid research outcome; automation must not force a label to improve coverage.

The target is to reduce full manual adjudication by first resolving deterministic cases, then selectively using calibrated assessment and independent corroboration, while guaranteeing that unresolved/ambiguous cases remain explicit and that a predeclared audit sample checks every automated acceptance stratum.

## 6. Maintaining Research Integrity and Preventing Contamination

Controls required in any later authorised demonstration:

- **No candidate-output leakage:** the reviewer/human packet and truth labels never contain candidate methods, scores, rankings, model predictions or previous reviewer labels. Candidate producers never receive truth labels or held-out targets. Separate processes/directories and explicit manifest checks enforce this.
- **No circular validation:** models/features must not train on the same frozen truth labels used to claim acceptance; locked evaluation splits and independent truth remain separate. Calibration, development and final test sets are distinct; no repeated tuning on the final set.
- **Blind controls and anchoring controls:** at least a predeclared blinded subset receives raw evidence without model suggestions; if suggestions are later shown for workflow comparison, record suggestion presence/version/order and compare blind versus shown outcomes. Never present model confidence as authority.
- **Active-learning bias controls:** fix batch selection policy, seeds, quotas and round count before running; include random/stratified/new-version/boundary samples alongside uncertainty/risk samples; report selection bias and per-stratum results; never use active-learning selections as unbiased prevalence estimates.
- **Disagreement preserved:** record all initial labels, reviewer identity class, limitations, rationale and disagreements; adjudication creates an append-only correction record, does not overwrite initial labels; unresolved disagreements remain unresolved.
- **Truth isolation:** for synthetic demonstration, hidden ground truth is generated with the fixture; triage/reviewer components receive only evidence packets. Frozen R10/R3 truth, holdout labels, private target identities and candidate outputs are never used or modified.
- **Reproducible policy and provenance:** pin deterministic rules, feature schema, model/library versions, seeds, calibration thresholds, prompts (if any), model weight hashes/licences, input evidence packet hashes and output receipts; decision records must be append-only and independently verifiable.
- **Perturbation and leakage tests:** deliberately corrupt/tamper inputs, rotate/inject candidate hints, permute labels and test that automated acceptance does not rise spuriously; verify no hidden truth/feature leakage.

## 7. Maintained Software and Local Model Assessment

Public metadata was checked on 2nd January 2027 (PyPI JSON, project pages and Hugging Face model metadata). **No package or model was installed, licensed for use, downloaded or benchmarked.** Versions, licences and maintenance status must be rechecked before any later installation approval. Existing project CI and target runtime remain standard-library; adding any dependency requires explicit approval, licence/security review and Ubuntu 26.04/Apple Silicon compatibility tests.

### 7.1 General Libraries and Tooling

| Component | Version and date observed | Licence | Observed maintenance/status | Suitability and decision |
| --- | --- | --- | --- | --- |
| `scikit-learn` | 1.10.0, 9th December 2026; Python >=3.12 | BSD-3-Clause | Active PyPI project with Python 3.12+ support | **Recommended conditional core library** for future synthetic demo's calibrated tabular model, feature splits and reproducible seeds; CPU-only feasible on N100 and Apple Silicon; requires separate installation approval and a dependency-light fallback plan |
| `MAPIE` | 1.6.0, 19th October 2026; Python >=3.10; depends NumPy/scikit-learn/SciPy | BSD-3-Clause | Active scikit-learn-contrib project, multiple maintainers; conformal risk control and exchangeability tools | **Recommended conditional** for synthetic conformal/risk-control calibration if dependency review approves; not used for population guarantees on frozen R10/R3; not needed for deterministic baseline |
| `crepes` | 0.9.1, 12th June 2026; Python >=3.10 | BSD-3-Clause | Maintained, active releases | Alternative conformal library; simpler conformal classifiers/regressors; choose one of MAPIE/crepes after licence/dependency/compatibility review, not both |
| `modAL` / `modal-python` | PyPI `modAL` 1.7.1, 16th December 2026 is the Apache-2.0 Modal cloud client; old `modal-python` 0.4.2.1, 1st June 2023 | Apache-2.0 / older package | Name collision; cloud client not local active-learning library; old package stale | **Reject for this project**; implement transparent sampling rules with scikit-learn/standard library and avoid cloud orientation |
| `small-text` | 1.4.1, 18th August 2024; Python >=3.7 | MIT | Active-learning text classification library; older release, transformer-heavy dependencies | **Defer**; not necessary for a 120-target synthetic demonstration; re-evaluate maintenance/burden if larger text-classification study is authorised |
| `cleanlab` | 2.9.0, 13th January 2026; Python >=3.10 | Apache-2.0 | Active data-centric label-error tooling | Optional future diagnostic for QA/uncertainty; not ground truth and not required for minimal demo; defer |
| `uncertainty-toolbox` | 0.1.1, 18th January 2023 | MIT | No recent release observed | **Reject/defer** as stale; standard metrics suffice |
| `netcal` | 1.4.0, 16th April 2026 | Apache-2.0 | Active calibration metrics library | Optional calibration metrics; not needed if MAPIE/scikit metrics suffice; defer |
| `snorkel` | 0.10.0, 27th February 2024 | Apache-2.0 | Weak-supervision framework; older release | **Defer**; rule votes can be explicit JSON/table evidence without framework overhead |
| `statsmodels` | 0.15.0, 27th August 2026 | BSD-3-Clause | Active statistical library | Not required for simple agreement/risk metrics; avoid dependency unless later analysis justifies it |
| `krippendorff` | 0.11.0, 28th December 2026 | GPL-3.0-or-later | Active; computes Krippendorff alpha | **Avoid dependency now** because of copyleft licence review and simple metric scope; implement documented formulas in a future approved demo or use independently reviewed reference calculations |
| `sentence-transformers` | 6.3.0, 11th November 2026; Python >=3.10 | Apache-2.0 | Active project; pulls PyTorch and model assets | **Optional later comparator** for local embeddings/diversity; not needed for core synthetic protocol; model download/storage/licence approval required |
| `transformers` | 5.27.1, 11th December 2026; Python >=3.11 | Apache-2.0 | Active framework | Optional runtime for local models; adds large dependency footprint; defer |
| `llama-cpp-python` | 0.3.38, 23rd November 2026 | MIT | Active Python bindings for `llama.cpp` (MIT); CPU and Apple Silicon Metal capable | **Optional later** local LLM runtime only after pinned model/weight licence and resource approval; not initial demo |
| `onnxruntime` | 1.32.0, 13th November 2026 | MIT | Active runtime | Optional CPU model runtime alternative; defer unless a concrete lightweight model need is demonstrated |

### 7.2 Human-in-the-Loop Annotation Platforms

| Tool | Version/date observed | Licence | Maintenance and limitations | Decision |
| --- | --- | --- | --- | --- |
| Label Studio Community | 1.23.2, 29th September 2026 | Apache-2.0 (Community) | Active; Python/package and web app; Community edition documentation notes no role-based access control and paid editions add role workflows; self-hosting introduces database/web service operations | **Defer/reject for initial synthetic demo**; requires privacy/access-control and infrastructure review before any larger multi-user use |
| Argilla | 2.8.0, 10th March 2025 | Apache-2.0 | README states original authors moved on; maintenance mode with bug fixes/patches, no new features; self-hosted server/SDK | **Reject for new work** due maintenance mode and service footprint; retain as evaluated alternative |
| doccano | 1.8.6, 4th December 2026 | MIT | Active text annotation tool with web/DB deployment | **Defer**; unnecessary service for small blinded synthetic packets; revisit only for a larger authorised study with privacy review |
| Prodigy or hosted commercial/SaaS annotation services | Not evaluated for adoption | Proprietary/commercial or hosted | Third-party hosting/privacy, cost, lock-in, external network | **Reject** under private preservation and no external service constraints |

### 7.3 Task-Specific Local Models

| Model family/example | Observed metadata | Licence and access | Computational/privacy assessment | Decision |
| --- | --- | --- | --- | --- |
| Sentence embedding: `sentence-transformers/all-MiniLM-L6-v2` | Public model metadata checked 2nd January 2027; Apache-2.0, not gated; tens-of-millions parameter small embedding model | Apache-2.0 model card; model files require separate download approval | Local CPU feasible; useful for diversity sampling or candidate/evidence retrieval, not historical truth; embeddings/model must stay private and be version-pinned; storage/download cost to measure before authorisation | Optional research feature/comparator after approval; not core demo requirement |
| Sentence embedding: `BAAI/bge-small-en-v1.5` | Public metadata checked; MIT, not gated; last observed update 2024 | MIT | Similar small local embedding alternative; compare only after approved download; embedding similarity is not identity evidence | Alternative to MiniLM after dependency/model review |
| Small instruction models: `HuggingFaceTB/SmolLM2-135M-Instruct` and `Qwen/Qwen2.5-0.5B-Instruct` | Public metadata checked; both Apache-2.0, not gated; tiny/small parameter classes | Apache-2.0 | CPU/Apple Silicon feasible at small scale but quality/hallucination risk high; no performance claim until benchmark; no external network/telemetry | Optional research-only extraction/summary comparator; never decision authority |
| Medium local models: `microsoft/Phi-3-mini-4k-instruct` (MIT), `meta-llama/Llama-3.2-1B-Instruct` (Llama 3.2 licence, manual gate), `google/gemma-2-2b` (Gemma licence, manual gate) | Public metadata checked; licences/access vary | MIT for Phi-3; custom/gated terms for Llama/Gemma | Larger RAM/compute on N100; custom/gated terms need legal review; model quality not equivalent to verified evidence | Prefer not to depend on gated/custom licences; Phi-3 optional only after explicit download/compute/licence approval; LLM not authoritative |

## 8. Hardware and Deployment Suitability

| Environment | Known/assumed capacity | Suitability | Constraints and next checks |
| --- | --- | --- | --- |
| Existing N100 | 4 vCPU, ~15 GiB visible RAM, ~432 GiB free on the dedicated Samsung filesystem, Python 3.14.4, SQLite 3.46.1; no GPU; service/infrastructure changes unapproved | Standard-library deterministic checks and small tabular scikit-learn models are comfortably within existing capacity; small local embeddings possible; larger LLMs are slow and add model storage/RAM pressure | No packages/models installed; exact CPU instruction set, available swap, wheel compatibility and measured latency/RSS required before any install; model downloads over 100 MB need approval |
| Apple Silicon Mac | Exact model/OS/RAM not verified in this session; unified memory and Metal acceleration likely | Good candidate for offline local model experiments (embedding/small LLM via Metal/CPU) and interactive synthetic review; native arm64 Python wheels typically available for scikit-learn/NumPy/SciPy/PyTorch | Verify exact hardware, Python/architecture, disk, offline model behaviour (local_files_only), telemetry/network disablement, licence/download and reproducibility before use; no cloud services |
| Network/services | No external API, cloud or service changes authorised | Keep all inference offline; no telemetry; no model auto-download during execution | Pin exact model/package versions and hashes; review data protection and licence terms |

## 9. W3 Evidence Architecture Support Assessment

W3 1.1 is **not activated** in production or browsing, and resource findings from GEO61 are carried to W5. Subject to those limits, W3 can express a synthetic selective-adjudication workflow without modifying W3 implementation:

- `ObservationRecord` / `RelationshipRecord`: evidence packet observations, candidate relations, conflict/temporal evidence and automated feature basis.
- `DecisionRecord`: deterministic rule outcome, calibrated automatic assessment, abstention/refusal or escalation decision, with pinned `policy` identity/parameters and `basis_record_ids`.
- `ReviewRecord`: human or independent reviewer confirmation/correction/retraction with explicit kind, limitations, rationale and disagreement; append-only corrections/retractions preserve initial labels.
- `VerificationReceipt`: verifier result and pinned input bundle root.
- Existing uncertainty/evidence tiers and reason codes express deterministic evidence, candidate-only contextual evidence, conflict, refusal and unresolved statuses. Future vocabulary extensions (for example explicit `abstain` / `insufficient-evidence` outcomes) should be treated as a versioned proposal only; no W3 schema change is made by W4.
- Limitations: W3 graph verification currently holds record identities/relationships in memory; public disclosure generation loads full collections; public graph/semantic categories can still enable correlation. A synthetic demo must stay small, private, and research-only; scale improvements belong to W5; public disclosure of demonstration records must remain aggregate/synthetic and not real private evidence.

## 10. Key Findings and Recommended Direction

1. **Use a tiered, evidence-first workflow, not a single classifier:** deterministic verification first; calibrated automated assessment only for bounded low-risk categories; independent corroboration for medium/high-risk disputes; human judgement and explicit abstention for ambiguity/insufficient evidence.
2. **Separate development, calibration and locked evaluation:** active learning is permitted only in a development pool with predeclared quotas and random/stratified controls; final evaluation truth is never seen by candidate/triage/reviewer components or repeatedly tuned against.
3. **Measure workload honestly:** count all human touches (direct labels, independent review, audits, active-learning rounds), not only "escalated" items; use a simulated reviewer for mechanics tests and distinguish that from real human timing/usability evidence.
4. **Preserve disagreement and uncertainty:** no forced single label; report coverage-risk curves, abstention rates, per-stratum error rates, agreement coefficients and unresolved proportion.
5. **Prefer transparent, lightweight, maintained components:** standard-library deterministic rules plus optionally scikit-learn (and MAPIE/crepes conformal methods only after dependency/licence review) on synthetic data; avoid cloud clients, stale libraries, unmaintained annotation platforms and LLM authority.
6. **Keep models optional and advisory:** small local embedding models may help diversity/retrieval; small local LLMs are not justified for initial demo due quality/nondeterminism/compute/privacy/licence risks; no model replaces independent evidence or human ground truth.
7. **Do not touch frozen R10/R3 or GEO59.1:** W4 proposes a separate future study and synthetic demonstration only; all holds remain.

## 11. References and Public Metadata Sources

Standards and project sources:

- [W3 evidence record specification 1.1](W3-EVIDENCE-RECORD-SPEC.md), [W3 privacy threat model](W3-PRIVACY-THREAT-MODEL.md), [GEO60.3 independent review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md) and [W3 standards research](W3-STANDARDS-RESEARCH.md).
- W3C PROV-O/PROV-DM, ISO 14721 OAIS, PREMIS 3.0, RFC 8785, JSON Schema 2020-12 and other standards assessed in [W3 standards research](W3-STANDARDS-RESEARCH.md); limits recorded there remain applicable.

Methods and research literature examples reviewed through public documents on 2nd January 2027:

- [Active Learning for Data Quality Control: A Survey](https://doi.org/10.1145/3663369), ACM Journal of Data and Information Quality, 2024.
- [How to measure uncertainty in uncertainty sampling for active learning](https://link.springer.com/article/10.1007/s10994-021-06003-9), Machine Learning, 2021.
- [Machine learning with a reject option: a survey](https://doi.org/10.1007/s10994-024-06534-x), Machine Learning, 2024.
- [Geifman and El-Yaniv, Selective Classification for Deep Neural Networks](https://arxiv.org/abs/1705.08500).
- [Angelopoulos and Bates, A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty Quantification](https://arxiv.org/abs/2107.07511).
- [The Art of Abstention: Selective Prediction and Error Regularization for Natural Language Processing](https://aclanthology.org/2021.acl-long.84.pdf), ACL 2021.
- [Selective Labeling: How to Radically Lower Data-Labeling Costs for Document Extraction Models](https://aclanthology.org/2023.emnlp-main.233.pdf), EMNLP 2023.
- [Counting on Consensus: Selecting the Right Inter-Annotator Agreement Metric for NLP Annotation and Evaluation](https://aclanthology.org/2026.lrec-1.347.pdf), LREC 2026.
- [Measuring inter-rater reliability for nominal data: which coefficients and confidence intervals are appropriate?](https://bmcmedresmethodol.biomedcentral.com/articles/10.1186/s12874-016-0200-9), BMC Medical Research Methodology, 2016.
- [Active learning with biased non-response to label requests](https://link.springer.com/article/10.1007/s10618-024-01026-x), Data Mining and Knowledge Discovery, 2024.

Public software/model metadata checked 2nd January 2027 (versions, dates and licences recorded in Section 7):

- PyPI project metadata: [`scikit-learn`](https://pypi.org/project/scikit-learn/), [`MAPIE`](https://pypi.org/project/MAPIE/), [`crepes`](https://pypi.org/project/crepes/), [`modAL`](https://pypi.org/project/modAL/), [`modal-python`](https://pypi.org/project/modal-python/), [`small-text`](https://pypi.org/project/small-text/), [`cleanlab`](https://pypi.org/project/cleanlab/), [`uncertainty-toolbox`](https://pypi.org/project/uncertainty-toolbox/), [`netcal`](https://pypi.org/project/netcal/), [`snorkel`](https://pypi.org/project/snorkel/), [`statsmodels`](https://pypi.org/project/statsmodels/), [`krippendorff`](https://pypi.org/project/krippendorff/), [`sentence-transformers`](https://pypi.org/project/sentence-transformers/), [`transformers`](https://pypi.org/project/transformers/), [`llama-cpp-python`](https://pypi.org/project/llama-cpp-python/), [`onnxruntime`](https://pypi.org/project/onnxruntime/), [`label-studio`](https://pypi.org/project/label-studio/), [`argilla`](https://pypi.org/project/argilla/), [`doccano`](https://pypi.org/project/doccano/).
- Project pages: [MAPIE](https://github.com/scikit-learn-contrib/MAPIE), [crepes](https://github.com/henrikbostrom/crepes), [Label Studio Community comparison](https://labelstud.io/guide/label_studio_compare), [Argilla repository](https://github.com/argilla-io/argilla), [llama.cpp Python bindings](https://pypi.org/project/llama-cpp-python/).
- Hugging Face model metadata: [`sentence-transformers/all-MiniLM-L6-v2`](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2), [`BAAI/bge-small-en-v1.5`](https://huggingface.co/BAAI/bge-small-en-v1.5), [`HuggingFaceTB/SmolLM2-135M-Instruct`](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct), [`Qwen/Qwen2.5-0.5B-Instruct`](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct), [`microsoft/Phi-3-mini-4k-instruct`](https://huggingface.co/microsoft/Phi-3-mini-4k-instruct), [`meta-llama/Llama-3.2-1B-Instruct`](https://huggingface.co/meta-llama/Llama-3.2-1B-Instruct), [`google/gemma-2-2b`](https://huggingface.co/google/gemma-2-2b).

These sources are research evidence, not vendored dependencies, endorsements or guarantees of current/future availability. Licences and maintenance must be rechecked before any later installation or adoption.

## 12. W5 Carry-Forward Resource Findings

The following GEO61 independent acceptance findings are carried into W5 and are not solved by W4 planning:

1. **Verifier graph memory:** W3 verifier graph processing retains record identities and relationships in memory; strictly bounded memory independent of record count is not established. W5 should define scale targets, disk-backed/indexed graph verification, resource budgets and measured scaling tests before any collection-wide claim.
2. **Public disclosure whole-collection loading:** W3 public disclosure generation currently loads complete record collections into memory. W5 should design streaming/disk-backed disclosure and verification with explicit memory/disk bounds, without publishing private evidence.
3. **Bounded evidence processing:** the W4 synthetic demonstration is intentionally small; it must not be used as evidence of collection-wide memory or throughput. Any future larger adjudication or evidence store must carry explicit bounded-memory requirements and failure tests into W5.
