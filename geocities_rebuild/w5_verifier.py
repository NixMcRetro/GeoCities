"""Standalone independent verifier for W5.1 synthetic stores and disclosures.

Imports only the Python standard library. It independently implements the
restricted canonical JSON profile, record/store validation, global graph
replay, index verification, two-pass public disclosure verification and
private audit verification. It never imports producer, store, fixture or demo
modules.
"""
from __future__ import annotations

import argparse
import hashlib
import heapq
import json
import os
from pathlib import Path
import re
import shutil
import socket
import sqlite3
import sys
import tempfile

PROTOCOL_ID = "geocities.w5.partitioned-scale-synthetic-demonstration"
PROTOCOL_VERSION = "1.2"
PROTOCOL_SEED = "geocities-w5-geo62.1-2027-01-02"
SCHEMA_ID = "geocities.w5.synthetic.record"
SCHEMA_VERSION = "1.0"
PUBLIC_SCHEMA_ID = "geocities.w5.synthetic.disclosure-record"
PUBLIC_SCHEMA_VERSION = "1.0"
DISCLOSURE_BUNDLE_SCHEMA = "geocities.w5.synthetic.disclosure-bundle"
DISCLOSURE_BUNDLE_VERSION = "1.0"
DISCLOSURE_RECEIPT_SCHEMA = "geocities.w5.synthetic.disclosure-receipt"
DISCLOSURE_RECEIPT_VERSION = "1.0"
PRIVATE_AUDIT_SCHEMA = "geocities.w5.synthetic.private-disclosure-audit"
PRIVATE_AUDIT_VERSION = "1.0"
GENERATION_SCHEMA = "geocities.w5.generation"
GENERATION_VERSION = "1.0"
SEGMENT_SET_SCHEMA = "geocities.w5.segment-set"
SEGMENT_SET_VERSION = "1.0"
CURRENT_SCHEMA = "geocities.w5.current"
CURRENT_VERSION = "1.0"
INDEX_SCHEMA = "geocities.w5.sqlite-index"
INDEX_VERSION = "1.0"
MAX_CANONICAL_INTEGER = 2**53 - 1
MAX_RECORD_BYTES = 64 * 1024
MAX_MANIFEST_BYTES = 4 * 1024 * 1024
MAX_RECEIPT_BYTES = 4 * 1024 * 1024
LOGICAL_BUCKET_COUNT = 256
LOGICAL_BUCKET_DOMAIN = "geocities.w5.logical-bucket-v1"
PARTITION_ASSIGNMENT_RULE = "geocities.w5.logical-bucket-modulo-v1"
PUBLIC_SCOPE_PREFIX = "pubscope:v1:"
PUBLIC_RECORD_ID_PREFIX = "pubrec:v1:"
PUBLIC_RECORD_KIND = "public-record-v1"
DISCLOSURE_POLICY_ID = "geocities.w5.public-disclosure-policy"
DISCLOSURE_POLICY_VERSION = "1.0"
DISCLOSURE_POLICY_PROFILE = "w5-public-disclosure-v1"
PUBLIC_PROVENANCE = {
    "producer": {"id": "geocities-w5-public-disclosure-producer", "version": "1.0"},
    "rule": {"id": "geocities.w5.public-disclosure-rule", "version": "1.0"},
}
RECORD_TYPES = ("ObservationRecord", "RelationshipRecord", "DecisionRecord",
                "ReviewRecord", "VerificationReceipt")
TYPE_CODES = {name: i for i, name in enumerate(RECORD_TYPES)}
TYPE_NAMES = {i: name for name, i in TYPE_CODES.items()}
PUBLIC_TYPES = {"ObservationRecord", "RelationshipRecord", "DecisionRecord", "ReviewRecord"}
WITHHELD_TYPES = {"VerificationReceipt"}
STATUSES = {"observed", "candidate-only", "unresolved", "ambiguous", "conflicting",
            "inferred", "refused", "verified-context"}
TIERS = {
    "layer-1-original-recorded-identity", "layer-2-standards-resolution",
    "layer-3-historical-alias-or-redirect", "layer-4-byte-identical-content",
    "layer-5-probable-intended-resource", "layer-6-ambiguous-or-unresolved",
    "policy-decision", "review-adjudication", "verification-receipt",
}
RELATIONSHIPS = {"reference-unresolved", "conflicting-versions", "contextual-candidate",
                 "temporal-ambiguity", "source-affine-policy", "case-variant-candidate"}
DECISION_OUTCOMES = {"preserve-unresolved", "preserve-conflict", "preserve-ambiguity",
                     "show-alternatives-refuse-selection", "refuse-equivalence",
                     "display-exact-capture", "display-byte-identical", "defer",
                     "show-temporal-uncertainty"}
REVIEW_VERDICTS = {"confirm", "correct", "retract", "refuse"}
PUBLIC_ALLOWED_REASONS = {
    "manifest-occurrence", "payload-observation", "not-captured",
    "preserve-unresolved", "conflict-preserved", "distinct-payloads-same-url",
    "contextual-similarity-only", "not-identity-evidence",
    "mtime-not-capture-time", "preserve-temporal-uncertainty",
    "no-live-fallback", "show-all-versions", "no-winner-selected",
    "source-affine-policy", "review-confirmation-recorded",
    "review-correction-recorded", "review-retraction-recorded",
    "verification-receipt-summary", "public-disclosure-summary",
}
PRIVATE_MARKER = "SYNTHETIC-PRIVATE"
RECORD_ID_RE = re.compile(r"^rec:v1:[0-9a-f]{64}$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
REASON_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
PUBLIC_ID_RE = re.compile(r"^pubrec:v1:[0-9a-f]{64}$")
PUBLIC_SCOPE_RE = re.compile(r"^pubscope:v1:[0-9a-f]{64}$")
EDGE_KINDS = {"reference": 0, "supersedes": 1, "retracts": 2}
EDGE_KIND_NAMES = {v: k for k, v in EDGE_KINDS.items()}
STATE_NAMES = {0: "active", 1: "superseded", 2: "retracted"}
SQLITE_CACHE_KIB = 32768
MAX_OPEN_FILES_LIMIT = 128


class VerificationFailure(ValueError):
    pass


def fail(code, detail=""):
    raise VerificationFailure(code + (":" + detail if detail else ""))


def _dup_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            fail("duplicate-json-key", str(key))
        result[key] = value
    return result


def _bad_constant(value):
    fail("invalid-json-constant", str(value))


def _bad_float(token):
    fail("floating-point-not-allowed", token)


def strict_json_loads(data):
    if isinstance(data, bytes):
        try:
            text = data.decode("utf-8")
        except UnicodeError:
            fail("invalid-utf8")
    else:
        text = data
    try:
        return json.loads(text, object_pairs_hook=_dup_keys,
                          parse_constant=_bad_constant, parse_float=_bad_float)
    except VerificationFailure:
        raise
    except (json.JSONDecodeError, ValueError, UnicodeError) as error:
        fail("malformed-json", str(error)[:80])


def _canonical_quote(text):
    try:
        text.encode("utf-8")
    except UnicodeError:
        fail("invalid-unicode-surrogate")
    return json.dumps(text, ensure_ascii=False)


def _canonical_check(value):
    if value is None or value is True or value is False:
        return
    if type(value) is int:
        if abs(value) > MAX_CANONICAL_INTEGER:
            fail("integer-out-of-range")
        return
    if isinstance(value, str):
        _canonical_quote(value)
        return
    if isinstance(value, (list, tuple)):
        for item in value:
            _canonical_check(item)
        return
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str):
                fail("non-string-json-key")
            _canonical_quote(key)
            _canonical_check(child)
        return
    fail("unsupported-json-value-type")


def canonical_json_bytes(value):
    _canonical_check(value)
    # Independent implementation: direct sorted-key encoder with UTF-16 order.
    def encode(item):
        if item is None:
            return b"null"
        if item is True:
            return b"true"
        if item is False:
            return b"false"
        if type(item) is int:
            return str(item).encode("ascii")
        if isinstance(item, str):
            return _canonical_quote(item).encode("utf-8")
        if isinstance(item, (list, tuple)):
            return b"[" + b",".join(encode(x) for x in item) + b"]"
        if isinstance(item, dict):
            keys = sorted(item.keys(), key=lambda k: k.encode("utf-16-be"))
            return b"{" + b",".join(
                _canonical_quote(k).encode("utf-8") + b":" + encode(item[k])
                for k in keys) + b"}"
        fail("unsupported-json-value-type")
    # Fast path for all-ASCII scalar/key trees, with identical restricted semantics.
    def eligible(item):
        stack = [item]
        while stack:
            x = stack.pop()
            if x is None or x is True or x is False:
                continue
            if type(x) is int:
                if abs(x) > MAX_CANONICAL_INTEGER:
                    return False
                continue
            if isinstance(x, str):
                if not x.isascii():
                    return False
                continue
            if isinstance(x, (list, tuple)):
                stack.extend(x)
                continue
            if isinstance(x, dict):
                for k, v in x.items():
                    if not isinstance(k, str) or not k.isascii():
                        return False
                    stack.append(v)
                continue
            return False
        return True
    if eligible(value):
        return json.dumps(value, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"), allow_nan=False).encode("ascii")
    return encode(value)


def canonical_line(value):
    return canonical_json_bytes(value) + b"\n"


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def hash_json(value):
    return sha256_bytes(canonical_json_bytes(value))


def _read_regular(path, limit, code):
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        fail(code + "-missing-or-symlink", str(p)[:120])
    size = p.stat().st_size
    if size > limit:
        fail(code + "-too-large", str(size))
    return p.read_bytes()


def _safe_relative(root, relative):
    if not isinstance(relative, str) or not relative or relative.startswith("/"):
        fail("invalid-relative-path", str(relative)[:80])
    parts = Path(relative).parts
    if any(part in ("..", "") for part in parts):
        fail("path-traversal", relative)
    target = Path(root) / relative
    # Check each existing component not symlink.
    cursor = Path(root)
    for part in parts:
        cursor = cursor / part
        if cursor.is_symlink():
            fail("symlink-path-escape", relative)
    try:
        target.resolve().relative_to(Path(root).resolve())
    except ValueError:
        fail("path-outside-store", relative)
    return target


def _check_jsonl_file(path, limit, max_record):
    raw = _read_regular(path, limit, "file")
    if raw and not raw.endswith(b"\n"):
        fail("truncated-jsonl")
    if b"\n\n" in raw:
        fail("blank-jsonl-line")
    return raw


def validate_record_shape_and_semantics(record, protocol):
    if not isinstance(record, dict) or set(record) != {
            "schema", "schema_version", "record_type", "record_id", "content"}:
        fail("record-envelope-invalid")
    if record["schema"] != SCHEMA_ID or record["schema_version"] != SCHEMA_VERSION:
        fail("record-schema-version-invalid")
    record_type = record["record_type"]
    if record_type not in RECORD_TYPES:
        fail("record-type-invalid")
    content = record["content"]
    if not isinstance(content, dict):
        fail("record-content-invalid")
    # Duplicate keys already rejected by strict parser.
    common = {
        "partition_key", "payload_text", "private_note", "source_pin",
        "privacy", "status", "evidence_tier", "reason_codes", "references",
        "reversibility",
    }
    extra = {
        "ObservationRecord": {"observation_kind"},
        "RelationshipRecord": {"relationship"},
        "DecisionRecord": {"outcome"},
        "ReviewRecord": {"verdict", "target_record_ids", "reviewer_kind"},
        "VerificationReceipt": {"checks"},
    }[record_type]
    if set(content) != common | extra:
        fail("record-content-fields-invalid")
    if not isinstance(content["partition_key"], str) or not 1 <= len(content["partition_key"]) <= 160:
        fail("invalid-partition-key")
    if not isinstance(content["payload_text"], str) or not isinstance(content["private_note"], str):
        fail("invalid-private-fields")
    if not isinstance(content["source_pin"], str) or not HEX64_RE.match(content["source_pin"]):
        fail("invalid-source-pin")
    if content["privacy"] != {"classification": "private-synthetic"}:
        fail("invalid-private-classification")
    reasons = content["reason_codes"]
    if (not isinstance(reasons, list) or not reasons or reasons != sorted(set(reasons))
            or any(not isinstance(r, str) or not REASON_RE.match(r) for r in reasons)):
        fail("invalid-reason-codes")
    refs = content["references"]
    if (not isinstance(refs, list) or refs != sorted(set(refs))
            or any(not isinstance(r, str) or not RECORD_ID_RE.match(r) for r in refs)):
        fail("invalid-references")
    rev = content["reversibility"]
    if not isinstance(rev, dict) or set(rev) != {"supersedes", "retracts"}:
        fail("invalid-reversibility")
    for k in ("supersedes", "retracts"):
        values = rev[k]
        if (not isinstance(values, list) or values != sorted(set(values))
                or any(not isinstance(r, str) or not RECORD_ID_RE.match(r) for r in values)):
            fail("invalid-reversibility-list")
    if set(rev["supersedes"]) & set(rev["retracts"]):
        fail("conflicting-reversibility-links")
    status = content["status"]
    tier = content["evidence_tier"]
    if status not in STATUSES or tier not in TIERS:
        fail("invalid-status-or-tier")
    if record_type == "ObservationRecord":
        if content["observation_kind"] not in ("occurrence", "missing-reference", "temporal-claim", "payload-observation"):
            fail("invalid-observation-kind")
        if status not in ("observed", "candidate-only", "unresolved", "ambiguous", "conflicting", "inferred", "refused"):
            fail("invalid-observation-status")
        if tier in ("policy-decision", "review-adjudication", "verification-receipt"):
            fail("invalid-observation-tier")
    elif record_type == "RelationshipRecord":
        if content["relationship"] not in RELATIONSHIPS:
            fail("invalid-relationship")
        if status not in ("candidate-only", "unresolved", "ambiguous", "conflicting", "inferred", "refused"):
            fail("invalid-relationship-status")
        if tier not in ("layer-4-byte-identical-content", "layer-5-probable-intended-resource", "layer-6-ambiguous-or-unresolved"):
            fail("invalid-relationship-tier")
        if not refs:
            fail("relationship-missing-references")
    elif record_type == "DecisionRecord":
        if content["outcome"] not in DECISION_OUTCOMES:
            fail("invalid-decision-outcome")
        if status not in ("candidate-only", "unresolved", "ambiguous", "conflicting", "refused"):
            fail("invalid-decision-status")
        if tier != "policy-decision":
            fail("invalid-decision-tier")
        if not refs:
            fail("decision-missing-references")
    elif record_type == "ReviewRecord":
        verdict = content["verdict"]
        if verdict not in REVIEW_VERDICTS:
            fail("invalid-review-verdict")
        targets = content["target_record_ids"]
        if (not isinstance(targets, list) or not targets or targets != sorted(set(targets))
                or any(not isinstance(r, str) or not RECORD_ID_RE.match(r) for r in targets)):
            fail("invalid-review-targets")
        if not set(targets).issubset(set(refs)):
            fail("review-targets-not-in-references")
        if content["reviewer_kind"] != "simulated-synthetic":
            fail("invalid-reviewer-kind")
        if status not in ("observed", "refused"):
            fail("invalid-review-status")
        if tier != "review-adjudication":
            fail("invalid-review-tier")
        if verdict == "correct":
            if rev["supersedes"] != targets or rev["retracts"]:
                fail("review-correct-link-mismatch")
        elif verdict == "retract":
            if rev["retracts"] != targets or rev["supersedes"]:
                fail("review-retract-link-mismatch")
        elif rev["supersedes"] or rev["retracts"]:
            fail("review-confirm-refuse-link-invalid")
    elif record_type == "VerificationReceipt":
        checks = content["checks"]
        if (not isinstance(checks, list) or not checks or checks != sorted(set(checks))
                or any(not isinstance(c, str) or not c for c in checks)):
            fail("invalid-receipt-checks")
        if status not in ("verified-context", "refused"):
            fail("invalid-receipt-status")
        if tier != "verification-receipt":
            fail("invalid-receipt-tier")
    record_id = record["record_id"]
    if not isinstance(record_id, str) or not RECORD_ID_RE.match(record_id):
        fail("invalid-record-id")
    content_bytes = canonical_json_bytes(content)
    id_q = canonical_json_bytes(record_id)
    type_q = canonical_json_bytes(record_type)
    schema_q = canonical_json_bytes(record["schema"])
    version_q = canonical_json_bytes(record["schema_version"])
    identity = (b'{"content":' + content_bytes + b',"record_type":' + type_q
                + b',"schema":' + schema_q + b',"schema_version":' + version_q + b'}')
    if record_id != "rec:v1:" + sha256_bytes(identity):
        fail("record-id-mismatch")
    canonical = (b'{"content":' + content_bytes + b',"record_id":' + id_q
                 + b',"record_type":' + type_q + b',"schema":' + schema_q
                 + b',"schema_version":' + version_q + b'}\n')
    if len(canonical) - 1 > protocol["records"]["max_record_bytes"]:
        fail("record-too-large")
    return canonical


def logical_bucket(key):
    if not isinstance(key, str) or not key:
        fail("invalid-partition-key")
    return int(hash_json({"domain": LOGICAL_BUCKET_DOMAIN, "partition_key": key})[:16], 16) % LOGICAL_BUCKET_COUNT


def physical_partition(key, count):
    return logical_bucket(key) % count


def derive_public_id(scope, ordinal):
    if not isinstance(scope, str) or not PUBLIC_SCOPE_RE.match(scope):
        fail("invalid-public-scope")
    if type(ordinal) is not int or ordinal < 0:
        fail("invalid-public-ordinal")
    return PUBLIC_RECORD_ID_PREFIX + hash_json({
        "kind": PUBLIC_RECORD_KIND, "scope_id": scope, "ordinal": ordinal})


def synthetic_scope(seed, label):
    return PUBLIC_SCOPE_PREFIX + sha256_bytes(
        ("scope|" + seed + "|" + label).encode("utf-8"))


def parse_record_line(raw, protocol):
    if not raw or not raw.endswith(b"\n"):
        fail("truncated-record-line")
    if len(raw) - 1 > protocol["records"]["max_record_bytes"]:
        fail("record-too-large")
    record = strict_json_loads(raw)
    canonical = validate_record_shape_and_semantics(record, protocol)
    if canonical != raw:
        fail("noncanonical-record-bytes")
    return record, raw


def layout_object(partition_count, segments):
    partitions = []
    for p in range(partition_count):
        segs = sorted(
            [{"segment_id": s["segment_id"], "sha256": s["sha256"],
              "bytes": s["bytes"], "record_count": s["record_count"]}
             for s in segments if s["partition"] == p],
            key=lambda item: item["segment_id"])
        partitions.append({"partition": p, "segments": segs})
    return {
        "schema": "geocities.w5.layout", "version": "1.0",
        "logical_bucket_count": LOGICAL_BUCKET_COUNT,
        "partition_count": partition_count,
        "assignment_rule": PARTITION_ASSIGNMENT_RULE,
        "partitions": partitions,
    }


def _sqlite_ro(path):
    uri = f"file:{Path(path).as_posix()}?mode=ro&immutable=1"
    conn = sqlite3.connect(uri, uri=True, timeout=5)
    conn.execute(f"PRAGMA cache_size=-{SQLITE_CACHE_KIB}")
    conn.execute("PRAGMA temp_store=FILE")
    return conn


def _sqlite_work(path):
    conn = sqlite3.connect(str(path), timeout=10, isolation_level=None)
    conn.execute("PRAGMA journal_mode=OFF")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA locking_mode=EXCLUSIVE")
    conn.execute(f"PRAGMA cache_size=-{SQLITE_CACHE_KIB}")
    conn.execute("PRAGMA temp_store=FILE")
    return conn


def _dir_bytes(path):
    total = 0
    if not path.exists():
        return 0
    for item in path.rglob("*"):
        if item.is_symlink():
            fail("symlink-in-scratch")
        if item.is_file():
            total += item.stat().st_size
    return total


def _merge_store_segments(paths, protocol, max_open_files,
                          entries=None, partition_count=None):
    if max_open_files > MAX_OPEN_FILES_LIMIT or max_open_files < 2:
        fail("invalid-max-open-files")
    if len(paths) > max_open_files:
        fail("verifier-fan-in-limit-exceeded", str(len(paths)))
    readers = []
    heap = []
    counts = [0] * len(paths)
    previous = [None] * len(paths)

    def read_next(file_index, line):
        record, _ = parse_record_line(line, protocol)
        rid = record["record_id"]
        if previous[file_index] is not None and rid <= previous[file_index]:
            fail("segment-order-invalid")
        previous[file_index] = rid
        if entries is not None:
            entry = entries[file_index]
            if physical_partition(record["content"]["partition_key"], partition_count) != entry["partition"]:
                fail("partition-assignment-mismatch")
            counts[file_index] += 1
        return rid, line, record

    try:
        for i, p in enumerate(paths):
            path = Path(p)
            if path.is_symlink() or not path.is_file():
                fail("segment-missing-or-symlink")
            reader = path.open("rb")
            readers.append(reader)
            line = reader.readline(MAX_RECORD_BYTES + 1)
            if len(line) > MAX_RECORD_BYTES:
                fail("record-too-large")
            if line:
                rid, line, record = read_next(i, line)
                heapq.heappush(heap, (rid, i, line, record))
        while heap:
            key, i, line, record = heapq.heappop(heap)
            yield record, line
            following = readers[i].readline(MAX_RECORD_BYTES + 1)
            if len(following) > MAX_RECORD_BYTES:
                fail("record-too-large")
            if following:
                rid, line, record = read_next(i, following)
                heapq.heappush(heap, (rid, i, line, record))
        if entries is not None:
            for i, entry in enumerate(entries):
                if counts[i] != entry["record_count"]:
                    fail("segment-record-count-mismatch")
    finally:
        for reader in readers:
            reader.close()


def verify_store(store_root, protocol, scratch_root):
    store = Path(store_root)
    checks = {}
    failures = []
    recomputed = {}
    scratch = Path(tempfile.mkdtemp(prefix="w5-verify-", dir=str(scratch_root))) if scratch_root else Path(tempfile.mkdtemp(prefix="w5-verify-"))
    sampler_peak = [0]

    def sample():
        val = _dir_bytes(scratch)
        if val > sampler_peak[0]:
            sampler_peak[0] = val

    try:
        # Protocol identity sanity.
        if protocol.get("protocol_id") != PROTOCOL_ID or protocol.get("protocol_version") != PROTOCOL_VERSION:
            fail("protocol-id-version-mismatch")
        if protocol.get("status") != "frozen-before-evaluation" or protocol.get("seed") != PROTOCOL_SEED:
            fail("protocol-freeze-or-seed-mismatch")
        checks["protocol_identity"] = True
        # Current pointer and generation manifest.
        current_raw = _read_regular(store / "current.json", MAX_MANIFEST_BYTES, "current")
        current = strict_json_loads(current_raw)
        if canonical_line(current) != current_raw:
            fail("noncanonical-current-pointer")
        if set(current) != {"schema", "version", "generation_id", "manifest_sha256"} or current["schema"] != CURRENT_SCHEMA or current["version"] != CURRENT_VERSION:
            fail("invalid-current-pointer")
        if not isinstance(current["generation_id"], str) or not current["generation_id"].startswith("gen:v1:") or len(current["generation_id"]) != 71:
            fail("invalid-generation-id")
        manifest_path = _safe_relative(store, "generations/" + current["generation_id"][7:] + ".json")
        manifest_raw = _read_regular(manifest_path, MAX_MANIFEST_BYTES, "generation")
        if sha256_bytes(manifest_raw) != current["manifest_sha256"]:
            fail("generation-manifest-hash-mismatch")
        manifest = strict_json_loads(manifest_raw)
        if canonical_line(manifest) != manifest_raw:
            fail("noncanonical-generation-manifest")
        body = dict(manifest)
        body.pop("generation_id", None)
        if manifest.get("generation_id") != current["generation_id"] or "gen:v1:" + sha256_bytes(canonical_json_bytes(body)) != manifest["generation_id"]:
            fail("generation-id-mismatch")
        checks["generation_manifest_identity"] = True
        # Manifest structural validation.
        required = {"schema", "version", "generation_id", "parent_generation_id",
                    "generation_number", "partition_count", "logical_bucket_count",
                    "assignment_rule", "segment_sets", "segments",
                    "added_record_root_sha256", "added_record_count", "counts", "roots"}
        if set(manifest) != required or manifest["schema"] != GENERATION_SCHEMA or manifest["version"] != GENERATION_VERSION:
            fail("invalid-generation-fields")
        if manifest["logical_bucket_count"] != LOGICAL_BUCKET_COUNT or manifest["assignment_rule"] != PARTITION_ASSIGNMENT_RULE:
            fail("invalid-partition-rule")
        pcount = manifest["partition_count"]
        if type(pcount) is not int or pcount not in (1, 4, 16, 64):
            fail("invalid-partition-count")
        if type(manifest["generation_number"]) is not int or manifest["generation_number"] < 0:
            fail("invalid-generation-number")
        if manifest["generation_number"] == 0 and manifest["parent_generation_id"] is not None:
            fail("initial-generation-parent-invalid")
        parent_manifest = None
        if manifest["generation_number"] > 0:
            parent_id = manifest["parent_generation_id"]
            if not isinstance(parent_id, str) or not parent_id.startswith("gen:v1:") or len(parent_id) != 71:
                fail("invalid-parent-generation")
            parent_path = _safe_relative(store, "generations/" + parent_id[7:] + ".json")
            parent_raw = _read_regular(parent_path, MAX_MANIFEST_BYTES, "parent")
            parent_manifest = strict_json_loads(parent_raw)
            if canonical_line(parent_manifest) != parent_raw or parent_manifest.get("generation_id") != parent_id:
                fail("invalid-parent-manifest")
            if parent_manifest.get("generation_number") != manifest["generation_number"] - 1:
                fail("parent-generation-number-mismatch")
        counts = manifest["counts"]
        if not isinstance(counts, dict) or set(counts) != {
                "record_count", "edge_count", "reference_edge_count",
                "removal_edge_count", "active_count", "superseded_count", "retracted_count"}:
            fail("invalid-counts")
        if any(type(v) is not int or v < 0 for v in counts.values()):
            fail("invalid-count-values")
        roots = manifest["roots"]
        if not isinstance(roots, dict) or set(roots) != {
                "logical_record_root_sha256", "global_edge_root_sha256",
                "layout_root_sha256", "index_logical_root_sha256"}:
            fail("invalid-roots")
        if any(not isinstance(v, str) or not HEX64_RE.match(v) for v in roots.values()):
            fail("invalid-root-hash")
        if not HEX64_RE.match(str(manifest["added_record_root_sha256"])) or type(manifest["added_record_count"]) is not int or manifest["added_record_count"] < 0:
            fail("invalid-added-record-metadata")
        segments = manifest["segments"]
        if not isinstance(segments, list):
            fail("invalid-segments")
        set_ids = manifest["segment_sets"]
        if not isinstance(set_ids, list) or set_ids != sorted(set(set_ids)):
            fail("invalid-segment-sets")
        by_set = {}
        seen_seg = set()
        segment_paths = []
        for entry in segments:
            if not isinstance(entry, dict) or set(entry) != {"segment_id", "path", "set_id", "sha256", "bytes", "record_count", "partition"}:
                fail("invalid-segment-entry")
            sha = entry["sha256"]
            if not isinstance(sha, str) or not HEX64_RE.match(sha) or entry["segment_id"] != "seg:v1:" + sha:
                fail("segment-id-mismatch")
            if entry["segment_id"] in seen_seg:
                fail("duplicate-segment-id")
            seen_seg.add(entry["segment_id"])
            set_id = entry["set_id"]
            if not isinstance(set_id, str) or not set_id.startswith("set:v1:") or len(set_id) != 71:
                fail("invalid-segment-set-id")
            expected_path = f"segment-sets/{set_id[7:]}/{sha}.jsonl"
            if entry["path"] != expected_path:
                fail("segment-path-mismatch")
            if type(entry["partition"]) is not int or not 0 <= entry["partition"] < pcount:
                fail("segment-partition-invalid")
            if type(entry["bytes"]) is not int or entry["bytes"] < 0 or type(entry["record_count"]) is not int or entry["record_count"] < 0:
                fail("segment-size-invalid")
            seg_path = _safe_relative(store, expected_path)
            raw_seg = _read_regular(seg_path, 1024 * 1024 * 1024, "segment")
            if len(raw_seg) != entry["bytes"] or sha256_bytes(raw_seg) != sha:
                fail("segment-hash-size-mismatch")
            segment_paths.append((seg_path, entry))
            by_set.setdefault(set_id, []).append(sha)
        expected_sets = {}
        for set_id, shas in by_set.items():
            set_body = {"schema": SEGMENT_SET_SCHEMA, "version": SEGMENT_SET_VERSION,
                        "segment_sha256s": sorted(shas)}
            if "set:v1:" + sha256_bytes(canonical_json_bytes(set_body)) != set_id:
                fail("segment-set-id-mismatch")
            expected_sets[set_id] = sorted(shas)
        if sorted(expected_sets) != set_ids:
            fail("segment-sets-list-mismatch")
        layout_root = sha256_bytes(canonical_json_bytes(layout_object(pcount, segments)))
        if layout_root != roots["layout_root_sha256"]:
            fail("layout-root-mismatch")
        checks["manifests_and_segment_fixity"] = True
        # Global replay using independent SQLite.
        work_db = scratch / "verify.sqlite"
        conn = _sqlite_work(work_db)
        conn.executescript("""
            CREATE TABLE records(id BLOB PRIMARY KEY, rtype INTEGER NOT NULL, state INTEGER,
                remaining INTEGER NOT NULL DEFAULT 0, active_incoming INTEGER NOT NULL DEFAULT 0,
                retired_state INTEGER NOT NULL DEFAULT 0) WITHOUT ROWID;
            CREATE TABLE edges(source BLOB NOT NULL, target BLOB NOT NULL, kind INTEGER NOT NULL,
                PRIMARY KEY(source, target, kind)) WITHOUT ROWID;
            CREATE TABLE reviews(source BLOB NOT NULL, target BLOB NOT NULL, verdict TEXT NOT NULL,
                PRIMARY KEY(source, target)) WITHOUT ROWID;
        """)
        logical_hasher = hashlib.sha256()
        edge_hasher = hashlib.sha256()
        record_count = 0
        edge_count = 0
        reference_count = 0
        removal_count = 0
        record_rows = []
        edge_rows = []
        review_rows = []
        conn.execute("BEGIN")
        for record, raw in _merge_store_segments(
                [p for p, _ in segment_paths], protocol,
                protocol["partitioning"]["max_open_files"],
                entries=[entry for _, entry in segment_paths],
                partition_count=pcount):
            rid = record["record_id"]
            blob = bytes.fromhex(rid[7:])
            logical_hasher.update(canonical_line({"record_id": rid, "record_sha256": sha256_bytes(raw)}))
            content = record["content"]
            edges_local = [("reference", t) for t in content["references"]]
            edges_local += [("supersedes", t) for t in content["reversibility"]["supersedes"]]
            edges_local += [("retracts", t) for t in content["reversibility"]["retracts"]]
            edges_local.sort(key=lambda x: (x[0], x[1]))
            for kind_name, target in edges_local:
                if target == rid:
                    fail("self-edge")
                target_blob = bytes.fromhex(target[7:])
                kind_code = EDGE_KINDS[kind_name]
                edge_rows.append((blob, target_blob, kind_code))
                edge_hasher.update(canonical_line({
                    "source_record_id": rid, "edge_kind": kind_name,
                    "target_record_id": target}))
                edge_count += 1
                if kind_code == 0:
                    reference_count += 1
                else:
                    removal_count += 1
            record_rows.append((blob, TYPE_CODES[record["record_type"]], rid))
            if record["record_type"] == "ReviewRecord":
                for target in content["target_record_ids"]:
                    review_rows.append((blob, bytes.fromhex(target[7:]), content["verdict"]))
            record_count += 1
            if len(record_rows) >= 1000:
                conn.executemany("INSERT INTO records(id,rtype) VALUES (?,?)",
                                 [(b, t) for b, t, _ in record_rows])
                conn.executemany("INSERT INTO edges(source,target,kind) VALUES (?,?,?)", edge_rows)
                if review_rows:
                    conn.executemany("INSERT INTO reviews(source,target,verdict) VALUES (?,?,?)", review_rows)
                record_rows = []
                edge_rows = []
                review_rows = []
                conn.execute("COMMIT")
                conn.execute("BEGIN")
                sample()
        if record_rows:
            conn.executemany("INSERT INTO records(id,rtype) VALUES (?,?)",
                             [(b, t) for b, t, _ in record_rows])
            conn.executemany("INSERT INTO edges(source,target,kind) VALUES (?,?,?)", edge_rows)
            if review_rows:
                conn.executemany("INSERT INTO reviews(source,target,verdict) VALUES (?,?,?)", review_rows)
        conn.execute("COMMIT")
        sample()
        if record_count != counts["record_count"] or edge_count != counts["edge_count"]:
            fail("global-count-mismatch")
        if reference_count != counts["reference_edge_count"] or removal_count != counts["removal_edge_count"]:
            fail("edge-count-mismatch")
        logical_root = logical_hasher.hexdigest()
        edge_root = edge_hasher.hexdigest()
        if logical_root != roots["logical_record_root_sha256"]:
            fail("logical-record-root-mismatch")
        if edge_root != roots["global_edge_root_sha256"]:
            fail("global-edge-root-mismatch")
        if parent_manifest is None:
            if (manifest["added_record_count"] != record_count
                    or manifest["added_record_root_sha256"] != logical_root):
                fail("base-added-record-root-mismatch")
        else:
            parent_sets = set(parent_manifest.get("segment_sets", []))
            new_entries = [entry for _, entry in segment_paths
                           if entry["set_id"] not in parent_sets]
            if sum(entry["record_count"] for entry in new_entries) != manifest["added_record_count"]:
                fail("added-record-count-mismatch")
            added_hasher = hashlib.sha256()
            new_paths = [_safe_relative(store, entry["path"]) for entry in new_entries]
            for record, raw in _merge_store_segments(
                    new_paths, protocol, protocol["partitioning"]["max_open_files"],
                    entries=new_entries, partition_count=pcount):
                added_hasher.update(canonical_line({
                    "record_id": record["record_id"],
                    "record_sha256": sha256_bytes(raw)}))
            if added_hasher.hexdigest() != manifest["added_record_root_sha256"]:
                fail("added-record-root-mismatch")
        # Global semantic evidence checks.
        if conn.execute("SELECT 1 FROM edges WHERE source = target LIMIT 1").fetchone():
            fail("self-edge")
        if conn.execute("SELECT 1 FROM edges e LEFT JOIN records r ON r.id=e.target WHERE r.id IS NULL LIMIT 1").fetchone():
            fail("dangling-reference")
        if conn.execute("""SELECT 1 FROM records d WHERE d.rtype=? AND NOT EXISTS (
                SELECT 1 FROM edges e JOIN records t ON t.id=e.target
                WHERE e.source=d.id AND e.kind=0 AND t.rtype != ?) LIMIT 1""",
                (TYPE_CODES["DecisionRecord"], TYPE_CODES["DecisionRecord"])).fetchone():
            fail("decision-without-non-decision-basis")
        conn.execute("BEGIN")
        conn.execute("CREATE TABLE incoming(target BLOB PRIMARY KEY, c INTEGER NOT NULL) WITHOUT ROWID")
        conn.execute("INSERT INTO incoming SELECT target, COUNT(*) FROM edges WHERE kind != 0 GROUP BY target")
        conn.execute("""UPDATE records SET remaining = COALESCE(
            (SELECT c FROM incoming WHERE incoming.target=records.id),0)""")
        conn.execute("DROP TABLE incoming")
        conn.execute("CREATE TABLE queue(id BLOB PRIMARY KEY) WITHOUT ROWID")
        conn.execute("INSERT INTO queue SELECT id FROM records WHERE remaining=0")
        conn.execute("COMMIT")
        processed = 0
        while True:
            rows = conn.execute("SELECT id FROM queue ORDER BY id LIMIT 1000").fetchall()
            if not rows:
                break
            conn.execute("BEGIN")
            for (rid_blob,) in rows:
                conn.execute("DELETE FROM queue WHERE id=?", (rid_blob,))
                row = conn.execute("SELECT state, active_incoming, retired_state FROM records WHERE id=?", (rid_blob,)).fetchone()
                state = 0 if row[1] == 0 else row[2]
                conn.execute("UPDATE records SET state=? WHERE id=?", (state, rid_blob))
                processed += 1
                outgoing = conn.execute("SELECT target, kind FROM edges WHERE source=? AND kind!=0 ORDER BY target, kind", (rid_blob,)).fetchall()
                for target, kind in outgoing:
                    trow = conn.execute("SELECT remaining, active_incoming, retired_state FROM records WHERE id=?", (target,)).fetchone()
                    remaining = trow[0] - 1
                    active_incoming = trow[1]
                    retired = trow[2]
                    if state == 0:
                        active_incoming += 1
                        if active_incoming > 1:
                            fail("multiple-active-removal-sources")
                        retired = 1 if kind == 1 else 2
                    conn.execute("UPDATE records SET remaining=?, active_incoming=?, retired_state=? WHERE id=?",
                                 (remaining, active_incoming, retired, target))
                    if remaining == 0:
                        conn.execute("INSERT OR IGNORE INTO queue(id) VALUES (?)", (target,))
            conn.execute("COMMIT")
            sample()
        if processed != record_count:
            fail("removal-graph-cycle")
        if conn.execute("""SELECT 1 FROM reviews rev JOIN records r ON r.id=rev.source
                WHERE r.state=0 GROUP BY rev.target HAVING COUNT(DISTINCT rev.verdict)>1 LIMIT 1""").fetchone():
            fail("contradictory-active-reviews")
        state_counts = {"active": 0, "superseded": 0, "retracted": 0}
        for state, n in conn.execute("SELECT state, COUNT(*) FROM records GROUP BY state"):
            state_counts[STATE_NAMES[state]] = n
        edge_counts = {"reference": 0, "supersedes": 0, "retracts": 0}
        for kind, n in conn.execute("SELECT kind, COUNT(*) FROM edges GROUP BY kind"):
            edge_counts[EDGE_KIND_NAMES[kind]] = n
        if (state_counts["active"] != counts["active_count"]
                or state_counts["superseded"] != counts["superseded_count"]
                or state_counts["retracted"] != counts["retracted_count"]):
            fail("state-count-mismatch")
        if (edge_counts["reference"] != counts["reference_edge_count"]
                or edge_counts["supersedes"] + edge_counts["retracts"] != counts["removal_edge_count"]):
            fail("edge-kind-count-mismatch")
        checks["global_graph_and_roots"] = True
        # Index verification: logical root computed from stored index and row equality.
        expected_index_hasher = hashlib.sha256()
        for blob, rtype, state in conn.execute("SELECT id,rtype,state FROM records ORDER BY id"):
            expected_index_hasher.update(canonical_line({
                "kind": "record", "record_id": "rec:v1:" + bytes(blob).hex(),
                "record_type": TYPE_NAMES[rtype], "state": STATE_NAMES[state]}))
        for source, target, kind in conn.execute("SELECT source,target,kind FROM edges ORDER BY source,target,kind"):
            expected_index_hasher.update(canonical_line({
                "kind": "edge", "source_record_id": "rec:v1:" + bytes(source).hex(),
                "target_record_id": "rec:v1:" + bytes(target).hex(),
                "edge_kind": EDGE_KIND_NAMES[kind]}))
        expected_index_root = expected_index_hasher.hexdigest()
        if expected_index_root != roots["index_logical_root_sha256"]:
            fail("manifest-index-root-mismatch")
        index_path = store / "index.sqlite"
        if index_path.is_symlink() or not index_path.is_file():
            fail("index-missing-or-symlink")
        try:
            idx = _sqlite_ro(index_path)
            meta = {k: v for k, v in idx.execute("SELECT key,value FROM meta").fetchall()}
            required_meta = {"schema", "version", "logical_record_root_sha256",
                             "global_edge_root_sha256", "index_logical_root_sha256",
                             "record_count", "edge_count", "active_count",
                             "superseded_count", "retracted_count"}
            if set(meta) != required_meta:
                fail("index-meta-fields-invalid")
            if meta["schema"] != INDEX_SCHEMA or meta["version"] != INDEX_VERSION:
                fail("index-schema-invalid")
            if (meta["logical_record_root_sha256"] != logical_root
                    or meta["global_edge_root_sha256"] != edge_root
                    or meta["index_logical_root_sha256"] != expected_index_root):
                fail("index-meta-root-mismatch")
            if int(meta["record_count"]) != record_count or int(meta["edge_count"]) != edge_count:
                fail("index-meta-count-mismatch")
            if int(meta["active_count"]) != state_counts["active"] or int(meta["superseded_count"]) != state_counts["superseded"] or int(meta["retracted_count"]) != state_counts["retracted"]:
                fail("index-meta-state-mismatch")
            stored_rows = idx.execute("SELECT id,rtype,state FROM records ORDER BY id")
            expected_rows = conn.execute("SELECT id,rtype,state FROM records ORDER BY id")
            for a, b in zip(stored_rows, expected_rows):
                if a != b:
                    fail("stored-index-record-mismatch")
            if stored_rows.fetchone() is not None or expected_rows.fetchone() is not None:
                fail("stored-index-record-count-mismatch")
            stored_edges = idx.execute("SELECT source,target,kind FROM edges ORDER BY source,target,kind")
            expected_edges = conn.execute("SELECT source,target,kind FROM edges ORDER BY source,target,kind")
            for a, b in zip(stored_edges, expected_edges):
                if a != b:
                    fail("stored-index-edge-mismatch")
            if stored_edges.fetchone() is not None or expected_edges.fetchone() is not None:
                fail("stored-index-edge-count-mismatch")
            index_hasher = hashlib.sha256()
            for blob, rtype, state in idx.execute("SELECT id,rtype,state FROM records ORDER BY id"):
                index_hasher.update(canonical_line({
                    "kind": "record", "record_id": "rec:v1:" + bytes(blob).hex(),
                    "record_type": TYPE_NAMES[rtype], "state": STATE_NAMES[state]}))
            for source, target, kind in idx.execute("SELECT source,target,kind FROM edges ORDER BY source,target,kind"):
                index_hasher.update(canonical_line({
                    "kind": "edge", "source_record_id": "rec:v1:" + bytes(source).hex(),
                    "target_record_id": "rec:v1:" + bytes(target).hex(),
                    "edge_kind": EDGE_KIND_NAMES[kind]}))
            stored_index_root = index_hasher.hexdigest()
            idx.close()
        except sqlite3.Error as error:
            fail("index-sqlite-error", str(error))
        if stored_index_root != expected_index_root:
            fail("stored-index-logical-root-mismatch")
        checks["sqlite_index_matches_segments"] = True
        try:
            conn.close()
        except Exception:
            pass
        recomputed.update({
            "generation_id": manifest["generation_id"],
            "partition_count": pcount,
            "record_count": record_count,
            "edge_count": edge_count,
            "reference_edge_count": reference_count,
            "removal_edge_count": removal_count,
            "active_count": state_counts["active"],
            "superseded_count": state_counts["superseded"],
            "retracted_count": state_counts["retracted"],
            "logical_record_root_sha256": logical_root,
            "global_edge_root_sha256": edge_root,
            "layout_root_sha256": layout_root,
            "index_logical_root_sha256": expected_index_root,
        })
        checks["store"] = True
    except VerificationFailure as error:
        failures.append(str(error))
    except (OSError, KeyError, ValueError, TypeError, sqlite3.Error) as error:
        failures.append("store-error:" + str(error)[:160])
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return checks, failures, recomputed, sampler_peak[0]


def _iter_jsonl_file(path, limit_line, max_file=512 * 1024 * 1024):
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        fail("jsonl-file-missing-or-symlink", str(p)[:100])
    if p.stat().st_size > max_file:
        fail("jsonl-file-too-large")
    with p.open("rb") as stream:
        while True:
            line = stream.readline(limit_line + 1)
            if not line:
                return
            if len(line) > limit_line:
                fail("jsonl-line-too-large")
            if not line.endswith(b"\n"):
                fail("jsonl-truncated-line")
            if line == b"\n":
                fail("jsonl-blank-line")
            yield line


def verify_disclosure(store_root, public_root, audit_root, protocol, scratch_root):
    store = Path(store_root)
    public = Path(public_root)
    audit = Path(audit_root)
    checks = {}
    failures = []
    recomputed = {}
    scratch = Path(tempfile.mkdtemp(prefix="w5-verify-disc-", dir=str(scratch_root))) if scratch_root else Path(tempfile.mkdtemp(prefix="w5-verify-disc-"))
    peak = [0]
    conn = None

    def sample():
        value = _dir_bytes(scratch)
        if value > peak[0]:
            peak[0] = value

    try:
        if public.is_symlink() or not public.is_dir():
            fail("public-output-missing-or-symlink")
        if audit.is_symlink() or not audit.is_dir():
            fail("audit-output-missing-or-symlink")
        if audit.resolve() == public.resolve() or public.resolve() in audit.resolve().parents:
            fail("audit-inside-public-output")
        manifest_raw = _read_regular(public / "manifest.json", MAX_RECEIPT_BYTES, "public-manifest")
        receipt_raw = _read_regular(public / "disclosure-receipt.json", MAX_RECEIPT_BYTES, "receipt")
        if PRIVATE_MARKER.encode() in manifest_raw + receipt_raw or b"rec:v1:" in manifest_raw + receipt_raw:
            fail("public-receipt-private-leak")
        for legacy_marker in (b"public-projection", b"source_record_id", b"source_bundle_root_sha256", b"geocities.public-projection"):
            if legacy_marker in manifest_raw + receipt_raw:
                fail("deprecated-projection-marker")
        manifest = strict_json_loads(manifest_raw)
        if canonical_line(manifest) != manifest_raw:
            fail("noncanonical-public-manifest")
        receipt = strict_json_loads(receipt_raw)
        if canonical_line(receipt) != receipt_raw:
            fail("noncanonical-disclosure-receipt")
        expected_manifest = {
            "schema": DISCLOSURE_BUNDLE_SCHEMA, "version": DISCLOSURE_BUNDLE_VERSION,
            "record_schema": PUBLIC_SCHEMA_ID, "record_schema_version": PUBLIC_SCHEMA_VERSION,
            "scope_id": receipt.get("scope_id"), "disclosure_policy": receipt.get("disclosure_policy"),
            "public_record_count": receipt.get("public_record_count"),
            "public_record_root_sha256": receipt.get("public_record_root_sha256"),
            "public_id_registry_count": receipt.get("public_id_registry_count"),
            "public_id_registry_sha256": receipt.get("public_id_registry_sha256"),
            "disclosure_receipt_sha256": sha256_bytes(receipt_raw),
        }
        if manifest != expected_manifest:
            fail("public-manifest-receipt-mismatch")
        if set(receipt) != {
                "schema", "version", "scope_id", "disclosure_policy",
                "public_record_count", "public_record_root_sha256",
                "public_id_registry_count", "public_id_registry_sha256", "statement"}:
            fail("disclosure-receipt-fields-invalid")
        if receipt["schema"] != DISCLOSURE_RECEIPT_SCHEMA or receipt["version"] != DISCLOSURE_RECEIPT_VERSION:
            fail("disclosure-receipt-schema-invalid")
        scope = receipt["scope_id"]
        if not isinstance(scope, str) or not PUBLIC_SCOPE_RE.match(scope):
            fail("invalid-public-scope")
        if receipt["disclosure_policy"] != {
                "id": DISCLOSURE_POLICY_ID, "version": DISCLOSURE_POLICY_VERSION,
                "profile": DISCLOSURE_POLICY_PROFILE}:
            fail("invalid-disclosure-policy")
        if not isinstance(receipt["statement"], str) or not receipt["statement"]:
            fail("invalid-receipt-statement")
        # Read store current manifest metadata for audit comparison.
        current = strict_json_loads(_read_regular(store / "current.json", MAX_MANIFEST_BYTES, "current"))
        manifest_store = strict_json_loads(_read_regular(
            _safe_relative(store, "generations/" + current["generation_id"][7:] + ".json"),
            MAX_MANIFEST_BYTES, "generation"))
        # SQLite working tables for bounded streaming audit verification.
        db_path = scratch / "disclosure-verify.sqlite"
        conn = _sqlite_work(db_path)
        conn.executescript("""
            CREATE TABLE registry(ordinal INTEGER PRIMARY KEY, public_id TEXT UNIQUE NOT NULL) WITHOUT ROWID;
            CREATE TABLE public(
                public_id TEXT PRIMARY KEY, ordinal INTEGER UNIQUE NOT NULL,
                record_type TEXT NOT NULL, status TEXT NOT NULL,
                evidence_tier TEXT NOT NULL, reason_codes TEXT NOT NULL,
                refs TEXT NOT NULL) WITHOUT ROWID;
            CREATE TABLE public_refs(source_public_id TEXT NOT NULL, target_public_id TEXT NOT NULL,
                PRIMARY KEY(source_public_id, target_public_id)) WITHOUT ROWID;
            CREATE TABLE map(private_record_id TEXT PRIMARY KEY, public_record_id TEXT,
                public_ordinal INTEGER, disclosed INTEGER NOT NULL,
                record_type TEXT NOT NULL, reason TEXT NOT NULL) WITHOUT ROWID;
        """)
        conn.execute("BEGIN")
        # Registry.
        registry_hasher = hashlib.sha256()
        registry_count = 0
        reg_rows = []
        for line in _iter_jsonl_file(public / "public-id-registry.jsonl", MAX_RECORD_BYTES):
            entry = strict_json_loads(line)
            if canonical_line(entry) != line:
                fail("noncanonical-registry-line")
            if set(entry) != {"ordinal", "public_record_id"}:
                fail("registry-fields-invalid")
            expected_id = derive_public_id(scope, entry["ordinal"])
            if entry["public_record_id"] != expected_id:
                fail("public-id-derivation-mismatch")
            if entry["ordinal"] != registry_count:
                fail("registry-ordinal-order-mismatch")
            reg_rows.append((entry["ordinal"], entry["public_record_id"]))
            if len(reg_rows) >= 1000:
                conn.executemany("INSERT INTO registry(ordinal, public_id) VALUES (?, ?)", reg_rows)
                reg_rows = []
            registry_hasher.update(line)
            registry_count += 1
        if reg_rows:
            conn.executemany("INSERT INTO registry(ordinal, public_id) VALUES (?, ?)", reg_rows)
        if registry_count != receipt["public_id_registry_count"]:
            fail("registry-count-mismatch")
        if registry_hasher.hexdigest() != receipt["public_id_registry_sha256"]:
            fail("registry-root-mismatch")
        # Public records.
        public_hash = hashlib.sha256()
        public_count = 0
        pub_rows = []
        ref_rows = []
        seen_public_ids = set()

        def scan_private_strings(value):
            if isinstance(value, str):
                if PRIVATE_MARKER in value or re.search(r"(?<![a-z])rec:v1:[0-9a-f]{64}", value):
                    fail("public-private-value-leak")
                for legacy_marker in ("public-projection", "source_record_id", "source_bundle_root_sha256", "geocities.public-projection"):
                    if legacy_marker in value:
                        fail("deprecated-projection-marker")
            elif isinstance(value, list):
                for item in value:
                    scan_private_strings(item)
            elif isinstance(value, dict):
                for key, val in value.items():
                    if PRIVATE_MARKER in key:
                        fail("public-private-key-leak")
                    for legacy_marker in ("public-projection", "source_record_id", "source_bundle_root_sha256", "geocities.public-projection"):
                        if legacy_marker in key:
                            fail("deprecated-projection-marker")
                    scan_private_strings(val)

        for line in _iter_jsonl_file(public / "records.jsonl", MAX_RECORD_BYTES):
            record = strict_json_loads(line)
            if canonical_line(record) != line:
                fail("noncanonical-public-record")
            required = {"schema", "schema_version", "public_record_id", "public_ordinal",
                        "record_type", "status", "evidence_tier", "reason_codes",
                        "public_record_refs", "privacy", "provenance", "disclosure_policy"}
            if set(record) != required:
                fail("public-record-fields-invalid")
            if record["schema"] != PUBLIC_SCHEMA_ID or record["schema_version"] != PUBLIC_SCHEMA_VERSION:
                fail("public-record-schema-invalid")
            if record["public_ordinal"] != public_count:
                fail("public-ordinal-order-mismatch")
            expected_pub = derive_public_id(scope, public_count)
            if record["public_record_id"] != expected_pub:
                fail("public-record-id-mismatch")
            if record["record_type"] not in PUBLIC_TYPES:
                fail("public-record-type-invalid")
            if record["status"] not in STATUSES or record["evidence_tier"] not in TIERS:
                fail("public-status-tier-invalid")
            reasons = record["reason_codes"]
            if (not isinstance(reasons, list) or reasons != sorted(set(reasons))
                    or any(r not in PUBLIC_ALLOWED_REASONS for r in reasons)):
                fail("public-reason-codes-invalid")
            refs = record["public_record_refs"]
            if (not isinstance(refs, list) or refs != sorted(set(refs))
                    or any(not isinstance(r, str) or not PUBLIC_ID_RE.match(r) for r in refs)):
                fail("public-record-refs-invalid")
            if record["privacy"] != {"classification": "public"}:
                fail("public-privacy-invalid")
            if record["provenance"] != PUBLIC_PROVENANCE:
                fail("public-provenance-invalid")
            if record["disclosure_policy"] != {
                    "id": DISCLOSURE_POLICY_ID, "version": DISCLOSURE_POLICY_VERSION,
                    "profile": DISCLOSURE_POLICY_PROFILE}:
                fail("public-policy-invalid")
            scan_private_strings(record)
            pub_id = record["public_record_id"]
            seen_public_ids.add(pub_id)
            pub_rows.append((pub_id, public_count, record["record_type"], record["status"],
                             record["evidence_tier"], "\n".join(reasons), "\n".join(refs)))
            for ref in refs:
                ref_rows.append((pub_id, ref))
            if len(pub_rows) >= 1000:
                conn.executemany("INSERT INTO public(public_id, ordinal, record_type, status, evidence_tier, reason_codes, refs) VALUES (?,?,?,?,?,?,?)", pub_rows)
                conn.executemany("INSERT OR IGNORE INTO public_refs(source_public_id, target_public_id) VALUES (?,?)", ref_rows)
                pub_rows = []
                ref_rows = []
            public_hash.update(line)
            public_count += 1
        if pub_rows:
            conn.executemany("INSERT INTO public(public_id, ordinal, record_type, status, evidence_tier, reason_codes, refs) VALUES (?,?,?,?,?,?,?)", pub_rows)
            conn.executemany("INSERT OR IGNORE INTO public_refs(source_public_id, target_public_id) VALUES (?,?)", ref_rows)
        conn.execute("COMMIT")
        sample()
        if public_count != receipt["public_record_count"]:
            fail("public-record-count-mismatch")
        if public_hash.hexdigest() != receipt["public_record_root_sha256"]:
            fail("public-record-root-mismatch")
        if registry_count != public_count:
            fail("registry-public-count-mismatch")
        if conn.execute("SELECT COUNT(*) FROM registry r LEFT JOIN public p ON p.ordinal=r.ordinal AND p.public_id=r.public_id WHERE p.public_id IS NULL").fetchone()[0] != 0:
            fail("registry-public-id-mismatch")
        if conn.execute("SELECT COUNT(*) FROM public_refs pr LEFT JOIN public p ON p.public_id=pr.target_public_id WHERE p.public_id IS NULL").fetchone()[0] != 0:
            fail("public-reference-dangling")
        # Audit mapping.
        audit_manifest_raw = _read_regular(audit / "manifest.json", MAX_RECEIPT_BYTES, "audit-manifest")
        audit_manifest = strict_json_loads(audit_manifest_raw)
        if canonical_line(audit_manifest) != audit_manifest_raw:
            fail("noncanonical-audit-manifest")
        if set(audit_manifest) != {
                "schema", "version", "source_generation_id",
                "source_logical_record_root_sha256", "scope_id",
                "public_record_count", "public_record_root_sha256",
                "mapping_count", "mapping_root_sha256"}:
            fail("audit-manifest-fields-invalid")
        if audit_manifest["schema"] != PRIVATE_AUDIT_SCHEMA or audit_manifest["version"] != PRIVATE_AUDIT_VERSION:
            fail("audit-manifest-schema-invalid")
        if (audit_manifest["scope_id"] != scope
                or audit_manifest["public_record_count"] != receipt["public_record_count"]
                or audit_manifest["public_record_root_sha256"] != receipt["public_record_root_sha256"]):
            fail("audit-public-pin-mismatch")
        if (audit_manifest["source_generation_id"] != manifest_store["generation_id"]
                or audit_manifest["source_logical_record_root_sha256"] != manifest_store["roots"]["logical_record_root_sha256"]):
            fail("audit-source-generation-mismatch")
        map_hasher = hashlib.sha256()
        mapping_count = 0
        map_rows = []
        conn.execute("BEGIN")
        for line in _iter_jsonl_file(audit / "mapping.jsonl", MAX_RECORD_BYTES):
            row = strict_json_loads(line)
            if canonical_line(row) != line:
                fail("noncanonical-audit-mapping-row")
            if set(row) != {"private_record_id", "public_record_id", "public_ordinal", "disclosed", "record_type", "reason"}:
                fail("audit-mapping-fields-invalid")
            if not isinstance(row["private_record_id"], str) or not RECORD_ID_RE.match(row["private_record_id"]):
                fail("audit-private-id-invalid")
            if row["disclosed"]:
                if row["record_type"] not in PUBLIC_TYPES or row["public_record_id"] is None or type(row["public_ordinal"]) is not int or row["reason"] != "public-record":
                    fail("audit-disclosed-row-invalid")
                if row["public_record_id"] != derive_public_id(scope, row["public_ordinal"]):
                    fail("audit-public-id-mismatch")
            else:
                if row["record_type"] not in WITHHELD_TYPES or row["public_record_id"] is not None or row["public_ordinal"] is not None or row["reason"] != "withheld-record-type":
                    fail("audit-withheld-row-invalid")
            map_rows.append((row["private_record_id"], row["public_record_id"], row["public_ordinal"],
                             1 if row["disclosed"] else 0, row["record_type"], row["reason"]))
            if len(map_rows) >= 1000:
                conn.executemany("INSERT INTO map(private_record_id, public_record_id, public_ordinal, disclosed, record_type, reason) VALUES (?,?,?,?,?,?)", map_rows)
                map_rows = []
            map_hasher.update(line)
            mapping_count += 1
        if map_rows:
            conn.executemany("INSERT INTO map(private_record_id, public_record_id, public_ordinal, disclosed, record_type, reason) VALUES (?,?,?,?,?,?)", map_rows)
        conn.execute("COMMIT")
        sample()
        if mapping_count != audit_manifest["mapping_count"]:
            fail("audit-mapping-count-mismatch")
        if map_hasher.hexdigest() != audit_manifest["mapping_root_sha256"]:
            fail("audit-mapping-root-mismatch")
        if mapping_count != manifest_store["counts"]["record_count"]:
            fail("audit-mapping-record-count-mismatch")
        disclosed_map_count = conn.execute("SELECT COUNT(*) FROM map WHERE disclosed=1").fetchone()[0]
        if disclosed_map_count != public_count or disclosed_map_count != receipt["public_record_count"]:
            fail("audit-disclosed-count-mismatch")
        if conn.execute("SELECT COUNT(*) FROM map m LEFT JOIN public p ON p.ordinal=m.public_ordinal AND p.public_id=m.public_record_id WHERE m.disclosed=1 AND p.public_id IS NULL").fetchone()[0] != 0:
            fail("audit-public-mapping-mismatch")
        # Stream source records and verify mapping/sanitised public content/refs.
        segment_entries = manifest_store["segments"]
        segment_paths = [_safe_relative(store, e["path"]) for e in segment_entries]
        source_count = 0
        allowed_set = PUBLIC_ALLOWED_REASONS
        for source_record, _ in _merge_store_segments(
                segment_paths, protocol, protocol["partitioning"]["max_open_files"],
                entries=segment_entries, partition_count=manifest_store["partition_count"]):
            source_count += 1
            private_id = source_record["record_id"]
            row = conn.execute(
                "SELECT public_record_id, public_ordinal, disclosed, record_type, reason FROM map WHERE private_record_id=?",
                (private_id,)).fetchone()
            if row is None:
                fail("audit-missing-source-record")
            if row[3] != source_record["record_type"]:
                fail("audit-record-type-mismatch")
            content = source_record["content"]
            if row[2] == 1:
                public_row = conn.execute(
                    "SELECT record_type, status, evidence_tier, reason_codes, refs FROM public WHERE public_id=? AND ordinal=?",
                    (row[0], row[1])).fetchone()
                if public_row is None:
                    fail("audit-public-record-missing")
                expected_reasons = "\n".join(sorted(
                    set(content["reason_codes"]) & allowed_set))
                if (public_row[0] != source_record["record_type"]
                        or public_row[1] != content["status"]
                        or public_row[2] != content["evidence_tier"]
                        or public_row[3] != expected_reasons):
                    fail("public-record-sanitisation-mismatch")
                referenced = set(content["references"])
                referenced.update(content["reversibility"]["supersedes"])
                referenced.update(content["reversibility"]["retracts"])
                expected_refs = []
                for target_id in sorted(referenced):
                    target_row = conn.execute(
                        "SELECT public_record_id, disclosed FROM map WHERE private_record_id=?",
                        (target_id,)).fetchone()
                    if target_row is None:
                        fail("audit-reference-missing-mapping")
                    if target_row[1] == 1:
                        expected_refs.append(target_row[0])
                expected_refs = "\n".join(sorted(set(expected_refs)))
                if public_row[4] != expected_refs:
                    fail("public-reference-remap-mismatch")
            else:
                if row[0] is not None or row[1] is not None or row[4] != "withheld-record-type":
                    fail("audit-withheld-row-mismatch")
        if source_count != manifest_store["counts"]["record_count"]:
            fail("audit-source-count-mismatch")
        checks["disclosure_public_and_private_audit"] = True
        recomputed.update({
            "scope_id": scope,
            "public_record_count": receipt["public_record_count"],
            "public_record_root_sha256": receipt["public_record_root_sha256"],
            "public_id_registry_sha256": receipt["public_id_registry_sha256"],
            "disclosure_receipt_sha256": sha256_bytes(receipt_raw),
            "mapping_count": audit_manifest["mapping_count"],
            "mapping_root_sha256": audit_manifest["mapping_root_sha256"],
        })
    except VerificationFailure as error:
        failures.append(str(error))
    except (OSError, KeyError, ValueError, TypeError, sqlite3.Error) as error:
        failures.append("disclosure-error:" + str(error)[:160])
    finally:
        try:
            if conn is not None:
                conn.close()
        except Exception:
            pass
        shutil.rmtree(scratch, ignore_errors=True)
    return checks, failures, recomputed, peak[0]


def verify_vectors(protocol, vectors_path):
    raw = _read_regular(vectors_path, MAX_MANIFEST_BYTES, "vectors")
    vectors = strict_json_loads(raw)
    if vectors.get("schema") != "geocities.w5.golden-vectors" or vectors.get("version") != "1.0":
        fail("golden-vectors-schema-invalid")
    checked = 0
    for vector in vectors.get("vectors", []):
        name = vector.get("name")
        if "canonical_hex" in vector:
            if canonical_json_bytes(vector["value"]).hex() != vector["canonical_hex"]:
                fail("canonical-vector-mismatch", str(name))
        if "record_id" in vector:
            value = vector["value"]
            content_bytes = canonical_json_bytes(value["content"])
            type_q = canonical_json_bytes(value["record_type"])
            schema_q = canonical_json_bytes(SCHEMA_ID)
            version_q = canonical_json_bytes(SCHEMA_VERSION)
            identity = (b'{"content":' + content_bytes + b',"record_type":' + type_q
                        + b',"schema":' + schema_q + b',"schema_version":' + version_q + b'}')
            if "rec:v1:" + sha256_bytes(identity) != vector["record_id"]:
                fail("record-id-vector-mismatch", str(name))
            if "canonical_record_hex" in vector:
                rec = strict_json_loads(bytes.fromhex(vector["canonical_record_hex"]))
                if validate_record_shape_and_semantics(rec, protocol).hex() != vector["canonical_record_hex"]:
                    fail("canonical-record-vector-mismatch", str(name))
        if "logical_bucket" in vector:
            if logical_bucket(vector["value"]["partition_key"]) != vector["logical_bucket"]:
                fail("logical-bucket-vector-mismatch", str(name))
        if "public_record_id" in vector:
            if derive_public_id(vector["value"]["scope_id"], vector["value"]["ordinal"]) != vector["public_record_id"]:
                fail("public-id-vector-mismatch", str(name))
        checked += 1
    return checked


class _NetGuard:
    def __init__(self, log_path=None):
        self.log_path = Path(log_path) if log_path else None
        self.attempts = 0
        self.installed = False
        self.originals = {}

    def _deny(self, operation, address=None):
        self.attempts += 1
        if self.log_path is not None:
            try:
                self.log_path.parent.mkdir(parents=True, exist_ok=True)
                with self.log_path.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps({
                        "pid": os.getpid(), "role": "w5-verifier",
                        "operation": operation, "address": str(address),
                        "attempt": self.attempts}, sort_keys=True) + "\n")
            except OSError:
                pass
        raise RuntimeError("W5_NETWORK_DENIED:" + operation)

    def install(self):
        guard = self
        self.originals = {
            "connect": socket.socket.connect, "connect_ex": socket.socket.connect_ex,
            "create_connection": socket.create_connection,
            "getaddrinfo": socket.getaddrinfo}
        socket.socket.connect = lambda sock, addr: guard._deny("socket.connect", addr)
        socket.socket.connect_ex = lambda sock, addr: guard._deny("socket.connect_ex", addr)
        socket.create_connection = lambda addr, *a, **k: guard._deny("socket.create_connection", addr)
        socket.getaddrinfo = lambda host, port, *a, **k: guard._deny("socket.getaddrinfo", f"{host}:{port}")
        self.installed = True
        return self

    def restore(self):
        if not self.installed:
            return
        socket.socket.connect = self.originals["connect"]
        socket.socket.connect_ex = self.originals["connect_ex"]
        socket.create_connection = self.originals["create_connection"]
        socket.getaddrinfo = self.originals["getaddrinfo"]
        self.installed = False


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    vs = sub.add_parser("verify-store")
    vs.add_argument("--protocol", required=True)
    vs.add_argument("--store", required=True)
    vs.add_argument("--disclosure-public")
    vs.add_argument("--disclosure-audit")
    vs.add_argument("--scratch")
    vs.add_argument("--output", required=True)
    vs.add_argument("--metrics-output")
    vg = sub.add_parser("verify-vectors")
    vg.add_argument("--protocol", required=True)
    vg.add_argument("--vectors", required=True)
    vg.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    guard = _NetGuard(os.environ.get("W5_NETWORK_LOG")).install()
    try:
        protocol_raw = Path(args.protocol).read_bytes()
        try:
            protocol = strict_json_loads(protocol_raw)
        except VerificationFailure as error:
            fail("protocol-json-invalid:" + str(error))
        if args.command == "verify-vectors":
            count = verify_vectors(protocol, args.vectors)
            result = {
                "schema": "geocities.w5.verification", "version": "1.0",
                "command": "verify-vectors", "result": "PASS",
                "checked_vectors": count,
                "protocol_canonical_sha256": hash_json(protocol),
                "network_attempts": guard.attempts,
                "independence": {"imports_w5_decision_modules": False,
                                 "standalone_stdlib_only": True},
            }
            Path(args.output).write_bytes(canonical_line(result))
            print(canonical_line(result).decode(), end="")
            return 0
        if args.command == "verify-store":
            checks, failures, recomputed, scratch_peak = verify_store(
                args.store, protocol, args.scratch)
            if args.disclosure_public or args.disclosure_audit:
                if not args.disclosure_public or not args.disclosure_audit:
                    failures.append("both-disclosure-paths-required")
                else:
                    dchecks, dfailures, drecomputed, disclosure_scratch_peak = verify_disclosure(
                        args.store, args.disclosure_public, args.disclosure_audit,
                        protocol, args.scratch)
                    checks.update(dchecks)
                    failures.extend(dfailures)
                    recomputed.update(drecomputed)
                    if disclosure_scratch_peak > scratch_peak:
                        scratch_peak = disclosure_scratch_peak
            checks["network_attempts_zero"] = guard.attempts == 0
            if guard.attempts != 0:
                failures.append("network-attempts-nonzero")
            result_status = "PASS" if not failures and all(checks.values()) else "FAIL"
            result = {
                "schema": "geocities.w5.verification", "version": "1.0",
                "command": "verify-store", "result": result_status,
                "checks": checks, "failures": sorted(set(failures)),
                "recomputed": recomputed,
                "protocol_canonical_sha256": hash_json(protocol),
                "network_attempts": guard.attempts,
                "independence": {
                    "imports_w5_decision_modules": False,
                    "standalone_stdlib_only": True,
                    "verified_roles": ["store", "disclosure", "audit"],
                },
                "limitations": (
                    "Verification is synthetic-only and procedural; fault injection "
                    "and scoped public IDs do not prove physical power-loss durability "
                    "or eliminate public graph correlation risk."),
            }
            Path(args.output).write_bytes(canonical_line(result))
            if args.metrics_output:
                Path(args.metrics_output).write_bytes(canonical_line({
                    "scratch_peak_bytes": scratch_peak,
                    "network_attempts": guard.attempts}))
            print(canonical_line(result).decode(), end="")
            return 0 if result_status == "PASS" else 1
    except (OSError, VerificationFailure, KeyError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    finally:
        guard.restore()


if __name__ == "__main__":
    raise SystemExit(main())
