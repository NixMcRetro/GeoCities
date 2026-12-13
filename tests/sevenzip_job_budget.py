"""Serial synthetic job accounting, not a kernel aggregate quota."""
import math
import os
import resource
import stat
import time


def child_cpu():
    # Linux RUSAGE_CHILDREN includes waited-for descendants whose parents
    # waited for them. Only valid for this serial, exclusive test supervisor.
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime+usage.ru_stime


def scratch_usage(root):
    """Bounded, non-following, post-stage named scratch observation."""
    pending=[root]
    logical=allocated=entries=0
    while pending:
        directory=pending.pop()
        with os.scandir(directory) as scan:
            for entry in scan:
                entries+=1
                if entries>128:
                    raise ValueError("Job scratch entry budget")
                s=entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(s.st_mode):
                    pending.append(entry.path)
                elif stat.S_ISREG(s.st_mode) and s.st_nlink==1:
                    logical+=s.st_size
                else:
                    raise ValueError("Unexpected scratch entry")
                allocated+=s.st_blocks*512
                if logical>262144 or allocated>1048576:
                    raise ValueError("Job scratch observation budget")
    return logical,allocated,entries


class JobBudget:
    def __init__(self,*,max_wall=25,max_cpu=6,max_ipc=196608,
                 max_scratch=262144,max_allocated=1048576,max_packet=65536):
        self.start=time.monotonic()
        self.max_wall=max_wall
        self.max_cpu=max_cpu
        self.max_ipc=max_ipc
        self.max_scratch=max_scratch
        self.max_allocated=max_allocated
        self.max_packet=max_packet
        self.packet=0
        self.stages=[]
        self.failed=False
        self._observation=None
        self._observed_outcome=None

    def fail(self,reason):
        self.failed=True
        raise ValueError(reason)

    def active(self):
        if self.failed:
            raise ValueError("Job budget already exhausted")

    def remaining(self,stage_limit):
        self.active()
        left=self.max_wall-(time.monotonic()-self.start)
        if left<=0:
            self.fail("Job wall budget")
        return min(stage_limit,left)

    def reserve_packet(self,size):
        self.active()
        if self.packet or type(size) is not int or not 0<size<=self.max_packet:
            self.fail("Job packet budget")
        self.packet=size

    def charge(self,stage,*,cpu,ipc,ipc_allocated,scratch):
        self.active()
        if stage not in ("prepare","decode") or stage in [s["stage"] for s in self.stages] or (
                self.stages and self.stages[-1]["stage"]=="decode"):
            self.fail("Job stage sequence")
        logical,allocated,entries=scratch
        if type(cpu) not in (int,float) or not math.isfinite(cpu) or cpu<0 or any(
                type(n) is not int or n<0 for n in (ipc,ipc_allocated,logical,allocated,entries)):
            self.fail("Invalid job accounting")
        self.stages.append(dict(stage=stage,cpu_seconds=cpu,ipc_bytes=ipc,
            ipc_allocated_bytes=ipc_allocated,scratch_bytes=logical,
            scratch_allocated_bytes=allocated,scratch_entries=entries))
        if sum(s["cpu_seconds"] for s in self.stages)>self.max_cpu:
            self.fail("Job CPU budget")
        if sum(s["ipc_bytes"] for s in self.stages)>self.max_ipc:
            self.fail("Job IPC budget")
        if sum(s["scratch_bytes"] for s in self.stages)>self.max_scratch:
            self.fail("Job scratch budget")
        if sum(s["scratch_allocated_bytes"]+s["ipc_allocated_bytes"] for s in self.stages)>self.max_allocated:
            self.fail("Job allocated budget")
        self.remaining(self.max_wall)

    def finish(self,*,external):
        self.active()
        if [s["stage"] for s in self.stages] != (["prepare","decode"] if external else ["decode"]) or not self.packet:
            self.fail("Incomplete job accounting")
        self.remaining(self.max_wall)

    def report(self):
        return {"scope":"serial-synthetic-post-stage",
                "wall_seconds":time.monotonic()-self.start,
                "cpu_seconds":sum(s["cpu_seconds"] for s in self.stages),
                "ipc_bytes":sum(s["ipc_bytes"] for s in self.stages),
                "scratch_bytes":sum(s["scratch_bytes"] for s in self.stages),
                "allocated_bytes":sum(s["scratch_allocated_bytes"]+s["ipc_allocated_bytes"] for s in self.stages),
                "packet_bytes":self.packet,"stages":list(self.stages),"failed":self.failed,
                "kernel_aggregate_quota":False}
