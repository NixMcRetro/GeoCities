"""Pure containment model tests plus read-only CI environment observation."""
import json
import unittest

from sevenzip_containment_model import (
    Limits, Sample, SimulatedGate, observe_cgroup_mount, require_live_containment,
)


class ContainmentModelTests(unittest.TestCase):
    def ready(self, **overrides):
        gate = SimulatedGate()
        config = dict(controllers={"cpu", "memory", "pids"},
                      controls=gate.limits.controls(), fresh=True,
                      atomic_placement=True, no_escape=True, group_kill=True,
                      scratch_bytes=1048576, scratch_inodes=128,
                      scratch_exclusive=True)
        result = gate.configure(**(config | overrides))
        return gate, result

    def running(self):
        gate, status = self.ready()
        self.assertEqual(status, "configured-model-only")
        self.assertEqual(gate.start(Sample()), "running-model-only")
        return gate

    def test_missing_prerequisites_reject(self):
        for overrides in (dict(controllers={"cpu", "memory"}),
                          dict(controls=Limits().controls() | {"memory.max": "max"}),
                          dict(atomic_placement=False), dict(no_escape=False),
                          dict(group_kill=False), dict(fresh=False),
                          dict(scratch_exclusive=False), dict(scratch_bytes=1048577),
                          dict(scratch_inodes=0), dict(scratch_inodes=True)):
            with self.subTest(overrides=overrides):
                gate, status = self.ready(**overrides)
                self.assertEqual(status, "request-group-kill-and-reap")
                self.assertEqual(gate.state, "rejected")

    def test_budget_and_resource_events_latch(self):
        for sample in (Sample(cpu_usec=6000000), Sample(wall_usec=25000000),
                       Sample(oom=1), Sample(oom_kill=1),
                       Sample(oom_group_kill=1), Sample(memory_max_events=1),
                       Sample(pids_max_events=1), Sample(pids_current=17)):
            gate = self.running()
            self.assertEqual(gate.observe(sample), "request-group-kill-and-reap")
            reason = gate.reason
            self.assertEqual(gate.observe(Sample()), "request-group-kill-and-reap")
            self.assertEqual(gate.reason, reason)

    def test_fresh_baseline_and_monotonic_counters(self):
        gate, _ = self.ready()
        self.assertEqual(gate.start(Sample(populated=1)),
                         "request-group-kill-and-reap")
        gate = self.running()
        gate.observe(Sample(cpu_usec=50, wall_usec=100, populated=1))
        self.assertEqual(gate.observe(Sample(cpu_usec=49, wall_usec=101)),
                         "request-group-kill-and-reap")
        self.assertEqual(gate.reason, "counter regression")

    def test_final_empty_group_and_parent_validation(self):
        flags = dict(reaped=True, valid_exit=True, valid_output=True, scratch_ok=True)
        gate = self.running()
        gate.observe(Sample(cpu_usec=50, wall_usec=100, populated=1))
        self.assertEqual(gate.finish(Sample(cpu_usec=60, wall_usec=200), **flags),
                         "accepted-model-only")
        for key in flags:
            gate = self.running()
            self.assertEqual(gate.finish(Sample(), **(flags | {key: False})),
                             "request-group-kill-and-reap")
        gate = self.running()
        self.assertEqual(gate.finish(Sample(populated=1), **flags),
                         "request-group-kill-and-reap")

    def test_task_count_can_fall_but_terminal_must_be_empty(self):
        flags = dict(reaped=True, valid_exit=True, valid_output=True, scratch_ok=True)
        gate = self.running()
        self.assertEqual(gate.observe(Sample(pids_current=2, populated=1)),
                         "continue-model-only")
        self.assertEqual(gate.observe(Sample(pids_current=1, populated=1)),
                         "continue-model-only")
        self.assertEqual(gate.finish(Sample(), **flags), "accepted-model-only")
        gate = self.running()
        self.assertEqual(gate.finish(Sample(pids_current=1), **flags),
                         "request-group-kill-and-reap")

    def test_invalid_numeric_inputs(self):
        for value in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                Limits(tasks=value)
        with self.assertRaises(ValueError):
            Sample(populated=2)
        with self.assertRaises(ValueError):
            Sample(cpu_usec=-1)

    def test_read_only_capability_and_no_live_path(self):
        report = observe_cgroup_mount()
        print("GEOCITIES_CONTAINMENT_CAPABILITY " + json.dumps(report, sort_keys=True))
        self.assertFalse(report["live_verified"])
        with self.assertRaisesRegex(RuntimeError, "not verified"):
            require_live_containment()
