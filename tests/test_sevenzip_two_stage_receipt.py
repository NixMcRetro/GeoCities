"""Actual fixed external synthetic preparation/decode; containment trace is hypothetical."""
import json
import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import test_sevenzip_decoder_trial as decoder
from sevenzip_budget_record import canonical, for_publication, sha
from sevenzip_containment_receipt import Anchor, record, validate
from sevenzip_containment_retention import CAPS, PREP_CAPS, COMPLETE, completion, retain, reopen
from test_sevenzip_containment_receipt import GROUP, trace
from test_sevenzip_containment_evidence import records
from storage_decoder_publication_trial import contained_preflight, contained_retained_preflight
from storage_comparison_trial import BACKENDS

MODE = "external-encoded"


def two_stage_trace():
    t = trace()
    begin = t[2]["args"]
    begin["stage"] = "prepare"
    def event(i, cpu, wall, running, **kw):
        args = t[i]["args"] | dict(wall_usec=wall,
            records={k: v.decode("ascii") for k, v in records(
                cpu=cpu, current=int(running), populated=int(running)).items()}) | kw
        return dict(op=t[i]["op"], args=args)
    return t[:2] + [t[2], t[3], t[4],
        event(2, 10, 4, True, stage="decode"),
        event(3, 15, 5, True),
        event(4, 20, 6, False), event(5, 20, 7, False)]


def new_job():
    class Capture(decoder.DecoderTrial):
        def run_process(self, args, *a, **kw):
            result = super().run_process(args, *a, **kw)
            if args[0] == "prepare":
                self.preparation = result
            return result
    worker = Capture()
    outcome = worker.launch_worker(MODE, timeout=15)
    worker.accept_result(MODE, *outcome)
    pins = worker.prepared_pins
    budget = for_publication(worker.job_budget, MODE, pins, outcome)
    job = json.loads(budget)["job_id"]
    preparation = worker.preparation
    receipt = record(job, GROUP, sha(budget), MODE, pins, outcome,
                     two_stage_trace(), preparation=preparation)
    anchor = Anchor(job, GROUP, sha(receipt), sha(budget), sha(preparation[1]))
    return anchor, receipt, budget, MODE, pins, outcome, preparation


class TwoStageReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        decoder.DecoderTrial.setUpClass()
        if not os.environ.get("GEOCITIES_7ZZ"):
            if os.environ.get("GEOCITIES_REQUIRE_7ZZ") == "1":
                raise RuntimeError("Required pinned oracle missing")
            raise unittest.SkipTest("optional pinned oracle absent")
        cls.job = new_job()

    def check(self, raw=None, anchor=None, preparation=None):
        a, receipt, budget, mode, pins, outcome, prep = self.job
        return validate(receipt if raw is None else raw, a if anchor is None else anchor,
                        budget, mode, pins, outcome,
                        preparation=prep if preparation is None else preparation)

    def retain_job(self, root, job=None, **kw):
        *args, prep = self.job if job is None else job
        return retain(root, *args, preparation=prep, **kw)

    def test_receipt_and_all_publication_paths_refuse(self):
        a, receipt, budget, mode, pins, outcome, prep = self.job
        self.assertEqual(self.check()["terminal"]["cpu_usec"], 20)
        self.assertIs(self.check()["live_publication_authorised"], False)
        with tempfile.TemporaryDirectory() as tmp, patch(
                "storage_decoder_publication_trial.normalised.stage") as stage:
            root = Path(tmp)
            path = self.retain_job(root)
            self.assertEqual(set(x.name for x in path.iterdir()), set(CAPS) | set(PREP_CAPS) | {COMPLETE})
            self.assertIs(reopen(root, a, mode, pins)["live_publication_authorised"], False)
            for backend in BACKENDS:
                for operation in ("prepare", "commit", "inspect"):
                    with self.assertRaisesRegex(RuntimeError, "not verified"):
                        contained_preflight(operation, backend, receipt, a, budget,
                                            mode, pins, outcome, preparation=prep)
                    with self.assertRaisesRegex(RuntimeError, "not verified"):
                        contained_retained_preflight(operation, backend, root, a, mode, pins)
            stage.assert_not_called()

    def test_failed_malformed_and_wrong_prep_anchor(self):
        a, receipt, budget, mode, pins, outcome, prep = self.job
        for bad in ((42, prep[1], b"", False), (0, prep[1]+b"\0", b"", False),
                    (0, prep[1][:-1], b"", False), (0, prep[1], b"bad", False),
                    (0, prep[1], b"", True), (False, prep[1], b"", False)):
            with self.subTest(bad=bad[0], size=len(bad[1])), self.assertRaises(ValueError):
                self.check(preparation=bad)
        for wrong in (None, "0"*64):
            with self.assertRaises(ValueError):
                self.check(anchor=replace(a, preparation_sha256=wrong))
        with self.assertRaises(ValueError):
            validate(receipt, a, budget, mode, pins, outcome)

    def test_repinned_stage_counter_deadline_and_scope_rejection(self):
        a = self.job[0]
        changes = [(2, "stage", "decode"), (4, "valid_exit", False),
                   (4, "valid_output", False), (5, "stage", "prepare"),
                   (5, "records", {k: v.decode("ascii") for k, v in records(
                       cpu=0, current=1, populated=1).items()}),
                   (5, "wall_usec", 0), (6, "wall_usec", 25000000),
                   (6, "watchdog_ok", False), (7, "reaped", False)]
        for index, field, value in changes:
            with self.subTest(index=index, field=field):
                parsed = json.loads(self.job[1])
                parsed["trace"][index]["args"][field] = value
                raw = canonical(parsed)
                with self.assertRaises(ValueError):
                    self.check(raw, replace(a, receipt_sha256=sha(raw)))
        for field, value in (("schema", "synthetic-contained-decoder-receipt-v1"),
                             ("live_containment_verified", True)):
            parsed = json.loads(self.job[1])
            parsed[field] = value
            raw = canonical(parsed)
            with self.assertRaises(ValueError):
                self.check(raw, replace(a, receipt_sha256=sha(raw)))

    def test_repinned_stage_removal_rejected(self):
        a = self.job[0]
        parsed = json.loads(self.job[1])
        del parsed["trace"][2:5]
        raw = canonical(parsed)
        with self.assertRaises(ValueError):
            self.check(raw, replace(a, receipt_sha256=sha(raw)))

    def test_preparation_artifacts_tampering_even_with_new_completion(self):
        a, _, _, mode, pins, _, _ = self.job
        for name in PREP_CAPS:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                path = self.retain_job(root)
                files = {n: (path/n).read_bytes() for n in CAPS | PREP_CAPS}
                files[name] += b" "
                (path/name).write_bytes(files[name])
                (path/COMPLETE).write_bytes(completion(a, files))
                with self.assertRaises(ValueError):
                    reopen(root, a, mode, pins)

    def test_interrupted_retention_preserved_and_fresh_job_recovers(self):
        a, _, _, mode, pins, _, _ = self.job
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(RuntimeError):
                self.retain_job(root, stop="prepare.packet")
            path = root/("job-"+a.job_id)
            self.assertTrue((path/"prepare.packet").exists())
            self.assertFalse((path/COMPLETE).exists())
            with self.assertRaises(ValueError):
                reopen(root, a, mode, pins)
            with self.assertRaises(FileExistsError):
                self.retain_job(root)
            fresh = new_job()
            self.assertNotEqual(fresh[0].job_id, a.job_id)
            self.retain_job(root, fresh)
            self.assertIs(reopen(root, fresh[0], mode, fresh[4])["live_publication_authorised"], False)
            self.assertFalse((path/COMPLETE).exists())
