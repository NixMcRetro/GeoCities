"""Actual fixed decoder result plus hypothetical containment receipt."""
import copy
import json
import tempfile
import unittest
from dataclasses import asdict, replace
from pathlib import Path
from unittest.mock import patch

import test_sevenzip_decoder_trial as decoder
from sevenzip_budget_record import for_publication, canonical, sha
from sevenzip_containment_evidence import GroupIdentity
from sevenzip_containment_model import Limits
from sevenzip_containment_receipt import Anchor, record, validate, CAP
from test_sevenzip_containment_evidence import records
from storage_decoder_publication_trial import contained_preflight, prepare, commit, inspect
from storage_comparison_trial import BACKENDS

GROUP = GroupIdentity(12, 3, 42)


def trace():
    def counters(**kw):
        return {k: v.decode("ascii") for k, v in records(**kw).items()}
    common = dict(before=asdict(GROUP), after=asdict(GROUP), controls=Limits().controls())
    def obs(cpu, wall, running=False):
        return common | dict(records=counters(cpu=cpu, current=int(running),
            populated=int(running)), wall_usec=wall, watchdog_ok=True)
    return [
        dict(op="configure", args=common | dict(controllers=["cpu", "memory", "pids"],
            records=counters(), fresh=True, atomic_placement=True, no_escape=True,
            group_kill=True, scratch_bytes=1048576, scratch_inodes=128,
            scratch_exclusive=True)),
        dict(op="arm", args=dict(independent=True, absolute_deadline=True, kill_handle_bound=True)),
        dict(op="begin", args=obs(0, 1, True) | dict(stage="decode", atomic=True,
            member_verified=True, descriptor_policy=True, stage_policy_ready=True)),
        dict(op="observe", args=obs(5, 2, True)),
        dict(op="end", args=obs(10, 3) | dict(reaped=True, valid_exit=True, valid_output=True)),
        dict(op="finish", args=obs(10, 4) | dict(scratch_ok=True,
            cleanup_verified=True, watchdog_joined=True)),
    ]


class ContainmentReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        decoder.DecoderTrial.setUpClass()
        worker = decoder.DecoderTrial()
        cls.outcome = worker.launch_worker("solid")
        worker.accept_result("solid", *cls.outcome)
        cls.pins = worker.prepared_pins
        cls.budget = worker.job_budget
        cls.budget_data = for_publication(cls.budget, "solid", cls.pins, cls.outcome)
        cls.job = json.loads(cls.budget_data)["job_id"]
        cls.data = record(cls.job, GROUP, sha(cls.budget_data), "solid",
                          cls.pins, cls.outcome, trace())
        cls.anchor = Anchor(cls.job, GROUP, sha(cls.data), sha(cls.budget_data))

    def check(self, data=None, anchor=None, budget=None, outcome=None):
        return validate(self.data if data is None else data,
            self.anchor if anchor is None else anchor,
            self.budget_data if budget is None else budget, "solid", self.pins,
            self.outcome if outcome is None else outcome)

    def reject_repinned(self, changed):
        raw = canonical(changed)
        with self.assertRaises(ValueError):
            self.check(raw)
        with self.assertRaises(ValueError):
            self.check(raw, replace(self.anchor, receipt_sha256=sha(raw)))

    def test_bound_model_receipt_only(self):
        result = self.check()
        self.assertEqual(result["terminal"]["cpu_usec"], 10)
        self.assertEqual(result["terminal"]["pids_current"], 0)
        self.assertIs(result["live_publication_authorised"], False)

    def test_wrong_job_group_budget_and_output(self):
        for anchor in (replace(self.anchor, job_id="0"*32),
                       replace(self.anchor, group=GroupIdentity(12, 3, 43)),
                       replace(self.anchor, budget_sha256="0"*64)):
            with self.subTest(anchor=anchor), self.assertRaises(ValueError):
                self.check(anchor=anchor)
        with self.assertRaises(ValueError):
            self.check(budget=self.budget_data+b" ")
        with self.assertRaises(ValueError):
            self.check(outcome=(0, self.outcome[1]+b" ", b"", False))

    def test_noncanonical_and_scope_promotion(self):
        for raw in (b"", b"x"*(CAP+1), self.data+b" ",
                    b'{"schema":"x",'+self.data[1:]):
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                self.check(raw, replace(self.anchor, receipt_sha256=sha(raw)))
        for key in ("live_containment_verified", "live_scratch_quota_verified",
                    "immutable_source_verified"):
            changed = json.loads(self.data)
            changed[key] = True
            self.reject_repinned(changed)

    def test_repinned_invalid_lifecycle(self):
        for index, field, value in (
            (0, "fresh", False), (1, "independent", False),
            (2, "atomic", False), (2, "stage", "prepare"),
            (3, "after", dict(mount_id=12, device=3, inode=43)),
            (3, "controls", Limits().controls() | {"memory.max": "max"}),
            (3, "records", {k: v.decode("ascii") for k, v in records(memmax=1).items()}),
            (3, "wall_usec", 25000000), (4, "reaped", False),
            (4, "valid_output", False), (5, "scratch_ok", False),
            (5, "cleanup_verified", False), (5, "watchdog_joined", False)):
            with self.subTest(index=index, field=field):
                changed = json.loads(self.data)
                changed["trace"][index]["args"][field] = value
                self.reject_repinned(changed)
        changed = json.loads(self.data)
        changed["trace"].pop(4)
        self.reject_repinned(changed)

    def test_all_backends_and_operations_refuse_model_only(self):
        with patch("storage_decoder_publication_trial.normalised.stage") as stage:
            for backend in BACKENDS:
                for op in ("prepare", "commit", "inspect"):
                    with self.subTest(backend=backend, op=op):
                        with self.assertRaisesRegex(RuntimeError, "not verified"):
                            contained_preflight(op, backend, self.data, self.anchor,
                                self.budget_data, "solid", self.pins, self.outcome)
                        with self.assertRaises(ValueError):
                            contained_preflight(op, backend, b"", self.anchor,
                                self.budget_data, "solid", self.pins, self.outcome)
            stage.assert_not_called()

    def test_legacy_synthetic_path_remains_separate(self):
        # Fresh ledger per run; model preflight neither stages nor publishes.
        worker = decoder.DecoderTrial()
        outcome = worker.launch_worker("solid")
        worker.accept_result("solid", *outcome)
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                root = Path(tmp)/backend
                root.mkdir()
                with self.assertRaises(RuntimeError):
                    contained_preflight("prepare", backend, self.data, self.anchor,
                        self.budget_data, "solid", self.pins, self.outcome)
                self.assertEqual(list(root.iterdir()), [])
                prepare(root, backend, "attempt-a", "solid", worker.prepared_pins,
                        outcome, worker.job_budget)
                self.assertTrue(commit(root, backend, "attempt-a", "solid", worker.prepared_pins))
                self.assertIsNotNone(inspect(root, backend, "solid", worker.prepared_pins))
