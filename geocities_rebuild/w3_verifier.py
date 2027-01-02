"""Independent research-only verifier for W3 evidence bundles.

This module deliberately does not import the producer or adapter modules. It
implements its own canonical JSON profile, record validation, bundle
integrity checks, cross-record reference resolution, reversible-state checks,
privacy-safe disclosure receipts and a streaming SQLite-backed reference index.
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
DISCLOSURE_BUNDLE_SCHEMA = "geocities.evidence.disclosure"
DISCLOSURE_BUNDLE_VERSION = "1.0"
DISCLOSURE_RECEIPT_SCHEMA = "geocities.evidence.disclosure-receipt"
DISCLOSURE_RECEIPT_VERSION = "1.0"
PRIVATE_AUDIT_SCHEMA = "geocities.evidence.private-disclosure-audit"
PRIVATE_AUDIT_VERSION = "1.0"
PUBLIC_SCHEMA_VERSION = "1.1"
PUBLIC_SCOPE_PREFIX = "pubscope:v1:"
SCHEMA_DRAFT = "https://json-schema.org/draft/2020-12/schema"
MAX_MANIFEST_BYTES = 4 * 1024 ** 2
MAX_RECEIPT_BYTES = 4 * 1024 ** 2
MAX_RECORD_BYTES = 16 * 1024 ** 2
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
PUBLIC_ALLOWED_REASON_CODES = {
    "authored-date-claim-not-capture-time", "conflict-preserved",
    "contextual-similarity-only", "date-claim-not-capture-time",
    "distinct-payloads-same-url", "do-not-rank-nearby-dates",
    "equivalence-refused", "manifest-occurrence", "mtime-not-capture-time",
    "no-automatic-substitution", "no-live-fallback", "no-winner-selected",
    "not-captured", "not-identity-evidence", "policy-corrected-to-explicit-refusal",
    "preserve-temporal-uncertainty", "preserve-unresolved",
    "public-disclosure-summary", "review-correction-recorded",
    "review-retraction-recorded", "show-all-versions", "source-affine-policy",
}
PUBLIC_DISCLOSURE_POLICY_PARAMETERS = {
    "profile": "public-disclosure-v1",
    "allowed_record_types": [
        "ObservationRecord", "RelationshipRecord", "DecisionRecord", "ReviewRecord",
    ],
    "withheld_record_types": ["VerificationReceipt"],
    "allow_original_reference": False,
    "allow_payload_identity": False,
    "allow_temporal": False,
    "allow_extensions": False,
    "allow_resolution": False,
    "allow_reviewer_identity": False,
    "public_id_derivation": "sha256(scope_id, kind, ordinal)",
}
PUBLIC_SCOPE_RE = re.compile(r"^pubscope:v1:[0-9a-f]{64}$")
PUBLIC_ID_RULES = {
    "public-occurrence": ("pubocc:v1:", "public-occurrence-v1"),
    "public-reference": ("pubref:v1:", "public-reference-v1"),
    "public-payload": ("pubpayload:v1:", "public-payload-v1"),
}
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

class VerificationFailure(ValueError):
    """A specific fail-closed verification failure."""


def fail(code: str, detail: str = ""):
    raise VerificationFailure(f"{code}: {detail}" if detail else code)


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            fail("duplicate-json-key", key)
        result[key] = value
    return result


def _reject_constant(value):
    fail("invalid-json-constant", value)


def strict_json_loads_bytes(raw: bytes, *, context: str = "json"):
    try:
        text = raw.decode("utf-8")
    except UnicodeError:
        fail("invalid-utf8", context)
    try:
        return json.loads(text, object_pairs_hook=_reject_duplicate_keys,
                          parse_constant=_reject_constant)
    except VerificationFailure:
        raise
    except (json.JSONDecodeError, ValueError):
        fail("malformed-json", context)


def _read_bounded_file(path: Path, limit: int, code: str) -> bytes:
    if path.is_symlink() or not path.is_file():
        fail(code)
    size = path.stat().st_size
    if size > limit:
        fail(code, "too-large")
    return path.read_bytes()


def _iter_bounded_lines(stream, max_bytes: int):
    while True:
        raw = stream.readline(max_bytes + 1)
        if not raw:
            return
        if len(raw) > max_bytes:
            fail("record-too-large")
        yield raw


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
    elif ref_type in PUBLIC_ID_RULES:
        prefix, _ = PUBLIC_ID_RULES[ref_type]
        if not ref_id.startswith(prefix) or not re.fullmatch(
                re.escape(prefix) + r"[0-9a-f]{64}", ref_id):
            fail(code, ref_type)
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
    if value["capture_time_claim"] and not value["timezone_known"]:
        fail("temporal-claim-without-timezone")
    if value["kind"] == "archive-member-mtime" and value["capture_time_claim"]:
        fail("temporal-mtime-claim-invalid")
    if value["kind"] == "unknown" and value["precision"] != "unknown":
        fail("temporal-kind-precision-mismatch")
    if value["precision"] == "unknown":
        if value["kind"] != "unknown":
            fail("temporal-kind-precision-mismatch")
        if value["start"] is not None or value["end"] is not None:
            fail("malformed-temporal")
        return
    if value["kind"] == "unknown":
        fail("temporal-kind-precision-mismatch")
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


def _expected_disclosure_policy() -> dict:
    body = {"id": "geocities.public-disclosure-policy", "version": "1.0",
            "parameters": copy.deepcopy(PUBLIC_DISCLOSURE_POLICY_PARAMETERS)}
    body["identity_sha256"] = json_hash(body)
    return body


def _expected_public_rule() -> dict:
    body = {"id": "geocities.public-disclosure-rule", "version": "1.0",
            "descriptor": {"profile": "public-disclosure-v1",
                           "raw_private_fields_copied": False}}
    body["identity_sha256"] = json_hash(body)
    return body


def _expected_public_provenance() -> dict:
    return {
        "producer": {"id": "geocities-public-disclosure-producer", "version": "1.0"},
        "rule": _expected_public_rule(),
    }


def _expected_public_decision_policy() -> dict:
    body = {"id": "geocities.public-disclosure-decision-policy", "version": "1.0",
            "parameters": {"allow_live_fallback": False,
                           "allow_automatic_substitution": False,
                           "allow_private_policy_parameters": False}}
    body["identity_sha256"] = json_hash(body)
    return body


def _expected_public_reviewer() -> dict:
    return {
        "kind": "automated", "id": "public-disclosure-redacted",
        "limitations": "public summary; original reviewer identity withheld",
    }


def _derive_public_id(scope_id: str, kind: str, ordinal: int) -> str:
    if kind not in PUBLIC_ID_RULES:
        fail("invalid-public-id-kind")
    prefix, kind_name = PUBLIC_ID_RULES[kind]
    return prefix + json_hash({"kind": kind_name, "scope_id": scope_id, "ordinal": ordinal})


def _validate_manifest(path: Path):
    raw = _read_bounded_file(path, MAX_MANIFEST_BYTES, "invalid-or-missing-bundle-manifest")
    if not raw.endswith(b"\n"):
        fail("noncanonical-bundle-manifest")
    manifest = strict_json_loads_bytes(raw, context="bundle-manifest")
    if canonical_bytes(manifest) + b"\n" != raw:
        fail("noncanonical-bundle-manifest")
    if not isinstance(manifest, dict):
        fail("invalid-bundle-manifest")
    if "projection" in manifest:
        fail("deprecated-unsafe-public-projection")
    base = {"bundle_schema", "bundle_version", "record_schema", "record_schema_version",
            "record_count", "record_root_sha256"}
    schema = manifest.get("bundle_schema")
    if schema == BUNDLE_SCHEMA:
        if set(manifest) != base:
            fail("invalid-bundle-manifest", "fields")
        mode = "evidence"
    elif schema == DISCLOSURE_BUNDLE_SCHEMA:
        if set(manifest) != base | {"disclosure"}:
            fail("invalid-bundle-manifest", "fields")
        if manifest["bundle_version"] != DISCLOSURE_BUNDLE_VERSION:
            fail("unsupported-bundle-version")
        if manifest["record_schema_version"] != PUBLIC_SCHEMA_VERSION:
            fail("unsupported-disclosure-schema-version")
        disclosure = manifest.get("disclosure")
        if not isinstance(disclosure, dict) or set(disclosure) != {
                "scope_id", "policy", "receipt_sha256"}:
            fail("invalid-disclosure-manifest-metadata")
        if not isinstance(disclosure["scope_id"], str) or not PUBLIC_SCOPE_RE.fullmatch(
                disclosure["scope_id"]):
            fail("invalid-public-scope-id")
        if disclosure["policy"] != _expected_disclosure_policy():
            fail("unsupported-disclosure-policy")
        _check_hash(disclosure["receipt_sha256"], "invalid-disclosure-receipt-hash")
        mode = "disclosure"
    else:
        fail("unsupported-bundle-version")
    if manifest["bundle_version"] != BUNDLE_VERSION and mode == "evidence":
        fail("unsupported-bundle-version")
    if manifest["record_schema"] != SCHEMA_ID:
        fail("unsupported-record-schema")
    if not isinstance(manifest["record_schema_version"], str) or not SCHEMA_VERSION_RE.fullmatch(
            manifest["record_schema_version"]):
        fail("unsupported-schema-major")
    _check_int(manifest["record_count"], "invalid-record-count")
    _check_hash(manifest["record_root_sha256"], "invalid-record-root")
    return manifest, raw, mode


def _validate_disclosure_receipt(receipt_path: Path, manifest: dict) -> dict:
    raw = _read_bounded_file(receipt_path, MAX_RECEIPT_BYTES, "missing-or-invalid-disclosure-receipt")
    receipt = strict_json_loads_bytes(raw, context="disclosure-receipt")
    if not isinstance(receipt, dict) or canonical_bytes(receipt) + b"\n" != raw:
        fail("noncanonical-disclosure-receipt")
    expected_keys = {
        "receipt_schema", "receipt_version", "disclosure_id", "scope_id", "policy",
        "public_record_count", "public_record_root_sha256", "public_ids", "statement",
    }
    if set(receipt) != expected_keys:
        fail("invalid-disclosure-receipt", "fields")
    disclosure = manifest["disclosure"]
    if sha256(raw).hexdigest() != disclosure["receipt_sha256"]:
        fail("disclosure-receipt-hash-mismatch")
    if (receipt["receipt_schema"] != DISCLOSURE_RECEIPT_SCHEMA
            or receipt["receipt_version"] != DISCLOSURE_RECEIPT_VERSION):
        fail("unsupported-disclosure-receipt-version")
    if receipt["statement"] != "public-disclosure-sanitised-records":
        fail("invalid-disclosure-receipt", "statement")
    if receipt["scope_id"] != disclosure["scope_id"] or receipt["policy"] != disclosure["policy"]:
        fail("disclosure-receipt-manifest-mismatch")
    if (receipt["public_record_count"] != manifest["record_count"]
            or receipt["public_record_root_sha256"] != manifest["record_root_sha256"]):
        fail("disclosure-receipt-manifest-mismatch")
    if not isinstance(receipt["disclosure_id"], str) or not re.fullmatch(
            r"discl:v1:[0-9a-f]{64}", receipt["disclosure_id"]):
        fail("invalid-disclosure-id")
    expected_id = "discl:v1:" + json_hash({
        "kind": "disclosure-v1",
        "scope_id": receipt["scope_id"],
        "policy_identity_sha256": receipt["policy"]["identity_sha256"],
        "public_record_count": receipt["public_record_count"],
        "public_record_root_sha256": receipt["public_record_root_sha256"],
    })
    if receipt["disclosure_id"] != expected_id:
        fail("disclosure-id-mismatch")
    public_ids = receipt["public_ids"]
    if not isinstance(public_ids, list):
        fail("invalid-disclosure-public-ids")
    registry = {}
    ordinals = set()
    previous = None
    for item in public_ids:
        if not isinstance(item, dict) or set(item) != {"id", "kind", "ordinal"}:
            fail("invalid-disclosure-public-ids")
        if item["kind"] not in PUBLIC_ID_RULES:
            fail("invalid-disclosure-public-ids", "kind")
        _check_int(item["ordinal"], "invalid-disclosure-public-ids")
        if not isinstance(item["id"], str):
            fail("invalid-disclosure-public-ids", "id")
        if previous is not None and item["id"] <= previous:
            fail("disclosure-public-ids-not-sorted")
        previous = item["id"]
        if item["id"] in registry:
            fail("duplicate-disclosure-public-id", item["id"])
        if (item["kind"], item["ordinal"]) in ordinals:
            fail("duplicate-disclosure-public-id-ordinal")
        ordinals.add((item["kind"], item["ordinal"]))
        if item["id"] != _derive_public_id(receipt["scope_id"], item["kind"], item["ordinal"]):
            fail("disclosure-public-id-derivation-mismatch", item["id"])
        registry[item["id"]] = item["kind"]
    return {
        "disclosure_id": receipt["disclosure_id"],
        "scope_id": receipt["scope_id"],
        "receipt_sha256": disclosure["receipt_sha256"],
        "public_id_registry": registry,
        "public_id_count": len(registry),
    }


def _derive_reversibility_state(record_ids: list[str], edges: list[tuple[str, str, str]]):
    """Derive active records using only removal links from active source records."""
    incoming_map: dict[str, list[tuple[str, str]]] = {}
    outgoing_map: dict[str, list[str]] = {}
    indegree = {rid: 0 for rid in record_ids}
    seen_edges = set()
    for kind, source, target in edges:
        if source == target:
            fail("reversibility-self-reference", source)
        if (source, target) in seen_edges:
            fail("duplicate-reversibility-link", f"{source}->{target}")
        seen_edges.add((source, target))
        incoming_map.setdefault(target, []).append((source, kind))
        outgoing_map.setdefault(source, []).append(target)
        indegree[target] = indegree.get(target, 0) + 1
    queue = [rid for rid in record_ids if indegree.get(rid, 0) == 0]
    active: dict[str, bool] = {}
    processed = 0
    while queue:
        node = queue.pop()
        active[node] = not any(active.get(src, False)
                               for src, _ in incoming_map.get(node, ()))
        processed += 1
        for target in outgoing_map.get(node, ()):
            indegree[target] -= 1
            if indegree[target] == 0:
                queue.append(target)
    if processed != len(record_ids):
        fail("reversibility-cycle")
    superseded: set[str] = set()
    retracted: set[str] = set()
    for target, incoming in incoming_map.items():
        active_edges = [(src, kind) for src, kind in incoming if active.get(src)]
        if len(active_edges) > 1:
            fail("multiple-active-supersessions", target)
        if active_edges:
            if active_edges[0][1] == "supersedes":
                superseded.add(target)
            else:
                retracted.add(target)
    return active, superseded, retracted


def verify_bundle(bundle_dir, *, schema_path=None, public_only: bool = False,
                  payload_store=None, source_bundle=None, work_dir=None,
                  max_record_bytes: int = MAX_RECORD_BYTES) -> dict:
    if source_bundle is not None:
        fail("source-bundle-unsupported-use-verify-disclosure-audit")
    bundle = Path(bundle_dir).resolve()
    manifest, manifest_raw, mode = _validate_manifest(bundle / "manifest.json")
    records_path = bundle / "records.jsonl"
    if records_path.is_symlink() or not records_path.is_file():
        fail("missing-records-jsonl")
    schema_sha = None
    if schema_path is not None:
        schema_file = Path(schema_path)
        schema_raw = _read_bounded_file(schema_file, MAX_RECEIPT_BYTES, "invalid-schema-document")
        schema_doc = strict_json_loads_bytes(schema_raw, context="schema-document")
        if (not isinstance(schema_doc, dict) or schema_doc.get("$schema") != SCHEMA_DRAFT
                or schema_doc.get("x-geocities-schema-version") not in {"1.0", "1.1"}):
            fail("invalid-schema-document")
        schema_sha = sha256(schema_raw).hexdigest()
    if mode == "disclosure" and payload_store is not None:
        fail("payload-store-not-applicable-to-disclosure")
    disclosure_info = None
    registry = {}
    if mode == "disclosure":
        disclosure_info = _validate_disclosure_receipt(
            bundle / "disclosure-receipt.json", manifest)
        registry = disclosure_info["public_id_registry"]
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
            CREATE TABLE review_targets(owner TEXT, target TEXT, verdict TEXT);
            CREATE TABLE decision_basis(owner TEXT, target TEXT);
            CREATE TABLE public_ids_used(id TEXT PRIMARY KEY, kind TEXT);
        """)
        record_root = sha256()
        record_count = 0
        by_type = {name: 0 for name in RECORD_TYPES}
        status_counts: dict[str, int] = {}
        includes_private = False
        previous_id = None
        with records_path.open("rb") as stream:
            for raw_line in _iter_bounded_lines(stream, max_record_bytes):
                record_count += 1
                if not raw_line.endswith(b"\n") or not raw_line.strip():
                    fail("truncated-or-empty-records-jsonl", str(record_count))
                record_root.update(raw_line)
                record = strict_json_loads_bytes(raw_line, context=str(record_count))
                if not isinstance(record, dict):
                    fail("record-not-object", str(record_count))
                if set(record) != {"schema", "schema_version", "record_type", "record_id", "content"}:
                    fail("invalid-record-envelope", str(record_count))
                if record["schema"] != SCHEMA_ID:
                    fail("unsupported-record-schema")
                if not isinstance(record["schema_version"], str) or not SCHEMA_VERSION_RE.fullmatch(
                        record["schema_version"]):
                    fail("unsupported-schema-major", str(record.get("schema_version")))
                if mode == "disclosure" and record["schema_version"] != PUBLIC_SCHEMA_VERSION:
                    fail("disclosure-requires-schema-1.1")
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
                _validate_content(record, connection, mode=mode)
                classification = content["privacy"]["classification"]
                if mode == "disclosure":
                    if record_type == "VerificationReceipt":
                        fail("public-disclosure-unsupported-record-type", record_id)
                    if classification != "public":
                        fail("public-disclosure-record-not-public", record_id)
                else:
                    if classification in ("private", "private-synthetic"):
                        includes_private = True
                        if public_only:
                            fail("private-record-in-public-bundle", record_id)
                    elif classification == "public-projection":
                        fail("deprecated-unsafe-public-projection", record_id)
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
        if mode == "evidence" and public_only and includes_private:
            fail("private-record-in-public-bundle")
        row = connection.execute("""
            SELECT p.owner, p.ref_type, p.ref_id FROM pending_refs p
            LEFT JOIN records r ON p.ref_type='record' AND r.record_id=p.ref_id
            LEFT JOIN definitions d ON p.ref_type IN
                ('occurrence','reference','public-occurrence','public-reference')
                AND d.ref_type=p.ref_type AND d.ref_id=p.ref_id
            WHERE (p.ref_type='record' AND r.record_id IS NULL)
               OR (p.ref_type IN
                   ('occurrence','reference','public-occurrence','public-reference')
                   AND d.ref_id IS NULL)
            LIMIT 1
        """).fetchone()
        if row:
            fail("dangling-reference", f"{row[1]} {row[2]} from {row[0]}")
        if mode == "disclosure":
            used_ids = {rid: kind for rid, kind in connection.execute(
                "SELECT id, kind FROM public_ids_used")}
            if set(used_ids) != set(registry):
                missing = sorted(set(registry) - set(used_ids))[:1]
                extra = sorted(set(used_ids) - set(registry))[:1]
                fail("disclosure-public-id-registry-mismatch",
                     f"missing={missing} extra={extra}")
        # Append-only active-source semantics: only active records' links retire targets.
        edges = connection.execute("SELECT kind, source, target FROM edges").fetchall()
        record_ids = [rid for (rid,) in connection.execute(
            "SELECT record_id FROM records ORDER BY record_id")]
        active, superseded, retracted = _derive_reversibility_state(record_ids, edges)
        # Contradictory active review verdicts on the same target fail closed.
        verdicts_by_target: dict[str, set[str]] = {}
        for owner, target, verdict in connection.execute(
                "SELECT owner, target, verdict FROM review_targets"):
            if active.get(owner):
                verdicts_by_target.setdefault(target, set()).add(verdict)
        for target, verdicts in verdicts_by_target.items():
            if len(verdicts) > 1:
                fail("contradictory-active-review-verdicts", target)
        row = connection.execute("""
            SELECT db.owner FROM decision_basis db
            JOIN records r ON r.record_id = db.target
            GROUP BY db.owner
            HAVING SUM(CASE WHEN r.record_type != 'DecisionRecord' THEN 1 ELSE 0 END) = 0
            LIMIT 1
        """).fetchone()
        if row:
            fail("decision-insufficient-basis", row[0])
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
        checks = [
            {"name": "canonical-jsonl", "result": "PASS"},
            {"name": "record-identities", "result": "PASS"},
            {"name": "cross-record-references", "result": "PASS"},
            {"name": "reversibility-graph", "result": "PASS"},
            {"name": "record-family-semantics", "result": "PASS"},
        ]
        if public_only:
            checks.append({"name": "public-privacy-boundary", "result": "PASS"})
        if mode == "disclosure":
            checks.extend([
                {"name": "public-disclosure-receipt", "result": "PASS"},
                {"name": "public-disclosure-content-allowlist", "result": "PASS"},
                {"name": "public-disclosure-scoped-ids", "result": "PASS"},
            ])
        if payload_store is not None:
            checks.append({"name": "payload-store-fixity", "result": "PASS"})
        retired = superseded | retracted
        report = {
            "result": "PASS",
            "bundle_root_sha256": actual_root,
            "record_count": record_count,
            "record_types": by_type,
            "status_counts": dict(sorted(status_counts.items())),
            "reversibility": {
                "superseded": len(superseded),
                "retracted": len(retracted),
                "active": sum(1 for value in active.values() if value),
            },
            "public_only": bool(public_only),
            "projection_present": False,
            "projection_verified": False,
            "public_projection_records": 0,
            "payload_objects_verified": payload_objects_verified,
            "schema_sha256": schema_sha,
            "manifest_sha256": sha256(manifest_raw).hexdigest(),
            "checks": checks,
        }
        if mode == "disclosure":
            report.update({
                "disclosure_present": True,
                "disclosure_verified": True,
                "disclosure_id": disclosure_info["disclosure_id"],
                "scope_id": disclosure_info["scope_id"],
                "receipt_sha256": disclosure_info["receipt_sha256"],
                "public_id_count": disclosure_info["public_id_count"],
            })
        else:
            report.update({
                "disclosure_present": False,
                "disclosure_verified": False,
                "disclosure_id": None,
                "scope_id": None,
                "receipt_sha256": None,
                "public_id_count": 0,
            })
        return report
    finally:
        connection.close()
        temporary.cleanup()


def _validate_content(record: dict, connection: sqlite3.Connection, *, mode: str = "evidence"):
    record_type = record["record_type"]
    record_id = record["record_id"]
    content = record["content"]
    common_required = {
        "status", "evidence_tier", "reason_codes", "provenance", "privacy",
        "reversibility", "defines", "subject_refs",
    }
    common_optional = {"object_refs", "alternatives"}
    normal_optional = {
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
    allowed = common_required | common_optional | extra
    if mode == "evidence":
        allowed = allowed | normal_optional
    if not isinstance(content, dict):
        fail("invalid-record-content")
    unknown = set(content) - allowed
    if unknown:
        if mode == "disclosure":
            fail("public-disclosure-field-not-allowed", ",".join(sorted(unknown)))
        fail("unknown-content-field", ",".join(sorted(unknown)))
    required = common_required | extra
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
        if mode == "disclosure" and reason not in PUBLIC_ALLOWED_REASON_CODES:
            fail("public-disclosure-reason-code-not-allowed", str(reason))
    _validate_provenance(content["provenance"])
    if mode == "disclosure" and content["provenance"] != _expected_public_provenance():
        fail("public-disclosure-provenance-not-fixed")
    privacy = content["privacy"]
    if not isinstance(privacy, dict) or set(privacy) != {"classification"}:
        fail("invalid-privacy")
    if privacy["classification"] not in PRIVACY_CLASSES:
        fail("invalid-privacy-classification")
    if mode == "disclosure" and privacy["classification"] != "public":
        fail("public-disclosure-record-not-public")
    if privacy["classification"] == "public-projection":
        fail("deprecated-unsafe-public-projection")
    reversibility = content["reversibility"]
    if not isinstance(reversibility, dict) or set(reversibility) != {"supersedes", "retracts"}:
        fail("invalid-reversibility")
    if set(reversibility["supersedes"]) & set(reversibility["retracts"]):
        fail("contradictory-reversibility-links")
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
        allowed_defs = (("public-occurrence", "public-reference") if mode == "disclosure"
                        else ("occurrence", "reference"))
        if ref_type not in allowed_defs:
            fail("invalid-defines")
        try:
            connection.execute("INSERT INTO definitions VALUES(?,?,?)",
                               (ref_type, ref_id, record_id))
        except sqlite3.IntegrityError:
            fail("duplicate-definition", ref_id)
        if mode == "disclosure":
            connection.execute("INSERT OR IGNORE INTO public_ids_used VALUES(?,?)", (ref_id, ref_type))
    subject_refs = _validate_typed_ref_list(content["subject_refs"], "invalid-subject-refs", nonempty=True)
    _register_refs(subject_refs, record_id, "subject_refs", connection, mode=mode,
                   allow_bundle=(record_type == "VerificationReceipt"))
    for key in ("object_refs", "alternatives"):
        if key in content:
            refs = _validate_typed_ref_list(content[key], "invalid-" + key)
            _register_refs(refs, record_id, key, connection, mode=mode,
                           allow_bundle=False)
    if mode == "evidence":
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
            fail("deprecated-unsafe-public-projection", record_id)
        source = content["provenance"].get("source")
        if (isinstance(source, dict) and source.get("kind") == "international_pilot_manifest_v1"
                and "original_reference" in content
                and content["original_reference"].get("raw_bytes_available") is not False):
            fail("manifest-derived-string-claimed-raw-bytes", record_id)
    else:
        if record_type == "VerificationReceipt":
            fail("public-disclosure-unsupported-record-type", record_id)
    tier = content["evidence_tier"]
    status = content["status"]
    if record_type == "ObservationRecord":
        if content["observation_kind"] not in OBSERVATION_KINDS:
            fail("invalid-observation-kind")
        if tier not in EVIDENCE_TIERS or tier in {"policy-decision", "review-adjudication",
                                                   "verification-receipt"}:
            fail("observation-incompatible-evidence-tier")
        kind = content["observation_kind"]
        if kind == "missing-reference":
            if status not in {"unresolved", "ambiguous", "conflicting", "refused"}:
                fail("missing-reference-status-not-unresolved", status)
            if tier != "layer-6-ambiguous-or-unresolved":
                fail("missing-reference-tier-invalid", tier)
            if "payload_identity" in content:
                fail("missing-reference-has-payload")
        elif kind == "occurrence":
            if status not in {"observed", "verified-exact", "verified-context"}:
                fail("occurrence-status-incompatible", status)
        elif kind == "temporal-claim":
            if status not in {"observed", "inferred", "ambiguous"}:
                fail("temporal-claim-status-incompatible", status)
        elif kind == "payload-observation":
            if status not in {"observed", "verified-exact", "verified-byte-identical",
                              "ambiguous", "conflicting", "refused"}:
                fail("payload-observation-status-incompatible", status)
        if status == "verified-byte-identical" and tier != "layer-4-byte-identical-content":
            fail("byte-identical-tier-mismatch")
    elif record_type == "RelationshipRecord":
        if tier not in EVIDENCE_TIERS or tier in {"policy-decision", "review-adjudication",
                                                   "verification-receipt"}:
            fail("relationship-incompatible-evidence-tier")
        relationship = content["relationship"]
        if relationship not in RELATIONSHIPS:
            fail("invalid-relationship")
        mapping = {
            "reference-unresolved": ({"unresolved", "ambiguous", "conflicting", "refused"},
                                     {"layer-6-ambiguous-or-unresolved"}),
            "conflicting-versions": ({"conflicting", "ambiguous", "refused"},
                                     {"layer-6-ambiguous-or-unresolved"}),
            "contextual-candidate": ({"candidate-only", "inferred", "ambiguous", "refused"},
                                     {"layer-5-probable-intended-resource",
                                      "layer-6-ambiguous-or-unresolved"}),
            "temporal-ambiguity": ({"ambiguous", "inferred", "unresolved", "refused"},
                                   {"layer-6-ambiguous-or-unresolved"}),
            "source-affine-policy": ({"inferred", "candidate-only"},
                                     {"layer-5-probable-intended-resource"}),
            "case-variant-candidate": ({"candidate-only", "ambiguous", "inferred", "refused"},
                                       {"layer-5-probable-intended-resource",
                                        "layer-6-ambiguous-or-unresolved"}),
        }
        allowed_statuses, allowed_tiers = mapping[relationship]
        if status not in allowed_statuses:
            fail("relationship-status-incompatible", relationship)
        if tier not in allowed_tiers:
            fail("relationship-tier-incompatible", relationship)
        if relationship in {"conflicting-versions", "contextual-candidate"}:
            if not content.get("alternatives"):
                fail("relationship-alternatives-missing", relationship)
        if relationship == "temporal-ambiguity" and "temporal" not in content:
            fail("temporal-ambiguity-missing-temporal")
        if relationship == "source-affine-policy":
            if "source-affine-policy" not in reasons:
                fail("source-affine-policy-reason-missing")
            if status in {"verified-exact", "verified-byte-identical"} or tier in {
                    "layer-3-historical-alias-or-redirect", "layer-4-byte-identical-content"}:
                fail("source-affine-promoted-to-historical-equivalence")
        _validate_record_id_list(content["basis_record_ids"], record_id, "basis_record_ids",
                                 connection)
    elif record_type == "DecisionRecord":
        if tier != "policy-decision":
            fail("decision-incompatible-evidence-tier")
        _validate_policy(content["policy"])
        outcome = content["outcome"]
        if outcome not in OUTCOMES:
            fail("invalid-decision-outcome")
        outcome_statuses = {
            "preserve-unresolved": {"unresolved", "refused"},
            "preserve-conflict": {"conflicting", "ambiguous", "refused"},
            "preserve-ambiguity": {"ambiguous", "unresolved", "candidate-only", "refused"},
            "show-alternatives-refuse-selection": {
                "candidate-only", "conflicting", "ambiguous", "unresolved", "refused"},
            "refuse-equivalence": {"refused"},
            "display-exact-capture": {"observed", "verified-exact"},
            "display-byte-identical": {"verified-byte-identical"},
            "defer": {"unresolved", "ambiguous", "candidate-only", "inferred"},
            "show-temporal-uncertainty": {"ambiguous", "inferred", "unresolved"},
        }
        if status not in outcome_statuses[outcome]:
            fail("decision-outcome-status-incompatible", outcome)
        if outcome in {"show-alternatives-refuse-selection", "preserve-conflict"}:
            if not content.get("alternatives"):
                fail("decision-alternatives-missing", outcome)
        basis = content["basis_record_ids"]
        _validate_record_id_list(basis, record_id, "basis_record_ids", connection)
        for target in basis:
            connection.execute("INSERT INTO decision_basis VALUES(?,?)", (record_id, target))
    elif record_type == "ReviewRecord":
        if tier != "review-adjudication":
            fail("review-incompatible-evidence-tier")
        reviewer = content["reviewer"]
        if not isinstance(reviewer, dict) or set(reviewer) != {"kind", "id", "limitations"}:
            fail("invalid-reviewer")
        if reviewer["kind"] not in REVIEWER_KINDS:
            fail("invalid-reviewer")
        if not isinstance(reviewer["id"], str) or not reviewer["id"]:
            fail("invalid-reviewer")
        if not isinstance(reviewer["limitations"], str) or not reviewer["limitations"]:
            fail("invalid-reviewer")
        if mode == "disclosure" and reviewer != _expected_public_reviewer():
            fail("public-disclosure-reviewer-not-fixed")
        verdict = content["verdict"]
        if verdict not in VERDICTS:
            fail("invalid-review-verdict")
        if verdict == "confirm" and status != "observed":
            fail("review-status-incompatible", verdict)
        if verdict == "correct" and status != "observed":
            fail("review-status-incompatible", verdict)
        if verdict in {"retract", "refuse"} and status not in {"observed", "refused"}:
            fail("review-status-incompatible", verdict)
        targets = content["target_record_ids"]
        _validate_record_id_list(targets, record_id, "target_record_ids", connection)
        if record_id in targets:
            fail("review-self-target")
        supersedes = set(reversibility["supersedes"])
        retracts = set(reversibility["retracts"])
        target_set = set(targets)
        if verdict == "correct":
            if supersedes != target_set or retracts:
                fail("review-verdict-reversibility-mismatch", "correct")
        elif verdict == "retract":
            if retracts != target_set or supersedes:
                fail("review-verdict-reversibility-mismatch", "retract")
        elif verdict in {"confirm", "refuse"}:
            if supersedes or retracts:
                fail("review-verdict-reversibility-mismatch", verdict)
        for target in targets:
            connection.execute("INSERT INTO review_targets VALUES(?,?,?)",
                               (record_id, target, verdict))
        if content["confidence_category"] not in CONFIDENCE_CATEGORIES:
            fail("invalid-confidence-category")
        rationale = content["rationale_codes"]
        if not isinstance(rationale, list) or not rationale or len(set(rationale)) != len(rationale):
            fail("invalid-rationale-codes")
        for code in rationale:
            if not isinstance(code, str) or not REASON_RE.fullmatch(code):
                fail("invalid-rationale-codes")
            if mode == "disclosure" and code not in PUBLIC_ALLOWED_REASON_CODES:
                fail("public-disclosure-rationale-code-not-allowed", str(code))
    elif record_type == "VerificationReceipt":
        if tier != "verification-receipt":
            fail("receipt-incompatible-evidence-tier")
        verifier = content["verifier"]
        if not isinstance(verifier, dict) or set(verifier) != {"id", "version", "implementation"}:
            fail("invalid-verifier")
        if any(not isinstance(verifier[key], str) or not verifier[key]
               for key in ("id", "version", "implementation")):
            fail("invalid-verifier")
        result = content["result"]
        if result not in ("PASS", "FAIL"):
            fail("invalid-receipt-result")
        if result == "PASS" and status != "verified-context":
            fail("receipt-status-result-mismatch")
        if result == "FAIL" and status != "refused":
            fail("receipt-status-result-mismatch")
        _check_hash(content["input_bundle_root_sha256"], "invalid-receipt-input-root")
        _check_int(content["record_count"], "invalid-receipt-record-count")
        checks = content["checks"]
        if not isinstance(checks, list) or not checks:
            fail("invalid-receipt-checks")
        names = set()
        check_results = []
        for check in checks:
            if not isinstance(check, dict) or not {"name", "result"} <= set(check) <= {
                    "name", "result", "count"}:
                fail("invalid-receipt-checks")
            if not isinstance(check.get("name"), str) or not check["name"]:
                fail("invalid-receipt-checks")
            if check["name"] in names:
                fail("duplicate-receipt-check-name", check["name"])
            names.add(check["name"])
            if check.get("result") not in ("PASS", "FAIL"):
                fail("invalid-receipt-checks")
            check_results.append(check["result"])
            if "count" in check:
                _check_int(check["count"], "invalid-receipt-checks")
        if result == "PASS" and any(item != "PASS" for item in check_results):
            fail("receipt-pass-with-failed-check")
        if result == "FAIL" and not any(item == "FAIL" for item in check_results):
            fail("receipt-fail-without-failed-check")
    if record_type == "DecisionRecord" and mode == "disclosure":
        if content["policy"] != _expected_public_decision_policy():
            fail("public-disclosure-decision-policy-not-fixed")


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


def _register_refs(refs, owner: str, role: str, connection: sqlite3.Connection,
                   *, mode: str = "evidence", allow_bundle: bool = False):
    for ref_type, ref_id in refs:
        if ref_type == "record":
            connection.execute("INSERT INTO pending_refs VALUES('record',?,?,?)",
                               (ref_id, owner, role))
        elif ref_type in ("occurrence", "reference", "public-occurrence", "public-reference"):
            if mode == "evidence" and ref_type in PUBLIC_ID_RULES:
                fail("public-reference-in-private-evidence-bundle", ref_type)
            connection.execute("INSERT INTO pending_refs VALUES(?,?,?,?)",
                               (ref_type, ref_id, owner, role))
            if mode == "disclosure":
                connection.execute("INSERT OR IGNORE INTO public_ids_used VALUES(?,?)", (ref_id, ref_type))
        elif ref_type == "payload":
            if mode == "disclosure":
                fail("public-disclosure-private-payload-reference")
            digest = ref_id.split(":", 1)[1]
            connection.execute("INSERT OR IGNORE INTO payloads VALUES(?)", (digest,))
        elif ref_type == "public-payload":
            if mode != "disclosure":
                fail("public-reference-in-private-evidence-bundle", ref_type)
            connection.execute("INSERT OR IGNORE INTO public_ids_used VALUES(?,?)", (ref_id, ref_type))
        elif ref_type == "bundle":
            if not allow_bundle:
                fail("bundle-reference-not-allowed-in-record", owner)

def verify_disclosure_audit(source_bundle, disclosure_bundle, audit_path) -> dict:
    """Verify a private audit mapping against verified source and public bundles."""
    source_report = verify_bundle(source_bundle)
    public_report = verify_bundle(disclosure_bundle)
    if not public_report.get("disclosure_verified"):
        fail("not-a-public-disclosure-bundle")
    path = Path(audit_path)
    raw = _read_bounded_file(path, MAX_RECEIPT_BYTES, "missing-or-invalid-audit-receipt")
    audit = strict_json_loads_bytes(raw, context="private-audit-receipt")
    if not isinstance(audit, dict) or canonical_bytes(audit) + b"\n" != raw:
        fail("noncanonical-private-audit-receipt")
    expected_keys = {
        "audit_receipt_schema", "audit_receipt_version", "disclosure_id", "scope_id",
        "policy", "source_bundle_root_sha256", "public_bundle_root_sha256",
        "source_record_count", "public_record_count", "record_mapping",
        "public_id_mapping", "omitted_record_ids", "note",
    }
    if set(audit) != expected_keys:
        fail("invalid-private-audit-receipt", "fields")
    if (audit["audit_receipt_schema"] != PRIVATE_AUDIT_SCHEMA
            or audit["audit_receipt_version"] != PRIVATE_AUDIT_VERSION):
        fail("unsupported-private-audit-version")
    if audit["disclosure_id"] != public_report["disclosure_id"]:
        fail("audit-disclosure-id-mismatch")
    if audit["scope_id"] != public_report["scope_id"]:
        fail("audit-scope-id-mismatch")
    if audit["policy"] != _expected_disclosure_policy():
        fail("audit-policy-mismatch")
    if audit["source_bundle_root_sha256"] != source_report["bundle_root_sha256"]:
        fail("audit-source-root-mismatch")
    if audit["public_bundle_root_sha256"] != public_report["bundle_root_sha256"]:
        fail("audit-public-root-mismatch")
    if (audit["source_record_count"] != source_report["record_count"]
            or audit["public_record_count"] != public_report["record_count"]):
        fail("audit-count-mismatch")
    # Load source/public record IDs and public receipt registry for mapping checks.
    source = Path(source_bundle).resolve()
    public = Path(disclosure_bundle).resolve()
    source_ids = set()
    source_refs = set()
    public_ids = set()
    with (source / "records.jsonl").open("rb") as stream:
        for line in _iter_bounded_lines(stream, MAX_RECORD_BYTES):
            record = strict_json_loads_bytes(line, context="source-record")
            source_ids.add(record["record_id"])
            content = record["content"]
            for key in ("defines", "subject_refs", "object_refs", "alternatives"):
                for item in content.get(key, ()):
                    if isinstance(item, dict) and item.get("type") in {
                            "occurrence", "reference", "payload"}:
                        source_refs.add((item["type"], item["id"]))
    with (public / "records.jsonl").open("rb") as stream:
        for line in _iter_bounded_lines(stream, MAX_RECORD_BYTES):
            public_ids.add(strict_json_loads_bytes(line, context="public-record")["record_id"])
    public_manifest, _, _ = _validate_manifest(public / "manifest.json")
    receipt_info = _validate_disclosure_receipt(
        public / "disclosure-receipt.json", public_manifest)
    registry_ids = set(receipt_info["public_id_registry"])
    record_mapping = audit["record_mapping"]
    if not isinstance(record_mapping, list) or len(record_mapping) != len(source_ids):
        fail("invalid-audit-record-mapping")
    mapped_sources = set()
    mapped_public = set()
    omitted = set()
    for item in record_mapping:
        if not isinstance(item, dict) or set(item) != {
                "source_record_id", "public_record_id", "disposition"}:
            fail("invalid-audit-record-mapping")
        source_id, public_id = item["source_record_id"], item["public_record_id"]
        if source_id not in source_ids or source_id in mapped_sources:
            fail("invalid-audit-record-mapping")
        mapped_sources.add(source_id)
        if item["disposition"] == "disclosed":
            if not isinstance(public_id, str) or public_id not in public_ids or public_id in mapped_public:
                fail("invalid-audit-record-mapping")
            mapped_public.add(public_id)
        elif item["disposition"] == "withheld-receipt":
            if public_id is not None:
                fail("invalid-audit-record-mapping")
            omitted.add(source_id)
        else:
            fail("invalid-audit-record-mapping")
    if mapped_sources != source_ids or mapped_public != public_ids:
        fail("audit-record-mapping-set-mismatch")
    if sorted(omitted) != audit["omitted_record_ids"]:
        fail("audit-omitted-record-mismatch")
    id_mapping = audit["public_id_mapping"]
    if not isinstance(id_mapping, list):
        fail("invalid-audit-public-id-mapping")
    source_pairs = set()
    public_pairs = set()
    expected_type = {"occurrence": "public-occurrence", "reference": "public-reference",
                     "payload": "public-payload"}
    for item in id_mapping:
        if not isinstance(item, dict) or set(item) != {
                "source_ref_type", "source_ref_id", "public_ref_type", "public_ref_id"}:
            fail("invalid-audit-public-id-mapping")
        source_pair = (item["source_ref_type"], item["source_ref_id"])
        public_pair = (item["public_ref_type"], item["public_ref_id"])
        if source_pair in source_pairs or public_pair in public_pairs:
            fail("invalid-audit-public-id-mapping")
        if source_pair not in source_refs:
            fail("invalid-audit-public-id-mapping", "source-ref")
        if expected_type.get(source_pair[0]) != public_pair[0]:
            fail("invalid-audit-public-id-mapping", "type")
        if public_pair[1] not in registry_ids:
            fail("invalid-audit-public-id-mapping", "public-registry")
        source_pairs.add(source_pair)
        public_pairs.add(public_pair)
    if source_pairs != source_refs:
        fail("audit-public-id-mapping-set-mismatch")
    if {pair[1] for pair in public_pairs} != registry_ids:
        fail("audit-public-id-mapping-registry-mismatch")
    return {
        "result": "PASS",
        "disclosure_id": public_report["disclosure_id"],
        "scope_id": public_report["scope_id"],
        "source_bundle_root_sha256": source_report["bundle_root_sha256"],
        "public_bundle_root_sha256": public_report["bundle_root_sha256"],
        "source_record_count": source_report["record_count"],
        "public_record_count": public_report["record_count"],
        "public_id_count": len(registry_ids),
        "omitted_record_count": len(omitted),
    }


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
    verify.add_argument("--work-dir")
    verify.add_argument("--emit-receipt")
    verify.add_argument("--receipt-classification", default="public")
    audit = sub.add_parser("verify-disclosure-audit",
                           help="Verify a private disclosure audit mapping")
    audit.add_argument("source_bundle")
    audit.add_argument("disclosure_bundle")
    audit.add_argument("audit_receipt")
    args = parser.parse_args(argv)
    try:
        if args.command == "verify-disclosure-audit":
            report = verify_disclosure_audit(
                args.source_bundle, args.disclosure_bundle, args.audit_receipt)
        else:
            report = verify_bundle(
                args.bundle, schema_path=args.schema, public_only=args.public_only,
                payload_store=args.payload_store, work_dir=args.work_dir,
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
