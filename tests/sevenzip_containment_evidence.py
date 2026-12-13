"""Pure synthetic cgroup evidence adapter. No kernel access or live authority."""
from dataclasses import dataclass
import re

from sevenzip_containment_model import Sample, SimulatedGate

CAP=4096
MAX_COUNTER=(1<<64)-1
FILES={
    "cpu.stat":("usage_usec",),
    "memory.events":("max","oom","oom_kill","oom_group_kill"),
    "pids.events":("max",),
    "pids.current":None,
    "cgroup.events":("populated",),
}


def counters(data,required):
    """Bounded ASCII key/value subset; unknown numeric keys are not evidence."""
    if type(data) is not bytes or not 0<len(data)<=CAP or not data.endswith(b"\n"):
        raise ValueError("Counter extent")
    rows=data[:-1].split(b"\n")
    if len(rows)>64:
        raise ValueError("Counter row cap")
    parsed={}
    for row in rows:
        match=re.fullmatch(rb"([a-zA-Z0-9_]{1,64}) (0|[1-9][0-9]{0,19})",row)
        if match is None:
            raise ValueError("Malformed counter")
        key=match[1].decode("ascii")
        value=int(match[2])
        if key in parsed or value>MAX_COUNTER:
            raise ValueError("Duplicate or out-of-range counter")
        parsed[key]=value
    if not set(required)<=parsed.keys():
        raise ValueError("Missing required counter")
    return parsed


@dataclass(frozen=True)
class GroupIdentity:
    # Synthetic captured descriptor identity, NOT proof of a delegated group.
    mount_id: int
    device: int
    inode: int

    def __post_init__(self):
        if any(type(n) is not int or not 0<=n<=MAX_COUNTER for n in
               (self.mount_id,self.device,self.inode)) or not self.mount_id or not self.inode:
            raise ValueError("Invalid group identity")


def sample(expected,before,after,records,wall_usec):
    if (type(expected) is not GroupIdentity or type(before) is not GroupIdentity
            or type(after) is not GroupIdentity or before!=expected or after!=expected):
        raise ValueError("Counter group identity mismatch")
    if type(records) is not dict or records.keys()!=FILES.keys():
        raise ValueError("Incomplete counter set")
    if type(wall_usec) is not int or not 0<=wall_usec<=MAX_COUNTER:
        raise ValueError("Invalid parent elapsed time")
    p={name:counters(records[name],keys) for name,keys in FILES.items()
       if keys is not None}
    current=records["pids.current"]
    if (type(current) is not bytes or
            re.fullmatch(rb"(0|[1-9][0-9]{0,19})\n",current) is None or
            int(current)>MAX_COUNTER):
        raise ValueError("Invalid task count")
    memory=p["memory.events"]
    # Preserve distinct kernel counters; increments are not distinct victims.
    return Sample(cpu_usec=p["cpu.stat"]["usage_usec"],wall_usec=wall_usec,
                  oom=memory["oom"],oom_kill=memory["oom_kill"],
                  oom_group_kill=memory["oom_group_kill"],
                  memory_max_events=memory["max"],pids_current=int(current),
                  pids_max_events=p["pids.events"]["max"],
                  populated=p["cgroup.events"]["populated"])


class EvidenceGate:
    """Consumes supplied synthetic observations; does not read or kill groups."""
    def __init__(self,gate,expected):
        if type(gate) is not SimulatedGate or type(expected) is not GroupIdentity:
            raise ValueError("Fixed model and identity required")
        self.gate=gate
        self.expected=expected

    def apply(self,operation,before,after,records,wall_usec,**flags):
        if operation not in ("start","observe","finish") or (operation!="finish" and flags):
            return self.gate.reject("invalid evidence operation")
        try:
            observed=sample(self.expected,before,after,records,wall_usec)
            if operation=="start":
                return self.gate.start(observed)
            if operation=="observe":
                return self.gate.observe(observed)
            if set(flags)!={"reaped","valid_exit","valid_output","scratch_ok"}:
                raise ValueError("Missing terminal evidence")
            return self.gate.finish(observed,**flags)
        except (ValueError,TypeError):
            return self.gate.reject("invalid synthetic counter evidence")
