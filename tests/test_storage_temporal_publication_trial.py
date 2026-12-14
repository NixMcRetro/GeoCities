import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from storage_comparison_trial import BACKENDS, canonical, sha
from storage_manifest_trial import ManifestTrial
from storage_temporal_publication_trial import PHASES, inspect, marker, publish
from test_storage_manifest_trial import fixture


def expected():
    return ManifestTrial(*fixture())


class TemporalPublicationTests(unittest.TestCase):
    def child(self,root,backend,name,pin,phase=None):
        return subprocess.Popen([sys.executable,str(Path(__file__).resolve()),
            backend,name,pin,phase or "complete"],cwd=root,stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)

    def finish(self,p):
        try:
            _,err=p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            raise
        return p.returncode,err

    def test_exit_visibility_and_fresh_recovery(self):
        t=expected()
        pin=sha(t.manifest())
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                for phase in PHASES:
                    with self.subTest(backend=backend,phase=phase):
                        root=Path(tmp)/(backend+"-"+phase)
                        root.mkdir()
                        self.assertEqual(self.finish(self.child(root,backend,"stage-a",pin,phase)),(71,b""))
                        before=inspect(root,backend,t,pin)
                        self.assertEqual(before is not None,phase in ("linked","synced"))
                        if phase in ("partial","payload"):
                            with self.assertRaises(ValueError):
                                marker(root,backend,"stage-a",t,pin)
                        code=73 if before else 0
                        self.assertEqual(self.finish(self.child(root,backend,"stage-b",pin)),(code,b""))
                        self.assertEqual(inspect(root,backend,t,pin)["stage"],"stage-a" if before else "stage-b")
                        self.assertTrue((root/"stage-a").is_dir())
                        self.assertTrue((root/"stage-b").is_dir())

    def test_competing_publishers(self):
        t=expected()
        pin=sha(t.manifest())
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                with self.subTest(backend=backend):
                    root=Path(tmp)/backend
                    root.mkdir()
                    a=self.child(root,backend,"stage-a",pin)
                    b=self.child(root,backend,"stage-b",pin)
                    results=[self.finish(a),self.finish(b)]
                    self.assertEqual(sorted(c for c,_ in results),[0,73])
                    self.assertTrue(all(not err for _,err in results))
                    self.assertEqual(inspect(root,backend,t,pin)["stage"],
                                     "stage-a" if results[0][0]==0 else "stage-b")
                    self.assertTrue((root/"stage-a").is_dir())
                    self.assertTrue((root/"stage-b").is_dir())

    def test_republished_marker_cannot_override_parent_evidence(self):
        t=expected()
        pin=sha(t.manifest())
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                with self.subTest(backend=backend):
                    root=Path(tmp)/backend
                    root.mkdir()
                    self.assertTrue(publish(root,backend,"stage-a",t,pin))
                    record=inspect(root,backend,t,pin)
                    p=root/"commit.json"
                    with self.assertRaises(ValueError):
                        inspect(root,backend,t,"0"*64)
                    # Repin the file inventory after a semantic index mutation.
                    db=root/"stage-a"/"temporal"/"captures.sqlite"
                    con=sqlite3.connect(db)
                    try:
                        con.execute("UPDATE captures SET start=? WHERE ordinal=1",
                                    ("2009-10-26T10:00:00Z",))
                        con.commit()
                    finally:
                        con.close()
                    data=db.read_bytes()
                    for item in record["files"]:
                        if item["name"]=="temporal/captures.sqlite":
                            item.update(size=len(data),sha256=sha(data))
                    p.write_bytes(canonical(record))
                    with self.assertRaises(ValueError):
                        inspect(root,backend,t,pin)
                    # A conflicting publisher cannot overwrite a corrupt marker.
                    self.assertFalse(publish(root,backend,"stage-b",t,pin))
                    with self.assertRaises(ValueError):
                        inspect(root,backend,t,pin)
                    self.assertTrue((root/"stage-b").is_dir())


if __name__=="__main__":
    if (len(sys.argv)!=5 or sys.argv[1] not in BACKENDS
            or sys.argv[2] not in ("stage-a","stage-b")
            or sys.argv[4] not in (*PHASES,"complete")):
        raise SystemExit("Fixed synthetic temporal publication required")
    t=expected()
    raise SystemExit(0 if publish(Path.cwd(),sys.argv[1],sys.argv[2],t,sys.argv[3],
        None if sys.argv[4]=="complete" else sys.argv[4]) else 73)
