"""Regression tests for Phase 2 adapter, blinding, verification and scoring."""
from collections import Counter
from hashlib import sha256
import inspect
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import recovery_study_trial as trial
import recovery_study_phase2 as phase2


def _digest(tag):
    return sha256(tag.encode("utf-8")).hexdigest()


def _capture(url, tag, *, locator=None, archive="archive-a", size=10,
             captured_at=None, soft404=False, quarantined=False):
    return trial.SyntheticCapture(
        url=url,
        payload_sha256=_digest(tag),
        payload_size=size,
        source_locator=locator or f"{archive}:0",
        captured_at=captured_at,
        soft404=soft404,
        quarantined=quarantined,
        archive_id=archive,
    )


def _target(ordinal, target_url, *, sample_id=None, stratum="S1_test",
            occurrence_ids=None, weight=None, contexts=None):
    occurrence_ids = tuple(occurrence_ids or (ordinal + 1,))
    weight = len(occurrence_ids) if weight is None else weight
    contexts = tuple(contexts or (phase2.OccurrenceContext("archive-a"),))
    return phase2.TargetSpec(
        ordinal=ordinal,
        sample_id=sample_id or f"T{ordinal + 1}",
        target_url=target_url,
        stratum=stratum,
        occurrence_ids=occurrence_ids,
        missing_reference_count=weight,
        contexts=contexts,
    )


def _outcomes_for(targets, overrides=None):
    overrides = overrides or {}
    outcomes = []
    for target in targets:
        for method in trial.METHOD_NAMES:
            kwargs = overrides.get((target.ordinal, method), {})
            outcomes.append(trial.Outcome(
                target.ordinal, method,
                kwargs.get("classification", "unresolved"),
                kwargs.get("temporal", "undated-unknown"),
                kwargs.get("conflict", False),
                kwargs.get("overflow", False),
                kwargs.get("truncated", False),
                kwargs.get("not_evaluated", False),
                kwargs.get("observation_only", False),
                kwargs.get("proposal_count", 0),
                kwargs.get("retained_count", 0),
                kwargs.get("dropped_count", 0),
                kwargs.get("reason", ""),
            ))
    return outcomes


def _ledger_row(ordinal, method, proposed_class, url="http://example.invalid/candidate"):
    return {
        "target_ordinal": ordinal,
        "method": method,
        "proposed_class": proposed_class,
        "candidate_url": url,
        "payload_sha256": _digest(f"{ordinal}:{method}:{proposed_class}"),
        "source_locators": [f"archive-{ordinal}:0"],
        "temporal": "undated-unknown",
        "reason": "test",
        "observation_only": False,
    }


def _write_verified_fixture(directory, captures, target_defs, *,
                            sampler=False):
    """Create synthetic frozen files and run mandatory authentication."""
    root = Path(directory)
    baseline_dir = root / "baseline"
    baseline_dir.mkdir(mode=0o700)
    manifest = {"records": [], "missing": []}
    for record_id, capture in enumerate(captures, start=1):
        archive = capture.archive_id
        member_text = capture.source_locator.rsplit(":", 1)[1]
        manifest["records"].append({
            "id": record_id,
            "url": capture.url,
            "sha256": capture.payload_sha256,
            "size": capture.payload_size,
            "archive_sha256": archive,
            "member_ordinal": int(member_text),
        })
    source_record_id = len(captures) + 1
    missing_id = 1
    sample_targets = []
    for target_def in target_defs:
        occurrence_ids = []
        for occurrence in target_def["occurrences"]:
            archive = occurrence.get("archive", "archive-a")
            encoding = occurrence.get("encoding", "utf-8")
            manifest["records"].append({
                "id": source_record_id,
                "url": target_def["target"],
                "charset": encoding,
                "archive_sha256": archive,
                "member_ordinal": source_record_id,
            })
            manifest["missing"].append({
                "id": missing_id,
                "source_id": source_record_id,
                "source_archive_sha256": archive,
                "target": target_def["target"],
                "role": "href",
            })
            occurrence_ids.append(missing_id)
            source_record_id += 1
            missing_id += 1
        sample_targets.append({
            "sample_id": target_def["sample_id"],
            "target": target_def["target"],
            "stratum": target_def["stratum"],
            "occurrence_ids": occurrence_ids,
            "missing_reference_count": len(occurrence_ids),
        })
    strata_counts = dict(sorted(Counter(
        row["stratum"] for row in sample_targets).items()))
    sample_manifest = {
        "schema": "geo51-r10-r3-phase0-sample-manifest-v1",
        "selected_count": len(sample_targets),
        "selected_stratum_counts": strata_counts,
        "shortfalls": {},
        "targets": sample_targets,
    }
    manifest_path = root / "manifest.json"
    summary_path = root / "summary.json"
    manifest_path.write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")
    summary_path.write_text("{}", encoding="utf-8")
    baseline_hashes = {}
    for name in phase2.REQUIRED_BASELINE_FILES:
        path = baseline_dir / name
        path.write_text(json.dumps({"result": "PASS", "file": name}), encoding="utf-8")
        baseline_hashes[name] = sha256(path.read_bytes()).hexdigest()
    manifest_sha = sha256(manifest_path.read_bytes()).hexdigest()
    summary_sha = sha256(summary_path.read_bytes()).hexdigest()
    config = phase2.frozen_configuration()
    registration = {
        "schema": "geo51-r10-r3-phase0-registration-v1",
        "selected_count": len(sample_targets),
        "selected_stratum_counts": strata_counts,
        "shortfalls": {},
        "quota_per_nonempty_stratum": 25,
        "maximum_unique_targets": 200,
        "manifest_sha256": manifest_sha,
        "summary_sha256": summary_sha,
        "baseline_file_sha256": baseline_hashes,
        "methods_frozen": {
            "method_version": config["method_version"],
            "schema_version": config["schema_version"],
            "method_fingerprint": config["method_fingerprint"],
            "method_order": config["method_order"],
            "per_method_target_candidate_limit":
                config["per_method_target_candidate_limit"],
            "global_row_limit": config["global_row_limit"],
            "temporal_policy_fingerprint":
                config["temporal_policy_fingerprint"],
            "reference": "synthetic-fixture",
        },
        "study_plan_commit": phase2.EXPECTED_STUDY_PLAN_COMMIT,
        "verify_workspace_result": {
            "result": "PASS",
            "manifest_sha256": manifest_sha,
            "summary_sha256": summary_sha,
        },
    }
    sampler_path = None
    if sampler:
        sampler_path = root / "sampler.py"
        sampler_path.write_text("#!/usr/bin/python3\n", encoding="utf-8")
        registration["sampler_sha256"] = sha256(sampler_path.read_bytes()).hexdigest()
    registration_path = root / "registration.json"
    registration_path.write_text(
        json.dumps(registration, sort_keys=True), encoding="utf-8")
    sample_path = root / "sample.json"
    sample_path.write_text(
        json.dumps(sample_manifest, sort_keys=True), encoding="utf-8")
    files = {
        "registration": registration_path,
        "sample": sample_path,
        "manifest": manifest_path,
        "summary": summary_path,
        "baseline_dir": baseline_dir,
        "sampler": sampler_path,
        "registration_sha256": sha256(registration_path.read_bytes()).hexdigest(),
        "sample_sha256": sha256(sample_path.read_bytes()).hexdigest(),
    }
    guard = trial.ResourceGuard(
        phase2.phase2_budget(), clock=lambda: 0.0, rss_kib=lambda: 1)
    verified = phase2.verify_frozen_phase0_inputs(
        registration_path=registration_path,
        sample_path=sample_path,
        manifest_path=manifest_path,
        summary_path=summary_path,
        baseline_dir=baseline_dir,
        expected_sample_sha256=files["sample_sha256"],
        expected_registration_sha256=files["registration_sha256"],
        sampler_path=sampler_path,
        guard=guard,
    )
    return verified, files


class FailingPhaseGuard(trial.ResourceGuard):
    def __init__(self, fail_phase):
        super().__init__(
            phase2.phase2_budget(), clock=lambda: 0.0, rss_kib=lambda: 1)
        self.fail_phase = fail_phase
        self.seen = []

    def check(self, phase=None):
        if phase is not None:
            self.phase = phase
            self.seen.append(phase)
        if phase is not None and phase == self.fail_phase:
            self._fail("injected-" + phase, 1, 1)
        super().check(phase)


class RecoveryStudyPhase2Tests(unittest.TestCase):
    def test_frozen_configuration_and_resource_limits(self):
        frozen = phase2.frozen_configuration()
        self.assertEqual(frozen["method_fingerprint"],
                         phase2.EXPECTED_METHOD_FINGERPRINT)
        self.assertEqual(frozen["temporal_policy_fingerprint"],
                         phase2.EXPECTED_TEMPORAL_POLICY_FINGERPRINT)
        self.assertEqual(frozen["method_order"], list(trial.METHOD_NAMES))
        self.assertEqual(frozen["per_method_target_candidate_limit"], 5)
        self.assertEqual(frozen["global_row_limit"], 2000)
        self.assertEqual(phase2.EXPECTED_STUDY_PLAN_COMMIT,
                         "557db57cda26612fe2b548d8711e1c5ecb12a59a")
        budget = phase2.phase2_budget()
        self.assertEqual(budget.wall_seconds, 1200.0)
        self.assertEqual(budget.max_rss_kib, 2 * 1024 * 1024)
        self.assertEqual(budget.max_analysis_payload_bytes, 64 * 1024 ** 2)
        self.assertEqual(budget.max_scratch_bytes, 256 * 1024 ** 2)
        self.assertEqual(phase2.PHASE2_MAX_LEDGER_BYTES, 20 * 1024 ** 2)
        self.assertEqual(
            budget.max_rss_kib * 1024 + phase2.PHASE2_HOST_MEMORY_RESERVE_BYTES,
            4 * 1024 ** 3)
        self.assertEqual(
            budget.max_scratch_bytes + phase2.PHASE2_MAX_LEDGER_BYTES
            + phase2.PHASE2_HOST_DISK_RESERVE_BYTES,
            1_363_148_800)

    def test_private_ledger_cap_and_exclusive_write(self):
        with tempfile.TemporaryDirectory() as directory:
            os.chmod(directory, 0o700)
            path = Path(directory) / "ledger.json"
            guard = trial.ResourceGuard(
                phase2.phase2_budget(), clock=lambda: 0.0, rss_kib=lambda: 1)
            info = phase2.write_private_ledger(
                path, [{"a": 1}], max_bytes=1024, guard=guard)
            self.assertEqual(info["bytes"], len(b'[{"a":1}]\n'))
            self.assertEqual(info["mode"], "0o600")
            self.assertTrue(path.is_file())
            with self.assertRaises(FileExistsError):
                phase2.write_private_ledger(path, [{"a": 2}])
            big = Path(directory) / "too-big.json"
            with self.assertRaises(phase2.LedgerLimitExceeded):
                phase2.write_private_ledger(big, ["x" * 100], max_bytes=10)
            self.assertFalse(big.exists())

    def test_sample_manifest_validation_and_adapter_mapping(self):
        d_a = _digest("a")
        d_b = _digest("b")
        manifest = {
            "records": [
                {"id": 1, "url": "http://example.invalid/a/index.html",
                 "sha256": d_a, "size": 10, "archive_sha256": "A",
                 "member_ordinal": 1},
                {"id": 2, "url": "http://example.invalid/b/index.html",
                 "sha256": d_b, "size": 20, "archive_sha256": "B",
                 "member_ordinal": 1},
                {"id": 4, "url": "http://example.invalid/page1.html",
                 "charset": "windows-1252", "archive_sha256": "A",
                 "member_ordinal": 4},
                {"id": 5, "url": "http://example.invalid/page2.html",
                 "charset": None, "archive_sha256": "B", "member_ordinal": 5},
            ],
            "missing": [
                {"id": 1, "source_id": 4, "source_archive_sha256": "A",
                 "target": "http://example.invalid/dir", "role": "href"},
                {"id": 2, "source_id": 5, "source_archive_sha256": "B",
                 "target": "http://example.invalid/dir", "role": "href"},
                {"id": 3, "source_id": 4, "source_archive_sha256": "A",
                 "target": "http://example.invalid/other", "role": "src"},
            ],
        }
        sample = {
            "schema": "geo51-r10-r3-phase0-sample-manifest-v1",
            "selected_count": 1,
            "selected_stratum_counts": {"S1_test": 1},
            "shortfalls": {},
            "targets": [{
                "sample_id": "T1",
                "target": "http://example.invalid/dir",
                "stratum": "S1_test",
                "occurrence_ids": [1, 2],
                "missing_reference_count": 2,
            }],
        }
        registration = {
            "schema": "geo51-r10-r3-phase0-registration-v1",
            "selected_count": 1,
            "selected_stratum_counts": {"S1_test": 1},
            "shortfalls": {},
            "quota_per_nonempty_stratum": 25,
            "maximum_unique_targets": 200,
        }
        summary = phase2.validate_sample_manifest(registration, sample)
        self.assertEqual(summary["selected_targets"], 1)
        self.assertEqual(summary["strata"], 1)
        self.assertEqual(summary["selected_occurrences"], 2)
        with self.assertRaises(ValueError):
            phase2.validate_sample_manifest(
                dict(registration, selected_count=2), sample)
        targets = phase2.sample_targets_from_manifest(sample, manifest)
        self.assertEqual(len(targets), 1)
        self.assertEqual(len(targets[0].contexts), 2)
        self.assertEqual(
            {context.source_encoding for context in targets[0].contexts},
            {"windows-1252", "utf-8"})
        pages = phase2.page_occurrences_for_sample(targets, manifest)
        self.assertEqual(pages, {4: (1, 3), 5: (2,)})
        material = phase2.build_candidate_material(manifest)
        self.assertEqual(len(material.captures), 2)
        self.assertEqual({c.archive_id for c in material.captures}, {"A", "B"})
        filtered = phase2.build_candidate_material(
            manifest, excluded_locators={"A:1"},
            quarantined_locators={"B:1"})
        self.assertEqual(len(filtered.captures), 1)
        self.assertTrue(filtered.captures[0].quarantined)
        aliases = phase2.normalise_aliases([{
            "from_url": "http://example.invalid/old",
            "to_url": "http://example.invalid/new",
            "evidence_kind": "meta-refresh",
            "evidence_locator": "evidence:meta",
        }])
        self.assertEqual(len(aliases), 1)
        self.assertEqual(aliases[0].evidence_kind, "meta-refresh")

    def test_mandatory_frozen_input_verification_and_candidate_gate(self):
        captures = [_capture(
            "http://example.invalid/exact.gif", "exact",
            locator="archive-a:0")]
        target_defs = [{
            "sample_id": "T1",
            "target": "http://example.invalid/exact.gif",
            "stratum": "S1_test",
            "occurrences": [{"archive": "archive-a", "encoding": "utf-8"}],
        }]
        with tempfile.TemporaryDirectory() as directory:
            verified, files = _write_verified_fixture(
                directory, captures, target_defs, sampler=True)
            self.assertEqual(verified.sample_sha256, files["sample_sha256"])
            self.assertEqual(
                verified.configuration, phase2.frozen_configuration())
            with self.assertRaises(TypeError):
                phase2.run_candidate_study(
                    {"sample": "not-verified"}, aliases=())
            with self.assertRaises(TypeError):
                phase2.VerifiedFrozenInputs(
                    registration={}, sample_manifest={}, manifest={},
                    targets=(), sample_sha256="", registration_sha256="",
                    manifest_sha256="", summary_sha256="",
                    baseline_sha256={}, configuration={}, sample_summary={})
            with self.assertRaises(AttributeError):
                verified.sample_sha256 = "0" * 64
            # Wrong digest pins fail closed before parsing/execution.
            with self.assertRaises(ValueError):
                phase2.verify_frozen_phase0_inputs(
                    registration_path=files["registration"],
                    sample_path=files["sample"],
                    manifest_path=files["manifest"],
                    summary_path=files["summary"],
                    baseline_dir=files["baseline_dir"],
                    expected_sample_sha256="0" * 64,
                    expected_registration_sha256=files["registration_sha256"])
            # Modify sample bytes without changing its structural content.
            files["sample"].write_bytes(files["sample"].read_bytes() + b"\n")
            with self.assertRaises(ValueError):
                phase2.verify_frozen_phase0_inputs(
                    registration_path=files["registration"],
                    sample_path=files["sample"],
                    manifest_path=files["manifest"],
                    summary_path=files["summary"],
                    baseline_dir=files["baseline_dir"],
                    expected_sample_sha256=files["sample_sha256"],
                    expected_registration_sha256=files["registration_sha256"])
            # Restore sample bytes, then tamper a baseline pin target.
            files["sample"].write_text(
                files["sample"].read_text(encoding="utf-8").rstrip("\n"),
                encoding="utf-8")
            baseline = files["baseline_dir"] / "missing-audit.json"
            baseline.write_text('{"tampered": true}', encoding="utf-8")
            with self.assertRaises(ValueError):
                phase2.verify_frozen_phase0_inputs(
                    registration_path=files["registration"],
                    sample_path=files["sample"],
                    manifest_path=files["manifest"],
                    summary_path=files["summary"],
                    baseline_dir=files["baseline_dir"],
                    expected_sample_sha256=files["sample_sha256"],
                    expected_registration_sha256=files["registration_sha256"])
            # Tamper frozen configuration and repin registration; must still fail.
            baseline.write_text(
                json.dumps({"result": "PASS", "file": "missing-audit.json"}),
                encoding="utf-8")
            registration = json.loads(
                files["registration"].read_text(encoding="utf-8"))
            registration["methods_frozen"]["method_version"] = "changed-v999"
            files["registration"].write_text(
                json.dumps(registration, sort_keys=True), encoding="utf-8")
            new_reg_sha = sha256(files["registration"].read_bytes()).hexdigest()
            with self.assertRaises(ValueError):
                phase2.verify_frozen_phase0_inputs(
                    registration_path=files["registration"],
                    sample_path=files["sample"],
                    manifest_path=files["manifest"],
                    summary_path=files["summary"],
                    baseline_dir=files["baseline_dir"],
                    expected_sample_sha256=files["sample_sha256"],
                    expected_registration_sha256=new_reg_sha)

    def test_m0_target_union_preserves_cross_context_conflict(self):
        captures = [
            _capture("http://example.invalid/dir/index.html", "payload-a",
                     locator="archive-a:0", archive="archive-a"),
            _capture("http://example.invalid/dir/index.html", "payload-b",
                     locator="archive-b:0", archive="archive-b"),
        ]
        target_defs = [{
            "sample_id": "T1",
            "target": "http://example.invalid/dir",
            "stratum": "S1_test",
            "occurrences": [
                {"archive": "archive-a"},
                {"archive": "archive-b"},
            ],
        }]
        with tempfile.TemporaryDirectory() as directory:
            verified, _files = _write_verified_fixture(
                directory, captures, target_defs)
            result = phase2.run_candidate_study(verified)
            self.assertEqual(result["result"], "PASS")
            self.assertEqual(result["m0_context_counts"], [2])
            outcome = [o for o in result["outcomes"]
                       if o.method == "M0-baseline"][0]
            self.assertEqual(outcome.classification, "ambiguous")
            self.assertTrue(outcome.conflict)
            m0_rows = [row for row in result["ledger"]
                       if row["method"] == "M0-baseline"]
            self.assertEqual(len(m0_rows), 2)
            self.assertEqual({row["payload_sha256"] for row in m0_rows},
                             {_digest("payload-a"), _digest("payload-b")})
            self.assertEqual({row["source_locators"][0] for row in m0_rows},
                             {"archive-a:0", "archive-b:0"})

    def test_m0_single_context_and_overflow_are_bounded(self):
        captures = [
            _capture("http://example.invalid/dir/index.html", "payload-a",
                     locator="archive-a:0", archive="archive-a"),
            _capture("http://example.invalid/dir/index.html", "payload-b",
                     locator="archive-b:0", archive="archive-b"),
        ]
        target_defs = [{
            "sample_id": "T1",
            "target": "http://example.invalid/dir",
            "stratum": "S1_test",
            "occurrences": [{"archive": "archive-a"}],
        }]
        with tempfile.TemporaryDirectory() as directory:
            verified, _files = _write_verified_fixture(
                directory, captures, target_defs)
            result = phase2.run_candidate_study(verified)
            m0 = [o for o in result["outcomes"]
                  if o.method == "M0-baseline"][0]
            self.assertEqual(m0.classification, "confirmed-url-capture")
        many = [
            _capture("http://example.invalid/many/index.html", f"p-{index}",
                     locator=f"archive-{index}:0", archive=f"archive-{index}")
            for index in range(6)
        ]
        overflow_defs = [{
            "sample_id": "T1",
            "target": "http://example.invalid/many",
            "stratum": "S1_test",
            "occurrences": [{"archive": "archive-other"}],
        }]
        with tempfile.TemporaryDirectory() as directory:
            verified, _files = _write_verified_fixture(
                directory, many, overflow_defs)
            overflow_result = phase2.run_candidate_study(verified)
            overflow_m0 = [
                o for o in overflow_result["outcomes"]
                if o.method == "M0-baseline"][0]
            self.assertEqual(
                overflow_m0.classification, "ambiguous-truncated")
            self.assertTrue(overflow_m0.overflow)
            self.assertTrue(overflow_m0.truncated)
            self.assertEqual(overflow_m0.dropped_count, 1)
            self.assertEqual(
                len([row for row in overflow_result["ledger"]
                     if row["method"] == "M0-baseline"]), 5)

    def test_methods_aliases_payload_hint_limit_and_withheld_projection(self):
        captures = [
            _capture("http://example.invalid/asset.gif", "exact",
                     locator="archive-a:0"),
            _capture("http://example.invalid/dest.gif", "dest",
                     locator="archive-a:1", captured_at="2001-05-02"),
            _capture("http://example.invalid/actual/IMG.GIF", "payload",
                     locator="archive-a:2"),
        ]
        exact_defs = [{
            "sample_id": "T1",
            "target": "http://example.invalid/asset.gif",
            "stratum": "S1_test",
            "occurrences": [{"archive": "archive-a"}],
        }]
        with tempfile.TemporaryDirectory() as directory:
            verified, _files = _write_verified_fixture(
                directory, captures, exact_defs)
            result = phase2.run_candidate_study(verified)
            m1 = [o for o in result["outcomes"]
                  if o.method == "M1-exact-url"][0]
            self.assertEqual(m1.classification, "confirmed-url-capture")
            self.assertEqual(m1.temporal, "undated-unknown")
        meta_defs = [{
            "sample_id": "T1",
            "target": "http://example.invalid/meta",
            "stratum": "S1_test",
            "occurrences": [{"archive": "archive-a"}],
        }]
        with tempfile.TemporaryDirectory() as directory:
            verified, _files = _write_verified_fixture(
                directory, captures, meta_defs)
            meta_aliases = phase2.normalise_aliases([{
                "from_url": "http://example.invalid/meta",
                "to_url": "http://example.invalid/dest.gif",
                "evidence_kind": "meta-refresh",
                "evidence_locator": "evidence:meta",
            }])
            meta_result = phase2.run_candidate_study(
                verified, aliases=meta_aliases)
            meta_m2 = [o for o in meta_result["outcomes"]
                       if o.method == "M2-dated-alias"][0]
            self.assertEqual(meta_m2.classification, "unresolved")
            self.assertTrue(meta_m2.observation_only)
        dated_defs = [{
            "sample_id": "T1",
            "target": "http://example.invalid/old",
            "stratum": "S1_test",
            "occurrences": [{"archive": "archive-a"}],
        }]
        with tempfile.TemporaryDirectory() as directory:
            verified, _files = _write_verified_fixture(
                directory, captures, dated_defs)
            dated_aliases = phase2.normalise_aliases([{
                "from_url": "http://example.invalid/old",
                "to_url": "http://example.invalid/dest.gif",
                "evidence_kind": "dated-link",
                "evidence_locator": "evidence:dated",
                "observed_date": "2001-05-01",
                "page_date": "2001-05-01",
                "identity_established": True,
                "identity_evidence_locator": "evidence:identity",
            }])
            dated_result = phase2.run_candidate_study(
                verified, aliases=dated_aliases,
                captured_at_by_locator={"archive-a:1": "2001-05-02"})
            dated_m2 = [o for o in dated_result["outcomes"]
                        if o.method == "M2-dated-alias"][0]
            self.assertEqual(dated_m2.classification, "confirmed-dated-alias")
            self.assertEqual(dated_m2.temporal, "dated-compatible")
        payload_defs = [{
            "sample_id": "T1",
            "target": "http://example.invalid/needed.gif",
            "stratum": "S1_test",
            "occurrences": [{"archive": "archive-a"}],
        }]
        with tempfile.TemporaryDirectory() as directory:
            verified, _files = _write_verified_fixture(
                directory, captures, payload_defs)
            good_hint = trial.SyntheticPayloadHint(
                _digest("payload"), "synthetic:independent:test", True)
            payload_result = phase2.run_candidate_study(
                verified, payload_hints={"T1": good_hint})
            m3 = [o for o in payload_result["outcomes"]
                  if o.method == "M3-payload"][0]
            self.assertEqual(
                m3.classification, "inferred-payload-substitution")
            realish_hint = trial.SyntheticPayloadHint(
                _digest("payload"), "archive:evidence:1", True)
            realish_result = phase2.run_candidate_study(
                verified, payload_hints={"T1": realish_hint})
            realish_m3 = [o for o in realish_result["outcomes"]
                          if o.method == "M3-payload"][0]
            self.assertEqual(realish_m3.classification, "unresolved")
            contextual_defs = [{
                "sample_id": "T1",
                "target": "http://example.invalid/img.gif",
                "stratum": "S1_test",
                "occurrences": [{"archive": "archive-a"}],
            }]
        with tempfile.TemporaryDirectory() as directory:
            verified, _files = _write_verified_fixture(
                directory, captures, contextual_defs)
            contextual_result = phase2.run_candidate_study(verified)
            m4 = [o for o in contextual_result["outcomes"]
                  if o.method == "M4-contextual"][0]
            self.assertEqual(
                m4.classification, "inferred-contextual-substitution")
        isolated_defs = [{
            "sample_id": "T1",
            "target": "http://example.invalid/asset.gif",
            "stratum": "S1_test",
            "occurrences": [{"archive": "archive-a"}],
        }]
        with tempfile.TemporaryDirectory() as directory:
            verified, _files = _write_verified_fixture(
                directory, captures, isolated_defs)
            isolated_result = phase2.run_candidate_study(
                verified, withheld_captures=(captures[0],))
            isolated_m1 = [
                o for o in isolated_result["outcomes"]
                if o.method == "M1-exact-url"][0]
            self.assertEqual(isolated_m1.classification, "unresolved")
            self.assertEqual(isolated_result["ledger"], [])

    def test_global_truncation_determinism_and_candidate_budget(self):
        strata = [f"S{index}_synthetic" for index in range(1, 9)]
        captures = []
        target_defs = []
        hints = {}
        for index in range(200):
            target_url = f"http://example.invalid/g{index}/needed.gif"
            target_defs.append({
                "sample_id": f"T{index + 1}",
                "target": target_url,
                "stratum": strata[index // 25],
                "occurrences": [{"archive": f"arc{index}"}],
            })
            captures.append(_capture(
                target_url, f"exact-{index}",
                locator=f"arc{index}:0", archive=f"arc{index}"))
            for offset in range(5):
                captures.append(_capture(
                    f"http://example.invalid/g{index}/d{offset}/NEEDED.GIF",
                    f"hint-{index}", locator=f"arc{index}:{offset + 1}",
                    archive=f"arc{index}"))
            hints[f"T{index + 1}"] = trial.SyntheticPayloadHint(
                _digest(f"hint-{index}"),
                f"synthetic:independent:{index}", True)
        with tempfile.TemporaryDirectory() as directory:
            verified, _files = _write_verified_fixture(
                directory, captures, target_defs)
            first = phase2.run_candidate_study(
                verified, payload_hints=hints)
            second = phase2.run_candidate_study(
                verified, payload_hints=hints)
            self.assertEqual(first["result"], "TRUNCATED")
            self.assertTrue(first["global_truncated"])
            self.assertIsNotNone(first["cutoff_marker"])
            self.assertEqual(len(first["ledger"]), 2000)
            self.assertEqual(first["outcomes"], second["outcomes"])
            self.assertEqual(first["ledger"], second["ledger"])
            for outcome in first["outcomes"]:
                if outcome.not_evaluated:
                    self.assertNotIn(
                        outcome.classification,
                        trial.CONFIRMED_CLASSES + trial.INFERRED_CLASSES)
            guard = FailingPhaseGuard("target-0:M1-exact-url")
            failed = phase2.run_candidate_study(
                verified, payload_hints=hints, guard=guard)
            self.assertEqual(failed["result"], "BUDGET_EXCEEDED")
            self.assertIn("partial_ledger_sha256", failed["budget_receipt"])
            stage_outcomes = Path(directory) / "stage-outcomes.json"
            stage_ledger = Path(directory) / "stage-ledger.json"
            stage_receipt = Path(directory) / "stage-receipt.json"
            stage_failure = Path(directory) / "stage-failure.json"
            stage_result = phase2.run_candidate_stage(
                registration_path=_files["registration"],
                sample_path=_files["sample"],
                manifest_path=_files["manifest"],
                summary_path=_files["summary"],
                baseline_dir=_files["baseline_dir"],
                expected_sample_sha256=_files["sample_sha256"],
                expected_registration_sha256=_files["registration_sha256"],
                expected_target_labels_sha256="1" * 64,
                payload_hints=hints,
                candidate_outcomes_path=stage_outcomes,
                candidate_ledger_path=stage_ledger,
                stage_receipt_path=stage_receipt,
                receipt_path=stage_failure)
            self.assertEqual(stage_result["result"], "TRUNCATED")
            self.assertFalse(stage_outcomes.exists())
            self.assertFalse(stage_ledger.exists())
            self.assertFalse(stage_receipt.exists())
            self.assertTrue(stage_failure.exists())

    def test_blinded_adjudication_opaque_ids_shuffle_and_private_mapping(self):
        ledger = [
            _ledger_row(0, "M1-exact-url", "confirmed-url-capture",
                        "http://example.invalid/a"),
            _ledger_row(0, "M2-dated-alias", "confirmed-dated-alias",
                        "http://example.invalid/b"),
            _ledger_row(1, "M3-payload", "inferred-payload-substitution",
                        "http://example.invalid/c"),
            _ledger_row(1, "M4-contextual", "inferred-contextual-substitution",
                        "http://example.invalid/d"),
        ]
        key = "phase2-review-test-key-0001"
        blinded = phase2.blinded_adjudication_rows(ledger, key)
        self.assertEqual(len(blinded.rows), 4)
        self.assertEqual(
            {row["blinded_id"] for row in blinded.rows},
            set(blinded.private_mapping))
        for row in blinded.rows:
            self.assertEqual(
                set(row),
                {"blinded_id", "target_ordinal", "candidate_url",
                 "payload_sha256", "source_locators"})
            self.assertEqual(len(row["blinded_id"]), 64)
            self.assertRegex(row["blinded_id"], r"^[0-9a-f]{64}$")
        indexed_urls = [row["candidate_url"] for row in ledger]
        blinded_urls = [row["candidate_url"] for row in blinded.rows]
        self.assertNotEqual(blinded_urls, indexed_urls)
        self.assertEqual(
            sorted(blinded.private_mapping[
                row["blinded_id"]]["ledger_index"] for row in blinded.rows),
            list(range(4)))
        for opaque, info in blinded.private_mapping.items():
            index = info["ledger_index"]
            self.assertEqual(
                info["row_sha256"], phase2.canonical_sha256(ledger[index]))
        # Deterministic for the same private key, different for another key.
        again = phase2.blinded_adjudication_rows(ledger, key)
        self.assertEqual(blinded.rows, again.rows)
        other = phase2.blinded_adjudication_rows(
            ledger, "different-review-key-0002")
        self.assertNotEqual(
            [row["blinded_id"] for row in blinded.rows],
            [row["blinded_id"] for row in other.rows])
        text = json.dumps(list(blinded.rows))
        for hidden in ("method", "reason", "proposed_class", "temporal",
                       "M1-exact-url", "M2-dated-alias", "M3-payload",
                       "M4-contextual", "row_id"):
            self.assertNotIn(hidden, text)

    def test_scorer_blinded_labels_and_separate_metrics(self):
        targets = (
            _target(0, "http://example.invalid/t1", sample_id="T1",
                    stratum="S1_platform", occurrence_ids=(1,), weight=10),
            _target(1, "http://example.invalid/t2", sample_id="T2",
                    stratum="S2_prefix", occurrence_ids=(2,), weight=90),
            _target(2, "http://example.invalid/t3", sample_id="T3",
                    stratum="S7_conflicting_candidates", occurrence_ids=(3,),
                    weight=5),
            _target(3, "http://example.invalid/t4", sample_id="T4",
                    stratum="S8_unsupported_malformed_negative_controls",
                    occurrence_ids=(4,), weight=5),
        )
        outcomes = _outcomes_for(targets, {
            (0, "M1-exact-url"): {
                "classification": "confirmed-url-capture",
                "temporal": "undated-unknown"},
            (1, "M2-dated-alias"): {
                "classification": "confirmed-dated-alias",
                "temporal": "dated-compatible"},
            (2, "M1-exact-url"): {
                "classification": "ambiguous", "conflict": True},
        })
        ledger = [
            _ledger_row(0, "M1-exact-url", "confirmed-url-capture"),
            _ledger_row(1, "M2-dated-alias", "confirmed-dated-alias"),
            _ledger_row(1, "M3-payload", "inferred-payload-substitution"),
        ]
        target_labels = {
            "T1": "exact-url-evidence",
            "T2": "dated-alias-evidence",
            "T3": "ambiguous/conflicting",
            "T4": "no-evidence",
        }
        blinding = phase2.blinded_adjudication_rows(
            ledger, "scorer-private-key-0001")
        index_to_id = {
            info["ledger_index"]: opaque
            for opaque, info in blinding.private_mapping.items()}
        candidate_labels = {
            index_to_id[0]: "supported",
            index_to_id[1]: "contradicted",
            index_to_id[2]: "supported",
        }
        pages = {10: (1, 2, 99), 11: (3, 4)}
        aggregate = phase2.score_phase2_study(
            targets, outcomes, ledger, target_labels, candidate_labels,
            blinding=blinding, page_occurrences=pages,
            m0_context_counts=(1, 2, 1, 1),
            frozen_target_labels_sha256=phase2.canonical_sha256(target_labels),
            frozen_candidate_labels_sha256=phase2.canonical_sha256(candidate_labels),
        )
        self.assertEqual(aggregate["sample"]["targets"], 4)
        self.assertEqual(aggregate["sample"]["occurrences"], 110)
        self.assertEqual(aggregate["sample"]["largest_target_occurrences"], 90)
        self.assertAlmostEqual(
            aggregate["sample"]["largest_target_occurrence_share"], 90 / 110)
        self.assertEqual(
            aggregate["target_level"]["by_method"]["M1-exact-url"]
            ["confirmed_url_availability"], 1)
        self.assertEqual(
            aggregate["target_level"]["by_method"]["M2-dated-alias"]
            ["confirmed_temporally_compatible"], 1)
        self.assertEqual(
            aggregate["occurrence_weighted"]["by_method"]["M1-exact-url"]
            ["confirmed_url_availability"], 10)
        self.assertEqual(
            aggregate["occurrence_weighted"]["by_method"]["M2-dated-alias"]
            ["confirmed_temporally_compatible"], 90)
        self.assertEqual(
            aggregate["occurrence_weighted"]["by_method"]["M2-dated-alias"]
            ["excluding_largest_target"]["confirmed_temporally_compatible"], 0)
        self.assertEqual(
            aggregate["m0_target_union"]["multi_context_targets"], 1)
        self.assertEqual(
            aggregate["m0_target_union"]["total_occurrence_contexts"], 5)
        m1 = aggregate["candidate_metrics"]["M1-exact-url"]
        self.assertEqual((m1["confirmed_tp"], m1["confirmed_fp"]), (1, 0))
        self.assertEqual(m1["confirmed_precision"], 1.0)
        m2 = aggregate["candidate_metrics"]["M2-dated-alias"]
        self.assertEqual((m2["confirmed_tp"], m2["confirmed_fp"]), (0, 1))
        self.assertEqual(m2["confirmed_precision"], 0.0)
        m3 = aggregate["candidate_metrics"]["M3-payload"]
        self.assertEqual((m3["inferred_tp"], m3["inferred_fp"]), (1, 0))
        self.assertEqual(m3["inferred_support_precision"], 1.0)
        self.assertEqual(
            aggregate["negative_controls"]["by_method"]["M1-exact-url"]
            ["negative_controls"], 2)
        self.assertEqual(
            aggregate["negative_controls"]["by_method"]["M1-exact-url"]
            ["false_positive_controls"], 0)
        page_m1 = aggregate["page_impact"]["M1-exact-url"]
        self.assertEqual(page_m1["original_missing_references"], 5)
        self.assertEqual(page_m1["sampled_missing_references"], 4)
        self.assertEqual(page_m1["unsampled_missing_references"], 1)
        self.assertEqual(page_m1["confirmed_url_availability_references"], 1)
        self.assertAlmostEqual(page_m1["confirmed_url_availability_fraction"], 0.2)
        self.assertFalse(page_m1["visual_fidelity_claimed"])
        self.assertNotIn("private_page_reports", aggregate)
        self.assertNotIn("blinded_id", json.dumps(aggregate))
        private_scored = phase2.score_phase2_study(
            targets, outcomes, ledger, target_labels, candidate_labels,
            blinding=blinding, page_occurrences=pages,
            include_private_page_reports=True)
        self.assertIn("private_page_reports", private_scored)
        text = json.dumps(aggregate)
        for secret in ["http://example.invalid", "archive-", "T1", "T2", "T3",
                       "T4", _digest("payload"), "blinded_id"]:
            self.assertNotIn(secret, text)
        # Old sequential row IDs must not be accepted as blinded labels.
        with self.assertRaises(ValueError):
            phase2.score_phase2_study(
                targets, outcomes, ledger, target_labels, {"0": "supported"},
                blinding=blinding)
        # Wrong blinding mapping/digest must fail.
        with self.assertRaises(ValueError):
            phase2.score_phase2_study(
                targets, outcomes, ledger, target_labels, candidate_labels,
                blinding=phase2.blinded_adjudication_rows(
                    ledger, "another-private-key-0002"),
                frozen_candidate_labels_sha256=phase2.canonical_sha256(
                    candidate_labels))
        with self.assertRaises(ValueError):
            phase2.score_phase2_study(
                targets, outcomes, ledger, target_labels, candidate_labels,
                blinding=blinding,
                frozen_target_labels_sha256="0" * 64)
        with self.assertRaises(ValueError):
            incomplete = dict(target_labels)
            incomplete.pop("T4")
            phase2.score_phase2_study(
                targets, outcomes, ledger, incomplete, candidate_labels,
                blinding=blinding)

    def test_negative_controls_follow_independent_truth_not_strata(self):
        targets = (
            _target(0, "http://example.invalid/s7-positive", sample_id="T1",
                    stratum="S7_conflicting_candidates"),
            _target(1, "http://example.invalid/s7-conflict", sample_id="T2",
                    stratum="S7_conflicting_candidates"),
            _target(2, "http://example.invalid/s8-negative", sample_id="T3",
                    stratum="S8_unsupported_malformed_negative_controls"),
            _target(3, "http://example.invalid/s8-unknown", sample_id="T4",
                    stratum="S8_unsupported_malformed_negative_controls"),
        )
        outcomes = _outcomes_for(targets, {
            (0, "M1-exact-url"): {
                "classification": "confirmed-url-capture"},
            (1, "M1-exact-url"): {
                "classification": "ambiguous", "conflict": True},
            (2, "M1-exact-url"): {
                "classification": "inferred-payload-substitution"},
            (3, "M1-exact-url"): {
                "classification": "confirmed-url-capture"},
        })
        target_labels = {
            "T1": "exact-url-evidence",
            "T2": "ambiguous/conflicting",
            "T3": "no-evidence",
            "T4": "unknown",
        }
        blinding = phase2.blinded_adjudication_rows([], "negative-key-00001")
        aggregate = phase2.score_phase2_study(
            targets, outcomes, [], target_labels, {},
            blinding=blinding)
        m1 = aggregate["negative_controls"]["by_method"]["M1-exact-url"]
        self.assertEqual(m1["negative_controls"], 2)
        self.assertEqual(m1["false_confirmed_controls"], 0)
        self.assertEqual(m1["false_inferred_controls"], 1)
        self.assertEqual(m1["false_positive_controls"], 1)
        self.assertEqual(m1["by_truth_label"]["no-evidence"]
                         ["false_inferred_controls"], 1)
        self.assertEqual(
            aggregate["negative_controls"]["truth_categories"],
            {"confirmed_absence_of_evidence": "no-evidence",
             "ambiguity": "ambiguous/conflicting"})
        self.assertEqual(
            aggregate["negative_controls"]["by_method"]["M1-exact-url"]
            ["by_truth_label"]["ambiguous/conflicting"]
            ["negative_controls"], 1)
        self.assertEqual(
            aggregate["negative_controls"]["by_method"]["M1-exact-url"]
            ["by_truth_label"]["no-evidence"]["negative_controls"], 1)
        # S7 exact evidence confirmation is NOT an automatic false positive.
        s7_slice = aggregate["stratum_slices"]["S7_conflicting_candidates"]
        self.assertEqual(s7_slice["truth_label_counts"],
                         {"ambiguous/conflicting": 1, "exact-url-evidence": 1})
        s8_slice = aggregate["stratum_slices"][
            "S8_unsupported_malformed_negative_controls"]
        self.assertEqual(s8_slice["methods"]["M1-exact-url"]["classes"]
                         ["confirmed-url-capture"], 1)
        # Explicit tier violation remains detected independently.
        bad_targets = (_target(
            0, "http://example.invalid/bad", sample_id="T1",
            stratum="S8_unsupported_malformed_negative_controls"),)
        bad_outcomes = _outcomes_for(bad_targets, {
            (0, "M1-exact-url"): {
                "classification": "confirmed-url-capture"}})
        bad_labels = {"T1": "payload-only-different-url"}
        bad_blinding = phase2.blinded_adjudication_rows(
            [], "negative-key-00002")
        bad = phase2.score_phase2_study(
            bad_targets, bad_outcomes, [], bad_labels, {},
            blinding=bad_blinding)
        self.assertEqual(bad["policy_tier_violation_total"], 1)
        self.assertEqual(bad["result"], "VIOLATION")

    def test_synthetic_combined_pipeline_resource_enforcement_phases(self):
        captures = [
            _capture("http://example.invalid/exact.gif", "exact",
                     locator="archive-a:0"),
        ]
        target_defs = [
            {"sample_id": "T1",
             "target": "http://example.invalid/exact.gif",
             "stratum": "S1_test",
             "occurrences": [{"archive": "archive-a"}]},
            {"sample_id": "T2",
             "target": "http://example.invalid/missing.gif",
             "stratum": "S2_test",
             "occurrences": [{"archive": "archive-a"}]},
        ]
        with tempfile.TemporaryDirectory() as directory:
            _verified, files = _write_verified_fixture(
                directory, captures, target_defs)
            target_labels = {
                "T1": "exact-url-evidence",
                "T2": "no-evidence",
            }
            target_digest = phase2.canonical_sha256(target_labels)
            key = "pipeline-private-key-0001"
            common = {
                "registration_path": files["registration"],
                "sample_path": files["sample"],
                "manifest_path": files["manifest"],
                "summary_path": files["summary"],
                "baseline_dir": files["baseline_dir"],
                "expected_sample_sha256": files["sample_sha256"],
                "expected_registration_sha256": files["registration_sha256"],
                "target_labels": target_labels,
                "expected_target_labels_sha256": target_digest,
                "blinding_key": key,
                "adjudication_provider": lambda rows: {
                    row["blinded_id"]: "supported" for row in rows},
            }
            ledger = Path(directory) / "ledger.json"
            receipt = Path(directory) / "receipt.json"
            result = phase2.run_synthetic_combined_pipeline(
                ledger_path=ledger, receipt_path=receipt, **common)
            self.assertEqual(result["result"], "PASS")
            self.assertTrue(ledger.is_file())
            self.assertEqual(ledger.stat().st_mode & 0o777, 0o600)
            self.assertFalse(receipt.exists())
            self.assertEqual(result["aggregate"]["result"], "PASS")
            self.assertNotIn("private_page_reports", result["aggregate"])
            # Injected budget failures are enforced at every requested phase.
            for phase, ledger_expected in (
                    ("input-loading-sample", False),
                    ("index-construction", False),
                    ("target-0:M0-baseline", False),
                    ("ledger-serialization", False),
                    ("scoring", True)):
                case_dir = Path(directory) / phase
                case_dir.mkdir()
                case_ledger = case_dir / "ledger.json"
                case_receipt = case_dir / "receipt.json"
                guard = FailingPhaseGuard(phase)
                failed = phase2.run_synthetic_combined_pipeline(
                    ledger_path=case_ledger, receipt_path=case_receipt,
                    guard=guard, **common)
                self.assertEqual(failed["result"], "BUDGET_EXCEEDED", phase)
                self.assertEqual(
                    failed["budget_receipt"]["phase"], phase)
                self.assertTrue(case_receipt.is_file(), phase)
                self.assertEqual(case_receipt.stat().st_mode & 0o777, 0o600)
                self.assertEqual(case_ledger.exists(), ledger_expected, phase)
                self.assertIn(phase, guard.seen)

    def test_authenticated_bytes_cannot_change_between_hash_and_parse(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.json"
            path.write_text('{"value": 1}', encoding="utf-8")
            expected = sha256(path.read_bytes()).hexdigest()
            guard = trial.ResourceGuard(
                phase2.phase2_budget(), clock=lambda: 0.0, rss_kib=lambda: 1)
            original = phase2._read_bytes_guarded

            def mutate_after_read(target, guard_arg, phase):
                data, digest = original(target, guard_arg, phase)
                Path(target).write_text('{"value": 999}', encoding="utf-8")
                return data, digest

            with mock.patch.object(
                    phase2, "_read_bytes_guarded", side_effect=mutate_after_read):
                parsed = phase2._read_authenticated_json(
                    path, expected, guard, "test")
            self.assertEqual(parsed, {"value": 1})
            self.assertEqual(
                json.loads(path.read_text(encoding="utf-8")), {"value": 999})
            # Digest mismatch is rejected before JSON parsing.
            bad = Path(directory) / "bad.json"
            bad.write_bytes(b"not-json")
            with self.assertRaises(ValueError):
                phase2._read_authenticated_json(
                    bad, "0" * 64, guard, "test")
            # The same single-read guarantee applies to frozen-input verification.
        with tempfile.TemporaryDirectory() as directory:
            _verified, files = _write_verified_fixture(
                directory, [], [{
                    "sample_id": "T1",
                    "target": "http://example.invalid/only.gif",
                    "stratum": "S1_test",
                    "occurrences": [{"archive": "archive-a"}],
                }])
            original_read = phase2._read_bytes_guarded

            def mutate_sample_after_read(target, guard_arg, phase):
                data, digest = original_read(target, guard_arg, phase)
                if Path(target) == files["sample"]:
                    files["sample"].write_text("{}", encoding="utf-8")
                return data, digest

            with mock.patch.object(
                    phase2, "_read_bytes_guarded",
                    side_effect=mutate_sample_after_read):
                reloaded = phase2.verify_frozen_phase0_inputs(
                    registration_path=files["registration"],
                    sample_path=files["sample"],
                    manifest_path=files["manifest"],
                    summary_path=files["summary"],
                    baseline_dir=files["baseline_dir"],
                    expected_sample_sha256=files["sample_sha256"],
                    expected_registration_sha256=files["registration_sha256"])
            self.assertEqual(reloaded.sample_summary["selected_targets"], 1)

    def test_staged_candidate_adjudication_scoring_protocol(self):
        captures = [
            _capture("http://example.invalid/exact.gif", "exact",
                     locator="archive-a:0"),
        ]
        target_defs = [
            {"sample_id": "T1",
             "target": "http://example.invalid/exact.gif",
             "stratum": "S1_test",
             "occurrences": [{"archive": "archive-a"}]},
            {"sample_id": "T2",
             "target": "http://example.invalid/missing.gif",
             "stratum": "S2_test",
             "occurrences": [{"archive": "archive-a"}]},
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _verified, files = _write_verified_fixture(
                root, captures, target_defs)
            target_labels = {
                "T1": "exact-url-evidence",
                "T2": "no-evidence",
            }
            truth = phase2.freeze_target_truth(
                target_labels, root / "target-labels.json")
            self.assertEqual(
                truth["sha256"], phase2.canonical_sha256(target_labels))
            # Candidate stage accepts only the frozen truth digest, never labels.
            params = inspect.signature(phase2.run_candidate_stage).parameters
            self.assertIn("expected_target_labels_sha256", params)
            self.assertNotIn("target_labels", params)
            self.assertNotIn("candidate_labels", params)
            self.assertNotIn("blinding_key", params)
            outcomes_path = root / "candidate-outcomes.json"
            ledger_path = root / "candidate-ledger.json"
            stage_receipt_path = root / "candidate-stage-receipt.json"
            stage = phase2.run_candidate_stage(
                registration_path=files["registration"],
                sample_path=files["sample"],
                manifest_path=files["manifest"],
                summary_path=files["summary"],
                baseline_dir=files["baseline_dir"],
                expected_sample_sha256=files["sample_sha256"],
                expected_registration_sha256=files["registration_sha256"],
                expected_target_labels_sha256=truth["sha256"],
                candidate_outcomes_path=outcomes_path,
                candidate_ledger_path=ledger_path,
                stage_receipt_path=stage_receipt_path,
            )
            self.assertEqual(stage["result"], "PASS")
            self.assertIn("final_process_compute_seconds", stage)
            self.assertGreaterEqual(
                stage["final_process_compute_seconds"],
                stage["compute_seconds"])
            self.assertTrue(
                json.loads(stage_receipt_path.read_text(encoding="utf-8"))[
                    "artifact_serialization_included"])
            for path in (outcomes_path, ledger_path, stage_receipt_path):
                self.assertTrue(path.is_file())
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            receipt_text = stage_receipt_path.read_text(encoding="utf-8")
            for absent in ("exact-url-evidence", "no-evidence"):
                self.assertNotIn(absent, receipt_text)
            # Freeze blinded packet/mapping after candidate results are frozen.
            packet_path = root / "blinded-packet.json"
            mapping_path = root / "private-mapping.json"
            freeze_receipt_path = root / "candidate-freeze.json"
            key = "staged-private-blinding-key-0001"
            freeze = phase2.freeze_blinded_packet(
                candidate_stage_receipt_path=stage_receipt_path,
                expected_candidate_stage_receipt_sha256=stage["stage_receipt_sha256"],
                candidate_outcomes_path=outcomes_path,
                expected_candidate_outcomes_sha256=stage["candidate_outcomes_sha256"],
                candidate_ledger_path=ledger_path,
                expected_candidate_ledger_sha256=stage["candidate_ledger_sha256"],
                target_labels_sha256=truth["sha256"],
                blinded_packet_path=packet_path,
                private_mapping_path=mapping_path,
                freeze_receipt_path=freeze_receipt_path,
                blinding_key=key,
            )
            self.assertEqual(freeze["result"], "PASS")
            # Stage B sees only the authenticated blinded packet.
            packet = phase2.load_blinded_packet(
                packet_path, freeze["blinded_packet_sha256"])
            self.assertGreaterEqual(len(packet), 1)
            for row in packet:
                self.assertNotIn("method", row)
                self.assertNotIn("row_id", row)
            candidate_labels = {
                row["blinded_id"]: "supported" for row in packet}
            candidate_labels_path = root / "candidate-labels.json"
            with self.assertRaises(ValueError):
                phase2.freeze_candidate_adjudication(
                    blinded_packet_path=packet_path,
                    expected_blinded_packet_sha256=freeze["blinded_packet_sha256"],
                    candidate_labels={},
                    output_path=root / "incomplete-labels.json")
            frozen_labels = phase2.freeze_candidate_adjudication(
                blinded_packet_path=packet_path,
                expected_blinded_packet_sha256=freeze["blinded_packet_sha256"],
                candidate_labels=candidate_labels,
                output_path=candidate_labels_path)
            self.assertEqual(
                frozen_labels["sha256"],
                phase2.canonical_sha256(candidate_labels))
            # Stage C requires externally pinned frozen digests for all inputs.
            scoring_params = inspect.signature(
                phase2.run_scoring_stage).parameters
            for required_pin in (
                    "expected_target_labels_sha256",
                    "expected_candidate_labels_sha256",
                    "expected_candidate_outcomes_sha256",
                    "expected_candidate_ledger_sha256",
                    "expected_private_mapping_sha256"):
                self.assertIs(
                    scoring_params[required_pin].default, inspect.Parameter.empty)
            aggregate_path = root / "aggregate.json"
            common = {
                "registration_path": files["registration"],
                "sample_path": files["sample"],
                "manifest_path": files["manifest"],
                "summary_path": files["summary"],
                "baseline_dir": files["baseline_dir"],
                "expected_sample_sha256": files["sample_sha256"],
                "expected_registration_sha256": files["registration_sha256"],
                "candidate_stage_receipt_path": stage_receipt_path,
                "expected_candidate_stage_receipt_sha256":
                    stage["stage_receipt_sha256"],
                "candidate_outcomes_path": outcomes_path,
                "expected_candidate_outcomes_sha256":
                    stage["candidate_outcomes_sha256"],
                "candidate_ledger_path": ledger_path,
                "expected_candidate_ledger_sha256":
                    stage["candidate_ledger_sha256"],
                "blinded_packet_path": packet_path,
                "expected_blinded_packet_sha256":
                    freeze["blinded_packet_sha256"],
                "private_mapping_path": mapping_path,
                "expected_private_mapping_sha256":
                    freeze["private_mapping_sha256"],
                "target_labels_path": root / "target-labels.json",
                "expected_target_labels_sha256": truth["sha256"],
                "candidate_labels_path": candidate_labels_path,
                "expected_candidate_labels_sha256": frozen_labels["sha256"],
                "aggregate_output_path": aggregate_path,
            }
            # Incomplete candidate labels fail even when externally re-pinned.
            incomplete_path = root / "incomplete-candidate-labels-stage-c.json"
            incomplete_labels = dict(candidate_labels)
            incomplete_labels.pop(next(iter(incomplete_labels)))
            incomplete_path.write_bytes(
                phase2.canonical_json_bytes(incomplete_labels))
            incomplete_path.chmod(0o600)
            incomplete_pin = sha256(incomplete_path.read_bytes()).hexdigest()
            incomplete_stage_c = dict(common)
            incomplete_stage_c.update({
                "candidate_labels_path": incomplete_path,
                "expected_candidate_labels_sha256": incomplete_pin,
                "aggregate_output_path": None,
            })
            with self.assertRaises(ValueError):
                phase2.run_scoring_stage(**incomplete_stage_c)
            scored = phase2.run_scoring_stage(**common)
            self.assertEqual(scored["result"], "PASS")
            self.assertTrue(scored["scoring"]["adjudication_time_excluded"])
            self.assertTrue(aggregate_path.is_file())
            self.assertEqual(
                scored["aggregate_sha256"],
                sha256(aggregate_path.read_bytes()).hexdigest())
            text = json.dumps(scored["aggregate"])
            for secret in ("http://example.invalid", "T1", "T2",
                           packet[0]["blinded_id"]):
                self.assertNotIn(secret, text)
            # Wrong external digest, tampered mapping and truncated receipt fail.
            wrong_pins = dict(common)
            wrong_pins["expected_candidate_outcomes_sha256"] = "0" * 64
            wrong_pins["aggregate_output_path"] = root / "wrong.json"
            with self.assertRaises(ValueError):
                phase2.run_scoring_stage(**wrong_pins)
            mapping_doc = json.loads(
                mapping_path.read_text(encoding="utf-8"))
            mapping_doc["ledger_sha256"] = "0" * 64
            tampered_mapping = root / "tampered-mapping.json"
            tampered_info = phase2.write_private_artifact(
                tampered_mapping, mapping_doc)
            tampered = dict(common)
            tampered["private_mapping_path"] = tampered_mapping
            tampered["expected_private_mapping_sha256"] = tampered_info["sha256"]
            tampered["aggregate_output_path"] = None
            with self.assertRaises(ValueError):
                phase2.run_scoring_stage(**tampered)
            truncated_receipt = root / "truncated-receipt.json"
            receipt_doc = json.loads(
                stage_receipt_path.read_text(encoding="utf-8"))
            receipt_doc["result"] = "TRUNCATED"
            truncated_info = phase2.write_private_artifact(
                truncated_receipt, receipt_doc)
            truncated = dict(common)
            truncated["candidate_stage_receipt_path"] = truncated_receipt
            truncated["expected_candidate_stage_receipt_sha256"] =                 truncated_info["sha256"]
            truncated["aggregate_output_path"] = None
            with self.assertRaises(ValueError):
                phase2.run_scoring_stage(**truncated)
            exhausted_receipt = root / "exhausted-receipt.json"
            exhausted_doc = json.loads(
                stage_receipt_path.read_text(encoding="utf-8"))
            exhausted_doc["compute_seconds"] = phase2.PHASE2_WALL_SECONDS
            exhausted_info = phase2.write_private_artifact(
                exhausted_receipt, exhausted_doc)
            exhausted = dict(common)
            exhausted["candidate_stage_receipt_path"] = exhausted_receipt
            exhausted["expected_candidate_stage_receipt_sha256"] = \
                exhausted_info["sha256"]
            exhausted["aggregate_output_path"] = None
            with self.assertRaises(ValueError):
                phase2.run_scoring_stage(**exhausted)
            # Stage A rejects failure during artifact serialization with no
            # accepted final receipt (partial artifacts cannot be promoted).
            artifact_root = root / "artifact-budget-failure"
            artifact_root.mkdir()
            artifact_stage = artifact_root / "stage-receipt.json"
            artifact_outcomes = artifact_root / "outcomes.json"
            artifact_ledger = artifact_root / "ledger.json"
            artifact_receipt = artifact_root / "failure.json"
            artifact_failed = phase2.run_candidate_stage(
                registration_path=files["registration"],
                sample_path=files["sample"],
                manifest_path=files["manifest"],
                summary_path=files["summary"],
                baseline_dir=files["baseline_dir"],
                expected_sample_sha256=files["sample_sha256"],
                expected_registration_sha256=files["registration_sha256"],
                expected_target_labels_sha256=truth["sha256"],
                candidate_outcomes_path=artifact_outcomes,
                candidate_ledger_path=artifact_ledger,
                stage_receipt_path=artifact_stage,
                receipt_path=artifact_receipt,
                guard=FailingPhaseGuard("candidate-artifact-freeze"))
            self.assertEqual(artifact_failed["result"], "BUDGET_EXCEEDED")
            self.assertEqual(
                artifact_failed["budget_receipt"]["phase"],
                "candidate-artifact-freeze")
            self.assertFalse(artifact_stage.exists())
            self.assertFalse(artifact_outcomes.exists())
            self.assertFalse(artifact_ledger.exists())
            self.assertTrue(artifact_receipt.is_file())
            # Scoring-stage budget failure writes a private receipt and stops.
            budget_receipt = root / "scoring-budget.json"
            fail_guard = FailingPhaseGuard("scoring")
            failed = phase2.run_scoring_stage(
                **dict(common, aggregate_output_path=None),
                guard=fail_guard, receipt_path=budget_receipt)
            self.assertEqual(failed["result"], "BUDGET_EXCEEDED")
            self.assertEqual(
                failed["budget_receipt"]["phase"], "scoring")
            self.assertTrue(budget_receipt.is_file())
            self.assertEqual(budget_receipt.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
