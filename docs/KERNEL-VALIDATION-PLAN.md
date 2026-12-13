# Phase 5E - Proposed Isolated Kernel Validation Plan

13th December 2026 AEDT. Review-only proposal, not approval to execute or provision anything.

## Isolation and approval boundary

Prefer a disposable Ubuntu Server 26.04.1 LTS x86-64 guest with an independently provisioned private cgroup v2 delegation and dedicated scratch domain. No original archive, external SSD, host filesystem passthrough, service credentials, or live archive retrieval. Do not use the intended N100 or shared runner group. The guest, delegation, packages, mount operations, and teardown are not currently approved or available. A guest proves only its measured kernel/filesystem configuration, not the eventual N100 or physical disk behaviour. Existing CI is read-only for cgroups and lacks fs-verity support; do not alter CI privilege to bypass this.

Proposed upper bounds for a future separately approved guest: 2 vCPUs, 2 GiB RAM, 8 GiB dedicated virtual system disk (subject to available image and storage), no original data attached. Fixtures individually at most 1 MiB; decoder test input remains the existing tiny pinned synthetic fixtures. No downloads authorised; an OS image or package acquisition must be separately sized and approved before use. Guest lifetime and overall disk allocation require confirmation. The numbers are proposed isolation limits, not production sizing or measured requirements.

## Read-only inventory before any changes

Only within an explicitly approved disposable target, record results from:

```sh
uname -m
uname -r
cat /etc/os-release
findmnt -n -o TARGET,FSTYPE,OPTIONS /sys/fs/cgroup
cat /sys/fs/cgroup/cgroup.controllers
cat /proc/self/cgroup
command -v cc
dpkg-query -W liblzma5 liblzma-dev gcc
```

Missing tools/packages or controllers are an unavailable capability, not a failure to be repaired automatically. Do not treat the mount as delegation proof. Inspect the specifically provisioned subtree's identity, ownership, writable controls, parent limits and empty baseline separately. Record effective filesystem features and available scratch capacity without touching originals. No raw device, mount or privileged command is authorised here.

## Sequential acceptance matrix

| Gate | Proposed bounded experiment | Required independently observed evidence |
| --- | --- | --- |
| Target scalar ABI | Existing compiler and headers only; run pinned independent encoded-header exact-consumption and repinned negative cases | Header/runtime ABI and exact version, strict warnings, input and output positions, SHA-256/CRC, zeroed failure output |
| Delegated launch | Fresh private job group, trusted supervisor outside it; atomic placement before untrusted work, protected controls, no escape | Exact readback of all controls, independent descriptor/membership identity, fresh counters, no inherited migration/control descriptors |
| CPU and deadline | One CPU bandwidth, cumulative 6,000,000 usec and 25 s wall candidate limits; bounded worker/descendant load | Hierarchical usage_usec, monotonic elapsed time, polling/kill latency and overshoot, terminal rejection even for success exit |
| Memory | Candidate memory.max=268435456, memory.swap.max=0, memory.oom.group=1; bounded contention in approved guest | Effective readback, memory events including group kills, reject OOM, no unrelated process affected |
| Tasks | Candidate pids.max=16; bounded child/thread contention | Hierarchical task limit event, rejected output, no uncontrolled fork loop |
| Whole group termination | Bounded descendants, deadline and supervisor interruption with separate watchdog | Verified group identity, cgroup.kill on own group only, populated=0, direct children reaped, external watchdog cleanup |
| Scratch bytes/inodes | Dedicated tmpfs or ext4 project quota in approved guest, candidate 1 MiB/128 inodes including filesystem overhead | Effective capacity and exclusive confinement, multiple writes and open-unlinked allocation charge, ENOSPC/EDQUOT, no successful publication after denial; record actual accounting units |
| Immutable derived copy | Parent-owned fixture-only copy on supported filesystem, bounded streamed digest, fs-verity enable only on fresh derived file | Actual seal/measure success, independent digest and complete ordered volume identity, write denial and changed-volume rejection; no fallback |
| Durable publication | Disposable virtual disk; verified staging and interrupted publication at each boundary, later separately approved power interruption methodology | Complete recovery, no visible partial state, retained previous winner; distinguish virtual crash from physical power-loss proof |

## Scratch experiment details

Separate logical bytes from allocated bytes and inode charges. Measure pre-existing filesystem metadata/root overhead rather than assuming a zero physical baseline. Use fresh job-owned directories and bounded fixed fixture writes. Evaluate both multiple named files and an open file after unlink; it must remain charged until the final descriptor closes. Attempt one bounded allocation beyond capacity and one bounded inode creation beyond allowance, require a reported failure and reject the whole job. Do not rely on a directory walk, individual file limit, statvfs alone, or sampled high-water as enforcement. Capture transient limit events and parent-observed write errors; check cleanup and verified retained output outside the scratch domain. A tmpfs cap is not independent RAM capacity; include memory accounting, prohibit uncontrolled swap, and test confinement of all writable paths including IPC. Project quotas require independent proof of inheritance, protected quota controls and enforcement on unlinked files.

## Risks, rollback, and stop rules

Potential failure modes are resource exhaustion, unrelated cgroup termination, quota misconfiguration, accidental writes outside isolated capacity, host memory pressure, and inability to prove physical durability. Stop if isolation, effective controls, identity, sufficient capacity, or independent cleanup cannot be established. Never substitute shared groups or original data. Before actual execution, produce environment-specific commands with exact delegated path and identity, guest resource allocation, mount/quotas, approved package sizes if needed, teardown and verification. No general privileged command recipe here: those parameters are not known, and setup is not authorised.

Future rollback must terminate only the owned guest/job, verify empty group and closed descriptors, release only its approved disposable scratch domain and guest resources, and preserve bounded synthetic evidence outside the guest. No deletion or unmount of host or original storage. If cleanup fails, quarantine the disposable environment and report rather than proceeding. No Phase 5F activation until relevant gates are verified and reviewed. Host-specific/physical durability validation remains separate.

## Current evidence

The existing 287-test synthetic baseline verifies model counter parsing, not live kernel enforcement. A subsequent scratch evidence model and ordinary-file open-unlinked diagnostic are pending CI. Even if those pass, all live kernel/ABI/scratch/snapshot/physical durability requirements remain open. No machine changes performed.

## Geo12 Existing Ubuntu Testing Approval - 13th December 2026 AEDT

User approved using the existing Ubuntu installation for testing when ready. Prefer this over unnecessary new guest provisioning for suitable tests. Interpret this as permission for read-only capability inventory and bounded unprivileged, non-destructive synthetic tests on the confirmed existing installation, using isolated disposable fixtures and existing tools only. Confirm the specific target, actual OS/version, available resources, and safe working location before execution; do not assume N100 identity or available capacity. This is not approval for installing packages, new downloads, privileged operations, mount/quota/cgroup configuration changes, service/network changes, original archives/SSD access, destructive operations, or production deployment. Any such action still requires separate explicit approval with commands, effects, risks and rollback. If existing isolation cannot safely support live exhaustion or group termination tests, defer them to a separately approved disposable environment. No native commands executed in this checkpoint; regular Chat connectors do not provide direct SSH access. Provide reviewed commands for the confirmed target when ready. Existing AGENTS safety requirements remain controlling.

Actual reopening CI [49065723294 / 150927449639](https://github.com/NixMcRetro/GeoCities/actions/runs/49065723294/job/150927449639): 301 tests in 113.082 s, 299 passed, two explicit skips, zero failures and no ResourceWarnings. All three reopening regression methods, 40 process exits and 20 I/O fault scenarios passed. Documentation CI 49065765133 still in progress at inspection. Phase 5E remains active; no production backend/decoder/policy selection, Phase 5F activation or merge. 


## Geo13 Existing Ubuntu Read-Only Capability Inventory - 13th December 2026 AEDT

Prepared under the existing Ubuntu testing approval, not an instruction to provision a new machine. The operator must first identify the intended existing Ubuntu installation and confirm their home directory is on an ordinary local non-archive filesystem. Run from that target's normal unprivileged shell only; do not use sudo, mount an SSD, or enumerate archive trees. No files are created by these commands, no packages/downloads, no service or configuration changes. Host-specific output belongs in private notes, not the public repository. Missing commands or package versions are evidence of unavailable capability, not instructions to install them.

```sh
printf '%s\n' '=== TARGET ==='
hostname
uname -m
uname -r
grep -E '^(PRETTY_NAME|VERSION_ID|VERSION_CODENAME)=' /etc/os-release
id -u
printf '%s\n' '=== CAPACITY ==='
getconf _NPROCESSORS_ONLN
grep -E '^(MemTotal|MemAvailable|SwapTotal|SwapFree):' /proc/meminfo
df -Pk -- "$HOME"
df -Pi -- "$HOME"
stat -f -c 'home filesystem: %T' -- "$HOME"
printf '%s\n' '=== EXISTING TOOLS ==='
for tool in python3 cc gcc git 7zz fsverity findmnt; do
    command -v "$tool" || printf '%s\n' "$tool: unavailable"
done
python3 --version
if test -f /usr/include/lzma.h; then
    printf '%s\n' 'liblzma header: present'
else
    printf '%s\n' 'liblzma header: unavailable'
fi
for pkg in libarchive13t64 liblzma5 liblzma-dev libseccomp2 gcc fsverity 7zip; do
    dpkg-query -W "$pkg" 2>/dev/null || printf '%s\n' "$pkg: unavailable"
done
printf '%s\n' '=== CGROUP OBSERVATION ONLY ==='
findmnt -n -o TARGET,FSTYPE,OPTIONS -T /sys/fs/cgroup
if test -r /sys/fs/cgroup/cgroup.controllers; then
    cat /sys/fs/cgroup/cgroup.controllers
fi
cat /proc/self/cgroup
printf '%s\n' '=== END READ-ONLY INVENTORY ==='
```

These observations establish only host identity, software presence, resources and mount/controller visibility. They do not establish cgroup delegation, scratch quota, fs-verity usability, compiler/header/runtime ABI match, or physical durability. No writing/compiling/testing yet. After private results review choose a confirmed disposable work namespace, existing pinned repository/oracle availability and appropriate limits. If any needed prerequisite is unavailable, record a skip and propose a separate explicitly approved plan rather than installing or escalating. Do not run the full hosted CI setup or its package/download steps on the existing installation.


## Geo13 Native Filesystem Smoke Test - 13th December 2026 AEDT

Operator-reported NATIVE_FILESYSTEM_SMOKE_PASS on the confirmed native Ubuntu ext4 environment. Bounded temporary fixture: exclusive hard-link publication of 8192 bytes, allocated 8192 bytes, SHA-256 6e6d735b914144d68d50320fa4473f567308f5547e85ebe1a119929e2f4f3bca; file and directory fsync, same inode/two links, second publication rejected with FileExistsError, payload equality and cleanup asserted. Separate open-unlinked fixture: named bytes 0, open logical bytes 8192, allocated bytes 8192; readback verified before close, temporary namespace removed. No physical power-loss proof, enforced quota, full repository publication/recovery validation or privileged operations. No original data access. Native decoder and filesystem smoke tests now passed. Next seek explicit approval for a small pinned public development snapshot transfer/download into a new isolated local workspace; inspected d94112d68460500607cdf84520e8c182dd68eddc tree has 141 blobs and 1,789,650 logical bytes, not measured transfer size. Run only selected hand-authored decoder/recursive reconstruction tests using existing libraries, no CI setup, external oracle download, package install, exhaustion or delegation tests. Missing development header, external oracle and writable delegation remain blockers for corresponding gates. Phase 5E active, no production selection or merge. Private host details remain in Drive.


## Geo13 Closure / Geo14 Activation - 13th December 2026 AEDT

Operator reported NATIVE_CONTAINMENT_PASS, exit 0, three native DecoderTrial tests (syscall denials, wall termination and IPC file limit) in 3.239 s, no failures/skips. Cumulative selected native repository tests 34/34 in 40.851 s plus two smoke diagnostics, with 20 injected I/O fault cases and 40 actual process-exit boundaries passed. Snapshot d94112d68460500607cdf84520e8c182dd68eddc / tree 7f18020ba960f9bc9b1442dc85b0f96fcf94aa9a, 141 files, 530778-byte download. User-reported native results: integrated reconstruction 11/11 (2.942 s), publication 11/11 (7.382 s), crash recovery 3/3 (26.581 s), isolation 6/6 (0.707 s), containment 3/3 (3.239 s). Four candidate storage backends retained. Syscall denials, worker wall timeout and 64 KiB IPC file limit demonstrated; deliberate CPU/memory exhaustion not run, kernel_aggregate_quota=false; live aggregate cgroup/quota enforcement, immutable source scaling, native scalar ABI, independently generated native oracle, physical durability and comparative scale benchmarks remain open. No original archive or other disk access, privileged actions, installs or service changes. Native path/logs and machine details remain private in existing Drive handover. CI 49070409159 observed in progress, not counted; reconcile actual job logs in Geo14. Geo13 accumulated full line-by-line historical documentation review remained incomplete due to size; prior checkpoints and current source reviewed. Geo14 continues Phase 5E: independent oracle and remaining native acceptance gates. First reconcile CI, read controlling documentation and unresolved comments/replies, reuse verified snapshot and preserve logs; propose explicit separate approval for pinned upstream 7zip 26.06 (1575552 bytes, SHA256 2b539cf067b2ad48e1baa5093dbaa8818b73542d1222a0ffde9dc5f2922ea62e) local synthetic oracle, matching liblzma headers, and any host configuration separately. CI-only fetcher not yet authorised natively. No installs, downloads beyond approved snapshot, resource exhaustion, service changes, original access, production policy/backend selection, Phase 5F, merge or protected branch writes without separate approval. PR #1 remains draft and unmerged; use NixMcRetro only. Geo14 is a chat checkpoint, not phase promotion.


## Geo14 Native Scalar C ABI PASS - 13th December 2026 AEDT

Operator separately approved exact liblzma-dev amd64 5.8.3-1ubuntu0.1 acquisition (178788 bytes, SHA256 b00302651654508be52052cd454851f7e1828f9d7ea8bb4cd4f1758084d66e1d), private extraction and scalar validation. Package size, hash, architecture and version checked, dependency already satisfied. GCC 15.2.0, installed liblzma5 exact matching version. Original pinned snapshot d94112d68460500607cdf84520e8c182dd68eddc, original scalar test SHA256 cc9fb58ae9782acd705096e07cc6c5c89e7551fcf608ebdaf6f6cb435077de8b; only two in-memory harness substitutions for header presence and explicit extracted include/installed shared library paths, no checkout edit. Existing verified oracle, 022 private fixture mask. Actual one method in 0.323s, no failures/skips, NATIVE_SCALAR_ABI_PASS and GEO14_SCALAR_VALIDATION_COMPLETE; header/runtime ABI 50080032, installed runtime mapping independently checked before/after, shim ABI 1, original fixture/manifest pins and payload CRC/SHA passed. Original input 140/140 consumed, 842 produced, native/shim returns 0/0; appended 140/141, 842, 0/1; truncated 0/139, 0, 9/2; wrong-size 139/140, 841, 0/1. All negative output buffers asserted zeroed. System development package remains uninstalled. Cumulative 44 distinct selected native methods passed in 44.230s of successful suites plus two smoke diagnostics; not a full native suite. Earlier oracle STOP retained. Native result closes bounded scalar ABI experiment only, not production qualification or CI's conventional-header skip. Latest inspected hosted CI [49072833497 / 150950101896](https://github.com/NixMcRetro/GeoCities/actions/runs/49072833497/job/150950101896): 305 methods in 196.977s, 303 passed, two capability skips (scalar conventional headers and fs-verity), zero failures/ResourceWarnings, umask regression, 40 process exits and 20 I/O faults passed. Next review remaining kernel delegation and quota prerequisites; prior native inventory found no writable delegation, no live aggregate proof. No live resource contention or privileged setup without separate disposable-environment approval. Read-only inventory of existing disposable guest capability only if appropriate, no new downloads, original archives, system configuration, service changes, Phase 5F, production backend selection or merge. Native paths/logs private.


## Geo14 N100 Expanded Testing Approval - 13th December 2026 AEDT

Operator stated N100 may be used as needed to accelerate work. Adopt N100 as primary native validation target, batch bounded synthetic tests, compilation, benchmarking and read-only capability investigations using existing resources. Conservative interpretation: preserve prior explicit safeguards for original data, destructive actions, privileged configuration/service changes, disruptive resource contention and new acquisitions; separate scoped approval where needed. No direct SSH access from Chat; operator executes reviewed commands. Next non-mutating inventory of existing virtualisation and user delegation capabilities, no starting guests/services or creating cgroups, no access to other storage. Prior lack of writable cgroup delegation remains a blocker until independently demonstrated. No production selection or Phase 5F promotion; draft PR remains unmerged. Scalar native evidence already accepted for bounded experiment.


## Geo14 Native Delegation Capability and Verity Unavailable - 13th December 2026 AEDT

Operator reported transient unprivileged systemd user service with Delegate=cpu memory pids, supervisor subgroup, private root owned by operator, root/cgroup.procs/cgroup.subtree_control writable; cpu.max 100000 100000, memory.max 268435456, memory.swap.max 0, pids.max 16, all memory and pids limit event counters zero, root populated while supervisor active, subtree_control initially empty. Service exit 0, runtime 54ms, CPU 49ms, memory peak 2.9 MiB, collected unit LoadState=not-found ActiveState=inactive. This establishes native delegation capability and effective control readback only, not child creation, atomic placement, aggregate enforcement or whole-group kill. Kernel fs-verity test on ordinary native workspace: one explicit skip, errno 95 EOPNOTSUPP; do not enable features on host volume. No new native passed method counted; 44 selected methods plus two smoke diagnostics remain. Host resources and paths private. Next bounded trusted child-only placement and kill/cleanup capability diagnostic inside fresh delegated service with independent service deadline, no untrusted decoder, intentional CPU/memory/task exhaustion, shared group operations, or new privileged configuration. Need separate review for actual contention and quota tests; protected controls and atomic launch still unresolved. Prior approval remains bounded; no original data, new downloads, system configuration, Phase 5F, backend selection or merge. Hosted CI 49073794025 job 150953103355 verified actual log: 2026-12-13T05:53:01.7950625Z test_existing_toolchain_independent_fixture (test_lzma1ext_scalar_gate.ScalarAbiGate.test_existing_toolchain_independent_fixture) ... skipped 'existing C compiler or liblzma development header unavailable; no install'; 2026-12-13T05:54:31.8787943Z test_kernel_verity_fixture_if_available (test_sevenzip_verity_trial.VerityTrialTests.test_kernel_verity_fixture_if_available) ... skipped 'fs-verity unavailable or not permitted'; 2026-12-13T05:54:51.2589736Z DECODER_PUBLICATION_EXIT_BOUNDARIES 40; 2026-12-13T05:54:54.9793892Z DECODER_PUBLICATION_IO_FAULT_CASES 20; 2026-12-13T05:55:55.8993891Z Ran 305 tests in 174.409s; 2026-12-13T05:55:55.8994290Z OK (skipped=2); ResourceWarning count 0.


## Geo14 Native Child Cgroup Lifecycle PASS - 13th December 2026 AEDT

Operator reported NATIVE_CGROUP_LIFECYCLE_PASS and GEO14_CGROUP_LIFECYCLE_COMPLETE. Fresh transient delegated service enabled cpu memory pids, created child with cpu.max 50000 100000, memory.max 67108864, swap.max 0, oom.group 1, pids.max 4, all exact readbacks. Baseline empty and zero counters; single trusted sleeping process migrated after launch, independent membership and supervisor outside verified, before kill populated 1 usage_usec 365. Child-only cgroup.kill, worker exit -9, terminal populated 0 usage_usec 850, no OOM/task-limit events, child removed, service collected not-found/inactive. Service runtime 62ms, CPU 51ms, memory peak 6.8 MiB. Real lifecycle and one-process termination, NOT atomic placement, protected controls, aggregate contention enforcement, multi-descendant cleanup or production proof. 44 selected native methods plus two smoke diagnostics unchanged; additional standalone capability diagnostic. Next bounded clone3 CLONE_INTO_CGROUP trusted child and one descendant, exact private leaf, independent membership readback and child-only group kill; use existing compiler and temporary service deadline, no resource exhaustion or fallback migration. Same-UID controller protection and production admission remain separate. No original access, new packages, privilege or host configuration, backend selection, Phase 5F or merge. Hosted CI 49074313402 job 150954728204 actual log: 2026-12-13T05:59:36.5097649Z test_existing_toolchain_independent_fixture (test_lzma1ext_scalar_gate.ScalarAbiGate.test_existing_toolchain_independent_fixture) ... skipped 'existing C compiler or liblzma development header unavailable; no install'; 2026-12-13T06:00:33.7113859Z test_kernel_verity_fixture_if_available (test_sevenzip_verity_trial.VerityTrialTests.test_kernel_verity_fixture_if_available) ... skipped 'fs-verity unavailable or not permitted'; 2026-12-13T06:00:46.0322869Z DECODER_PUBLICATION_EXIT_BOUNDARIES 40; 2026-12-13T06:00:48.3291162Z DECODER_PUBLICATION_IO_FAULT_CASES 20; 2026-12-13T06:01:29.8767973Z Ran 305 tests in 113.576s; 2026-12-13T06:01:29.8768543Z OK (skipped=2); ResourceWarning count 0.


## Geo14 Closure / Geo15 Activation - 13th December 2026 AEDT

Phase 5E remains active. Geo14 closed at native child lifecycle PASS. Verified native baseline 44 distinct selected methods in 44.230 s of successful suites, two smoke diagnostics and separate delegation/lifecycle capability passes. Pinned source d94112d68460500607cdf84520e8c182dd68eddc; 7zz and extracted development package retained; no system package installation. Original oracle STOP preserved, paired umask diagnostic confirmed cause, retry 9/9, hosted regression passed; scalar ABI native test passed with two in-memory path substitutions. Native cgroup delegation and child lifecycle proved on N100 with exact control readback, trusted post-launch migration, single-worker cgroup.kill and complete cleanup. No actual aggregate contention, atomic placement, descendant termination or protected controls yet. Native verity skipped errno 95; no host volume feature changes. Latest inspected CI 49074313402 job 150954728204: 305 run, 303 passed, two skips, 0 failures/ResourceWarnings, 113.576 s. CI 49075329615 in progress at closure inspection; reconcile actual logs in Geo15. N100 primary host under expanded bounded testing approval, operator executes SSH; no direct SSH capability. No originals, other storage, destructive actions, privileged configuration, disruptive contention, new acquisitions or service changes beyond scoped transient experiments without separate approval. Geo15 first: read controlling docs and private handover including all unresolved comments/replies, reconcile CI and exact branch/identity; implement bounded trusted clone3 CLONE_INTO_CGROUP launch with one descendant, independently verify memberships, terminate only owned group, reap both (subreaper or equivalent), verify empty and cleanup; no migration fallback. Review protected control access, independent watchdog and terminal accounting, then separately scoped aggregate enforcement, scratch quota, immutable source, four-backend benchmark and physical durability. No production backend choice, Phase 5F, protected branch writes or merge. Prior complete accumulated line-by-line historical review remains incomplete; do not claim otherwise. Private paths retained only in private Drive, raw native logs retained on N100. Geo15 is chat activation not phase promotion.


## Geo15A CI Reconciliation and Atomic Launcher Trial Preparation - 13th December 2026 AEDT

Actual Ubuntu 26.04 job logs inspected: [49075329615 / 150957911360](https://github.com/NixMcRetro/GeoCities/actions/runs/49075329615/job/150957911360), 305 run / 111.425 s; Geo14 closure 5d476b3a2dd88eb90995cdf373c2360eaed418c2 [49075531556 / 150958562861](https://github.com/NixMcRetro/GeoCities/actions/runs/49075531556/job/150958562861), 305 run / 184.834 s. Both 303 passed, two explicit capability skips (conventional C toolchain/header and fs-verity), zero failures and zero ResourceWarnings; 40 process exits and 20 injected I/O faults passed. Phase 5E remains active. Native baseline unchanged: 44 selected repository methods plus two smoke diagnostics and separate delegation/lifecycle capability passes.

Prepared standalone, trusted native atomic placement experiment for operator execution, with private operational wrapper retained outside public Git. Shell and Python syntax checked and C launcher compiled with strict warnings in disposable non-target environment; no native execution or live cgroup result yet. Fresh delegated user service, 15 s independent service runtime limit, supervisor subgroup and newly created empty worker leaf, exact CPU/memory/swap/OOM/task control readback. C launcher uses clone3 CLONE_INTO_CGROUP only, closes target descriptor in worker before membership check, forks exactly one descendant; both wait idle. Parent independently verifies process IDs, parentage, membership and exact leaf process/thread sets, then uses leaf-only cgroup.kill. Trusted outside launcher is a child subreaper; require two SIGKILL reaps, no further children, populated=0, pids.current=0, empty membership, monotonic CPU accounting, zero limit events, unchanged limits, leaf removal and collected service. No migration fallback; any failure is a STOP. See Linux clone(2) and cgroup v2 kernel documentation. This does not establish protected same-UID control access, independent production watchdog, aggregate enforcement under contention, scratch quotas or immutable protection. No decoder integration, original source access, new packages, privilege, backend choice, Phase 5F or merge. All native paths and detailed logs remain private. All requested documents retrieved; relevant controlling sections reviewed, complete accumulated repository historical line-by-line review remains incomplete. Private handover body reviewed in full and no comment threads returned. Next inspect operator native result before advancing the acceptance gate.
