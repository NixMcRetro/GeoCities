"""Independent verifier, tamper rejection and reproducibility tests for W4."""
import ast
import hashlib
import json
from pathlib import Path
import shutil
import socket
import sys
import tempfile
import unittest

from geocities_rebuild import w4_demo
from geocities_rebuild import w4_fixtures
from geocities_rebuild import w4_verifier


ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_PATH = ROOT / "fixtures" / "w4" / "protocol.json"
FIXTURES_DIR = ROOT / "fixtures" / "w4"


def write_canonical(path: Path, value) -> None:
    path.write_bytes(w4_fixtures.canonical_line(value))


def read_json(path: Path):
    return w4_fixtures.strict_json_loads(path.read_bytes())


class W4VerifierIndependenceTests(unittest.TestCase):
    def test_verifier_source_imports_only_standard_library(self):
        source_path = Path(w4_verifier.__file__)
        tree = ast.parse(source_path.read_text(encoding="utf-8"))
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    modules.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    modules.add(node.module.split(".")[0])
        self.assertTrue(modules)
        self.assertTrue(
            modules.issubset(set(sys.stdlib_module_names)),
            msg=f"non-stdlib imports: {sorted(modules - set(sys.stdlib_module_names))}")
        source_text = source_path.read_text(encoding="utf-8")
        for forbidden in ("w4_producer", "w4_review", "w4_scorer",
                          "w4_fixtures", "w4_demo", "w4_netguard"):
            self.assertNotIn("import " + forbidden, source_text)
            self.assertNotIn("from " + forbidden, source_text)

    def test_verifier_network_guard_denies_and_records(self):
        with tempfile.TemporaryDirectory() as temp:
            log_path = Path(temp) / "verifier-network.jsonl"
            guard = w4_verifier._VerifierNetworkGuard(str(log_path)).install()
            try:
                with self.assertRaises(RuntimeError):
                    socket.create_connection(("127.0.0.1", 9), timeout=0.1)
            finally:
                guard.restore()
            self.assertEqual(guard.attempts, 1)
            line = json.loads(log_path.read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual(line["role"], "verifier")
            self.assertEqual(line["operation"], "socket.create_connection")


class W4VerifierEndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._temp = tempfile.TemporaryDirectory(prefix="w4-verifier-")
        cls.addClassCleanup(cls._temp.cleanup)
        cls.base_run = Path(cls._temp.name) / "base-run"
        cls.base_result = w4_demo.run_demo(
            PROTOCOL_PATH, FIXTURES_DIR, cls.base_run)

    def _copy_run(self, temp_root: str, name: str = "run") -> Path:
        destination = Path(temp_root) / name
        shutil.copytree(self.base_run, destination)
        return destination

    def _verify(self, run_dir: Path, fixtures_dir: Path = FIXTURES_DIR):
        return w4_verifier.verify_bundle(
            PROTOCOL_PATH, fixtures_dir, run_dir,
            run_dir / "private" / "truth-eval.json")

    def test_full_demo_passes_and_two_independent_runs_are_byte_identical(self):
        self.assertEqual(self.base_result["verifier_result"], "PASS")
        self.assertTrue(self.base_result["single_run_criteria_pass"])
        with tempfile.TemporaryDirectory() as temp:
            run_a = Path(temp) / "run-a"
            run_b = Path(temp) / "run-b"
            result_a = w4_demo.run_demo(PROTOCOL_PATH, FIXTURES_DIR, run_a)
            result_b = w4_demo.run_demo(PROTOCOL_PATH, FIXTURES_DIR, run_b)
            self.assertTrue(result_a["single_run_criteria_pass"])
            self.assertTrue(result_b["single_run_criteria_pass"])
            self.assertEqual(
                result_a["deterministic_root_sha256"],
                result_b["deterministic_root_sha256"])
            comparison_path = Path(temp) / "comparison.json"
            comparison = w4_demo.compare_runs(run_a, run_b, comparison_path)
            self.assertEqual(comparison["result"], "PASS")
            self.assertTrue(comparison["two_runs_byte_identical"])
            self.assertTrue(comparison["AC9_two_runs_byte_identical"])
            self.assertEqual(comparison["file_count"], 10)
            self.assertTrue(all(item["identical"] for item in comparison["files"]))
            # Tampering one deterministic artefact breaks comparison.
            decisions = run_b / "decisions.jsonl"
            decisions.write_bytes(decisions.read_bytes() + b"\n")
            tampered_comparison = w4_demo.compare_runs(
                run_a, run_b, Path(temp) / "comparison-tampered.json")
            self.assertEqual(tampered_comparison["result"], "FAIL")
            self.assertFalse(tampered_comparison["two_runs_byte_identical"])

    def test_verifier_accepts_clean_bundle_and_reports_recomputed_metrics(self):
        result = self._verify(self.base_run)
        self.assertEqual(result["result"], "PASS")
        self.assertEqual(result["failures"], [])
        self.assertTrue(all(result["checks"].values()))
        recomputed = result["recomputed"]
        self.assertEqual(recomputed["useful_coverage_correct"], 103)
        self.assertEqual(recomputed["useful_coverage_total"], 108)
        self.assertEqual(recomputed["automated_correct"], 103)
        self.assertEqual(recomputed["evaluation_touches"], 40)
        self.assertEqual(recomputed["simulated_touches"], 52)
        self.assertEqual(recomputed["actual_human_touches"], 0)
        self.assertEqual(recomputed["suggestion_exposed_count"], 0)
        self.assertTrue(recomputed["reviewer_disagreement_preserved"])
        self.assertEqual(result["independence"], {
            "imports_w4_decision_modules": False,
            "standalone_stdlib_only": True,
            "verified_roles": ["producer", "review", "scorer"],
        })

    def test_verifier_rejects_tampered_decisions_and_evaluation(self):
        with tempfile.TemporaryDirectory() as temp:
            run = self._copy_run(temp)
            lines = (run / "decisions.jsonl").read_bytes().splitlines()
            record = w4_fixtures.strict_json_loads(lines[0])
            record["outcome"] = (
                "no-evidence-in-packet"
                if record["outcome"] != "no-evidence-in-packet"
                else "exact-verified")
            record["disposition"] = w4_fixtures.load_protocol(PROTOCOL_PATH)[0][
                "outcome_dispositions"][record["outcome"]]
            lines[0] = w4_fixtures.canonical_line(record).rstrip(b"\n")
            (run / "decisions.jsonl").write_bytes(b"\n".join(lines) + b"\n")
            result = self._verify(run)
            self.assertEqual(result["result"], "FAIL")
            self.assertFalse(result["checks"]["decision_replay_match"])

        with tempfile.TemporaryDirectory() as temp:
            run = self._copy_run(temp)
            evaluation = read_json(run / "evaluation.json")
            evaluation["final"]["correct"] = 108
            write_canonical(run / "evaluation.json", evaluation)
            result = self._verify(run)
            self.assertEqual(result["result"], "FAIL")
            self.assertFalse(result["checks"]["evaluation_replay_match"])

        with tempfile.TemporaryDirectory() as temp:
            run = self._copy_run(temp)
            lines = (run / "decisions.jsonl").read_bytes().splitlines()
            record = w4_fixtures.strict_json_loads(lines[0])
            del record["basis_ids"]
            lines[0] = w4_fixtures.canonical_line(record).rstrip(b"\n")
            (run / "decisions.jsonl").write_bytes(b"\n".join(lines) + b"\n")
            result = self._verify(run)
            self.assertEqual(result["result"], "FAIL")
            self.assertFalse(result["checks"]["decision_replay_match"])

    def test_verifier_rejects_tampered_receipts_boundaries_and_network_log(self):
        with tempfile.TemporaryDirectory() as temp:
            run = self._copy_run(temp)
            receipt = read_json(run / "role-receipt-producer.json")
            receipt["deterministic"] = False
            write_canonical(run / "role-receipt-producer.json", receipt)
            result = self._verify(run)
            self.assertEqual(result["result"], "FAIL")
            self.assertFalse(result["checks"]["role_receipts_match"])

        with tempfile.TemporaryDirectory() as temp:
            run = self._copy_run(temp)
            boundaries = read_json(run / "role-boundaries.json")
            boundaries["isolation"] = "tampered"
            write_canonical(run / "role-boundaries.json", boundaries)
            result = self._verify(run)
            self.assertEqual(result["result"], "FAIL")
            self.assertFalse(result["checks"]["role_boundaries_match"])

        with tempfile.TemporaryDirectory() as temp:
            run = self._copy_run(temp)
            (run / "network-attempts.jsonl").write_text(
                '{"attempt":1}\n', encoding="utf-8")
            result = self._verify(run)
            self.assertEqual(result["result"], "FAIL")
            self.assertFalse(result["checks"]["network_log_empty"])

    def test_verifier_rejects_truth_tamper_symlink_duplicate_and_oversize(self):
        with tempfile.TemporaryDirectory() as temp:
            run = self._copy_run(temp)
            truth = run / "private" / "truth-eval.json"
            truth.write_bytes(truth.read_bytes() + b" ")
            result = self._verify(run)
            self.assertEqual(result["result"], "FAIL")
            self.assertFalse(result["checks"]["hidden_truth_integrity"])

        with tempfile.TemporaryDirectory() as temp:
            run = self._copy_run(temp)
            decisions = run / "decisions.jsonl"
            decisions.unlink()
            decisions.symlink_to(self.base_run / "decisions.jsonl")
            result = self._verify(run)
            self.assertEqual(result["result"], "FAIL")
            self.assertFalse(result["checks"]["decision_replay_match"])

        with tempfile.TemporaryDirectory() as temp:
            run = self._copy_run(temp)
            decisions = run / "decisions.jsonl"
            lines = decisions.read_bytes().splitlines()
            first = lines[0][:-1] + b',"protocol_version":"1.0"}'
            decisions.write_bytes(first + b"\n" + b"\n".join(lines[1:]) + b"\n")
            result = self._verify(run)
            self.assertEqual(result["result"], "FAIL")
            self.assertFalse(result["checks"]["decision_replay_match"])
            self.assertTrue(any("Duplicate JSON key" in item
                                for item in result["failures"]))

        with tempfile.TemporaryDirectory() as temp:
            run = self._copy_run(temp)
            oversized = b"{" + b" " * (w4_verifier.MAX_RECORD_BYTES + 10) + b"}\n"
            (run / "decisions.jsonl").write_bytes(oversized)
            result = self._verify(run)
            self.assertEqual(result["result"], "FAIL")
            self.assertFalse(result["checks"]["decision_replay_match"])
            self.assertTrue(any("size limit" in item
                                for item in result["failures"]))

    def test_verifier_rejects_tampered_fixture_manifest_packet_and_leakage(self):
        with tempfile.TemporaryDirectory() as temp:
            fixtures_copy = Path(temp) / "fixtures"
            shutil.copytree(FIXTURES_DIR, fixtures_copy)
            manifest = read_json(fixtures_copy / "fixtures-manifest.json")
            manifest["splits"]["eval"]["files"][0]["sha256"] = "0" * 64
            write_canonical(fixtures_copy / "fixtures-manifest.json", manifest)
            result = self._verify(self.base_run, fixtures_copy)
            self.assertEqual(result["result"], "FAIL")
            self.assertFalse(
                result["checks"]["protocol_and_fixture_manifest_integrity"])

        with tempfile.TemporaryDirectory() as temp:
            fixtures_copy = Path(temp) / "fixtures"
            shutil.copytree(FIXTURES_DIR, fixtures_copy)
            manifest_path = fixtures_copy / "fixtures-manifest.json"
            manifest = read_json(manifest_path)
            entry = manifest["splits"]["eval"]["files"][0]
            packet_path = fixtures_copy / entry["path"]
            packet = w4_fixtures.strict_json_loads(packet_path.read_bytes())
            packet["evidence"]["truth_label"] = "exact-verified"
            raw = w4_fixtures.canonical_line(packet)
            packet_path.write_bytes(raw)
            entry["sha256"] = w4_fixtures.sha256_bytes(raw)
            entry["bytes"] = len(raw)
            root_hasher = hashlib.sha256()
            for item in manifest["splits"]["eval"]["files"]:
                item_raw = (fixtures_copy / item["path"]).read_bytes()
                root_hasher.update(
                    item["case_id"].encode("ascii") + b"\n" + item_raw)
            manifest["splits"]["eval"]["packet_root_sha256"] = root_hasher.hexdigest()
            write_canonical(manifest_path, manifest)
            result = self._verify(self.base_run, fixtures_copy)
            self.assertEqual(result["result"], "FAIL")
            self.assertFalse(
                result["checks"]["protocol_and_fixture_manifest_integrity"])
            self.assertFalse(result["checks"]["public_packet_no_truth_leakage"])

        with tempfile.TemporaryDirectory() as temp:
            fixtures_copy = Path(temp) / "fixtures"
            shutil.copytree(FIXTURES_DIR, fixtures_copy)
            manifest = read_json(fixtures_copy / "fixtures-manifest.json")
            entry = manifest["splits"]["eval"]["files"][0]
            packet_path = fixtures_copy / entry["path"]
            real_path = packet_path.with_suffix(".real")
            packet_path.rename(real_path)
            packet_path.symlink_to(real_path)
            result = self._verify(self.base_run, fixtures_copy)
            self.assertEqual(result["result"], "FAIL")
            self.assertFalse(
                result["checks"]["protocol_and_fixture_manifest_integrity"])


if __name__ == "__main__":
    unittest.main()
