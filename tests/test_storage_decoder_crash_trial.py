"""Actual process-exit boundaries using only the fixed synthetic decoder fixture."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

# Direct script execution sets sys.path[0] to tests/, not the repository.
# Resolve the fixed checkout from this file, never from external input.
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import test_sevenzip_decoder_trial as decoder
from storage_comparison_trial import BACKENDS,canonical,sha
from storage_decoder_publication_trial import (
    prepare,commit,inspect,candidate,PREPARE_BOUNDARIES,COMMIT_BOUNDARIES,ATTEMPTS)
from sevenzip_job_budget import JobBudget

MODE="solid"
BOUNDARIES=PREPARE_BOUNDARIES+COMMIT_BOUNDARIES


def launch():
    worker=decoder.DecoderTrial()
    outcome=worker.launch_worker(MODE)
    worker.accept_result(MODE,*outcome)
    return worker.prepared_pins,outcome,worker.job_budget


def child(root,backend,name,phase):
    pins,outcome,budget=launch()
    prepare(root,backend,name,MODE,pins,outcome,budget,
            stop=phase if phase in PREPARE_BOUNDARIES else None,crash=True)
    return 0 if commit(root,backend,name,MODE,pins,
                       stop=phase if phase in COMMIT_BOUNDARIES else None) else 73


class DecoderCrashTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        decoder.DecoderTrial.setUpClass()

    def start(self,root,backend,name,phase):
        # Keep repository cwd so the existing worker can import its fixed modules.
        return subprocess.Popen([sys.executable,str(Path(__file__).resolve()),
            str(root),backend,name,phase],stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)

    def finish(self,p):
        try:
            out,err=p.communicate(timeout=25)
        except subprocess.TimeoutExpired:
            import signal
            os.killpg(p.pid,signal.SIGKILL)
            p.communicate()
            raise
        return p.returncode,out,err

    def test_process_exit_at_every_boundary_and_fresh_recovery(self):
        pins=decoder.input_pins(decoder.hand_parts(MODE))
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                for phase in BOUNDARIES:
                    with self.subTest(backend=backend,phase=phase):
                        root=Path(tmp)/(backend+"-"+phase)
                        root.mkdir()
                        self.assertEqual(self.finish(self.start(root,backend,"attempt-a",phase)),(71,b"",b""))
                        visible=phase in ("linked","synced")
                        before=inspect(root,backend,MODE,pins)
                        self.assertEqual(before is not None,visible)
                        if phase in ("retained","budget","budget-pin","receipt","partial","payload"):
                            with self.assertRaises(ValueError):
                                candidate(root,backend,"attempt-a",MODE,pins)
                        stage=root/"attempt-a"
                        self.assertEqual((stage/"budget.json").exists(),phase!="retained")
                        self.assertEqual((root/"attempt-a.budget-pin").exists(),phase not in ("retained","budget"))
                        self.assertEqual((stage/"receipt.json").exists(),phase not in ("retained","budget","budget-pin"))
                        # Retained evidence must not change during recovery, even
                        # when the first attempt was incomplete and never published.
                        retained={p:p.read_bytes() for p in (
                            stage/"decoder.json",stage/"status.json",stage/"diagnostic",
                            stage/"budget.json",root/"attempt-a.budget-pin",stage/"receipt.json") if p.exists()}
                        self.assertEqual(self.finish(self.start(root,backend,"attempt-b","complete")),
                                         (73 if visible else 0,b"",b""))
                        self.assertEqual(inspect(root,backend,MODE,pins)["attempt"],
                                         "attempt-a" if visible else "attempt-b")
                        self.assertTrue((root/"attempt-a"/"decoder.json").is_file())
                        self.assertTrue((root/"attempt-b"/"receipt.json").is_file())
                        for path,data in retained.items():
                            self.assertEqual(path.read_bytes(),data)
                        if (root/"attempt-a.budget-pin").exists():
                            self.assertNotEqual((root/"attempt-a.budget-pin").read_bytes(),
                                                (root/"attempt-b.budget-pin").read_bytes())
                        if visible:
                            self.assertEqual(inspect(root,backend,MODE,pins),before)
        print("DECODER_PUBLICATION_EXIT_BOUNDARIES "+str(len(BACKENDS)*len(BOUNDARIES)),flush=True)

    def test_concurrent_publishers_each_backend(self):
        pins=decoder.input_pins(decoder.hand_parts(MODE))
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                with self.subTest(backend=backend):
                    root=Path(tmp)/backend; root.mkdir()
                    a=self.start(root,backend,"attempt-a","complete")
                    b=self.start(root,backend,"attempt-b","complete")
                    results=[self.finish(a),self.finish(b)]
                    self.assertEqual(sorted(r[0] for r in results),[0,73])
                    self.assertTrue(all(r[1:]==(b"",b"") for r in results))
                    winner="attempt-a" if results[0][0]==0 else "attempt-b"
                    self.assertEqual(inspect(root,backend,MODE,pins)["attempt"],winner)
                    self.assertTrue(all((root/name/"receipt.json").exists() for name in ATTEMPTS))

    def test_receipt_repin_and_missing_budget_reject(self):
        pins,outcome,budget=launch()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with self.assertRaises(ValueError):
                prepare(root,"packed","attempt-a",MODE,pins,outcome,JobBudget())
            self.assertTrue((root/"attempt-a"/"decoder.json").exists())
            self.assertIsNone(inspect(root,"packed",MODE,pins))
            prepare(root,"packed","attempt-b",MODE,pins,outcome,budget)
            self.assertTrue(commit(root,"packed","attempt-b",MODE,pins))
            record=inspect(root,"packed",MODE,pins)
            receipt=root/"attempt-b"/"receipt.json"
            changed=json.loads(receipt.read_bytes())
            changed["records"][0]["parsed_raw_utf16le_hex"]="00"
            data=canonical(changed)
            receipt.write_bytes(data)
            record["receipt_sha256"]=sha(data)
            (root/"commit.json").write_bytes(canonical(record))
            with self.assertRaises(ValueError):
                inspect(root,"packed",MODE,pins)
            self.assertTrue((root/"attempt-a").exists())


if __name__=="__main__":
    if (len(sys.argv)!=5 or sys.argv[2] not in BACKENDS or sys.argv[3] not in ATTEMPTS
            or sys.argv[4] not in (*BOUNDARIES,"complete")):
        raise SystemExit("Fixed synthetic crash test required")
    root=Path(sys.argv[1])
    if not root.is_absolute() or not root.is_dir() or root.is_symlink():
        raise SystemExit("Trusted temporary root required")
    raise SystemExit(child(root,*sys.argv[2:]))
