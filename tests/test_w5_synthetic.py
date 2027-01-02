"""W5.1 synthetic partitioned-scale store, disclosure and verifier tests."""
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from geocities_rebuild import w5_controls
from geocities_rebuild import w5_fixtures as fx
from geocities_rebuild import w5_store as store
from geocities_rebuild import w5_verifier as verifier

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_PATH = ROOT / "fixtures" / "w5" / "protocol.json"
FIXTURES_DIR = ROOT / "fixtures" / "w5"
GOLDEN_PATH = FIXTURES_DIR / "golden" / "golden-records.jsonl"


def run(cmd, cwd=ROOT, env=None, timeout=120):
    return subprocess.run([sys.executable] + [str(x) for x in cmd],
                          cwd=str(cwd), env=env, capture_output=True, text=True,
                          timeout=timeout)


class W5FixtureProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol, cls.protocol_raw, cls.protocol_sha = fx.load_protocol(PROTOCOL_PATH)
        cls.manifest = fx.strict_json_loads((FIXTURES_DIR / "fixtures-manifest.json").read_bytes())

    def test_protocol_frozen_identity_and_no_floats(self):
        p = self.protocol
        self.assertEqual(p["protocol_id"], fx.PROTOCOL_ID)
        self.assertEqual(p["protocol_version"], "1.2")
        self.assertEqual(p["status"], "frozen-before-evaluation")
        self.assertEqual(p["seed"], fx.PROTOCOL_SEED)
        self.assertTrue(p["synthetic_only"])
        self.assertEqual(p["partitioning"]["logical_bucket_count"], 256)
        self.assertEqual(p["partitioning"]["max_open_files"], 128)
        self.assertEqual(p["storage_accounting"]["formula"]["persistent_max_x_input_basis_points"], 25000)
        self.assertEqual(p["storage_accounting"]["formula"]["scratch_peak_max_x_input_basis_points"], 20000)
        self.assertEqual(p["storage_accounting"]["formula"]["total_peak_max_x_input_basis_points"], 40000)
        self.assertEqual(p["memory_measurement"]["max_aggregate_peak_rss_kib"], 262144)
        self.assertEqual(p["memory_measurement"]["growth_ratio_basis_points"], 12500)
        self.assertEqual(p["resource_limits"]["thermal_stop_millidegrees_c"], 90000)
        self.assertEqual(p["resource_limits"]["network_attempts_max"], 0)
        self.assertEqual(len(p["fault_injection"]["points"]), 11)
        self.assertEqual(len(p["scenarios"]), 10)
        with self.assertRaises(fx.W5FixtureError):
            fx.canonical_json_bytes({"float": 0.5})

    def test_fixture_manifest_hashes_and_golden_vectors(self):
        self.assertEqual(self.manifest["schema"], "geocities.w5.fixtures")
        self.assertEqual(self.manifest["protocol_canonical_sha256"], fx.hash_json(self.protocol))
        self.assertEqual(self.manifest["protocol_file_sha256"], self.protocol_sha)
        golden = (FIXTURES_DIR / "golden" / "golden-records.jsonl").read_bytes()
        self.assertEqual(hashlib.sha256(golden).hexdigest(),
                         self.manifest["golden_fixture"]["sha256"])
        self.assertEqual(len(golden), self.manifest["golden_fixture"]["bytes"])
        vectors_raw = (FIXTURES_DIR / "golden-vectors.json").read_bytes()
        self.assertEqual(hashlib.sha256(vectors_raw).hexdigest(),
                         self.manifest["golden_vectors"]["sha256"])
        vectors = fx.strict_json_loads(vectors_raw)
        for vector in vectors["vectors"]:
            if "canonical_hex" in vector:
                self.assertEqual(fx.canonical_json_bytes(vector["value"]).hex(),
                                 vector["canonical_hex"])
            if "record_id" in vector:
                value = vector["value"]
                self.assertEqual(fx.make_record(value["record_type"], value["content"])["record_id"],
                                 vector["record_id"])
            if "public_record_id" in vector:
                self.assertEqual(fx.derive_public_record_id(
                    vector["value"]["scope_id"], vector["value"]["ordinal"]),
                    vector["public_record_id"])
        self.assertEqual(verifier.verify_vectors(self.protocol, FIXTURES_DIR / "golden-vectors.json"), 11)

    def test_mixed16_review_targets_are_unique_bijection_and_mixed_cross_partition(self):
        generator = fx.RecordGenerator(self.protocol, "mixed120")
        clusters = 120000 // fx.CLUSTER_SIZE
        for tag in ("confirm", "correct", "retract"):
            targets = [generator._mixed_review_target_cluster(c, tag) for c in range(clusters)]
            self.assertEqual(len(set(targets)), clusters)
            self.assertTrue(all(0 <= t < clusters for t in targets))
            cross = sum(1 for c, t in enumerate(targets) if c // 300 != t // 300)
            self.assertTrue(0.45 <= cross / clusters <= 0.55, (tag, cross / clusters))

    def test_update20_review_targets_are_unique_base_observations(self):
        base = fx.RecordGenerator(self.protocol, "uniform120")
        update = fx.RecordGenerator(self.protocol, "update20", base)
        targets = []
        for cluster in range(20000 // fx.CLUSTER_SIZE):
            verdict, target_id, removal = update._update_review_targets(cluster * fx.CLUSTER_SIZE + 18, cluster, 18)
            self.assertEqual(verdict, "correct")
            self.assertEqual(removal, ([target_id], []))
            targets.append(target_id)
            base_record = base.record_for_index(((cluster * 6) % (120000 // fx.CLUSTER_SIZE)) * fx.CLUSTER_SIZE + 24)
            self.assertEqual(base_record["record_type"], "ObservationRecord")
            self.assertEqual(base_record["record_id"], target_id)
        self.assertEqual(len(set(targets)), len(targets))

    def test_partition_assignment_skew_and_segment_limits(self):
        self.assertEqual(sum(fx.SKEW_COUNTS_64.values()), 120000)
        self.assertGreaterEqual(sum(1 for v in fx.SKEW_COUNTS_64.values() if v == 0), 5)
        self.assertGreaterEqual(sum(1 for v in fx.SKEW_COUNTS_64.values() if v == 1), 4)
        self.assertEqual(sum(fx.MIXED_COUNTS_16.values()), 120000)
        self.assertIn(fx.logical_bucket("hot"), range(256))
        for p in range(64):
            key = fx.key_for_partition(64, p)
            self.assertEqual(fx.logical_bucket(key) % 64, p)
        for p in range(16):
            key = fx.key_for_partition(16, p)
            self.assertEqual(fx.logical_bucket(key) % 16, p)
        self.assertEqual(fx.MAX_SEGMENT_RECORDS, 4000)
        self.assertEqual(fx.MAX_SEGMENT_BYTES, 8 * 1024 * 1024)
        self.assertEqual(fx.MAX_RECORD_BYTES, 65536)

    def test_golden_generation_deterministic_and_matches_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "golden.jsonl"
            meta = fx.generate_golden_fixture(self.protocol, p)
            self.assertEqual(meta["record_count"], 100)
            self.assertEqual(meta["sha256"], self.manifest["golden_fixture"]["sha256"])
            self.assertEqual(p.read_bytes(), GOLDEN_PATH.read_bytes())
            # strict parse rejects duplicate key, float, noncanonical bytes
            with self.assertRaises(fx.W5FixtureError):
                fx.strict_json_loads(b'{"a":1,"a":2}')
            with self.assertRaises(fx.W5FixtureError):
                fx.strict_json_loads(b'{"a":1.5}')
            raw = GOLDEN_PATH.read_bytes().splitlines(keepends=True)[0]
            record = fx.strict_json_loads(raw)
            with self.assertRaises(store.W5StoreError):
                store.parse_record_line(raw.replace(b":", b": ", 1), self.protocol)
            with self.assertRaises(store.W5StoreError):
                bad = dict(record)
                bad.pop("schema")
                store.validate_record(bad, self.protocol)


class W5StoreDisclosureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol, _, _ = fx.load_protocol(PROTOCOL_PATH)
        cls.temp = tempfile.TemporaryDirectory(prefix="w5-store-test-")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.input = cls.root / "golden.jsonl"
        cls.input.write_bytes(GOLDEN_PATH.read_bytes())
        cls.base = cls.root / "base"
        cls.base_receipt = store.build_store(cls.base, cls.input, 4, cls.protocol)

    def _verify(self, store_dir, public=None, audit=None, expect_pass=True):
        scratch = self.root / "verify-scratch"
        scratch.mkdir(exist_ok=True)
        if public and audit:
            result = subprocess.run(
                [sys.executable, "-m", "geocities_rebuild.w5_verifier", "verify-store",
                 "--protocol", str(PROTOCOL_PATH), "--store", str(store_dir),
                 "--disclosure-public", str(public), "--disclosure-audit", str(audit),
                 "--scratch", str(scratch), "--output", str(self.root / "verify.json")],
                cwd=str(ROOT), capture_output=True, text=True)
        else:
            result = subprocess.run(
                [sys.executable, "-m", "geocities_rebuild.w5_verifier", "verify-store",
                 "--protocol", str(PROTOCOL_PATH), "--store", str(store_dir),
                 "--scratch", str(scratch), "--output", str(self.root / "verify.json")],
                cwd=str(ROOT), capture_output=True, text=True)
        data = fx.strict_json_loads((self.root / "verify.json").read_bytes())
        if expect_pass:
            self.assertEqual(result.returncode, 0, result.stderr + str(data.get("failures")))
            self.assertEqual(data["result"], "PASS")
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(data["result"], "FAIL")
        return data

    def test_logical_roots_layout_roots_and_incremental_append(self):
        layout_roots = {}
        for p, dirname in ((1, "p1"), (4, "p4"), (16, "p16")):
            target = self.root / dirname
            receipt = store.build_store(target, self.input, p, self.protocol)
            layout_roots[p] = receipt["roots"]["layout_root_sha256"]
            self.assertEqual(receipt["roots"]["logical_record_root_sha256"],
                             self.base_receipt["roots"]["logical_record_root_sha256"])
            self.assertEqual(receipt["roots"]["global_edge_root_sha256"],
                             self.base_receipt["roots"]["global_edge_root_sha256"])
            self.assertEqual(receipt["counts"], self.base_receipt["counts"])
        self.assertNotEqual(layout_roots[1], layout_roots[16])
        basis = self.root / "incremental"
        shutil.copytree(self.base, basis)
        extra_path = self.root / "extra.jsonl"
        extra_lines = [fx.canonical_line(w5_controls._extra_observation(i)) for i in range(3)]
        extra_path.write_bytes(b"".join(extra_lines))
        old_segments = {s["path"]: s["sha256"] for s in self.base_receipt["segments"]}
        appended = store.build_store(basis, extra_path, 4, self.protocol, append=True)
        for rel, sha in old_segments.items():
            self.assertEqual(hashlib.sha256((basis / rel).read_bytes()).hexdigest(), sha)
        self.assertEqual(appended["parent_generation_id"], self.base_receipt["generation_id"])
        combined_input = self.root / "combined.jsonl"
        combined_input.write_bytes(self.input.read_bytes() + b"".join(extra_lines))
        combined = store.build_store(self.root / "combined", combined_input, 4, self.protocol)
        self.assertEqual(combined["roots"]["logical_record_root_sha256"],
                         appended["roots"]["logical_record_root_sha256"])
        self.assertEqual(combined["roots"]["global_edge_root_sha256"],
                         appended["roots"]["global_edge_root_sha256"])
        self.assertEqual(combined["counts"], appended["counts"])
        # index delete/corrupt rebuild
        self._verify(basis)
        (basis / "index.sqlite").unlink()
        self._verify(basis, expect_pass=False)
        rebuilt = store.rebuild_index(basis, self.protocol)
        self.assertEqual(rebuilt["index_logical_root_sha256"],
                         appended["roots"]["index_logical_root_sha256"])
        self._verify(basis)
        (basis / "index.sqlite").write_bytes(b"garbage" * 50)
        self._verify(basis, expect_pass=False)
        store.rebuild_index(basis, self.protocol)
        self._verify(basis)

    def test_two_pass_disclosure_privacy_and_audit(self):
        target = self.root / "disclosed"
        shutil.copytree(self.base, target)
        public = target / "disclosure-public"
        audit = target / "private" / "disclosure-audit"
        receipt = store.disclose_store(
            target, self.protocol, "test-golden", public, audit)
        self.assertEqual(receipt["public_record_count"], 88)
        self.assertEqual(receipt["mapping_count"], 100)
        import re as _re
        public_raw = (public / "records.jsonl").read_bytes()
        self.assertNotIn(b"SYNTHETIC-PRIVATE", public_raw)
        self.assertIsNone(_re.search(rb"(?<![a-z])rec:v1:[0-9a-f]{64}", public_raw))
        records = [fx.strict_json_loads(line) for line in public_raw.splitlines()]
        self.assertTrue(all(r["record_type"] != "VerificationReceipt" for r in records))
        self.assertEqual([r["public_ordinal"] for r in records], list(range(88)))
        # At least one forward reference in public order and multiple cross-partition refs.
        ord_by_id = {r["public_record_id"]: r["public_ordinal"] for r in records}
        forward = sum(1 for r in records for ref in r["public_record_refs"]
                      if ord_by_id[ref] > r["public_ordinal"])
        self.assertGreater(forward, 0)
        mapping_rows = [fx.strict_json_loads(l) for l in (audit / "mapping.jsonl").read_bytes().splitlines()]
        self.assertEqual(sum(1 for r in mapping_rows if not r["disclosed"]), 12)
        self.assertTrue(all(r["record_type"] == "VerificationReceipt" for r in mapping_rows if not r["disclosed"]))
        verified = self._verify(target, public, audit)
        self.assertTrue(verified["checks"]["disclosure_public_and_private_audit"])
        # Audit inside public is refused.
        with self.assertRaises(store.W5StoreError):
            store.disclose_store(target, self.protocol, "bad",
                                 self.root / "bad-public", self.root / "bad-public" / "audit")
        # Marker/private leak in public receipt rejected by verifier.
        leak = self.root / "leak-public"
        shutil.copytree(public, leak)
        receipt_obj = fx.strict_json_loads((leak / "disclosure-receipt.json").read_bytes())
        receipt_obj["statement"] = "SYNTHETIC-PRIVATE-LEAK"
        (leak / "disclosure-receipt.json").write_bytes(fx.canonical_line(receipt_obj))
        self._verify(target, leak, audit, expect_pass=False)
        # Symlink store root rejected.
        link_store = self.root / "symlink-store"
        link_store.symlink_to(self.root / "missing-target")
        with self.assertRaises(store.W5StoreError):
            store.build_store(link_store, self.input, 4, self.protocol)
        link_input = self.root / "link-input.jsonl"
        link_input.symlink_to(self.input)
        with self.assertRaises(store.W5StoreError):
            store.build_store(self.root / "link-input-store", link_input, 4, self.protocol)

    def test_local_only_trap_and_negative_integrity(self):
        trap = self.root / "trap"
        w5_controls._make_local_only_trap(self.base, trap, self.protocol)
        local = store.local_only_validate_store(trap, self.protocol)
        self.assertEqual(local["result"], "PASS")
        self._verify(trap, expect_pass=False)
        # duplicate/dangling/multiple/contradictory inputs rejected by build
        lines = GOLDEN_PATH.read_bytes().splitlines(keepends=True)
        target_obs = next(fx.strict_json_loads(l)["record_id"] for l in lines
                          if fx.strict_json_loads(l)["record_type"] == "ObservationRecord")
        cases = {
            "dup": lines + [lines[0]],
            "dangling": lines + [fx.canonical_line(w5_controls._relationship_dangling(1, "rec:v1:" + "00" * 32))],
            "multi": lines + [fx.canonical_line(w5_controls._review_record(1, target_obs, "correct")),
                              fx.canonical_line(w5_controls._review_record(2, target_obs, "correct"))],
            "contra": lines + [fx.canonical_line(w5_controls._review_record(3, target_obs, "confirm")),
                               fx.canonical_line(w5_controls._review_record(4, target_obs, "refuse"))],
        }
        for name, input_lines in cases.items():
            p = self.root / f"neg-{name}.jsonl"
            p.write_bytes(b"".join(input_lines))
            with self.assertRaises(store.W5StoreError, msg=name):
                store.build_store(self.root / f"neg-{name}-store", p, 4, self.protocol)

    def test_fault_injection_interruption_and_recovery(self):
        # ENOSPC at after_index_replace leaves no published base generation; retry is idempotent.
        env = os.environ.copy()
        env["W5_FAULT_POINT"] = "after_index_replace"
        env["W5_FAULT_KIND"] = "ENOSPC"
        fault_store = self.root / "fault-enospc"
        cp = run(["-m", "geocities_rebuild.w5_store", "build",
                  "--protocol", PROTOCOL_PATH, "--store", fault_store,
                  "--input", self.input, "--partitions", "4"], env=env)
        self.assertNotEqual(cp.returncode, 0)
        self.assertFalse((fault_store / "current.json").exists())
        recovered = store.recover_store(fault_store, self.protocol)
        self.assertIsNone(recovered["published_generation_id"])
        retry = store.build_store(fault_store, self.input, 4, self.protocol)
        self.assertEqual(retry["roots"]["logical_record_root_sha256"],
                         self.base_receipt["roots"]["logical_record_root_sha256"])
        # Actual SIGKILL after current pointer leaves published generation recoverable.
        env = os.environ.copy()
        env["W5_FAULT_POINT"] = "after_current_pointer_replace"
        env["W5_FAULT_KIND"] = "SIGKILL"
        kill_store = self.root / "fault-kill"
        cp = run(["-m", "geocities_rebuild.w5_store", "build",
                  "--protocol", PROTOCOL_PATH, "--store", kill_store,
                  "--input", self.input, "--partitions", "4"], env=env)
        self.assertNotEqual(cp.returncode, 0)
        self.assertTrue((kill_store / "current.json").exists())
        recovered = store.recover_store(kill_store, self.protocol)
        self.assertIsNotNone(recovered["published_generation_id"])
        self.assertTrue(recovered["stale_lock_metadata_found"])
        final = self._verify(kill_store)
        self.assertEqual(final["recomputed"]["logical_record_root_sha256"],
                         self.base_receipt["roots"]["logical_record_root_sha256"])


class W5DemoWorktreeTests(unittest.TestCase):
    def test_file_sha256_matches_hashlib(self):
        from geocities_rebuild import w5_demo
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "blob.bin"
            payload = b"abc\n" * 500000
            p.write_bytes(payload)
            self.assertEqual(w5_demo._file_sha256(p), hashlib.sha256(payload).hexdigest())

    def test_deterministic_manifest_streams_hashes_and_skips_index(self):
        from geocities_rebuild import w5_demo
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "segment-sets").mkdir()
            (root / "segment-sets" / "a.jsonl").write_bytes(b"abc\n")
            (root / "index.sqlite").write_bytes(b"ignored")
            manifest = w5_demo._deterministic_store_manifest(root)
            self.assertEqual(len(manifest["entries"]), 1)
            entry = manifest["entries"][0]
            self.assertEqual(entry["path"], "segment-sets/a.jsonl")
            self.assertEqual(entry["bytes"], 4)
            self.assertEqual(entry["sha256"], hashlib.sha256(b"abc\n").hexdigest())

    def test_workspace_scan_allows_only_controls_symlinks(self):
        from geocities_rebuild import w5_demo
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "data.txt").write_bytes(b"12345")
            link = root / "controls" / "symlink-store"
            link.parent.mkdir()
            link.symlink_to(root / "missing-target")
            with self.assertRaises(w5_demo.W5DemoError):
                w5_demo._tree_bytes(root)
            self.assertEqual(
                w5_demo._tree_bytes(root, allow_symlinks_in=(root / "controls",)), 5)
            with self.assertRaises(w5_demo.W5DemoError):
                w5_demo._tree_bytes(root, allow_symlinks_in=(root / "other",))


class W5VerifierIndependenceTests(unittest.TestCase):
    def test_verifier_source_is_standalone_stdlib_only(self):
        source = Path(verifier.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules.add(node.module.split(".")[0])
        self.assertTrue(modules.issubset(set(sys.stdlib_module_names)),
                        msg=str(modules - set(sys.stdlib_module_names)))
        for forbidden in ("w5_store", "w5_fixtures", "w5_demo", "w5_controls", "w5_netguard"):
            self.assertNotIn("import " + forbidden, source)
            self.assertNotIn("from " + forbidden, source)


if __name__ == "__main__":
    unittest.main()
