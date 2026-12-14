import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from storage_comparison_trial import BACKENDS, canonical
from storage_publication_trial import PHASES, inspect, publish, marker


class PublicationTests(unittest.TestCase):
    def child(self,root,backend,stage,phase=None):
        # Fixed test modes in a parent-owned temporary cwd; no source paths.
        return subprocess.Popen([sys.executable,str(Path(__file__).resolve()),
            backend,stage,phase or "complete"],cwd=root,
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE)

    def finish(self,p):
        try:
            _,err=p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            raise
        return p.returncode,err

    def test_process_exit_visibility_at_each_boundary(self):
        results={}
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                results[backend]={}
                for phase in PHASES:
                    with self.subTest(backend=backend,phase=phase):
                        root=Path(tmp)/(backend+"-"+phase)
                        root.mkdir()
                        code,err=self.finish(self.child(root,backend,"stage-a",phase))
                        self.assertEqual((code,err),(71,b""))
                        committed=inspect(root,backend)
                        self.assertEqual(committed is not None,phase in ("linked","synced"))
                        self.assertTrue((root/"stage-a").is_dir())
                        if phase=="partial":
                            with self.assertRaises((ValueError,OSError)):
                                marker(root,backend,"stage-a")
                        code,err=self.finish(self.child(root,backend,"stage-b"))
                        self.assertEqual((code,err),(0 if committed is None else 73,b""))
                        winner=inspect(root,backend)
                        self.assertEqual(winner["stage"],"stage-b" if committed is None else "stage-a")
                        self.assertTrue((root/"stage-a").is_dir())
                        self.assertTrue((root/"stage-b").is_dir())
                        results[backend][phase]={"visible":committed is not None,
                            "winner":winner["stage"],"both_stages_retained":True}
        print("GEOCITIES_PUBLICATION_EXIT "+json.dumps(results,sort_keys=True),flush=True)

    def test_concurrent_publishers_one_winner(self):
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                with self.subTest(backend=backend):
                    root=Path(tmp)/backend
                    root.mkdir()
                    a=self.child(root,backend,"stage-a")
                    b=self.child(root,backend,"stage-b")
                    outcomes=[self.finish(a),self.finish(b)]
                    self.assertEqual(sorted(code for code,_ in outcomes),[0,73])
                    self.assertTrue(all(not err for _,err in outcomes))
                    winner=inspect(root,backend)
                    self.assertEqual(winner["stage"],"stage-a" if outcomes[0][0]==0 else "stage-b")
                    self.assertTrue((root/"stage-a").is_dir())
                    self.assertTrue((root/"stage-b").is_dir())
                    self.assertEqual(inspect(root,backend),winner)

    def test_marker_tamper_and_stage_corruption_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for backend in BACKENDS:
                with self.subTest(backend=backend):
                    job=root/backend
                    job.mkdir()
                    self.assertTrue(publish(job,backend,"stage-a"))
                    record=inspect(job,backend)
                    p=job/"commit.json"
                    # Mutate disposable test marker (also changes linked candidate).
                    p.write_bytes(canonical(record|{"manifest_sha256":"0"*64}))
                    with self.assertRaises(ValueError):
                        inspect(job,backend)
                    p.write_bytes(canonical(record))
                    self.assertEqual(inspect(job,backend),record)
                    with (job/"stage-a"/record["files"][0]["name"]).open("ab") as f:
                        f.write(b"x")
                    with self.assertRaises(ValueError):
                        inspect(job,backend)
                    self.assertTrue(p.exists())


if __name__=="__main__":
    if len(sys.argv)!=4 or sys.argv[1] not in BACKENDS or sys.argv[2] not in ("stage-a","stage-b") or sys.argv[3] not in (*PHASES,"complete"):
        raise SystemExit("Fixed synthetic publication mode required")
    raise SystemExit(0 if publish(Path.cwd(),sys.argv[1],sys.argv[2],
        None if sys.argv[3]=="complete" else sys.argv[3]) else 73)
