"""Synthetic serial job budget regressions."""
import os
import tempfile
import unittest
from unittest.mock import patch
from sevenzip_job_budget import JobBudget,scratch_usage


class JobBudgetTests(unittest.TestCase):
    def test_cumulative_limits_and_terminal_state(self):
        for key,limit,first,second in [
                ("max_cpu",1,{"cpu":0.6},{"cpu":0.6}),
                ("max_ipc",10,{"ipc":6},{"ipc":5}),
                ("max_scratch",10,{"scratch":(6,0,1)},{"scratch":(5,0,1)}),
                ("max_allocated",10,{"ipc_allocated":6},{"scratch":(0,5,1)})]:
            with self.subTest(key=key):
                b=JobBudget(**{key:limit})
                base=dict(cpu=0,ipc=0,ipc_allocated=0,scratch=(0,0,0))
                b.charge("prepare",**(base|first))
                with self.assertRaisesRegex(ValueError,"Job .* budget"):
                    b.charge("decode",**(base|second))
                self.assertTrue(b.report()["failed"])
                with self.assertRaisesRegex(ValueError,"already exhausted"):
                    b.remaining(1)

    def test_shared_wall_and_stage_completion(self):
        with patch("sevenzip_job_budget.time.monotonic",side_effect=[100,104,106]):
            b=JobBudget(max_wall=5)
            self.assertEqual(b.remaining(10),1)
            with self.assertRaisesRegex(ValueError,"Job wall"):
                b.remaining(10)
        b=JobBudget()
        b.reserve_packet(20)
        b.charge("prepare",cpu=0,ipc=3,ipc_allocated=0,scratch=(0,0,0))
        b.charge("decode",cpu=0,ipc=4,ipc_allocated=0,scratch=(0,0,0))
        b.finish(external=True)
        self.assertEqual(b.report()["ipc_bytes"],7)
        self.assertFalse(b.report()["kernel_aggregate_quota"])
        with self.assertRaises(ValueError):
            b.charge("decode",cpu=0,ipc=0,ipc_allocated=0,scratch=(0,0,0))

    def test_scratch_inventory_and_nonregular_rejection(self):
        with tempfile.TemporaryDirectory() as root:
            path=os.path.join(root,"fixture")
            with open(path,"wb") as stream:
                stream.write(b"abc")
            logical,allocated,entries=scratch_usage(root)
            self.assertEqual((logical,entries),(3,1))
            self.assertGreaterEqual(allocated,0)
            os.symlink(path,os.path.join(root,"alias"))
            with self.assertRaisesRegex(ValueError,"Unexpected scratch"):
                scratch_usage(root)
