"""Scratch model and bounded ordinary-filesystem observation; no quota changes."""
import os
from pathlib import Path
import tempfile
import unittest

from sevenzip_containment_evidence import GroupIdentity
from sevenzip_scratch_evidence import Usage,ScratchGate
from sevenzip_job_budget import scratch_usage

ID=GroupIdentity(12,3,42)
OTHER=GroupIdentity(12,3,43)
FLAGS=dict(group_empty=True,reaped=True,retained_output_verified=True)


class ScratchEvidenceTests(unittest.TestCase):
    def ready(self,**overrides):
        gate=ScratchGate(ID)
        config=dict(method="tmpfs",byte_limit=1048576,inode_limit=128,
                    exclusive=True,includes_unlinked=True,
                    all_writes_confined=True,controls_protected=True)
        result=gate.configure(**(config|overrides))
        return gate,result

    def running(self,**overrides):
        gate,result=self.ready(**overrides)
        self.assertEqual(result,"configured-model-only")
        self.assertEqual(gate.start(ID,ID,Usage()),"running-model-only")
        return gate

    def test_explicit_capacity_and_confinement_prerequisites(self):
        for overrides in (dict(method="shared-directory"),dict(byte_limit=1048577),
                          dict(inode_limit=129),dict(inode_limit=True),
                          dict(exclusive=False),dict(includes_unlinked=False),
                          dict(all_writes_confined=False),dict(controls_protected=False)):
            with self.subTest(overrides=overrides):
                gate,result=self.ready(**overrides)
                self.assertEqual(result,"reject-model-only")
                self.assertEqual(gate.state,"rejected")
        self.running(method="project-quota")

    def test_aggregate_allocations_and_unlinked_capacity(self):
        gate=self.running(byte_limit=8192,inode_limit=3)
        for usage in (Usage(4096,2),Usage(8192,3,4096,1),
                      Usage(8192,3,8192,2)):
            self.assertEqual(gate.observe(ID,ID,usage),"continue-model-only")
        # Unlinking a name does not release an open inode's allocation.
        self.assertEqual(gate.observe(ID,ID,Usage(8193,3,8192,2)),"reject-model-only")
        self.assertEqual(gate.report()["peak_sampled_bytes"],8193)
        self.assertFalse(gate.report()["live_quota_verified"])
        gate=self.running(byte_limit=8192,inode_limit=3)
        self.assertEqual(gate.observe(ID,ID,Usage(0,4,0,2)),"reject-model-only")

    def test_denials_latch_even_after_apparent_cleanup(self):
        for usage in (Usage(denied_writes=1),Usage(outside_writes=1)):
            gate=self.running()
            self.assertEqual(gate.observe(ID,ID,usage),"reject-model-only")
            reason=gate.reason
            self.assertEqual(gate.finish(ID,ID,Usage(),**FLAGS),"reject-model-only")
            self.assertEqual(gate.reason,reason)

    def test_identity_and_terminal_cleanup(self):
        gate,_=self.ready()
        self.assertEqual(gate.start(ID,ID,Usage(inodes=1)),"reject-model-only")
        for before,after in ((OTHER,ID),(ID,OTHER)):
            gate=self.running()
            self.assertEqual(gate.observe(before,after,Usage()),"reject-model-only")
        for usage,flags in ((Usage(4096,1,4096,1),FLAGS),
                            (Usage(),FLAGS|{"group_empty":False}),
                            (Usage(),FLAGS|{"reaped":False}),
                            (Usage(),FLAGS|{"retained_output_verified":False})):
            gate=self.running()
            self.assertEqual(gate.finish(ID,ID,usage,**flags),"reject-model-only")
        gate=self.running()
        gate.observe(ID,ID,Usage(4096,1,4096,1))
        self.assertEqual(gate.finish(ID,ID,Usage(),**FLAGS),"accepted-model-only")
        self.assertEqual(gate.report()["peak_sampled_inodes"],1)

    def test_invalid_observation_shape(self):
        for kwargs in (dict(inodes=True),dict(allocated_bytes=-1),dict(inodes=1<<64),
                       dict(unlinked_inodes=2,inodes=1),dict(unlinked_bytes=1),
                       dict(allocated_bytes=1),dict(unlinked_bytes=2,allocated_bytes=1,
                                                   inodes=1,unlinked_inodes=1)):
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                Usage(**kwargs)

    def test_actual_open_unlinked_named_scan_blind_spot(self):
        # Existing disposable filesystem only. No mount, privilege, quota or
        # capacity exhaustion. Keep one fixed 8192-byte file open across unlink.
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=root/"fixed-fixture"
            with p.open("xb+") as stream:
                stream.write(b"x"*8192)
                stream.flush()
                os.fsync(stream.fileno())
                named=scratch_usage(root)
                before=os.fstat(stream.fileno())
                self.assertEqual((named[0],named[2]),(8192,1))
                p.unlink()
                after=os.fstat(stream.fileno())
                self.assertEqual(scratch_usage(root),(0,0,0))
                self.assertEqual((after.st_dev,after.st_ino),(before.st_dev,before.st_ino))
                self.assertEqual((after.st_nlink,after.st_size),(0,8192))
                stream.seek(0)
                self.assertEqual(stream.read(),b"x"*8192)
                print("GEOCITIES_UNLINKED_SCRATCH_OBSERVATION",
                      {"named_logical":0,"open_logical":after.st_size,
                       "open_allocated":after.st_blocks*512,
                       "live_quota_verified":False},flush=True)
            self.assertEqual(scratch_usage(root),(0,0,0))
