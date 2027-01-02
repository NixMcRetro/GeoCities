"""W3 research-only evidence record producer, public disclosure and migration.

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
import secrets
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
PUBLIC_SCHEMA_VERSION = "1.1"
DISCLOSURE_BUNDLE_SCHEMA = "geocities.evidence.disclosure"
DISCLOSURE_BUNDLE_VERSION = "1.0"
DISCLOSURE_RECEIPT_SCHEMA = "geocities.evidence.disclosure-receipt"
DISCLOSURE_RECEIPT_VERSION = "1.0"
PRIVATE_AUDIT_SCHEMA = "geocities.evidence.private-disclosure-audit"
PRIVATE_AUDIT_VERSION = "1.0"
PUBLIC_SCOPE_PREFIX = "pubscope:v1:"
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
PUBLIC_ALLOWED_REASON_CODES = (
    "authored-date-claim-not-capture-time", "conflict-preserved",
    "contextual-similarity-only", "date-claim-not-capture-time",
    "distinct-payloads-same-url", "do-not-rank-nearby-dates",
    "equivalence-refused", "manifest-occurrence", "mtime-not-capture-time",
    "no-automatic-substitution", "no-live-fallback", "no-winner-selected",
    "not-captured", "not-identity-evidence", "policy-corrected-to-explicit-refusal",
    "preserve-temporal-uncertainty", "preserve-unresolved",
    "public-disclosure-summary", "review-correction-recorded",
    "review-retraction-recorded", "show-all-versions",
)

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


PUBLIC_DISCLOSURE_POLICY = make_policy(
    "geocities.public-disclosure-policy", "1.0",
    copy.deepcopy(PUBLIC_DISCLOSURE_POLICY_PARAMETERS))
PUBLIC_PRODUCER = {"id": "geocities-public-disclosure-producer", "version": "1.0"}
PUBLIC_RULE = make_rule(
    "geocities.public-disclosure-rule", "1.0",
    {"profile": "public-disclosure-v1", "raw_private_fields_copied": False})
PUBLIC_PROVENANCE = {
    "producer": copy.deepcopy(PUBLIC_PRODUCER),
    "rule": copy.deepcopy(PUBLIC_RULE),
}
PUBLIC_DECISION_POLICY = make_policy(
    "geocities.public-disclosure-decision-policy", "1.0",
    {"allow_live_fallback": False, "allow_automatic_substitution": False,
     "allow_private_policy_parameters": False})
PUBLIC_REVIEWER = {
    "kind": "automated", "id": "public-disclosure-redacted",
    "limitations": "public summary; original reviewer identity withheld",
}


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise EvidenceError("duplicate-json-key")
        result[key] = value
    return result


def _reject_constant(value):
    raise EvidenceError("invalid-json-constant")


def strict_json_loads(text):
    try:
        return json.loads(text, object_pairs_hook=_reject_duplicate_keys,
                          parse_constant=_reject_constant)
    except EvidenceError:
        raise
    except (UnicodeError, json.JSONDecodeError, ValueError) as error:
        raise EvidenceError("malformed-json") from error


def strict_json_load_file(path):
    try:
        raw = Path(path).read_bytes()
    except OSError as error:
        raise EvidenceError("unreadable-json-file") from error
    return strict_json_loads(raw.decode("utf-8"))


def public_scope_id(seed_hex=None) -> str:
    if seed_hex is None:
        seed_hex = secrets.token_hex(32)
    if (not isinstance(seed_hex, str) or len(seed_hex) != 64
            or any(ch not in "0123456789abcdef" for ch in seed_hex)):
        raise EvidenceError("public-scope-seed-invalid")
    return PUBLIC_SCOPE_PREFIX + seed_hex


def derive_public_id(scope_id: str, kind: str, ordinal: int) -> str:
    prefixes = {
        "public-occurrence": "pubocc:v1:",
        "public-reference": "pubref:v1:",
        "public-payload": "pubpayload:v1:",
    }
    kinds = {
        "public-occurrence": "public-occurrence-v1",
        "public-reference": "public-reference-v1",
        "public-payload": "public-payload-v1",
    }
    if kind not in prefixes or type(ordinal) is not int or ordinal < 0:
        raise EvidenceError("public-id-derivation-invalid")
    if not isinstance(scope_id, str) or not scope_id.startswith(PUBLIC_SCOPE_PREFIX):
        raise EvidenceError("public-scope-invalid")
    return prefixes[kind] + hash_json({"kind": kinds[kind], "scope_id": scope_id,
                                       "ordinal": ordinal})


def _staging_dir(output: Path) -> Path:
    parent = output.parent
    parent.mkdir(parents=True, exist_ok=True)
    return parent / f".{output.name}.tmp-{os.getpid()}-{secrets.token_hex(4)}"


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


def bundle_manifest(records: list[dict]) -> tuple[dict, bytes, str]:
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
    return manifest, data, root_hash.hexdigest()


def write_bundle(records: list[dict], output_dir, *, manifest_extra: dict | None = None,
                 extra_files: dict[str, bytes] | None = None) -> dict:
    output = Path(output_dir)
    if output.exists() or output.is_symlink():
        raise EvidenceError("Use a new output directory for an evidence bundle")
    manifest, data, root = bundle_manifest(records)
    if manifest_extra:
        manifest.update(manifest_extra)
    staging = _staging_dir(output)
    staging.mkdir(mode=0o700)
    try:
        _write_new_file(staging / "records.jsonl", data)
        _write_new_file(staging / "manifest.json", canonical_json_bytes(manifest) + b"\n")
        for name, content in (extra_files or {}).items():
            if not name or "/" in name or "\\" in name or name in {".", ".."}:
                raise EvidenceError("invalid-extra-output-file")
            _write_new_file(staging / name, content)
        if output.exists() or output.is_symlink():
            raise EvidenceError("Output directory appeared during write")
        staging.rename(output)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return {
        "manifest": manifest,
        "record_count": manifest["record_count"],
        "record_root_sha256": root,
        "records_bytes": len(data),
    }


class ExternalBundleWriter:
    """Disk-backed deterministic sorter/writer for larger evidence bundles."""

    def __init__(self, output_dir, chunk_records: int = 4000, max_open_files: int = 64):
        if type(chunk_records) is not int or chunk_records < 1:
            raise EvidenceError("chunk_records must be a positive integer")
        if type(max_open_files) is not int or max_open_files < 2:
            raise EvidenceError("max_open_files must be an integer of at least 2")
        self.output = Path(output_dir)
        self.chunk_records = chunk_records
        self.max_open_files = max_open_files
        self.temp = self.output / ".sort-chunks"
        self.temp.mkdir(mode=0o700)
        self.buffer: list[tuple[str, bytes]] = []
        self.chunks: list[Path] = []
        self.count = 0
        self.root_hash = sha256()
        self.closed = False
        self.merge_passes = 0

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

    def _merge_chunks(self, inputs: list[Path], target: Path) -> None:
        import heapq
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(target, flags, 0o600)
        readers = []
        try:
            with os.fdopen(fd, "wb") as out:
                heap = []
                for index, chunk in enumerate(inputs):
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
                    out.write(key.encode("ascii") + b"\t" + line)
                    following = readers[index].readline()
                    if following:
                        next_key, next_line = following.split(b"\t", 1)
                        heapq.heappush(heap, (next_key.decode("ascii"), index, next_line))
        finally:
            for reader in readers:
                reader.close()

    def finish(self, *, manifest_extra: dict | None = None) -> dict:
        if self.closed:
            raise EvidenceError("Writer is already closed")
        self._flush()
        self.closed = True
        records_path = self.output / "records.jsonl"
        staging = self.output / ".records.jsonl.incoming"
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        try:
            # Multi-pass bounded fan-in merge keeps file descriptors bounded.
            chunks = list(self.chunks)
            pass_no = 0
            while len(chunks) > self.max_open_files:
                next_chunks = []
                for index in range(0, len(chunks), self.max_open_files):
                    batch = chunks[index:index + self.max_open_files]
                    target = self.temp / f"merge-{pass_no:03d}-{len(next_chunks):06d}.jsonl"
                    self._merge_chunks(batch, target)
                    next_chunks.append(target)
                    for old in batch:
                        old.unlink()
                chunks = next_chunks
                pass_no += 1
                self.merge_passes += 1
            fd = os.open(staging, flags, 0o600)
            with os.fdopen(fd, "wb") as out:
                import heapq
                readers = []
                try:
                    heap = []
                    for index, chunk in enumerate(chunks):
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
                out.flush()
                os.fsync(out.fileno())
            staging.chmod(0o600)
            staging.replace(records_path)
        finally:
            shutil.rmtree(self.temp, ignore_errors=True)
            try:
                staging.unlink()
            except FileNotFoundError:
                pass
        manifest = {
            "bundle_schema": BUNDLE_SCHEMA,
            "bundle_version": BUNDLE_VERSION,
            "record_schema": SCHEMA_ID,
            "record_schema_version": SCHEMA_VERSION,
            "record_count": self.count,
            "record_root_sha256": self.root_hash.hexdigest(),
        }
        if manifest_extra:
            manifest.update(manifest_extra)
        _write_new_file(self.output / "manifest.json", canonical_json_bytes(manifest) + b"\n")
        return {
            "manifest": manifest,
            "record_count": self.count,
            "record_root_sha256": self.root_hash.hexdigest(),
            "records_bytes": records_path.stat().st_size,
            "merge_passes": self.merge_passes,
        }


def _source_record_references(content: dict) -> set[str]:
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


def _public_refs_from_content(content: dict):
    for key in ("defines", "subject_refs", "object_refs", "alternatives"):
        for item in content.get(key, ()):
            if isinstance(item, dict):
                yield item


def _public_disclosure_record(record: dict, record_mapping: dict[str, str],
                              id_mapping: dict[tuple[str, str], tuple[str, str]]) -> dict:
    content = copy.deepcopy(record["content"])
    record_type = record["record_type"]
    if record_type == "VerificationReceipt":
        raise EvidenceError("public-disclosure-unsupported-record-type")

    def map_ref(item):
        if not isinstance(item, dict) or set(item) != {"type", "id"}:
            raise EvidenceError("public-disclosure-invalid-reference")
        ref_type, ref_id = item["type"], item["id"]
        if ref_type == "record":
            if ref_id not in record_mapping:
                raise EvidenceError("public-disclosure-dangling-record-reference")
            return {"type": "record", "id": record_mapping[ref_id]}
        if ref_type in ("occurrence", "reference", "payload"):
            key = (ref_type, ref_id)
            if key not in id_mapping:
                raise EvidenceError("public-disclosure-unmapped-reference")
            new_type, new_id = id_mapping[key]
            return {"type": new_type, "id": new_id}
        raise EvidenceError("public-disclosure-unsupported-reference-type")

    reasons = [code for code in content.get("reason_codes", [])
               if code in PUBLIC_ALLOWED_REASON_CODES]
    if not reasons:
        reasons = ["public-disclosure-summary"]
    reasons = list(dict.fromkeys(reasons))
    sanitised = {
        "status": content["status"],
        "evidence_tier": content["evidence_tier"],
        "reason_codes": reasons,
        "provenance": copy.deepcopy(PUBLIC_PROVENANCE),
        "privacy": {"classification": "public"},
        "reversibility": {
            "supersedes": [record_mapping[item] for item in content["reversibility"]["supersedes"]],
            "retracts": [record_mapping[item] for item in content["reversibility"]["retracts"]],
        },
        "defines": [map_ref(item) for item in content.get("defines", [])],
        "subject_refs": [map_ref(item) for item in content["subject_refs"]],
    }
    for key in ("object_refs", "alternatives"):
        if key in content:
            sanitised[key] = [map_ref(item) for item in content[key]]
    if record_type == "ObservationRecord":
        sanitised["observation_kind"] = content["observation_kind"]
    elif record_type == "RelationshipRecord":
        sanitised["relationship"] = content["relationship"]
        sanitised["basis_record_ids"] = [record_mapping[item]
                                         for item in content["basis_record_ids"]]
    elif record_type == "DecisionRecord":
        sanitised["policy"] = copy.deepcopy(PUBLIC_DECISION_POLICY)
        sanitised["outcome"] = content["outcome"]
        sanitised["basis_record_ids"] = [record_mapping[item]
                                         for item in content["basis_record_ids"]]
    elif record_type == "ReviewRecord":
        sanitised["reviewer"] = copy.deepcopy(PUBLIC_REVIEWER)
        sanitised["verdict"] = content["verdict"]
        sanitised["target_record_ids"] = [record_mapping[item]
                                          for item in content["target_record_ids"]]
        rationale = [code for code in content["rationale_codes"]
                     if code in PUBLIC_ALLOWED_REASON_CODES]
        sanitised["rationale_codes"] = list(dict.fromkeys(
            rationale or ["public-disclosure-summary"]))
        sanitised["confidence_category"] = content["confidence_category"]
    else:
        raise EvidenceError("public-disclosure-unsupported-record-type")
    return make_record(record_type, sanitised, PUBLIC_SCHEMA_VERSION)


def build_public_disclosure(source_bundle, output_dir, *, scope_seed_hex: str | None = None,
                            private_audit_path=None) -> dict:
    source = Path(source_bundle)
    manifest_path = source / "manifest.json"
    records_path = source / "records.jsonl"
    if manifest_path.is_symlink() or records_path.is_symlink():
        raise EvidenceError("Source bundle may not contain symlinks")
    source_manifest = strict_json_load_file(manifest_path)
    if source_manifest.get("bundle_schema") != BUNDLE_SCHEMA:
        raise EvidenceError("Unsupported source bundle schema for disclosure")
    raw_lines = records_path.read_bytes()
    if sha256_hex(raw_lines) != source_manifest.get("record_root_sha256"):
        raise EvidenceError("Source bundle record root mismatch")
    records = []
    for raw in raw_lines.splitlines(keepends=True):
        if not raw.endswith(b"\n") or not raw.strip():
            raise EvidenceError("Malformed source records")
        records.append(strict_json_loads(raw.decode("utf-8")))
    by_id = {}
    for record in records:
        record_id = record.get("record_id")
        if record_id in by_id:
            raise EvidenceError("Duplicate source record identity")
        if "projection" in record.get("content", {}):
            raise EvidenceError("Source bundle contains legacy projection metadata")
        by_id[record_id] = record
    scope_id = public_scope_id(scope_seed_hex)
    public_id_mapping: dict[tuple[str, str], tuple[str, str]] = {}
    registry: dict[str, dict] = {}
    type_map = {
        "occurrence": ("public-occurrence", "public-occurrence"),
        "reference": ("public-reference", "public-reference"),
        "payload": ("public-payload", "public-payload"),
    }
    counters = {"public-occurrence": 0, "public-reference": 0, "public-payload": 0}
    for record in sorted(records, key=lambda item: item["record_id"]):
        if record.get("record_type") == "VerificationReceipt":
            continue
        for item in _public_refs_from_content(record["content"]):
            ref_type, ref_id = item.get("type"), item.get("id")
            if ref_type in type_map:
                key = (ref_type, ref_id)
                if key not in public_id_mapping:
                    new_type, registry_kind = type_map[ref_type]
                    ordinal = counters[registry_kind]
                    counters[registry_kind] += 1
                    new_id = derive_public_id(scope_id, registry_kind, ordinal)
                    public_id_mapping[key] = (new_type, new_id)
                    registry[new_id] = {"id": new_id, "kind": registry_kind, "ordinal": ordinal}
    transformed: dict[str, dict] = {}
    visiting: set[str] = set()
    omitted: list[str] = []

    def transform(record_id: str) -> dict | None:
        if record_id in transformed:
            return transformed[record_id]
        if record_id in visiting:
            raise EvidenceError("public-disclosure-reference-cycle")
        record = by_id.get(record_id)
        if record is None:
            raise EvidenceError("public-disclosure-dangling-record-reference")
        if record.get("record_type") == "VerificationReceipt":
            if record_id not in omitted:
                omitted.append(record_id)
            transformed[record_id] = None
            return None
        visiting.add(record_id)
        record_mapping = {}
        for target in sorted(_source_record_references(record["content"])):
            if target == record_id:
                raise EvidenceError("public-disclosure-self-reference")
            target_record = transform(target)
            if target_record is None:
                raise EvidenceError("public-disclosure-references-withheld-record")
            record_mapping[target] = target_record["record_id"]
        public_record = _public_disclosure_record(record, record_mapping, public_id_mapping)
        visiting.remove(record_id)
        transformed[record_id] = public_record
        return public_record

    public_records = []
    record_mapping_report = []
    for record_id in sorted(by_id):
        public_record = transform(record_id)
        if public_record is not None:
            public_records.append(public_record)
            record_mapping_report.append({"source_record_id": record_id,
                                          "public_record_id": public_record["record_id"],
                                          "disposition": "disclosed"})
        else:
            record_mapping_report.append({"source_record_id": record_id,
                                          "public_record_id": None,
                                          "disposition": "withheld-receipt"})
    public_ids = [registry[key] for key in sorted(registry)]
    public_ids_bytes = canonical_json_bytes(public_ids)
    policy_bytes = canonical_json_bytes(PUBLIC_DISCLOSURE_POLICY)
    # Compute root and count before building receipt.
    ordered = sorted(public_records, key=lambda item: item["record_id"])
    root_hash = sha256()
    count = 0
    lines = []
    for record in ordered:
        line = canonical_json_bytes(record) + b"\n"
        lines.append(line)
        root_hash.update(line)
        count += 1
    root = root_hash.hexdigest()
    disclosure_id = "discl:v1:" + hash_json({
        "kind": "disclosure-v1",
        "scope_id": scope_id,
        "policy_identity_sha256": PUBLIC_DISCLOSURE_POLICY["identity_sha256"],
        "public_record_count": count,
        "public_record_root_sha256": root,
    })
    receipt = {
        "receipt_schema": DISCLOSURE_RECEIPT_SCHEMA,
        "receipt_version": DISCLOSURE_RECEIPT_VERSION,
        "disclosure_id": disclosure_id,
        "scope_id": scope_id,
        "policy": copy.deepcopy(PUBLIC_DISCLOSURE_POLICY),
        "public_record_count": count,
        "public_record_root_sha256": root,
        "public_ids": public_ids,
        "statement": "public-disclosure-sanitised-records",
    }
    receipt_bytes = canonical_json_bytes(receipt) + b"\n"
    manifest_extra = {
        "bundle_schema": DISCLOSURE_BUNDLE_SCHEMA,
        "bundle_version": DISCLOSURE_BUNDLE_VERSION,
        "record_schema_version": PUBLIC_SCHEMA_VERSION,
        "disclosure": {
            "scope_id": scope_id,
            "policy": copy.deepcopy(PUBLIC_DISCLOSURE_POLICY),
            "receipt_sha256": sha256_hex(receipt_bytes),
        },
    }
    result = write_bundle(public_records, output_dir, manifest_extra=manifest_extra,
                          extra_files={"disclosure-receipt.json": receipt_bytes})
    audit = {
        "audit_receipt_schema": PRIVATE_AUDIT_SCHEMA,
        "audit_receipt_version": PRIVATE_AUDIT_VERSION,
        "disclosure_id": disclosure_id,
        "scope_id": scope_id,
        "policy": copy.deepcopy(PUBLIC_DISCLOSURE_POLICY),
        "source_bundle_root_sha256": source_manifest.get("record_root_sha256"),
        "public_bundle_root_sha256": root,
        "source_record_count": len(records),
        "public_record_count": count,
        "record_mapping": sorted(record_mapping_report, key=lambda item: item["source_record_id"]),
        "public_id_mapping": sorted([
            {"source_ref_type": ref_type, "source_ref_id": ref_id,
             "public_ref_type": value[0], "public_ref_id": value[1]}
            for (ref_type, ref_id), value in public_id_mapping.items()
        ], key=lambda item: (item["source_ref_type"], item["source_ref_id"])),
        "omitted_record_ids": sorted(omitted),
        "note": "private audit mapping; keep outside public disclosure bundles",
    }
    if private_audit_path is not None:
        audit_path = Path(private_audit_path)
        public_output = Path(output_dir)
        if audit_path.resolve().is_relative_to(public_output.resolve()):
            shutil.rmtree(public_output, ignore_errors=True)
            raise EvidenceError("Private audit receipt must be outside public disclosure bundle")
        if audit_path.exists() or audit_path.is_symlink():
            shutil.rmtree(public_output, ignore_errors=True)
            raise EvidenceError("Private audit receipt output already exists")
        try:
            _write_new_file(audit_path, canonical_json_bytes(audit) + b"\n")
        except Exception:
            shutil.rmtree(public_output, ignore_errors=True)
            raise
    return {
        "manifest": result["manifest"],
        "record_count": count,
        "record_root_sha256": root,
        "records_bytes": result["records_bytes"],
        "disclosure_id": disclosure_id,
        "scope_id": scope_id,
        "public_id_count": len(public_ids),
        "receipt_sha256": sha256_hex(receipt_bytes),
        "private_audit": audit if private_audit_path is not None else None,
    }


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


def synthetic_disclosure_source_records() -> list[dict]:
    archive = "66" * 32
    occurrence = occurrence_id(archive, 0)
    marker_url = "http://private.invalid/SYNTHETIC-PRIVATE-URL-disclosure-target.html"
    private_rule = make_rule(
        "synthetic-private-rule", "1.0",
        {"private_note": "SYNTHETIC-PRIVATE-RULE-DESCRIPTOR"})
    private_policy = make_policy(
        "synthetic-private-policy", "1.0",
        {"private_parameter": "SYNTHETIC-PRIVATE-POLICY-PARAMETER"})
    observation = make_record("ObservationRecord", {
        "observation_kind": "occurrence",
        "defines": [{"type": "occurrence", "id": occurrence}],
        "subject_refs": [{"type": "occurrence", "id": occurrence}],
        "original_reference": {
            "encoding": "hex",
            "bytes_hex": marker_url.encode().hex(),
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
            "kind": "archive-member-mtime", "start": "2001-03-04T12:00:00Z",
            "end": "2001-03-04T12:00:00Z", "precision": "instant",
            "timezone_known": True, "capture_time_claim": False,
        },
        "status": "observed",
        "evidence_tier": "layer-1-original-recorded-identity",
        "reason_codes": ["not-captured", "synthetic-private-reason-code"],
        "provenance": {
            "producer": {"id": "SYNTHETIC-PRIVATE-PRODUCER", "version": "1.0"},
            "rule": private_rule,
            "source": {"kind": "synthetic-private-fixture",
                       "locator": "/synthetic/SYNTHETIC-PRIVATE-LOCATOR-DO-NOT-PUBLISH"},
        },
        "privacy": {"classification": "private-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
        "extensions": {"synthetic:secret": "SYNTHETIC-PRIVATE-EXTENSION-MARKER"},
    })
    decision = make_record("DecisionRecord", {
        "policy": private_policy,
        "outcome": "preserve-ambiguity",
        "basis_record_ids": [observation["record_id"]],
        "defines": [],
        "subject_refs": [{"type": "occurrence", "id": occurrence}],
        "status": "ambiguous",
        "evidence_tier": "policy-decision",
        "reason_codes": ["synthetic-private-reason-code"],
        "provenance": {
            "producer": {"id": "SYNTHETIC-PRIVATE-PRODUCER", "version": "1.0"},
            "rule": private_rule,
            "source": {"kind": "synthetic-private-fixture",
                       "locator": "/synthetic/SYNTHETIC-PRIVATE-LOCATOR-TWO"},
        },
        "privacy": {"classification": "private-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
        "extensions": {"synthetic:secret": "SYNTHETIC-PRIVATE-DECISION-EXTENSION"},
    })
    review = make_record("ReviewRecord", {
        "reviewer": {"kind": "human", "id": "SYNTHETIC-PRIVATE-REVIEWER-ID",
                     "limitations": "SYNTHETIC-PRIVATE-LIMITATIONS-TEXT"},
        "verdict": "confirm",
        "target_record_ids": [decision["record_id"]],
        "rationale_codes": ["synthetic-private-rationale"],
        "confidence_category": "medium",
        "defines": [],
        "subject_refs": [{"type": "record", "id": decision["record_id"]}],
        "status": "observed",
        "evidence_tier": "review-adjudication",
        "reason_codes": ["review-correction-recorded"],
        "provenance": {
            "producer": {"id": "SYNTHETIC-PRIVATE-PRODUCER", "version": "1.0"},
            "rule": private_rule,
            "source": {"kind": "synthetic-private-fixture",
                       "locator": "/synthetic/SYNTHETIC-PRIVATE-REVIEW-LOCATOR"},
        },
        "privacy": {"classification": "private-synthetic"},
        "reversibility": {"supersedes": [], "retracts": []},
    })
    return [observation, decision, review]


# ---- Migration ------------------------------------------------------------

def _legacy_content_refs(content: dict) -> set[str]:
    return _source_record_references(content)


def _legacy_to_current(record: dict, record_mapping: dict[str, str]) -> dict:
    if not isinstance(record, dict):
        raise EvidenceError("migration-invalid-record")
    if set(record) - {"created_at"} != {"schema", "schema_version", "record_type",
                                         "record_id", "content"}:
        raise EvidenceError("migration-unknown-envelope-field")
    if record.get("schema") != SCHEMA_ID:
        raise EvidenceError("migration-unsupported-schema")
    if record.get("schema_version") != "0.9":
        raise EvidenceError("migration-unsupported-source-version")
    if "created_at" in record and not isinstance(record["created_at"], str):
        raise EvidenceError("migration-invalid-created-at")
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
    if "projection" in content:
        raise EvidenceError("migration-legacy-projection-unsupported")
    old_id = record.get("record_id")
    if not isinstance(old_id, str) or not old_id:
        raise EvidenceError("migration-missing-record-id")
    reversibility = content.get("reversibility")
    if not isinstance(reversibility, dict) or set(reversibility) - {"superseded_by"} != {
            "supersedes", "retracts"}:
        raise EvidenceError("migration-invalid-reversibility")
    if reversibility.get("superseded_by"):
        raise EvidenceError("migration-forward-link-not-supported")
    reversibility.pop("superseded_by", None)
    provenance = content.get("provenance")
    if not isinstance(provenance, dict):
        raise EvidenceError("migration-invalid-provenance")
    provenance["migration"] = {
        "from_schema_version": "0.9",
        "source_record_id": old_id,
    }
    # Remap all internal record references after identity recomputation.
    for key in ("supersedes", "retracts"):
        targets = reversibility.get(key, [])
        if not isinstance(targets, list) or any(not isinstance(t, str) for t in targets):
            raise EvidenceError("migration-invalid-reversibility")
        reversibility[key] = [record_mapping[target] for target in targets]
    for key in ("basis_record_ids", "target_record_ids"):
        if key in content:
            targets = content[key]
            if not isinstance(targets, list) or any(not isinstance(t, str) for t in targets):
                raise EvidenceError("migration-invalid-record-reference")
            content[key] = [record_mapping[target] for target in targets]
    for key in ("subject_refs", "object_refs", "alternatives"):
        for item in content.get(key, ()):
            if isinstance(item, dict) and item.get("type") == "record":
                target = item.get("id")
                if target not in record_mapping:
                    raise EvidenceError("migration-dangling-record-reference")
                item["id"] = record_mapping[target]
    return make_record(record_type, content, SCHEMA_VERSION)


def migrate_legacy_bundle(input_path, output_dir, *, dry_run: bool = False) -> dict:
    source = Path(input_path)
    if source.is_symlink() or not source.is_file():
        raise EvidenceError("Legacy evidence input must be a regular file")
    output = Path(output_dir)
    if not dry_run and (output.exists() or output.is_symlink()):
        raise EvidenceError("Use a new output directory for migrated evidence")
    input_bytes = source.read_bytes()
    input_sha = sha256_hex(input_bytes)
    legacy = []
    for raw in input_bytes.splitlines(keepends=True):
        if not raw.endswith(b"\n") or not raw.strip():
            raise EvidenceError("migration-truncated-or-malformed-jsonl")
        try:
            legacy.append(strict_json_loads(raw.decode("utf-8")))
        except EvidenceError as error:
            raise EvidenceError("migration-truncated-or-malformed-jsonl") from error
    by_old_id = {}
    for record in legacy:
        old_id = record.get("record_id") if isinstance(record, dict) else None
        if not isinstance(old_id, str) or not old_id:
            raise EvidenceError("migration-missing-record-id")
        if old_id in by_old_id:
            raise EvidenceError("migration-duplicate-record-id")
        by_old_id[old_id] = record
    ordered_old_ids = []
    state: dict[str, int] = {}

    def collect(old_id: str):
        if state.get(old_id) == 2:
            return
        if state.get(old_id) == 1:
            raise EvidenceError("migration-record-reference-cycle")
        record = by_old_id.get(old_id)
        if record is None:
            raise EvidenceError("migration-dangling-record-reference")
        content = record.get("content")
        if not isinstance(content, dict):
            raise EvidenceError("migration-missing-content")
        state[old_id] = 1
        for target in sorted(_legacy_content_refs(content)):
            if target == old_id:
                raise EvidenceError("migration-self-record-reference")
            if target not in by_old_id:
                raise EvidenceError("migration-dangling-record-reference")
            collect(target)
        state[old_id] = 2
        ordered_old_ids.append(old_id)

    for old_id in sorted(by_old_id):
        collect(old_id)
    # Convert in dependency order; each record's own ID needs target new IDs,
    # and target records already converted.
    converted_records = []
    old_mapping = {}
    for old_id in ordered_old_ids:
        record = by_old_id[old_id]
        content = copy.deepcopy(record["content"])
        # Build mapping for direct dependencies from already converted records.
        for target in sorted(_legacy_content_refs(content)):
            if target not in old_mapping:
                raise EvidenceError("migration-dangling-record-reference")
        # temporary map includes self? self rejected above
        current = _legacy_to_current(record, old_mapping)
        old_mapping[old_id] = current["record_id"]
        converted_records.append(current)
    manifest, data, root = bundle_manifest(converted_records)
    plan = {
        "migration": "evidence-record-0.9-to-1.0",
        "dry_run": bool(dry_run),
        "input_sha256": input_sha,
        "input_records": len(legacy),
        "output_records": len(converted_records),
        "output_record_root_sha256": root,
        "output_bytes": len(data),
        "source_version": "0.9",
        "target_version": SCHEMA_VERSION,
        "operations": ["drop-volatile-created-at", "drop-derived-superseded-by",
                       "add-migration-provenance", "remap-record-references",
                       "recompute-content-derived-record-id"],
    }
    if not dry_run:
        staging = _staging_dir(output)
        staging.mkdir(mode=0o700)
        try:
            _write_new_file(staging / "records.jsonl", data)
            _write_new_file(staging / "manifest.json", canonical_json_bytes(manifest) + b"\n")
            _write_new_file(staging / "migration-receipt.json",
                            canonical_json_bytes(plan) + b"\n")
            if output.exists() or output.is_symlink():
                raise EvidenceError("Output directory appeared during migration")
            staging.rename(output)
        except Exception:
            shutil.rmtree(staging, ignore_errors=True)
            raise
    return plan


def synthetic_command(output_dir, *, with_disclosure: bool = True) -> dict:
    output = Path(output_dir)
    if output.exists():
        raise EvidenceError("Use a new output directory")
    result = write_bundle(synthetic_base_records(), output)
    if with_disclosure:
        source_dir = output / "disclosure-source"
        public_dir = output / "disclosure-public"
        source = synthetic_disclosure_source_records()
        source_result = write_bundle(source, source_dir)
        public_result = build_public_disclosure(
            source_dir, public_dir, scope_seed_hex="a5" * 32)
        result = {**result, "disclosure_source": source_result,
                  "disclosure_public": {key: value for key, value in public_result.items()
                                        if key != "private_audit"}}
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    synthetic = sub.add_parser("synthetic", help="Write a deterministic synthetic evidence bundle")
    synthetic.add_argument("output")
    synthetic.add_argument("--no-disclosure", action="store_true")
    disclose = sub.add_parser("disclose", help="Create a sanitised public disclosure bundle")
    disclose.add_argument("source")
    disclose.add_argument("output")
    disclose.add_argument("--scope-hex")
    disclose.add_argument("--private-audit")
    migrate = sub.add_parser("migrate", help="Migrate a legacy 0.9 JSONL bundle")
    migrate.add_argument("input")
    migrate.add_argument("output")
    migrate.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "synthetic":
            result = synthetic_command(args.output, with_disclosure=not args.no_disclosure)
        elif args.command == "disclose":
            result = build_public_disclosure(
                args.source, args.output, scope_seed_hex=args.scope_hex,
                private_audit_path=args.private_audit)
            result["private_audit"] = None
        else:
            result = migrate_legacy_bundle(args.input, args.output, dry_run=args.dry_run)
    except (EvidenceError, OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
