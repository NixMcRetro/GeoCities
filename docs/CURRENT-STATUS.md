# 🗺️ GeoCities Reconstruction - Current Project Status

_Last updated: 3rd January 2027 (AEDT unless otherwise noted)._

A preservation-first, private/local reconstruction of GeoCities from the Archive Team collections. See the [README](../README.md) for the project overview and the [current handover](HANDOVER.md) for restart details.

For the current GEO59 record and prior restart maps, see the [GEO59 offline evidence safety census and pre-registration](GEO59-OFFLINE-EVIDENCE-SAFETY-CENSUS.md); the [GEO58 to GEO59 checkpoint](GEO58-TO-GEO59-RESTART-CHECKPOINT.md) records the pre-GEO59 entry and the [GEO57 to GEO58 checkpoint](GEO57-TO-GEO58-RESTART-CHECKPOINT.md) remains historical. GEO58.1 conflict payload recovery, GEO58.2 offline payload comparison and GEO58.3 research closure are complete and accepted on reported evidence. The **GEO59 offline research package is complete and prepared for independent review and public-safe publication**; **GEO59.1 retrieval remains a separate, unapproved future gate** and no new retrieval is authorised. See [GEO59](GEO59-OFFLINE-EVIDENCE-SAFETY-CENSUS.md) and the consolidated [GEO58.3 research closure](GEO58.3-RESEARCH-CLOSURE.md). The [GEO60 strategic review](GEO60-STRATEGIC-REVIEW.md) records the roadmap, feature map and architecture review. Its **Option C balanced incremental delivery path, Long-Term Preservation and Open Development Mandate and W1-W5 development sequence were accepted by the owner on 2nd January 2027**, subject to each package's documented boundaries. W1 and W2 are complete; **GEO60.2 W3 research and research-only prototype** and **GEO60.3 independent conformance, privacy and integrity review corrections** remain research-only and unactivated, with **conditional research-only acceptance recorded in GEO61**; **GEO61 W4 selective adjudication research and planning** is followed by the authorised **GEO61.1 dependency-free synthetic demonstration** (`G0` protocol freeze, `G1` deterministic baseline and `G3` synthetic evaluation) complete on invented synthetic data only, with `G2` calibrated-model work on HOLD and `G4` independent review and owner decision pending; **GEO62 W5 partitioned-scale and local evidence supplement research/proposal** are complete for independent review only, with no W5 implementation, demonstration or real local metadata scan executed; all existing holds remain in force.

## 📊 Current Snapshot

| Item | Current State |
| --- | --- |
| Phase | **Alpha** - preservation-first, private/local reconstruction |
| Ultimate objective | A historically faithful, practically browsable private GeoCities reconstruction, potentially incorporating the full Archive Team collection and complementary sources |
| Current test bed | Bounded ~18 GB source collection used for research, development and validation; interim milestone, not project completion |
| Latest accepted milestones | **GEO58.3** consolidated external recovery and methodology closure (COMPLETE and accepted on reported evidence); **GEO58.2** offline payload comparison (COMPLETE, accepted on reported evidence); **GEO58.1** bounded conflict payload recovery (COMPLETE, 32/32 records across 14/14 targets verified, accepted on reported evidence); **GEO57** editorial standard and repository prose refresh; **GEO56.1** bounded historical payload recovery (23/23 targets, 28/28 records); **GEO55** offline external evidence pilot; **GEO49 Gate 2** cleanup (owner-accepted PASS); **GEO51** persistent service (operational); **R10/R3 Phase 2** preparation (COMPLETE, real Stage A HOLD) |
| Current research package | **GEO59** offline external evidence safety census and validation-sample pre-registration (COMPLETE offline package, independently reviewed and corrected; not owner-accepted as production capability); **GEO59.1** retrieval remains proposed and unapproved |
| Current direction and work packages | **Option C balanced incremental delivery accepted**, with the Long-Term Preservation and Open Development Mandate and W1-W5 development sequence. **W1** and **W2** are complete; **GEO60.2 W3 prototype** and **GEO60.3 review corrections** are complete, conditionally accepted as a research-only baseline and **not activated**; **GEO61 W4 selective adjudication research/planning** and the **GEO61.1 dependency-free synthetic demonstration** (`G0`/`G1`/`G3` complete on invented synthetic data; `G2` HOLD, `G4` pending) are published without any real R10/R3 change; **GEO62 W5 partitioned-scale and local evidence supplement research/proposal** are complete for independent review only, with no implementation, demonstration or real local metadata scan; W5.1 is the recommended next bounded gate subject to review and approval. See [GEO60](GEO60-STRATEGIC-REVIEW.md), [W3 review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md), [W4 research](W4-SELECTIVE-ADJUDICATION-RESEARCH.md), [W4 proposal](W4-SELECTIVE-ADJUDICATION-PROPOSAL.md), [W4 synthetic results](W4-SYNTHETIC-DEMONSTRATION-RESULTS.md), [W5 research](W5-PARTITIONED-SCALE-RESEARCH.md) and [W5 proposal](W5-PARTITIONED-SCALE-PROPOSAL.md). |
| Active work | **W1/W2 complete; W3 research-only prototype conditionally accepted after GEO60.3 corrections and not activated; GEO61 W4 research/planning and GEO61.1 synthetic demonstration (`G0`/`G1`/`G3`) complete on synthetic data only (`G2` HOLD, `G4` pending); GEO62 W5 partitioned-scale/local-evidence research and proposal complete for independent review only, with no implementation, demonstration or real local scan; W5.1 pending separate approval.** GEO59 offline package and review corrections closed; **GEO59.1 retrieval** remains a separate unapproved future gate awaiting explicit owner decision on its exact private request manifest. R10/R3 Phase 2, Stage A, A2, M0-M4, holdout, scoring and reconstruction integration remain HOLD. No new private-target retrieval authorised |
| Immediate decision needed | Remaining owner/review decisions: review GEO62 W5 research/proposal and decide whether to authorise bounded W5.1 dependency-free synthetic implementation; approve, defer or decline GEO59.1's exact request manifest; decide R10/R3 disposition; confirm durable off-N100 backup status before any N100 erasure; decide local supplement processing/hardware expansion; and decide separately whether obsolete experiments/tests or untracked drafts may be archived (no deletion or archival without separate authorisation). **No new retrieval approved** and GEO59.1 remains unapproved. Stage A remains HOLD; the owner does not want an immediate 200-item manual review |
| Safety posture | Originals immutable; no archived-code execution; no live-web fallback; no automatic substitution; no public deployment; no bulk downloads without approval; comparison masks are research-only and require context-bound, fail-closed rules before wider reuse |

## 🚧 Active Work, Next Steps, and Blockers

### Active Work

- **GEO62 W5 partitioned-scale and local evidence supplement (COMPLETE research and planning only; no implementation or demonstration executed):** published [W5 research](W5-PARTITIONED-SCALE-RESEARCH.md) and [W5 proposal](W5-PARTITIONED-SCALE-PROPOSAL.md). Research rechecked existing W2/W3/GEO59 measurements; compared SQLite, DuckDB, Python/external sorting, zstd, WARC/CDXJ tooling, graph libraries, content-addressed/backup tools and archival standards; assessed resource/storage amplification and N100 constraints; and designed a local candidate discovery architecture separate from adjudication. Proposal recommends a dependency-free W5.1 synthetic demonstration using immutable canonical hash-bucket segments, rebuilt SQLite indexes, disk-backed global graph verification, append-only generations, atomic publication/quarantine recovery and streaming public disclosure; includes a risk/failure-mode register (W5-R1 to W5-R22), proposed preregistered synthetic protocol (30k/120k invented records, partitions 1/4/16/64, skew/cross-partition/incremental scenarios, negative/recovery corpus, W5-AC1 to W5-AC12 and budgets) and staged W5.1/W5.2/W5.3 recommendation. No package install, model download, network retrieval, real local archive/private metadata scan, source/baseline rerun, W3 code/schema change, production/browsing/substitution activation, infrastructure change or frozen-study change occurred. W5.1 is the recommended next bounded implementation gate subject to independent review and owner approval.
- **GEO61.1 W4 dependency-free synthetic demonstration (COMPLETE synthetic G0/G1/G3; G2 HOLD; G4 pending):** froze [W4 synthetic protocol](W4-SYNTHETIC-DEMONSTRATION-PROTOCOL.md), 168 invented packets (60 development, 108 evaluation across six strata), deterministic producer, simulated blind reviewer mechanics, scorer, standalone standard-library independent verifier and 21 regression/adversarial tests under commit `1410272681c07ff35b1eceb53879ab347b527d2c`. Public-safe [W4 synthetic results](W4-SYNTHETIC-DEMONSTRATION-RESULTS.md) record 103/108 (95.37%) useful final coverage, 40 evaluation simulated touches (52 including 12 setup touches; 0 actual human touches), 0 incorrect automated acceptances, 0 missing evidence fields, 3 preserved simulated disagreements, failed all-abstain (18/108) and label-permutation (14/108) controls, 0 network attempts, and two independently launched pinned runs with byte-identical deterministic root `83a00491dd098ae8ef1c15270b1f64f2627dc4f412f3ce7064fcc4a0a4d2192e`. Run resource measurements were 601 ms and 580 ms wall, 24,680 KiB and 24,568 KiB peak RSS, 199,377 persistent artefact bytes and 0 network attempts, below the 120 s, 1 GiB, 100 MiB and 0 limits. Tests passed 21/21 locally in 4.015 s. Hidden synthetic truth stayed outside Git; no real R10/R3, GEO59.1, package/model, network, W3 activation/schema change, production integration, infrastructure or W5 work occurred. Hosted Ubuntu 26.04 compatibility run [53298013815](https://github.com/NixMcRetro/GeoCities/actions/runs/53298013815) passed all six jobs (non-scale plus near-ceiling, dense, expanded, larger and other scale shards) with partition checks passing at code commit `1410272`; discovery contains 85 test modules and 566 test methods. A follow-up run [53299077013](https://github.com/NixMcRetro/GeoCities/actions/runs/53299077013) at results commit `56995f6` also passed all six jobs.
- **GEO61 W4 - Selective adjudication research and planning (COMPLETE planning baseline; synthetic demonstration follow-up recorded under GEO61.1 above):** published [W4 selective adjudication research](W4-SELECTIVE-ADJUDICATION-RESEARCH.md) and [W4 proposal](W4-SELECTIVE-ADJUDICATION-PROPOSAL.md). The proposed tiered methodology separates deterministic verification, calibrated automated evidence assessment/abstention, independent corroboration, human judgement and explicit unresolved outcomes; it defines a proposed 108-case frozen synthetic evaluation set plus 60-case development/calibration fixture, blind/leakage controls, risk register and measurable acceptance criteria (workload, false automated acceptance, abstention, evidence sufficiency, reproducibility, resources, independent verification). Maintained software/local-model/hardware assessment prefers lightweight transparent scikit-learn and optional MAPIE/crepes only after approval, defers annotation platforms/LLMs, and records no package/model installed or benchmarked. The planning package itself performed no real Phase 2 adjudication, candidate generation/scoring, frozen-sample change, W3 activation or W5 work; the separately authorised synthetic demonstration is recorded under GEO61.1 above.
- **GEO61 W3 conditional research-only acceptance and additional findings:** ChatGPT independently reviewed the GEO60.3 archive: archive SHA-256 matched; 30 internal manifest entries verified; 21/21 producer/verifier test methods passed; 17/17 canonical vectors passed; 28/28 schema fixture records validated with `jsonschema` 4.26.0; live GitHub HEAD and all six hosted CI jobs confirmed. Additional findings recorded in [GEO60.3 review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md) Section 10: in-memory verifier graph identity/relationship retention and public-disclosure whole-collection loading means strictly record-count-independent memory bounds are unestablished (carry to W5); public graph structure/permitted semantic categories may still enable correlation; seven adapter tests and pilot regression were not independently rerun because the review archive lacked the required pilot implementation. W3 is not reopened absent a blocking defect and remains unactivated.
- **GEO60.3 W3 independent conformance, privacy and integrity review (COMPLETE research-only corrections, conditionally accepted, unactivated):** adversarial review found and corrected correlation-prone public projection identities/roots and field-name redaction (replaced by separately scoped public IDs, positive allowlist sanitised records, public disclosure receipt and private audit mapping), duplicate-key parsing leniency, semantic contradictions, ambiguous append-only graph semantics, missing legacy migration reference remapping, and resource/filesystem limits. Specification updated to 1.1; schema 1.1 added while old schema/fixtures remain preserved; original public projection rejected by default. Full findings, threat model, compatibility/migration and resource assessments and test evidence are in [GEO60.3 review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md) and [threat model](W3-PRIVACY-THREAT-MODEL.md). Nothing is activated in production or browsing; the expensive retained-baseline run was not repeated because adapter record generation/output did not materially change; W4/W5 remain uncommenced and patterns of private sidecar outputs stay outside Git.
- **GEO60.2 W3 - Evidence architecture research and research-only prototype (COMPLETE, unactivated):** resolved the W3 research questions in a minimal versioned [evidence record specification](W3-EVIDENCE-RECORD-SPEC.md), [standards research](W3-STANDARDS-RESEARCH.md), synthetic golden fixtures covering all five record families, content-derived identity without volatile timestamps, append-only backward supersession/retraction, restricted RFC 8785-compatible canonical JSON, privacy projections with distinct identities and replay, streaming/SQLite/external-sort bounded adapter, and an independent verifier. Synthetic adversarial, migration, privacy, determinism and conformance tests passed locally; a bounded read-only sidecar projection and independent verification of the retained three-archive baseline completed without modifying the workspace, with aggregate measurements in [W3 prototype results](W3-RESEARCH-PROTOTYPE-RESULTS.md) and detailed private logs outside Git. **No schema or prototype is activated in production or browsing; no substitution or frozen-study change occurred; W4/W5 remain uncommenced.**
- **GEO60 W1-W3 - Accepted direction and current work packages:** Option C balanced incremental delivery, the Long-Term Preservation and Open Development Mandate and W1-W5 were accepted by the owner on 2nd January 2027. **W1 planning consolidation is complete:** current reading path, glossary, licensing/attribution boundaries and negative-results/rejected-approaches index published; factual corrections include recording the Arquivo.pt index as **6,261,558,739 bytes and 18,338,146 records separately**, describing full-collection scalability as unproven rather than inherently impossible on current hardware, and preserving historical records and untracked drafts unchanged. **W2 reproducible private test-bed demonstration is complete:** deterministic public synthetic build/audit/verification passed (5 entries, 4 distinct payloads, 1 missing reference, 20 verify-browse route checks), 20 public pilot tests passed, and read-only private verification of the retained three-archive baseline passed (82,071 records, 70,310 payload objects, 77,519 presentation files, 604,346 missing references) with unchanged manifest/summary pins. **W3** began as a research-first evidence and uncertainty architecture proposal; GEO60.2 then completed research-only standards review, specification, synthetic fixtures, producer, bounded read-only adapter, independent verifier and measurements, all **unactivated** in production. **W4 and W5 remain on the roadmap and are not commenced.**
- **GEO59 - Offline external evidence safety census and validation-sample pre-registration (COMPLETE offline package):** independent full-index streaming census of the authenticated read-only Arquivo.pt `Geocities.cdxj` (6,261,558,739 bytes; 18,338,146 records) across two runs (18,338,146 parseable records; 17,336,608 unique original URLs; 14,816,505 unique archive digest identifiers; 4,045 WARC filenames; 233,655 exact-URL multi-digest candidate groups; 317,220 revisit records; deterministic summaries byte-identical). A research-only context-bound comparator in `geocities_rebuild/geo59_safety.py` with **27 synthetic tests** passed, reproduced the global-mask false-equivalence defect as `refused`, and was corrected after independent review for legacy raw-text/plaintext/foreign-content and malformed-attribute contexts (18 previously accepted synthetic cases now refused) with complete rule-identity pinning and mandatory rule-v2 digit-length/equality predicates; 38 of 39 preserved HTML payloads had a recognised single terminal footer context (1 ambiguous), and the bounded GEO58.1 pair recheck returned 23 `verified_scoped_token_only_equal` and 1 `meaningful_difference`. Variant-only review confirmed 2 sample targets (3 rows) and 2 associated non-exact conflict digests (4 records), all unresolved. A private pinned-seed pre-registration selected 32 clusters / 44 records across seven fixed strata with zero shortfalls (**12 primary pair clusters: 6 S3 exact-byte controls and 6 S4 conflicting-digest exploratory pairs**), independently verified with 240 checks including all 48 selected/linked source lines. Protocol v1.1 corrected unattainable v1 statistical thresholds before any outcomes and rule v2 added complete identity pins; request rows and count remained identical (the regenerated request manifest changed only for those documented pins/timestamp) and the private collector passed 10/10 synthetic tests. No network request, endpoint preflight, package installation, source/frozen-input change or reconstruction integration occurred. See [GEO59 offline safety census and pre-registration](GEO59-OFFLINE-EVIDENCE-SAFETY-CENSUS.md).
- **GEO56.1 - Bounded historical payload retrieval (COMPLETE):** owner-approved 28 sequential HTTPS GET requests to the official Arquivo.pt original-payload endpoint for the 23-target non-conflict batch. All **28/28 records across 23/23 targets** verified as raw original payloads: 28 HTTP 200 expected Content-Type/magic matches, identity encoding, raw Base32 SHA-1 matched each CDXJ archive digest, independent SHA-256 recorded, and **464,688 response body bytes** received and stored privately. Five two-record targets were byte-identical pairs; all versions were preserved separately. No redirects, HTTP errors or suspected archive-generated responses occurred. No content was rendered or executed, no substitution occurred, and the 14 digest-conflict targets, variant-only targets and wider searches were untouched. See [GEO56 payload recovery pilot](GEO56-PAYLOAD-RECOVERY-PILOT.md).
- **GEO58 - Conflict recovery, comparison and research closure (COMPLETE, accepted on reported evidence):** GEO58.0 and GEO58.0.1 analysed 14 exact digest-conflict targets offline and prepared a separate fail-closed collector. GEO58.1 recovered **32/32** verified payloads across **14/14** conflict targets (**494,226** payload bytes; 36 recovery files and **657,904** bytes including metadata; 0 retries, redirects or failures). GEO58.2 compared **32** payloads across **14** targets and **24** within-target pairs: **0** byte-identical, **23** differing only in attributed analytics-footer token fields after exact masking, and **1** meaningful textual difference with associated resource-reference, script/style, metadata/date and token differences. Combined GEO55, GEO56.1 and GEO58 reconciliation records **60** approved payload requests and stored record bodies, **55** unique payloads, **37/37 exact-hit sample targets** covered, **958,914** total payload bytes, **766,506** unique payload bytes and **5** duplicate records (192,408 bytes). Two variant-only sample targets, two associated non-exact conflict digests (4 records), exact-root replay and merged-dataset revisit/timestamp provenance remain unresolved. The GEO58.2 mask has a global substring masking safety defect outside the verified footer context; context-bound, fail-closed comparison rules are required before wider reuse. See [GEO58.3 research closure](GEO58.3-RESEARCH-CLOSURE.md).
- **R10/R3 - Missing-reference and shared-resource recovery study:** Phase 0 baseline verification/sampling, Phase 1 synthetic hardening and Phase 2 target-truth preparation are complete. The private truth labels are frozen after an isolated automated evidence-only review, not human adjudication; R10/R3 Phase 2, Stage A, A2, M0 to M4, holdout evaluation and scoring remain on HOLD.
- **Documentation and research records:** keep this status, the [research register](RESEARCH-REGISTER.md), [roadmap](ROADMAP.md), [handover](HANDOVER.md) and public aggregate reports current without publishing private evidence.

### Next Steps

1. **Review GEO62 W5 partitioned-scale and local evidence research/proposal and decide the W5.1 gate:** read [W5 research](W5-PARTITIONED-SCALE-RESEARCH.md) and [W5 proposal](W5-PARTITIONED-SCALE-PROPOSAL.md), assess the proposed architecture, risks, budgets and synthetic protocol (W5-AC1 to W5-AC12), and decide whether to authorise a separate bounded W5.1 dependency-free synthetic implementation. No W5 implementation, real local metadata scan, external retrieval, production activation or frozen R10/R3 change is authorised by this planning package; W5.1 must not start before review and approval.
2. **Review GEO61.1 W4 synthetic demonstration (G4) and decide that research line:** read the [W4 synthetic protocol](W4-SYNTHETIC-DEMONSTRATION-PROTOCOL.md), [W4 synthetic results](W4-SYNTHETIC-DEMONSTRATION-RESULTS.md), [W4 research](W4-SELECTIVE-ADJUDICATION-RESEARCH.md) and [W4 proposal](W4-SELECTIVE-ADJUDICATION-PROPOSAL.md), independently reproduce the public synthetic tests and decide whether to retain, revise or stop the research line. `G2` calibrated-model work remains on HOLD pending separate dependency/licence/install approval; W3 remains research-only and unactivated; no production integration, browsing change or real R10/R3 evaluation is authorised by this synthetic demonstration.
3. **Decide GEO59.1 separately:** the **GEO59** offline external evidence safety census and validation-sample pre-registration package is complete in [GEO59](GEO59-OFFLINE-EVIDENCE-SAFETY-CENSUS.md), with its protocol v1.1, private seed, candidate sample and exact proposed request manifest retained privately outside Git. Decide whether to approve, defer or decline the exact GEO59.1 request manifest. **GEO59.1 retrieval remains a separate, unapproved future gate** requiring explicit owner approval; **no new private-target network request is authorised**. Predefined hard safety, attrition, blinded adjudication and no-resampling rules apply if approval is ever given.
4. **Conflict and mask policy:** preserve all historical payload versions and provenance separately, report contradictions and date uncertainty, and never auto-select a preferred version or automatically substitute into reconstructed websites. The GEO58.2 global substring mask is a dataset-scoped research rule only; the GEO59 context-bound comparator is a research-only, fail-closed module with demonstrated bounded scope and is not a production policy. Context-bound, fail-closed comparison rules are required before wider reuse.
5. **R10/R3 HOLD:** the existing private Stage A preflight requires a complete human-adjudicated truth freeze and separate owner approval. R10/R3 Phase 2 frozen inputs, truth labels, masked holdout and candidate methods remain unchanged. No Stage A, Stage A2, real M0-M4, holdout or scoring. The owner does not want an immediate 200-item manual review; W4 research, proposal and the GEO61.1 dependency-free synthetic demonstration document a separate future-study selective-adjudication methodology and synthetic mechanics, but no real adjudication, real evaluation or frozen-study change is authorised or executed.
6. **Preservation gaps:** confirm durable off-N100 copies for the four restricted supplement archives (~17.52 GB) and refreshed local package with the owner; complete owner read-only diagnostics before any N100 disposal decision. The owner's Gate 2 cleanup backup waiver is a cleanup prerequisite decision, not independent verification of these durable copies.
7. **Future expansion:** plan against the not-yet-installed 1 TB source and 2 TB working drives; no substantial downloads, NAS mounts, USB transfers or infrastructure changes without separate approval.

### Outstanding Blockers and Deferred Work

| Blocker / Deferred Item | Impact | Required Resolution |
| --- | --- | --- |
| **External recovery follow-up scope** | GEO56.1 and GEO58.1 payload retrieval are complete; GEO59 offline review confirmed **2 variant-only sample targets** (3 rows), **2 associated non-exact conflict digests** (4 records), exact-root replay behaviour, merged-dataset revisit/timestamp provenance and wider external searches remain unresolved; recovered evidence cannot be auto-substituted | Independently review GEO59 and, if justified later, give separate explicit approval for bounded retrieval (such as the proposed 44-request GEO59.1 gate, currently unapproved); preserve all versions, provenance and uncertainty; no automatic winner selection |
| **R10/R3 target-truth confirmation and Stage A approval** | Real M0 to M4/Stage A evaluation remains on HOLD | Owner/human review of frozen truth, independence/leakage/temporal controls and resource plan, then explicit approval |
| **Independent preservation backup** | N100 is not yet safe to erase; four restricted supplement archives and the refreshed package are not fully backed up off-N100 | Durable independent copies outside the N100; owner read-only diagnostics |
| **Deferred maintenance** | GEO51 post-activation Desktop round-trip, crash restart, delayed-unlock, cold-boot and in-flight workload recovery are not accepted | Separate approved maintenance window; do not treat activation as recovery qualification |
| **Planned large drives and scale** | Full-collection scalability is unproven on current hardware: capacity estimates show the current filesystem cannot simultaneously hold the 688.7 GB compressed corpus plus expanded/indexed working data, and no full-collection ingestion or benchmark has been run | 1 TB source + 2 TB working drives are not installed; GEO62 W5 research/proposal are complete for independent review but no W5 implementation/demo or real local metadata scan is authorised; W5.1 requires separate review/approval; no substantial download authorised |
| **NAS access constraints** | NAS inventory is owner-reported and not mounted on N100; macOS flags Arquivo.pt with a malware warning | Manual USB transfer only with separate approval; persistent data stays on Samsung; never bypass macOS security |

## ✅ Verified Project Baseline

| Evidence Area | Verified Result | Scope and Caveats |
| --- | --- | --- |
| Bounded test-bed inventory | 82,071 entries; 77,521 regular files; 70,310 distinct payloads; **30,959 HTML pages + 60 CSS** (31,019 text sources); 27 hosts overall (26 in selected text-source frame); 2,350 browser candidate site groups | `Geo24-JCN` three-archive baseline; 592 sites under summary's crude grouping |
| Bounded real pilot | A private HTTP pilot served archived HTML and assets, including international GeoCities hosts | Operator-reported functional milestone on 14th December 2026; not complete restoration, visual fidelity or production acceptance |
| Reference and missing-resource audit | 1,057,027 parsed reference occurrences; 604,346 missing references including 483 conflicts; 978 exact-URL conflict keys; 9,362 source-affine references; 192 meta-refresh elements classified | Candidate/observation evidence only; no automatic identity mapping or substitution |
| R10/R3 frozen study inputs | 200 private targets across 8 strata; 6,127 provenance occurrences; 100 masked-holdout truth records; 200 private evidence packets | Private outside Git; not modified by external-evidence work |
| GEO55 Arquivo.pt offline index pilot | 6,261,558,739-byte verified CDXJ source; **39/200 targets have at least one index candidate** (37 exact-URL, 17 variant, 2 variant-only); 161/200 no hit; 23 digest-conflict groups affect 14 targets | Candidates only: no payload fetched, no identity confirmed; 36 `warc/revisit` rows; timestamps 2009 to 2010 with folder-derived caveat |
| GEO56.1 recovered batch | **28/28 exact records across 23/23 targets verified as raw original payloads**; 23 unique archive digests and SHA-256 hashes; 5 byte-identical two-record targets; **464,688** response body bytes received/stored (272,280 unique target bytes); CDXJ compressed length sum 178,417 bytes | All HTTP 200, expected Content-Type/magic, identity Content-Encoding, raw Base32 SHA-1 matched CDXJ; 0 redirects/errors/archive-generated responses; private external-recovery evidence layer only; no substitution |
| GEO58.1 conflict payload recovery | **32/32 requests and records verified** across **14/14** exact conflict targets; 32 unique payloads and archive digests; **494,226** payload bytes; 36 recovery files and **657,904** bytes including metadata; 0 retries/redirects/failures | Raw original-payload archive digest matches; 28 directory-index originals plus 4 exact non-revisit HTML; 2 associated non-exact digests and 4 variant-only records remain unretrieved; no exact-root replay tested; no substitution |
| GEO58.2 offline payload comparison | **32** payloads, **14** targets, **24** within-target pairs: **0** byte-identical, **23** attributed analytics-footer token-only near-duplicates after exact masking, **1** meaningful textual difference with secondary structural, script/style, metadata/date and token differences; 13/14 targets all versions masked-equal | Offline inert analysis only; 12 heuristic cp1252 payloads; bounded validity only; global substring mask has a demonstrated authored-reference false-equivalence defect outside footer context; 23/24 is not a population estimate |
| Combined external recovery | **60** approved payload requests and record bodies (**28 + 32**); **55** unique payloads; **37/37 exact-hit sample targets** covered; **958,914** total payload bytes; **766,506** unique payload bytes; **5** duplicate records (192,408 bytes); **2 variant-only sample targets** unretrieved; **2 associated non-exact conflict digests** unretrieved | External index coverage only, not population recovery or adjudicated reconstruction success; frozen 200-target sample is stratified heuristic; 161 no-hit targets remain unresolved; GEO59 is offline-only and GEO59.1 retrieval is unapproved |
| GEO59 offline safety census and pre-registration | Whole-index census (two deterministic runs): 18,338,146 parseable records; 17,336,608 unique original URLs; 14,816,505 unique digest identifiers; 4,045 WARC filenames; 317,220 revisits; 233,655 exact-URL multi-digest candidate groups. Context-bound comparator 27/27 tests including legacy-context adversarial coverage and rule-v2 predicates; 39 preserved HTML payloads: 38 recognised, 1 ambiguous; bounded 24-pair recheck: 23 scoped token-only, 1 meaningful. Variant-only: 2 targets/3 rows and 2 associated digests/4 records unresolved. Validation pre-registration: 32 clusters/44 records across 7 strata, 0 shortfalls, 12 primary pair clusters (6 S3 exact-byte controls, 6 S4 exploratory conflicting-digest pairs); protocol v1.1 statistical correction; verification 240 checks; proposed 44-request GEO59.1 gate unapproved with collector 10/10 synthetic tests | Metadata/candidate census only; no GEO59 payload retrieval; GEO59.1 endpoint preflight and retrieval not executed; private URLs, digests, seeds and manifests excluded; public code is research-only; rule-v2 complete identity and selection invariants verified separately |
| Synthetic and hardening validation | Current hosted compatibility run `53290991868`: all six Ubuntu 26.04 jobs successful (non-scale plus near-ceiling, dense, expanded, larger and other scale shards) at code commit `db055fe` (GEO60.3 research-only W3 conformance/privacy corrections); repository has 83 test modules and 545 discovered test method definitions. Earlier run `53285659504` passed all six at `4cb4ae2`; earlier run `53262697344` (run 273) passed all six at `e0b27a9`; earlier 15th December cumulative baseline: 410 identities, 408 passed, 2 capability skips | Full compatibility workflow has six jobs (non-scale + five scale shards); docs-only commits do not trigger CI; local non-root environment has known path/permission-sensitive older tests |
| W2 reproducible demonstration | Deterministic synthetic fixture: 5 records, 4 distinct payloads, 1 missing reference; `verify-workspace` PASS with pins; 20 public pilot tests passed; retained three-archive baseline read-only verification PASS (82,071 records, 70,310 payload objects, 77,519 presentation files, 604,346 missing references) | Synthetic fixture illustrative only; private baseline non-probability test bed; full-collection scalability unproven; no original/workspace mutation |
| W3 research-only prototype | Minimal evidence record spec, standards research, synthetic golden fixture with all five record families, independent verifier and adversarial/migration/privacy tests present; read-only baseline sidecar projection and verification completed with aggregate results in [W3 results](W3-RESEARCH-PROTOTYPE-RESULTS.md); W3-specific tests passed locally | Research-only and unactivated; synthetic fixture invented; baseline sidecar is a private non-probability test bed; no production browsing, policy, frozen study or original data changed; full CI result recorded separately |
| Latest cited compatibility evidence | Run `53290991868` (`Ubuntu 26.04 compatibility`): all six jobs successful at exact code commit `db055fe0e5f5c2aac0fcdb3ce98cb69cbeb60534` (non-scale, other, larger, expanded, dense and near-ceiling shards) for GEO60.3 research-only W3 conformance/privacy corrections; preceding run `53285659504` passed all six at `4cb4ae2a9d146211eec91b3a92e0d27b4db71ff6`; run `53262697344` (run 273) passed all six at `e0b27a937b1f7cd4f1e40c7660ffd44c928f8e38`; previous GEO59 run `53258842975` all six at `ec51e47` | Synthetic/automated CI evidence is distinct from private baseline measurements; docs-only commits after code run do not trigger CI; local non-root environment has known path/permission-sensitive older tests |

## Status Legend

| Label | Meaning |
| --- | --- |
| **COMPLETE** | Scoped work is finished, with stated evidence and limitations |
| **ACCEPTED** | Owner or independent acceptance recorded for the stated scope |
| **IN PROGRESS** | Active or continuing work |
| **PROPOSED** | Design, candidate or next step not yet accepted or authorised |
| **DEFERRED** | Explicitly postponed, usually to an approved maintenance window |
| **HOLD** | Blocked on approval or a decision; no gated action is authorised |
| **HISTORICAL** | Retained record from an earlier checkpoint; superseded by later entries and not a current task list |
| **PARTIAL** | Only part of the described scope is verified; limitations are stated |

## 📚 Documentation Map

| Document | Role |
| --- | --- |
| [README](../README.md), [agent instructions](../AGENTS.md) | Public overview, contributor and safety contract |
| [Editorial style](EDITORIAL-STYLE.md) | Australian English, voice, typography, emoji and historical-accuracy standard for project prose |
| [Current handover](HANDOVER.md), [roadmap](ROADMAP.md), [architecture](ARCHITECTURE.md) | Restart, decisions, direction; earlier sections are historical |
| [Preservation audit](PRESERVATION-AUDIT.md) | 1st January 2027 research chronology, artefact inventory, reproducibility evidence, source recovery, clean-install instructions, owner diagnostics and N100-erasure requirements |
| [Scope assessment](SCOPE-ASSESSMENT.md) | Current functionality versus objective, main-collection necessity, necessary/deferred stages and upstream project review |
| [Historical addressing and resolution](HISTORICAL-ADDRESSING-AND-RESOLUTION.md) | URL resolution, shared resources, redirects, username/neighbourhood identity evidence and research gaps |
| [Research register](RESEARCH-REGISTER.md) | Durable register of questions, sources/upstreams, findings, experiments, decisions and next actions |
| [GEO55 external evidence pilot](GEO55-EXTERNAL-EVIDENCE-PILOT.md), [GEO56 payload recovery pilot](GEO56-PAYLOAD-RECOVERY-PILOT.md) | Public aggregate records of the Arquivo.pt index lookup and completed GEO56.1 bounded payload retrieval |
| [GEO58.3 research closure](GEO58.3-RESEARCH-CLOSURE.md) | Public-safe consolidated GEO58 findings, corrected external recovery totals, interpretation boundaries and reusable conflict methodology; private payloads and detailed evidence stay outside Git |
| [GEO59 offline safety census and pre-registration](GEO59-OFFLINE-EVIDENCE-SAFETY-CENSUS.md) | Public-safe aggregate record of the whole-index census, context-bound comparator and tests, token-context recheck, variant-only review, validation-sample pre-registration and proposed unapproved GEO59.1 gate |
| [GEO60 strategic review](GEO60-STRATEGIC-REVIEW.md) | Accepted Option C direction, feature map and architecture audit, long-term viability assessment, archive source strategy and W1-W5 boundaries |
| [Glossary](GLOSSARY.md) | Shared definitions for preservation, identity, evidence, uncertainty and work packages |
| [Licensing and attribution](LICENSING-AND-ATTRIBUTION.md) | AGPL software licence, archive-content boundaries, attribution and third-party policy |
| [Negative results and rejected approaches](NEGATIVE-RESULTS-AND-REJECTED-APPROACHES.md) | Explicit index of rejected approaches, corrected failures and unresolved matters |
| [W2 reproducible test-bed demonstration](W2-REPRODUCIBLE-TEST-BED-DEMONSTRATION.md) | Deterministic public synthetic reproduction and read-only private verification baseline |
| [W3 evidence and uncertainty architecture proposal](W3-EVIDENCE-AND-UNCERTAINTY-ARCHITECTURE-PROPOSAL.md) | Research-first standards, schema, interface, compatibility, migration and verification proposal; not activated |
| [W3 evidence record specification](W3-EVIDENCE-RECORD-SPEC.md) | Research-only minimal versioned record, canonicalisation, identity, projection and migration specification |
| [W3 standards research](W3-STANDARDS-RESEARCH.md) | Verified standards, versions, licences, maintenance and implementation research |
| [W3 research prototype results](W3-RESEARCH-PROTOTYPE-RESULTS.md) | Synthetic goldens, tests, independent verification and bounded retained-baseline measurements; unactivated |
| [W3 specification 1.1](W3-EVIDENCE-RECORD-SPEC.md) | Updated research-only evidence record specification after GEO60.3 review |
| [W4 selective adjudication research](W4-SELECTIVE-ADJUDICATION-RESEARCH.md) | Comparative methods/maintained software/local-model/hardware and W3 support assessment |
| [W4 selective adjudication proposal](W4-SELECTIVE-ADJUDICATION-PROPOSAL.md) | Proposed methodology, synthetic demonstration protocol, risk register and acceptance criteria |
| [W4 synthetic demonstration protocol](W4-SYNTHETIC-DEMONSTRATION-PROTOCOL.md) | Frozen G0 protocol, fixtures, rules, simulated reviewer mechanics, controls and acceptance matrix |
| [W4 synthetic demonstration results](W4-SYNTHETIC-DEMONSTRATION-RESULTS.md) | Public-safe G1/G3 synthetic results, workload, controls, acceptance matrix and resource evidence |
| [W5 partitioned-scale research](W5-PARTITIONED-SCALE-RESEARCH.md) | W5 resource findings, comparative software/standards and storage assessment, and local evidence discovery architecture |
| [W5 partitioned-scale proposal](W5-PARTITIONED-SCALE-PROPOSAL.md) | Proposed partitioned architecture, risk/failure-mode register, synthetic demonstration protocol, acceptance criteria and staged recommendation |
| [GEO60.3 independent conformance review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md) | Adversarial findings/resolution register, compatibility/migration and resource/filesystem assessments |
| [W3 privacy threat model](W3-PRIVACY-THREAT-MODEL.md) | Withdrawn projection risks, disclosure threat analysis, alternatives and residual risks |
| [GEO49.2 storage migration](GEO49.2-STORAGE-MIGRATION.md), [GEO49 recovery/migration](GEO49-RECOVERY-AND-MIGRATION.md), [security review](GEO49-SECURITY-REVIEW.md), [owner runbook](GEO49-OWNER-RUNBOOK.md), [test results](GEO49-TEST-RESULTS.md), [acceptance checklist](GEO49-ACCEPTANCE-CHECKLIST.md), [Gate 2 cleanup](GEO49-GATE2-CLEANUP-PROPOSAL.md) | Storage migration, security, operations, evidence and cleanup records |
| [GEO51 persistent OpenCode service](GEO51-PERSISTENT-OPENCODE-SERVICE.md) | Persistent-service proposal and owner runbook |
| [R10/R3 study plan](R10-R3-RECOVERY-STUDY-PLAN.md), [Phase 0 results](R10-R3-PHASE0-RESULTS.md), [Phase 0 verification](R10-R3-PHASE0-VERIFICATION.md), [Phase 2 proposal](R10-R3-PHASE2-PROPOSAL.md), [Phase 2 implementation](R10-R3-PHASE2-IMPLEMENTATION.md), [truth preparation](R10-R3-PHASE2-TRUTH-PREP.md) | Bounded missing-reference recovery study, frozen inputs and on-HOLD Stage A readiness |
| [Alpha](ALPHA.md), [SQLite catalogue](SQLITE-CATALOGUE.md), [benchmark plan](BENCHMARK-PLAN.md) | Pilot scope, detailed engineering log and experimental methodology |
| [Phase 3](PHASE-3.md), [Phase 4](PHASE-4.md), [Phase 5](PHASE-5.md) | Historical implementation and assurance evidence; not current activation |
| [Phase 5E acceptance](PHASE-5E-ACCEPTANCE.md), [7z gate](7Z-DECODER-GATE.md) | Suspended specialist diagnostics and outstanding assurance requirements |
| [Kernel containment](KERNEL-CONTAINMENT.md), [kernel validation](KERNEL-VALIDATION-PLAN.md), [GEO16 integration](GEO16-CONTAINMENT-INTEGRATION.md) | Containment designs; no operational authorisation |
| [GEO16 native benchmark](GEO16-NATIVE-BENCHMARK.md), [GEO18 receipt review](GEO18-NATIVE-RECEIPT-REVIEW.md) | Historical bounded evidence, not current host capacity or native readiness |
| [Historical coherence](HISTORICAL-COHERENCE.md), [historical rules](HISTORICAL-RULES.md), [legacy audit](LEGACY-AUDIT.md) | Provenance and rules awaiting full adjudication; no automatic execution |
| [23rd November handover](HANDOVER-2026-11-23.md) | Preserved dated snapshot; its old operational instructions are superseded |

## 🛡️ Operational Position

- Alpha, preservation-first, private/local reconstruction. A bounded, operator-approved real TAR.GZ pilot previously served HTML and assets; not unrestricted native ingestion, complete restoration, or production acceptance.
- Active development branch: `main` under NixMcRetro; human author and committer Nix McRetro. Preserve historical/recovery branches. No force-pushes or changes to historical branches.
- Sole target: Ubuntu Server 26.04.1 LTS x86-64; hosted tests use Ubuntu 26.04 containers. Selected native synthetic benchmarks have completed in isolated workspaces; no existing services, disks, Apache or network configuration changes are authorised. No original archive access/download or downloads over 100 MB without separate approval.
- Original compressed captures are authoritative subject to provenance and fixity; Rebuild v5 comparison only. Preserve raw names, case, distinct occurrences, payloads, metadata and evidence. No archived-code execution, live-web fallback, production backend/decoder selection, public deployment, Stage D, or Phase 5F activation. Specialist containment diagnostics are suspended, not waived.
- Work on disposable synthetic inputs; independently verify reconstruction, reference resolution, inventory, catalogue, seals and recovery. Synthetic capacity profiles do not authorise native ingestion or establish hard quotas.

## 📝 About This Log

This is the public, concise operational index. Earlier dated entries in other documents are retained as historical evidence; their branch names, pending results, approval statements and next actions are not necessarily current. The [technical catalogue log](SQLITE-CATALOGUE.md) and independently inspected CI logs govern detailed engineering claims. The permanent private handover remains the separate continuity and evidence record; do not publish private links, original archive material or inventories here.

The complete permanent handover text review is recorded through the 842-paragraph revision inspected on 15th December 2026 AEDT; both comment endpoints returned zero threads. This is a historical record review, not independent re-execution or adjudication of every historical claim. No evidence records have been rewritten. Markdown-only status changes do not trigger the configured CI workflows. Update this index and the detailed catalogue log when a material checkpoint changes; do not duplicate evolving metrics across historical documents.

The 16th December 2026 checkpoint recorded GEO38 activation following GEO37 representative metadata studies and GEO36 synthetic capacity acceptance.

Dates use ordinal day names (for example, 2nd January 2027), headings use Title Case, and milestone entries are grouped in reverse chronological order with natural GEO numbering within each date. New and revised public prose follows the repository [editorial style](EDITORIAL-STYLE.md).

---

## 🏛️ Milestone History

### 3rd January 2027

#### GEO62 - W5 Partitioned-Scale and Local Evidence Supplement Research/Planning

**Status:** research and planning only; complete for independent review under GEO62. Public records: [W5 research](W5-PARTITIONED-SCALE-RESEARCH.md) and [W5 proposal](W5-PARTITIONED-SCALE-PROPOSAL.md). No W5 implementation, synthetic demonstration run, real local metadata scan, package/model install or download, network retrieval, original archive/source mutation, frozen R10/R3 or GEO59.1 access, W3 implementation/schema change or activation, production/browsing/substitution change, infrastructure/service change or W5.1 execution occurred; all previous HOLD conditions remain unchanged. The package compares maintained software and standards, assesses W3 resource findings and N100 storage/latency constraints, proposes an immutable-segment plus rebuildable-SQLite partitioned architecture with independent global verification and streaming disclosure, separates local candidate discovery from adjudication, records W5-R1 to W5-R22 failure modes, proposes a synthetic demonstration protocol with W5-AC1 to W5-AC12 and explicitly labelled estimates versus actual measurements, and recommends W5.1 as the next bounded implementation gate subject to review and owner approval. Markdown-only commit; code baseline remains verified by hosted CI runs [53298013815](https://github.com/NixMcRetro/GeoCities/actions/runs/53298013815) and [53299077013](https://github.com/NixMcRetro/GeoCities/actions/runs/53299077013).

### 2nd January 2027

#### GEO61.1 - W4 Dependency-Free Synthetic Demonstration

**Status:** COMPLETE synthetic `G0` protocol freeze, `G1` deterministic baseline and dependency-free `G3` synthetic evaluation on 168 invented cases; `G2` calibrated-model work remains HOLD and `G4` independent review and owner decision remain pending. Public records: [W4 synthetic protocol](W4-SYNTHETIC-DEMONSTRATION-PROTOCOL.md), [W4 synthetic results](W4-SYNTHETIC-DEMONSTRATION-RESULTS.md) and `fixtures/w4/results/`. Implementing commit `1410272681c07ff35b1eceb53879ab347b527d2c`; hosted Ubuntu 26.04 compatibility run [53298013815](https://github.com/NixMcRetro/GeoCities/actions/runs/53298013815) passed all six jobs (non-scale plus five scale shards) at code commit `1410272`; follow-up run [53299077013](https://github.com/NixMcRetro/GeoCities/actions/runs/53299077013) at results commit `56995f6` also passed all six jobs. Results: 103/108 (95.37%) useful final coverage; 40 evaluation simulated touches and 52 including 12 setup touches with 0 actual human touches; 0 incorrect automated acceptances and 0 missing required evidence fields; 3 preserved simulated disagreements finalised unresolved-disagreement; all-abstain and label-permutation controls failed coverage (18/108 and 14/108); independent verifier PASS; 21/21 local W4 tests passed in 4.015 s; two pinned runs had byte-identical deterministic root `83a00491dd098ae8ef1c15270b1f64f2627dc4f412f3ce7064fcc4a0a4d2192e`; core runs took 601 ms and 580 ms wall, 24,680 KiB and 24,568 KiB peak RSS, 199,377 persistent artefact bytes and 0 network attempts. Hidden synthetic truth was generated after producer/reviewer subprocesses and kept outside Git. No real R10/R3, GEO59.1, package/model, network, W3 activation/schema change, production integration, infrastructure or W5 work occurred; all holds unchanged. See [W4 synthetic results](W4-SYNTHETIC-DEMONSTRATION-RESULTS.md) and [W4 proposal risk update](W4-SELECTIVE-ADJUDICATION-PROPOSAL.md).

#### GEO61 - W3 Conditional Acceptance and W4 Selective Adjudication Research/Planning

**Status:** Planning and research only. ChatGPT independently reviewed the GEO60.3 review archive and granted **conditional research-only acceptance** for W3 (archive SHA-256 matched; 30 internal manifest entries verified; 21/21 producer/verifier test methods passed; 17/17 canonical vectors passed; 28/28 schema fixture records validated with `jsonschema` 4.26.0; live GitHub HEAD and all six hosted CI jobs independently confirmed). Additional findings: in-memory verifier graph retention and whole-collection public-disclosure loading leave strictly record-count-independent memory unestablished; public graph structure/permitted semantic categories may still enable correlation; seven adapter tests and pilot regression were not independently rerun because the archive lacked the required pilot implementation. Resource findings are carried to W5; W3 implementation is not reopened unless a specific blocking defect emerges. W4 research and proposal are complete for independent review only: no demonstration implementation/execution, no real R10/R3 adjudication/candidate generation/scoring, no frozen-sample change, no GEO59.1 retrieval, no W3 production activation, no package/model install/download, no infrastructure/service change and no W5 work. All holds unchanged. See [GEO60.3 review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md), [W4 research](W4-SELECTIVE-ADJUDICATION-RESEARCH.md) and [W4 proposal](W4-SELECTIVE-ADJUDICATION-PROPOSAL.md).

#### GEO60.3 - W3 Independent Conformance, Privacy and Integrity Review

**Status:** Research-only adversarial review and targeted corrections complete. Hosted Ubuntu 26.04 compatibility run `53290991868` passed all six jobs at code commit `db055fe`. Specification 1.1, schema 1.1, corrected public disclosure fixtures/tests and threat model are published; the original 1.0 fixtures/schema are preserved and the unsafe 1.0 public projection is rejected by default. Nothing is activated in production reconstruction, browsing, selection policy, frozen studies or infrastructure; GEO59.1, R10/R3 and all preservation/infrastructure holds remain unchanged; W4/W5 remain uncommenced. See [independent review](W3-INDEPENDENT-CONFORMANCE-REVIEW.md), [threat model](W3-PRIVACY-THREAT-MODEL.md) and [specification 1.1](W3-EVIDENCE-RECORD-SPEC.md).

#### GEO60.2 - W3 Evidence Architecture Research and Research-Only Prototype

**Status:** Research-only W3 specification, standards review, synthetic golden fixtures, producer, bounded read-only adapter, independent verifier and retained-baseline sidecar measurements are complete. Hosted Ubuntu 26.04 compatibility run `53285659504` passed all six jobs (non-scale plus five scale shards, including discovered test partition check) at code commit `4cb4ae2`. Nothing is activated in production reconstruction or browsing; no automatic substitution, live fallback, frozen-study change, archive/workspace mutation, downloads or network retrieval occurred. W4 and W5 remain uncommenced and all existing GEO59.1, R10/R3, infrastructure and preservation HOLD conditions remain unchanged. See [W3 evidence record specification](W3-EVIDENCE-RECORD-SPEC.md), [standards research](W3-STANDARDS-RESEARCH.md) and [prototype results](W3-RESEARCH-PROTOTYPE-RESULTS.md).

#### GEO60 - Option C Accepted; W1-W3 Progress and W3 Architecture Proposal

**Status:** Owner accepted **Option C balanced incremental delivery**, the Long-Term Preservation and Open Development Mandate and the **W1-W5 development sequence** on 2nd January 2027, subject to documented implementation and approval boundaries. **W1 planning consolidation** and **W2 reproducible private test-bed demonstration** are complete. **W3 evidence and uncertainty architecture proposal** is published as a research-first proposal only and is not activated. **W4 and W5 remain on the roadmap without commencement.** All existing GEO59.1, R10/R3, preservation, infrastructure and production HOLD conditions remain unchanged. No original archive, frozen study, untracked draft or production system was modified.

- **W1 planning consolidation:** published current reading path, [Glossary](GLOSSARY.md), [Licensing and attribution](LICENSING-AND-ATTRIBUTION.md) and [Negative results and rejected approaches](NEGATIVE-RESULTS-AND-REJECTED-APPROACHES.md); corrected planning status, Arquivo.pt index bytes/record-count separation, full-collection scalability wording and stale contradictions without deleting historical evidence or untracked drafts.
- **W2 demonstration:** deterministic public synthetic build/verify/audit/browse flow passed; public synthetic fixture source `0d10443b` (471 bytes) produced 5 entries, 4 distinct payloads, 1 missing reference, manifest pin `1c4d4926` and summary pin `29dfe071`; 20 public pilot tests passed in 26.5 s. Read-only private verification of retained three-archive baseline passed with 82,071 records, 70,310 payload objects, 77,519 presentation files and 604,346 missing references at unchanged manifest/summary pins, 41.55 s and 12.84 s verification times, 926 MiB peak RSS. Full-collection scalability remains unproven. See [W2 demonstration](W2-REPRODUCIBLE-TEST-BED-DEMONSTRATION.md).
- **W3 proposal:** research-first architecture covering established standards, reusable interface boundaries, versioned schema direction, compatibility/migration, provenance/uncertainty semantics, independent verification and measurable acceptance criteria. No schema or architecture change is activated. See [W3 architecture proposal](W3-EVIDENCE-AND-UNCERTAINTY-ARCHITECTURE-PROPOSAL.md).
- **Holds and decisions:** GEO59.1, R10/R3 Stage A and real Phase 2, preservation backup/erasure, source expansion and production integration remain gated as recorded above. W4/W5 are not commenced.

#### GEO60 - Strategic Roadmap, Feature Map and Architecture Review

**Status:** Review record accepted by the owner on 2nd January 2027 (see accepted direction entry above); original proposed-review text retained as historical record; recommendations beyond accepted boundaries are not activated. No retrieval, code implementation, frozen-study change, archive mutation, host change or deployment occurred. See [GEO60 strategic review](GEO60-STRATEGIC-REVIEW.md).

- **Baseline:** reviewed authoritative planning/evidence documents, repository implementation (47 Python files across core/scripts/deploy), 80 test modules with 517 discovered test-method definitions, current evidence records and read-only environment measurements. Review baseline HEAD `e97add7`; latest code CI run `53262697344` passed all six jobs at `e0b27a9`.
- **Principal findings:** the bounded `international_pilot` three-archive workflow is the real end-to-end browsing core; catalogue/query/7z/native experiments are valuable but mostly research-only; GEO55-GEO59 external evidence is rigorous but small and not integrated; the largest product gap is a reversible evidence/uncertainty layer; R10/R3 bulk manual review conflicts with owner workload preference; planning docs duplicate/stale status and one backup wording needs owner clarification.
- **Recommended path:** balanced incremental delivery (Option C) over reconstruction-first or evidence-first. Proposed near-term work packages: W1 planning/state consolidation; W2 reproducible private test-bed demonstration; W3 reversible evidence/uncertainty records and browsing display; W4 automation-first selective adjudication protocol proposal (without touching frozen R10/R3); W5 local-supplement/partitioned-scale design. Full-collection architecture and GEO59.1 retrieval remain separate gates.
- **Long-term mandate:** the review evaluates the balanced path against historical fidelity, reproducible independent verification, non-destructive preservation, open documented formats/interfaces, modularity, licensing/attribution, portable accessible deployment, newcomer documentation, maintainability/backup/recovery, negative-results disclosure and sustainability beyond the original maintainer. Raw bytes and static/open formats are viable over all three horizons with stewardship; software, evidence and governance require explicit open contracts, documentation, backup and succession planning. Reusable components are designed for extraction without premature generalisation; GeoCities remains the proving ground.
- **Owner decisions:** strategic path, GEO59.1, R10/R3 disposition, durable backup/N100 erasure confirmation, source expansion/hardware approvals, and experimental/CI consolidation. No proposed change is activated by this review.

#### GEO59 - Offline External Evidence Safety Census and Validation-Sample Pre-Registration

**Status:** COMPLETE offline research package prepared for independent review and public-safe publication; **GEO59.1 retrieval is PROPOSED and NOT APPROVED and was NOT executed**; no network retrieval, package installation, archive mutation, frozen-study modification, reconstruction integration, host infrastructure change, NAS access or Mainframe access occurred. See [GEO59 offline safety census and pre-registration](GEO59-OFFLINE-EVIDENCE-SAFETY-CENSUS.md).

- **Baseline and integrity:** started from verified public head `c402a5f4f778d78b0d304ae8ea040edae98ff4de`; prior GEO58.0 to GEO58.3 integrity manifests rechecked PASS; retained read-only index remained 6,261,558,739 bytes with matching SHA-256; existing untracked GEO58 drafts preserved unchanged.
- **Baseline regression and comparator:** unchanged GEO55 lookup reproduced the authoritative evidence and conflicts bytes and deterministic counts (39 any hit, 37 exact, 17 variant, 2 variant-only, 161 no hit; 110 rows, 98 unique records, 60 digests, 23 conflict groups over 14 targets). New research-only `geocities_rebuild/geo59_safety.py` and `tests/test_geo59_safety.py` implement an explicit-rule, fail-closed, context-bound comparator; **27/27 synthetic tests passed** after independent-review corrections: legacy raw-text/plaintext and foreign-content refusal, mismatched raw closing handling, malformed attribute angle-bracket refusal, complete canonical rule-identity pinning and mandatory rule-v2 digit-length/equality predicates (18 previously accepted synthetic cases now refused). The GEO58.2 global-mask false-equivalence defect was reproduced and blocked as `refused`.
- **Preserved-payload recheck:** 39 existing HTML payloads scanned offline (32 GEO58.1 and 7 GEO56.1), identities verified and inputs unchanged; 38 recognised single terminal footer contexts and 1 ambiguous multiple-footer context; bounded GEO58.1 pair outcome 23 `verified_scoped_token_only_equal` and 1 `meaningful_difference`, with zero network events and no new equivalence for the ambiguous payload.
- **Variant-only review:** 2 sample targets / 3 rows (one casefold target with two same-digest rows and one fragment-strip target, all HTML); 2 associated non-exact conflict digests across 4 records (2 revisits, 2 non-revisit HTML directory-index originals). All remain unresolved candidate-only relationships with no retrieval.
- **Whole-index census:** authenticated index streamed into bounded-cache SQLite and independently repeated; summaries byte-identical. 18,338,146 physical lines and parseable standard-schema records (0 malformed/blank); 16,764,629 unique SURT keys; 17,336,608 unique original URLs; 18,314,059 unique URL/timestamp combinations; 14,816,505 unique digest identifiers; 4,045 WARC filenames; 18,338,146 unique locators; all timestamps valid 14-digit calendar values (2009: 14,550,749; 2010: 3,787,397); 317,220 revisit records; 233,655 exact-URL multi-digest groups covering 468,333 records; 192,941 SURT candidate keys with multiple URLs and digests. Temporary database removed after runs; public aggregate only.
- **Validation pre-registration and proposed gate:** private pinned seed and protocol fixed before outcomes; 32 clusters / 44 records selected across seven fixed strata with zero shortfalls (**12 primary pair clusters: 6 S3 exact-byte controls and 6 S4 conflicting-digest exploratory pairs**; 38 distinct digest identifiers), from an eligible frame of 16,651,610 clusters after exclusions; exact-URL grouping reconciled to 17,336,608 unique original URLs and all 48 selected/linked source lines independently reverified in the read-only index (**240 verification checks passed**). Protocol v1.1 corrected unattainable v1 statistical thresholds before any outcomes and distinguishes exact-byte controls, exploratory S4 pairs and 16 single-record contexts; rule v2 pins complete canonical identity. The proposed GEO59.1 packet records **44 unchanged requests** (40 selected primary plus 4 linked non-revisit originals for 4 S5 revisits; revisit records not directly requested), 32 unique disclosed URLs, 34 unique disclosed timestamps, sequence/retry/redirect/spacing/timeout/size/disk caps, cached provider terms, privacy exposure, fail-closed handling, blinded adjudication and hard safety/attrition/no-resampling gates; request rows/order/count are unchanged and the manifest was regenerated only for documented protocol/rule pins and timestamp. The private collector passed **10/10** offline synthetic tests and actual-manifest preflight with zero live requests. **No GEO59.1 request was made or approved.**

#### GEO58 - Conflict Payload Recovery, Offline Comparison and Research Closure

**Status:** GEO58.1, GEO58.2 and GEO58.3 COMPLETE and accepted on reported evidence; proposed next milestone GEO59 is offline-only and not authorised; GEO59.1 retrieval is a separate, unapproved future gate; R10/R3 Phase 2 (including frozen inputs, truth labels, masked holdout and candidate methods), Stage A, A2, M0 to M4, human truth finalisation, holdout evaluation, scoring and reconstruction integration remain HOLD.

GEO58.0 investigated 14 exact digest-conflict targets offline (32 exact records: 28 revisits and 4 non-revisit HTML; 32 archive digests; 34 associated unique digests). GEO58.0.1 corrected terminology to inferred revisit dependencies and prepared a separate fail-closed collector; synthetic validation passed 9/9. GEO58.1 recovered **32/32** conflict payloads across **14/14** targets (**494,226** payload bytes; 36 files, **657,904** bytes including metadata; 0 retries/redirects/failures). GEO58.2 compared **32** payloads across **24** within-target pairs: **0** byte-identical, **23** differed only in attributed analytics-footer token fields after exact masking, and **1** showed meaningful textual differences with associated reference, script, metadata and token differences; synthetic validation passed 11/11 with zero network events.

Reconciliation against GEO55 and GEO56.1 receipts records **60** approved payload requests and stored record bodies, **55** unique payloads across **37/37 exact-hit targets** in the frozen 200-target sample, **958,914** total payload bytes, **766,506** unique payload bytes and **5** duplicate records (192,408 bytes). Two variant-only sample targets, two associated non-exact conflict digests (4 records), exact-root replay behaviour and the merged-dataset revisit/timestamp discrepancy remain unresolved. Encoding uncertainty remains for 12 heuristic cp1252 payloads, including one C1-byte ambiguity in one target; no replacement characters occurred. Corrections to earlier summaries include GEO55 lookup timing/RSS receipt values, a malformed elapsed-time string in a derived GEO58.1 verification field, digest-conflict group wording, inferred revisit terminology and combined unique-payload counts.

Qualified attribution: the analytics-footer evidence strongly supports a shared server-generated GeoCities/Yahoo visit-analytics footer, but does not independently prove the origin server, injector layer or timestamp semantics. The GEO58.2 mask uses global substring matching and has a safety defect outside the verified footer context: a synthetic authored-reference test shows false equivalence. Its findings are bounded to the 14-target, 32-payload conflict sample; context-bound, fail-closed comparison rules are required before wider reuse. The closure package proposes a reusable six-layer methodology and recommends offline-only GEO59 evidence-safety census and validation-sample pre-registration. See [GEO58.3 research closure](GEO58.3-RESEARCH-CLOSURE.md).

#### GEO53 - GEO49 Gate 2 Complete; R10/R3 Truth Frozen; Stage A on Hold

**Status:** COMPLETE - GEO49 Gate 2 cleanup and R10/R3 Phase 2 target-truth preparation; **HOLD** - Stage A and any real Phase 2 execution.

##### GEO49 Gate 2 Cleanup - Complete

**GEO49 Gate 2 cleanup: COMPLETE - owner execution accepted as PASS (2nd January 2027).** Independent off-device backups were owner-confirmed and the backup audit/checksum/creation requirement waived. The owner executed the hardened staged cleanup and post-check with exit status `0`; receipts include `GEO49_GATE2_CLEANUP_OK`, `GEO49_GATE2_PREFLIGHT_OK 32`, `GEO49_GATE2_WORKSPACE_OK 82071 70310`, `GEO49_GATE2_OPENCODE_HEALTH_OK 445216`, `GEO49_GATE2_MAINFRAME_ISOLATION_OK`, `GEO49_GATE2_POSTCHECK_OK` and `GEO49_GATE2_APPLY_AND_POSTCHECK_OK`. **Aggregate storage result:** Ubuntu SSD usage fell from **11% to 5%** (approximately **25.75 GiB reclaimed**); tmpfs usage fell from **6% to 1%**; encrypted Samsung storage remains healthy at **6%**. The two dry-run defects (helper path argument and expected pre-unmount bindfs source pairing) were corrected with targeted regression tests before execution. Root-only receipts remain private outside Git; sanitised completion record, defects and preserved scope are in [GEO49 Gate 2 cleanup completion](GEO49-GATE2-CLEANUP-PROPOSAL.md). Preserve historical provenance, privacy boundaries, Samsung working data and Mainframe isolation. GEO51 crash-restart, delayed-unlock and cold-boot tests remain deferred maintenance and do not block reconstruction research.

##### R10/R3 Phase 2 Target Truth - Prepared and Frozen; Stage A on Hold

**Ordinary reconstruction work resumed:** R10/R3 missing-reference/shared-resource recovery, [study plan](R10-R3-RECOVERY-STUDY-PLAN.md). Hardened Phase 1 synthetic-only trial at `557db57cda26612fe2b548d8711e1c5ecb12a59a` reported 126 labelled cases, 21 scenario families, 102 negative controls and no false confirmations within that synthetic benchmark. **Phase 0 is complete and provisionally accepted; independent reproducibility verification PASS with zero discrepancies:** host capacity preflight PASS; `Geo24-JCN` `verify-workspace` PASS before and after; aggregate baseline refreshed; deterministic 200-target/eight-stratum sample independently reconstructed and matched exactly (6,127 occurrences; largest target 4,925) with frozen method/temporal fingerprints and private permissions/exclusion verified; aggregate report and limitations at [R10/R3 Phase 0 results](R10-R3-PHASE0-RESULTS.md) and [Phase 0 verification receipt](R10-R3-PHASE0-VERIFICATION.md). The first real Phase 2 execution proposal is in [R10/R3 Phase 2 proposal](R10-R3-PHASE2-PROPOSAL.md). The M0 target-level union rule, real-input adapter and staged A/B/C implementation are in test-only code with synthetic regression tests (`tests/recovery_study_phase2.py`, `tests/test_recovery_study_phase2.py`; 14 new tests pass, 26 combined with frozen Phase 1 tests) documented in [R10/R3 Phase 2 implementation](R10-R3-PHASE2-IMPLEMENTATION.md). Review corrections are implemented and tested: opaque shuffled blinded row IDs with scorer-private mapping; mandatory frozen sample/registration/baseline/config digest authentication with same-buffer hash/parse; negative controls from independently frozen target labels distinguishing confirmed absence of evidence from ambiguity; end-to-end guarded phases; and the staged A/B/C protocol with external digest pins, separate adjudication time and artefact-serialisation-inclusive compute accounting. **Phase 2 target-truth preparation is complete:** frozen inputs authenticated (200 targets/8 strata/6,127 occurrences), 200 private evidence packets and 6,127 provenance records prepared, deterministic 100-record masked-holdout truth prepared, and target labels frozen privately after a separate isolated evidence-only review (automated review, not human adjudication; owner/independent confirmation remains a limitation). Aggregate label distribution: 0 exact/dated/payload, 4 contextual-only, 34 ambiguous/conflicting, 137 no-evidence, 25 unknown; 109 entries retain unresolved notes. Exact private Stage A watchdog instructions/config and a read-only no-method preflight are ready; Stage A remains **on hold** pending human/owner confirmation and explicit approval. **No M0 to M4 real-sample execution, candidate generation, scoring or substitution has occurred.** See [R10/R3 Phase 2 truth preparation](R10-R3-PHASE2-TRUTH-PREP.md). Do not infer population-wide recovery, auto-substitute assets, modify originals or execute Phase 2 before approval.

##### GEO51 Persistent Service - Owner-Activated

**Owner terminal receipt:** GEO51 persistent systemd service repair/activation completed with `GEO51_REPAIRED_AND_ACTIVATED` and exit 0. Corrected startup-metadata guard and GEO49 preflight at `4b742b52e0ae93a35a8e6c5ae3cee3e343140c4e`, CI [53148897735](https://github.com/NixMcRetro/GeoCities/actions/runs/53148897735) reported six successful jobs; final fallback/runbook is `d2dd69c3cb3d4d06bb2b435cf666bd822d8cdb58`. Owner activation verified installed input hashes, mount and research preflight, exact one localhost listener, process supervision/identity and enabled systemd unit. The earlier failed pre-start validation incorrectly required ephemeral OpenCode state metadata; this was fixed. **Post-activation Desktop round-trip, crash restart, delayed-unlock, cold-boot and in-flight workload recovery are not yet accepted**; defer them to an approved maintenance window. No change to Mainframe or Tailscale routing.

##### Continuity and Scope Notes

**GEO53 continuity note (2nd January 2027 AEDT):** GEO49 Gate 2 remains owner-accepted COMPLETE (cleanup and postcheck exit 0; Ubuntu SSD 11% → 5%; Samsung research/source checks and OpenCode health PASS). Phase 0 registered sample reproducibility PASS. Phase 2 staged implementation at [`8aacd6d`](https://github.com/NixMcRetro/GeoCities/commit/8aacd6da4569e28a7f9cbb320a31fae78fe428fe) is synthetic-tested only (14 Phase 2 / 26 combined tests reported PASS; CI [`53165514973`](https://github.com/NixMcRetro/GeoCities/actions/runs/53165514973) success as reported). **Real-data Phase 2 execution remains HOLD.** Target-truth preparation has since completed for review as described below (200 private evidence packets, 100 masked-holdout truth records, privately frozen labels from a separate isolated automated evidence-only review - not human adjudication; owner/human confirmation remains required; exact private Stage A watchdog instructions/config and no-method preflight ready). Independently review the actual evidence/label distribution, reviewer independence limitation/leakage/temporal controls, resource plan and GitHub CI before asking the owner for separate real Stage A approval. Do not start a parallel real candidate study. GEO51 crash/restart/delayed-unlock/cold-boot/in-flight restoration remain deferred maintenance, not research blockers. Keep all private target URLs, labels, evidence, receipts and archive contents outside public Git.

#### GEO55 - Offline External Archival Evidence Pilot and NAS Inventory Supplement - Complete

**Status:** COMPLETE - offline external archival evidence pilot and NAS inventory supplement.

**Aggregate result:** the public Arquivo.pt `Geocities.cdxj` index was acquired (6,261,558,739 bytes; SHA-256 `5e5f302cc5e873bbddc82b8a24c1ea379e766d3026f31ee9ee99b50554407dc2`) through the N100 environment after metadata, terms, storage and resource preflight; the source remains private and read-only on Samsung.

##### Offline Lookup of the Frozen 200-Target Sample

| Result | Targets | Records / Rows |
| --- | ---: | ---: |
| Exact-URL candidate hit | 37 / 200 | 60 records |
| Variant candidate hit | 17 / 200 | 50 records |
| Variant-only hit | 2 | included above |
| Any candidate hit | **39 / 200** | **110 evidence rows** |
| No hit in this index | **161 / 200** | None |

- **98 unique source records**, **69 unique matched URLs**, **60 unique archive digests**, **43 unique WARC filenames**, **110 evidence rows** and **36 `warc/revisit` rows**.
- **23 digest-conflict groups** affect **14 targets**; record timestamps span 2009 to 2010, and Arquivo.pt conversion may assign folder-derived timestamps rather than verified HTTP capture dates.
- All hits are **candidate evidence only**: no payload was fetched, no identity was confirmed, and frozen Phase 0/1 inputs, target truth, the sample and Stage A configuration were unchanged.
- No real M0 to M4, Stage A, Stage A2, holdout evaluation or scoring ran.

##### Owner-Reported NAS Inventory Supplement

- Owner-reported NAS inventory: **~703.75 GiB**; **1,553 numbered 7z sets / 7,751 volumes** with no numbering gaps.
- Compared with public Internet Archive metadata **without reading or hashing payloads**: 29 small auxiliary IA entries absent; 11 `_meta.xml` size differences (+56 B); 99 extra owner files including an unverified plain 46.03 GiB `geocities-H-e` file; no large numbered archive volume missing.
- The NAS is **not mounted on the N100**; external USB is temporary transport only with separate approval; persistent indexes/data stay on Samsung.
- macOS flags Arquivo.pt with a malware warning; **do not bypass macOS security protections**. Continue direct verified acquisition via the N100 and treat external archival content as untrusted.

##### Subsequent Recovery Step

Separately approved targeted payload retrieval and SHA-256 verification was completed by GEO56.1 below for the **23 exact targets without digest conflict**; the **14 conflict targets remain separate and unapproved**. Raw index, target identifiers, detailed evidence/conflicts and NAS inventory JSON remain private outside Git. Aggregate report: [GEO55 external evidence pilot](GEO55-EXTERNAL-EVIDENCE-PILOT.md).

#### GEO56 - Targeted Historical Payload Recovery Research - Hold

**Status:** HISTORICAL - HOLD pending specific privacy approval at this checkpoint; superseded by the GEO56.1 approved retrieval on 2nd January 2027.

##### Retrieval Research

- Official Arquivo.pt access is via URL/timestamp replay APIs: original archived payload at `https://arquivo.pt/noFrame/replay/<timestamp>id_/<url>`; rewritten replay at `/wayback/<timestamp>/<url>` or `/noFrame/replay/<timestamp>/<url>`.
- CDXJ `filename` and `offset` metadata identify WARC records, but **no documented public filename/offset-only retrieval endpoint** and no public Geocities WARC download was found. Internet Archive searches and the public Arquivo WARC URL index did not show Arquivo.pt Geocities WARCs.
- A public documentation example confirmed `id_` returns raw original bytes without replay-frame rewriting; `/wayback` returns rewritten replay content.
- Current documented limits: `/noFrame/replay` 500 requests/60s/IP; APIs 250 requests/60s/IP; HTTP 429 on excess and 503 with `Retry-After` under load.

##### Selected First Batch - Aggregate Only

The private selection manifest contains all exact-URL evidence rows for the **23 targets without digest conflicts**:

| Metric | Value |
| --- | ---: |
| Targets | **23** |
| Exact records | **28** (18 one-record targets, 5 two-record same-digest targets) |
| Unique target URLs / archive digests | 23 / 23 |
| Unique WARC filenames | 21 |
| `warc/revisit` records | **0** |
| MIME records | 15 GIF, 7 HTML, 4 JPEG, 2 MIDI |
| Record years | 22 in 2009; 6 in 2010 |
| CDXJ compressed `length` sum, all 28 records | **178,417 bytes** |

##### Specific Approval Requested

Approval is requested for **28 sequential HTTP GET requests** to official Arquivo.pt original-payload replay URLs of the form `https://arquivo.pt/noFrame/replay/<capture_timestamp>id_/<target_url>` for the **23 selected private target URLs / 28 exact records**.

- Transmits those 23 private target URLs and capture timestamps to `arquivo.pt` in request paths/server logs.
- No sample IDs, labels, evidence packets or bulk target list uploaded; requests are one-by-one at **≥1 s spacing** (far below 500 requests/60s), stopping on persistent errors/429/503 and honouring `Retry-After`.
- Retrieve only raw original archived payload via `id_`; verify available archive digest where applicable; compute independent SHA-256; detect redirects, error pages, replay-modified/archive-generated content; preserve recovered bytes and provenance privately on Samsung in a separate external-recovery evidence layer.
- No automatic substitution into reconstructed websites; no modification of originals, frozen Phase 0/1 files, sample, truth labels or Stage A configuration; no real M0 to M4, Stage A, Stage A2, holdout evaluation or scoring.
- The **14 exact targets with digest conflicts** are excluded from this request and will be handled separately without auto-selecting a winner.

See [GEO56 payload recovery pilot](GEO56-PAYLOAD-RECOVERY-PILOT.md).

#### GEO56.1 - Bounded Historical Payload Retrieval - Complete

**Status:** COMPLETE - owner-approved 28-request retrieval completed with 28/28 records verified.

Owner approval on 2nd January 2027 authorised disclosure of the 23 selected historical target URLs and capture timestamps to Arquivo.pt for the 28 specified original-payload HTTP GET requests. Requests were restricted to HTTPS and the approved `https://arquivo.pt/noFrame/replay/<timestamp>id_/<url>` endpoint, serialised with at least 1 second spacing, one attempt per record (retry limit 0), 30 second socket timeout, 60 second request deadline, 4 MiB raw and 16 MiB decoded limits, no redirect following, and no rendering, execution or embedded-resource loading.

Results: **28/28 records across 23/23 targets** verified as raw original payloads; all HTTP 200; expected Content-Type and payload magic matched for GIF, HTML, JPEG and MIDI; Content-Encoding was identity/absent; raw Base32 SHA-1 matched each CDXJ archive digest; independent SHA-256 was computed and rechecked; five two-record targets were byte-identical pairs; **464,688 actual response body bytes** received and stored read-only (272,280 unique target bytes; CDXJ compressed length reference 178,417 bytes); 0 redirects, HTTP errors or suspected archive-generated responses. Run wall time was 65 seconds (request elapsed sum 37.714 seconds). All raw bytes and provenance remain private in a separate external-recovery evidence layer; no frozen-study or Stage A change, substitution, bulk download or Mainframe change occurred. The 14 digest-conflict targets, variant-only targets and wider searches remain outside scope. See [GEO56 payload recovery pilot](GEO56-PAYLOAD-RECOVERY-PILOT.md).


### 1st January 2027

#### GEO49 - Persistent Recovery, Preservation, and Migration Package

**Status:** HISTORICAL - unprivileged implementation and synthetic qualification complete at this checkpoint; deployment/migration gates later accepted through GEO51 Gate 1, Gate 2 and owner operation.

Unprivileged implementation package prepared in `geocities_rebuild/geo49/`,
`deploy/geo49/` and the controlling [GEO49 recovery and migration plan](GEO49-RECOVERY-AND-MIGRATION.md).
**No privileged installation, service activation, reboot validation, deletion or
live migration has been performed**; owner approval is required at the deployment
gate.

Implemented and synthetically tested:

- Explicit owner-private 32-entry research mount inventory
  (`.geocities-private/geo49/research-mounts.tsv`, SHA-256
  `60b612c0c9f669357065fdfd410da502a18f4f39d8229d7f6673e3551fd9aebb`) validated
  against live `/proc/self/mountinfo` with 0 failures and matching the exact
  observed read-only bindfs command.
- Root-owned manager `geo49_mounts.py` (strict inventory validation, idempotent
  apply that skips exact existing mounts, conflict refusal, rollback of newly
  created mounts on failure, strict verify/stop) and unprivileged
  `geo49_preflight.py` (fails closed on missing `/srv/geocities` ext4 mount with
  verified options, missing/mismatched mounts, access-matrix mismatch, runtime
  metadata/ownership/permission failures; never reads secrets/database content).
- Owner-operated single installer/rollback `deploy/geo49/install.py` with dry-run,
  backups, state manifest, rendered root-owned systemd units and staging tests;
  systemd unit templates for research mounts and native unprivileged OpenCode
  service preserving the exact observed `opencode serve --service --hostname
  127.0.0.1 --port 49374` command/home/state paths and current sessions/config.
- Non-destructive Stage B tooling `migrate.py`: metadata-only inventory,
  deterministic SHA-256 manifests, tamper verification, maintained rsync copy
  planning/apply (no `--delete`), source-unchanged-during-copy check and
  independent-backup precheck (different device + explicit off-N100 confirmation;
  never proves physical custody). Synthetic rsync 3.5.2 copy/verify passed.
- Read-only metadata inventory recorded privately: research mounts 350,109 entries
  / 229,816 files / 26,992,259,290 bytes; `/home/geocities` areas and canonical
  `/srv/geocities` layout mapped in `GEO49-RECOVERY-AND-MIGRATION.md`; private
  `inventory-2027-01-01.json` and `migration-plan.json` record exact owner-review
  details and cleanup inventory. No files were changed outside the working tree
  and private ignored directory.
- 11 new GEO49 synthetic tests pass (`test_geo49_recovery.py`,
  `test_geo49_migration.py`) including direct-source post-migration preflight/unit
  mode; rendered units pass `systemd-analyze verify` without GEO49 diagnostics. A
  live read-only preflight as unprivileged `geocities` returned JSON `"result":
  "PASS"` (32 mounts, `/srv/geocities` mount verified, access matrix verified,
  runtime metadata verified) without reading secrets or changing state.
  Ubuntu 26.04 full compatibility CI run `53092159038` completed **success** for
  all six jobs (non-scale fixture tests plus all five scale shards) at `4210cec`.

##### Untested / Blocking at This Checkpoint

Untested/blocking: privileged install/activation and reboot validation of the new
units; live bindfs apply/stop (only parser/verification of existing mounts and
synthetic runner tested); OpenCode authentication persistence across systemd
restart; safe session/queued-work continuation after reboot (process startup alone
is not acceptance; checkpoint before maintenance and never blindly replay
interrupted operations); OpenCode state relocation via isolated XDG/OPENCODE_DB
pilot; independent off-N100 backups of the four restricted supplements and LUKS
recovery materials; owner/root inventory of `/srv/geocities/preservation` and
`/home/n100` metadata; actual 25 GiB migration and post-cutover removal of
superseded system-SSD working/original copies only after distinct cleanup approval.
Mainframe unaffected and its intentionally held components must remain disabled;
separate recovery recommendation in the plan.

#### GEO49.1 - Deployment Hardening and Recovery Qualification

**Status:** HISTORICAL - release candidate hardened and synthetic qualification complete; production deployment was on HOLD at this checkpoint (later migration accepted under GEO51/GEO49 Gate 2).

**Production deployment remains on HOLD; no privileged installation, service
activation, live mount change, migration, backup copy, deletion, secret access or
Mainframe modification was performed.** Actual ancestry was reconciled:
`ddef173` (GEO50 handover) is an ancestor of local and remote `main` at `f488e1f`
(and of this work); there is no divergence. Prior full compatibility run
`53092159038` passed all six jobs at `4210cec`.

GEO49.1 release candidate `deploy/geo49/release/geo49-1.1.0/` (built by
`deploy/geo49/build_release.py`, with `MANIFEST.sha256` and pinned
`deploy/geo49/release/geo49-1.1.0.sha256`) hardens every requested area:

- Root-controlled staged release package containing all imported modules,
  templates, qualification tool and documents; production installer rejects
  agent-writable roots, verifies exact manifest and expected manifest SHA-256,
  syntax-checks staged units before live writes, and invokes Python with
  `-I -P -B`; installed utilities are root-owned and independent of checkout.
- Transactional install/rollback captures/restores pre-existing unit
  active/enablement states, leaves pre-existing active OpenCode uninterrupted,
  validates complete rollback manifest/backups before live changes, checks
  required stop/disable verification, and retains owned-mount state separately
  from manually established mounts. Independent root-shell recovery does not
  depend on OpenCode.
- Storage identity file `/etc/geocities/storage-identity.json` pins approved
  source/fstype/UUID/options; preflight verifies `/dev/disk/by-uuid` device
  major/minor and workspace `st_dev`, not merely ext4/options; unit binds to
  `srv-geocities.mount` and service fails closed on missing/wrong storage,
  nested/stacked mounts, symlink ancestors, unsafe ownership and access mismatch.
- Migration manifests/verification cover SHA-256, xattrs/POSIX ACL xattrs, hard
  links, exact nanosecond timestamps and metadata; copy restores precise times,
  uses maintained rsync without `--delete`, enforces mounted `/srv/geocities` for
  CLI copy, and rejects backup destinations inside `/srv/geocities` regardless of
  source. Direct-source preflight recursively checks descendant read-only access
  and safe internal symlink behaviour.
- Installed OpenCode exact version verified read-only as **v2.7.0**; official
  v2.7.0 docs/release/session-contract reviewed (durable sessions/inbox,
  write-ahead claims, startup recovery is at-least-once and not exactly-once for
  provider/tool effects). Isolated interruption harness and synthetic fake-server
  test prepared; actual v2.7.0 binary qualification remains pending owner approval.
  Managed service preserves exact `serve --service ... --port 49374` command,
  home/config/state paths and optional root-only env file; no secrets read.

##### Demonstrated Evidence

Demonstrated: **25 GEO49 synthetic tests pass** (existing 11 retained + 14 new
security/transactional/migration/continuation hardening tests), release
manifest/check passes, rendered units verify for mount and direct modes, and live
read-only unprivileged preflight with a temporary identity from the actual
approved mount returned `"result": "PASS"` with 32 mounts, storage identity,
access matrix and runtime metadata verified. Detailed evidence and disposition:
[GEO49 security review](GEO49-SECURITY-REVIEW.md),
[owner runbook](GEO49-OWNER-RUNBOOK.md),
[synthetic test results](GEO49-TEST-RESULTS.md) and
[production acceptance checklist](GEO49-ACCEPTANCE-CHECKLIST.md).
Ubuntu 26.04 full compatibility CI run `53095509784` completed **success** for
all six jobs at `abfa5f2`. The private preservation package was refreshed with
the new bundle and GEO49.1 private artefacts (26,064,184 bytes, 566 checksums
verified, SHA-256
`5514675305000a9c88406491f651725aeb8b3001ffd0f99863936448c924b2c9`; not yet
separately copied off-N100).

##### Pending Approval and Live Evidence at This Checkpoint

Pending owner approval/live evidence: privileged install/cutover/rollback/reboot,
live bindfs apply/stop, wrong-storage/mount-loss propagation, actual v2.7.0
isolated interruption run, authentication persistence validation, real 25 GiB
migration, independent off-N100 backups, owner/root preservation inventory and
separate cleanup approval. Mainframe intentionally untouched/held.

#### GEO49.2 - Immediate Storage Migration Priority

**Status:** HISTORICAL - owner priority directive; the migration was subsequently completed and owner-accepted under GEO51 Gate 1 and GEO49 Gate 2.

Owner priority change: **stop expanding infrastructure/recovery engineering; move
the existing GeoCities environment from the Ubuntu system SSD to `/srv/geocities`
and resume development.** Single practical runbook:
[GEO49.2 immediate storage migration](GEO49.2-STORAGE-MIGRATION.md). It covers
32 historical research sources, repository/working files, OpenCode config/session
DB/attachments/persistent data, temporary working directories and owner-only
preservation materials; uses verified staged copies and controlled cutover with
GEO49.1 migration tools where useful. Original system-SSD copies are retained
temporarily for rollback and removed only after Gate 2 owner approval plus
minimum independent off-N100 backups (four restricted supplements, preservation/
LUKS recovery materials, OpenCode session state). Mainframe remains untouched.
Automatic reboot recovery, interrupted-work orchestration, further hardening and
new release candidates are deferred until after migration. No privileged or
destructive command was executed by the agent.

#### GEO50 - Owner Continuation Checkpoint

**Status:** HISTORICAL - owner continuation checkpoint from the prepared-but-not-yet-deployed migration stage.

**GEO49 is prepared, not deployed.** The owner restored the prior 32/32 read-only research mounts and native GeoCities OpenCode manually after host reboot; existing private OpenCode Desktop connectivity is owner-reported operational. DeepSeek subsequently developed the [GEO49 recovery and migration package](GEO49-RECOVERY-AND-MIGRATION.md), including proposed managed units, staged migration tools and synthetic tests. Privileged installation, service cutover, autonomous reboot recovery, interrupted-job continuation and live data relocation remain **untested and unapproved**.

**Owner's explicit end state:** consolidate GeoCities historical sources, workspace and validated OpenCode state onto the dedicated encrypted Samsung filesystem at `/srv/geocities`; temporary checksum-verified copying is only a migration step, not an acceptable permanently duplicated system-SSD footprint. After verified off-N100 preservation backups, successful service/data cutover and a reviewed exact cleanup inventory, seek distinct owner approval before removing superseded working/original copies. Same-host Samsung copies alone do not meet the independent-backup gate. The four restricted supplements and recovery materials remain a priority.

**Reboot acceptance must include safe continuation, not merely process startup.** Prefer maintained upstream checkpoint/resume support; restore sessions and queued work when safe, never blindly repeat irreversible, externally billed or destructive operations. Intentionally held Mainframe components must remain disabled. Coordinate host-level requirements with Mainframe without crossing account/VM or privilege boundaries.

The **private permanent Google Drive tracker** contains the detailed GEO50 continuation and sensitive inventories; keep those outside this public repository. Start by reading this status, [AGENTS.md](../AGENTS.md), the controlling GEO49 plan and current agent work before changing any shared files. Do not interrupt the live OpenCode agent or activate privileged deployment without an owner-approved, independently reviewed maintenance plan.

#### GEO51 - Gate 1 Owner Acceptance: PASS

**Status:** **ACCEPTED - PASS** (owner acceptance, 1st January 2027; Gate 2 later completed on 2nd January 2027 - see GEO49 Gate 2 above).

**Historical Gate 1 acceptance record (1st January 2027): Gate 1 independently accepted by the owner; Gate 2 was subsequently completed and owner-accepted PASS on 2nd January 2027 - see top section.** The frozen `geo49-1.1.0` release package and preserved historical records remain unchanged.

Independent owner terminal and OpenCode Desktop verification completed successfully; this owner acceptance is separate from hosted CI and agent-run local checks:

- Owner terminal receipts: `GEO49_GATE1_VERIFICATION_OK` (exit 0) and `GEO51_OLD_STORAGE_ISOLATION_OK` (exit 0). Active repository at acceptance: `ca8b845a3c952fb53e269c3f42ba31d74bf2b3de`.
- Research storage: **32/32** trees readable, traversable and read-only; **31/31** populated trees sampled and hashed, with the remaining tree confirmed legitimately empty; both historical dangling symbolic links preserved.
- OpenCode/Desktop: existing Desktop conversations and DeepSeek responses verified. A new attachment was uploaded, read correctly and physically stored on Samsung ext4. All five retained old-state directories reported zero entries newer than the migrated service PID file. Historical attachments were not individually identified, but original temporary storage passed checksum-based migration verification.
- Reported CI is distinct from owner verification: the post-candidate Ubuntu 26.04 compatibility run [53130811746](https://github.com/NixMcRetro/GeoCities/actions/runs/53130811746) completed success for all six jobs at code commit `5d0145b` (synthetic/automated validation); the later docs-only commit `ca8b845` did not trigger CI. The frozen release package remains at manifest SHA-256 `5a034c35666c0cf78871ba3141eefa62053f90ebae935e70edada60f7659c15d`; no new release candidate was created.
- Gate 1 process details and receipts: [GEO49.2 storage migration](GEO49.2-STORAGE-MIGRATION.md), [GEO49 synthetic test results](GEO49-TEST-RESULTS.md) and [handover](HANDOVER.md).

**Gate 2 historically HOLD at Gate 1 acceptance:** later completed by owner-accepted cleanup on 2nd January 2027 after the owner confirmed off-device backups and approved the exact inventory (see top section). Never publish private inventories, UUID, credentials or captured archive data. Mainframe remained untouched; GEO51 crash-recovery/cold-boot checks remain deferred maintenance.

##### Next Substantive Reconstruction Task

**Next substantive reconstruction task:** bounded evidence-led missing-reference and shared-resource recovery study from the existing test-bed aggregate baseline (R10/R3): inspect high-repeat/high-spread unresolved targets in private detail, build an evidence-graded candidate catalogue and sanitised/synthetic regression fixtures, and measure precision/false-positive and temporal-validity limits without automatic merging, live fallback, original mutation or bulk downloads. The [bounded R10/R3 research and experimental plan](R10-R3-RECOVERY-STUDY-PLAN.md) has been amended after independent CONDITIONAL GO review; **Phase 1 synthetic implementation and hardening pass are complete** (21 synthetic scenario families, 126 labelled cases, explicit temporal policy, adversarial ground-truth isolation, content-bound method fingerprint, tested reconstruction-baseline adapter, overflow/truncation, page metrics, host preflight, guarded I/O, atomic receipts and external watchdog timeout/memory/interruption tests). **Phase 0 real-data baseline verification and deterministic sampling are complete:** `Geo24-JCN` integrity verified before and after, aggregate baseline refreshed, host capacity preflight passed, and a deterministic 200-target/8-stratum sample with private registration/sample manifest was frozen locally; **Phase 2 candidate evaluation has not started** and awaits independent approval. No target strings, private pins or archive evidence were published. Aggregate results and limitations: [R10/R3 Phase 0 results](R10-R3-PHASE0-RESULTS.md). Existing backlog: [roadmap](ROADMAP.md), [research register](RESEARCH-REGISTER.md) and [historical addressing requirements](HISTORICAL-ADDRESSING-AND-RESOLUTION.md).

##### OpenCode Persistent-Service Follow-Up

**OpenCode persistent-service follow-up:** proposal and owner runbook
[GEO51 persistent OpenCode service](GEO51-PERSISTENT-OPENCODE-SERVICE.md) prepared
and iterated with owner/independent review. Block 4 startup initially failed
because the guard/preflight required ephemeral OpenCode `xdg-state` runtime
`service.json` before startup; OpenCode v2.7.0 creates that file while running
and removes it on clean shutdown. Guard and GEO49 preflight now allow absent
runtime state metadata while still validating path/type/owner/device/permission
when present; pinned hashes and a minimal owner-executable repair/activation
block are recorded in the runbook. No reboot or Tailscale/encryption/Mainframe
change was performed by the agent. Gate 2 remains HOLD; Mainframe untouched.

#### GEO51 Gate 1 Block 6a - ACL Correction and Historical Dangling Symlinks

**Status:** HISTORICAL - Gate 1 Block 6a ACL correction and symlink policy correction complete.

The Samsung storage cutover has succeeded (repository, OpenCode config/session
database/attachments/persistent data, temporary attachments and environment
configuration on `/srv/geocities`; SQLite integrity verified; service explicitly
started on loopback `127.0.0.1:49374` with existing authentication). Gate 1
was subsequently owner-accepted (see top section); Gate 2 remains **HOLD** until
independent off-N100 backup verification and separate owner approval. No
original data or historical links were removed or rewritten; Mainframe untouched.

- **Direct research ACL correction:** initial direct-source preflight failed
  because original ownership/mode restricted the `geocities` account. Targeted
  POSIX ACLs grant `geocities` read/traverse on directories and read-only access
  on files; original ownership is retained, write restrictions are unchanged,
  and a permission metadata backup exists in the root-only staging area.
- **Historical dangling symlinks:** independent inspection confirmed exactly two
  historical dangling symlinks, present identically as symbolic links in the
  original and migrated trees with relative targets resolving within their
  respective trees, and nonexistent targets in both locations. They are
  preserved unchanged; they are not migration defects and must not be deleted,
  repaired or rewritten.
- **Preflight policy correction:** `geocities_rebuild/geo49/preflight.py` now
  allows only relative, lexically internal, non-escaping, non-cyclic,
  non-special-target dangling symlinks and rejects absolute/escaping/cyclic/
  overlong-chain/special links while retaining read-only traversal checks. Direct
  preflight reports `research_dangling_symlinks_permitted` (expected `2` in this
  test-bed tree). No new release candidate was introduced.
- **Verification:** new regression test covers permitted internal dangling links
  (including an internal dangling chain) and rejected escaping/absolute/cyclic
  links; existing GEO49 tests retained. Local GEO49 suite: **26 tests pass**;
  live unprivileged direct preflight returned `"result": "PASS"` with
  `research_entries: 32`, `research_dangling_symlinks_permitted: 2`, storage
  identity/access matrix/runtime metadata verified. Detailed receipts accompany
  the Gate 1 Block 6a handover. Migration runbook updated with ACL/symlink
  findings and corrected Block 6 verification command.

#### Operations - Actual N100 Cold-Boot Recovery Checkpoint (Owner-Operated)

**Status:** HISTORICAL - owner-operated cold-boot checkpoint completed for storage/access only; partial service recovery noted.

**This supersedes the immediately following pre-reboot HOLD for the completed boot test only.** The owner deliberately rebooted the Ubuntu N100 with console access. The dedicated Samsung GeoCities LUKS volume automatically unlocked and mounted at `/srv/geocities` as ext4 with `rw,nosuid,nodev,noexec`. The existing unprivileged `geocities` access test passed: `sources` read/traverse yes, write no; `work` read/write/traverse yes; `preservation` read/write/traverse no. This demonstrates the actual boot-time storage and access controls, not independent disaster recovery or permission correctness for future sources. Original archives were not erased, migrated, ingested or republished.

##### Partial Recovery, Not All Services Restored

**Partial recovery, not all services restored.** The 32 prior read-only research bind mounts under volatile `/run/geocities-research` were **0** after host reboot. The native `geocities` user's OpenCode process was **absent**; its backend was not restarted or authenticated in this checkpoint. Existing private Tailscale Serve proxy definitions persisted, but their presence does **not** prove the dynamic-port GeoCities service is reachable. The separate Mainframe guest and its OpenCode service were manually recovered and validated independently; that does not qualify GeoCities native agent recovery. Consult the private permanent GEO48 Drive continuation for exact sensitive operational details; do not copy its private content into public GitHub.

##### Diagnostic Caveat and Next Owner-Authorised Operation

A broad read-only `find` under a separate user's home emitted `Permission denied` for an unrelated backup directory and returned no script paths. This is **not** evidence of lost archive data or proof that mount-restoration instructions do not exist. Next owner-authorised operation: locate the exact prior read-only mount map and GeoCities agent startup instructions from persistent evidence, restore only those scoped resources, verify readonly bind flags and the three-area access matrix again, then verify authenticated native OpenCode Desktop and private Tailscale routing before resuming agent research. No automatic replacement with writable/broader mounts, host service changes, migration, or other work without separate owner approval.

##### Outstanding Backup Gate

The independent off-N100 copy of four restricted supplements and Samsung LUKS header/recovery materials is still outstanding; the 512 GB Samsung on the same host is not an off-site backup. Do not interpret a successful mount as permission to erase or repurpose original disks. Existing preservation and evidence-first reconstruction gates remain intact.

#### Operations - Storage and Reboot-Readiness Checkpoint (Owner-Operated)

**Status:** HISTORICAL - owner-configured Samsung encrypted workspace and reboot-readiness checkpoint; later cold-boot test superseded the pre-reboot HOLD for storage only.

The owner configured a previously unmounted internal Samsung MZVKW512HMJP 512 GB NVMe as a **dedicated, encrypted GeoCities research workspace**, separate from Ubuntu's system NVMe and from Mainframe. SMART self-tests and health information passed on both NVMe drives. The Samsung was partitioned as GPT, formatted as LUKS2/ext4 and mounted at `/srv/geocities`, with approximately 464 GiB available when initially mounted. Active mount options were verified as `rw,nosuid,nodev,noexec`.

The owner created and tested three access-separated areas: `/srv/geocities/sources` (root-owned, group `geocities`, mode 0750; agent read/traverse but no write), `/srv/geocities/work` (agent-owned mode 0700; read/write/traverse and file create/remove tested), and `/srv/geocities/preservation` (owner-only, mode 0700; agent denied). The *underlying unmounted mountpoint* is root-owned mode 0700, reducing accidental writes to the Ubuntu system drive if the Samsung is absent. All checks were performed as the unprivileged `geocities` user. Nothing has been migrated or deleted from the existing source archives, research mounts, or project checkout.

The owner added a root-only random keyfile on the encrypted Ubuntu system volume as an additional LUKS keyslot, retained the independent GeoCities passphrase, successfully tested keyfile authentication, and created a restricted LUKS2 header backup on the encrypted system volume. `/etc/crypttab` and `/etc/fstab` now contain generated systemd units for auto-unlock/auto-mount with nonfatal `nofail` handling; two installed initramfs images were inspected and neither listed the GeoCities keyfile. The generated `systemd-cryptsetup@geocities\\x2ddata.service` and `srv-geocities.mount` units were inspected after `daemon-reload`. **Boot-time auto-unlock and remount remain untested; do not declare reboot validation PASS.** An independent off-N100 encrypted header/key recovery copy remains outstanding. Do not publish recovery material, keyfile content, exact sensitive manifests or historical site data.

**Reboot HOLD pending safe operator checkpoint:** latest owner read-only preflight shows low system load (0.11/0.24/0.26), one active QEMU VM under the unrelated Mainframe workstream, and a running GeoCities OpenCode server with a live PTY. No current Samsung filesystem users were reported by `fuser`. These findings **do not prove either workload is idle**. Before a controlled host reboot, save active agent work/checkpoints, confirm VM guest state and owner consent to interrupt both workstreams, and ensure console access to the existing Ubuntu LUKS boot-unlock process. After reboot, verify automatic unlock and mount, restrictive access, all 32 historical read-only research bind mounts, GeoCities OpenCode/Tailscale availability, and Mainframe/VM recovery. No reboot was performed at this checkpoint.

The existing preservation stop remains: four restricted supplement source archives (~17.52 GB) lack verified independent off-N100 copies; the earlier owner-verified initial private preservation package is off-N100 but later local refresh has not been independently confirmed off-N100. The planned larger 1 TB source and 2 TB work drives are not installed. The new 512 GB workspace is a development resource, **not** a substitute for independent backups or the eventual larger drives. Preserve research-first architecture and evidence-led, temporally faithful restoration; do not treat Geo41/43 stages as automatic prerequisites.

> **OWNER SCOPE CHECKPOINT - 1st January 2027 AEDT.** The immediate priority is to determine the **minimum remaining work for useful, preservation-safe private GeoCities browsing**, not to continue the historical Geo41/Geo43 feature sequence automatically. Public `main` was checked at `949160375e9fcde53a87bb010f092f7674bad90a`; the 28th December AEDT weekly Ubuntu compatibility run [52181187179](https://github.com/NixMcRetro/GeoCities/actions/runs/52181187179) completed successfully with all six jobs successful. This confirms that scheduled synthetic CI passed at that head, not that native-scale reconstruction, external archive completeness, site fidelity or production readiness are qualified. The bounded 14th December real TAR.GZ private HTML-and-assets pilot remains the functional baseline.
>
> **Next decision (no automatic implementation):** determine the smallest useful private browsing outcome and inspect what the existing pilot/repository already does. Categorise gaps as **must-have to protect originals or deliver that outcome**, **optional fidelity/scale enhancement**, or **unnecessary for now**. Geo41D2B exact/folded union, Geo41D2C missing-ID shifts, and Geo41E integration remain proposed engineering stages, **not an approved requirement to complete before the owner may call a scoped result useful**. Preserve the unresolved limits and record them candidly; do not promote synthetic success to native or production acceptance. Before treating the N100 as disposable, separately establish where unique GeoCities originals, provenance, private native outputs and backups live. No N100/SSD/Apache/network/service changes, archived-code execution, original downloads, irreversible cleanup, ingestion or deployment without explicit approval. **Mainframe OpenCode is mothballed and must not be modified or restarted as part of GeoCities work.** The private permanent Drive handover holds non-public continuation details; historical sections below remain evidence, not an automatic task list.

#### Objective - Long-Term Objective Clarification

**Status:** ACTIVE GUIDANCE - controlling objective and test-bed scope.

The ultimate objective is a **historically faithful, practically browsable private
GeoCities reconstruction**, potentially incorporating the full Archive Team
collection and complementary sources. The current bounded source collection
(about 18 GB) is primarily a **research, development and validation test bed** for
that eventual archive; successful browsing of the current collection is an interim
milestone, not completion of the project.

The test bed exists to investigate and develop reliable, reversible, auditable
solutions for historical complexities: case-sensitive and case-insensitive URLs and
filesystems; filename collisions, directory naming, URL encoding and redirects;
overlapping/complementary/conflicting archives; merge and conflict policy; distinct
historical versions versus duplicate captures; temporal reconstruction and changes
to dependencies; incomplete captures and cross-source recovery; neighbourhood and
username aliases and site migrations; provenance, capture dates and reconstruction
decisions; and distinguishing authentic historical content from archive-generated
modifications, error pages and placeholders. Reconstruction must not indiscriminately
flatten versions or create misleading cross-period combinations. Existing research
in [HISTORICAL-COHERENCE.md](HISTORICAL-COHERENCE.md), `tests/storage_*` trials,
[LEGACY-AUDIT.md](LEGACY-AUDIT.md), [HISTORICAL-RULES.md](HISTORICAL-RULES.md) and
[SCOPE-ASSESSMENT.md](SCOPE-ASSESSMENT.md) is prior evidence to extend, not discard.

The eventual planned storage is a dedicated **1 TB source/archive drive** and
**2 TB working/processing drive**; the current N100 filesystem is a development
platform, not the permanent capacity limit. The planned drives are not installed;
see the current-versus-future feasibility assessment in
[SCOPE-ASSESSMENT.md](SCOPE-ASSESSMENT.md). The current bounded pilot is a working
interim test-bed baseline, not the final architecture or completion criterion.

#### Research - Historical URL Resolution and Identity Research

**Status:** IN PROGRESS - research observations and candidate evidence; no automatic identity mapping or substitution.

The controlling internal/homestead/regional identity and historical URL/shared-resource
requirements are persisted in [AGENTS.md](../AGENTS.md) and
[Historical addressing, URL resolution and shared resources](HISTORICAL-ADDRESSING-AND-RESOLUTION.md).

##### Reference Audit

The reproducible `reference-audit` command on the retained three-archive
`Geo24-JCN` reconstruction (108.65 s, 926,508 KiB peak RSS) found all major address
quirks in measurable quantities: 1,057,027 parsed reference occurrences across
relative, root-relative, absolute, protocol-relative, HTTPS, query, fragment, base,
CSS, script and frame forms; 3,099 payload digests at multiple URLs and 2,793
payload digests across candidate site prefixes; 978 exact-URL conflict groups all
spanning source archives; 604,346 missing references including 483 conflicts and
substantial `/pictures/`, `/clipart/`, `/images/` and Yahoo!/GeoCities
platform-host gaps; 13,011 same-host username/neighbourhood-shape missing
candidates in one direction and 29,581 in the other; 191 pages with 192
meta-refresh elements (190 with extractable targets, 2 delay-only/no-target); and
no HTTP redirect headers in raw TAR payloads. These are candidate/evidence
observations, not automatic identity mappings.

##### Redirect Audit

The new read-only `redirect-audit` command classified all 192 meta-refresh
elements without following or applying them (55.06 s, 926,008 KiB peak RSS). Four
non-standard syntaxes were preserved explicitly; 190 targets comprised 170
absolute HTTP, 19 relative and 1 root-relative; 37 targets resolve to captured
resources (34 exact, 2 unique-case, 1 directory-index) and 153 are not captured;
143 target path shapes differ from the source page shape. An optional private JSONL
evidence sidecar retains original content/targets, resolution candidates, selected
target hashes, mtime metadata (not capture time), host relation, shape transition
and observation-only/no-follow flags. This supplies direct authored redirect-like
evidence for future time-bounded mapping research, not applied redirects or merged
site identities.

##### Missing-Reference Audit

The new manifest-only read-only `missing-audit` command (9.50 s, 1,104,764 KiB peak
RSS) profiled 604,346 missing occurrences against 264,729 unique exact-string target
URLs: 71,779 repeated targets account for 411,396 occurrences (max 29,638); 30,290
unique targets are referenced by multiple candidate source sites (241,213
occurrences; max 2,233 sites), 4,719 span multiple source archives and 137 multiple
source hosts. Platform/shared-resource candidates include 15,084 `/pictures/`
occurrences across 89 targets, 1,430 `/images/` targets (4,188 occurrences), 89
`yimg` targets (59,644 occurrences) and 14,623 `visit_geocities` targets (29,562
occurrences). These are prioritised recovery/shared-resource research leads, not
identity proofs or automatic substitutions.

##### Implementation and Open Research

Implemented in commit `4afde63`: `missing` and `source_affine` decision records now
retain the original reference (`ref`), missing detail pages display it, and
`verify-workspace` validates the optional field; catalogue regeneration remains
consistent. New synthetic regression fixtures cover reference forms, base/CSS/
frame/script/query/fragment, ambiguous and unique case, encoded spaces, shared
bytes with distinct hosts, temporal version conflicts, and
neighbourhood/username/regional identities with meta-refresh evidence preserved but
not executed/followed. Adds 20 local pilot tests (including meta-refresh parsing,
classification, private evidence sidecar/no-follow checks and missing-population
profiling). Remaining work is explicitly research-led: standards edge cases
(encoded separators/backslashes/schemes), full per-edge decision ledger, further
link/directory/profile/HTTP-header evidence extraction, time-bounded mapping
confidence, targeted shared-resource/recovery experiments cued by the missing
population, and temporal indexing.

#### Research - Research Register and Owner Directive

**Status:** IN PROGRESS - durable research register and controlling owner directive.

The full owner research/engineering directive is persisted through [AGENTS.md](../AGENTS.md),
[CURRENT-STATUS.md](CURRENT-STATUS.md), [ROADMAP.md](ROADMAP.md),
[SCOPE-ASSESSMENT.md](SCOPE-ASSESSMENT.md),
[HISTORICAL-ADDRESSING-AND-RESOLUTION.md](HISTORICAL-ADDRESSING-AND-RESOLUTION.md)
and the new durable [research register](RESEARCH-REGISTER.md). The register holds
questions, reviewed sources/upstream projects, verified findings, unverified claims,
reusable functionality, candidate approaches, experiments, decisions, unresolved
issues and prioritised actions.

The directive's core distinctions are controlling: the current ~18 GB collection is
a research/development/validation test bed, not project completion; time and
historical identity are core requirements, not optional refinements; research-first
review of existing solutions/specifications/research precedes bespoke development;
a missing resource is preferable to confidently displaying the wrong one; and
eventual large-collection/private browsing design must be evaluated against the
planned 1 TB source + 2 TB working drives (not installed).

##### Verified Test-Bed Counts

Verified test-bed counts were reconciled: 82,071 entries, 77,521 regular files,
70,310 distinct payloads, **30,959 HTML pages plus 60 CSS** (31,019 text sources),
592 sites under `summary.json`'s crude grouping versus **2,350 browser candidate
site groups**, **27 hosts overall** (26 in the selected text-source frame),
604,346 missing references, 978 exact-URL conflict keys and 9,362 source-affine
references.

#### Audit - Preservation and Reproducibility Audit

**Status:** COMPLETE with **OPEN BLOCKERS** - audit and initial off-N100 package verification complete; backup and erasure gates remain.

##### Audit, Reproducibility and Source Recoverability

All 32 accessible read-only research mounts were inventoried (229,816 files,
26.99 GB / 25.14 GiB), the public repository was verified from a fresh GitHub clone
at `25da882e0a75fad683572cf0f2f8dfdd2c8de4b9` (42 targeted tests passed in
28.327 s), and a private preservation package was checksum-verified. Full findings,
chronology, artefact classification, missing material, clean-install instructions
and tested reproduction commands are in [Preservation audit](PRESERVATION-AUDIT.md).

Experimental reproducibility verified byte-identical rebuilds of the Geo22-Pilot
reconstruction (7,134 files, 464 MiB, historical commit `b9f6649`) and the Geo26C
catalogue (535,449,600 bytes, historical builder commit `748ab93`). All eight Geo21
source archives (18.13 GB) match published Archive.org MD5/SHA-1 metadata, but
Archive.org now marks the items access-restricted (`access-restricted-item: true`)
and original data files return HTTP 401. Four main-collection files are present in
the public patched torrent (`2DC18F47AFEE0307E138DAB3015EE7E5154766F6`), whose
metadata is retained privately; four supplement archives (17,523,763,033 bytes) are
absent from that torrent, restricted on Archive.org, and not verified as publicly
recoverable. Historical Git code blobs and source snapshots were reconciled; 513
non-Git research file instances (10.3 MB) exist only on the N100 and are retained
in the private package.

##### Preservation Package Copy and Refresh

**Preservation package copy PASS:** the owner copied the initial package to MacBook
Air as `GeoCities-preservation-2027-01-01.tar.xz` and verified SHA-256
`a932a83971098954bc7204927a126bddc404be84d249f5986753cbc9efee42ba` (GREEN). Do not
rerun this completed audit. The local N100 package was refreshed on 1st January 2027
with recovery metadata, a Git bundle through commit `abfa5f2`, aggregate reference,
redirect and missing-audit evidence, the private meta-refresh observation sidecar,
GEO49 private recovery/migration artefacts and updated validation records
(26,064,184 bytes, 566 checksums verified; SHA-256
`5514675305000a9c88406491f651725aeb8b3001ffd0f99863936448c924b2c9`); this
updated local package is not yet separately off-N100.

##### N100 Erasure Gate and Controlling Directive

**The N100 is not yet declared safe to erase.** Before erasure: obtain inventory or
confirmation for the inaccessible `/home/n100` entries (its link count suggests
additional unmounted entries), the external SSD and private Drive handover (targeted
read-only diagnostics are in the preservation audit); and establish durable
off-N100 backup for the four supplement source archives (and ideally all eight).
The eight originals, private streams/evidence and scripts are not in Git; only a
sanitised inventory and findings are published. The 1st January 2027 owner directive
remains controlling: current browsing is an interim test-bed milestone, not project
completion; research-first, historical fidelity, temporal reconstruction, addressing/
identity/shared-resource evidence, authenticity, evaluation and future scalable
architecture remain active priorities. Geo41D2B/D2C/E and extra synthetic capacity
work remain evidence-dependent rather than automatic prerequisites.

#### Assessment - Scope, Recoverability, and Upstream Assessment

**Status:** COMPLETE - scope, recoverability and upstream assessment.

Full assessment is in [Scope, functionality and upstream assessment](SCOPE-ASSESSMENT.md).

- Source recoverability is split: the four main-collection files are present in the
  public patched torrent (metadata SHA-256
  `773dd3f4bf4209f94cac78a80e60dd59d2edda19d0149f80bd715e04f725e7d9`; local
  mirrors file matched the first 12 full 16 MiB piece hashes), while the four
  supplement archives (17.52 GB) are restricted on Archive.org and absent from the
  torrent, so they must be backed up from the N100 before erasure.
- The full 688.7 GB main Archive Team collection is **not required now** for the
  current test-bed milestone; the existing three-archive baseline has 82,071 entries,
  77,521 regular files, 70,310 distinct payloads, 30,959 HTML pages plus 60 CSS
  (31,019 text sources), 592 sites under the summary's crude grouping (2,350 browser
  candidate site groups), and 27 hosts overall (26 in the selected text-source
  frame). It remains a **potential future expansion**: the planned dedicated 1 TB
  source + 2 TB working drives would fit the compressed corpus (~658 GiB with
  supplements) and raw expansion (~849 GiB apparent plus filesystem overhead) if
  augmented with partitioned/streaming/on-demand architecture rather than the
  monolithic pilot. The planned drives are not installed; do not start a
  substantial download now.
- The current implementation meets the bounded test-bed browsing milestone; that is
  **not completion of the ultimate historically faithful reconstruction objective**.
  Current blockers include preservation/operational work (off-N100 package/original
  backups and owner diagnostics) plus longer-term research into temporal
  reconstruction policy, cross-collection recovery, historical URL/alias/merge
  behaviour, representative quirk fixtures and larger-collection architecture.
  Geo41D2B/D2C/E, V3 default promotion, extra capacity profiles and full Phase 5E
  specialist work remain evidence-dependent, not automatic prerequisites.
- Added read-only `verify-workspace` (commit `b6298cf`): checks manifest/summary
  consistency, archive pins, source-member uniqueness, every payload object's size
  and SHA-256, exact payload/presentation file membership, and reference identities.
  Local: retained `Geo22-Objects` verified (13,126 records, 9,773 payload objects,
  12,616 presentation files, 52,913 missing references) in 20.64 s; retained
  `Geo24-JCN` verified (82,071 records, 70,310 payload objects, 77,519 presentation
  files, 604,346 missing references, manifest/summary hashes matching preserved
  pins) in 146.98 s at 926,232 KiB peak RSS. `verify-browse` passed on
  `Geo22-Objects` in 1.83 s. A representative temporal-version regression fixture
  was added (commit `e6f38e2`): 2004/2007 captures of the same page and changed
  dependencies remain distinct, and ambiguous dependencies stay conflicting rather
  than silently mixing; 15 pilot tests passed in 26.394 s. Ubuntu 26.04 fast CI:
  [reconstruction run
  53074805344](https://github.com/NixMcRetro/GeoCities/actions/runs/53074805344) and
  [catalogue run 53074805289](https://github.com/NixMcRetro/GeoCities/actions/runs/53074805289)
  both completed success at exact checkout `b6298cf`; test commit `e6f38e2` passed
  [reconstruction run
  53075657086](https://github.com/NixMcRetro/GeoCities/actions/runs/53075657086).
- Upstream review found no turnkey offline preservation-safe private browser;
  current stdlib pilot remains the smallest adequate implementation. ArchiveTeam's
  patched torrent is retained only for selective recovery; pywb, ReplayWeb.page,
  ArchiveBox, Time-Surfer-Proxy and web crawlers were assessed and not adopted for
  the scoped result.


### 16th December 2026

#### GEO37 Closure and GEO38 Activation

**Status:** COMPLETE - GEO37 closure and GEO38 activation.

The operator-supplied, pin-verified historical metadata diagnostics classified 550757 not-captured reference occurrences into 3669327 conservative exact/folded postings and 1388668 distinct mode/host/path keys. Retained evidence fixity passed. Scope is missing-only metadata-derived observations using recorded source charset, not a complete independent dependency reparse. No historical target strings, paths, payloads or private database uploaded. Multiplicity groups 1/2/3+ comprise 994214/226984/167470 keys and 994214/453968/2221145 postings. The 3+ group represents 12.06% of distinct keys and 60.53% of postings. Gross repeated host/path bytes removed by sharing at 3+ total 104028066 of 182782853 weighted bytes (56.91%); sharing at 2+ could remove another 10583883 bytes but adds 226984 dictionary entries before SQLite overhead. These are logical key-byte estimates, not physical database savings. The private handover records the reported bounded synthetic threshold sensitivity experiment and its limitations; it has not been independently repeated at closure. Retain third-posting promotion, opt-in V3, V1 default, current schemas and all existing count/byte limits. Do not add a storage version or repeat benchmarks without a specific unresolved question.

Geo38 priority: design a bounded representative complete dependency reparse, initially read-only source review and a documented sampling/coverage and resource plan. Distinguish historical metadata from independent parser-complete coverage; preserve source-member identity, raw bytes, all occurrences, fixity and publication recovery. Existing full historical reconstruction exceeds the synthetic source/reference ceilings; do not raise caps or bypass safeguards to force it through. Use separately authorised native derived-payload access only after exact independent pins, approved scope, preflight, expected stop conditions, and output verification are established. No original archive re-extraction, downloads, live fallback, archived code execution, service/network/host changes or public deployment. Latest accepted cumulative runtime/test commit remains `ed9ea60e94165976607ad126cab8b8d17ed5d79f` ([run 49533613543](https://github.com/NixMcRetro/GeoCities/actions/runs/49533613543)); 410 distinct test identities, 408 passed and two established capability skips. All 18 synthetic profile/version combinations qualified in selected native runs. Four existing workflows retained. Documentation-only closure, no new runtime acceptance claim.

#### GEO38 - Bounded Representative Dependency Observation Fixture

**Status:** HISTORICAL - synthetic observation prototype prepared; superseded by acceptance and later historical batches.

Prepared a synthetic-only representative observation prototype under tests/representative_dependency_trial.py and its targeted regression. The diagnostic selects disjoint deterministic cohorts (up to 192 stratified and 64 challenge sources) from the full verified catalogue metadata, retaining full lookup context. Missing-reference density is a selection hint, not total reference density; this is not a probability sample or collection-wide coverage estimate. Only selected synthetic payloads are read, with identity, size, hash, charset, base URL, role, ordinal, canonical outcome and exact/folded probe membership checked or recorded. Limits: 256 selected sources, 100,000 metadata frame sources, 20,000 observed references, 32 MiB payload and observation bytes each, existing per-event/reference limits. The synthetic regression compares a subset with the original full-build observations, verifies cross-archive and source-affine resolution, conflicts, repeated references, unselected targets, and fresh-pass parity; exercises fixity, duplicate membership and budget refusal. Malformed or otherwise unclassified nonterminal observations stop acceptance rather than being silently treated as absent. Private stream only, no production dependency store, presentation publication, native path adapter or native authority. The test candidate is unexecuted at preparation; no new test pass or capacity measurement claimed. Existing full-suite workflow routing remains unchanged. V1 default, opt-in V3, third-posting threshold and all existing limits unchanged. Native derived-payload access still requires separately scoped preservation approval, independently retained input pins, a quiescent filesystem preflight, bounded private scratch, and a verified receipt. Physical V3 sizing remains unmeasured on historical data.

#### GEO38 - Representative Fixture Acceptance and Historical Metadata Selection Gate

**Status:** ACCEPTED (representative fixture and lookup regression); **PROPOSED** at this checkpoint (historical metadata selection and later payload work).

Cumulative [run 49549958689](https://github.com/NixMcRetro/GeoCities/actions/runs/49549958689) completed successfully at exact commit `7e311fcc9c169fefcdd5138a9585fb2c3206f03a`. All six actual job logs inspected; 411 distinct selected test identities, 409 passed, two established capability skips, no failures, duplicates or omissions. Compared actual previous run 49533613543 partition identities: exactly one addition (test_full_lookup_context_and_fresh_reparse), no removals. Non-scale 401 tests in 163.548 s; other six in 136.272 s; larger 88.656 s, expanded 344.468 s, dense 489.674 s, near-ceiling 761.159 s. Separate toolchain check excluded from cumulative count. The synthetic subset and full-catalogue lookup regression is accepted, not historical payload or physical V3 storage acceptance.

Next gate: a separately scoped, operator-approved metadata-only selection and preflight, not a payload reparse. Independently verify the entire legacy catalogue projection against the previously retained manifest pin, check historical count anchors and pre/post fixity, and retain full lookup membership. Recompute the deterministic selection on a fresh verified metadata connection. Privately bind a canonical digest of the frame (stable occurrence identity, payload hash, source size/type, encoding, skip status, stratum and historical missing/conflict counts), ordered selected identities and cohort membership, count/byte budgets, and input pins. Report aggregate frame, selected and excluded counts, cohort-specific strata and missing/conflict/encoding/skip counts, selected total logical payload bytes (including repeated occurrences), largest selected payload, and budget fit. Do not disclose historical URLs or identities publicly. If the proposed 256-source selection exceeds 32 MiB of payload bytes or misses required coverage, stop and review a smaller deterministic selection before reading any payload; do not quietly drop cases or raise limits. Historical malformed references remain an explicit review risk. A separate derived-payload authorisation, canonical-path/fixity checks, fresh independent reparse, and private bounded output acceptance remain required. Existing synthetic prototype does not yet provide a native adapter or physical allocation forecast. No changes to production parser, storage, limits, promotion threshold, workflows, or publication safeguards.

#### GEO38 - Native Metadata Selection Accepted

**Status:** ACCEPTED - metadata-only selection and preflight.

Operator-supplied Mac-to-N100 launcher output reports exact accepted repository tree and transferred code digest verification, GEO38_SELECTION_PASS in 34.091 s, fresh selection parity, retained metadata fixity and no required category coverage gaps. This is metadata-only acceptance; remote files were not independently reopened by ChatGPT. Frame 31,019 text sources (30,959 HTML, 60 CSS), three archives, 26 hosts, 18 recorded charsets, 197 strata, 360,939,040 logical payload bytes, 604,346 historical missing occurrences, 483 conflicts and 16 malformed occurrences. Selected 192 representative plus 64 challenge sources, 247 HTML and nine CSS, 30,763 excluded. Selected 10,066,868 logical bytes (9.60 MiB, 30.0% of 32 MiB cap), all archives/hosts/charsets, four confidence categories, three density and size bands, 192 of 197 strata, zero skipped sources. Not a probability sample or full collection coverage. Representative/challenge missing counts 7,348/34,090, combined 41,438; conflict counts 7/90, malformed 0/2. Challenge is deliberately concentrated in one archive/host and cp1252 heuristic HTML. Counts reconcile to retained frame. Historical missing occurrences alone exceed 20,000 observation limit for the combined selection and challenge cohort if historical parity holds; resolved and local-fragment observations add further work. Do not raise caps or silently truncate; preserve accepted selection and plan deterministic whole-source sub-batches with independent limits, review strict malformed refusal and unknown full observation counts before separately authorised payload access. No original archive, payload, or service access authorised; no physical V3 allocation or native reparse result. V1 default, V3 opt-in, threshold three and existing workflows/caps unchanged.

#### GEO39A - Native Metadata-Only Batch Proposal Accepted

**Status:** ACCEPTED - native metadata-only batch proposal.

Operator-reported native launcher completed with matching fresh plans and two packet fixity checks. Fifteen deterministic whole-source batches reconcile all 256 selected sources, 41,438 historical missing occurrences, 97 conflicts, two malformed occurrences, and 10,066,868 logical payload bytes. Six representative batches (192 sources) and nine challenge batches (64 sources); 14 candidates, one isolated malformed-risk singleton (batch 14, 262 historical missing occurrences, one conflict, two malformed occurrences). Maximum candidate historical missing count 4,983; maximum candidate logical payload 1,242,401 B. Planning targets 5,000 historical missing occurrences, 32 sources and 4 MiB per candidate; existing hard 20,000 total references and 32 MiB payload/event limits unchanged. Missing-only headroom is not a guarantee of complete observation fit. No source omitted; no historical payload read or independent native reparse acceptance. Retain rejected streams as private evidence, subdivide only at whole-source boundaries under approved scope, and require review for a singleton exceeding hard limits or strict malformed refusal. A private reader prototype passed two fresh invented-fixture reads and 16 negative cases; native full-catalogue integration, packet/plan binding and two-pass canonical observation verification remain outstanding. Separate explicit preservation approval is required before historical derived-payload access. No physical historical V3 sizing claim, capacity/default/threshold change, or workflow change. V1 remains default, V3 opt-in, third-posting promotion retained.

#### GEO39B - Native Synthetic Full-Catalogue Integration Accepted

**Status:** ACCEPTED - native synthetic full-catalogue integration.

Operator-reported N100 synthetic qualification completed successfully using exact accepted runtime/test tree efb791ac52328072b6286f9e30f7ada28bbb4880. Initial launcher stopped because its checksum-record parser incorrectly consumed the first line of build summary stdout; corrected resume verified retained code and fixture pins, reused the invented fixture without rebuilding or downloading again, and completed two fresh observation processes with exact stream, receipt and strict refusal parity. Nine synthetic batches, eight candidates covering 255 sources and one malformed-review source; 325 accepted observations, 1,064 probe postings, 341,296 event bytes and 12,808 logical payload bytes. Outcomes: 191 local fragments, 67 exact, 64 not-captured, one same-source exact, one conflict, one unsupported URL. Three capacity and three pin refusals plus one malformed refusal; standalone reader also passed 16 negative cases. No historical payloads accessed or actual historical batches processed. Operator output, not independently reopened remote evidence. This qualifies the bounded synthetic reader/packet/plan/parser integration, not historical parser completeness or physical V3 capacity. Next prepare historical batch 1 only (32 sources, 541,605 logical payload bytes, 704 historical missing occurrences) with independently pinned retained metadata, full catalogue context, fresh read/verification processes and explicit separate preservation approval before historical derived-payload access. No original archives, reimport, publication, service changes, capacity increases, default/threshold or workflow changes. V1 remains default, V3 opt-in, third-posting promotion retained.

#### GEO39C - Historical Batch 1 Accepted

**Status:** ACCEPTED - historical batch 1.

Operator-reported N100 execution of explicitly approved read-only derived-payload batch 1 completed with exact fresh-process stream and receipt parity, metadata fixity, and per-source historical missing-audit parity. All 32 selected sources, 541,605 logical payload bytes, 1,182 complete references, 7,936 probe postings, and 1,211,756 canonical event bytes per pass. Outcomes: 368 exact, 22 local fragments, 627 not captured, seven same-source directory index, 79 same-source exact, one same-source unique case, one unique case, and 77 unsupported URLs. The 627 not-captured and 77 terminal unsupported references reconcile all 704 historical missing occurrences; no malformed or conflict outcome. Indexed 1,083, local fragment 22, terminal unsupported/unclassified 77. Reference, payload and event caps consumed 5.91%, 1.61% and 3.61% respectively; no capacity increase justified by this batch. Native operator evidence, not independently reopened remote evidence. Shared accepted parser/resolver parity is not independent browser completeness or proof of physical V3 storage capacity. Only batch 1 accepted; remaining 224 sources across 14 batches not yet reparsed or approved. Next propose representative batches 2-6 only under separately explicit preservation approval, preserving whole-source boundaries, independent metadata and stream verification, exact historical audit and current per-batch limits; no automatic progression to challenge batches or malformed review. Original archives, reimport, archived-code execution, live fallback, host/service changes, deployment, capacity, workflow, default and threshold changes remain excluded. V1 remains default, V3 opt-in, third-posting promotion retained.

#### GEO39D - Representative Historical Cohort Accepted

**Status:** ACCEPTED - representative historical cohort (batches 1 to 6).

Operator-reported N100 sequential execution completed batches 2-6 with two fresh processes per batch, exact stream and receipt parity, metadata fixity, and per-source historical missing-audit parity. Together with accepted batch 1, all 192 representative sources are accepted: 4,472,237 logical payload bytes, 9,383 complete observations, 65,044 probe postings and 10,113,799 canonical event bytes (one pass per batch). Indexed 9,007, local fragments 65, terminal unsupported URLs 311. Historical missing audit: 7,030 not captured, 311 unsupported URLs and seven conflicting candidates reconcile all 7,348 missing occurrences; no malformed outcomes. Batch 6 contains 4,720 observations and 5,037,218 event bytes, the maximum observed reference and event usage (23.6% and 15.0% of unchanged limits); maximum payload 1,242,401 bytes in batch 3 (3.7%). No capacity increase justified. Native operator evidence, not independently reopened remote evidence; shared parser/resolver parity does not prove independent browser completeness or physical V3 capacity. Representative cohort complete, 75% of selected sample accepted. Next propose separately approved challenge candidates 7-13 and 15 only (63 sources, 5,523,798 logical bytes, 33,828 historical missing occurrences, 89 conflicts), sequential whole-source batches, two fresh processes each, unchanged per-pass limits, stop on first failure. Malformed-review batch 14 remains separately gated, and no previous batch is to be repeated. No original archive reads, reimport, archived-code execution, live fallback, deployment, host/service, workflow, capacity/default/threshold changes. V1 remains default, V3 opt-in, third-posting promotion retained.

#### GEO39E - Challenge Candidates Accepted and GEO40 Handover

**Status:** ACCEPTED - challenge candidates; GEO40 handover.

Operator-reported sequential N100 execution completed challenge batches 7-13 and 15, two independent processes per batch, with exact stream and receipt parity, metadata fixity, and historical missing-audit parity. The 63 additional sources yielded 36,842 references, 238,307 probe postings, 37,707,218 canonical event bytes and 5,523,798 logical payload bytes per combined single pass. All 33,828 historical missing occurrences reconcile to 31,452 not captured, 2,287 unsupported URLs, and 89 conflicts. Combined accepted representative and challenge candidates: 255 of 256 sources (14 batches), 46,225 references, 303,351 postings, 47,821,017 event bytes, 9,996,035 logical payload bytes, and exact parity for 41,176 historical missing occurrences including 96 conflicts. No accepted malformed outcomes. Highest measured per-pass reference and event usage in batch 12: 5,364 references (26.82%) and 5,517,025 event bytes (16.44%); largest payload in batch 3: 1,242,401 bytes (3.70%). No capacity increase justified. Batch 14 remains an unaccessed, separately gated malformed-review singleton (70,833 logical bytes, 262 historical missing occurrences, one conflict and two recorded malformed occurrences). Geo40 begins with read-only review and a proposed separately approved, bounded adjudication of this singleton; a reproducible strict refusal is evidence, not successful complete reparse. Preserve partial evidence and do not weaken the resolver or silently discard the source. Plan physical V3 storage measurement only from qualified evidence, distinguishing logical stream volume from physical database size and retaining coverage limitations. No independent browser parser completeness claim; native operator evidence was not independently reopened in chat. No repetition of accepted batches, original archive access, reimport, archived-code execution, live fallback, deployment, host/service, capacity, workflow, default or threshold changes. V1 remains default, V3 opt-in, third-posting promotion retained.

#### GEO40C - Malformed-Source Adjudication

**Status:** COMPLETE - diagnostic by strict refusal; **PARTIAL**, no complete source reparse accepted.

Operator-reported native diagnostic of the separately approved malformed-review singleton completed with two fresh processes and exact diagnostic parity, metadata fixity, historical prefix parity and first historical malformed match. Strict resolver unclassified-reference refusal at ordinal 120; 119 preceding references (90 indexed, 29 terminal unsupported), 720 postings, 126,789 partial canonical event bytes, 70,833 logical payload bytes. Prefix outcomes 15 exact, 74 not captured, 29 unsupported URLs and one conflict reconcile 104 historical missing occurrences. The second recorded malformed occurrence and remaining historical audit are not verified; no complete source reparse accepted. All 15 selected batches now have a disposition, but only 14 batches and 255 of 256 sources are complete accepted observations. Preserve partial evidence separately; do not add it to qualified complete streams or repeat the diagnostic. Native operator output, not independently reopened remote evidence. Next qualify a bounded adapter from retained accepted observation streams to matched disposable V1/V2/V3 storage measurements with separate approval before native historical evidence access; measure actual main-file and allocated bytes, per-object pages/indexes, probe multiplicity, journals/WAL/temp peak, RSS and semantic parity, separately by cohort and combined. No physical historical sizing or capacity increase established. V1 default, V3 opt-in, third-posting promotion, existing limits and four workflows unchanged.

#### GEO40D-F - Physical Capacity Study and Closeout

**Status:** COMPLETE / ACCEPTED - physical capacity study and closeout.

Native synthetic qualification passed: nine diagnostic layouts and three full-coverage production-writer comparisons, exact semantic projections and matching main-file sizes, fixture fixity and 29 negative checks. The combined sparse invented fixture (eight text sources, 543 references, 4,248 postings) used 577,536/512,000/520,192 main-file bytes for V1/V2/V3; V3 was 1.60% larger than V2. This establishes the diagnostic method, not a universal V3 advantage.

Separately approved native historical measurement passed: all 14 accepted batches and both retained passes/receipts verified, metadata and evidence fixity preserved, batch 14 excluded, nine matched diagnostic layouts, 255 sources, 46,225 references, 303,351 postings. No historical payload reparse or production publication. Python 3.14.4, SQLite 3.46.1. Main-file bytes V1/V2/V3: representative 10,694,656/9,256,960/8,466,432; challenge 40,452,096/34,672,640/25,083,904; combined 51,113,984/44,064,768/33,120,256. V3 saves 20.83%, 37.99% and 35.20% against V1 respectively; combined V3 saves 24.84% against V2. Combined allocated bytes 51,118,080/44,068,864/33,124,352, sampled peak allocated bytes 51,150,848/44,101,632/33,169,408, elapsed seconds 3.170144/3.108099/5.177815, isolated fork-child peak RSS 382,444/382,280/381,848 KiB including inherited projection. Page size 4,096, freelist zero in all nine layouts. Combined 74,498 distinct keys: 43,740 singleton, 10,423 doubleton, 20,335 with at least three postings; 238,765 promoted postings (78.71%). V3 probe-related pages including key index total 9,773,056 bytes versus 20,717,568 V2 probe bytes, a 52.83% reduction. Sampled visible file peaks are lower bounds, not a total scratch quota; timings are single observations, not performance guarantees.

Decision: retain V1 default, V3 opt-in, third-posting promotion, existing 256 MiB main-file ceiling and 100,000 reference ceiling, existing per-batch bounds and four workflows. V3 is preferred for further separately authorised dependency-storage development, not yet a production default or capacity increase. Combined V3 uses 12.34% of the current database ceiling at 46.225% of the reference ceiling, but the selected cohorts are not a probability sample: 255 of 256 selected sources are accepted, 31,019 text sources in the frame, five unrepresented strata in the original selection, challenge density deliberately biased, one malformed-review source adjudicated by strict refusal only. Do not extrapolate to frame-wide capacity, relax classification, claim independent browser completeness or rerun accepted evidence. Native results are operator-reported, remote files not independently reopened in chat. Geo40 physical study complete; next engineering phase should address bounded dependency-store coverage and production integration design without reopening original archives or historical payloads, and require separate approval for any historical access, capacity/default change, host/service change or deployment. Preserve all private evidence and accepted runtime/test baseline.

#### GEO41A - Bounded Dependency-Store Collection Design

**Status:** PROPOSED - design only; implementation and acceptance followed in later milestones.

See [bounded dependency-store collections](BOUNDED-DEPENDENCY-COLLECTION.md) for the proposed whole-source shard plan, separate coverage/receipt/collection seal, global lookup and ordering, audit and query contracts, and synthetic implementation gates. Geo40 historical evidence is closed. First prototype must remain within existing aggregate limits; any larger collection capacity or production integration requires separate approval. V1 default, V3 opt-in, third-posting promotion, four workflows and accepted runtime/test baseline unchanged. Design only; no new native work or runtime acceptance claim.

#### GEO41B - Metadata-Only Coverage Planner

**Status:** HISTORICAL - experimental planner described; accepted in the following entry.

Experimental pure planner and exact-byte verifier implemented for independently authenticated full catalogue rows in catalogue order. Deterministic whole-source shards, explicit skipped/parser-required states, occurrence identities, payload metadata, independent pins and strict aggregate planning bounds (10,000 text sources, 500,000 scanned rows, 128 MiB logical payload, 32 MiB maximum shard payload target, 256 shards and 8 MiB plan). No reference count estimation or publication authority. Four invented-fixture unit methods with positive and refusal subcases and local compilation passed; applicable full CI pending. No current writer/API/default/threshold/workflow changes, historical access or native task. Next shard writer/reader with separately scoped receipt and authenticated catalogue adapter, subject to CI acceptance.

#### GEO41B Acceptance and GEO41C1 - Pinned Catalogue Adapter

**Status:** ACCEPTED (GEO41B); **PROPOSED** at this checkpoint (GEO41C1 adapter).

Geo41B accepted: exact commit 9c28516ea99320781d9987fdd6e54f1b3729435d, compatibility run 49597478696, all six jobs successful, 415 discovered methods including four new planner methods, 413 passed and two established skips. New experimental metadata adapter requires independent manifest and database pins, opens via existing catalogue verification, enumerates all occurrence rows in order, validates the raw-row identity projection and independently rederives the plan. Local compilation, mocked opener with real in-memory SQLite and four pure planner tests passed; full real synthetic catalogue adapter integration and new CI pending. No store construction, shard receipt, collection seal, historical read or operational change. Next scoped writer/reader and collection parity after acceptance.

#### GEO41C1 Acceptance and GEO41C2A - Scoped Observation Validation

**Status:** ACCEPTED (GEO41C1); **PROPOSED** at this checkpoint (GEO41C2A validation).

Geo41C1 accepted: exact commit ff0c08133289d372f60ec2ba6b26a302232e876a, compatibility run 49600532750, all six jobs successful, 417 discovered methods, 415 passed and two established skips. Both new catalogue adapter tests passed. Geo41C2A adds an experimental independently pinned, full-catalogue scoped observation validator. It checks exact whole-source order, skipped and zero-reference coverage, reference ordinals and strict outcomes using the unchanged resolver, bounded event bytes and reference counts, distinct shard terminator and EOF, and canonical stream digest and outcome totals. No database, shard receipt, collection seal or publication authority is created. Three new invented-fixture test methods cover scope, interruption, strict refusal and pin mismatch; CI acceptance pending. Existing writer, layouts, default, promotion threshold, capacity limits and workflows unchanged. Next implement the isolated shard SQLite writer/reader and independently pinned receipts on this validated stream, followed by collection-wide audit, query and numbering parity. No historical reads or host changes.

#### GEO41C2B - Synthetic Physical Shard Storage Candidate

**Status:** HISTORICAL - candidate pending CI at this checkpoint; later collection/query milestones followed.

Experimental fresh-output shard writer and read-only verifier use existing V1/V2/V3 schemas and adaptive third-posting logic, a distinct database application ID and shard receipt. The writer validates the ordered observation stream, independently reopens the database, verifies exact source/ref order, canonical observations, strict full-catalogue outcomes, expected postings and absence of extras, schema, geometry, fixity and integrity, and publishes the scoped receipt last. Independent database and receipt pins are required at reopen. Three invented-fixture methods cover layout parity, global asset resolution, promotion, independent pins, interruption and repinned corruption. Candidate pending CI; no claim of collection-wide budgets, missing/affinity audit parity, publication authority or independent parser completeness. Existing complete-store reader and writer, defaults, limits and workflows unchanged. Collection seal and aggregate audit/query parity remain separate milestones. No historical or native access.

#### GEO41D1 - Collection Seal and Global Audit Candidate

**Status:** ACCEPTED - collection seal and global audit candidate (accepted at `85da4eb`).

Experimental collection verifier authenticates complete ordered shard membership and independent plan/database/receipt pins, preflights aggregate main database bytes, enforces aggregate sources/references/event bytes, independently streams exact missing and affinity records in global order, verifies outcome totals, and seals separately with ordered immutable pins and reference offsets. Three invented-fixture methods cover mixed V1/V2/V3, swapped/missing/duplicate shards, aggregate refusal, independently pinned seal and equal-count wrong missing audit. Candidate requires CI; no query cursor, posting union, missing-ID shift, publication or independent reparse authority. Existing complete-store and workflows/defaults/caps untouched. No historical/native access. Next add nonempty affinity parity, bounded ordered global query and shift tests before integration.

#### GEO43 - GEO41D2A Global Reference Pages

**Status:** PROPOSED / IN PROGRESS at this checkpoint - global reference pages candidate; exact/folded posting unions and missing-ID shifts remain open.

Geo41D1 accepted at `85da4eb04ece2945306224a8298fac253521b915`, run [49612308423](https://github.com/NixMcRetro/GeoCities/actions/runs/49612308423): six jobs, 426 discovered, 424 passed, two established skips. Experimental collection reference pages reverify all independently pinned shards before returning a bounded page; global positions derive from verified cumulative reference offsets. Cursors bind to a separately supplied seal pin. Proposed mixed-layout complete-store parity and nonempty affinity/missing-audit refusal fixtures require full CI; no acceptance yet. Exact/folded posting unions and missing-ID shifts remain open. No publication authority, native access, capacity, default, threshold or workflow changes.


### 15th December 2026

#### GEO33 - Dedicated Scale Budget and Near-Ceiling Pair

**Status:** HISTORICAL - dedicated near-ceiling pair and updated timeout checkpoint; superseded by later accepted runs.

Actual dedicated run [49448547597](https://github.com/NixMcRetro/GeoCities/actions/runs/49448547597) checked out `2771667a5c2db8bb94415b2b2de1fb9cc284322b`, entered the near-ceiling fixture about 15.5 minutes after checkout and was cancelled at approximately 20 minutes. Actual full run [49448547652](https://github.com/NixMcRetro/GeoCities/actions/runs/49448547652), same checkout, completed the near-ceiling fixture in approximately 10 minutes and the entire 408-test suite in 2206.164 s (406 passed, two existing skips). These observations are not controlled host timings. Increase the dedicated job timeout to 45 minutes to accommodate the existing workload, the additional opt-in v1/v2 paired renewal at 223,488 references, and hosted variance; reassess against actual logs. Keep all nine dedicated tests, all five baseline profiles, earlier pairs, full cumulative discovery, weekly/manual coverage, and all logical and physical limits. The new pair uses the same pinned published corpus and existing ordered reference/probe digest, semantic verification, fixity, allocation and timing assertions. No runtime schema, default, archive or native change. New CI results pending; do not claim acceptance until actual checkout and logs are inspected.

##### Historical CI Evidence Snapshot

| Scope | Actual result | Run |
| --- | --- | --- |
| Cumulative accepted baseline, e7f7c70 | 406 tests, 404 passed, 2 capability skips, 0 errors; 1183.317 s | [49432446525](https://github.com/NixMcRetro/GeoCities/actions/runs/49432446525) |
| Dedicated attribution, 48b685e | 9 tests, 8 passed, 1 error; 673.097 s | [49435788561](https://github.com/NixMcRetro/GeoCities/actions/runs/49435788561) |
| Cumulative attribution, 48b685e | 407 tests, 404 passed, 1 error, 2 capability skips; 1381.064 s | [49435788417](https://github.com/NixMcRetro/GeoCities/actions/runs/49435788417) |
| Corrected near-ceiling fixture, a33c1f8 | 9/9 passed, 1009.097 s | [49439402206](https://github.com/NixMcRetro/GeoCities/actions/runs/49439402206) |
| Corrected cumulative fixture, a33c1f8 | 407 tests, 405 passed, 2 capability skips, 0 errors; 1136.153 s | [49439402198](https://github.com/NixMcRetro/GeoCities/actions/runs/49439402198) |

Exact tested commits: [e7f7c700](https://github.com/NixMcRetro/GeoCities/commit/e7f7c7003f20b8db11d1e7fbda59d5ab6427ca9c), [48b685e](https://github.com/NixMcRetro/GeoCities/commit/48b685e444738cda42173793033ead79a9a198f3), [a33c1f8](https://github.com/NixMcRetro/GeoCities/commit/a33c1f8d9aad2aec388cc870e0458bcaa43f699a). Recheck current main and actual run logs on restart. The sole new error was a correctly enforced retained single-archive missing-reference report guard; prior four fixtures passed. The corrected fixture keeps the intended count while replacing excess missing references with stable references. The two existing skips concern unavailable C compiler/liblzma development headers and unavailable/not-permitted fs-verity.

##### Synthetic Capacity and Storage

| Profile | Verified text sources | Verified references | Corrected dedicated scale DB bytes |
| --- | ---: | ---: | ---: |
| Moderate | 528 | 1,696 | 1,732,608 |
| Larger | 4,160 | 29,824 | 30,019,584 |
| Expanded | 10,240 | 112,640 | 115,396,608 |
| Dense | 13,312 | 204,032 | 210,489,344 |
| Corrected near-ceiling | 13,824 | 223,488 | 230,633,472 |

Dense canonical events 85,900,483 B (64.00% of 128 MiB), largest event 458 B; DB ~200.71 MiB (78.40% of 256 MiB). Actual 1,558,528 postings, 80 distinct keys, 2,982 B distinct host/path vs 54,507,264 B repeated host/path, 14,052,511 B repeated source identity column. Complete dbstat allocation: refs 105,332,736 B, probes 78,778,368 B, unique refs index 18,149,376 B, other objects 8,204,288 B; no unattributed or freelist pages. Full-run allocation differed by 24,576 B. Dedicated dense sampled filesystem delta 988,708,864 B / 72,533 inodes; not a hard peak or quota. Synthetic target reuse is not representative native distribution.

Corrected near-ceiling verified: 13,824 / 14,000 sources, 223,488 / 225,000 references, 92,160 final missing, 1,714,176 postings / 80 distinct keys, 94,911,005 canonical input B and 230,633,472 DB B (219.95 MiB, 85.92% of 256 MiB). Fixture retained missing including recoverable 94,464 (single-archive report ceiling 100,000). Both runs exactly match logical counts, main DB pages and every dbstat object allocation; zero freelist/unattributed pages. Dedicated/full clean 110.964769/111.048522 s; incremental 142.812108/143.208432 s; filesystem sampled total 1,039,708,160/1,037,672,448 B, 74,581/74,418 inodes, not hard peak/quota. Existing count and byte ceilings unchanged. Dedicated scale timeout was 20 minutes at the measured cancellation; Geo33 candidate increases it to 45 minutes, pending CI.

##### GEO33 Engineering Gates at This Checkpoint

1. Both corrected runs accepted from actual logs and exact checkout. Preserve all five scale profiles and existing cumulative tests; report every failure and do not bypass readiness checks. Preserve active CI instead of superseding it with a push that cancels the running workflow.
2. Activate the opt-in physical storage v2 candidate for validation from [detached draft cf4b9bb](https://github.com/NixMcRetro/GeoCities/commit/cf4b9bb40e7f595f64889591db139b0ad874e467). Default v1 remains unchanged; canonical event protocol 1, original identities and JSON preserved. Includes joined reference parity, tamper refusal, mixed-version recovery and a 29,824-reference paired renewal experiment with dbstat, timing and foreign-key diagnostics. Fast 46/46 and dedicated scale 9/9 accepted; paired 29,824-reference renewal measured 30,003,200 B (v1) versus 25,161,728 B (v2), 16.14% less, exact reference/probe and semantic parity. Full cumulative validation accepted: 408 tests, 406 passed, two unchanged capability skips, zero failures, exact checkout 50c9291. Both runs reproduced identical paired allocations. Dense paired renewal accepted in full CI: 210,464,768 B (v1) vs 179,326,976 B (v2), 14.79% saved; dedicated pair 210,489,344 vs 179,335,168 B (14.80%) completed before dedicated cancellation during near-ceiling fixture at approximately the 20-minute limit. Full 49448547652 passed 408 tests (406 pass, two capability skips), all five v1 baseline profiles and both pairs. Default remains v1; no native forecast.
3. Design an opt-in adaptive probe representation as a separate physical format candidate; retain v1/v2 readability, canonical event semantics, bounded scratch, exact logical probe order, keyset/impact parity, independent reparse and recovery. Isolated hybrid diagnostics are not full-store savings. Rebalance dedicated scale scheduling or budget from measured duration, preserving all fixtures and full coverage; do not claim cancelled suite passed. Consider near-ceiling v2 comparison separately, then evidence-led default selection.
4. Expand synthetic capacity only from measured evidence and explicit scope; native readiness, archive provenance, true historical fidelity, physical durability, containment and deployment remain gated.

#### GEO33 - Parallel Cumulative CI Candidate

**Status:** HISTORICAL - candidate for parallel cumulative CI; accepted in GEO34.

User approved removing duplicate scale execution and parallelising independent fixtures. Prior dedicated run [49459939161](https://github.com/NixMcRetro/GeoCities/actions/runs/49459939161), exact checkout `9b4ea7a69a246bb441a7709e7e4afcfcd4ae0475`, nine tests passed in 1127.998 s; near-ceiling paired v1/v2 230,608,896/201,191,424 B (12.76% reduction), larger 30,019,584/25,169,920 B, dense 210,464,768/179,326,976 B. Full compatibility was still repeating near-ceiling in user-provided live output. Candidate keeps exact fast allowlists, pinned oracle and pinned runtime packages for non-scale, weekly/manual full coverage, and all scale tests. Broad compatibility now invokes a reusable scale matrix (near-ceiling, dense, expanded, larger, other) alongside non-scale discovery; standalone scale remains manual only, removing redundant push/PR execution. Disjoint identity partition, discovery-error and required-method guards, new scale methods default to other; per-job timing and selected IDs, fail-fast false for scale. Local full discovery unchanged. No test assertions, runtime code, resource limits or storage defaults changed. First cumulative sharded CI and elapsed/runtime comparison pending; no speedup or acceptance claim yet. More runner setup and concurrency may increase aggregate billed minutes; hosted queue/variance not controlled.

#### GEO34 - Parallel Cumulative CI Acceptance

**Status:** ACCEPTED - parallel cumulative CI acceptance.

Original [49459939234](https://github.com/NixMcRetro/GeoCities/actions/runs/49459939234) exact checkout `9b4ea7a69a246bb441a7709e7e4afcfcd4ae0475`: 408 tests in 2436.678 s, 406 passed, two existing capability skips, zero failures. Parallel [49463551759](https://github.com/NixMcRetro/GeoCities/actions/runs/49463551759) exact PR merge checkout `dc990f31f111c848b579ff859ce1aa5e8216eac0`, identical tree to `ea90270bf7fd2fb126fb0d0b3dd1421b8d1adc0d`: all six jobs passed, identical 408 distinct test IDs to original log, no duplicates or omissions, same two skips. Workflow elapsed 2464 to 794 s (67.78% lower, 3.10x); summed job elapsed 2461 to 2012 s (18.24% lower). Not controlled host timings or billed minutes. Main fast-forwarded nonforce to the human-attributed candidate after active workflows completed; [PR #2](https://github.com/NixMcRetro/GeoCities/pull/2) reported merged. Independent [main cumulative validation](https://github.com/NixMcRetro/GeoCities/actions/runs/49465686676) must reconcile before further advancement. Main fast catalogue 46/46 and reconstruction 13/13 verified at exact checkout; no default or budget changes.

#### GEO35 - Adaptive Storage First Comparative Evidence

**Status:** COMPLETE - first comparative adaptive-storage evidence; V3 remained opt-in.

Independent Geo34 main [49465686676](https://github.com/NixMcRetro/GeoCities/actions/runs/49465686676), exact checkout `ea90270bf7fd2fb126fb0d0b3dd1421b8d1adc0d`: 408 distinct test identities, 406 passed, two established capability skips; all six jobs successful, 475 s workflow elapsed. Targeted adaptive [49466847700](https://github.com/NixMcRetro/GeoCities/actions/runs/49466847700), exact checkout `033c4cd0662e2254ad1f5d58cebd8ea36db17ee7`: 47/47 in 5.972 s, no skips or failures. Adaptive v3 remains opt-in; v1 default and canonical protocol 1 unchanged.

First three-layout [larger fixture](https://github.com/NixMcRetro/GeoCities/actions/runs/49467570561/job/152279641221), exact checkout `d75196dd9a49fb8c00390070412390df3ecbd735`, 1/1 in 155.901 s. Same pinned synthetic corpus, 4160 sources, 29824 references, 205824 probes and 12288 missing references. All versions passed independent semantic reparse, identical ordered reference/probe digests, foreign-key integrity and retained publication fixity.

V3 database 16,928,768 B vs v1 30,003,200 B and v2 25,161,728 B (43.58% / 32.72% lower); all postings shared across 80 keys. Full timing, scratch, and caveats: [SQLite catalogue log](SQLITE-CATALOGUE.md#geo35---adaptive-storage-first-comparative-evidence---15th-december-2026-aedt). Cumulative run 49467570561 still active at this checkpoint, four jobs passed; dense and near-ceiling outstanding. Matched sparse/mixed/dense benchmark prepared, unexecuted. V1 remains default, limits and four-workflow architecture unchanged.

#### GEO36 - Cumulative Capacity Acceptance

**Status:** ACCEPTED - cumulative capacity acceptance.

[Geo35 cumulative run 49467570561](https://github.com/NixMcRetro/GeoCities/actions/runs/49467570561) completed successfully on exact checkout `d75196dd9a49fb8c00390070412390df3ecbd735`. All six actual checkout and partition logs reconciled against [Geo34 independent main](https://github.com/NixMcRetro/GeoCities/actions/runs/49465686676): 409 selected identities, 409 distinct, no omissions or overlaps, exactly one addition (`test_catalogue_queries.CatalogueQueriesTest.test_adaptive_probe_online_partition`), zero removals. 407 passed, two unchanged capability skips (C/liblzma development header availability and fs-verity), zero failures. Workflow elapsed 837 s; test durations: non-scale 131.530 s, other 147.510 s, larger 155.901 s, expanded 194.993 s, dense 438.074 s, near-ceiling 813.634 s. These results supersede the preceding in-progress checkpoint.

[Near-ceiling job](https://github.com/NixMcRetro/GeoCities/actions/runs/49467570561/job/152279641126): 13,824 sources, 223,488 references, 1,714,176 probes, 92,160 missing references; existing ceilings 14,000 sources and 225,000 references unchanged. V1 dependency SQLite allocation 230,633,472 B, v2 201,207,808 B; identical ordered reference/probe digests and independent semantic verification. Sampled whole-fixture consumption 1,039,671,296 B / 74,585 inodes (filesystem-wide, not hard peaks). Dense job also passed: 204,032 references, 1,558,528 probes, v1/v2 210,464,768/179,326,976 B. No near-ceiling v3 result asserted. Matched sparse/mixed/dense distribution candidate is staged for cumulative execution; 410 expected distinct identities, not yet accepted. V1 remains default, all caps and the four existing workflow definitions unchanged.

#### GEO36 - Corrected Cumulative and Native Synthetic Acceptance

**Status:** ACCEPTED - corrected cumulative distribution and native synthetic acceptance.

Initial distribution run [49476351175](https://github.com/NixMcRetro/GeoCities/actions/runs/49476351175) failed one new test (three subtests): source-directory protection correctly refused overlapping synthetic archive and reconstruction directories. All existing tests passed or retained their two capability skips. Fixture-only correction `746575d8b7fcfca26adb384cc02472356d6dcdd3` separated source directories without weakening protection. [Corrected cumulative run 49478881005](https://github.com/NixMcRetro/GeoCities/actions/runs/49478881005) passed all six partitions at that exact checkout: 410 distinct test identities, 408 passed, two existing capability skips, no failures, omissions or duplicates. Relative to the initial distribution run no identities changed. Non-scale 235.143 s, other 98.682 s, larger 88.221 s, expanded 194.383 s, dense 604.021 s, near-ceiling 472.414 s.

Operator-reported native synthetic runs on the same pinned source tree, Ubuntu 26.04.1 LTS x86-64, Python 3.14.4 and SQLite 3.46.1, passed four selected methods. All 16 paired measurements matched corrected hosted logical and physical database allocation, per-object allocated bytes and ordered probe digests. Within each run the reference digests matched across versions; independently generated archive identities differ between runs. Native evidence is operator-supplied; no independent remote log reopening. Not full native suite, original archive ingestion, representative native distribution, or production acceptance.

| Synthetic profile | Sources | References | Probes | V1 bytes | V2 bytes | V3 bytes | Native test seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sparse | 256 | 2048 | 16384 | 2211840 | 1974272 | 1986560 | 12.192 (all three distributions) |
| Mixed | 256 | 2048 | 16384 | 2199552 | 1961984 | 1609728 | included above |
| Dense distribution | 256 | 2048 | 16384 | 2236416 | 1998848 | 1196032 | included above |
| Larger | 4160 | 29824 | 205824 | 30003200 | 25161728 | 16928768 | 185.418 |
| Dense capacity | 13312 | 204032 | 1558528 | 210489344 | 179335168 | not tested | 808.983 |
| Near-ceiling | 13824 | 223488 | 1714176 | 230633472 | 201207808 | not tested | 863.743 |

Native near-ceiling V1/V2 renewal 93.633/94.032 s, verified open 0.137/0.901 s, ordered probe traversal 9.825/9.610 s. Process lifetime peak RSS 161432 KiB; whole-fixture sampled consumption 1039695872 B and 74581 inodes; sampled renewal consumption 242401280/212975616 B. V1 zero freelist/unattributed bytes. Sequential versions, uncontrolled host/cache effects and filesystem-wide sampled deltas, not hard resource bounds. V1 default, third-posting promotion threshold, canonical protocol 1, four workflows and existing caps unchanged. Next evaluate paired dbstat payload/unused/freelist attribution and V3 at existing dense/near-ceiling profiles, with no source-preservation or independent verification relaxation. No native archive ingestion or deployment authority.

#### GEO36 - Higher-Capacity Adaptive Storage Acceptance

**Status:** ACCEPTED - higher-capacity adaptive storage acceptance.

[Cumulative run 49533613543](https://github.com/NixMcRetro/GeoCities/actions/runs/49533613543) passed all six partitions at exact checkout `ed9ea60e94165976607ad126cab8b8d17ed5d79f`: 410 distinct test identities, 408 passed, two established capability skips, zero failures, no omitted, added or duplicated partition identities against the prior accepted run. Non-scale 132.090 s, other 98.882 s, larger 88.047 s, expanded 177.372 s, dense 484.727 s, near-ceiling 537.224 s. All 18 paired storage measurements passed; no new production code, workflow, default, threshold, protocol or ceiling changes.

| Profile | References | V1 bytes | V2 bytes | V3 bytes | V3 saving vs V2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dense capacity | 204032 | 210489344 | 179335168 | 117448704 | 34.51% |
| Near-ceiling | 223488 | 230608896 | 201191424 | 133017600 | 33.89% |

[Dense job](https://github.com/NixMcRetro/GeoCities/actions/runs/49533613543/job/152504050846): 13312 sources, 1558528 probes. [Near-ceiling job](https://github.com/NixMcRetro/GeoCities/actions/runs/49533613543/job/152504050760): 13824 sources, 1714176 probes. Each V3 has 80 shared keys and zero direct postings. Ordered reference/probe parity, independent semantic verification, FK and retained tree fixity passed within each matched run. Near-ceiling V1/V2 allocations differ from preceding run by 24576/16384 B respectively, in index allocation; no cross-run reference identity or exact allocation equality claim. V3 reductions against contemporaneous V1 44.20%/42.32%. Dense V1/V2/V3 renewal seconds 46.482/46.769/49.856; near-ceiling 52.165/52.347/56.086. Dense sampled renewal consumption 221818880/190664704/128745472 B; near-ceiling 242376704/212959232/144785408 B, five inodes each. Sequential uncontrolled cache/host, not hard peaks.

Expanded page accounting: all 18 comparisons have zero freelist and residual other-page bytes. Dense payload bytes 187377671/159688608/103534051, unused bytes 14935240/11580535/6029369. Near-ceiling payload 206495733/176165082/114395421, unused 15140968/16155804/9950802. Larger payload 26500082/22462919/15048010, unused 2371829/1584564/790066. Sparse V3 12288 B penalty is three additional empty B-tree pages, not a reason to complicate the format. Savings primarily reflect encoded payload reduction. V3 remains opt-in; native higher-capacity V3 replay outstanding, no extrapolation to original archives, no increase in limits or default/threshold changes. Existing four workflows preserved.

#### GEO36 - Native Adaptive Capacity Acceptance

**Status:** ACCEPTED - native adaptive capacity acceptance (operator-supplied logs).

Operator-supplied native logs for exact tested tree `157b88d38729f6a3064b9dfacb341a95417b30be` (commit `ed9ea60e94165976607ad126cab8b8d17ed5d79f`) report both dense and near-ceiling V1/V2/V3 comparisons passed in 913.278 and 996.680 s. Dense logical allocations 210489344/179335168/117448704 B exactly match hosted; near-ceiling 230633472/201207808/133033984 B differ from contemporaneous hosted by 24576/16384/16384 B respectively, consistent with index allocation variation. Physical allocations each logical size plus 4096 B. V3 saves 34.51%/33.88% versus matched native V2. All three versions preserve within-run reference and probe digests, independent semantic verification, FK checks and retained tree fixity; probe digests also match hosted. Each V3 has 80 dictionary keys, zero direct postings and 1558528/1714176 shared postings. All six paired results have zero freelist and residual other-page bytes. Native renewal seconds dense 86.581/86.612/96.498, near-ceiling 93.851/95.129/104.824. Sampled renewal bytes dense 221818880/190668800/128778240, near-ceiling 242401280/212975616/144801792, five inodes each. Baseline profile process lifetime peak RSS 158720/161452 KiB and sampled whole-fixture consumption 988782592/1039695872 B, 72533/74581 inodes; these baseline telemetry intervals precede the paired renewals, not a bound for the entire experiment. Sequential host/cache effects uncontrolled. Operator logs not independently reopened remotely.

Across native runs 22 successful layout measurements, covering all 18 profile/version combinations, including four repeated V1/V2 comparisons. Native selected methods only, not full native suite, representative archived distributions, original ingestion or production acceptance. All existing synthetic capacities qualified for opt-in V3; V1 default, third-posting threshold, canonical protocol, existing caps and four workflows unchanged. Next assess representative reference distributions under separate preservation safeguards and review actual limiting components before proposing any capacity increase or default change.

#### GEO37 - Representative Distribution and Limiting-Component Review

**Status:** COMPLETE - representative distribution and limiting-component review.

Read-only source and retained evidence review. Latest accepted runtime/test checkout `ed9ea60e94165976607ad126cab8b8d17ed5d79f`, cumulative run 49533613543: 408 passed, two established capability skips; native selected benchmarks complete. V3 remains opt-in. Near-ceiling native V3 133033984 of 268435456 dependency database bytes; 223488 of 225000 synthetic references, 13824 of 14000 synthetic text sources, inventory 2749126 of 4194304 bytes, reconstructed canonical event telemetry 94911005 of 134217728 input bytes. These are observations, not guarantees for larger or representative workloads. Production default counts remain 10000 sources and 100000 references; synthetic scopes are not native-ingestion authority. Other independent constraints include 16 MiB global reports, 1 GiB logical publication files, 50000 publication entries in synthetic-dense, and 2000000 visited postings per multi-key impact plan (not a total database posting cap). No cap change proposed yet.

First use retained aggregate historical evidence; do not equate legacy resolution/missing counts with complete dependency graph counts. Design a bounded aggregate-only study of probe key multiplicities (one, two, three or more), reference roles and coverage, recording scope and unclassified observations. A complete distribution requires independent verified reparse, not merely missing-reference reports. Any access to native derived reconstruction or payloads requires a separate scoped preservation gate; no original archive re-extraction, archived code execution, live fallback, service changes, deployment or private data publication. Preserve existing limits/default/threshold, four workflows, and prior evidence. No further synthetic benchmark repetition without a defined question.
