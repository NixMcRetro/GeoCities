# Geo16 - staged decoder containment integration

13th December 2026 AEDT. Phase 5E, synthetic-only engineering plan. Not a live launcher, a production authorisation, or a proposal to bypass the N100 namespace denial.

## Existing interface review

- `DecoderTrial.launch_worker` in `tests/test_sevenzip_decoder_trial.py` owns input pins, sealed packets, optional disk volume descriptors, preparation/decode sequencing and parent scratch. `run_process` presently uses Popen, a new process session, wait with timeout, process-group kill, and post-stage RUSAGE_CHILDREN and file accounting. Neither group containment nor scratch quota is established.
- `sevenzip_worker_limits.py` preloads dependencies and installs a deny-by-default syscall filter. Earlier worker preparation and the external generator have different trust requirements; do not assume filter coverage before decoding or for preparation.
- `JobBudget` and `sevenzip_budget_record.py` produce a frozen parent-observed serial ledger. Publication `prepare` and `candidate` validate its independently retained pin and source/IPC binding. The current schema expressly requires kernel_aggregate_quota=False; do not flip that flag or accept a new schema without explicit validation and tests.
- `SimulatedGate`, `EvidenceGate` and `ScratchGate` are hypothetical, pure models. Their success is not authority to launch.

## Stage A - strengthen pure accounting (this change)

Keep memory.events:max, oom, oom_kill and oom_group_kill separate. Reject any of these resource events even if the child claims success. Do not count event increments as distinct killed processes. Require bounded pids.current evidence, reject above the task limit and require zero tasks plus populated=0 at terminal acceptance. Task counts can legitimately decrease; event and elapsed/CPU counters cannot. Do not infer a simultaneous atomic snapshot from sequential file reads. Existing live-launch refusal remains unconditional. No kernel reads or writes added by this change; the existing read-only mount diagnostic is unchanged.

## Stage B - job lifecycle and trusted launcher design

One fresh delegated leaf for preparation and decoding, parent outside leaf, no migration fallback. Bind independently observed directory identity and exact control readback before launch, throughout transitions and before cleanup. Keep a fixed descriptor allowlist; never grant worker control or watchdog descriptors. Atomically place trusted bootstrap via clone3 CLONE_INTO_CGROUP, verify membership before permitting untrusted input, establish no-new-privileges, file access and syscall policy, then decode. External preparation is a separate stage within the same job budget; its launcher and allowed writes/exec require a distinct reviewed contract. Require an independent watchdog using absolute monotonic deadline and cumulative CPU accounting, fail closed on missing/invalid evidence or control drift; preserve cpu.max as a bandwidth limit, not a hard cumulative CPU ceiling. Terminate only owned leaf, reap children, verify empty state and terminal counters, remove leaf safely. Reject timeout, resource event, partial/invalid output, supervisor/watchdog failure, cleanup failure. Supervisor death and same-UID signal/IPC/descriptor interference remain unproved.

## Stage C - publication binding

Introduce a distinct versioned parent-owned evidence schema, not a replacement of the existing serial ledger. Bind job identity, group identity, limits, input manifest, stages, terminal status, watchdog outcome, scratch evidence, IPC digest and cleanup to the existing independent parent pin. Revalidate on reopen, reject wrong job, stale evidence, mismatched controls, repinned records and missing scratch/immutable-source evidence. Never publish on model-only evidence or capability unavailability. Preserve the legacy synthetic publication path as labelled, not as a live fallback. Test all four backends for rejected publication and fresh-job recovery before any native integration trial.

## Stage D - separate isolated approval

Scratch byte/inode caps including open-unlinked files, writable-path confinement and fs-verity require the separately approved disposable guest described in KERNEL-VALIDATION-PLAN.md. Do not retry uid_map EPERM, change AppArmor, host ext4 features or existing N100 services. No guest provisioned or commands approved. Guest observations do not prove native deployment or physical durability. Only after review and explicit approval may bounded live integration tests run. No original archives, production backend selection, Phase 5F or merge. Preserve both the original memory STOP and V2 PASS and the scratch STOP.


## Geo16 Stage B1 - synthetic lifecycle contract (13th December 2026 AEDT)

Stage A actual CI [49095223826 / 151020576050](https://github.com/NixMcRetro/GeoCities/actions/runs/49095223826/job/151020576050): exact ef2c6e61edf56c91202382c060eecaded5a375e1 checkout, 307 tests in 115.278 s, 305 passed, two unchanged capability skips, no failures or ResourceWarnings. Both new methods passed. Stage B1 adds pure lifecycle transcript consumer and five regression methods. One shared cumulative budget across prepare/decode, synthetic atomic placement and descriptor/policy evidence, watchdog pre-arm, control and identity rechecks, empty/reaped stage transitions, terminal cleanup and watchdog join, rejection latched. No actual launcher, watchdog process, kernel I/O, scratch enforcement or publication authority. Rejection requests cleanup only by trusted owner, never a mismatched group. 312 tests expected; actual new CI pending. Next Stage B2: review trusted bootstrap and watchdog implementation contract and test bounded native integration separately; no N100 commands now, no namespace retry, no physical durability or live acceptance claim. Phase 5E active. Historical full review outstanding.
