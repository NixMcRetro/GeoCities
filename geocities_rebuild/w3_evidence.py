"""W3 research-only evidence record producer, projection and migration.

This module is an experimental, standard-library implementation of the W3
evidence record specification. It is not imported by the main pilot, does not
alter the reconstruction format and is not activated in production serving.
"""

from __future__ import annotations

import argparse
import copy
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile

SCHEMA_ID = "geocities.evidence.record"
SCHEMA_VERSION = "1.0"
BUNDLE_SCHEMA = "geocities.evidence.bundle"
BUNDLE_VERSION = "1.0"
RECORD_TYPES = (
    "ObservationRecord",
    "RelationshipRecord",
    "DecisionRecord",
    "ReviewRecord",
    "VerificationReceipt",
)
STATUSES = (
    "observed",
    "candidate-only",
    "unresolved",
    "ambiguous",
    "conflicting",
    "inferred",
    "refused",
    "verified-exact",
    "verified-byte-identical",
    "verified-context",
)
EVIDENCE_TIERS = (
    "layer-1-original-recorded-identity",
    "layer-2-standards-resolution",
    "layer-3-historical-alias-or-redirect",
    "layer-4-byte-identical-content",
    "layer-5-probable-intended-resource",
    "layer-6-ambiguous-or-unresolved",
    "policy-decision",
    "review-adjudication",
    "verification-receipt",
)
PRIVACY_CLASSES = ("public", "public-synthetic", "private", "private-synthetic", "public-projection")
RELATIONSHIPS = (
    "reference-unresolved",
    "conflicting-versions",
    "contextual-candidate",
    "temporal-ambiguity",
    "source-affine-policy",
    "case-variant-candidate",
)
OUTCOMES = (
    "preserve-unresolved",
    "preserve-conflict",
    "preserve-ambiguity",
    "show-alternatives-refuse-selection",
    "refuse-equivalence",
    "display-exact-capture",
    "display-byte-identical",
    "defer",
    "show-temporal-uncertainty",
)
VERDICTS = ("confirm", "correct", "retract", "refuse")
OBSERVATION_KINDS = ("occurrence", "missing-reference", "temporal-claim", "payload-observation")
TEMPORAL_KINDS = (
    "archive-member-mtime",
    "authored-claim",
    "capture-evidence",
    "inferred-period",
    "unknown",
)
TEMPORAL_PRECISIONS = ("instant", "day", "month", "year", "unknown")
REVIEWER_KINDS = ("human", "independent", "automated")
CONFIDENCE_CATEGORIES = ("not-assessed", "low", "medium", "high")
MAX_CANONICAL_INTEGER = 2**53 - 1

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


class EvidenceError(ValueError):
    """Raised when research evidence data fails a documented invariant."""


def _quote_json_string(value: str) -> str:
    out = ['"']
    for char in value:
        code = ord(char)
        if 0xD800 <= code <= 0xDFFF:
            raise EvidenceError("Invalid Unicode surrogate in canonical string")
        if char == '"':
            out.append('\\"')
        elif char == "\\":
            out.append("\\\\")
        elif char == "\b":
            out.append("\\b")
        elif char == "\t":
            out.append("\\t")
        elif char == "\n":
            out.append("\\n")
        elif char == "\f":
            out.append("\\f")
        elif char == "\r":
            out.append("\\r")
        elif code < 0x20:
            out.append("\\u%04x" % code)
        else:
            out.append(char)
    out.append('"')
    return "".join(out)


def _canonical(value, parts: list[str]) -> None:
    if value is None:
        parts.append("null")
    elif value is True:
        parts.append("true")
    elif value is False:
        parts.append("false")
    elif type(value) is int:
        if abs(value) > MAX_CANONICAL_INTEGER:
            raise EvidenceError("Integer outside RFC 8785 exact-integer range")
        parts.append(str(value))
    elif isinstance(value, str):
        parts.append(_quote_json_string(value))
    elif isinstance(value, (list, tuple)):
        parts.append("[")
        for index, item in enumerate(value):
            if index:
                parts.append(",")
            _canonical(item, parts)
        parts.append("]")
    elif isinstance(value, dict):
        keys = list(value)
        if any(not isinstance(key, str) for key in keys):
            raise EvidenceError("Canonical JSON object keys must be strings")
        keys.sort(key=lambda item: item.encode("utf-16-be"))
        parts.append("{")
        for index, key in enumerate(keys):
            if index:
                parts.append(",")
            parts.append(_quote_json_string(key))
            parts.append(":")
            _canonical(value[key], parts)
        parts.append("}")
    else:
        raise EvidenceError(f"Unsupported canonical JSON value type: {type(value).__name__}")


def canonical_json_bytes(value) -> bytes:
    """Restricted RFC 8785 JCS-compatible canonical bytes.

    The evidence data model forbids floating-point numbers. For the supported
    data model (null, booleans, exact integers, Unicode strings, arrays and
    objects) this follows RFC 8785 UTF-16 key ordering, ECMAScript string
    escaping and compact UTF-8 serialisation. It is not a general JCS library
    for arbitrary floating-point JSON.
    """
    parts: list[str] = []
    _canonical(value, parts)
    text = "".join(parts)
    try:
        return text.encode("utf-8")
    except UnicodeError as error:
        raise EvidenceError("Canonical output is not valid UTF-8") from error


def sha256_hex(data: bytes) -> str:
    return sha256(data).hexdigest()


def hash_json(value) -> str:
    return sha256_hex(canonical_json_bytes(value))


def make_rule(identifier: str, version: str, descriptor: dict) -> dict:
    body = {"id": identifier, "version": version, "descriptor": descriptor}
    return {**body, "identity_sha256": hash_json(body)}


def make_policy(identifier: str, version: str, parameters: dict) -> dict:
    body = {"id": identifier, "version": version, "parameters": parameters}
    return {**body, "identity_sha256": hash_json(body)}


def projection_policy() -> dict:
    return make_policy("geocities.public-projection", "1.0", copy.deepcopy(PROJECTION_POLICY_PARAMETERS))


def record_identity_body(record_type: str, content: dict, schema_version: str = SCHEMA_VERSION) -> dict:
    return {
        "schema": SCHEMA_ID,
        "schema_version": schema_version,
        "record_type": record_type,
        "content": content,
    }


def compute_record_id(record_type: str, content: dict, schema_version: str = SCHEMA_VERSION) -> str:
    return "rec:v1:" + hash_json(record_identity_body(record_type, content, schema_version))


def make_record(record_type: str, content: dict, schema_version: str = SCHEMA_VERSION) -> dict:
    if record_type not in RECORD_TYPES:
        raise EvidenceError(f"Unsupported record type: {record_type}")
    if not isinstance(content, dict):
        raise EvidenceError("Record content must be an object")
    record_id = compute_record_id(record_type, content, schema_version)
    return {
        "schema": SCHEMA_ID,
        "schema_version": schema_version,
        "record_type": record_type,
        "record_id": record_id,
        "content": content,
    }


def occurrence_id(source_archive_sha256: str, member_ordinal: int) -> str:
    return "occ:v1:" + hash_json({
        "kind": "occurrence-v1",
        "source_archive_sha256": source_archive_sha256,
        "member_ordinal": member_ordinal,
    })


def reference_id(occurrence: str, role: str, original_reference_bytes_hex: str,
                 context: str = "") -> str:
    return "ref:v1:" + hash_json({
        "kind": "reference-v1",
        "occurrence_id": occurrence,
        "role": role,
        "original_reference_bytes_hex": original_reference_bytes_hex,
        "context": context,
    })


def payload_id(digest_hex: str) -> str:
    if len(digest_hex) != 64 or any(ch not in "0123456789abcdef" for ch in digest_hex):
        raise EvidenceError("Payload SHA-256 must be 64 lowercase hexadecimal characters")
    return "sha256:" + digest_hex


def _write_new_file(path: Path, data: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)


def bundle_manifest(records: list[dict], projection: dict | None = None) -> tuple[dict, bytes, str]:
    ordered = sorted(records, key=lambda item: item["record_id"])
    seen = set()
    lines = []
    root_hash = sha256()
    for record in ordered:
        record_id = record.get("record_id")
        if record_id in seen:
            raise EvidenceError("Duplicate record identity")
        seen.add(record_id)
        if record.get("record_id") != compute_record_id(
                record.get("record_type"), record.get("content"), record.get("schema_version", "")):
            raise EvidenceError("Record identity mismatch")
        line = canonical_json_bytes(record) + b"\n"
        lines.append(line)
        root_hash.update(line)
    data = b"".join(lines)
    manifest = {
        "bundle_schema": BUNDLE_SCHEMA,
        "bundle_version": BUNDLE_VERSION,
        "record_schema": SCHEMA_ID,
        "record_schema_version": SCHEMA_VERSION,
        "record_count": len(ordered),
        "record_root_sha256": root_hash.hexdigest(),
    }
    if projection is not None:
        manifest["projection"] = projection
    return manifest, data, root_hash.hexdigest()


def write_bundle(records: list[dict], output_dir, *, projection: dict | None = None) -> dict:
    output = Path(output_dir)
    if output.exists():
        raise EvidenceError("Use a new output directory for an evidence bundle")
    manifest, data, root = bundle_manifest(records, projection)
    output.mkdir(parents=True, mode=0o700)
    _write_new_file(output / "records.jsonl", data)
    _write_new_file(output / "manifest.json", canonical_json_bytes(manifest) + b"\n")
    return {
        "manifest": manifest,
        "record_count": manifest["record_count"],
        "record_root_sha256": root,
        "records_bytes": len(data),
    }


class ExternalBundleWriter:
    """Disk-backed deterministic sorter/writer for larger evidence bundles."""

    def __init__(self, output_dir, chunk_records: int = 4000):
        if type(chunk_records) is not int or chunk_records < 1:
            raise EvidenceError("chunk_records must be a positive integer")
        self.output = Path(output_dir)
        self.chunk_records = chunk_records
        self.temp = self.output / ".sort-chunks"
        self.temp.mkdir(mode=0o700)
        self.buffer: list[tuple[str, bytes]] = []
        self.chunks: list[Path] = []
        self.count = 0
        self.root_hash = sha256()
        self.closed = False

    def _flush(self) -> None:
        if not self.buffer:
            return
        self.buffer.sort(key=lambda item: item[0])
        chunk = self.temp / f"chunk-{len(self.chunks):06d}.jsonl"
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(chunk, flags, 0o600)
        with os.fdopen(fd, "wb") as stream:
            for record_id, line in self.buffer:
                stream.write(record_id.encode("ascii") + b"\t" + line)
        self.chunks.append(chunk)
        self.buffer.clear()

    def add(self, record: dict) -> None:
        if self.closed:
            raise EvidenceError("Writer is closed")
        record_id = record.get("record_id")
        if not isinstance(record_id, str) or not record_id.startswith("rec:v1:"):
            raise EvidenceError("Invalid record identity")
        if record_id != compute_record_id(
                record.get("record_type"), record.get("content"), record.get("schema_version", "")):
            raise EvidenceError("Record identity mismatch")
        line = canonical_json_bytes(record) + b"\n"
        self.buffer.append((record_id, line))
        if len(self.buffer) >= self.chunk_records:
            self._flush()

    def finish(self, *, projection: dict | None = None) -> dict:
        if self.closed:
            raise EvidenceError("Writer is already closed")
        self._flush()
        self.closed = True
        records_path = self.output / "records.jsonl"
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(records_path, flags, 0o600)
        import heapq
        readers = []
        try:
            with os.fdopen(fd, "wb") as out:
                heap = []
                for index, chunk in enumerate(self.chunks):
                    reader = chunk.open("rb")
                    readers.append(reader)
                    first = reader.readline()
                    if first:
                        key, line = first.split(b"\t", 1)
                        heapq.heappush(heap, (key.decode("ascii"), index, line))
                previous = None
                while heap:
                    key, index, line = heapq.heappop(heap)
                    if key == previous:
                        raise EvidenceError("Duplicate record identity")
                    previous = key
                    out.write(line)
                    self.root_hash.update(line)
                    self.count += 1
                    following = readers[index].readline()
                    if following:
                        next_key, next_line = following.split(b"\t", 1)
                        heapq.heappush(heap, (next_key.decode("ascii"), index, next_line))
        finally:
            for reader in readers:
                reader.close()
            shutil.rmtree(self.temp, ignore_errors=True)
        manifest = {
            "bundle_schema": BUNDLE_SCHEMA,
            "bundle_version": BUNDLE_VERSION,
            "record_schema": SCHEMA_ID,
            "record_schema_version": SCHEMA_VERSION,
            "record_count": self.count,
            "record_root_sha256": self.root_hash.hexdigest(),
        }
        if projection is not None:
            manifest["projection"] = projection
        _write_new_file(self.output / "manifest.json", canonical_json_bytes(manifest) + b"\n")
        return {
            "manifest": manifest,
            "record_count": self.count,
            "record_root_sha256": self.root_hash.hexdigest(),
            "records_bytes": records_path.stat().st_size,
        }


def delete_json_pointer(content: dict, pointer: str) -> bool:
    if not pointer.startswith("/") or pointer == "/":
        raise EvidenceError("Invalid redaction pointer")
    parts = pointer[1:].split("/")
    if any(not part or "~" in part for part in parts):
        raise EvidenceError("Unsupported redaction pointer encoding")
    current = content
    for part in parts[:-1]:
        if not isinstance(current, dict) or part not in current:
            return False
        current = current[part]
    if isinstance(current, dict) and parts[-1] in current:
        del current[parts[-1]]
        return True
    return False


def json_pointer_exists(content: dict, pointer: str) -> bool:
    if not pointer.startswith("/") or pointer == "/":
        raise EvidenceError("Invalid redaction pointer")
    parts = pointer[1:].split("/")
    current = content
    for part in parts:
        if not isinstance(current, dict) or part not in current:
            return False
        current = current[part]
    return True


def _record_references(content: dict) -> set[str]:
    refs: set[str] = set()
    reversibility = content.get("reversibility", {})
    for key in ("supersedes", "retracts"):
        refs.update(reversibility.get(key, ()))
    for key in ("basis_record_ids", "target_record_ids"):
        refs.update(content.get(key, ()))
    for key in ("subject_refs", "object_refs", "alternatives"):
        for item in content.get(key, ()):
            if isinstance(item, dict) and item.get("type") == "record":
                refs.add(item["id"])
    return refs


def _remap_record_references(content: dict, mapping: dict[str, str]) -> None:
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


def project_record(record: dict, policy: dict | None = None) -> dict:
    """Project one record that has no record-to-record references."""
    policy = projection_policy() if policy is None else policy
    if policy.get("identity_sha256") != hash_json({
            "id": policy.get("id"), "version": policy.get("version"),
            "parameters": policy.get("parameters")}):
        raise EvidenceError("Projection policy identity mismatch")
    if _record_references(record["content"]):
        raise EvidenceError("Project a record set with project_records for record references")
    content = copy.deepcopy(record["content"])
    if "projection" in content:
        raise EvidenceError("Source record is already a projection")
    redacted = []
    for pointer in policy["parameters"]["remove_paths"]:
        if delete_json_pointer(content, pointer):
            redacted.append(pointer)
    content["privacy"]["classification"] = policy["parameters"]["target_classification"]
    content["projection"] = {
        "policy": copy.deepcopy(policy),
        "source_record_id": record["record_id"],
        "redacted_paths": sorted(redacted),
    }
    return make_record(record["record_type"], content, record["schema_version"])


def project_records(records: list[dict], policy: dict | None = None) -> list[dict]:
    """Deterministically project a closed set, remapping internal record refs."""
    policy = projection_policy() if policy is None else policy
    if policy.get("identity_sha256") != hash_json({
            "id": policy.get("id"), "version": policy.get("version"),
            "parameters": policy.get("parameters")}):
        raise EvidenceError("Projection policy identity mismatch")
    by_id = {}
    for record in records:
        record_id = record.get("record_id")
        if record_id in by_id:
            raise EvidenceError("Duplicate source record identity")
        if "projection" in record.get("content", {}):
            raise EvidenceError("Source bundle already contains a projection")
        by_id[record_id] = record
    cache: dict[str, dict] = {}
    visiting: set[str] = set()

    def project_one(record: dict) -> dict:
        record_id = record["record_id"]
        if record_id in cache:
            return cache[record_id]
        if record_id in visiting:
            raise EvidenceError("record-reference-cycle")
        visiting.add(record_id)
        mapping = {}
        for target in sorted(_record_references(record["content"])):
            if target == record_id:
                raise EvidenceError("projection-self-record-reference")
            if target not in by_id:
                raise EvidenceError("projection-dangling-record-reference")
            mapping[target] = project_one(by_id[target])["record_id"]
        content = copy.deepcopy(record["content"])
        redacted = []
        for pointer in policy["parameters"]["remove_paths"]:
            if delete_json_pointer(content, pointer):
                redacted.append(pointer)
        _remap_record_references(content, mapping)
        content["privacy"]["classification"] = policy["parameters"]["target_classification"]
        content["projection"] = {
            "policy": copy.deepcopy(policy),
            "source_record_id": record_id,
            "redacted_paths": sorted(redacted),
        }
        projected = make_record(record["record_type"], content, record["schema_version"])
        visiting.remove(record_id)
        cache[record_id] = projected
        return projected

    return [project_one(record) for record in records]


def project_bundle(source_bundle, output_dir) -> dict:
    source = Path(source_bundle)
    manifest_path = source / "manifest.json"
    records_path = source / "records.jsonl"
    if manifest_path.is_symlink() or records_path.is_symlink():
        raise EvidenceError("Projection source bundle may not contain symlinks")
    source_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    policy = projection_policy()
    records = []
    with records_path.open("r", encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.endswith("\n") or not line.strip():
                raise EvidenceError(f"Malformed source record at line {line_no}")
            records.append(json.loads(line))
    projected = project_records(records, policy)
    projection = {
        "policy": policy,
        "source_bundle_root_sha256": source_manifest.get("record_root_sha256"),
        "redacted_paths": sorted(policy["parameters"]["remove_paths"]),
    }
    return write_bundle(projected, output_dir, projection=projection)


# ---- Synthetic scenario ---------------------------------------------------

SYNTHETIC_PRODUCER = {"id": "geocities-w3-synthetic-producer", "version": "1.0"}
SYNTHETIC_RULE = make_rule(
    "geocities-w3-synthetic-rule", "1.0",
    {"purpose": "synthetic-w3-conformance", "data": "invented"},
)
DISPLAY_POLICY = make_policy(
    "geocities.reference-display-policy", "1.0",
    {"allow_live_fallback": False, "allow_automatic_substitution": False,
     "ranking_by_mtime": False},
)
EQUIVALENCE_POLICY = make_policy(
    "geocities.equivalence-policy", "1.0",
    {"allow_context_only_equivalence": False, "require_explicit_evidence": True},
)


def _provenance(source: dict) -> dict:
    return {
        "producer": copy.deepcopy(SYNTHETIC_PRODUCER),
        "rule": copy.deepcopy(SYNTHETIC_RULE),
        "source": source,
    }


def _observation(occurrence: str, payload: str, byte_length: int, reference_hex: str,
                 archive: str, ordinal: int, temporal: dict, *, reason: str = "manifest-occurrence",
                 status: str = "observed", tier: str = "layer-1-original-recorded-identity") -> dict:
    content = {
        "observation_kind": "occurrence",
        "defines": [{"type": "occurrence", "id": occurrence}],
        "subject_refs": [{"type": "occurrence", "id": occurrence}],
        "original_reference": {
            "encoding": "hex",
            "bytes_hex": reference_hex,
            "raw_bytes_available": False,
            "source_encoding": "utf-8",
        },
        "resolution": {"basis": "manifest-recorded"},
        "payload_identity": {"sha256": payload, "byte_length": byte_length},
        "temporal": copy.deepcopy(temporal),
        "status": status,
        "evidence_tier": tier,
        "reason_codes": [reason],
        "provenance": _provenance({
            "kind": "synthetic-fixture",
            "source_archive_sha256": archive,
            "member_ordinal": ordinal,
            "manifest_record_id": ordinal,
            "input_sha256": archive,
        }),
        "privacy": {"classification": "public-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
    }
    return make_record("ObservationRecord", content)


def synthetic_base_records() -> list[dict]:
    archive_a, archive_b = "11" * 32, "22" * 32
    base_url = "http://www.geocities.com/SiliconValley/Heights/4242/"
    mtime_a = {
        "kind": "archive-member-mtime",
        "start": "2001-03-04T12:00:00Z",
        "end": "2001-03-04T12:00:00Z",
        "precision": "instant",
        "timezone_known": True,
        "capture_time_claim": False,
    }
    mtime_b = {
        "kind": "archive-member-mtime",
        "start": "2002-05-06T00:00:00Z",
        "end": "2002-05-06T00:00:00Z",
        "precision": "instant",
        "timezone_known": True,
        "capture_time_claim": False,
    }
    authored = {
        "kind": "authored-claim",
        "start": "1999",
        "end": "1999",
        "precision": "year",
        "timezone_known": False,
        "capture_time_claim": False,
    }
    inferred = {
        "kind": "inferred-period",
        "start": "1999",
        "end": "2001",
        "precision": "year",
        "timezone_known": False,
        "capture_time_claim": False,
    }
    unknown = {
        "kind": "unknown",
        "start": None,
        "end": None,
        "precision": "unknown",
        "timezone_known": False,
        "capture_time_claim": False,
    }
    page_occ = occurrence_id(archive_a, 0)
    conflict_a = occurrence_id(archive_a, 1)
    conflict_b = occurrence_id(archive_b, 0)
    context_source = occurrence_id(archive_a, 2)
    context_candidate = occurrence_id(archive_b, 1)

    observations = [
        _observation(page_occ, "aa" * 32, 128, (base_url + "index.html").encode().hex(),
                     archive_a, 0, mtime_a),
        _observation(conflict_a, "bb" * 32, 64, (base_url + "photo.gif").encode().hex(),
                     archive_a, 1, mtime_a),
        _observation(conflict_b, "cc" * 32, 80, (base_url + "photo.gif").encode().hex(),
                     archive_b, 0, mtime_b),
        _observation(context_source, "dd" * 32, 200, (base_url + "links.html").encode().hex(),
                     archive_a, 2, mtime_a),
        _observation(context_candidate, "ee" * 32, 210, (base_url + "Links.html").encode().hex(),
                     archive_b, 1, mtime_b),
    ]
    missing_hex = b"missing.gif".hex()
    missing_ref = reference_id(page_occ, "src", missing_hex)
    missing_obs = make_record("ObservationRecord", {
        "observation_kind": "missing-reference",
        "defines": [{"type": "reference", "id": missing_ref}],
        "subject_refs": [{"type": "reference", "id": missing_ref}],
        "original_reference": {
            "encoding": "hex",
            "bytes_hex": missing_hex,
            "raw_bytes_available": True,
            "source_encoding": "utf-8",
        },
        "resolution": {"basis": "manifest-recorded", "resolved": base_url + "missing.gif"},
        "temporal": unknown,
        "status": "unresolved",
        "evidence_tier": "layer-6-ambiguous-or-unresolved",
        "reason_codes": ["not-captured", "no-live-fallback"],
        "provenance": _provenance({
            "kind": "synthetic-fixture",
            "source_archive_sha256": archive_a,
            "manifest_record_id": 0,
            "manifest_reference_id": 1,
            "input_sha256": archive_a,
        }),
        "privacy": {"classification": "public-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
    })
    date_obs = make_record("ObservationRecord", {
        "observation_kind": "temporal-claim",
        "defines": [],
        "subject_refs": [{"type": "occurrence", "id": page_occ}],
        "original_reference": {
            "encoding": "hex",
            "bytes_hex": b"Last updated 1999".hex(),
            "raw_bytes_available": False,
            "source_encoding": "utf-8",
        },
        "temporal": authored,
        "status": "observed",
        "evidence_tier": "layer-1-original-recorded-identity",
        "reason_codes": ["authored-date-claim-not-capture-time"],
        "provenance": _provenance({
            "kind": "synthetic-html-claim",
            "source_archive_sha256": archive_a,
            "manifest_record_id": 0,
            "input_sha256": archive_a,
        }),
        "privacy": {"classification": "public-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
    })
    obs_by_occ = {
        page_occ: observations[0], conflict_a: observations[1], conflict_b: observations[2],
        context_source: observations[3], context_candidate: observations[4],
    }
    rel_conflict = make_record("RelationshipRecord", {
        "relationship": "conflicting-versions",
        "defines": [],
        "subject_refs": [
            {"type": "occurrence", "id": conflict_a},
            {"type": "occurrence", "id": conflict_b},
        ],
        "object_refs": [
            {"type": "payload", "id": payload_id("bb" * 32)},
            {"type": "payload", "id": payload_id("cc" * 32)},
        ],
        "alternatives": [
            {"type": "payload", "id": payload_id("bb" * 32)},
            {"type": "payload", "id": payload_id("cc" * 32)},
        ],
        "basis_record_ids": [observations[1]["record_id"], observations[2]["record_id"]],
        "status": "conflicting",
        "evidence_tier": "layer-6-ambiguous-or-unresolved",
        "reason_codes": ["distinct-payloads-same-url", "conflict-preserved"],
        "provenance": _provenance({"kind": "synthetic-fixture", "input_sha256": archive_a}),
        "privacy": {"classification": "public-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
    })
    rel_candidate = make_record("RelationshipRecord", {
        "relationship": "contextual-candidate",
        "defines": [],
        "subject_refs": [{"type": "occurrence", "id": context_source}],
        "object_refs": [{"type": "occurrence", "id": context_candidate}],
        "alternatives": [{"type": "occurrence", "id": context_candidate}],
        "basis_record_ids": [observations[3]["record_id"], observations[4]["record_id"]],
        "status": "candidate-only",
        "evidence_tier": "layer-5-probable-intended-resource",
        "reason_codes": ["contextual-similarity-only", "not-identity-evidence"],
        "provenance": _provenance({"kind": "synthetic-fixture", "input_sha256": archive_a}),
        "privacy": {"classification": "public-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
    })
    rel_temporal = make_record("RelationshipRecord", {
        "relationship": "temporal-ambiguity",
        "defines": [],
        "subject_refs": [{"type": "occurrence", "id": page_occ}],
        "basis_record_ids": [observations[0]["record_id"], date_obs["record_id"]],
        "temporal": inferred,
        "status": "ambiguous",
        "evidence_tier": "layer-6-ambiguous-or-unresolved",
        "reason_codes": ["mtime-not-capture-time", "date-claim-not-capture-time"],
        "provenance": _provenance({"kind": "synthetic-fixture", "input_sha256": archive_a}),
        "privacy": {"classification": "public-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
    })
    decision_missing = make_record("DecisionRecord", {
        "policy": copy.deepcopy(DISPLAY_POLICY),
        "outcome": "preserve-unresolved",
        "basis_record_ids": [missing_obs["record_id"]],
        "defines": [],
        "subject_refs": [{"type": "reference", "id": missing_ref}],
        "status": "unresolved",
        "evidence_tier": "policy-decision",
        "reason_codes": ["no-live-fallback", "preserve-unresolved", "no-automatic-substitution"],
        "provenance": _provenance({"kind": "synthetic-policy-application", "input_sha256": archive_a}),
        "privacy": {"classification": "public-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
    })
    decision_conflict = make_record("DecisionRecord", {
        "policy": copy.deepcopy(EQUIVALENCE_POLICY),
        "outcome": "show-alternatives-refuse-selection",
        "basis_record_ids": [rel_conflict["record_id"]],
        "defines": [],
        "subject_refs": [
            {"type": "occurrence", "id": conflict_a},
            {"type": "occurrence", "id": conflict_b},
        ],
        "alternatives": [
            {"type": "payload", "id": payload_id("bb" * 32)},
            {"type": "payload", "id": payload_id("cc" * 32)},
        ],
        "status": "conflicting",
        "evidence_tier": "policy-decision",
        "reason_codes": ["show-all-versions", "no-winner-selected"],
        "provenance": _provenance({"kind": "synthetic-policy-application", "input_sha256": archive_a}),
        "privacy": {"classification": "public-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
    })
    decision_initial = make_record("DecisionRecord", {
        "policy": copy.deepcopy(EQUIVALENCE_POLICY),
        "outcome": "show-alternatives-refuse-selection",
        "basis_record_ids": [rel_candidate["record_id"]],
        "defines": [],
        "subject_refs": [{"type": "occurrence", "id": context_source}],
        "alternatives": [{"type": "occurrence", "id": context_candidate}],
        "status": "candidate-only",
        "evidence_tier": "policy-decision",
        "reason_codes": ["initial-candidate-display"],
        "provenance": _provenance({"kind": "synthetic-policy-application", "input_sha256": archive_a}),
        "privacy": {"classification": "public-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
    })
    review_correct = make_record("ReviewRecord", {
        "reviewer": {
            "kind": "automated",
            "id": "synthetic-review-bot",
            "limitations": "synthetic fixture only; not human or independent adjudication",
        },
        "verdict": "correct",
        "target_record_ids": [decision_initial["record_id"]],
        "rationale_codes": ["policy-corrected-to-explicit-refusal"],
        "confidence_category": "not-assessed",
        "defines": [],
        "subject_refs": [{"type": "record", "id": decision_initial["record_id"]}],
        "status": "observed",
        "evidence_tier": "review-adjudication",
        "reason_codes": ["review-correction-recorded"],
        "provenance": _provenance({"kind": "synthetic-review", "input_sha256": archive_a}),
        "privacy": {"classification": "public-synthetic"},
        "reversibility": {"supersedes": [decision_initial["record_id"]], "retracts": []},
    })
    review_retract = make_record("ReviewRecord", {
        "reviewer": {
            "kind": "automated",
            "id": "synthetic-review-bot",
            "limitations": "synthetic fixture only; not human or independent adjudication",
        },
        "verdict": "retract",
        "target_record_ids": [rel_candidate["record_id"]],
        "rationale_codes": ["context-only-candidate-retracted"],
        "confidence_category": "not-assessed",
        "defines": [],
        "subject_refs": [{"type": "record", "id": rel_candidate["record_id"]}],
        "status": "refused",
        "evidence_tier": "review-adjudication",
        "reason_codes": ["review-retraction-recorded"],
        "provenance": _provenance({"kind": "synthetic-review", "input_sha256": archive_a}),
        "privacy": {"classification": "public-synthetic"},
        "reversibility": {"supersedes": [], "retracts": [rel_candidate["record_id"]]},
    })
    decision_refuse = make_record("DecisionRecord", {
        "policy": copy.deepcopy(EQUIVALENCE_POLICY),
        "outcome": "refuse-equivalence",
        "basis_record_ids": [review_correct["record_id"], review_retract["record_id"]],
        "defines": [],
        "subject_refs": [
            {"type": "occurrence", "id": context_source},
            {"type": "occurrence", "id": context_candidate},
        ],
        "alternatives": [{"type": "occurrence", "id": context_candidate}],
        "status": "refused",
        "evidence_tier": "policy-decision",
        "reason_codes": ["equivalence-refused", "no-automatic-substitution"],
        "provenance": _provenance({"kind": "synthetic-policy-application", "input_sha256": archive_a}),
        "privacy": {"classification": "public-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
    })
    decision_temporal = make_record("DecisionRecord", {
        "policy": copy.deepcopy(DISPLAY_POLICY),
        "outcome": "show-temporal-uncertainty",
        "basis_record_ids": [rel_temporal["record_id"], date_obs["record_id"]],
        "defines": [],
        "subject_refs": [{"type": "occurrence", "id": page_occ}],
        "status": "ambiguous",
        "evidence_tier": "policy-decision",
        "reason_codes": ["preserve-temporal-uncertainty", "do-not-rank-nearby-dates"],
        "provenance": _provenance({"kind": "synthetic-policy-application", "input_sha256": archive_a}),
        "privacy": {"classification": "public-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
    })
    return [
        *observations, missing_obs, date_obs, rel_conflict, rel_candidate, rel_temporal,
        decision_missing, decision_conflict, decision_initial, review_correct,
        review_retract, decision_refuse, decision_temporal,
    ]


def synthetic_projection_source_records() -> list[dict]:
    archive = "33" * 32
    occurrence = occurrence_id(archive, 0)
    secret_url = "http://private.invalid/SYNTHETIC-PRIVATE-URL-target.html"
    observation = make_record("ObservationRecord", {
        "observation_kind": "occurrence",
        "defines": [{"type": "occurrence", "id": occurrence}],
        "subject_refs": [{"type": "occurrence", "id": occurrence}],
        "original_reference": {
            "encoding": "hex",
            "bytes_hex": secret_url.encode().hex(),
            "raw_bytes_available": True,
            "source_encoding": "utf-8",
        },
        "resolution": {
            "basis": "manifest-recorded",
            "resolved": "http://private.invalid/SYNTHETIC-PRIVATE-RESOLVED.html",
        },
        "payload_identity": {
            "sha256": "55" * 32,
            "byte_length": 12,
            "archive_digest": "SYNTHETIC-PRIVATE-ARCHIVE-DIGEST",
        },
        "temporal": {
            "kind": "unknown", "start": None, "end": None,
            "precision": "unknown", "timezone_known": False,
            "capture_time_claim": False,
        },
        "status": "observed",
        "evidence_tier": "layer-1-original-recorded-identity",
        "reason_codes": ["synthetic-private-projection-fixture"],
        "provenance": _provenance({
            "kind": "synthetic-private-fixture",
            "locator": "/synthetic/SYNTHETIC-PRIVATE-LOCATOR-DO-NOT-PUBLISH",
        }),
        "privacy": {"classification": "private-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
        "extensions": {
            "synthetic:secret": "SYNTHETIC-PRIVATE-EXTENSION-MARKER",
        },
    })
    decision = make_record("DecisionRecord", {
        "policy": copy.deepcopy(DISPLAY_POLICY),
        "outcome": "preserve-ambiguity",
        "basis_record_ids": [observation["record_id"]],
        "defines": [],
        "subject_refs": [{"type": "occurrence", "id": occurrence}],
        "status": "ambiguous",
        "evidence_tier": "policy-decision",
        "reason_codes": ["synthetic-private-projection-decision"],
        "provenance": _provenance({
            "kind": "synthetic-private-fixture",
            "locator": "/synthetic/SYNTHETIC-PRIVATE-LOCATOR-TWO",
        }),
        "privacy": {"classification": "private-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
    })
    return [observation, decision]


# ---- Migration ------------------------------------------------------------

def _legacy_to_current(record: dict) -> dict:
    if not isinstance(record, dict):
        raise EvidenceError("migration-invalid-record")
    if record.get("schema") != SCHEMA_ID:
        raise EvidenceError("migration-unsupported-schema")
    if record.get("schema_version") != "0.9":
        raise EvidenceError("migration-unsupported-source-version")
    record_type = record.get("record_type")
    if record_type not in RECORD_TYPES:
        raise EvidenceError("migration-unsupported-record-type")
    content = copy.deepcopy(record.get("content"))
    if not isinstance(content, dict):
        raise EvidenceError("migration-missing-content")
    for required in ("status", "reason_codes", "provenance", "privacy", "reversibility",
                     "defines", "subject_refs"):
        if required not in content:
            raise EvidenceError("migration-missing-field")
    old_id = record.get("record_id")
    if not isinstance(old_id, str) or not old_id:
        raise EvidenceError("migration-missing-record-id")
    reversibility = content.get("reversibility")
    if not isinstance(reversibility, dict):
        raise EvidenceError("migration-invalid-reversibility")
    if reversibility.get("superseded_by"):
        raise EvidenceError("migration-forward-link-not-supported")
    reversibility.pop("superseded_by", None)
    if "supersedes" not in reversibility or "retracts" not in reversibility:
        raise EvidenceError("migration-missing-field")
    provenance = content.get("provenance")
    if not isinstance(provenance, dict):
        raise EvidenceError("migration-invalid-provenance")
    provenance["migration"] = {
        "from_schema_version": "0.9",
        "source_record_id": old_id,
    }
    # created_at was volatile envelope metadata in 0.9 and is intentionally
    # not copied into the content-addressed 1.0 record.
    return make_record(record_type, content, SCHEMA_VERSION)


def migrate_legacy_bundle(input_path, output_dir, *, dry_run: bool = False) -> dict:
    source = Path(input_path)
    if source.is_symlink() or not source.is_file():
        raise EvidenceError("Legacy evidence input must be a regular file")
    output = Path(output_dir)
    if not dry_run and output.exists():
        raise EvidenceError("Use a new output directory for migrated evidence")
    input_bytes = source.read_bytes()
    input_sha = sha256_hex(input_bytes)
    records = []
    for line_no, raw in enumerate(input_bytes.splitlines(keepends=True), 1):
        if not raw.endswith(b"\n") or not raw.strip():
            raise EvidenceError("migration-truncated-or-malformed-jsonl")
        try:
            record = json.loads(raw.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as error:
            raise EvidenceError("migration-truncated-or-malformed-jsonl") from error
        records.append(_legacy_to_current(record))
    manifest, data, root = bundle_manifest(records)
    plan = {
        "migration": "evidence-record-0.9-to-1.0",
        "dry_run": bool(dry_run),
        "input_sha256": input_sha,
        "input_records": len(records),
        "output_records": len(records),
        "output_record_root_sha256": root,
        "output_bytes": len(data),
        "source_version": "0.9",
        "target_version": SCHEMA_VERSION,
        "operations": ["drop-volatile-created-at", "drop-derived-superseded-by",
                       "add-migration-provenance", "recompute-content-derived-record-id"],
    }
    if not dry_run:
        output.mkdir(parents=True, mode=0o700)
        _write_new_file(output / "records.jsonl", data)
        _write_new_file(output / "manifest.json", canonical_json_bytes(manifest) + b"\n")
        _write_new_file(output / "migration-receipt.json",
                        canonical_json_bytes(plan) + b"\n")
    return plan


def synthetic_command(output_dir, *, with_projection: bool = True) -> dict:
    output = Path(output_dir)
    if output.exists():
        raise EvidenceError("Use a new output directory")
    result = write_bundle(synthetic_base_records(), output)
    if with_projection:
        source_dir = output / "projection-source"
        public_dir = output / "projection-public"
        source = synthetic_projection_source_records()
        source_result = write_bundle(source, source_dir)
        public_result = project_bundle(source_dir, public_dir)
        result = {**result, "projection_source": source_result, "projection_public": public_result}
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    synthetic = sub.add_parser("synthetic", help="Write a deterministic synthetic evidence bundle")
    synthetic.add_argument("output")
    synthetic.add_argument("--no-projection", action="store_true")
    project = sub.add_parser("project", help="Create a public projection bundle")
    project.add_argument("source")
    project.add_argument("output")
    migrate = sub.add_parser("migrate", help="Migrate a legacy 0.9 JSONL bundle")
    migrate.add_argument("input")
    migrate.add_argument("output")
    migrate.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "synthetic":
            result = synthetic_command(args.output, with_projection=not args.no_projection)
        elif args.command == "project":
            result = project_bundle(args.source, args.output)
        else:
            result = migrate_legacy_bundle(args.input, args.output, dry_run=args.dry_run)
    except (EvidenceError, OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
