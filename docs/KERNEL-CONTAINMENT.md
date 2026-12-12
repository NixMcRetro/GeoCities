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
