"""Synthetic-only containment contract. No kernel writes or worker launcher."""
from dataclasses import dataclass
from pathlib import Path
import os

REQUIRED = frozenset(("cpu", "memory", "pids"))


def observe_cgroup_mount():
    """Read-only diagnostic of the conventional mount, NOT delegation proof."""
    root = Path("/sys/fs/cgroup")
    try:
        with open("/proc/self/mountinfo", encoding="utf-8") as stream:
            mounts = stream.read(1048577)
        if len(mounts) > 1048576:
            raise ValueError("mountinfo cap")
        matches = [line.split(" - ", 1) for line in mounts.splitlines()
                   if " - " in line]
        v2 = any(a.split()[4:5] == [str(root)] and
                 b.split()[0:1] == ["cgroup2"] for a, b in matches)
        if not v2:
            return {"scope": "read-only-mount-observation", "v2": False,
                    "live_verified": False, "reason": "no conventional v2 mount"}
        with (root / "cgroup.controllers").open(encoding="ascii") as stream:
            raw = stream.read(4097)
        if len(raw) > 4096:
            raise ValueError("controller cap")
        controllers = raw.split()
        readonly = bool(os.statvfs(root).f_flag & os.ST_RDONLY)
        return {"scope": "read-only-mount-observation", "v2": True,
                "controllers": sorted(controllers), "mount_readonly": readonly,
                "missing_controllers": sorted(REQUIRED - set(controllers)),
                "live_verified": False,
                "reason": "delegation and enforcement not exercised"}
    except (OSError, UnicodeError, ValueError) as exc:
        return {"scope": "read-only-mount-observation", "live_verified": False,
                "reason": type(exc).__name__}


def require_live_containment():
    """No production or live launch path exists in this experiment."""
    raise RuntimeError("Live delegated containment and scratch quota not verified")


@dataclass(frozen=True)
class Limits:
    memory: int = 256 * 1024 * 1024
    tasks: int = 16
    cpu_quota: int = 100000
    cpu_period: int = 100000
    total_cpu_usec: int = 6000000
    wall_usec: int = 25000000
    scratch_bytes: int = 1048576
    scratch_inodes: int = 128

    def __post_init__(self):
        if any(type(n) is not int or n <= 0 for n in vars(self).values()):
            raise ValueError("Invalid containment limits")
        if not 1000 <= self.cpu_period <= 1000000 or self.cpu_quota < 1000:
            raise ValueError("Invalid CPU bandwidth")

    def controls(self):
        return {"memory.max": str(self.memory), "memory.swap.max": "0",
                "memory.oom.group": "1", "pids.max": str(self.tasks),
                "cpu.max": f"{self.cpu_quota} {self.cpu_period}"}


@dataclass(frozen=True)
class Sample:
    cpu_usec: int = 0
    wall_usec: int = 0
    oom: int = 0
    oom_kill: int = 0
    oom_group_kill: int = 0
    memory_max_events: int = 0
    pids_current: int = 0
    pids_max_events: int = 0
    populated: int = 0

    def __post_init__(self):
        if any(type(n) is not int or n < 0 for n in vars(self).values()):
            raise ValueError("Invalid sample")
        if self.populated not in (0, 1):
            raise ValueError("Invalid population")


class SimulatedGate:
    """Pure state model; never grants authority to launch a real process."""
    def __init__(self, limits=Limits()):
        self.limits = limits
        self.state = "new"
        self.last = Sample()
        self.reason = None

    def reject(self, reason):
        self.state = "rejected"
        self.reason = self.reason or reason
        return "request-group-kill-and-reap"

    def configure(self, *, controllers, controls, fresh, atomic_placement,
                  no_escape, group_kill, scratch_bytes, scratch_inodes,
                  scratch_exclusive):
        if self.state != "new":
            return self.reject("invalid configuration state")
        if (not REQUIRED <= set(controllers) or controls != self.limits.controls()
                or any(x is not True for x in (fresh, atomic_placement,
                    no_escape, group_kill, scratch_exclusive))
                or type(scratch_bytes) is not int or type(scratch_inodes) is not int
                or not 0 < scratch_bytes <= self.limits.scratch_bytes
                or not 0 < scratch_inodes <= self.limits.scratch_inodes):
            return self.reject("missing simulated containment prerequisite")
        self.state = "configured"
        return "configured-model-only"

    def start(self, baseline):
        if self.state != "configured" or baseline != Sample():
            return self.reject("fresh empty zero-counter baseline required")
        self.state = "running"
        return "running-model-only"

    def observe(self, sample):
        if self.state != "running" or not isinstance(sample, Sample):
            return self.reject("invalid observation state")
        if any(getattr(sample, k) < getattr(self.last, k)
               for k in vars(sample) if k not in ("populated", "pids_current")):
            return self.reject("counter regression")
        self.last = sample
        if (sample.oom or sample.oom_kill or sample.oom_group_kill or
                sample.memory_max_events or sample.pids_max_events or
                sample.pids_current > self.limits.tasks):
            return self.reject("resource limit event")
        if sample.cpu_usec >= self.limits.total_cpu_usec:
            return self.reject("aggregate CPU budget")
        if sample.wall_usec >= self.limits.wall_usec:
            return self.reject("wall deadline")
        return "continue-model-only"

    def finish(self, sample, *, reaped, valid_exit, valid_output, scratch_ok):
        if self.observe(sample) != "continue-model-only":
            return "request-group-kill-and-reap"
        if sample.populated or sample.pids_current or any(x is not True for x in
                                   (reaped, valid_exit, valid_output, scratch_ok)):
            return self.reject("incomplete termination or output")
        self.state = "accepted-model-only"
        return self.state
