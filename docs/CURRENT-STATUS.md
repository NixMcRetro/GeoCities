# Current Project Status

15th December 2026 AEDT - Geo32 documentation consolidation. This is the public, concise operational index. Earlier dated entries in other documents are retained as historical evidence; their branch names, pending results, approval statements, and next actions are not necessarily current. The [technical catalogue log](SQLITE-CATALOGUE.md) and independently inspected CI logs govern detailed engineering claims. The permanent private handover remains the separate continuity and evidence record; do not publish private links, original archive material, or inventories here.

## Operational Position

- Alpha, preservation-first, private/local reconstruction. A bounded, operator-approved real TAR.GZ pilot previously served HTML and assets; not unrestricted native ingestion, complete restoration, or production acceptance.
- Active development branch: `main` under NixMcRetro; human author and committer Nix McRetro. Preserve historical/recovery branches. No force-pushes or changes to historical branches.
- Sole target: Ubuntu Server 26.04.1 LTS x86-64; hosted tests use Ubuntu 26.04 containers. N100, existing services, disks, Apache and network configuration remain untouched under the current checkpoint. No original archive access/download or downloads over 100 MB without separate approval.
- Original compressed captures authoritative subject to provenance and fixity; Rebuild v5 comparison only. Preserve raw names, case, distinct occurrences, payloads, metadata and evidence. No archived-code execution, live-web fallback, production backend/decoder selection, public deployment, Stage D, or Phase 5F activation. Specialist containment diagnostics suspended, not waived.
- Work on disposable synthetic inputs; independently verify reconstruction, reference resolution, inventory, catalogue, seals, and recovery. Synthetic capacity profiles do not authorise native ingestion or establish hard quotas.

## Current CI Evidence

| Scope | Actual result | Run |
| --- | --- | --- |
| Cumulative accepted baseline, e7f7c70 | 406 tests, 404 passed, 2 capability skips, 0 errors; 1183.317 s | [49432446525](https://github.com/NixMcRetro/GeoCities/actions/runs/49432446525) |
| Dedicated attribution, 48b685e | 9 tests, 8 passed, 1 error; 673.097 s | [49435788561](https://github.com/NixMcRetro/GeoCities/actions/runs/49435788561) |
| Cumulative attribution, 48b685e | 407 tests, 404 passed, 1 error, 2 capability skips; 1381.064 s | [49435788417](https://github.com/NixMcRetro/GeoCities/actions/runs/49435788417) |
| Corrected near-ceiling fixture, a33c1f8 | In progress at checkpoint; no acceptance claim | [49439402206](https://github.com/NixMcRetro/GeoCities/actions/runs/49439402206) |
| Corrected cumulative fixture, a33c1f8 | In progress at checkpoint; no acceptance claim | [49439402198](https://github.com/NixMcRetro/GeoCities/actions/runs/49439402198) |

Exact tested commits: [e7f7c700](https://github.com/NixMcRetro/GeoCities/commit/e7f7c7003f20b8db11d1e7fbda59d5ab6427ca9c), [48b685e](https://github.com/NixMcRetro/GeoCities/commit/48b685e444738cda42173793033ead79a9a198f3), [a33c1f8](https://github.com/NixMcRetro/GeoCities/commit/a33c1f8d9aad2aec388cc870e0458bcaa43f699a). Recheck current main and actual run logs on restart. The sole new error was a correctly enforced retained single-archive missing-reference report guard; prior four fixtures passed. The corrected fixture keeps the intended count while replacing excess missing references with stable references. The two existing skips concern unavailable C compiler/liblzma development headers and unavailable/not-permitted fs-verity.

## Synthetic Capacity and Storage

| Profile | Verified text sources | Verified references | Dedicated attribution DB bytes |
| --- | ---: | ---: | ---: |
| Moderate | 528 | 1,696 | 1,724,416 |
| Larger | 4,160 | 29,824 | 30,003,200 |
| Expanded | 10,240 | 112,640 | 115,396,608 |
| Dense | 13,312 | 204,032 | 210,464,768 |
| Corrected near-ceiling | 13,824 target | 223,488 target | Pending |

Dense canonical events 85,900,483 B (64.00% of 128 MiB), largest event 458 B; DB ~200.71 MiB (78.40% of 256 MiB). Actual 1,558,528 postings, 80 distinct keys, 2,982 B distinct host/path vs 54,507,264 B repeated host/path, 14,052,511 B repeated source identity column. Complete dbstat allocation: refs 105,332,736 B, probes 78,778,368 B, unique refs index 18,149,376 B, other objects 8,204,288 B; no unattributed or freelist pages. Full-run allocation differed by 24,576 B. Dedicated dense sampled filesystem delta 988,708,864 B / 72,533 inodes; not a hard peak or quota. Synthetic target reuse is not representative native distribution.

Corrected near-ceiling target: 13,824 / 14,000 sources, 223,488 / 225,000 references, 94,464 initially missing including recoverable (single-archive report ceiling 100,000), 92,160 finally missing, 1,714,176 expected postings. Existing count and byte ceilings unchanged. Dedicated scale timeout remains 20 minutes; actual admission/runtime pending.

## Next Engineering Gates

1. Reconcile both active corrected runs from actual logs and exact checkout; keep existing fixtures, report every failure, do not bypass readiness checks. Preserve active CI instead of superseding it with a push that cancels the running workflow.
2. Compare the separate opt-in physical storage v2 candidate with v1: [detached draft dc98b0b](https://github.com/NixMcRetro/GeoCities/commit/dc98b0b5d5ec6f052137a9cb642d02b265ab9d82). Default v1 remains unchanged; canonical event protocol 1, original identities and JSON preserved. Draft includes joined reference parity, tamper refusal, mixed-version recovery and a 29,824-reference paired renewal experiment. Not executed or activated. Rebase independently, validate targeted and cumulative CI before any default change.
3. Evaluate measured source interning and selective probe normalisation separately; isolated SQLite experiments are not whole-store or native savings. Require versioned schema, independent reparse, bounded scratch, exact digests and recovery.
4. Expand synthetic capacity only from measured evidence and explicit scope; native readiness, archive provenance, true historical fidelity, physical durability, containment and deployment remain gated.

## Documentation Map

| Document | Role |
| --- | --- |
| [README](../README.md), [agent instructions](../AGENTS.md) | Public overview, contributor and safety contract |
| [Current handover](HANDOVER.md), [roadmap](ROADMAP.md), [architecture](ARCHITECTURE.md) | Restart, decisions, direction; earlier sections historical |
| [Alpha](ALPHA.md), [SQLite catalogue](SQLITE-CATALOGUE.md), [benchmark plan](BENCHMARK-PLAN.md) | Pilot scope, current detailed engineering log and experimental methodology |
| [Phase 3](PHASE-3.md), [Phase 4](PHASE-4.md), [Phase 5](PHASE-5.md) | Historical implementation and assurance evidence; not current activation |
| [Phase 5E acceptance](PHASE-5E-ACCEPTANCE.md), [7z gate](7Z-DECODER-GATE.md) | Suspended specialist diagnostics and outstanding assurance requirements |
| [Kernel containment](KERNEL-CONTAINMENT.md), [kernel validation](KERNEL-VALIDATION-PLAN.md), [Geo16 integration](GEO16-CONTAINMENT-INTEGRATION.md) | Containment designs; no operational authorisation |
| [Geo16 native benchmark](GEO16-NATIVE-BENCHMARK.md), [Geo18 receipt review](GEO18-NATIVE-RECEIPT-REVIEW.md) | Historical bounded evidence, not current host capacity or native readiness |
| [Historical coherence](HISTORICAL-COHERENCE.md), [historical rules](HISTORICAL-RULES.md), [legacy audit](LEGACY-AUDIT.md) | Provenance and rules awaiting full adjudication; no automatic execution |
| [23rd November handover](HANDOVER-2026-11-23.md) | Preserved dated snapshot; its old operational instructions are superseded |

The complete historical line-by-line handover review remains outstanding. No evidence records have been rewritten. Markdown-only status changes do not trigger the configured CI workflows. Update this index and the detailed catalogue log when a material checkpoint changes; do not duplicate evolving metrics across historical documents.
