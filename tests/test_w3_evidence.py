"""Research-only W3 evidence producer, migration and synthetic fixture tests."""
import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from geocities_rebuild import w3_evidence, w3_verifier

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "fixtures" / "w3"
SCHEMA = ROOT / "schemas" / "w3" / "evidence-record-v1.schema.json"


class W3EvidenceTests(unittest.TestCase):
    def test_canonical_json_restricted_jcs_profile_and_verifier_independence(self):
        value = {"b": 1, "a": [True, False, None, -7], "quote": 'a"b\\c\n\t\x01'}
        expected = b'{"a":[true,false,null,-7],"b":1,"quote":"a\\"b\\\\c\\n\\t\\u0001"}'
        self.assertEqual(w3_evidence.canonical_json_bytes(value), expected)
        self.assertEqual(w3_verifier.canonical_bytes(value), expected)
        # UTF-16 code unit ordering places the supplementary character before U+E000.
        order = {"\ue000": 2, "\U00010000": 1}
        expected_order = '{"\U00010000":1,"\ue000":2}'.encode("utf-8")
        self.assertEqual(w3_evidence.canonical_json_bytes(order), expected_order)
        self.assertEqual(w3_verifier.canonical_bytes(order), expected_order)
        for bad in (1.5, float("nan"), 2**60, "\ud800"):
            with self.assertRaises(ValueError):
                w3_evidence.canonical_json_bytes({"bad": bad})
            with self.assertRaises(ValueError):
                w3_verifier.canonical_bytes({"bad": bad})

    def test_content_derived_identity_is_deterministic_and_timestamp_independent(self):
        content = {
            "observation_kind": "temporal-claim",
            "defines": [],
            "subject_refs": [{"type": "occurrence", "id": "occ:v1:" + "a" * 64}],
            "status": "observed",
            "evidence_tier": "layer-1-original-recorded-identity",
            "reason_codes": ["synthetic-identity-test"],
            "provenance": {
                "producer": {"id": "test", "version": "1"},
                "rule": w3_evidence.make_rule("test-rule", "1", {"x": 1}),
            },
            "privacy": {"classification": "public-synthetic"},
            "reversibility": {"supersedes": [], "retracts": []},
        }
        first = w3_evidence.make_record("ObservationRecord", copy.deepcopy(content))
        second = w3_evidence.make_record("ObservationRecord", copy.deepcopy(content))
        self.assertEqual(first["record_id"], second["record_id"])
        self.assertNotIn("created_at", first)
        changed = copy.deepcopy(content)
        changed["status"] = "inferred"
        self.assertNotEqual(first["record_id"],
                            w3_evidence.make_record("ObservationRecord", changed)["record_id"])

    def test_golden_fixture_covers_all_five_record_families(self):
        expected = json.loads((FIXTURES / "golden" / "expected.json").read_text())
        report = w3_verifier.verify_bundle(
            FIXTURES / "golden", schema_path=SCHEMA, public_only=True)
        self.assertEqual(report["result"], "PASS")
        self.assertEqual(report["record_count"], expected["record_count"])
        self.assertEqual(report["record_types"], expected["record_types"])
        self.assertEqual(report["reversibility"], expected["reversibility"])
        self.assertEqual(report["bundle_root_sha256"], expected["bundle_root_sha256"])
        self.assertEqual(set(report["record_types"]), set(w3_evidence.RECORD_TYPES))
        self.assertTrue(all(value > 0 for value in report["record_types"].values()))
        self.assertEqual(report["schema_sha256"],
                         w3_evidence.sha256_hex(SCHEMA.read_bytes()))

    def test_synthetic_projection_has_distinct_ids_no_markers_and_verifiable_derivation(self):
        markers = [
            "SYNTHETIC-PRIVATE-URL", "SYNTHETIC-PRIVATE-RESOLVED",
            "SYNTHETIC-PRIVATE-ARCHIVE-DIGEST", "SYNTHETIC-PRIVATE-LOCATOR-DO-NOT-PUBLISH",
            "SYNTHETIC-PRIVATE-EXTENSION-MARKER", "SYNTHETIC-PRIVATE-LOCATOR-TWO",
        ]
        source_text = "\n".join(
            path.read_text() for path in sorted((FIXTURES / "projection-source").iterdir()))
        public_text = "\n".join(
            path.read_text() for path in sorted((FIXTURES / "projection-public").iterdir()))
        self.assertTrue(any(marker in source_text for marker in markers))
        self.assertFalse(any(marker in public_text for marker in markers))
        report = w3_verifier.verify_bundle(
            FIXTURES / "projection-public", schema_path=SCHEMA,
            public_only=True, source_bundle=FIXTURES / "projection-source")
        self.assertEqual(report["result"], "PASS")
        self.assertTrue(report["projection_verified"])
        self.assertEqual(report["public_projection_records"], 2)
        source_ids = {
            json.loads(line)["record_id"]
            for line in (FIXTURES / "projection-source" / "records.jsonl").read_text().splitlines()
        }
        public_records = [
            json.loads(line)
            for line in (FIXTURES / "projection-public" / "records.jsonl").read_text().splitlines()
        ]
        self.assertEqual(len({record["record_id"] for record in public_records}), 2)
        self.assertTrue(all(record["record_id"] not in source_ids for record in public_records))
        self.assertTrue(all(
            record["content"]["projection"]["source_record_id"] in source_ids
            for record in public_records))
        self.assertTrue(any(
            isinstance(record["content"].get("basis_record_ids"), list)
            for record in public_records))

    def test_synthetic_generation_is_byte_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            left = Path(tmp) / "left"
            right = Path(tmp) / "right"
            first = w3_evidence.synthetic_command(left)
            second = w3_evidence.synthetic_command(right)
            self.assertEqual(first["record_root_sha256"], second["record_root_sha256"])
            self.assertEqual((left / "records.jsonl").read_bytes(),
                             (right / "records.jsonl").read_bytes())
            self.assertEqual((left / "manifest.json").read_bytes(),
                             (right / "manifest.json").read_bytes())
            self.assertEqual(first["projection_public"]["record_root_sha256"],
                             second["projection_public"]["record_root_sha256"])

    def test_external_bundle_writer_matches_in_memory_writer(self):
        records = w3_evidence.synthetic_base_records()
        with tempfile.TemporaryDirectory() as tmp:
            expected_dir = Path(tmp) / "expected"
            external_dir = Path(tmp) / "external"
            expected_dir.mkdir()
            external_dir.mkdir()
            expected = w3_evidence.write_bundle(records, Path(tmp) / "in-memory")
            writer = w3_evidence.ExternalBundleWriter(external_dir, chunk_records=2)
            for record in reversed(records):
                writer.add(record)
            actual = writer.finish()
            self.assertEqual(actual["record_root_sha256"], expected["record_root_sha256"])
            self.assertEqual((external_dir / "records.jsonl").read_bytes(),
                             (Path(tmp) / "in-memory" / "records.jsonl").read_bytes())
            self.assertEqual(actual["record_count"], len(records))
            duplicate_dir = Path(tmp) / "duplicate"
            duplicate_dir.mkdir()
            writer2 = w3_evidence.ExternalBundleWriter(duplicate_dir, chunk_records=50)
            writer2.add(records[0])
            writer2.add(records[0])
            with self.assertRaises(w3_evidence.EvidenceError):
                writer2.finish()

    def test_legacy_migration_dry_run_apply_and_preservation(self):
        legacy = FIXTURES / "legacy-0.9.jsonl"
        before = legacy.read_bytes()
        legacy_record = json.loads(before.decode("utf-8").splitlines()[0])
        legacy_id = legacy_record["record_id"]
        with tempfile.TemporaryDirectory() as tmp:
            dry = Path(tmp) / "dry"
            plan = w3_evidence.migrate_legacy_bundle(legacy, dry, dry_run=True)
            self.assertTrue(plan["dry_run"])
            self.assertEqual(plan["input_records"], 1)
            self.assertNotIn("created_at", json.dumps(plan))
            self.assertFalse(dry.exists())
            output = Path(tmp) / "migrated"
            applied = w3_evidence.migrate_legacy_bundle(legacy, output)
            self.assertEqual(applied["output_record_root_sha256"],
                             plan["output_record_root_sha256"])
            report = w3_verifier.verify_bundle(output, schema_path=SCHEMA)
            self.assertEqual(report["result"], "PASS")
            record = json.loads((output / "records.jsonl").read_text().splitlines()[0])
            self.assertEqual(record["schema_version"], "1.0")
            self.assertNotIn("created_at", record)
            self.assertEqual(set(record["content"]["reversibility"]), {"supersedes", "retracts"})
            self.assertEqual(record["content"]["provenance"]["migration"]["from_schema_version"], "0.9")
            self.assertEqual(record["content"]["provenance"]["migration"]["source_record_id"], legacy_id)
            self.assertNotEqual(record["record_id"], legacy_id)
            self.assertTrue((output / "migration-receipt.json").is_file())
            second = Path(tmp) / "migrated-again"
            w3_evidence.migrate_legacy_bundle(legacy, second)
            self.assertEqual((output / "records.jsonl").read_bytes(),
                             (second / "records.jsonl").read_bytes())
            with self.assertRaises(w3_evidence.EvidenceError):
                w3_evidence.migrate_legacy_bundle(legacy, output)
        self.assertEqual(legacy.read_bytes(), before)

    def test_legacy_migration_negative_cases(self):
        legacy = json.loads((FIXTURES / "legacy-0.9.jsonl").read_text().splitlines()[0])
        variants = []
        truncated = copy.deepcopy(legacy)
        variants.append(("truncated", w3_evidence.canonical_json_bytes(truncated),
                         "migration-truncated-or-malformed-jsonl"))
        missing = copy.deepcopy(legacy)
        del missing["content"]["status"]
        variants.append(("missing", w3_evidence.canonical_json_bytes(missing) + b"\n",
                         "migration-missing-field"))
        major = copy.deepcopy(legacy)
        major["schema_version"] = "2.0"
        variants.append(("major", w3_evidence.canonical_json_bytes(major) + b"\n",
                         "migration-unsupported-source-version"))
        forward = copy.deepcopy(legacy)
        forward["content"]["reversibility"]["superseded_by"] = ["rec:v1:" + "0" * 64]
        variants.append(("forward", w3_evidence.canonical_json_bytes(forward) + b"\n",
                         "migration-forward-link-not-supported"))
        with tempfile.TemporaryDirectory() as tmp:
            for index, (name, data, code) in enumerate(variants):
                source = Path(tmp) / f"{name}.jsonl"
                source.write_bytes(data)
                with self.subTest(name=name):
                    with self.assertRaises(w3_evidence.EvidenceError) as caught:
                        w3_evidence.migrate_legacy_bundle(source, Path(tmp) / f"out-{index}")
                    self.assertIn(code, str(caught.exception))


if __name__ == "__main__":
    unittest.main()
