"""Independent W3 verifier conformance, privacy, semantic and failure tests."""
import copy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from geocities_rebuild import w3_evidence, w3_verifier

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "fixtures" / "w3"
SCHEMA = ROOT / "schemas" / "w3" / "evidence-record-v1.1.schema.json"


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


def write_disclosure_with_receipt(path, records, manifest, receipt):
    ordered = sorted(records, key=lambda item: item["record_id"])
    data = b"".join(w3_verifier.canonical_bytes(item) + b"\n" for item in ordered)
    root = sha256(data).hexdigest()
    updated = copy.deepcopy(receipt)
    updated["public_record_count"] = len(ordered)
    updated["public_record_root_sha256"] = root
    updated["disclosure_id"] = "discl:v1:" + w3_evidence.hash_json({
        "kind": "disclosure-v1",
        "scope_id": updated["scope_id"],
        "policy_identity_sha256": updated["policy"]["identity_sha256"],
        "public_record_count": updated["public_record_count"],
        "public_record_root_sha256": root,
    })
    receipt_bytes = w3_evidence.canonical_json_bytes(updated) + b"\n"
    manifest_extra = {
        "record_schema_version": "1.1",
        "bundle_schema": manifest["bundle_schema"],
        "bundle_version": manifest["bundle_version"],
        "disclosure": {
            "scope_id": manifest["disclosure"]["scope_id"],
            "policy": manifest["disclosure"]["policy"],
            "receipt_sha256": sha256(receipt_bytes).hexdigest(),
        },
    }
    w3_evidence.write_bundle(
        ordered, path, manifest_extra=manifest_extra,
        extra_files={"disclosure-receipt.json": receipt_bytes})
    return updated


class W3VerifierTests(unittest.TestCase):
    def setUp(self):
        self.base = w3_evidence.synthetic_base_records()
        self.observation_index = record_at(
            self.base, lambda r: r["record_type"] == "ObservationRecord"
            and r["content"]["observation_kind"] == "occurrence")
        self.missing_index = record_at(
            self.base, lambda r: r["record_type"] == "ObservationRecord"
            and r["content"]["observation_kind"] == "missing-reference")
        self.date_index = record_at(
            self.base, lambda r: r["record_type"] == "ObservationRecord"
            and r["content"]["observation_kind"] == "temporal-claim")
        self.relationship_index = record_at(
            self.base, lambda r: r["record_type"] == "RelationshipRecord"
            and r["content"]["relationship"] == "conflicting-versions")
        self.temporal_relationship_index = record_at(
            self.base, lambda r: r["record_type"] == "RelationshipRecord"
            and r["content"]["relationship"] == "temporal-ambiguity")
        self.decision_index = record_at(
            self.base, lambda r: r["record_type"] == "DecisionRecord"
            and r["content"]["policy"]["identity_sha256"] == w3_evidence.DISPLAY_POLICY["identity_sha256"]
            and r["content"]["basis_record_ids"][0] ==
            next(rec["record_id"] for rec in self.base if rec["record_type"] == "ObservationRecord"
                 and rec["content"]["observation_kind"] == "missing-reference"))
        self.decision_initial_index = record_at(
            self.base, lambda r: r["record_type"] == "DecisionRecord"
            and r["content"]["outcome"] == "show-alternatives-refuse-selection"
            and r["content"]["status"] == "candidate-only")
        self.review_index = record_at(
            self.base, lambda r: r["record_type"] == "ReviewRecord"
            and r["content"]["verdict"] == "correct")
        self.review_retract_index = record_at(
            self.base, lambda r: r["record_type"] == "ReviewRecord"
            and r["content"]["verdict"] == "retract")
        self.receipt = w3_verifier.build_receipt_record({
            "result": "PASS", "bundle_root_sha256": "1" * 64,
            "record_count": 0,
            "checks": [{"name": "canonical-jsonl", "result": "PASS"}],
        }, classification="public-synthetic")
        self.base_with_receipt = copy.deepcopy(self.base) + [self.receipt]

    def assert_records_fail(self, records, code, **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "bundle"
            w3_evidence.write_bundle(records, bundle)
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier.verify_bundle(bundle, **kwargs)
            self.assertIn(code, str(caught.exception))

    def review_record(self, target_id, verdict):
        template = copy.deepcopy(self.base[self.review_index])
        content = template["content"]
        content["verdict"] = verdict
        content["target_record_ids"] = [target_id]
        content["subject_refs"] = [{"type": "record", "id": target_id}]
        content["rationale_codes"] = ["review-correction-recorded"]
        content["status"] = "observed"
        if verdict == "correct":
            content["reversibility"] = {"supersedes": [target_id], "retracts": []}
        elif verdict == "retract":
            content["reversibility"] = {"supersedes": [], "retracts": [target_id]}
        else:
            content["reversibility"] = {"supersedes": [], "retracts": []}
        return w3_evidence.make_record("ReviewRecord", content)

    def test_schema_document_acceptance_and_rejection(self):
        report = w3_verifier.verify_bundle(FIXTURES / "golden", schema_path=SCHEMA)
        self.assertEqual(report["result"], "PASS")
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad-schema.json"
            bad.write_text("{}\n")
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier.verify_bundle(FIXTURES / "golden", schema_path=bad)
            self.assertIn("invalid-schema-document", str(caught.exception))

    def test_additive_minor_schema_version_is_readable(self):
        first = copy.deepcopy(self.base[self.observation_index])
        records = [w3_evidence.make_record(first["record_type"], first["content"], "1.1")]
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "bundle"
            w3_evidence.write_bundle(records, bundle)
            report = w3_verifier.verify_bundle(bundle, schema_path=SCHEMA)
            self.assertEqual(report["result"], "PASS")

    def test_duplicate_json_keys_encoding_and_integer_boundaries(self):
        def canonical(record):
            return w3_verifier.canonical_bytes(record) + b"\n"

        base_record = self.base[self.observation_index]
        # Duplicate keys in a record line must fail before parsing loses data.
        text = w3_verifier.canonical_bytes(base_record).decode("utf-8")
        duplicate = text.replace('{"content":', '{"content":{},"content":', 1)
        with tempfile.TemporaryDirectory() as tmp:
            bundle = raw_bundle(Path(tmp) / "dup", [duplicate.encode() + b"\n"])
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier.verify_bundle(bundle)
            self.assertIn("duplicate-json-key", str(caught.exception))
        # Invalid UTF-8 and BOM are rejected.
        with tempfile.TemporaryDirectory() as tmp:
            bundle = raw_bundle(Path(tmp) / "utf8", [b"\xff\xfe\n"])
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier.verify_bundle(bundle)
            self.assertIn("invalid-utf8", str(caught.exception))
            bom = b"\xef\xbb\xbf" + canonical(base_record)
            bundle2 = raw_bundle(Path(tmp) / "bom", [bom])
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier.verify_bundle(bundle2)
            self.assertIn("malformed-json", str(caught.exception))
        # Duplicate keys in manifest are rejected strictly.
        with tempfile.TemporaryDirectory() as tmp:
            good = canonical(base_record)
            manifest_text = (
                '{"bundle_schema":"geocities.evidence.bundle","bundle_schema":"geocities.evidence.bundle",'
                '"bundle_version":"1.0","record_schema":"geocities.evidence.record",'
                '"record_schema_version":"1.0","record_count":1,'
                f'"record_root_sha256":"{sha256(good).hexdigest()}"}}\n')
            bundle = raw_bundle(Path(tmp) / "mdup", [good], raw_manifest=manifest_text.encode())
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier.verify_bundle(bundle)
            self.assertIn("duplicate-json-key", str(caught.exception))
        # Exact integer boundaries in extensions pass; out-of-range values fail.
        record = copy.deepcopy(self.base[self.observation_index])
        record["content"]["extensions"] = {
            "test:max": 2**53 - 1, "test:min": -(2**53 - 1),
            "test:nested": [True, None, "x", {"a": 1}],
        }
        record = w3_evidence.make_record("ObservationRecord", record["content"])
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "bounds"
            w3_evidence.write_bundle([record], bundle)
            self.assertEqual(w3_verifier.verify_bundle(bundle)["result"], "PASS")
            raw = w3_verifier.canonical_bytes(record).decode()
            injected = raw.replace('"status":"observed"',
                                   '"status":"observed","x":9007199254740992', 1)
            # Inject a syntactically valid out-of-range integer into raw canonical bytes
            # by replacing an extension value; the canonicaliser rejects it.
            injected = raw.replace('"test:max":9007199254740991',
                                   '"test:max":9007199254740992', 1)
            bundle2 = raw_bundle(Path(tmp) / "big", [injected.encode() + b"\n"])
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier.verify_bundle(bundle2)
            self.assertIn("integer-out-of-range", str(caught.exception))

    def test_negative_record_semantics_corpus(self):
        cases = []
        add = cases.append
        add(("unknown-field", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.__setitem__("unexpected", 1)), "unknown-content-field"))
        add(("missing-field", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.pop("privacy")), "missing-required-field"))
        add(("invalid-status", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.__setitem__("status", "maybe")), "invalid-status"))
        add(("invalid-tier", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.__setitem__("evidence_tier", "guess")), "invalid-evidence-tier"))
        add(("invalid-reason", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.__setitem__("reason_codes", ["Bad_Code"])), "invalid-reason-code"))
        add(("duplicate-reason", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.__setitem__("reason_codes", ["same", "same"])),
            "duplicate-reason-code"))
        add(("altered-rule", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["provenance"]["rule"].__setitem__("identity_sha256", "0" * 64)),
            "invalid-rule-identity"))
        add(("altered-policy", lambda r: rebuild(
            r, self.decision_index,
            lambda c: c["policy"].__setitem__("identity_sha256", "0" * 64)),
            "invalid-policy-identity"))
        add(("malformed-temporal", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["temporal"].update(
                start="2001-13-99T99:99:99Z", end="2001-13-99T99:99:99Z")),
            "malformed-temporal"))
        add(("temporal-bounds", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["temporal"].update(
                start="2002-01-01T00:00:00Z", end="2001-01-01T00:00:00Z")),
            "temporal-bounds-invalid"))
        add(("mtime-as-capture", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["temporal"].__setitem__("capture_time_claim", True)),
            "temporal-claim-kind-invalid"))
        add(("instant-timezone", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["temporal"].__setitem__("timezone_known", False)),
            "temporal-instant-without-timezone"))
        add(("malformed-original", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["original_reference"].__setitem__("bytes_hex", "abc")),
            "invalid-original-reference"))
        add(("invalid-resolution", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["resolution"].__setitem__("basis", "guessed")),
            "invalid-resolution"))
        add(("invalid-payload-identity", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["payload_identity"].__setitem__("sha256", "aa")),
            "invalid-payload-identity"))
        add(("dangling-record", lambda r: rebuild(
            r, self.decision_index,
            lambda c: c.__setitem__("basis_record_ids", ["rec:v1:" + "0" * 64])),
            "dangling-reference"))
        add(("dangling-occurrence", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.__setitem__(
                "subject_refs", [{"type": "occurrence", "id": "occ:v1:" + "0" * 64}])),
            "dangling-reference"))
        add(("dangling-reversibility", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["reversibility"].__setitem__(
                "supersedes", ["rec:v1:" + "0" * 64])),
            "dangling-reference"))
        add(("duplicate-definition", lambda r: rebuild(
            r, self.observation_index + 1,
            lambda c: c.__setitem__(
                "defines", copy.deepcopy(r[self.observation_index]["content"]["defines"]))),
            "duplicate-definition"))
        add(("deprecated-projection", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c["privacy"].__setitem__("classification", "public-projection")),
            "deprecated-unsafe-public-projection"))
        for name, builder, code in cases:
            with self.subTest(name=name):
                self.assert_records_fail(builder(copy.deepcopy(self.base)), code)

    def test_semantic_family_status_and_claim_contradictions(self):
        cases = []
        add = cases.append
        add(("missing-observed", lambda r: rebuild(
            r, self.missing_index,
            lambda c: c.__setitem__("status", "observed")),
            "missing-reference-status-not-unresolved"))
        add(("missing-payload", lambda r: rebuild(
            r, self.missing_index,
            lambda c: c.__setitem__("payload_identity", {"sha256": "aa" * 32,
                                                          "byte_length": 1})),
            "missing-reference-has-payload"))
        add(("occurrence-unresolved", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.__setitem__("status", "unresolved")),
            "occurrence-status-incompatible"))
        add(("observation-policy-tier", lambda r: rebuild(
            r, self.observation_index,
            lambda c: c.__setitem__("evidence_tier", "policy-decision")),
            "observation-incompatible-evidence-tier"))
        add(("relationship-status", lambda r: rebuild(
            r, self.relationship_index,
            lambda c: c.__setitem__("status", "candidate-only")),
            "relationship-status-incompatible"))
        add(("relationship-tier", lambda r: rebuild(
            r, self.relationship_index,
            lambda c: c.__setitem__("evidence_tier", "layer-5-probable-intended-resource")),
            "relationship-tier-incompatible"))
        add(("conflict-no-alternatives", lambda r: rebuild(
            r, self.relationship_index,
            lambda c: c.pop("alternatives")),
            "relationship-alternatives-missing"))
        add(("temporal-ambiguity-no-temporal", lambda r: rebuild(
            r, self.temporal_relationship_index,
            lambda c: c.pop("temporal")),
            "temporal-ambiguity-missing-temporal"))
        add(("decision-tier", lambda r: rebuild(
            r, self.decision_index,
            lambda c: c.__setitem__("evidence_tier", "layer-1-original-recorded-identity")),
            "decision-incompatible-evidence-tier"))
        add(("decision-outcome", lambda r: rebuild(
            r, self.decision_index,
            lambda c: c.__setitem__("outcome", "refuse-equivalence")),
            "decision-outcome-status-incompatible"))
        add(("decision-no-alternatives", lambda r: rebuild(
            r, self.decision_initial_index,
            lambda c: c.pop("alternatives")),
            "decision-alternatives-missing"))
        add(("review-verdict-links", lambda r: rebuild(
            r, self.review_index,
            lambda c: c["reversibility"].__setitem__("supersedes", [])),
            "review-verdict-reversibility-mismatch"))
        add(("review-status", lambda r: rebuild(
            r, self.review_index,
            lambda c: c.__setitem__("status", "refused")),
            "review-status-incompatible"))
        add(("receipt-status", lambda r: rebuild(
            r, len(self.base), lambda c: c.__setitem__("status", "refused")),
            "receipt-status-result-mismatch"))
        add(("receipt-pass-failed-check", lambda r: rebuild(
            r, len(self.base),
            lambda c: c["checks"][0].__setitem__("result", "FAIL")),
            "receipt-pass-with-failed-check"))
        add(("receipt-fail-no-check", lambda r: rebuild(
            r, len(self.base),
            lambda c: c.__setitem__("result", "FAIL")),
            "receipt-status-result-mismatch"))
        add(("receipt-duplicate-check", lambda r: rebuild(
            r, len(self.base),
            lambda c: c["checks"].append(copy.deepcopy(c["checks"][0]))),
            "duplicate-receipt-check-name"))
        add(("source-affine-reason", lambda r: rebuild(
            r, self.relationship_index,
            lambda c: c.update({
                "relationship": "source-affine-policy", "status": "inferred",
                "evidence_tier": "layer-5-probable-intended-resource",
                "reason_codes": ["inferred-without-policy"],
            })), "source-affine-policy-reason-missing"))
        add(("source-affine-promoted", lambda r: rebuild(
            r, self.relationship_index,
            lambda c: c.update({
                "relationship": "source-affine-policy", "status": "inferred",
                "evidence_tier": "layer-3-historical-alias-or-redirect",
                "reason_codes": ["source-affine-policy"],
            })), "relationship-tier-incompatible"))
        add(("manifest-raw-bytes", lambda r: rebuild(
            r, self.observation_index,
            lambda c: (c["provenance"]["source"].update(
                {"kind": "international_pilot_manifest_v1"}),
                c["original_reference"].__setitem__("raw_bytes_available", True))),
            "manifest-derived-string-claimed-raw-bytes"))
        for name, builder, code in cases:
            with self.subTest(name=name):
                self.assert_records_fail(builder(copy.deepcopy(self.base_with_receipt)), code)

    def test_decision_requires_non_decision_basis_and_graph_cycles_fail(self):
        missing_obs = copy.deepcopy(self.base[self.missing_index])
        decision = copy.deepcopy(self.base[self.decision_index])
        second_content = copy.deepcopy(decision["content"])
        second_content["basis_record_ids"] = [decision["record_id"]]
        second = w3_evidence.make_record("DecisionRecord", second_content)
        self.assert_records_fail([missing_obs, decision, second], "decision-insufficient-basis")
        with self.assertRaises(w3_verifier.VerificationFailure) as caught:
            w3_verifier._derive_reversibility_state(["A"], [("supersedes", "A", "A")])
        self.assertIn("reversibility-self-reference", str(caught.exception))
        with self.assertRaises(w3_verifier.VerificationFailure) as caught:
            w3_verifier._derive_reversibility_state(
                ["A", "B"], [("supersedes", "A", "B"), ("retracts", "B", "A")])
        self.assertIn("reversibility-cycle", str(caught.exception))

    def test_append_only_graph_active_source_semantics_and_order_independence(self):
        base = copy.deepcopy(self.base)
        b_index = record_at(base, lambda r: r["record_type"] == "DecisionRecord"
                            and r["content"]["outcome"] == "show-temporal-uncertainty")
        b_id = base[b_index]["record_id"]
        A = self.review_record(b_id, "correct")
        C = self.review_record(A["record_id"], "retract")
        D = self.review_record(C["record_id"], "retract")
        # A corrects B, C retracts A: C active, A inactive, B restored active.
        with tempfile.TemporaryDirectory() as tmp:
            one = Path(tmp) / "one"
            w3_evidence.write_bundle(base + [A, C], one)
            report = w3_verifier.verify_bundle(one)
            self.assertEqual(report["result"], "PASS")
            self.assertEqual(report["reversibility"], {
                "superseded": 1, "retracted": 2, "active": 16})
            # Same records in a different input order produce the same root and state.
            two = Path(tmp) / "two"
            w3_evidence.write_bundle(list(reversed(base + [A, C])), two)
            self.assertEqual((one / "records.jsonl").read_bytes(),
                             (two / "records.jsonl").read_bytes())
            # D retracts C: C inactive, A active again, B retired by A; D active.
            three = Path(tmp) / "three"
            w3_evidence.write_bundle(base + [A, C, D], three)
            report3 = w3_verifier.verify_bundle(three)
            self.assertEqual(report3["result"], "PASS")
            self.assertEqual(report3["reversibility"], {
                "superseded": 2, "retracted": 2, "active": 16})
            # Direct graph checks cover self-reference and cycles that cannot be
            # constructed as valid SHA-256 fixed points in an ordinary record.
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier._derive_reversibility_state(["A"], [("supersedes", "A", "A")])
            self.assertIn("reversibility-self-reference", str(caught.exception))
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier._derive_reversibility_state(
                    ["A", "B"], [("supersedes", "A", "B"), ("retracts", "B", "A")])
            self.assertIn("reversibility-cycle", str(caught.exception))

    def test_competing_active_corrections_and_contradictory_verdicts(self):
        b = self.base[self.decision_initial_index]["record_id"]
        first = self.review_record(b, "correct")
        second = self.review_record(b, "correct")
        second["content"]["rationale_codes"] = ["review-correction-recorded"]
        # Ensure distinct IDs despite identical semantics by changing reviewer limitations.
        second["content"]["reviewer"]["limitations"] = "second active correction"
        second = w3_evidence.make_record("ReviewRecord", second["content"])
        # The base already has an active correction of decision_initial, so any
        # additional active correction creates competing active replacements.
        self.assert_records_fail(self.base + [first], "multiple-active-supersessions")
        retract = self.review_record(b, "retract")
        self.assert_records_fail(self.base + [retract], "multiple-active-supersessions")
        # Active confirm and active retract on different targets do not conflict;
        # adding a confirm on the already-retracted relationship conflicts.
        rel_target = next(r["record_id"] for r in self.base
                          if r["record_type"] == "RelationshipRecord"
                          and r["content"]["relationship"] == "contextual-candidate")
        confirm = self.review_record(rel_target, "confirm")
        self.assert_records_fail(self.base + [confirm],
                                 "contradictory-active-review-verdicts")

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
        cases.append(("malformed", [b'{"schema":\n'], "malformed-json"))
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
            with self.subTest(name="record-too-large"):
                bundle = raw_bundle(Path(tmp) / "large", [canonical(base_record)])
                with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                    w3_verifier.verify_bundle(bundle, max_record_bytes=10)
                self.assertIn("record-too-large", str(caught.exception))

    def test_public_disclosure_privacy_injection_and_audit_rejections(self):
        public_dir = FIXTURES / "disclosure-public"
        report = w3_verifier.verify_bundle(public_dir, schema_path=SCHEMA, public_only=True)
        self.assertTrue(report["disclosure_verified"])
        public_records = [json.loads(line) for line in
                          (public_dir / "records.jsonl").read_text().splitlines()]
        manifest = json.loads((public_dir / "manifest.json").read_text())
        receipt_obj = json.loads((public_dir / "disclosure-receipt.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            for name, mutator, code in [
                ("extra-private-field", lambda r: r["content"].__setitem__(
                    "original_reference", {"encoding": "hex", "bytes_hex": "41",
                                           "raw_bytes_available": False,
                                           "source_encoding": "utf-8"}),
                 "public-disclosure-field-not-allowed"),
                ("private-reason", lambda r: r["content"].__setitem__(
                    "reason_codes", ["SYNTHETIC-PRIVATE-REASON"]),
                 "invalid-reason-code"),
                ("allowed-field-private-code", lambda r: r["content"].__setitem__(
                    "reason_codes", ["synthetic-private-reason"]),
                 "public-disclosure-reason-code-not-allowed"),
                ("altered-provenance", lambda r: r["content"]["provenance"]["producer"].__setitem__(
                    "id", "SYNTHETIC-PRIVATE-PRODUCER"), "public-disclosure-provenance-not-fixed"),
                ("bad-classification", lambda r: r["content"]["privacy"].__setitem__(
                    "classification", "private"), "public-disclosure-record-not-public"),
            ]:
                mutated = copy.deepcopy(public_records)
                target = next(r for r in mutated if r["record_type"] == "ObservationRecord")
                index = mutated.index(target)
                mutator(target)
                mutated[index] = w3_evidence.make_record(
                    target["record_type"], target["content"], target["schema_version"])
                bundle = Path(tmp) / name
                write_disclosure_with_receipt(bundle, mutated, manifest, receipt_obj)
                with self.subTest(name=name):
                    with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                        w3_verifier.verify_bundle(bundle, public_only=True)
                    self.assertIn(code, str(caught.exception))
            # Tampered public receipt fails its manifest pin before trusting contents.
            bad_dir = Path(tmp) / "bad-receipt"
            receipt_copy = copy.deepcopy(receipt_obj)
            receipt_copy["statement"] = "tampered"
            tampered_receipt = w3_verifier.canonical_bytes(receipt_copy) + b"\n"
            w3_evidence.write_bundle(
                public_records, bad_dir,
                manifest_extra={"record_schema_version": "1.1",
                                **{k: copy.deepcopy(manifest[k]) for k in
                                   ("bundle_schema", "bundle_version", "disclosure")}},
                extra_files={"disclosure-receipt.json": tampered_receipt})
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier.verify_bundle(bad_dir, public_only=True)
            self.assertIn("disclosure-receipt-hash-mismatch", str(caught.exception))
            # Audit mapping mismatch is rejected by the private audit verifier.
            source = Path(tmp) / "source"
            public = Path(tmp) / "public"
            audit = Path(tmp) / "audit.json"
            w3_evidence.write_bundle(w3_evidence.synthetic_disclosure_source_records(), source)
            w3_evidence.build_public_disclosure(
                source, public, scope_seed_hex="a5" * 32, private_audit_path=audit)
            audit_obj = json.loads(audit.read_text())
            audit_obj["record_mapping"] = audit_obj["record_mapping"][:-1]
            bad_audit = Path(tmp) / "bad-audit.json"
            bad_audit.write_bytes(w3_verifier.canonical_bytes(audit_obj) + b"\n")
            with self.assertRaises(w3_verifier.VerificationFailure) as caught:
                w3_verifier.verify_disclosure_audit(source, public, bad_audit)
            self.assertIn("invalid-audit-record-mapping", str(caught.exception))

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
