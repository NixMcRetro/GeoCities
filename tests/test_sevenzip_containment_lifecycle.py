"""Synthetic lifecycle transcript regression tests; no processes or kernel writes."""
import unittest

from sevenzip_containment_lifecycle import Lifecycle, MODEL, REJECT
from sevenzip_containment_evidence import GroupIdentity
from sevenzip_containment_model import Limits, require_live_containment
from test_sevenzip_containment_evidence import records

GROUP = GroupIdentity(12, 3, 42)
OTHER = GroupIdentity(12, 3, 43)


class LifecycleTests(unittest.TestCase):
    def ready(self, external=False):
        j = Lifecycle(GROUP, external=external)
        self.assertEqual(j.configure(before=GROUP, after=GROUP,
            controllers={"cpu", "memory", "pids"}, controls=Limits().controls(),
            records=records(), fresh=True, atomic_placement=True, no_escape=True,
            group_kill=True, scratch_bytes=1048576, scratch_inodes=128,
            scratch_exclusive=True), MODEL)
        self.assertEqual(j.arm(independent=True, absolute_deadline=True,
                             kill_handle_bound=True), MODEL)
        return j

    def obs(self, cpu=0, wall=0, running=False, **changes):
        return dict(before=GROUP, after=GROUP, controls=Limits().controls(),
            records=records(cpu=cpu, current=int(running), populated=int(running)),
            wall_usec=wall, watchdog_ok=True) | changes

    def begin(self, j, stage="decode", cpu=0, wall=1, **changes):
        return j.begin(stage, **(self.obs(cpu, wall, True) | dict(
            atomic=True, member_verified=True, descriptor_policy=True,
            stage_policy_ready=True) | changes))

    def end(self, j, cpu=10, wall=2, **changes):
        return j.end(**(self.obs(cpu, wall) | dict(reaped=True,
            valid_exit=True, valid_output=True) | changes))

    def finish(self, j, cpu=10, wall=3, **changes):
        return j.finish(**(self.obs(cpu, wall) | dict(scratch_ok=True,
            cleanup_verified=True, watchdog_joined=True) | changes))

    def test_single_and_two_stage_success_model_only(self):
        j = self.ready()
        self.assertEqual(self.begin(j), MODEL)
        self.assertEqual(self.end(j), MODEL)
        self.assertEqual(self.finish(j), "accepted-model-only")
        j = self.ready(True)
        self.assertEqual(self.begin(j, "prepare"), MODEL)
        self.assertEqual(self.end(j), MODEL)
        self.assertEqual(self.begin(j, cpu=10, wall=3), MODEL)
        self.assertEqual(self.end(j, cpu=20, wall=4), MODEL)
        self.assertEqual(self.finish(j, cpu=20, wall=5), "accepted-model-only")
        with self.assertRaises(RuntimeError):
            require_live_containment()

    def test_no_stage_skip_or_placement_fallback(self):
        for changes in (dict(atomic=False), dict(member_verified=False),
                        dict(descriptor_policy=False), dict(stage_policy_ready=False),
                        dict(records=records())):
            j = self.ready()
            self.assertEqual(self.begin(j, **changes), REJECT)
            self.assertEqual(self.begin(j), REJECT)
        j = self.ready(True)
        self.assertEqual(self.begin(j), REJECT)

    def test_watchdog_identity_controls_and_counter_fail_closed(self):
        for changes in (dict(watchdog_ok=False), dict(after=OTHER),
                        dict(controls=Limits().controls() | {"memory.max": "max"}),
                        dict(records=records(memmax=1)),
                        dict(records=records(cpu=6000000)),
                        dict(wall_usec=25000000)):
            j = self.ready()
            self.assertEqual(self.begin(j), MODEL)
            self.assertEqual(j.observe(**(self.obs(1, 2, True) | changes)), REJECT)
            reason = j.reason
            self.assertEqual(self.end(j), REJECT)
            self.assertEqual(j.reason, reason)

    def test_aggregate_counters_cannot_reset_between_stages(self):
        j = self.ready(True)
        self.assertEqual(self.begin(j, "prepare"), MODEL)
        self.assertEqual(self.end(j, cpu=5999999), MODEL)
        self.assertEqual(self.begin(j, cpu=0, wall=3), REJECT)
        j = self.ready(True)
        self.assertEqual(self.begin(j, "prepare"), MODEL)
        self.assertEqual(self.end(j, cpu=5999999), MODEL)
        self.assertEqual(self.begin(j, cpu=6000000, wall=3), REJECT)

    def test_reap_output_and_terminal_cleanup_required(self):
        for changes in (dict(reaped=False), dict(valid_exit=False),
                        dict(valid_output=False), dict(records=records(current=1))):
            j = self.ready()
            self.assertEqual(self.begin(j), MODEL)
            self.assertEqual(self.end(j, **changes), REJECT)
        for changes in (dict(scratch_ok=False), dict(cleanup_verified=False),
                        dict(watchdog_joined=False), dict(records=records(populated=1))):
            j = self.ready()
            self.assertEqual(self.begin(j), MODEL)
            self.assertEqual(self.end(j), MODEL)
            self.assertEqual(self.finish(j, **changes), REJECT)
