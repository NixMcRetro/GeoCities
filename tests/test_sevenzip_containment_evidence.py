"""Regression tests for the pure captured-counter evidence adapter."""
import unittest

from sevenzip_containment_evidence import GroupIdentity,EvidenceGate,counters,sample,CAP
from sevenzip_containment_model import SimulatedGate


IDENTITY=GroupIdentity(12,3,42)
OTHER=GroupIdentity(12,3,43)
FLAGS=dict(reaped=True,valid_exit=True,valid_output=True,scratch_ok=True)


def records(cpu=0,oom=0,killed=0,group=0,pids=0,populated=0,memmax=0,current=0):
    return {"cpu.stat":f"usage_usec {cpu}\nuser_usec 0\nsystem_usec 0\n".encode(),
            "memory.events":f"low 0\nhigh 0\nmax {memmax}\noom {oom}\noom_kill {killed}\noom_group_kill {group}\n".encode(),
            "pids.events":f"max {pids}\n".encode(),
            "pids.current":f"{current}\n".encode(),
            "cgroup.events":f"populated {populated}\nfrozen 0\n".encode()}


class ContainmentEvidenceTests(unittest.TestCase):
    def ready(self):
        gate=SimulatedGate()
        self.assertEqual(gate.configure(controllers={"cpu","memory","pids"},
            controls=gate.limits.controls(),fresh=True,atomic_placement=True,
            no_escape=True,group_kill=True,scratch_bytes=1048576,
            scratch_inodes=128,scratch_exclusive=True),"configured-model-only")
        return EvidenceGate(gate,IDENTITY)

    def running(self):
        e=self.ready()
        self.assertEqual(e.apply("start",IDENTITY,IDENTITY,records(),0),"running-model-only")
        return e

    def test_counter_bounds_and_exact_keys(self):
        self.assertEqual(counters(b"usage_usec 42\nnew_numeric_key 7\n",("usage_usec",))["usage_usec"],42)
        for data in (b"",b"x "*CAP,b"usage_usec 1",b"usage_usec 1\nusage_usec 2\n",
                     b"usage_usec -1\n",b"usage_usec 01\n",b"usage_usec 1.5\n",
                     b"usage_usec 18446744073709551616\n",b"usage_usec 1\x00\n",
                     b"usage_usec 1\n\n",b"unknown 1\n",b"usage_usec\t1\n",
                     b"usage_usec 1\n"+b"\xff 0\n"):
            with self.subTest(data=data[:100]),self.assertRaises(ValueError):
                counters(data,("usage_usec",))

    def test_complete_bound_sample_and_identity(self):
        s=sample(IDENTITY,IDENTITY,IDENTITY,records(cpu=42,populated=1),100)
        self.assertEqual((s.cpu_usec,s.wall_usec,s.populated),(42,100,1))
        for before,after in ((OTHER,IDENTITY),(IDENTITY,OTHER),(OTHER,OTHER)):
            with self.subTest(before=before,after=after):
                e=self.running()
                self.assertEqual(e.apply("observe",before,after,records(),1),
                                 "request-group-kill-and-reap")
                self.assertEqual(e.gate.state,"rejected")
        for changed in ({k:v for k,v in records().items() if k!="pids.events"},
                        records()|{"extra":b"x 0\n"},
                        records()|{"memory.events":b"oom 0\noom_kill 0\n"}):
            e=self.running()
            self.assertEqual(e.apply("observe",IDENTITY,IDENTITY,changed,1),
                             "request-group-kill-and-reap")

    def test_events_and_deadlines_fail_closed(self):
        for r,wall in ((records(group=1),1),(records(oom=1),1),
                       (records(killed=1),1),(records(pids=1),1),
                       (records(memmax=1),1),(records(current=17),1),
                       (records(cpu=6000000),1),(records(),25000000),
                       (records(populated=2),1),(records(),True)):
            with self.subTest(r=r,wall=wall):
                e=self.running()
                self.assertEqual(e.apply("observe",IDENTITY,IDENTITY,r,wall),
                                 "request-group-kill-and-reap")
                self.assertEqual(e.apply("finish",IDENTITY,IDENTITY,records(),1,**FLAGS),
                                 "request-group-kill-and-reap")

    def test_distinct_oom_counters_and_task_count(self):
        s=sample(IDENTITY,IDENTITY,IDENTITY,
                 records(oom=1,killed=3,group=1,memmax=35,current=2,populated=1),10)
        self.assertEqual((s.oom,s.oom_kill,s.oom_group_kill,
                          s.memory_max_events,s.pids_current),(1,3,1,35,2))
        for raw in (b"",b"1",b"01\n",b"-1\n",b"1\n2\n",
                    b"18446744073709551616\n",b"9"*5000+b"\n"):
            e=self.running()
            self.assertEqual(e.apply("observe",IDENTITY,IDENTITY,
                records()|{"pids.current":raw},1),"request-group-kill-and-reap")
        e=self.running()
        self.assertEqual(e.apply("finish",IDENTITY,IDENTITY,records(current=1),1,**FLAGS),
                         "request-group-kill-and-reap")

    def test_final_empty_group_and_evidence_required(self):
        e=self.running()
        self.assertEqual(e.apply("observe",IDENTITY,IDENTITY,records(cpu=42,populated=1),100),
                         "continue-model-only")
        self.assertEqual(e.apply("finish",IDENTITY,IDENTITY,records(cpu=50),200,**FLAGS),
                         "accepted-model-only")
        for r,flags in ((records(populated=1),FLAGS),(records(),FLAGS|{"scratch_ok":False}),
                        (records(),{"reaped":True})):
            e=self.running()
            self.assertEqual(e.apply("finish",IDENTITY,IDENTITY,r,1,**flags),
                             "request-group-kill-and-reap")

    def test_counter_regression_and_nonfresh_baseline(self):
        e=self.ready()
        self.assertEqual(e.apply("start",IDENTITY,IDENTITY,records(cpu=1),0),
                         "request-group-kill-and-reap")
        for r,wall in ((records(cpu=40),200),(records(cpu=50),99)):
            e=self.running()
            e.apply("observe",IDENTITY,IDENTITY,records(cpu=50,populated=1),100)
            self.assertEqual(e.apply("observe",IDENTITY,IDENTITY,r,wall),
                             "request-group-kill-and-reap")
            self.assertEqual(e.gate.reason,"counter regression")
