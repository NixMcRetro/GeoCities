"""Regression and adversarial tests for the W4 synthetic demonstration."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest

from geocities_rebuild import w4_demo
from geocities_rebuild import w4_fixtures
from geocities_rebuild import w4_producer
from geocities_rebuild import w4_review
from geocities_rebuild import w4_scorer
from geocities_rebuild.w4_netguard import NetworkGuard


ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_PATH = ROOT / "fixtures" / "w4" / "protocol.json"
FIXTURES_DIR = ROOT / "fixtures" / "w4"


class W4ProtocolAndFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol, cls.protocol_raw, cls.protocol_file_sha = (
            w4_fixtures.load_protocol(PROTOCOL_PATH))
        cls.packets, cls.manifest, cls.manifest_sha = (
            w4_fixtures.load_public_fixtures(FIXTURES_DIR, cls.protocol))

    def test_protocol_frozen_identity_thresholds_and_no_floats(self):
        protocol = self.protocol
        self.assertEqual(
            protocol["protocol_id"],
            "geocities.w4.dependency-free-synthetic-demonstration")
        self.assertEqual(protocol["protocol_version"], "1.0")
        self.assertEqual(protocol["status"], "frozen-before-evaluation")
        self.assertTrue(protocol["synthetic_only"])
        self.assertEqual(protocol["splits"]["dev"]["case_count"], 60)
        self.assertEqual(protocol["splits"]["eval"]["case_count"], 108)
        self.assertEqual(len(protocol["strata"]), 6)
        self.assertEqual(len(protocol["truth_labels"]), 6)
        self.assertEqual(
            protocol["acceptance_criteria"]["AC1_eval_simulated_touches_max"], 54)
        self.assertEqual(
            protocol["acceptance_criteria"][
                "AC1_total_simulated_touches_with_setup_max"], 65)
        self.assertEqual(
            protocol["acceptance_criteria"]["AC3_useful_coverage_overall_min_percent"],
            85)
        self.assertEqual(
            protocol["acceptance_criteria"][
                "AC3_useful_coverage_per_stratum_min_percent"], 75)
        self.assertEqual(
            protocol["audit_policy"]["percent_per_auto_decision_category"], 20)
        self.assertEqual(protocol["audit_policy"]["minimum_per_category"], 2)
        self.assertEqual(protocol["reviewer_policy"]["actual_human_touches_allowed"], 0)
        self.assertEqual(protocol["reviewer_policy"]["suggestion_exposed_allowed"], 0)
        limits = protocol["resource_limits_n100"]
        self.assertEqual(limits["wall_seconds_max_per_run"], 120)
        self.assertEqual(limits["peak_rss_mib_max_per_run"], 1024)
        self.assertEqual(limits["persistent_artifacts_mib_max_per_run"], 100)
        self.assertEqual(limits["network_requests_max_per_run"], 0)
        # Canonical serialization rejects all floating-point values.
        self.assertIsInstance(w4_fixtures.canonical_bytes(protocol), bytes)
        with self.assertRaises(ValueError):
            w4_fixtures.canonical_bytes({"bad": 0.5})
        with self.assertRaises(ValueError):
            w4_fixtures.strict_json_loads(b'{"a":1,"a":2}')
        with self.assertRaises(ValueError):
            w4_fixtures.strict_json_loads(b'{"bad":1.5}')

    def test_public_fixtures_balanced_and_truth_isolated(self):
        self.assertEqual(len(self.packets["dev"]), 60)
        self.assertEqual(len(self.packets["eval"]), 108)
        generated_truth = w4_fixtures.hidden_truth_from_generation(
            self.protocol, self.manifest)
        for split, per in (("dev", 10), ("eval", 18)):
            counts = {}
            incomplete_counts = {}
            for case_id, row in generated_truth[split].items():
                packet = self.packets[split][case_id]
                counts[row["stratum"]] = counts.get(row["stratum"], 0) + 1
                if not packet["evidence"]["completeness"]["attested"]:
                    incomplete_counts[row["stratum"]] = (
                        incomplete_counts.get(row["stratum"], 0) + 1)
                text = w4_fixtures.canonical_bytes(packet).decode("utf-8")
                for forbidden in self.protocol["truth_labels"]:
                    self.assertNotIn(forbidden, text)
                for stratum in self.protocol["strata"]:
                    self.assertNotIn(stratum, text)
                w4_fixtures.validate_packet(packet, self.protocol)
            self.assertEqual(set(counts), set(self.protocol["strata"]))
            for stratum in self.protocol["strata"]:
                self.assertEqual(counts[stratum], per)
                self.assertEqual(incomplete_counts.get(stratum), 1)
        # Hidden truth files are not committed alongside public packets.
        self.assertFalse((FIXTURES_DIR / "hidden").exists())
        self.assertFalse(any(FIXTURES_DIR.rglob("truth-*.json")))

    def test_synthetic_evidence_covers_boundary_and_adversarial_characteristics(self):
        generated_truth = w4_fixtures.hidden_truth_from_generation(
            self.protocol, self.manifest)
        duplicate_copy_seen = False
        misleading_contextual_seen = False
        temporal_conflict_seen = False
        error_kinds = set()
        incomplete_contextual_seen = False
        duplicate_same_digest_packet = False
        for split in ("dev", "eval"):
            for case_id, packet in self.packets[split].items():
                evidence = packet["evidence"]
                exact = evidence["exact_candidates"]
                if any(item["duplicate_copy"] for item in exact):
                    duplicate_copy_seen = True
                if len(exact) > 1 and len({item["payload_sha256"] for item in exact}) == 1:
                    duplicate_same_digest_packet = True
                if (len(exact) == 1 and evidence["contextual_candidates"]
                        and generated_truth[split][case_id]["stratum"]
                        == "exact_deterministic"):
                    misleading_contextual_seen = True
                if any(claim["conflict"] for claim in evidence["temporal_claims"]):
                    temporal_conflict_seen = True
                if evidence["reference_error"] is not None:
                    error_kinds.add(evidence["reference_error"]["kind"])
                if (not evidence["completeness"]["attested"]
                        and evidence["contextual_candidates"]):
                    incomplete_contextual_seen = True
        self.assertTrue(duplicate_copy_seen)
        self.assertTrue(duplicate_same_digest_packet)
        self.assertTrue(misleading_contextual_seen)
        self.assertTrue(temporal_conflict_seen)
        self.assertEqual(
            error_kinds,
            {"malformed-syntax", "unsupported-scheme", "empty-reference",
             "control-character"})
        self.assertTrue(incomplete_contextual_seen)

    def test_generator_deterministic_and_hidden_truth_validation(self):
        first = w4_fixtures.generate_fixture_set(self.protocol)
        second = w4_fixtures.generate_fixture_set(self.protocol)
        self.assertEqual(
            w4_fixtures.canonical_bytes(first["manifest"]),
            w4_fixtures.canonical_bytes(second["manifest"]))
        self.assertEqual(first["truth"], second["truth"])
        with tempfile.TemporaryDirectory() as temp:
            truth_path = Path(temp) / "truth-eval.json"
            truth = first["truth"]["eval"]
            sha, size = w4_fixtures.write_hidden_truth_split(truth, truth_path)
            self.assertEqual(size, truth_path.stat().st_size)
            self.assertEqual(
                sha,
                self.manifest["splits"]["eval"]["hidden_truth_root_sha256"])
            loaded = w4_fixtures.validate_hidden_truth_file(
                truth_path, sorted(self.packets["eval"]),
                self.manifest["splits"]["eval"], self.protocol)
            self.assertEqual(sorted(loaded), sorted(self.packets["eval"]))
            truth_path.write_bytes(truth_path.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                w4_fixtures.validate_hidden_truth_file(
                    truth_path, sorted(self.packets["eval"]),
                    self.manifest["splits"]["eval"], self.protocol)
        packet = json.loads(w4_fixtures.canonical_bytes(
            self.packets["eval"][sorted(self.packets["eval"])[0]]))
        packet["evidence"]["truth_label"] = "exact-verified"
        with self.assertRaises(ValueError):
            w4_fixtures.validate_packet(packet, self.protocol)

    def test_fixture_file_tamper_and_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            copied = Path(temp) / "fixtures"
            shutil.copytree(FIXTURES_DIR, copied)
            manifest = w4_fixtures.strict_json_loads(
                (copied / "fixtures-manifest.json").read_bytes())
            target = manifest["splits"]["eval"]["files"][0]
            packet_path = copied / target["path"]
            packet_path.write_bytes(packet_path.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                w4_fixtures.load_public_fixtures(copied, self.protocol)
        with tempfile.TemporaryDirectory() as temp:
            copied = Path(temp) / "fixtures"
            shutil.copytree(FIXTURES_DIR, copied)
            manifest = w4_fixtures.strict_json_loads(
                (copied / "fixtures-manifest.json").read_bytes())
            target = manifest["splits"]["eval"]["files"][0]
            packet_path = copied / target["path"]
            real_path = packet_path.with_suffix(".real")
            packet_path.rename(real_path)
            packet_path.symlink_to(real_path)
            with self.assertRaises(ValueError):
                w4_fixtures.load_public_fixtures(copied, self.protocol)


class W4ProducerRuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol, _, _ = w4_fixtures.load_protocol(PROTOCOL_PATH)
        cls.packets, cls.manifest, _ = w4_fixtures.load_public_fixtures(
            FIXTURES_DIR, cls.protocol)
        cls.truth = w4_fixtures.hidden_truth_from_generation(
            cls.protocol, cls.manifest)
        cls.decisions = w4_producer.produce_decisions(
            cls.protocol, cls.packets, "eval")

    def test_rule_priority_boundary_cases(self):
        decision_by_case = {d["case_id"]: d for d in self.decisions}
        expected_outcome = {
            "exact_deterministic": "exact-verified",
            "bounded_no_evidence": "no-evidence-in-packet",
            "conflicting_evidence": "ambiguous/conflicting",
            "contextual_only": "contextual-only",
            "temporal_uncertainty": "unknown/insufficient",
            "malformed_or_unsupported": "unsupported/malformed",
        }
        for case_id, row in self.truth["eval"].items():
            packet = self.packets["eval"][case_id]
            decision = decision_by_case[case_id]
            incomplete = not packet["evidence"]["completeness"]["attested"]
            if packet["evidence"]["reference_error"] is not None:
                outcome = "unsupported/malformed"
                rule = "reference_error_refusal"
            elif incomplete:
                outcome = "escalate-human"
                rule = "incomplete_packet_escalation"
            else:
                outcome = expected_outcome[row["stratum"]]
                if row["stratum"] == "malformed_or_unsupported":
                    rule = "reference_error_refusal"
                else:
                    rule = {
                        "exact_deterministic": "exact_candidate_unique_acceptance",
                        "bounded_no_evidence": "complete_no_evidence_scope_limited",
                        "conflicting_evidence": "exact_candidate_digest_conflict",
                        "contextual_only": "contextual_only_scope_limited",
                        "temporal_uncertainty": "temporal_uncertainty_abstention",
                    }[row["stratum"]]
            self.assertEqual(decision["outcome"], outcome, case_id)
            self.assertEqual(decision["rule_id"], rule, case_id)
            self.assertEqual(
                decision["disposition"],
                self.protocol["outcome_dispositions"][outcome])
            self.assertEqual(decision["packet_sha256"],
                             w4_fixtures.sha256_bytes(
                                 w4_fixtures.canonical_line(packet)))
            self.assertTrue(decision["basis_ids"])
            self.assertEqual(decision["automated"], True)
            self.assertEqual(decision["human_reviewed"], False)
            w4_producer.validate_decision_record(decision, self.protocol)
        # Reference error precedes incomplete: S6 incomplete case is a refusal.
        malformed_incomplete = [
            cid for cid, packet in self.packets["eval"].items()
            if self.truth["eval"][cid]["stratum"] == "malformed_or_unsupported"
            and not packet["evidence"]["completeness"]["attested"]]
        self.assertEqual(len(malformed_incomplete), 1)
        self.assertEqual(
            decision_by_case[malformed_incomplete[0]]["outcome"],
            "unsupported/malformed")
        # Duplicate copies of one digest are not a conflict.
        duplicate_only = [
            cid for cid, packet in self.packets["eval"].items()
            if len(packet["evidence"]["exact_candidates"]) > 1
            and len({c["payload_sha256"]
                     for c in packet["evidence"]["exact_candidates"]}) == 1
            and not packet["evidence"]["reference_error"]
            and packet["evidence"]["completeness"]["attested"]]
        self.assertTrue(duplicate_only)
        for case_id in duplicate_only:
            self.assertEqual(
                decision_by_case[case_id]["outcome"], "exact-verified")
            self.assertGreater(
                decision_by_case[case_id]["evidence_summary"][
                    "duplicate_copy_count"], 0)

    def test_producer_deterministic_and_receipt_bounded(self):
        second = w4_producer.produce_decisions(
            self.protocol, self.packets, "eval")
        self.assertEqual(
            w4_producer.decision_jsonl(self.decisions),
            w4_producer.decision_jsonl(second))
        self.assertEqual(len(self.decisions), 108)
        self.assertTrue(all(d["basis_ids"] for d in self.decisions))
        # Incomplete S1-S5 cases escalate and are not mistaken for no-evidence.
        incomplete = [
            d for d, cid in zip(self.decisions, sorted(self.packets["eval"]))
            if not self.packets["eval"][cid]["evidence"]["completeness"]["attested"]
        ]
        self.assertEqual(sum(1 for d in incomplete if d["outcome"] == "escalate-human"), 5)


class W4ReviewAndScoringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol, _, _ = w4_fixtures.load_protocol(PROTOCOL_PATH)
        cls.packets, cls.manifest, _ = w4_fixtures.load_public_fixtures(
            FIXTURES_DIR, cls.protocol)
        cls.truth = w4_fixtures.hidden_truth_from_generation(
            cls.protocol, cls.manifest)
        cls.decisions = w4_producer.produce_decisions(
            cls.protocol, cls.packets, "eval")
        cls.selection = w4_review.build_selection(
            cls.protocol, cls.packets["dev"], cls.decisions)
        cls.reviews = w4_review.build_reviews(
            cls.protocol, cls.packets["dev"], cls.packets["eval"],
            cls.decisions, cls.selection)
        cls.summary = w4_review.review_summary(
            cls.protocol, cls.decisions, cls.reviews, cls.selection)
        cls.evaluation = w4_scorer.score_bundle(
            cls.protocol, cls.packets, cls.manifest, cls.decisions,
            cls.reviews, cls.selection, cls.summary, cls.truth["eval"])

    def test_stratified_audit_setup_and_touch_accounting(self):
        selection = self.selection
        self.assertEqual(selection["setup"]["count"], 12)
        self.assertEqual(selection["audit"]["selected_total"], 24)
        self.assertEqual(selection["audit"]["independent_subset_total"], 6)
        self.assertEqual(selection["escalations"]["count"], 5)
        for category in selection["audit"]["categories"].values():
            self.assertEqual(category["selected_count"], 4)
            self.assertEqual(category["independent_subset_count"], 1)
        workload = self.summary["touch_accounting"]
        self.assertEqual(workload["evaluation"]["total_touches"], 40)
        self.assertEqual(workload["evaluation"]["unique_cases"], 29)
        self.assertEqual(workload["evaluation"]["by_stage"], {
            "audit": 24, "independent-audit": 6, "escalation": 10})
        self.assertEqual(
            workload["evaluation"]["repeat_or_independent_touches"], 11)
        self.assertEqual(workload["setup"]["touches"], 12)
        self.assertEqual(workload["total_touches_with_setup"], 52)
        self.assertEqual(self.summary["actual_human_touches"], 0)
        self.assertEqual(self.summary["reviewer_kind"], "simulated")
        self.assertIsNone(self.summary["human_time_minutes"])
        for review in self.reviews:
            w4_review.validate_review_record(review, self.protocol)
            self.assertFalse(review["suggestion_exposed"])
            self.assertTrue(review["blind"])
            self.assertFalse(review["human_actual"])
            self.assertEqual(review["reviewer_kind"], "simulated")
            self.assertNotIn("truth_label", review)
            self.assertNotIn("automated_outcome", review)

    def test_reviewer_profiles_disagreement_and_finalization(self):
        self.assertEqual(self.summary["disagreement"]["escalation_pairs"], 5)
        self.assertGreaterEqual(
            self.summary["disagreement"]["disagreeing_pairs"], 2)
        self.assertTrue(self.summary["disagreement"]["preserved"])
        for case in self.summary["disagreement"]["cases"]:
            pair = [
                r for r in self.reviews
                if r["review_stage"] == "escalation"
                and r["case_id"] == case["case_id"]]
            self.assertEqual(len(pair), 2)
            self.assertEqual({r["profile_id"] for r in pair},
                             {"reviewer-a", "reviewer-b"})
        final = w4_scorer.finalize_outcomes(self.decisions, self.reviews)
        escalation_ids = self.selection["escalations"]["case_ids"]
        for case_id in escalation_ids:
            labels = [
                r["label"] for r in self.reviews
                if r["review_stage"] == "escalation"
                and r["case_id"] == case_id]
            expected = labels[0] if len(set(labels)) == 1 else "unresolved-disagreement"
            self.assertEqual(final[case_id], expected)
            self.assertNotEqual(
                final[case_id], self.truth["eval"][case_id]["truth_label"])
        # The documented reviewer-a limitation is exercised but does not inflate coverage.
        self.assertGreater(
            sum(1 for r in self.reviews
                if r["reason_code"] == "profile-a-naive-incomplete-contextual"),
            0)

    def test_scoring_coverage_controls_and_acceptance_thresholds(self):
        evaluation = self.evaluation
        self.assertEqual(evaluation["automated"]["correct"], 103)
        self.assertEqual(evaluation["automated"]["incorrect"], 5)
        self.assertEqual(evaluation["final"]["correct"], 103)
        self.assertEqual(evaluation["final"]["total"], 108)
        self.assertEqual(evaluation["final"]["basis_points_rounded"], 9537)
        for stratum, entry in evaluation["per_stratum"].items():
            if stratum == "malformed_or_unsupported":
                self.assertEqual(entry["final_correct"], 18)
            else:
                self.assertEqual(entry["final_correct"], 17)
        all_abstain = evaluation["baselines"]["all_abstain"]["coverage"]
        self.assertEqual(all_abstain["correct"], 18)
        self.assertFalse(all_abstain["passes_coverage"])
        permutation = evaluation["baselines"]["label_permutation"]
        self.assertFalse(permutation["final_coverage"]["passes_coverage"])
        self.assertFalse(permutation["automated_coverage"]["passes_coverage"])
        self.assertLess(permutation["final_coverage"]["correct"], 30)
        self.assertEqual(evaluation["review_agreement"][
            "audit_primary_vs_automated"]["agreeing_pairs"], 24)
        self.assertEqual(evaluation["review_agreement"][
            "audit_independent_vs_automated"]["agreeing_pairs"], 6)
        self.assertGreaterEqual(evaluation["review_agreement"][
            "final_unresolved_disagreement_count"], 2)
        self.assertTrue(all(c["pass"] for c in evaluation["criteria"].values()))
        self.assertEqual(
            evaluation["criteria"]["AC1"]["evaluation_touches"], 40)
        self.assertEqual(
            evaluation["criteria"]["AC1"]["total_touches_with_setup"], 52)
        self.assertEqual(
            evaluation["criteria"]["AC2"][
                "incorrect_automated_acceptance_count"], 0)
        self.assertEqual(
            evaluation["criteria"]["AC4"][
                "required_evidence_fields_missing_count"], 0)
        self.assertEqual(
            evaluation["criteria"]["AC8"]["suggestion_exposed_count"], 0)
        self.assertFalse(evaluation["model_track"]["model_used"])
        self.assertEqual(evaluation["model_track"]["g2_status"], "HOLD")

    def test_network_guard_denies_and_records_attempts(self):
        with tempfile.TemporaryDirectory() as temp:
            log_path = Path(temp) / "network.jsonl"
            guard = NetworkGuard(log_path, role="test").install()
            try:
                with self.assertRaises(RuntimeError):
                    socket.create_connection(("127.0.0.1", 9), timeout=0.1)
                with self.assertRaises(RuntimeError):
                    socket.getaddrinfo("127.0.0.1", 80)
            finally:
                guard.restore()
            self.assertEqual(guard.attempts, 2)
            lines = log_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[0])["role"], "test")
            self.assertEqual(json.loads(lines[0])["operation"],
                             "socket.create_connection")


class W4IsolationBoundaryTests(unittest.TestCase):
    def test_producer_and_reviewer_do_not_access_sentinel_truth(self):
        wrapper = (
            "import os, sys\n"
            "sentinel = os.environ['W4_TEST_SENTINEL']\n"
            "log = os.environ['W4_TEST_AUDIT_LOG']\n"
            "def hook(event, args):\n"
            "    if event == 'open':\n"
            "        try:\n"
            "            path = os.fspath(args[0])\n"
            "        except TypeError:\n"
            "            return\n"
            "        if isinstance(path, bytes):\n"
            "            path = path.decode('utf-8', 'replace')\n"
            "        if sentinel in str(path):\n"
            "            with open(log, 'a', encoding='utf-8') as stream:\n"
            "                stream.write(str(path) + '\\n')\n"
            "sys.addaudithook(hook)\n"
            "module_name = os.environ['W4_TEST_MODULE']\n"
            "main_name = os.environ['W4_TEST_MAIN']\n"
            "module = __import__(module_name, fromlist=[main_name])\n"
            "raise SystemExit(getattr(module, main_name)(sys.argv[1:]))\n"
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sentinel = root / "truth-sentinel.json"
            sentinel.write_text(
                '[{"truth_label":"SENTINEL_TRUTH_LEAK","case_id":"case-0000000000000000"}]',
                encoding="utf-8")
            audit_log = root / "audit-open.log"
            run_dir = root / "run"
            env = os.environ.copy()
            env.update({
                "W4_TEST_SENTINEL": str(sentinel),
                "W4_TEST_AUDIT_LOG": str(audit_log),
                "PYTHONDONTWRITEBYTECODE": "1",
            })
            producer_env = dict(env)
            producer_env.update({
                "W4_TEST_MODULE": "geocities_rebuild.w4_producer",
                "W4_TEST_MAIN": "main",
            })
            completed = subprocess.run(
                [sys.executable, "-c", wrapper,
                 "--protocol", str(PROTOCOL_PATH),
                 "--fixtures", str(FIXTURES_DIR),
                 "--output", str(run_dir)],
                cwd=str(ROOT), env=producer_env, capture_output=True, text=True)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertFalse(audit_log.exists())
            self.assertNotIn("SENTINEL_TRUTH_LEAK",
                             (run_dir / "decisions.jsonl").read_text(encoding="utf-8"))
            review_env = dict(env)
            review_env.update({
                "W4_TEST_MODULE": "geocities_rebuild.w4_review",
                "W4_TEST_MAIN": "main",
            })
            completed = subprocess.run(
                [sys.executable, "-c", wrapper,
                 "--protocol", str(PROTOCOL_PATH),
                 "--fixtures", str(FIXTURES_DIR),
                 "--decisions", str(run_dir / "decisions.jsonl"),
                 "--output", str(run_dir)],
                cwd=str(ROOT), env=review_env, capture_output=True, text=True)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertFalse(audit_log.exists())
            self.assertNotIn("SENTINEL_TRUTH_LEAK",
                             (run_dir / "reviews.jsonl").read_text(encoding="utf-8"))
            # Neither producer nor reviewer CLI accepts a truth path option.
            for module in ("geocities_rebuild.w4_producer",
                           "geocities_rebuild.w4_review"):
                rejected = subprocess.run(
                    [sys.executable, "-m", module,
                     "--protocol", str(PROTOCOL_PATH),
                     "--fixtures", str(FIXTURES_DIR),
                     "--output", str(root / ("reject-" + module.split(".")[-1])),
                     "--truth", str(sentinel)],
                    cwd=str(ROOT), capture_output=True, text=True)
                self.assertEqual(rejected.returncode, 2)

    def test_single_run_outputs_and_resource_limits(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "run"
            result = w4_demo.run_demo(PROTOCOL_PATH, FIXTURES_DIR, output)
            self.assertTrue(result["single_run_criteria_pass"])
            self.assertEqual(result["verifier_result"], "PASS")
            resource = json.loads(
                (output / "resource-report.json").read_text(encoding="utf-8"))
            self.assertEqual(resource["network_attempts"], 0)
            self.assertTrue(resource["pass"])
            self.assertLessEqual(resource["wall_ms"], 120000)
            self.assertLessEqual(resource["peak_rss_kib"], 1024 * 1024)
            self.assertLessEqual(
                resource["persistent_artifacts_bytes"], 100 * 1024 * 1024)
            acceptance = json.loads(
                (output / "acceptance.json").read_text(encoding="utf-8"))
            self.assertTrue(acceptance["criteria"]["AC7"]["pass"])
            self.assertEqual(
                acceptance["optional_model_criteria"]["result"],
                "not-applicable-no-model-active")
            self.assertEqual(
                acceptance["optional_model_criteria"]["g2_status"], "HOLD")
            # Hidden truth remains outside the public deterministic manifest list.
            deterministic = json.loads(
                (output / "deterministic-manifest.json").read_text(encoding="utf-8"))
            names = {entry["name"] for entry in deterministic["deterministic_files"]}
            self.assertNotIn("private/truth-eval.json", names)
            self.assertTrue((output / "private" / "truth-eval.json").is_file())


if __name__ == "__main__":
    unittest.main()
