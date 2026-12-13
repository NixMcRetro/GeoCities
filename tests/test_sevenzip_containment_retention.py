"""Retain and reopen model-only evidence using real fixed synthetic decoder IPC."""
import json
import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import test_sevenzip_decoder_trial as decoder
from sevenzip_budget_record import for_publication, sha
from sevenzip_containment_receipt import Anchor, record
from sevenzip_containment_retention import CAPS, COMPLETE, completion, retain, reopen
from test_sevenzip_containment_receipt import GROUP, trace
from storage_comparison_trial import BACKENDS
from storage_decoder_publication_trial import contained_retained_preflight


def new_job():
    worker = decoder.DecoderTrial()
    outcome = worker.launch_worker("solid")
    worker.accept_result("solid", *outcome)
    pins = worker.prepared_pins
    budget = for_publication(worker.job_budget, "solid", pins, outcome)
    job = json.loads(budget)["job_id"]
    receipt = record(job, GROUP, sha(budget), "solid", pins, outcome, trace())
    anchor = Anchor(job, GROUP, sha(receipt), sha(budget))
    return anchor, receipt, budget, "solid", pins, outcome


class ContainmentRetentionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        decoder.DecoderTrial.setUpClass()
        cls.job = new_job()

    def test_reopen_and_all_backends_stay_closed(self):
        anchor, _, _, mode, pins, _ = self.job
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = retain(root, *self.job)
            self.assertEqual({p.name for p in path.iterdir()}, set(CAPS) | {COMPLETE})
            result = reopen(root, anchor, mode, pins)
            self.assertIs(result["live_publication_authorised"], False)
            with patch("storage_decoder_publication_trial.normalised.stage") as stage:
                for backend in BACKENDS:
                    for operation in ("prepare", "commit", "inspect"):
                        with self.subTest(backend=backend, operation=operation):
                            with self.assertRaisesRegex(RuntimeError, "not verified"):
                                contained_retained_preflight(operation, backend, root,
                                    anchor, mode, pins)
                stage.assert_not_called()
            self.assertEqual(list(root.iterdir()), [path])

    def test_interrupted_evidence_retained_and_fresh_job_recovers(self):
        anchor, _, _, mode, pins, _ = self.job
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(RuntimeError):
                retain(root, *self.job, stop="budget.json")
            path = root/("job-"+anchor.job_id)
            self.assertTrue((path/"receipt.json").exists())
            self.assertFalse((path/COMPLETE).exists())
            with self.assertRaises(ValueError):
                reopen(root, anchor, mode, pins)
            with self.assertRaises(FileExistsError):
                retain(root, *self.job)
            fresh = new_job()
            self.assertNotEqual(fresh[0].job_id, anchor.job_id)
            retain(root, *fresh)
            self.assertIs(reopen(root, fresh[0], fresh[3], fresh[4])
                          ["live_publication_authorised"], False)
            self.assertTrue(path.exists())

    def test_mutated_or_missing_artifacts_fail(self):
        anchor, _, _, mode, pins, _ = self.job
        for name in (*CAPS, COMPLETE):
            for operation in ("missing", "append"):
                with self.subTest(name=name, operation=operation):
                    with tempfile.TemporaryDirectory() as tmp:
                        root = Path(tmp)
                        path = retain(root, *self.job)
                        target = path/name
                        if operation == "missing":
                            target.unlink()
                        else:
                            with target.open("ab") as stream:
                                stream.write(b" ")
                        with self.assertRaises(ValueError):
                            reopen(root, anchor, mode, pins)

    def test_recalculated_completion_and_wrong_anchor_fail(self):
        anchor, _, _, mode, pins, _ = self.job
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = retain(root, *self.job)
            files = {name: (path/name).read_bytes() for name in CAPS}
            files["decoder.json"] += b" "
            (path/"decoder.json").write_bytes(files["decoder.json"])
            (path/COMPLETE).write_bytes(completion(anchor, files))
            with self.assertRaises(ValueError):
                reopen(root, anchor, mode, pins)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            retain(root, *self.job)
            for other in (replace(anchor, receipt_sha256="0"*64),
                          replace(anchor, budget_sha256="0"*64),
                          replace(anchor, job_id="0"*32)):
                with self.assertRaises(ValueError):
                    reopen(root, other, mode, pins)

    def test_links_and_unexpected_entries_fail(self):
        anchor, _, _, mode, pins, _ = self.job
        for kind in ("symlink", "hardlink", "extra"):
            with self.subTest(kind=kind):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    path = retain(root, *self.job)
                    target = path/"receipt.json"
                    if kind == "symlink":
                        saved = root/"saved"
                        target.rename(saved)
                        target.symlink_to(saved)
                    elif kind == "hardlink":
                        os.link(target, root/"alias")
                    else:
                        (path/"extra").write_bytes(b"x")
                    with self.assertRaises(ValueError):
                        reopen(root, anchor, mode, pins)
