import json
import os
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
import sqlite3
import test_sevenzip_decoder_trial as decoder
from storage_comparison_trial import BACKENDS,canonical,sha
from storage_cohort_index_trial import verified_open
from storage_decoder_publication_trial import prepare,commit,inspect,candidate,expected_trial
from sevenzip_job_budget import JobBudget


class DecoderPublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        decoder.DecoderTrial.setUpClass()

    def launch(self,mode):
        if mode.startswith("external-") and not os.environ.get("GEOCITIES_7ZZ"):
            if os.environ.get("GEOCITIES_REQUIRE_7ZZ")=="1":
                self.fail("Required independent generator absent")
            self.skipTest("Optional pinned 7zz oracle unavailable")
        worker=decoder.DecoderTrial()
        outcome=worker.launch_worker(mode,timeout=15)
        worker.accept_result(mode,*outcome)
        return worker.prepared_pins,outcome,worker.job_budget

    def test_actual_decoder_output_all_four_backends(self):
        for mode in ("solid","external-encoded"):
            pins,outcome,budget=self.launch(mode)
            with tempfile.TemporaryDirectory() as tmp:
                for backend in BACKENDS:
                    with self.subTest(mode=mode,backend=backend):
                        root=Path(tmp)/backend; root.mkdir()
                        pin=prepare(root,backend,"attempt-a",mode,pins,outcome,budget)
                        self.assertTrue(commit(root,backend,"attempt-a",mode,pins))
                        record=inspect(root,backend,mode,pins)
                        entries,t=expected_trial(mode,pins)
                        self.assertEqual(pin,sha(t.manifest()))
                        self.assertEqual(record["storage"]["occurrences"],len(entries))
                        self.assertEqual(record["ipc_sha256"],sha(outcome[1]))
                        with verified_open(root/"attempt-a"/"stage-a"/"temporal",t,pin) as reader:
                            self.assertIsNotNone(reader)
                        if mode=="solid":
                            self.assertEqual(t.index.timeline(t.index.rows[0].url).unknown,(0,1))
                            self.assertNotEqual(t.index.rows[0].digest,t.index.rows[1].digest)
                        self.assertTrue(all(r.status is None for r in t.resource.responses.values()))
                        self.assertTrue(all(r.chronology()[0]=="unknown" for r in t.index.rows.values()))

    def test_retain_failed_incomplete_and_wrong_source_attempts(self):
        mode="solid"; pins,outcome,budget=self.launch(mode)
        changed=json.loads(outcome[1]); changed["records"][0]["payload_hex"]="42"*41
        wrong=("0"*64,*pins[1:])
        with tempfile.TemporaryDirectory() as tmp:
            for n,bad,bad_pins,stop in (
                    ("corrupt",(0,canonical(changed),b"",False),pins,None),
                    ("partial",(71,b'{"partial":',b"",False),pins,None),
                    ("wrong",outcome,wrong,None),
                    ("interrupted",outcome,pins,"retained"),
                    ("staged",outcome,pins,"staged")):
                with self.subTest(case=n):
                    root=Path(tmp)/n; root.mkdir()
                    with self.assertRaises((ValueError,RuntimeError)):
                        prepare(root,"packed","attempt-a",mode,bad_pins,bad,budget,stop=stop)
                    self.assertEqual((root/"attempt-a"/"decoder.json").read_bytes(),bad[1])
                    self.assertIsNone(inspect(root,"packed",mode,pins))
                    if stop!="staged":
                        with self.assertRaises(ValueError):
                            commit(root,"packed","attempt-a",mode,pins)
                    prepare(root,"packed","attempt-b",mode,pins,outcome,budget)
                    self.assertTrue(commit(root,"packed","attempt-b",mode,pins))
                    self.assertEqual(inspect(root,"packed",mode,pins)["attempt"],"attempt-b")
                    self.assertTrue((root/"attempt-a").exists())

    def test_conflicting_publishers_and_repinned_corruption(self):
        mode="solid"; pins,outcome,budget=self.launch(mode)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in ("attempt-a","attempt-b"):
                prepare(root,"packed",name,mode,pins,outcome,budget)
            self.assertTrue(commit(root,"packed","attempt-a",mode,pins))
            self.assertFalse(commit(root,"packed","attempt-b",mode,pins))
            record=inspect(root,"packed",mode,pins)
            attempt=root/"attempt-a"
            db=attempt/"stage-a"/"temporal"/"captures.sqlite"
            with closing(sqlite3.connect(db)) as con:
                con.execute("UPDATE captures SET status=404 WHERE ordinal=0")
                con.commit()
            for f in record["storage"]["files"]:
                if f["name"]=="temporal/captures.sqlite":
                    data=db.read_bytes(); f.update(size=len(data),sha256=sha(data))
            (root/"commit.json").write_bytes(canonical(record))
            with self.assertRaises(ValueError):
                inspect(root,"packed",mode,pins)
            self.assertTrue((root/"attempt-b"/"receipt.json").exists())
