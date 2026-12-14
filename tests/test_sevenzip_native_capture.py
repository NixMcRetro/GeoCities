"""C4B ordinary-file and /proc observation tests; no delegated kernel changes."""
import os
import tempfile
import unittest
from pathlib import Path

from sevenzip_native_contract import CONTROLS, DESCRIPTORS, FILES
from sevenzip_native_capture import SnapshotReader, process_observation
from test_sevenzip_containment_evidence import records


class NativeCaptureTests(unittest.TestCase):
    def fixture(self, root):
        leaf = root/"worker"
        leaf.mkdir()
        data = {n: (v+"\n").encode() for n,v in CONTROLS.items()} | records()
        data |= {"cgroup.procs": b"", "cgroup.threads": b"",
                 "memory.current": b"0\n", "memory.peak": b"0\n",
                 "cgroup.kill": b"untouched"}
        self.assertEqual(set(data), DESCRIPTORS)
        for n,v in data.items():
            (leaf/n).write_bytes(v)
        return leaf

    def reader(self, root, leaf):
        r = os.open(root, os.O_RDONLY|os.O_DIRECTORY)
        try:
            d = os.open(leaf, os.O_RDONLY|os.O_DIRECTORY)
            try:
                return SnapshotReader(r,d)
            finally:
                os.close(d)
        finally:
            os.close(r)

    def test_actual_descriptor_snapshot_and_no_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            leaf = self.fixture(root)
            before = {p.name:p.read_bytes() for p in leaf.iterdir()}
            with self.reader(root,leaf) as r:
                s = r.snapshot()
                self.assertEqual(s["before"],s["after"])
                self.assertEqual(s["descriptors_before"],s["descriptors_after"])
                self.assertEqual(set(s["records"]),set(FILES))
                self.assertEqual(s["membership"],{"cgroup.procs":"","cgroup.threads":""})
                self.assertEqual(s["memory"],{"memory.current":"0\n","memory.peak":"0\n"})
                self.assertEqual(s["controls"],CONTROLS)
            self.assertEqual({p.name:p.read_bytes() for p in leaf.iterdir()},before)

    def test_replacement_and_control_drift_rejected(self):
        for case in ("replace","leaf","control","oversize","symlink"):
            with self.subTest(case=case),tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                leaf = self.fixture(root)
                with self.reader(root,leaf) as r:
                    if case=="replace":
                        (leaf/"cpu.stat").rename(leaf/"saved")
                        (leaf/"cpu.stat").write_bytes(records()["cpu.stat"])
                    elif case=="leaf":
                        leaf.rename(root/"old")
                        leaf.mkdir()
                    elif case=="control":
                        (leaf/"memory.max").write_bytes(b"max\n")
                    elif case=="oversize":
                        (leaf/"cpu.stat").write_bytes(b"x"*4097)
                    else:
                        (leaf/"cpu.stat").rename(leaf/"saved")
                        (leaf/"cpu.stat").symlink_to(leaf/"saved")
                    with self.assertRaises((OSError,ValueError)):
                        r.snapshot()

    def test_process_identity_matches_current_parent(self):
        process, parent = process_observation(os.getpid())
        self.assertEqual(process["pid"],os.getpid())
        self.assertGreater(process["start_ticks"],0)
        self.assertEqual(parent,os.getppid())
        for invalid in (False,0,-1):
            with self.assertRaises(ValueError):
                process_observation(invalid)
