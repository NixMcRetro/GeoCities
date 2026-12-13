# Phase 5E Acceptance Matrix

13th December 2026 AEDT. Consolidated Geo12 review checkpoint, not a phase transition or production approval. Historical results and implementation details remain in the existing controlling documents. A verified synthetic gate is not a verified production gate.

## Latest independently inspected CI

| Commit | Actual CI / job | Tests | Result |
| --- | --- | --- | --- |
| 3fba1471a796eca9ae8454d4cb7cabf99ec24227 | [49065490844 / 150926707505](https://github.com/NixMcRetro/GeoCities/actions/runs/49065490844/job/150926707505) | 298 in 194.186 s | 296 passed, 2 skips |
| 0626ae32c2211dcd6bf34d889a27e717149ceef3 | [49065535758 / 150926855350](https://github.com/NixMcRetro/GeoCities/actions/runs/49065535758/job/150926855350) | 298 in 196.353 s | 296 passed, 2 skips |
| 76d732194c5ff74e760e7d759eb4d620f6e340dc | [49065723294](https://github.com/NixMcRetro/GeoCities/actions/runs/49065723294) | 301 expected | Pending |
| dd59b32f6d9889026581099d74e3aa603397dc2e | [49065765133](https://github.com/NixMcRetro/GeoCities/actions/runs/49065765133) | 301 expected | Pending |

Both completed 298-test logs have zero failures and zero ResourceWarnings; 40 process exits and 20 injected I/O faults passed, as did the separate four-backend corrupt-marker cases. Explicit skips remain the scalar C compiler/liblzma development header and live fs-verity fixture. Pending runs are not accepted by inference.

## Synthetic assurance

| Gate | Evidence and boundary | Status |
| --- | --- | --- |
| Ordered volume identity | Pinned source manifest, exact volume extents/order, distinct manifests for same concatenated archive bytes | Verified synthetic |
| Actual-format decoding | Fixed independently generated and hand-authored accepted fixtures; ordinal/raw UTF-16 identity, CRC/SHA-256, bounded IPC, negative cases | Verified subset; not arbitrary 7z support |
| Exact consumption | Native ctypes LZMA1EXT independent fixture 140/140 input, 842 output; appended/truncated/wrong-size rejected | Verified diagnostic, not scalar ABI |
| Serial aggregate budget | Parent-observed bounded stages, persistent canonical record and separate parent pin; cross-job substitution rejected | Verified synthetic; not kernel quota or attestation |
| Storage and publication | Four candidate backends, occurrence preservation, canonical manifest, normalised temporal/cohort index, actual constrained decoder bridge | Verified synthetic |
| Process interruption | 40 decoder publication boundaries, four competing publishers, fresh recovery and retained failed attempts | Verified synthetic; no power-loss proof |
| I/O failure | 20 injected marker write/sync/link faults, four corrupt visible marker cases; no overwrite | Verified synthetic; no actual device fault |
| Reopening | Nonfollowing bounded descriptor read, fingerprint, linked marker identity before/after semantic validation | Pending 301-test CI |
| Capture chronology and coherence | Explicit capture evidence, unknown/disputed states, sticky target, bounded static dependency graph, independent asset candidates and three distinct policies | Verified synthetic; no real chronology authentication |
| Revision retention | Canonical recursive reconstruction manifests, predecessor chain and independent historical code revisions | Verified synthetic; old semantics require matching historical code |
| Kernel evidence | Bounded identity-checked counter parser and terminal state model | Verified model; read-only mount is not delegation |
| Scratch evidence | Capacity/inode model and ordinary open-unlinked diagnostic (named 0 B, open logical/allocated 8192 B) | Verified model/observation; not enforcement |
| Snapshot evidence | Bounded source window, independent streamed fixity, mocked verity, lifecycle and substitution rejection | Verified synthetic; not continuous immutable protection |

The decoder publication and reconstruction policy trials remain separate components; no claim of a fully integrated production browser or real-data ingestion-to-replay path. No historical URLs, dates, status or cohort inferred from synthetic decoder names or mtime. Rebuild v5 comparison only; no automatic fallback.

## Production blockers and exit evidence

| Gate | Required evidence before approval | Present blocker |
| --- | --- | --- |
| Scalar C ABI | Exact target headers/runtime, reviewed package/security/licence, strict compilation, independent fixture consumption/negative checks, constrained integration | Existing CI compiler/header absent |
| Delegated cgroup v2 | Explicit private group; atomic placement, protected controls, hierarchical CPU/memory/pids, whole-group kill and reaping, supervisor interruption | CI read-only; no delegation/enforcement |
| Scratch capacity | Enforced exclusive bytes/inodes including unlinked allocations, IPC and all writable paths, bounded failure and cleanup | No approved isolated quota environment |
| Immutable source | Protected directory/manifest and ordered volume identity, actual seal/snapshot support, bounded descriptor/reopen strategy and scale | fs-verity ENOTTY in CI; mocked checks only |
| Durable publication | Backend-specific ordering and native filesystem guarantees, independently protected commit identity, actual fault and power-loss methodology | Process exit and injected errors only |
| Backend sizing/selection | Native matched resource, cold/warm, allocation, journal, capacity, throughput and durability measurements; independent WARC conformance if pursued | Tiny hosted warm tests not representative |
| Actual source provenance | Authoritative expected manifests/volume completeness, reviewed original-source access and fixity | Original collections protected; private historical notes not current proof |
| Replay policy and serving | Reviewed historical rule semantics, actual provenance/chronology, inert static presentation, isolated origin/no live fetching, user-approved policy | Synthetic policies only; production default unselected |

Refer to [kernel validation plan](KERNEL-VALIDATION-PLAN.md), [containment contract](KERNEL-CONTAINMENT.md), [decoder gate](7Z-DECODER-GATE.md), [historical coherence](HISTORICAL-COHERENCE.md), and [architecture](ARCHITECTURE.md). The isolated guest plan is a proposal, not authorised setup. Do not relax gates or install tools to make skipped tests pass. Exact cumulative CPU hard cutoff is not proven by sampled polling; fs-verity is per-file integrity not directory or publisher authenticity; marker fingerprints in a trusted namespace are not protection against an attacker replacing all trusted names. Physical durability cannot be inferred from a successful fsync or virtual crash alone.

## Next decision sequence

1. Reconcile actual 301-test CI results and correct failures, if any.
2. Complete remaining accumulated documentation review and reconcile open issues; preserve append-only historic checkpoints, do not rewrite history.
3. Prioritise meaningful bounded integration or independently reproducible evidence over multiplying equivalent model tests. Record distinct remaining gaps and avoid claiming a new production gate on the basis of additional unit coverage.
4. Before any isolated guest/toolchain/kernel test, separately obtain approval of the exact environment, commands, bounded capacity, package/image sizes, risks, teardown and verification. No N100 or original-source access implied.
5. Review actual live results before proposing Phase 5F activation, production backend/decoder/policy or native source trial. Native production and physical durability may require a distinct approval after disposable validation.

## Review scope and authority

Architecture reread in full this checkpoint; earlier full reviews of AGENTS, ROADMAP, historical November handover, HISTORICAL-COHERENCE and KERNEL-CONTAINMENT recorded. Remaining full accumulated PHASE-5, 7Z-DECODER-GATE, HANDOVER and private handover review incomplete; no assertion that all historical detail or unresolved review threads has been fully rechecked this turn. GitHub PR #1 observed open, draft, unmerged; verified authenticated NixMcRetro. Work only on develop-ubuntu-2604. No protected history changes or merge. Sole target Ubuntu Server 26.04.1 LTS x86-64, private/local-only, Apache preferred. No originals, >100 MB downloads without approval, privileges, hardware, mounts, services, networking, or destructive changes. GitHub public-safe primary record; private evidence remains in existing private Drive. Phase 5E remains active.

## Geo12 Existing Ubuntu Testing Approval - 13th December 2026 AEDT

User approved using the existing Ubuntu installation for testing when ready. Prefer this over unnecessary new guest provisioning for suitable tests. Interpret this as permission for read-only capability inventory and bounded unprivileged, non-destructive synthetic tests on the confirmed existing installation, using isolated disposable fixtures and existing tools only. Confirm the specific target, actual OS/version, available resources, and safe working location before execution; do not assume N100 identity or available capacity. This is not approval for installing packages, new downloads, privileged operations, mount/quota/cgroup configuration changes, service/network changes, original archives/SSD access, destructive operations, or production deployment. Any such action still requires separate explicit approval with commands, effects, risks and rollback. If existing isolation cannot safely support live exhaustion or group termination tests, defer them to a separately approved disposable environment. No native commands executed in this checkpoint; regular Chat connectors do not provide direct SSH access. Provide reviewed commands for the confirmed target when ready. Existing AGENTS safety requirements remain controlling.

Actual reopening CI [49065723294 / 150927449639](https://github.com/NixMcRetro/GeoCities/actions/runs/49065723294/job/150927449639): 301 tests in 113.082 s, 299 passed, two explicit skips, zero failures and no ResourceWarnings. All three reopening regression methods, 40 process exits and 20 I/O fault scenarios passed. Documentation CI 49065765133 still in progress at inspection. Phase 5E remains active; no production backend/decoder/policy selection, Phase 5F activation or merge. 

## Geo12 Actual Decoder to Reconstruction Bridge - 13th December 2026 AEDT

Actual Ubuntu CI [49065765133](https://github.com/NixMcRetro/GeoCities/actions/runs/49065765133/job/150927586609), 301 run / 198.228 s; [49065969433](https://github.com/NixMcRetro/GeoCities/actions/runs/49065969433/job/150928253539), 301 run / 110.089 s; [49066105284](https://github.com/NixMcRetro/GeoCities/actions/runs/49066105284/job/150928682369), 301 run / 110.489 s. Each 299 passed, two explicit capability skips, zero failures/ResourceWarnings, all 40 interruption and 20 I/O fault cases passed. Reopening synthetic gate now verified; acceptance matrix historical pending rows superseded by this checkpoint.

Implementation 909072aa2fb26deda5a4c718f3b298bb3613cbf7 adds fixed hand-authored solid LZMA2 HTML/CSS/GIF fixture mode, constrained actual decoder, unchanged parent payload/metadata/resource validation, v3 synthetic publication across four candidate backends, and independent fixed capture-claim bytes pinned to source manifest/archive/raw name/ordinal/payload digest. Bridge reopens verified publication against caller-retained expected marker digest, reads actual retained IPC, revalidates output and receipt, joins only explicitly fixed synthetic URL/capture/status claims and fixed synthetic cohort oracle; binds publication and claim digests into reconstruction provenance. Original member mtime remains independent. No inferred real history, HTTP evidence, actual archive mapping, or browser execution. The original ingestion representation remains undated and status-unknown; separate derived reconstruction registry is built from verified bytes plus test-only evidence, not a replacement for the published original. Two tests cover end-to-end recursive HTML->CSS->GIF strict selection, persistent revision and reopen across four backends; reject absent publication, alternate job pin, missing or repinned altered claims. CI [49066299695](https://github.com/NixMcRetro/GeoCities/actions/runs/49066299695) pending (303 expected including two existing skips). No production integration, arbitrary source acceptance, or independently authenticated real capture evidence.

Existing Ubuntu testing approval remains scoped to confirmed target read-only inventory and bounded non-destructive unprivileged synthetic tests using existing tools; no native commands yet, direct SSH unavailable. Remaining accumulated technical/private handover review incomplete; live scalar ABI, delegated containment, quota, scalable immutable sources and physical durability remain open. Phase 5E only, no original data, host changes, privileges, production choice, Phase 5F or merge. Next inspect actual bridge CI and fix any defects, extend independently pinned evidence absence/conflict and revision provenance handling where useful; then prepare the approved native capability inventory with precise target confirmation.
