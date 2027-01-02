"""Research-only W3 evidence producer, disclosure, migration and fixture tests."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from geocities_rebuild import w3_evidence, w3_verifier

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "fixtures" / "w3"
SCHEMA = ROOT / "schemas" / "w3" / "evidence-record-v1.1.schema.json"
OLD_SCHEMA = ROOT / "schemas" / "w3" / "evidence-record-v1.schema.json"


def legacy_line(record):
    return w3_evidence.canonical_json_bytes(record) + b"\n"


class W3EvidenceTests(unittest.TestCase):
    def test_canonical_json_profile_and_duplicate_keys(self):
        value = {"b": 1, "a": [True, False, None, -7], "quote": 'a"b\\c\n\t\x01'}
        expected = b'{"a":[true,false,null,-7],"b":1,"quote":"a\\"b\\\\c\\n\\t\\u0001"}'
        self.assertEqual(w3_evidence.canonical_json_bytes(value), expected)
        self.assertEqual(w3_verifier.canonical_bytes(value), expected)
        order = {"\ue000": 2, "\U00010000": 1}
        expected_order = '{"\U00010000":1,"\ue000":2}'.encode("utf-8")
        self.assertEqual(w3_evidence.canonical_json_bytes(order), expected_order)
        self.assertEqual(w3_verifier.canonical_bytes(order), expected_order)
        self.assertEqual(w3_evidence.canonical_json_bytes(2**53 - 1), str(2**53 - 1).encode())
        self.assertEqual(w3_evidence.canonical_json_bytes(-(2**53 - 1)), str(-(2**53 - 1)).encode())
        for bad in (1.5, float("nan"), 2**53, -(2**53), "\ud800"):
            with self.subTest(bad=repr(bad)):
                with self.assertRaises(ValueError):
                    w3_evidence.canonical_json_bytes({"bad": bad})
                with self.assertRaises(ValueError):
                    w3_verifier.canonical_bytes({"bad": bad})
        for loader in (w3_evidence.strict_json_loads,
                       lambda text: w3_verifier.strict_json_loads_bytes(text.encode())):
            with self.assertRaises(ValueError) as caught:
                loader('{"a":1,"a":2}')
            self.assertIn("duplicate-json-key", str(caught.exception))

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

    def test_golden_fixture_all_five_families_and_preserved_legacy_artifacts(self):
        expected = json.loads((FIXTURES / "golden" / "expected.json").read_text())
        report = w3_verifier.verify_bundle(
            FIXTURES / "golden", schema_path=SCHEMA, public_only=True)
        self.assertEqual(report["result"], "PASS")
        self.assertEqual(report["record_count"], expected["record_count"])
        self.assertEqual(report["record_types"], expected["record_types"])
        self.assertEqual(report["reversibility"], expected["reversibility"])
        self.assertEqual(report["bundle_root_sha256"], expected["bundle_root_sha256"])
        self.assertEqual(set(report["record_types"]), set(w3_evidence.RECORD_TYPES))
        self.assertEqual(report["schema_sha256"], w3_evidence.sha256_hex(SCHEMA.read_bytes()))
        # Original 1.0 fixtures/schema are preserved, not rewritten.
        self.assertTrue((FIXTURES / "projection-source" / "records.jsonl").is_file())
        self.assertTrue((FIXTURES / "projection-public" / "records.jsonl").is_file())
        self.assertTrue(OLD_SCHEMA.is_file())
        # Legacy public projection bundles are rejected by default rather than silently reinterpreted.
        with self.assertRaises(w3_verifier.VerificationFailure) as caught:
            w3_verifier.verify_bundle(FIXTURES / "projection-public")
        self.assertIn("deprecated-unsafe-public-projection", str(caught.exception))
        # The preserved private source fixture remains an ordinary private bundle.
        self.assertEqual(w3_verifier.verify_bundle(
            FIXTURES / "projection-source", schema_path=SCHEMA)["result"], "PASS")

    def test_public_disclosure_is_sanitised_scoped_and_independently_verifiable(self):
        markers = [
            "SYNTHETIC-PRIVATE-URL", "SYNTHETIC-PRIVATE-RESOLVED",
            "SYNTHETIC-PRIVATE-ARCHIVE-DIGEST", "SYNTHETIC-PRIVATE-LOCATOR-DO-NOT-PUBLISH",
            "SYNTHETIC-PRIVATE-EXTENSION-MARKER", "SYNTHETIC-PRIVATE-LOCATOR-TWO",
            "SYNTHETIC-PRIVATE-PRODUCER", "SYNTHETIC-PRIVATE-RULE-DESCRIPTOR",
            "SYNTHETIC-PRIVATE-POLICY-PARAMETER", "SYNTHETIC-PRIVATE-REVIEWER-ID",
            "SYNTHETIC-PRIVATE-LIMITATIONS-TEXT", "synthetic-private-reason-code",
        ]
        source_dir = FIXTURES / "disclosure-source"
        public_dir = FIXTURES / "disclosure-public"
        source_text = "\n".join(
            path.read_text() for path in sorted(source_dir.iterdir()))
        public_text = "\n".join(
            path.read_text() for path in sorted(public_dir.iterdir()))
        self.assertTrue(any(marker in source_text for marker in markers))
        self.assertFalse(any(marker in public_text for marker in markers))
        source_manifest = json.loads((source_dir / "manifest.json").read_text())
        source_records = [json.loads(line) for line in
                          (source_dir / "records.jsonl").read_text().splitlines()]
        for record in source_records:
            self.assertNotIn(record["record_id"], public_text)
        self.assertNotIn(source_manifest["record_root_sha256"], public_text)
        for record in source_records:
            for item in record["content"].get("defines", []):
                if item["type"] in {"occurrence", "reference"}:
                    self.assertNotIn(item["id"], public_text)
            for item in record["content"].get("subject_refs", []):
                if item["type"] in {"occurrence", "reference", "payload"}:
                    self.assertNotIn(item["id"], public_text)
        expected = json.loads((FIXTURES / "disclosure-expected.json").read_text())
        report = w3_verifier.verify_bundle(public_dir, schema_path=SCHEMA, public_only=True)
        self.assertEqual(report["result"], "PASS")
        self.assertTrue(report["disclosure_verified"])
        self.assertEqual(report["disclosure_id"], expected["disclosure_id"])
        self.assertEqual(report["bundle_root_sha256"], expected["bundle_root_sha256"])
        self.assertEqual(report["scope_id"], expected["scope_id"])
        self.assertEqual(report["public_id_count"], expected["public_id_count"])
        public_records = [json.loads(line) for line in
                          (public_dir / "records.jsonl").read_text().splitlines()]
        self.assertTrue(all(record["schema_version"] == "1.1" for record in public_records))
        self.assertTrue(all(record["content"]["privacy"]["classification"] == "public"
                            for record in public_records))
        self.assertTrue(all(record["content"]["provenance"] == {
            "producer": {"id": "geocities-public-disclosure-producer", "version": "1.0"},
            "rule": w3_evidence.PUBLIC_RULE,
        } for record in public_records))
        render = lambda value: w3_evidence.canonical_json_bytes(value)
        self.assertEqual(render(w3_evidence.PUBLIC_REVIEWER),
                         render({"kind": "automated", "id": "public-disclosure-redacted",
                                 "limitations": "public summary; original reviewer identity withheld"}))
        # Private audit mapping reproduces and verifies the linkage outside public data.
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source"
            public = base / "public"
            audit = base / "audit.json"
            w3_evidence.write_bundle(w3_evidence.synthetic_disclosure_source_records(), source)
            result = w3_evidence.build_public_disclosure(
                source, public, scope_seed_hex="a5" * 32, private_audit_path=audit)
            self.assertEqual(result["disclosure_id"], expected["disclosure_id"])
            audit_report = w3_verifier.verify_disclosure_audit(source, public, audit)
            self.assertEqual(audit_report["result"], "PASS")
            self.assertEqual(audit_report["source_record_count"], 3)
            # Different public scope gives different public IDs and disclosure identity.
            other = base / "other"
            other_result = w3_evidence.build_public_disclosure(
                source, other, scope_seed_hex="b6" * 32)
            self.assertNotEqual(other_result["disclosure_id"], result["disclosure_id"])
            self.assertNotEqual(other_result["record_root_sha256"], result["record_root_sha256"])
            self.assertNotEqual(other_result["scope_id"], result["scope_id"])
            # Audit path inside the public bundle is refused and cleans the new output.
            inside = base / "inside-public"
            with self.assertRaises(w3_evidence.EvidenceError):
                w3_evidence.build_public_disclosure(
                    source, inside, scope_seed_hex="c7" * 32,
                    private_audit_path=inside / "audit.json")
            self.assertFalse(inside.exists())

    def test_synthetic_generation_is_byte_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            left = Path(tmp) / "left"
            right = Path(tmp) / "right"
            first = w3_evidence.synthetic_command(left)
            second = w3_evidence.synthetic_command(right)
            self.assertEqual(first["record_root_sha256"], second["record_root_sha256"])
            self.assertEqual((left / "records.jsonl").read_bytes(),
                             (right / "records.jsonl").read_bytes())
            self.assertEqual(first["disclosure_public"]["record_root_sha256"],
                             second["disclosure_public"]["record_root_sha256"])
            self.assertEqual(first["disclosure_source"]["record_count"], 3)

    def test_external_bundle_writer_matches_in_memory_writer_and_bounds_fds(self):
        records = w3_evidence.synthetic_base_records()
        with tempfile.TemporaryDirectory() as tmp:
            expected = w3_evidence.write_bundle(records, Path(tmp) / "in-memory")
            external_dir = Path(tmp) / "external"
            external_dir.mkdir()
            writer = w3_evidence.ExternalBundleWriter(
                external_dir, chunk_records=2, max_open_files=2)
            for record in reversed(records):
                writer.add(record)
            actual = writer.finish()
            self.assertEqual(actual["record_root_sha256"], expected["record_root_sha256"])
            self.assertEqual((external_dir / "records.jsonl").read_bytes(),
                             (Path(tmp) / "in-memory" / "records.jsonl").read_bytes())
            self.assertGreater(actual["merge_passes"], 0)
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
            # Partial failure leaves no output or staging directory.
            partial = Path(tmp) / "partial"
            calls = {"count": 0}
            def fail_on_manifest(path, data):
                calls["count"] += 1
                if calls["count"] == 2:
                    raise OSError("simulated disk failure")
                w3_evidence._write_new_file(path, data)
            with mock.patch.object(w3_evidence, "_write_new_file", side_effect=fail_on_manifest):
                with self.assertRaises(OSError):
                    w3_evidence.migrate_legacy_bundle(legacy, partial)
            self.assertFalse(partial.exists())
            self.assertFalse(any(path.name.startswith(".partial.tmp-")
                                 for path in Path(tmp).iterdir()))
        self.assertEqual(legacy.read_bytes(), before)

    def test_legacy_migration_remaps_linked_records_and_extensions(self):
        source = w3_evidence.synthetic_disclosure_source_records()
        old_ids = {
            source[0]["record_id"]: "legacy-observation",
            source[1]["record_id"]: "legacy-decision",
            source[2]["record_id"]: "legacy-review",
        }
        legacy_records = []
        for index, record in enumerate(source):
            content = copy.deepcopy(record["content"])
            if index == 1:
                content["basis_record_ids"] = [old_ids[source[0]["record_id"]]]
            if index == 2:
                content["subject_refs"][0]["id"] = old_ids[source[1]["record_id"]]
                content["target_record_ids"] = [old_ids[source[1]["record_id"]]]
            content["reversibility"]["superseded_by"] = []
            content["extensions"] = {"test:extension": "preserved"}
            legacy_records.append({
                "schema": w3_evidence.SCHEMA_ID,
                "schema_version": "0.9",
                "record_type": record["record_type"],
                "record_id": old_ids[record["record_id"]],
                "created_at": "2027-01-02T00:00:00Z",
                "content": content,
            })
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            legacy_file = base / "legacy-linked.jsonl"
            legacy_file.write_bytes(b"".join(legacy_line(record) for record in legacy_records))
            output = base / "migrated"
            plan = w3_evidence.migrate_legacy_bundle(legacy_file, output)
            self.assertEqual(plan["output_records"], 3)
            report = w3_verifier.verify_bundle(output, schema_path=SCHEMA)
            self.assertEqual(report["result"], "PASS")
            migrated = [json.loads(line) for line in
                        (output / "records.jsonl").read_text().splitlines()]
            by_old = {record["content"]["provenance"]["migration"]["source_record_id"]: record
                      for record in migrated}
            self.assertEqual(
                by_old["legacy-decision"]["content"]["basis_record_ids"],
                [by_old["legacy-observation"]["record_id"]])
            self.assertEqual(
                by_old["legacy-review"]["content"]["subject_refs"][0]["id"],
                by_old["legacy-decision"]["record_id"])
            self.assertEqual(
                by_old["legacy-review"]["content"]["target_record_ids"],
                [by_old["legacy-decision"]["record_id"]])
            self.assertEqual(by_old["legacy-observation"]["content"]["extensions"],
                             {"test:extension": "preserved"})

    def test_legacy_migration_negative_cases(self):
        legacy = json.loads((FIXTURES / "legacy-0.9.jsonl").read_text().splitlines()[0])
        variants = []
        truncated = copy.deepcopy(legacy)
        variants.append(("truncated", w3_evidence.canonical_json_bytes(truncated),
                         "migration-truncated-or-malformed-jsonl"))
        missing = copy.deepcopy(legacy)
        del missing["content"]["status"]
        variants.append(("missing", legacy_line(missing), "migration-missing-field"))
        major = copy.deepcopy(legacy)
        major["schema_version"] = "2.0"
        variants.append(("major", legacy_line(major), "migration-unsupported-source-version"))
        forward = copy.deepcopy(legacy)
        forward["content"]["reversibility"]["superseded_by"] = ["rec:v1:" + "0" * 64]
        variants.append(("forward", legacy_line(forward), "migration-forward-link-not-supported"))
        extra = copy.deepcopy(legacy)
        extra["unexpected"] = True
        variants.append(("extra", legacy_line(extra), "migration-unknown-envelope-field"))
        duplicate = w3_evidence.canonical_json_bytes(legacy).decode()[:-1] + ',"created_at":"2027-01-02T00:00:00Z"}\n'
        variants.append(("duplicate", duplicate.encode(), "migration-truncated-or-malformed-jsonl"))
        dangling = copy.deepcopy(legacy)
        dangling["content"]["subject_refs"] = [{"type": "record", "id": "missing-old-id"}]
        variants.append(("dangling", legacy_line(dangling), "migration-dangling-record-reference"))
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
