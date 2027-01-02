"""Independent W3 verifier conformance, adversarial and privacy tests."""
import copy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from geocities_rebuild import w3_evidence, w3_verifier

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "fixtures" / "w3"
SCHEMA = ROOT / "schemas" / "w3" / "evidence-record-v1.schema.json"


def raw_bundle(path: Path, lines: list[bytes], *, count=None, root=None,
               manifest_overrides=None, raw_manifest=None):
    path.mkdir(parents=True, exist_ok=True)
    data = b"".join(lines)
    (path / "records.jsonl").write_bytes(data)
    manifest = {
        "bundle_schema": "geocities.evidence.bundle",
        "bundle_version": "1.0",
        "record_schema": "geocities.evidence.record",
        "record_schema_version": "1.0",
        "record_count": len(lines) if count is None else count,
        "record_root_sha256": sha256(data).hexdigest() if root is None else root,
    }
    if manifest_overrides:
        manifest.update(manifest_overrides)
    payload = raw_manifest if raw_manifest is not None else (
        w3_verifier.canonical_bytes(manifest) + b"\n")
    (path / "manifest.json").write_bytes(payload)
    return path


def record_at(records, predicate):
    for index, record in enumerate(records):
        if predicate(record):
            return index
    raise AssertionError("No matching record")


def rebuild(records, index, mutator):
    updated = copy.deepcopy(records)
    record = updated[index]
    mutator(record["content"])
    updated[index] = w3_evidence.make_record(
        record["record_type"], record["content"], record["schema_version"])
    return updated


class W3VerifierTests(unittest.TestCase):
    def setUp(self):
        self.base = w3_evidence.synthetic_base_records()
        self.observation_index = record_at(
            self.base, lambda r: r["record_type"] == "ObservationRecord"
            and r["content"]["observation_kind"] == "occurrence")
        self.decision_index = record_at(
            self.base, lambda r: r["record_type"] == "DecisionRecord")
        self.review_index = record_at(
            self.base, lambda r: r["record_type"] == "ReviewRecord")

    def assert_records_fail(self, records, code, **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "bundle"
            w3_evidence.write_bundle(records, bundle)
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier.verify_bundle(bundle, **kwargs)
            self.assertIn(code, str(caught.exception))

    def test_schema_document_acceptance_and_rejection(self):
        report = w3_verifier.verify_bundle(
            FIXTURES / "golden", schema_path=SCHEMA)
        self.assertEqual(report["result"], "PASS")
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad-schema.json"
            bad.write_text("{}\n")
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier.verify_bundle(FIXTURES / "golden", schema_path=bad)
            self.assertIn("invalid-schema-document", str(caught.exception))

    def test_additive_minor_schema_version_is_readable(self):
        first = copy.deepcopy(self.base[self.observation_index])
        records = [w3_evidence.make_record(
            first["record_type"], first["content"], "1.1")]
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "bundle"
            w3_evidence.write_bundle(records, bundle)
            report = w3_verifier.verify_bundle(bundle, schema_path=SCHEMA)
            self.assertEqual(report["result"], "PASS")

    def test_negative_record_semantics_corpus(self):
        cases = []
        cases.append(("unknown-field", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.__setitem__("unexpected", 1)), "unknown-content-field"))
        cases.append(("missing-field", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.pop("privacy")), "missing-required-field"))
        cases.append(("invalid-status", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.__setitem__("status", "maybe")), "invalid-status"))
        cases.append(("invalid-tier", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.__setitem__("evidence_tier", "guess")), "invalid-evidence-tier"))
        cases.append(("invalid-reason", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.__setitem__("reason_codes", ["Bad_Code"])), "invalid-reason-code"))
        cases.append(("duplicate-reason", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.__setitem__("reason_codes", ["same", "same"])),
            "duplicate-reason-code"))
        cases.append(("altered-rule", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["provenance"]["rule"].__setitem__("identity_sha256", "0" * 64)),
            "invalid-rule-identity"))
        cases.append(("altered-policy", lambda r: rebuild(
            r, self.decision_index,
            lambda c: c["policy"].__setitem__("identity_sha256", "0" * 64)),
            "invalid-policy-identity"))
        cases.append(("malformed-temporal", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["temporal"].update(
                start="2001-13-99T99:99:99Z", end="2001-13-99T99:99:99Z")),
            "malformed-temporal"))
        cases.append(("temporal-bounds", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["temporal"].update(
                start="2002-01-01T00:00:00Z", end="2001-01-01T00:00:00Z")),
            "temporal-bounds-invalid"))
        cases.append(("mtime-as-capture", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["temporal"].__setitem__("capture_time_claim", True)),
            "temporal-claim-kind-invalid"))
        cases.append(("instant-timezone", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["temporal"].__setitem__("timezone_known", False)),
            "temporal-instant-without-timezone"))
        cases.append(("malformed-original", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["original_reference"].__setitem__("bytes_hex", "abc")),
            "invalid-original-reference"))
        cases.append(("invalid-resolution", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["resolution"].__setitem__("basis", "guessed")),
            "invalid-resolution"))
        cases.append(("invalid-payload-identity", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["payload_identity"].__setitem__("sha256", "aa")),
            "invalid-payload-identity"))
        cases.append(("dangling-record", lambda r: rebuild(
            r, self.decision_index,
            lambda c: c.__setitem__("basis_record_ids", ["rec:v1:" + "0" * 64])),
            "dangling-reference"))
        cases.append(("dangling-occurrence", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.__setitem__(
                "subject_refs", [{"type": "occurrence", "id": "occ:v1:" + "0" * 64}])),
            "dangling-reference"))
        cases.append(("dangling-reversibility", lambda r: rebuild(
            r, self.review_index,
            lambda c: c["reversibility"].__setitem__(
                "supersedes", ["rec:v1:" + "0" * 64])),
            "dangling-reference"))
        cases.append(("duplicate-definition", lambda r: rebuild(
            r, self.observation_index + 1 if self.observation_index + 1 < len(r) else 0,
            lambda c: c.__setitem__(
                "defines", copy.deepcopy(r[self.observation_index]["content"]["defines"]))),
            "duplicate-definition"))
        cases.append(("projection-without-metadata", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["privacy"].__setitem__("classification", "public-projection")),
            "missing-projection-metadata"))
        for name, builder, code in cases:
            with self.subTest(name=name):
                self.assert_records_fail(builder(copy.deepcopy(self.base)), code)

    def test_multiple_active_supersessions_rejected(self):
        original_review = self.base[self.review_index]
        target_id = original_review["content"]["reversibility"]["supersedes"][0]
        review = copy.deepcopy(original_review)
        review["content"]["rationale_codes"] = ["second-active-correction"]
        review["content"]["reversibility"] = {
            "supersedes": [target_id], "retracts": []}
        review["content"]["target_record_ids"] = [target_id]
        duplicate = w3_evidence.make_record("ReviewRecord", review["content"])
        records = copy.deepcopy(self.base) + [duplicate]
        self.assert_records_fail(records, "multiple-active-supersessions")

    def test_negative_envelope_and_bundle_structure_corpus(self):
        def canonical(record):
            return w3_verifier.canonical_bytes(record) + b"\n"

        base_record = self.base[0]
        cases = []
        wrong_schema = copy.deepcopy(base_record)
        wrong_schema["schema"] = "geocities.other"
        cases.append(("wrong-schema", [canonical(wrong_schema)], "unsupported-record-schema"))
        major = copy.deepcopy(base_record)
        major["schema_version"] = "2.0"
        cases.append(("major", [canonical(major)], "unsupported-schema-major"))
        wrong_type = copy.deepcopy(base_record)
        wrong_type["record_type"] = "MysteryRecord"
        cases.append(("type", [canonical(wrong_type)], "unsupported-record-type"))
        bad_id = copy.deepcopy(base_record)
        bad_id["record_id"] = "bad"
        cases.append(("id", [canonical(bad_id)], "invalid-record-id"))
        tampered = copy.deepcopy(base_record)
        tampered["content"]["status"] = "inferred"
        cases.append(("tampered-body", [canonical(tampered)], "record-id-mismatch"))
        cases.append(("noncanonical", [
            (json.dumps(base_record, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
        ], "noncanonical-record-json"))
        cases.append(("duplicate", [canonical(base_record), canonical(base_record)],
                      "duplicate-record-id"))
        ordered = sorted(self.base, key=lambda item: item["record_id"])
        cases.append(("unsorted", [canonical(ordered[1]), canonical(ordered[0])],
                      "records-not-canonically-sorted"))
        cases.append(("truncated", [canonical(base_record)[:-1]],
                      "truncated-or-empty-records-jsonl"))
        cases.append(("empty", [b"\n"], "truncated-or-empty-records-jsonl"))
        cases.append(("malformed", [b'{"schema":\n'], "malformed-record-json"))
        for name, lines, code in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                bundle = raw_bundle(Path(tmp) / "bundle", lines)
                with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                    w3_verifier.verify_bundle(bundle)
                self.assertIn(code, str(caught.exception))

        with tempfile.TemporaryDirectory() as tmp:
            ordered_records = sorted(self.base, key=lambda item: item["record_id"])
            good_lines = [canonical(record) for record in ordered_records]
            with self.subTest(name="root-mismatch"):
                bundle = raw_bundle(Path(tmp) / "root", good_lines, root="0" * 64)
                with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                    w3_verifier.verify_bundle(bundle)
                self.assertIn("record-root-mismatch", str(caught.exception))
            with self.subTest(name="count-mismatch"):
                bundle = raw_bundle(Path(tmp) / "count", good_lines, count=len(good_lines) + 1)
                with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                    w3_verifier.verify_bundle(bundle)
                self.assertIn("record-count-mismatch", str(caught.exception))
            with self.subTest(name="noncanonical-manifest"):
                bundle = raw_bundle(
                    Path(tmp) / "manifest", good_lines,
                    raw_manifest=(json.dumps({
                        "bundle_schema": "geocities.evidence.bundle", "bundle_version": "1.0",
                        "record_schema": "geocities.evidence.record",
                        "record_schema_version": "1.0",
                        "record_count": len(good_lines),
                        "record_root_sha256": sha256(b"".join(good_lines)).hexdigest(),
                    }, indent=2) + "\n").encode())
                with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                    w3_verifier.verify_bundle(bundle)
                self.assertIn("noncanonical-bundle-manifest", str(caught.exception))

    def test_privacy_projection_negative_cases(self):
        with self.assertRaises(w3_verifier.VerificationFailure) as caught:
            w3_verifier.verify_bundle(FIXTURES / "projection-source", public_only=True)
        self.assertIn("private-record-in-public-bundle", str(caught.exception))
        with self.assertRaises(w3_verifier.VerificationFailure) as caught:
            w3_verifier.verify_bundle(
                FIXTURES / "projection-public", public_only=True,
                source_bundle=FIXTURES / "golden")
        self.assertIn("projection-source-root-mismatch", str(caught.exception))
        with tempfile.TemporaryDirectory() as tmp:
            public_records = [
                json.loads(line) for line in (
                    FIXTURES / "projection-public" / "records.jsonl").read_text().splitlines()
            ]
            public_manifest = json.loads(
                (FIXTURES / "projection-public" / "manifest.json").read_text())
            mutated = copy.deepcopy(public_records)
            mutated[0]["content"]["original_reference"] = {
                "encoding": "hex", "bytes_hex": "41", "raw_bytes_available": False,
                "source_encoding": "utf-8",
            }
            mutated[0] = w3_evidence.make_record(
                mutated[0]["record_type"], mutated[0]["content"])
            bundle = Path(tmp) / "incomplete"
            w3_evidence.write_bundle(
                mutated, bundle, projection=public_manifest["projection"])
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier.verify_bundle(bundle, public_only=True)
            self.assertIn("projection-redaction-incomplete", str(caught.exception))
            with self.subTest("unsupported-policy"):
                altered = copy.deepcopy(public_records)
                policy = w3_evidence.make_policy(
                    "geocities.public-projection", "1.0",
                    {"remove_paths": [], "target_classification": "public-projection"})
                altered[0]["content"]["projection"]["policy"] = policy
                altered[0] = w3_evidence.make_record(
                    altered[0]["record_type"], altered[0]["content"])
                bundle2 = Path(tmp) / "policy"
                w3_evidence.write_bundle(
                    altered, bundle2, projection=public_manifest["projection"])
                with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                    w3_verifier.verify_bundle(bundle2, public_only=True)
                self.assertIn("unsupported-projection-policy", str(caught.exception))

    def test_payload_store_positive_and_tamper(self):
        payload = b"synthetic W3 payload bytes"
        digest = sha256(payload).hexdigest()
        records = [copy.deepcopy(self.base[self.observation_index])]
        records = rebuild(
            records, 0,
            lambda c: c.__setitem__(
                "payload_identity", {"sha256": digest, "byte_length": len(payload)}))
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "bundle"
            w3_evidence.write_bundle(records, bundle)
            store = Path(tmp) / "payload-store"
            directory = store / "sha256" / digest[:2]
            directory.mkdir(parents=True)
            (directory / digest).write_bytes(payload)
            report = w3_verifier.verify_bundle(bundle, payload_store=store)
            self.assertEqual(report["payload_objects_verified"], 1)
            (directory / digest).write_bytes(b"tampered")
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier.verify_bundle(bundle, payload_store=store)
            self.assertIn("payload-fixity-mismatch", str(caught.exception))
            (directory / digest).unlink()
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier.verify_bundle(bundle, payload_store=store)
            self.assertIn("payload-object-missing", str(caught.exception))

    def test_cli_verify_reports_pass_and_emits_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            receipt = Path(tmp) / "receipt.json"
            completed = subprocess.run(
                [sys.executable, "-m", "geocities_rebuild.w3_verifier", "verify",
                 str(FIXTURES / "golden"), "--schema", str(SCHEMA), "--public",
                 "--emit-receipt", str(receipt)],
                cwd=str(ROOT), text=True, capture_output=True, check=False)
            self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
            report = json.loads(completed.stdout)
            self.assertEqual(report["result"], "PASS")
            self.assertTrue(receipt.is_file())
            record = json.loads(receipt.read_text())
            self.assertEqual(record["record_type"], "VerificationReceipt")
            self.assertEqual(record["content"]["result"], "PASS")


if __name__ == "__main__":
    unittest.main()
