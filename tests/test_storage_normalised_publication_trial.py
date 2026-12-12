from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing

from storage_comparison_trial import BACKENDS, canonical, sha
from storage_manifest_trial import ManifestTrial
from storage_cohort_index_trial import verified_open
from storage_temporal_publication_trial import PHASES, publish, inspect, marker
from test_storage_manifest_trial import fixture
from test_storage_capture_time_trial import URL

FORMAT="normalised-cohort-v1"


def expected():
    return ManifestTrial(*fixture())


class NormalisedPublicationTests(unittest.TestCase):
    def child(self,root,backend,name,pin,phase="complete"):
        return subprocess.Popen([sys.executable,str(Path(__file__).resolve()),
            backend,name,pin,phase],cwd=root,stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)

    def finish(self,p):
        try:
            _,err=p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            raise
        return p.returncode,err

    def test_all_boundaries_and_competing_publishers(self):
        t=expected()
        pin=sha(t.manifest())
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                for phase in PHASES:
                    with self.subTest(backend=backend,phase=phase):
                        root=Path(tmp)/(backend+"-"+phase)
                        root.mkdir()
                        self.assertEqual(self.finish(self.child(root,backend,"stage-a",pin,phase)),(71,b""))
                        before=inspect(root,backend,t,pin,format=FORMAT)
                        self.assertEqual(before is not None,phase in ("linked","synced"))
                        if phase in ("partial","payload"):
                            with self.assertRaises(ValueError):
                                marker(root,backend,"stage-a",t,pin,format=FORMAT)
                        self.assertEqual(self.finish(self.child(root,backend,"stage-b",pin)),(73 if before else 0,b""))
                        winner=inspect(root,backend,t,pin,format=FORMAT)["stage"]
                        self.assertEqual(winner,"stage-a" if before else "stage-b")
                        self.assertTrue((root/"stage-a").is_dir())
                        self.assertTrue((root/"stage-b").is_dir())
                root=Path(tmp)/(backend+"-race")
                root.mkdir()
                a=self.child(root,backend,"stage-a",pin)
                b=self.child(root,backend,"stage-b",pin)
                outcomes=[self.finish(a),self.finish(b)]
                self.assertEqual(sorted(c for c,_ in outcomes),[0,73])
                self.assertTrue(all(not e for _,e in outcomes))
                self.assertEqual(inspect(root,backend,t,pin,format=FORMAT)["stage"],
                                 "stage-a" if outcomes[0][0]==0 else "stage-b")

    def test_format_and_repinned_response_corruption(self):
        t=expected()
        pin=sha(t.manifest())
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                with self.subTest(backend=backend):
                    root=Path(tmp)/backend
                    root.mkdir()
                    self.assertTrue(publish(root,backend,"stage-a",t,pin,format=FORMAT))
                    record=inspect(root,backend,t,pin,format=FORMAT)
                    with self.assertRaises(ValueError):
                        inspect(root,backend,t,pin)
                    with self.assertRaises(ValueError):
                        inspect(root,backend,t,"0"*64,format=FORMAT)
                    db=root/"stage-a"/"temporal"/"captures.sqlite"
                    with verified_open(db.parent,t,pin) as reader:
                        self.assertEqual(reader.cohort(0,URL+"asset").ordinals,(1,))
                    with closing(sqlite3.connect(db)) as con:
                        con.execute("UPDATE captures SET status=404 WHERE ordinal=1")
                        con.commit()
                    data=db.read_bytes()
                    for item in record["files"]:
                        if item["name"]=="temporal/captures.sqlite":
                            item.update(size=len(data),sha256=sha(data))
                    (root/"commit.json").write_bytes(canonical(record))
                    with self.assertRaises(ValueError):
                        inspect(root,backend,t,pin,format=FORMAT)
                    self.assertFalse(publish(root,backend,"stage-b",t,pin,format=FORMAT))
                    self.assertTrue((root/"stage-b").is_dir())
                    with self.assertRaises(ValueError):
                        inspect(root,backend,t,pin,format=FORMAT)


if __name__=="__main__":
    if (len(sys.argv)!=5 or sys.argv[1] not in BACKENDS
            or sys.argv[2] not in ("stage-a","stage-b")
            or sys.argv[4] not in (*PHASES,"complete")):
        raise SystemExit("Fixed synthetic normalised publication required")
    raise SystemExit(0 if publish(Path.cwd(),sys.argv[1],sys.argv[2],expected(),sys.argv[3],
        None if sys.argv[4]=="complete" else sys.argv[4],format=FORMAT) else 73)
