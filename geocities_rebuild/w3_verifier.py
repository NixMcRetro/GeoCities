"""Independent research-only verifier for W3 evidence bundles.

This module deliberately does not import the producer or adapter modules. It
implements its own canonical JSON profile, record validation, bundle
integrity checks, cross-record reference resolution, reversible-state checks,
privacy-projection replay and a streaming SQLite-backed reference index.
It is not used by production reconstruction or browsing.
"""

from __future__ import annotations

import argparse
import copy
from datetime import date, datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile

SCHEMA_ID = "geocities.evidence.record"
SCHEMA_VERSION = "1.0"
BUNDLE_SCHEMA = "geocities.evidence.bundle"
BUNDLE_VERSION = "1.0"
SCHEMA_DRAFT = "https://json-schema.org/draft/2020-12/schema"
RECORD_TYPES = (
    "ObservationRecord", "RelationshipRecord", "DecisionRecord",
    "ReviewRecord", "VerificationReceipt",
)
STATUSES = {
    "observed", "candidate-only", "unresolved", "ambiguous", "conflicting",
    "inferred", "refused", "verified-exact", "verified-byte-identical",
    "verified-context",
}
EVIDENCE_TIERS = {
    "layer-1-original-recorded-identity", "layer-2-standards-resolution",
    "layer-3-historical-alias-or-redirect", "layer-4-byte-identical-content",
    "layer-5-probable-intended-resource", "layer-6-ambiguous-or-unresolved",
    "policy-decision", "review-adjudication", "verification-receipt",
}
PRIVACY_CLASSES = {"public", "public-synthetic", "private", "private-synthetic", "public-projection"}
RELATIONSHIPS = {
    "reference-unresolved", "conflicting-versions", "contextual-candidate",
    "temporal-ambiguity", "source-affine-policy", "case-variant-candidate",
}
OUTCOMES = {
    "preserve-unresolved", "preserve-conflict", "preserve-ambiguity",
    "show-alternatives-refuse-selection", "refuse-equivalence",
    "display-exact-capture", "display-byte-identical", "defer",
    "show-temporal-uncertainty",
}
VERDICTS = {"confirm", "correct", "retract", "refuse"}
OBSERVATION_KINDS = {"occurrence", "missing-reference", "temporal-claim", "payload-observation"}
TEMPORAL_KINDS = {"archive-member-mtime", "authored-claim", "capture-evidence", "inferred-period", "unknown"}
TEMPORAL_PRECISIONS = {"instant", "day", "month", "year", "unknown"}
REVIEWER_KINDS = {"human", "independent", "automated"}
CONFIDENCE_CATEGORIES = {"not-assessed", "low", "medium", "high"}
MAX_CANONICAL_INTEGER = 2**53 - 1
HEX64 = set("0123456789abcdef")
REASON_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
EXTENSION_KEY_RE = re.compile(r"^[a-z][a-z0-9.-]*:[a-z0-9._-]+$")
RECORD_ID_RE = re.compile(r"^rec:v1:[0-9a-f]{64}$")
SCHEMA_VERSION_RE = re.compile(r"^1\.[0-9]+$")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
HEX_RE = re.compile(r"^(?:[0-9a-f]{2})*$")
YEAR_RE = re.compile(r"^\d{4}$")
MONTH_RE = re.compile(r"^\d{4}-\d{2}$")
DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
INSTANT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$")

PROJECTION_POLICY_PARAMETERS = {
    "remove_paths": [
        "/extensions",
        "/original_reference",
        "/payload_identity",
        "/provenance/source",
        "/resolution/resolved",
    ],
    "target_classification": "public-projection",
}


class VerificationFailure(ValueError):
    """A specific fail-closed verification failure."""


def fail(code: str, detail: str = ""):
    raise VerificationFailure(f"{code}: {detail}" if detail else code)


def canonical_bytes(value) -> bytes:
    """Independent restricted RFC 8785-style canonical JSON implementation."""
    chunks: list[bytes] = []

    def quote(text: str) -> bytes:
        try:
            text.encode("utf-8")
        except UnicodeError:
            fail("invalid-unicode-surrogate", text[:40])
        # Python's compact ensure_ascii=False string encoder matches the
        # ECMAScript/JCS escaping for our restricted scalar string domain.
        return json.dumps(text, ensure_ascii=False).encode("utf-8")

    def encode(item):
        if item is None:
            chunks.append(b"null")
        elif item is True:
            chunks.append(b"true")
        elif item is False:
            chunks.append(b"false")
        elif type(item) is int:
            if abs(item) > MAX_CANONICAL_INTEGER:
                fail("integer-out-of-range")
            chunks.append(str(item).encode("ascii"))
        elif isinstance(item, str):
            chunks.append(quote(item))
        elif isinstance(item, (list, tuple)):
            chunks.append(b"[")
            for index, child in enumerate(item):
                if index:
                    chunks.append(b",")
                encode(child)
            chunks.append(b"]")
        elif isinstance(item, dict):
            if any(not isinstance(key, str) for key in item):
                fail("non-string-object-key")
            keys = sorted(item, key=lambda key: key.encode("utf-16-be"))
            chunks.append(b"{")
            for index, key in enumerate(keys):
                if index:
                    chunks.append(b",")
                chunks.append(quote(key))
                chunks.append(b":")
                encode(item[key])
            chunks.append(b"}")
        else:
            fail("unsupported-json-type", type(item).__name__)

    encode(value)
    return b"".join(chunks)


def json_hash(value) -> str:
    return sha256(canonical_bytes(value)).hexdigest()


def _check_hash(value, code: str):
    if not isinstance(value, str) or not HASH_RE.fullmatch(value):
        fail(code)


def _check_bool(value, code: str):
    if type(value) is not bool:
        fail(code)


def _check_int(value, code: str, minimum: int = 0):
    if type(value) is not int or value < minimum:
        fail(code)


def _typed_ref_format(item: dict, code: str = "invalid-typed-reference"):
    if not isinstance(item, dict) or set(item) != {"type", "id"}:
        fail(code)
    ref_type, ref_id = item.get("type"), item.get("id")
    if not isinstance(ref_type, str) or not isinstance(ref_id, str):
        fail(code)
    if ref_type == "occurrence":
        if not re.fullmatch(r"occ:v1:[0-9a-f]{64}", ref_id):
            fail(code, "occurrence")
    elif ref_type == "reference":
        if not re.fullmatch(r"ref:v1:[0-9a-f]{64}", ref_id):
            fail(code, "reference")
    elif ref_type == "payload":
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", ref_id):
            fail(code, "payload")
    elif ref_type == "record":
        if not RECORD_ID_RE.fullmatch(ref_id):
            fail(code, "record")
    elif ref_type == "bundle":
        if not re.fullmatch(r"bundle:v1:[0-9a-f]{64}", ref_id):
            fail(code, "bundle")
    else:
        fail(code, "unknown-type")
    return ref_type, ref_id


def _validate_rule_or_policy(value: dict, kind: str, code: str):
    if not isinstance(value, dict):
        fail(code)
    if kind == "rule":
        expected = {"id", "version", "descriptor", "identity_sha256"}
    else:
        expected = {"id", "version", "parameters", "identity_sha256"}
    if set(value) != expected:
        fail(code, "fields")
    if not isinstance(value.get("id"), str) or not value["id"]:
        fail(code, "id")
    if not isinstance(value.get("version"), str) or not value["version"]:
        fail(code, "version")
    payload_key = "descriptor" if kind == "rule" else "parameters"
    if not isinstance(value.get(payload_key), dict):
        fail(code, payload_key)
    _check_hash(value.get("identity_sha256"), code + "-hash")
    body = {"id": value["id"], "version": value["version"], payload_key: value[payload_key]}
    if json_hash(body) != value["identity_sha256"]:
        fail(("invalid-rule-identity" if kind == "rule" else "invalid-policy-identity"))


def _validate_provenance(value):
    if not isinstance(value, dict) or not {"producer", "rule"} <= set(value) <= {
            "producer", "rule", "source", "migration"}:
        fail("invalid-provenance")
    producer = value["producer"]
    if not isinstance(producer, dict) or set(producer) != {"id", "version"}:
        fail("invalid-producer")
    if not isinstance(producer.get("id"), str) or not producer["id"]:
        fail("invalid-producer")
    if not isinstance(producer.get("version"), str) or not producer["version"]:
        fail("invalid-producer")
    _validate_rule_or_policy(value["rule"], "rule", "invalid-rule")
    if "source" in value:
        source = value["source"]
        if not isinstance(source, dict) or "kind" not in source or not set(source) <= {
                "kind", "source_archive_sha256", "member_ordinal", "manifest_record_id",
                "manifest_reference_id", "input_sha256", "locator"}:
            fail("invalid-provenance-source")
        if not isinstance(source.get("kind"), str) or not source["kind"]:
            fail("invalid-provenance-source")
        if "source_archive_sha256" in source:
            _check_hash(source["source_archive_sha256"], "invalid-source-archive-sha256")
        if "input_sha256" in source:
            _check_hash(source["input_sha256"], "invalid-source-input-sha256")
        for field in ("member_ordinal", "manifest_record_id", "manifest_reference_id"):
            if field in source:
                _check_int(source[field], "invalid-source-" + field)
        if "locator" in source and not isinstance(source["locator"], str):
            fail("invalid-source-locator")
    if "migration" in value:
        migration = value["migration"]
        if not isinstance(migration, dict) or set(migration) != {
                "from_schema_version", "source_record_id"}:
            fail("invalid-migration-provenance")
        if not isinstance(migration["from_schema_version"], str) or not migration["from_schema_version"]:
            fail("invalid-migration-provenance")
        if not isinstance(migration["source_record_id"], str) or not migration["source_record_id"]:
            fail("invalid-migration-provenance")


def _validate_original_reference(value):
    if not isinstance(value, dict) or set(value) != {
            "encoding", "bytes_hex", "raw_bytes_available", "source_encoding"}:
        fail("invalid-original-reference")
    if value["encoding"] != "hex":
        fail("invalid-original-reference")
    if not isinstance(value["bytes_hex"], str) or not HEX_RE.fullmatch(value["bytes_hex"]):
        fail("invalid-original-reference")
    _check_bool(value["raw_bytes_available"], "invalid-original-reference")
    if not isinstance(value["source_encoding"], str) or not value["source_encoding"]:
        fail("invalid-original-reference")


def _validate_resolution(value):
    if not isinstance(value, dict) or not {"basis"} <= set(value) <= {"basis", "resolved"}:
        fail("invalid-resolution")
    if value["basis"] not in {"manifest-recorded", "standards-compliant", "unresolved"}:
        fail("invalid-resolution")
    if "resolved" in value and not isinstance(value["resolved"], str):
        fail("invalid-resolution")


def _parse_temporal_value(text: str, precision: str):
    try:
        if precision == "year":
            if not YEAR_RE.fullmatch(text):
                fail("malformed-temporal")
            year = int(text)
            if not 1 <= year <= 9999:
                fail("malformed-temporal")
            return (year,)
        if precision == "month":
            if not MONTH_RE.fullmatch(text):
                fail("malformed-temporal")
            year, month = map(int, text.split("-"))
            if not 1 <= year <= 9999 or not 1 <= month <= 12:
                fail("malformed-temporal")
            return (year, month)
        if precision == "day":
            if not DAY_RE.fullmatch(text):
                fail("malformed-temporal")
            parsed = date.fromisoformat(text)
            return (parsed.year, parsed.month, parsed.day)
        if precision == "instant":
            if not INSTANT_RE.fullmatch(text):
                fail("malformed-temporal")
            normalized = text[:-1] + "+00:00" if text.endswith("Z") else text
            parsed = datetime.fromisoformat(normalized)
            if parsed.tzinfo is None:
                fail("malformed-temporal")
            return parsed.astimezone(timezone.utc)
    except ValueError as error:
        if isinstance(error, VerificationFailure):
            raise
        fail("malformed-temporal", text)
    fail("malformed-temporal", precision)


def _validate_temporal(value):
    if not isinstance(value, dict) or set(value) != {
            "kind", "start", "end", "precision", "timezone_known", "capture_time_claim"}:
        fail("invalid-temporal")
    if value["kind"] not in TEMPORAL_KINDS:
        fail("invalid-temporal-kind")
    if value["precision"] not in TEMPORAL_PRECISIONS:
        fail("invalid-temporal-precision")
    _check_bool(value["timezone_known"], "invalid-temporal-timezone")
    _check_bool(value["capture_time_claim"], "invalid-temporal-claim")
    if value["capture_time_claim"] and value["kind"] != "capture-evidence":
        fail("temporal-claim-kind-invalid")
    if value["kind"] == "archive-member-mtime" and value["capture_time_claim"]:
        fail("temporal-mtime-claim-invalid")
    if value["precision"] == "unknown":
        if value["start"] is not None or value["end"] is not None:
            fail("malformed-temporal")
        return
    if not isinstance(value["start"], str) or not isinstance(value["end"], str):
        fail("malformed-temporal")
    if value["precision"] == "instant" and not value["timezone_known"]:
        fail("temporal-instant-without-timezone")
    start = _parse_temporal_value(value["start"], value["precision"])
    end = _parse_temporal_value(value["end"], value["precision"])
    if start > end:
        fail("temporal-bounds-invalid")


def _validate_payload_identity(value):
    if not isinstance(value, dict) or not {"sha256", "byte_length"} <= set(value) <= {
            "sha256", "byte_length", "archive_digest"}:
        fail("invalid-payload-identity")
    _check_hash(value.get("sha256"), "invalid-payload-identity")
    _check_int(value.get("byte_length"), "invalid-payload-identity")
    if "archive_digest" in value and not isinstance(value["archive_digest"], str):
        fail("invalid-payload-identity")


def _validate_policy(value, code="invalid-policy"):
    _validate_rule_or_policy(value, "policy", code)


def _validate_typed_ref_list(value, code: str, *, nonempty: bool = False):
    if not isinstance(value, list) or (nonempty and not value):
        fail(code)
    return [_typed_ref_format(item, code) for item in value]


def _validate_manifest(path: Path):
    if path.is_symlink() or not path.is_file():
        fail("missing-bundle-manifest")
    raw = path.read_bytes()
    if not raw.endswith(b"\n"):
        fail("noncanonical-bundle-manifest")
    try:
        manifest = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        fail("invalid-bundle-manifest")
    if not isinstance(manifest, dict) or canonical_bytes(manifest) + b"\n" != raw:
        fail("noncanonical-bundle-manifest")
    allowed = {"bundle_schema", "bundle_version", "record_schema", "record_schema_version",
               "record_count", "record_root_sha256", "projection"}
    if not {"bundle_schema", "bundle_version", "record_schema", "record_schema_version",
            "record_count", "record_root_sha256"} <= set(manifest) <= allowed:
        fail("invalid-bundle-manifest", "fields")
    if manifest["bundle_schema"] != BUNDLE_SCHEMA or manifest["bundle_version"] != BUNDLE_VERSION:
        fail("unsupported-bundle-version")
    if manifest["record_schema"] != SCHEMA_ID:
        fail("unsupported-record-schema")
    if not isinstance(manifest["record_schema_version"], str) or not SCHEMA_VERSION_RE.fullmatch(
            manifest["record_schema_version"]):
        fail("unsupported-schema-major")
    _check_int(manifest["record_count"], "invalid-record-count")
    _check_hash(manifest["record_root_sha256"], "invalid-record-root")
    return manifest, raw


def _pointer_exists(content: dict, pointer: str) -> bool:
    if not pointer.startswith("/") or pointer == "/":
        fail("invalid-projection-pointer")
    parts = pointer[1:].split("/")
    current = content
    for part in parts:
        if not isinstance(current, dict) or part not in current:
            return False
        current = current[part]
    return True


def _delete_pointer(content: dict, pointer: str) -> bool:
    if not pointer.startswith("/") or pointer == "/":
        fail("invalid-projection-pointer")
    parts = pointer[1:].split("/")
    current = content
    for part in parts[:-1]:
        if not isinstance(current, dict) or part not in current:
            return False
        current = current[part]
    if isinstance(current, dict) and parts[-1] in current:
        del current[parts[-1]]
        return True
    return False


def _expected_projection_policy() -> dict:
    body = {"id": "geocities.public-projection", "version": "1.0",
            "parameters": copy.deepcopy(PROJECTION_POLICY_PARAMETERS)}
    body["identity_sha256"] = json_hash(body)
    return body


def _project_source_records(records: list[dict], policy: dict) -> list[dict]:
    by_id = {}
    for record in records:
        record_id = record.get("record_id")
        if record_id in by_id:
            fail("duplicate-source-record-id", str(record_id))
        if "projection" in record.get("content", {}):
            fail("source-bundle-already-projected", str(record_id))
        # Validate that source refs are closed before remapping them.
        if not isinstance(record.get("content"), dict):
            fail("invalid-source-record")
        by_id[record_id] = record
    cache: dict[str, dict] = {}
    visiting: set[str] = set()

    def refs_of(content: dict) -> set[str]:
        found: set[str] = set()
        reversibility = content.get("reversibility", {})
        for key in ("supersedes", "retracts"):
            found.update(reversibility.get(key, ()))
        for key in ("basis_record_ids", "target_record_ids"):
            found.update(content.get(key, ()))
        for key in ("subject_refs", "object_refs", "alternatives"):
            for item in content.get(key, ()):
                if isinstance(item, dict) and item.get("type") == "record":
                    found.add(item.get("id"))
        if any(not isinstance(item, str) or item not in by_id for item in found):
            fail("projection-source-record-reference-missing")
        return found

    def remap(content: dict, mapping: dict[str, str]) -> None:
        reversibility = content.get("reversibility", {})
        for key in ("supersedes", "retracts"):
            reversibility[key] = [mapping[item] for item in reversibility.get(key, ())]
        for key in ("basis_record_ids", "target_record_ids"):
            if key in content:
                content[key] = [mapping[item] for item in content[key]]
        for key in ("subject_refs", "object_refs", "alternatives"):
            for item in content.get(key, ()):
                if isinstance(item, dict) and item.get("type") == "record":
                    item["id"] = mapping[item["id"]]

    def one(record: dict) -> dict:
        record_id = record["record_id"]
        if record_id in cache:
            return cache[record_id]
        if record_id in visiting:
            fail("projection-reference-cycle", record_id)
        visiting.add(record_id)
        mapping = {}
        for target in sorted(refs_of(record["content"])):
            if target == record_id:
                fail("projection-self-reference", record_id)
            mapping[target] = one(by_id[target])["record_id"]
        content = copy.deepcopy(record["content"])
        redacted = []
        for pointer in policy["parameters"]["remove_paths"]:
            if _delete_pointer(content, pointer):
                redacted.append(pointer)
        remap(content, mapping)
        content["privacy"]["classification"] = policy["parameters"]["target_classification"]
        content["projection"] = {
            "policy": copy.deepcopy(policy),
            "source_record_id": record_id,
            "redacted_paths": sorted(redacted),
        }
        identity = {
            "schema": SCHEMA_ID,
            "schema_version": record["schema_version"],
            "record_type": record["record_type"],
            "content": content,
        }
        projected = {
            "schema": SCHEMA_ID,
            "schema_version": record["schema_version"],
            "record_type": record["record_type"],
            "record_id": "rec:v1:" + json_hash(identity),
            "content": content,
        }
        visiting.remove(record_id)
        cache[record_id] = projected
        return projected

    return [one(record) for record in records]


def _reject_private_keys(value, path=""):
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "locator" or key.startswith("private_"):
                fail("private-field-in-public-projection", f"{path}/{key}")
            _reject_private_keys(child, f"{path}/{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _reject_private_keys(child, f"{path}/{index}")


def verify_bundle(bundle_dir, *, schema_path=None, public_only: bool = False,
                  payload_store=None, source_bundle=None, work_dir=None) -> dict:
    bundle = Path(bundle_dir).resolve()
    manifest, manifest_raw = _validate_manifest(bundle / "manifest.json")
    records_path = bundle / "records.jsonl"
    if records_path.is_symlink() or not records_path.is_file():
        fail("missing-records-jsonl")
    schema_sha = None
    if schema_path is not None:
        schema_file = Path(schema_path)
        if schema_file.is_symlink() or not schema_file.is_file():
            fail("invalid-schema-document")
        schema_raw = schema_file.read_bytes()
        try:
            schema_doc = json.loads(schema_raw.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError):
            fail("invalid-schema-document")
        if (not isinstance(schema_doc, dict) or schema_doc.get("$schema") != SCHEMA_DRAFT
                or schema_doc.get("x-geocities-schema-version") != "1.0"):
            fail("invalid-schema-document")
        schema_sha = sha256(schema_raw).hexdigest()
    manifest_projection = manifest.get("projection")
    if manifest_projection is not None:
        if not isinstance(manifest_projection, dict) or set(manifest_projection) != {
                "policy", "source_bundle_root_sha256", "redacted_paths"}:
            fail("invalid-projection-manifest-metadata")
        _validate_policy(manifest_projection["policy"], "invalid-projection-policy")
        expected = _expected_projection_policy()
        if manifest_projection["policy"] != expected:
            fail("unsupported-projection-policy")
        _check_hash(manifest_projection["source_bundle_root_sha256"],
                    "invalid-projection-source-root")
        if manifest_projection["redacted_paths"] != sorted(expected["parameters"]["remove_paths"]):
            fail("invalid-projection-manifest-metadata")

    temporary = tempfile.TemporaryDirectory(dir=str(work_dir) if work_dir else None)
    db_path = Path(temporary.name) / "verify-index.sqlite"
    connection = sqlite3.connect(db_path)
    try:
        connection.execute("PRAGMA journal_mode=OFF")
        connection.execute("PRAGMA synchronous=OFF")
        connection.execute("PRAGMA temp_store=FILE")
        connection.execute("PRAGMA cache_size=-16384")
        connection.executescript("""
            CREATE TABLE records(record_id TEXT PRIMARY KEY, record_type TEXT, line_no INTEGER);
            CREATE TABLE definitions(ref_type TEXT, ref_id TEXT, owner TEXT,
                PRIMARY KEY(ref_type, ref_id));
            CREATE TABLE pending_refs(ref_type TEXT, ref_id TEXT, owner TEXT, role TEXT);
            CREATE TABLE edges(kind TEXT, source TEXT, target TEXT);
            CREATE TABLE payloads(digest TEXT PRIMARY KEY);
            CREATE TABLE public_projection_ids(record_id TEXT PRIMARY KEY, source_id TEXT);
            CREATE TABLE expected_projection_ids(record_id TEXT PRIMARY KEY, source_id TEXT);
        """)
        record_root = sha256()
        record_count = 0
        by_type = {name: 0 for name in RECORD_TYPES}
        status_counts: dict[str, int] = {}
        public_projection_count = 0
        public_seen = 0
        includes_private = False
        previous_id = None
        with records_path.open("rb") as stream:
            for raw_line in stream:
                record_count += 1
                if not raw_line.endswith(b"\n") or not raw_line.strip():
                    fail("truncated-or-empty-records-jsonl", str(record_count))
                record_root.update(raw_line)
                try:
                    record = json.loads(raw_line.decode("utf-8"))
                except (UnicodeError, json.JSONDecodeError):
                    fail("malformed-record-json", str(record_count))
                if not isinstance(record, dict):
                    fail("record-not-object", str(record_count))
                if set(record) != {"schema", "schema_version", "record_type", "record_id", "content"}:
                    fail("invalid-record-envelope", str(record_count))
                if record["schema"] != SCHEMA_ID:
                    fail("unsupported-record-schema")
                if not isinstance(record["schema_version"], str) or not SCHEMA_VERSION_RE.fullmatch(
                        record["schema_version"]):
                    fail("unsupported-schema-major", str(record.get("schema_version")))
                record_type = record["record_type"]
                if record_type not in RECORD_TYPES:
                    fail("unsupported-record-type", str(record_type))
                record_id = record["record_id"]
                if not isinstance(record_id, str) or not RECORD_ID_RE.fullmatch(record_id):
                    fail("invalid-record-id")
                content_bytes = canonical_bytes(record["content"])
                prefix = b'{"content":' + content_bytes
                identity_bytes = (
                    prefix + b',"record_type":' + canonical_bytes(record_type)
                    + b',"schema":' + canonical_bytes(SCHEMA_ID)
                    + b',"schema_version":' + canonical_bytes(record["schema_version"]) + b"}"
                )
                expected_full = (
                    prefix + b',"record_id":' + canonical_bytes(record_id)
                    + b',"record_type":' + canonical_bytes(record_type)
                    + b',"schema":' + canonical_bytes(SCHEMA_ID)
                    + b',"schema_version":' + canonical_bytes(record["schema_version"]) + b"}"
                )
                if expected_full + b"\n" != raw_line:
                    fail("noncanonical-record-json", str(record_count))
                expected_id = "rec:v1:" + sha256(identity_bytes).hexdigest()
                if record_id != expected_id:
                    fail("record-id-mismatch", record_id)
                if previous_id is not None and record_id == previous_id:
                    fail("duplicate-record-id", record_id)
                if previous_id is not None and record_id < previous_id:
                    fail("records-not-canonically-sorted", record_id)
                previous_id = record_id
                content = record["content"]
                if not isinstance(content, dict):
                    fail("invalid-record-content")
                _validate_content(record, connection)
                classification = content["privacy"]["classification"]
                if classification in ("private", "private-synthetic"):
                    includes_private = True
                    if public_only:
                        fail("private-record-in-public-bundle", record_id)
                elif classification in ("public", "public-synthetic"):
                    public_seen += 1
                elif classification == "public-projection":
                    public_projection_count += 1
                    public_seen += 1
                    projection = content.get("projection")
                    connection.execute(
                        "INSERT INTO public_projection_ids(record_id, source_id) VALUES(?,?)",
                        (record_id, projection["source_record_id"]),
                    )
                try:
                    connection.execute(
                        "INSERT INTO records(record_id, record_type, line_no) VALUES(?,?,?)",
                        (record_id, record_type, record_count),
                    )
                except sqlite3.IntegrityError:
                    fail("duplicate-record-id", record_id)
                by_type[record_type] += 1
                status = content["status"]
                status_counts[status] = status_counts.get(status, 0) + 1
        actual_root = record_root.hexdigest()
        if actual_root != manifest["record_root_sha256"]:
            fail("record-root-mismatch")
        if record_count != manifest["record_count"]:
            fail("record-count-mismatch")
        if previous_id is None and manifest["record_count"] == 0:
            pass
        if public_only and includes_private:
            fail("private-record-in-public-bundle")
        if manifest_projection is not None:
            if public_projection_count != record_count:
                fail("projection-record-set-mismatch")
            if any(by_type.get("ObservationRecord", 0) == 0 and record_count > 0 for _ in (0,)):
                pass
        elif public_projection_count:
            fail("missing-projection-manifest-metadata")
        # Resolve record and definition references.
        row = connection.execute("""
            SELECT p.owner, p.ref_type, p.ref_id FROM pending_refs p
            LEFT JOIN records r ON p.ref_type='record' AND r.record_id=p.ref_id
            LEFT JOIN definitions d ON p.ref_type IN ('occurrence','reference')
                AND d.ref_type=p.ref_type AND d.ref_id=p.ref_id
            WHERE (p.ref_type='record' AND r.record_id IS NULL)
               OR (p.ref_type IN ('occurrence','reference') AND d.ref_id IS NULL)
            LIMIT 1
        """).fetchone()
        if row:
            fail("dangling-reference", f"{row[1]} {row[2]} from {row[0]}")
        # Check reversibility graph acyclicity and active branching.
        edges = connection.execute("SELECT kind, source, target FROM edges").fetchall()
        superseded = {target for kind, _, target in edges if kind == "supersedes"}
        retracted = {target for kind, _, target in edges if kind == "retracts"}
        outgoing: dict[str, list[str]] = {}
        incoming: dict[str, list[str]] = {}
        for _, source, target in edges:
            outgoing.setdefault(source, []).append(target)
            incoming.setdefault(target, []).append(source)
            if source == target:
                fail("reversibility-self-reference", source)
        visiting, visited = set(), set()

        def visit(node):
            if node in visiting:
                fail("reversibility-cycle", node)
            if node in visited:
                return
            visiting.add(node)
            for child in outgoing.get(node, ()):
                visit(child)
            visiting.remove(node)
            visited.add(node)

        for node in list(outgoing):
            visit(node)
        retired = superseded | retracted
        for target, sources in incoming.items():
            active_children = [source for source in sources if source not in retired]
            if len(active_children) > 1:
                fail("multiple-active-supersessions", target)
        # Payload store verification (optional).
        payload_objects_verified = 0
        if payload_store is not None:
            store = Path(payload_store)
            for (digest,) in connection.execute("SELECT digest FROM payloads ORDER BY digest"):
                object_path = store / "sha256" / digest[:2] / digest
                if object_path.is_symlink() or not object_path.is_file():
                    fail("payload-object-missing", digest)
                hasher = sha256()
                with object_path.open("rb") as object_stream:
                    while chunk := object_stream.read(1 << 20):
                        hasher.update(chunk)
                if hasher.hexdigest() != digest:
                    fail("payload-fixity-mismatch", digest)
                payload_objects_verified += 1
        # Projection replay with the private source bundle, if supplied.
        projection_verified = False
        source_root_checked = None
        if source_bundle is not None:
            if manifest_projection is None:
                fail("missing-projection-manifest-metadata")
            source_report = verify_bundle(
                source_bundle, schema_path=schema_path, public_only=False,
                payload_store=None, source_bundle=None, work_dir=work_dir,
            )
            source_root_checked = source_report["bundle_root_sha256"]
            if source_root_checked != manifest_projection["source_bundle_root_sha256"]:
                fail("projection-source-root-mismatch")
            policy = _expected_projection_policy()
            source_records_path = Path(source_bundle).resolve() / "records.jsonl"
            source_manifest, _ = _validate_manifest(Path(source_bundle).resolve() / "manifest.json")
            if source_manifest["record_count"] != manifest["record_count"]:
                fail("projection-record-set-mismatch")
            source_records = []
            with source_records_path.open("rb") as source_stream:
                for line in source_stream:
                    source_records.append(json.loads(line.decode("utf-8")))
            projected_records = _project_source_records(source_records, policy)
            expected_count = 0
            for source_record, projected in zip(source_records, projected_records):
                expected_count += 1
                try:
                    connection.execute(
                        "INSERT INTO expected_projection_ids(record_id, source_id) VALUES(?,?)",
                        (projected["record_id"], source_record["record_id"]),
                    )
                except sqlite3.IntegrityError:
                    fail("projection-expected-duplicate-id")
            if expected_count != record_count:
                fail("projection-record-set-mismatch")
            mismatch = connection.execute("""
                SELECT p.record_id FROM public_projection_ids p
                LEFT JOIN expected_projection_ids e ON p.record_id=e.record_id
                    AND p.source_id=e.source_id
                WHERE e.record_id IS NULL LIMIT 1
            """).fetchone()
            if mismatch:
                fail("projection-replay-mismatch", mismatch[0])
            missing = connection.execute("""
                SELECT e.record_id FROM expected_projection_ids e
                LEFT JOIN public_projection_ids p ON p.record_id=e.record_id
                WHERE p.record_id IS NULL LIMIT 1
            """).fetchone()
            if missing:
                fail("projection-replay-mismatch", missing[0])
            projection_verified = True
        checks = [
            {"name": "canonical-jsonl", "result": "PASS"},
            {"name": "record-identities", "result": "PASS"},
            {"name": "cross-record-references", "result": "PASS"},
            {"name": "reversibility-graph", "result": "PASS"},
            {"name": "record-family-semantics", "result": "PASS"},
        ]
        if public_only:
            checks.append({"name": "public-privacy-boundary", "result": "PASS"})
        if manifest_projection is not None:
            checks.append({"name": "projection-metadata", "result": "PASS"})
        if source_bundle is not None:
            checks.append({"name": "projection-replay", "result": "PASS"})
        if payload_store is not None:
            checks.append({"name": "payload-store-fixity", "result": "PASS"})
        report = {
            "result": "PASS",
            "bundle_root_sha256": actual_root,
            "record_count": record_count,
            "record_types": by_type,
            "status_counts": dict(sorted(status_counts.items())),
            "reversibility": {
                "superseded": len(superseded),
                "retracted": len(retracted),
                "active": record_count - len(retired),
            },
            "public_only": bool(public_only),
            "public_projection_records": public_projection_count,
            "projection_present": manifest_projection is not None,
            "projection_verified": projection_verified,
            "projection_source_root_sha256": source_root_checked,
            "payload_objects_verified": payload_objects_verified,
            "schema_sha256": schema_sha,
            "manifest_sha256": sha256(manifest_raw).hexdigest(),
            "checks": checks,
        }
        return report
    finally:
        connection.close()
        temporary.cleanup()


def _validate_content(record: dict, connection: sqlite3.Connection):
    record_type = record["record_type"]
    record_id = record["record_id"]
    content = record["content"]
    common_allowed = {
        "status", "evidence_tier", "reason_codes", "provenance", "privacy",
        "reversibility", "defines", "subject_refs", "object_refs", "alternatives",
        "original_reference", "resolution", "payload_identity", "temporal",
        "projection", "extensions",
    }
    extra = {
        "ObservationRecord": {"observation_kind"},
        "RelationshipRecord": {"relationship", "basis_record_ids"},
        "DecisionRecord": {"policy", "outcome", "basis_record_ids"},
        "ReviewRecord": {"reviewer", "verdict", "target_record_ids",
                         "rationale_codes", "confidence_category"},
        "VerificationReceipt": {"verifier", "result", "input_bundle_root_sha256",
                                "checks", "record_count"},
    }[record_type]
    if not isinstance(content, dict):
        fail("invalid-record-content")
    unknown = set(content) - (common_allowed | extra)
    if unknown:
        fail("unknown-content-field", ",".join(sorted(unknown)))
    required = {"status", "evidence_tier", "reason_codes", "provenance", "privacy",
                "reversibility", "defines", "subject_refs"} | extra
    if not required <= set(content):
        fail("missing-required-field", ",".join(sorted(required - set(content))))
    if content["status"] not in STATUSES:
        fail("invalid-status")
    if content["evidence_tier"] not in EVIDENCE_TIERS:
        fail("invalid-evidence-tier")
    reasons = content["reason_codes"]
    if not isinstance(reasons, list) or not reasons:
        fail("invalid-reason-codes")
    if len(set(reasons)) != len(reasons):
        fail("duplicate-reason-code")
    for reason in reasons:
        if not isinstance(reason, str) or not REASON_RE.fullmatch(reason):
            fail("invalid-reason-code", str(reason))
    _validate_provenance(content["provenance"])
    privacy = content["privacy"]
    if not isinstance(privacy, dict) or set(privacy) != {"classification"}:
        fail("invalid-privacy")
    if privacy["classification"] not in PRIVACY_CLASSES:
        fail("invalid-privacy-classification")
    reversibility = content["reversibility"]
    if not isinstance(reversibility, dict) or set(reversibility) != {"supersedes", "retracts"}:
        fail("invalid-reversibility")
    for key in ("supersedes", "retracts"):
        values = reversibility[key]
        if not isinstance(values, list) or len(set(values)) != len(values):
            fail("invalid-reversibility")
        for target in values:
            if not isinstance(target, str) or not RECORD_ID_RE.fullmatch(target):
                fail("invalid-reversibility")
            connection.execute("INSERT INTO pending_refs VALUES('record',?,?,?)",
                               (target, record_id, "reversibility"))
            connection.execute("INSERT INTO edges VALUES(?,?,?)", (key, record_id, target))
    defines = content["defines"]
    if not isinstance(defines, list):
        fail("invalid-defines")
    for item in defines:
        ref_type, ref_id = _typed_ref_format(item, "invalid-defines")
        if ref_type not in ("occurrence", "reference"):
            fail("invalid-defines")
        try:
            connection.execute("INSERT INTO definitions VALUES(?,?,?)",
                               (ref_type, ref_id, record_id))
        except sqlite3.IntegrityError:
            fail("duplicate-definition", ref_id)
    subject_refs = _validate_typed_ref_list(content["subject_refs"], "invalid-subject-refs", nonempty=True)
    _register_refs(subject_refs, record_id, "subject_refs", connection)
    for key in ("object_refs", "alternatives"):
        if key in content:
            refs = _validate_typed_ref_list(content[key], "invalid-" + key)
            _register_refs(refs, record_id, key, connection)
    if "original_reference" in content:
        _validate_original_reference(content["original_reference"])
    if "resolution" in content:
        _validate_resolution(content["resolution"])
    if "payload_identity" in content:
        _validate_payload_identity(content["payload_identity"])
        connection.execute("INSERT OR IGNORE INTO payloads VALUES(?)",
                           (content["payload_identity"]["sha256"],))
    if "temporal" in content:
        _validate_temporal(content["temporal"])
    if "extensions" in content:
        extensions = content["extensions"]
        if not isinstance(extensions, dict):
            fail("invalid-extensions")
        for key in extensions:
            if not isinstance(key, str) or not EXTENSION_KEY_RE.fullmatch(key):
                fail("invalid-extension-key", str(key))
    if "projection" in content:
        _validate_projection(content, record_id, connection)
    classification = content["privacy"]["classification"]
    if classification == "public-projection":
        if "projection" not in content:
            fail("missing-projection-metadata", record_id)
        _reject_private_keys(content, record_id)
    elif "projection" in content:
        fail("unexpected-projection-metadata", record_id)
    if record_type == "ObservationRecord":
        if content["observation_kind"] not in OBSERVATION_KINDS:
            fail("invalid-observation-kind")
    elif record_type == "RelationshipRecord":
        if content["relationship"] not in RELATIONSHIPS:
            fail("invalid-relationship")
        _validate_record_id_list(content["basis_record_ids"], record_id, "basis_record_ids", connection)
    elif record_type == "DecisionRecord":
        _validate_policy(content["policy"])
        if content["outcome"] not in OUTCOMES:
            fail("invalid-decision-outcome")
        _validate_record_id_list(content["basis_record_ids"], record_id, "basis_record_ids", connection)
    elif record_type == "ReviewRecord":
        reviewer = content["reviewer"]
        if not isinstance(reviewer, dict) or set(reviewer) != {"kind", "id", "limitations"}:
            fail("invalid-reviewer")
        if reviewer["kind"] not in REVIEWER_KINDS:
            fail("invalid-reviewer")
        if not isinstance(reviewer["id"], str) or not reviewer["id"]:
            fail("invalid-reviewer")
        if not isinstance(reviewer["limitations"], str) or not reviewer["limitations"]:
            fail("invalid-reviewer")
        if content["verdict"] not in VERDICTS:
            fail("invalid-review-verdict")
        _validate_record_id_list(content["target_record_ids"], record_id, "target_record_ids", connection)
        if content["confidence_category"] not in CONFIDENCE_CATEGORIES:
            fail("invalid-confidence-category")
        rationale = content["rationale_codes"]
        if not isinstance(rationale, list) or not rationale or len(set(rationale)) != len(rationale):
            fail("invalid-rationale-codes")
        for code in rationale:
            if not isinstance(code, str) or not REASON_RE.fullmatch(code):
                fail("invalid-rationale-codes")
    elif record_type == "VerificationReceipt":
        verifier = content["verifier"]
        if not isinstance(verifier, dict) or set(verifier) != {"id", "version", "implementation"}:
            fail("invalid-verifier")
        if any(not isinstance(verifier[key], str) or not verifier[key]
               for key in ("id", "version", "implementation")):
            fail("invalid-verifier")
        if content["result"] not in ("PASS", "FAIL"):
            fail("invalid-receipt-result")
        _check_hash(content["input_bundle_root_sha256"], "invalid-receipt-input-root")
        _check_int(content["record_count"], "invalid-receipt-record-count")
        checks = content["checks"]
        if not isinstance(checks, list) or not checks:
            fail("invalid-receipt-checks")
        for check in checks:
            if not isinstance(check, dict) or not {"name", "result"} <= set(check) <= {"name", "result", "count"}:
                fail("invalid-receipt-checks")
            if not isinstance(check.get("name"), str) or not check["name"]:
                fail("invalid-receipt-checks")
            if check.get("result") not in ("PASS", "FAIL"):
                fail("invalid-receipt-checks")
            if "count" in check:
                _check_int(check["count"], "invalid-receipt-checks")


def _validate_record_id_list(values, owner: str, role: str, connection: sqlite3.Connection):
    if not isinstance(values, list) or not values:
        fail("invalid-record-id-list", role)
    if len(set(values)) != len(values):
        fail("duplicate-record-id-list", role)
    for target in values:
        if not isinstance(target, str) or not RECORD_ID_RE.fullmatch(target):
            fail("invalid-record-id-list", role)
        connection.execute("INSERT INTO pending_refs VALUES('record',?,?,?)",
                           (target, owner, role))


def _register_refs(refs, owner: str, role: str, connection: sqlite3.Connection):
    for ref_type, ref_id in refs:
        if ref_type == "record":
            connection.execute("INSERT INTO pending_refs VALUES('record',?,?,?)",
                               (ref_id, owner, role))
        elif ref_type in ("occurrence", "reference"):
            connection.execute("INSERT INTO pending_refs VALUES(?,?,?,?)",
                               (ref_type, ref_id, owner, role))
        elif ref_type == "payload":
            digest = ref_id.split(":", 1)[1]
            connection.execute("INSERT OR IGNORE INTO payloads VALUES(?)", (digest,))
        # Bundle pins are external content-addressed roots and need no local definition.


def _validate_projection(content: dict, record_id: str, connection: sqlite3.Connection):
    projection = content["projection"]
    if not isinstance(projection, dict) or set(projection) != {
            "policy", "source_record_id", "redacted_paths"}:
        fail("invalid-projection-metadata")
    policy = projection["policy"]
    _validate_policy(policy, "invalid-projection-policy")
    if policy != _expected_projection_policy():
        fail("unsupported-projection-policy")
    source_id = projection["source_record_id"]
    if not isinstance(source_id, str) or not RECORD_ID_RE.fullmatch(source_id):
        fail("invalid-projection-source-id")
    if source_id == record_id:
        fail("projection-source-identity-same")
    paths = projection["redacted_paths"]
    if not isinstance(paths, list) or len(set(paths)) != len(paths) or paths != sorted(paths):
        fail("invalid-projection-redacted-paths")
    allowed = set(policy["parameters"]["remove_paths"])
    for pointer in paths:
        if pointer not in allowed:
            fail("invalid-projection-redacted-paths", str(pointer))
    without_projection = copy.deepcopy(content)
    without_projection.pop("projection", None)
    for pointer in sorted(allowed):
        if _pointer_exists(without_projection, pointer):
            fail("projection-redaction-incomplete", pointer)
    if content["privacy"]["classification"] != "public-projection":
        fail("projection-classification-mismatch")


def build_receipt_record(report: dict, *, classification: str = "public") -> dict:
    rule_body = {
        "id": "geocities.independent-verifier-rule",
        "version": "1.0",
        "descriptor": {"bundle_schema": BUNDLE_SCHEMA, "record_schema": SCHEMA_ID},
    }
    rule = {**rule_body, "identity_sha256": json_hash(rule_body)}
    content = {
        "status": "verified-context" if report["result"] == "PASS" else "refused",
        "evidence_tier": "verification-receipt",
        "reason_codes": ["independent-verifier-pass"] if report["result"] == "PASS"
                        else ["independent-verifier-fail"],
        "provenance": {
            "producer": {"id": "geocities-w3-independent-verifier", "version": "1.0"},
            "rule": rule,
            "source": {"kind": "verification-receipt",
                       "input_sha256": report["bundle_root_sha256"]},
        },
        "privacy": {"classification": classification},
        "reversibility": {"supersedes": [], "retracts": []},
        "defines": [],
        "subject_refs": [{"type": "bundle", "id": "bundle:v1:" + report["bundle_root_sha256"]}],
        "verifier": {
            "id": "geocities-w3-independent-verifier",
            "version": "1.0",
            "implementation": "geocities_rebuild.w3_verifier",
        },
        "result": report["result"],
        "input_bundle_root_sha256": report["bundle_root_sha256"],
        "record_count": report["record_count"],
        "checks": [
            {"name": check["name"], "result": check["result"], "count": report["record_count"]}
            for check in report["checks"]
        ],
    }
    identity = {
        "schema": SCHEMA_ID,
        "schema_version": SCHEMA_VERSION,
        "record_type": "VerificationReceipt",
        "content": content,
    }
    return {
        "schema": SCHEMA_ID,
        "schema_version": SCHEMA_VERSION,
        "record_type": "VerificationReceipt",
        "record_id": "rec:v1:" + json_hash(identity),
        "content": content,
    }


def _write_new(path: Path, data: bytes):
    if path.exists():
        raise VerificationFailure("output-exists: " + str(path))
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    verify = sub.add_parser("verify", help="Independently verify an evidence bundle")
    verify.add_argument("bundle")
    verify.add_argument("--schema")
    verify.add_argument("--public", action="store_true", dest="public_only")
    verify.add_argument("--payload-store")
    verify.add_argument("--source-bundle")
    verify.add_argument("--work-dir")
    verify.add_argument("--emit-receipt")
    verify.add_argument("--receipt-classification", default="public")
    args = parser.parse_args(argv)
    try:
        report = verify_bundle(
            args.bundle, schema_path=args.schema, public_only=args.public_only,
            payload_store=args.payload_store, source_bundle=args.source_bundle,
            work_dir=args.work_dir,
        )
        if args.emit_receipt:
            receipt = build_receipt_record(report, classification=args.receipt_classification)
            _write_new(Path(args.emit_receipt), canonical_bytes(receipt) + b"\n")
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    except (VerificationFailure, OSError, ValueError, sqlite3.Error) as error:
        print(json.dumps({"result": "FAIL", "error": str(error)}, sort_keys=True))
        return 1


if __name__ == "__main__":
    sys.exit(main())
