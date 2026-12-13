"""Synthetic scratch-capacity evidence model, not filesystem quota enforcement."""
from dataclasses import dataclass

from sevenzip_containment_evidence import GroupIdentity, MAX_COUNTER
from sevenzip_containment_model import Limits


@dataclass(frozen=True)
class Usage:
    # Inodes and allocated bytes are charged once per inode, including open
    # unlinked inodes. All values are supplied hypothetical quota observations.
    allocated_bytes: int = 0
    inodes: int = 0
    unlinked_bytes: int = 0
    unlinked_inodes: int = 0
    denied_writes: int = 0
    outside_writes: int = 0

    def __post_init__(self):
        if any(type(n) is not int or not 0<=n<=MAX_COUNTER for n in vars(self).values()):
            raise ValueError("Invalid scratch observation")
        if (self.unlinked_bytes>self.allocated_bytes or
                self.unlinked_inodes>self.inodes or
                (self.unlinked_bytes and not self.unlinked_inodes) or
                (self.allocated_bytes and not self.inodes)):
            raise ValueError("Inconsistent scratch observation")


class ScratchGate:
    """Model a fresh exclusive scratch domain; never establishes real quota."""
    def __init__(self,expected,limits=Limits()):
        if type(expected) is not GroupIdentity or type(limits) is not Limits:
            raise ValueError("Fixed synthetic identity and limits required")
        self.expected=expected
        self.limits=limits
        self.state="new"
        self.reason=None
        self.last=Usage()
        self.peak_sampled_bytes=0
        self.peak_sampled_inodes=0
        self.capacity=None

    def reject(self,reason):
        self.state="rejected"
        self.reason=self.reason or reason
        return "reject-model-only"

    def configure(self,*,method,byte_limit,inode_limit,exclusive,
                  includes_unlinked,all_writes_confined,controls_protected):
        if (self.state!="new" or method not in ("tmpfs","project-quota")
                or type(byte_limit) is not int or type(inode_limit) is not int
                or not 0<byte_limit<=self.limits.scratch_bytes
                or not 0<inode_limit<=self.limits.scratch_inodes
                or any(v is not True for v in (exclusive,includes_unlinked,
                       all_writes_confined,controls_protected))):
            return self.reject("missing synthetic scratch prerequisite")
        self.capacity=(byte_limit,inode_limit)
        self.state="configured"
        return "configured-model-only"

    def bound(self,before,after,usage):
        return (type(before) is GroupIdentity and type(after) is GroupIdentity
                and before==self.expected and after==self.expected
                and type(usage) is Usage)

    def start(self,before,after,usage):
        # Fresh zero baseline represents job-charged usage, not filesystem
        # metadata overhead. Real enforcement must account for its overhead.
        if self.state!="configured" or not self.bound(before,after,usage) or usage!=Usage():
            return self.reject("fresh bound scratch baseline required")
        self.state="running"
        return "running-model-only"

    def observe(self,before,after,usage):
        if self.state!="running" or not self.bound(before,after,usage):
            return self.reject("invalid scratch observation")
        if (usage.denied_writes<self.last.denied_writes or
                usage.outside_writes<self.last.outside_writes):
            return self.reject("scratch event counter regression")
        self.last=usage
        self.peak_sampled_bytes=max(self.peak_sampled_bytes,usage.allocated_bytes)
        self.peak_sampled_inodes=max(self.peak_sampled_inodes,usage.inodes)
        if usage.denied_writes or usage.outside_writes:
            return self.reject("scratch limit or confinement event")
        if usage.allocated_bytes>self.capacity[0] or usage.inodes>self.capacity[1]:
            return self.reject("scratch capacity exceeded")
        return "continue-model-only"

    def finish(self,before,after,usage,*,group_empty,reaped,retained_output_verified):
        if self.observe(before,after,usage)!="continue-model-only":
            return "reject-model-only"
        if usage!=Usage() or any(v is not True for v in
                (group_empty,reaped,retained_output_verified)):
            return self.reject("incomplete scratch cleanup or retention")
        self.state="accepted-model-only"
        return self.state

    def report(self):
        return dict(scope="synthetic-sampled-scratch-model",state=self.state,
                    reason=self.reason,peak_sampled_bytes=self.peak_sampled_bytes,
                    peak_sampled_inodes=self.peak_sampled_inodes,
                    live_quota_verified=False)
