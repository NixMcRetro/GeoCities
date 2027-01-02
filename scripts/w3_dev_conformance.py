#!/usr/bin/env python3
"""Development-only W3 conformance cross-check against available libraries.

This script is not part of the reconstructed service or CI dependency set. It
reports if maintained optional implementations are absent rather than installing
them. It validates all public/synthetic W3 records with an installed JSON Schema
2020-12 validator when available and compares string canonicalisation with the
portable reference implementation.
"""
import importlib.metadata
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from geocities_rebuild import w3_evidence, w3_verifier  # noqa: E402


def version(name):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def main():
    report = {
        "jsonschema_version": version("jsonschema"),
        "rfc8785_version": version("rfc8785"),
        "canonical_vectors": 0,
        "schema_validated_records": 0,
        "schema_source": "schemas/w3/evidence-record-v1.1.schema.json",
    }
    vectors = [
        None, True, False, 0, 1, -1, 2**53 - 1, -(2**53 - 1),
        "", "plain", 'a"b\\c\b\t\n\f\r\x00\x01\x1f/é\u2028',
        "\U00010000", "\ue000", [], {}, [1, "x", None],
        {"z": 1, "a": 2, "é": "unicode", "\U00010000": 3, "\ue000": 4},
    ]
    for value in vectors:
        left = w3_evidence.canonical_json_bytes(value)
        right = w3_verifier.canonical_bytes(value)
        if left != right:
            raise SystemExit(f"canonical mismatch: {value!r}")
        report["canonical_vectors"] += 1
    # Portable string escaping comparison (not a third-party package).
    for text in ("abc", 'a"b\\c', "line\nfeed", "café", "\u2028"):
        expected = json.dumps(text, ensure_ascii=False).encode("utf-8")
        if w3_evidence.canonical_json_bytes(text) != expected:
            raise SystemExit(f"portable string escaping mismatch: {text!r}")
    version_jsonschema = report["jsonschema_version"]
    if version_jsonschema:
        from jsonschema import Draft202012Validator
        schema = json.loads(
            (ROOT / report["schema_source"]).read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema)
        fixtures = [
            ROOT / "fixtures/w3/golden/records.jsonl",
            ROOT / "fixtures/w3/disclosure-source/records.jsonl",
            ROOT / "fixtures/w3/disclosure-public/records.jsonl",
            ROOT / "fixtures/w3/projection-source/records.jsonl",
            ROOT / "fixtures/w3/projection-public/records.jsonl",
        ]
        for fixture in fixtures:
            for line_no, line in enumerate(fixture.read_text(encoding="utf-8").splitlines(), 1):
                errors = list(validator.iter_errors(json.loads(line)))
                if errors:
                    raise SystemExit(f"{fixture}:{line_no}: {errors[0].message}")
                report["schema_validated_records"] += 1
    report["result"] = "PASS"
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
