"""Pure synthetic job lifecycle. No launcher, kernel I/O or publication authority."""
from sevenzip_containment_model import Limits, SimulatedGate
from sevenzip_containment_evidence import GroupIdentity, EvidenceGate

REJECT = "reject-cleanup-owned-group-only"
MODEL = "continue-model-only"


class Lifecycle:
    """A transcript consumer; all observations are hypothetical parent evidence.

    A rejection requests cleanup by a separately trusted owner, never an action
    on an identity supplied by a failed observation. No process is started.
    """
    def __init__(self, group, *, external=False, limits=Limits()):
        if type(group) is not GroupIdentity or type(external) is not bool or type(limits) is not Limits:
            raise ValueError("Fixed synthetic job parameters required")
        self.group = group
        self.limits = limits
        self.gate = SimulatedGate(limits)
        self.evidence = EvidenceGate(self.gate, group)
        self.stages = ("prepare", "decode") if external else ("decode",)
        self.completed = 0
        self.state = "new"
        self.reason = None

    def reject(self, reason):
        self.reason = self.reason or reason
        self.state = "rejected"
        self.gate.reject(self.reason)
        return REJECT

    def configure(self, *, before, after, controllers, controls, records,
                  fresh, atomic_placement, no_escape, group_kill,
                  scratch_bytes, scratch_inodes, scratch_exclusive):
        if self.state != "new" or before != self.group or after != self.group:
            return self.reject("configuration identity or sequence")
        try:
            status = self.gate.configure(controllers=controllers, controls=controls,
                fresh=fresh, atomic_placement=atomic_placement, no_escape=no_escape,
                group_kill=group_kill, scratch_bytes=scratch_bytes,
                scratch_inodes=scratch_inodes, scratch_exclusive=scratch_exclusive)
        except (TypeError, ValueError):
            return self.reject("invalid configuration evidence")
        if status != "configured-model-only":
            return self.reject(self.gate.reason)
        if self.evidence.apply("start", before, after, records, 0) != "running-model-only":
            return self.reject(self.gate.reason)
        self.state = "configured"
        return MODEL

    def arm(self, *, independent, absolute_deadline, kill_handle_bound):
        if self.state != "configured" or any(v is not True for v in
                (independent, absolute_deadline, kill_handle_bound)):
            return self.reject("watchdog not armed")
        self.state = "ready"
        return MODEL

    def _observe(self, before, after, controls, records, wall_usec, watchdog_ok):
        if (type(before) is not GroupIdentity or type(after) is not GroupIdentity
                or before != self.group or after != self.group
                or type(controls) is not dict or controls != self.limits.controls()
                or watchdog_ok is not True):
            return self.reject("identity, control or watchdog drift")
        if self.evidence.apply("observe", before, after, records, wall_usec) != MODEL:
            return self.reject(self.gate.reason)
        return MODEL

    def begin(self, stage, *, before, after, controls, records, wall_usec,
              watchdog_ok, atomic, member_verified, descriptor_policy,
              stage_policy_ready):
        if (self.state != "ready" or self.completed >= len(self.stages)
                or stage != self.stages[self.completed]
                or any(v is not True for v in
                       (atomic, member_verified, descriptor_policy, stage_policy_ready))):
            return self.reject("stage placement or policy")
        if self._observe(before, after, controls, records, wall_usec, watchdog_ok) != MODEL:
            return REJECT
        if not self.gate.last.populated or not self.gate.last.pids_current:
            return self.reject("missing placed worker")
        self.state = "running"
        return MODEL

    def observe(self, *, before, after, controls, records, wall_usec, watchdog_ok):
        if self.state != "running":
            return self.reject("invalid observation sequence")
        return self._observe(before, after, controls, records, wall_usec, watchdog_ok)

    def end(self, *, before, after, controls, records, wall_usec, watchdog_ok,
            reaped, valid_exit, valid_output):
        if self.state != "running" or any(v is not True for v in
                (reaped, valid_exit, valid_output)):
            return self.reject("stage exit or output")
        if self._observe(before, after, controls, records, wall_usec, watchdog_ok) != MODEL:
            return REJECT
        if self.gate.last.populated or self.gate.last.pids_current:
            return self.reject("stage group not empty")
        self.completed += 1
        self.state = "ready" if self.completed < len(self.stages) else "drained"
        return MODEL

    def finish(self, *, before, after, controls, records, wall_usec, watchdog_ok,
               scratch_ok, cleanup_verified, watchdog_joined):
        # Hypothetical final counters before removal; cleanup and watchdog join
        # are separate parent observations after drain, not a single snapshot.
        if self.state != "drained" or any(v is not True for v in
                (scratch_ok, cleanup_verified, watchdog_joined)):
            return self.reject("incomplete terminal lifecycle")
        if self._observe(before, after, controls, records, wall_usec, watchdog_ok) != MODEL:
            return REJECT
        result = self.evidence.apply("finish", before, after, records, wall_usec,
                    reaped=True, valid_exit=True, valid_output=True, scratch_ok=True)
        if result != "accepted-model-only":
            return self.reject(self.gate.reason)
        self.state = "accepted-model-only"
        return self.state
