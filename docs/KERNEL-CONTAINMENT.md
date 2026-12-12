# Phase 5E - Kernel Containment and Immutable Snapshot Design

13th December 2026 AEDT. Synthetic-only; model and read-only observation, not a live sandbox or production authorisation.

## Delegated Group Contract

Use an explicitly provisioned private cgroup v2 subtree, never the root, shared runner group or an inferred writable directory. A trusted supervisor outside the job group owns the controls; the worker must not be able to alter limits, migrate itself or descendants, or escape via inherited descriptors. A fresh group for the complete serial job accounts for preparation and decoding, including descendants. Require cpu, memory and pids controllers, exact limit readback and independent identity verification. Investigate clone3 CLONE_INTO_CGROUP or a trusted blocked launcher with verified placement before untrusted work; ordinary post-spawn PID migration is not sufficient. Keep per-process rlimits and seccomp.

Candidate synthetic defaults: memory.max 256 MiB, memory.swap.max 0, memory.oom.group 1, pids.max 16 tasks (threads count), cpu.max 100000 100000 (one CPU bandwidth), 6,000,000 usec cumulative CPU and 25 s wall deadline. Defaults are trial hypotheses, not measured sizing. cpu.max is a rate limiter, not a total CPU cap; poll cpu.stat usage_usec with independent monotonic deadline, charge the whole group, reject at threshold and check final counters. Polling and kill latency allow overshoot; do not claim an exact hard cumulative CPU bound. memory.max is not a literal instantaneous peak bound. Reject OOM and pids limit events even if a worker reports success. Require reliable whole-group cgroup.kill, verify cgroup.events populated=0 and reap direct children; rejection and cleanup failure are terminal, no publication. No group deletion while populated; do not kill an unrelated group. Supervisor interruption recovery requires an independently supervised job lifetime.

The current test-only module models configuration, samples and terminal decisions. It does not write or create any group, launch processes, prove atomic placement, prove delegation or actually kill anything. A read-only probe reports only the conventional /sys/fs/cgroup mount visibility, controllers and mount read-only flag. Even a writable v2 mount is not delegation evidence; live launch always refuses. This avoids changing CI or host cgroups.

## Scratch Capacity Contract

Compare a dedicated tmpfs with explicit size and nr_inodes limits versus independently enforced ext4 project byte/inode quotas or a dedicated capacity-bounded filesystem. tmpfs consumes memory and possibly swap; charge it to the appropriate resource boundary, never assume free RAM. A shared directory, statvfs observation, RLIMIT_FSIZE or post-stage scan alone is not aggregate capacity enforcement. Include preparation, decoder IPC and all writable locations (including unlinked open files), prevent writes outside the boundary, ensure quota ownership/inheritance and lack of worker remount or escape permissions. Parent must observe allocation/limit failures and cleanup; retain existing logical byte caps. Candidate 1 MiB/128 inodes for tiny tests only, not production sizing.

Future authorised isolated kernel tests: write to capacity including multiple files and unlinked open files, exhaust inode allowance, reject write errors and partial output, prove no unrelated filesystem usage. Test multi-process memory/CPU/task contention, fork race, group kill of descendants, timeout, supervisor interruption and fresh-group recovery. Record actual kernel version, controller configuration, effective limits, event counters and cleanup. Skip/unavailable must be distinct from success. No privileged runner changes, mount or host configuration authorised.

## Scalable Parent-Owned Immutable Snapshot Candidates

Prefer evaluating an independently protected read-only source snapshot and fs-verity on a separate parent-owned derived copy (not on original files). fs-verity supports per-file integrity and immutable data, not immutable directory membership, publisher identity or proof that the manifest is correct. Bind each volume's ordinal, raw path, expected length, SHA-256 and independently trusted verity digest or snapshot identity; pin the source manifest itself. Use bounded streaming copy and full fixity before sealing, check protected descriptor identity on each reopen, and enforce cumulative reads/reopens. No concatenated copy of the full archive, no unbounded memfd transport. Copy-on-write/reflink availability and allocation must be measured, not assumed on ext4; a read-only descriptor or read-only bind mount alone cannot exclude other writers. Reject mismatches, unavailable protection and incomplete source claims before decoding; retain original bytes and every occurrence. Evaluate disk space and snapshot lifetime separately before any approved host experiment.

Next synthetic work: bounded descriptor-window identity model, replacement/truncation/reordering tests, independently verified immutable derived copy experiment only where support and permission exist. Continue exact non-EOS LZMA1 consumption investigation (decoder APIs exposing consumed input and finish status, not inferred from output length); keep Phase 5F inactive. Durable parent-owned staging and atomic publication design remains separate from source protection; no selected production backend.

## Technical References

- [Linux cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- [Linux tmpfs](https://docs.kernel.org/filesystems/tmpfs.html)
- [Linux fs-verity](https://docs.kernel.org/filesystems/fsverity.html)

No original archives, production storage, hardware, services, privileges or protected branches changed. No deployment or live enforcement claimed.

## Geo8 - Synthetic fs-verity and Descriptor Window Trial - 13th December 2026 AEDT

Added test-only Linux x86-64 UAPI fs-verity enable/measure experiment on freshly created, exclusive synthetic files in a private disposable test directory. No original source input, no mount, filesystem feature enablement, privilege or host configuration. Each synthetic file is capped at 1 MiB and the ordered set at eight volumes. After sealing, full streamed SHA-256 is checked against independently known fixture bytes; verity measurement is separately pinned. A one-descriptor-per-read window verifies ordinal, device, inode, length and verity digest before and after each read, rejects reordered or aliased pin sets, and latches failure; 64 reopens, 64 KiB/request and 2 MiB total logical read cap. No decoder integration, source manifest binding, durable directory identity or production scale claim. The caller is a trusted synthetic test supervisor, not an adversarial Python caller.

Four additional tests: simulated identity/order/budget and replacement/digest rejection; actual unsealed-file refusal; optional live kernel fs-verity synthetic enable, verified read and write-open denial. If the filesystem or permissions do not support verity, the live test is explicitly skipped with errno, not treated as successful enforcement. No fallback to an unsealed file. The fs-verity experiment does not prove cgroup or scratch quota support. CI pending (181 tests expected including any explicit skip). See [Linux fs-verity UAPI](https://docs.kernel.org/filesystems/fsverity.html) and [containment design](KERNEL-CONTAINMENT.md). No production selection or Phase 5F activation.

## Geo8 Verification and Exact LZMA1 Consumption Investigation - 13th December 2026 AEDT

Verified containment model implementation `2c625b4cad1995a27657ec336e6beb591f92b5db`: [Ubuntu 26.04 CI 49009633642](https://github.com/NixMcRetro/GeoCities/actions/runs/49009633642), actual job 150745386844, **177 tests in 100.312 s, OK**. All six new model/diagnostic tests passed. Actual probe: v2 conventional mount present; cpu, memory, pids visible (no required controllers missing); mount_readonly=true; live_verified=false. Thus no writable delegated group was demonstrated in existing container, no live enforcement or scratch quota exercised. No attempt to change runner privileges/mounts/cgroups.

Separate snapshot trial `f54b5d3fb069dd7dc57a713654425f6fd3b864e9`, [CI 49009907616](https://github.com/NixMcRetro/GeoCities/actions/runs/49009907616), compilation and pinned generator setup passed; fixture results still pending at this checkpoint. 181 tests expected including any explicit unavailable skip. Do not claim fs-verity positive until actual log inspected.

Preliminary exact-consumption research: [liblzma LZMA1EXT options](https://www.tukaani.org/xz/liblzma-api/structlzma__options__lzma.html) and [raw-buffer API](https://tukaani.org/xz/liblzma-api/filter_8h.html) expose known expanded size, optional end marker, and input/output positions. [7-Zip SDK LZMA API](https://github.com/ip7z/7zip/blob/main/DOC/lzma.txt) also exposes consumed input and finish status; compare later. Executed standalone synthetic C diagnostic (source preserved in tests/lzma1ext_probe.c; not an automated CI test) in disposable x86-64 Debian 13 environment using already available cc and liblzma 5.8.1, no installation or download. 44-byte known payload, 4 KiB dictionary, fixed 256-byte buffers, same library generated and decoded fixtures. Compiled with cc -std=c11 -Wall -Wextra -Werror and -llzma.

| Case | Return | Input consumed/available | Output/expected | Accepted by complete check |
| --- | --- | --- | --- | --- |
| No EOS exact | 0 | 50/50 | 44/44 | Yes |
| No EOS appended byte | 0 | 50/51 | 44/44 | No |
| No EOS truncated | 9 | 0/49 | 0/44 | No |
| No EOS wrong expected size | 0 | 49/50 | 43/43 | No |
| EOS allowed exact | 0 | 55/55 | 44/44 | Yes |
| EOS appended byte | 0 | 55/56 | 44/44 | No |
| EOS forbidden | 9 | 0/55 | 0/44 | No |

This shows return success alone does not establish complete packed consumption; compare exact input extent, expected decoded length, independently known CRC/digest and finish semantics. Failure positions are not consumption evidence. No assertion of canonical termination or all-stream correctness. Next validate exact Ubuntu package/version/security/licence, use independently generated pinned 7zz encoded-header fixture and repinned appended/truncated cases, impose existing dictionary/output caps and integrate only after independent compatibility evidence. Do not introduce native ABI bindings or relax existing seccomp in production prematurely.

Remaining gates: actual delegated kernel controls, scratch byte/inode quota including unlinked files, immutable volume set/manifest binding and production descriptor lifetime, exact non-EOS consumption on independent fixtures. For the test-only snapshot trial, harden reopened special-file handling (nonblocking open before regular-file validation) and narrow unavailable classification to enable-time failures; no publication until all relevant gates pass. Durable staging and backend comparisons remain planned; Phase 5F not activated. No originals, protected branches, hardware, privileges, services or merge authorised.

## Geo8 Snapshot CI Verification and Hardening - 13th December 2026 AEDT

Snapshot trial `f54b5d3fb069dd7dc57a713654425f6fd3b864e9`, [CI 49009907616](https://github.com/NixMcRetro/GeoCities/actions/runs/49009907616), actual Ubuntu 26.04 job 150746273390: 181 tests run in 137.212 s, 180 passed, one explicit skip, no failures. Both simulated window tests and actual unsealed ordinary-file refusal passed. The live fs-verity enable test reported errno 25 (ENOTTY), unavailable or not permitted, and was skipped; no immutable kernel file success established. Existing CI cgroup mount remains read-only. Documentation/research head `064228dd4a46be9e44193482f76a244c27d507b9` has separate [CI 49010192287](https://github.com/NixMcRetro/GeoCities/actions/runs/49010192287) pending at this checkpoint.

Follow-up hardening: nonblocking open prevents a substituted FIFO from blocking before regular-file validation; new synthetic FIFO regression. Only recognised errors from the enable ioctl itself now cause the explicit unavailable skip, not later verification/read errors. 182 tests expected including any explicit skip; CI pending. No production snapshot or kernel enforcement claim; Phase 5E remains active.

## Geo8 Manifest-Bound Synthetic Snapshot Window - 13th December 2026 AEDT

Added a test-only manifest-bound wrapper around the verity descriptor window. Exact manifest SHA-256, strict v1 parser, synthetic evidence only, one 7z archive, ordered source ordinals/raw path claims, declared size and SHA-256 matched to trusted synthetic sealed-file pins; source ordinal zero for single file is distinct from slot one. Canonical immutable record includes collection/archive/role, source path claim, content/verity digests and filesystem identity, bound to owned duplicated directory descriptor identity. Directory and every volume identity rechecked before any read and at final acceptance; terminal rejection, detached report, read/reopen caps retained, at most eight additional identity checks per initial/final pass. No arbitrary archive-driven paths opened; synthetic slot names only. Final recheck is not publication or a durable snapshot proof. Five regressions cover exact identity, role and order, bad claims, replacement of an unread volume, owned descriptor lifetime and single-file ordinal. All successful verity measurements in these tests are explicitly mocked: actual fs-verity unavailable in existing CI. No integration into existing decoder and no original-source/host changes. 189 expected tests including optional skips after previous increment; CI pending. Production protection and manifest authenticity remain open.
