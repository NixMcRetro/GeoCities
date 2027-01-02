"""W5.1 synthetic segmented store, disclosure and recovery implementation.

Separate research-only module. It does not modify accepted W3/W4 code or
fixtures. Standard-library Python and SQLite only; synthetic data only.
"""
from __future__ import annotations

import argparse
import errno
import fcntl
import gzip
import hashlib
import heapq
import json
import os
from pathlib import Path
import re
import shutil
import signal
import sqlite3
import sys

from geocities_rebuild.w5_fixtures import (
    CURRENT_SCHEMA, CURRENT_VERSION, DISCLOSURE_BUNDLE_SCHEMA,
    DISCLOSURE_BUNDLE_VERSION, DISCLOSURE_POLICY_ID, DISCLOSURE_POLICY_PROFILE,
    DISCLOSURE_POLICY_VERSION, DISCLOSURE_RECEIPT_SCHEMA,
    DISCLOSURE_RECEIPT_VERSION, GENERATION_SCHEMA, GENERATION_VERSION,
    INDEX_SCHEMA, INDEX_VERSION, LOGICAL_BUCKET_COUNT, MAX_MANIFEST_BYTES,
    MAX_OPEN_FILES, MAX_RECEIPT_BYTES, MAX_RECORD_BYTES, MAX_SEGMENT_BYTES,
    MAX_SEGMENT_RECORDS, PARTITION_ASSIGNMENT_RULE, PRIVATE_AUDIT_SCHEMA,
    PRIVATE_AUDIT_VERSION, PRIVATE_MARKER, PUBLIC_ALLOWED_REASON_CODES,
    PUBLIC_PROVENANCE, PUBLIC_RECORD_ID_PREFIX, PUBLIC_RECORD_TYPES,
    PUBLIC_SCHEMA_ID, PUBLIC_SCHEMA_VERSION, RECORD_TYPES, REVIEW_VERDICTS,
    SCHEMA_ID, SCHEMA_VERSION, SEGMENT_SET_SCHEMA, SEGMENT_SET_VERSION,
    W5FixtureError, canonical_json_bytes, canonical_line, derive_public_record_id,
    logical_bucket, make_record, physical_partition, sha256_bytes,
    strict_json_loads, synthetic_scope_id,
)
from geocities_rebuild.w5_netguard import install_from_env

RECORD_ID_RE = re.compile(r"^rec:v1:[0-9a-f]{64}$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
HEX_RE = re.compile(r"^(?:[0-9a-f]{2})*$")
REASON_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
TYPE_CODES = {name: index for index, name in enumerate(RECORD_TYPES)}
TYPE_NAMES = {index: name for index, name in enumerate(RECORD_TYPES)}
EDGE_KINDS = {"reference": 0, "supersedes": 1, "retracts": 2}
EDGE_KIND_NAMES = {index: name for name, index in EDGE_KINDS.items()}
STATES = {"active": 0, "superseded": 1, "retracted": 2}
STATE_NAMES = {value: key for key, value in STATES.items()}
CHUNK_RECORDS = 4000
SQLITE_CACHE_KIB = 32768
MAX_OPEN_FILES_LIMIT = 128
FIXED_FAULT_POINTS = {
    "after_stage_segment_write", "after_stage_segment_fsync",
    "before_segment_set_rename", "after_segment_set_rename",
    "after_generation_manifest_fsync", "before_generation_manifest_rename",
    "after_generation_manifest_rename", "before_index_replace",
    "after_index_replace", "before_current_pointer_replace",
    "after_current_pointer_replace",
}


class W5StoreError(ValueError):
    pass


def _fail(code: str, detail: str = ""):
    raise W5StoreError(code + (":" + detail if detail else ""))


def _record_id_to_blob(record_id: str) -> bytes:
    if not isinstance(record_id, str) or not RECORD_ID_RE.match(record_id):
        _fail("invalid-record-id", str(record_id)[:80])
    return bytes.fromhex(record_id[7:])


def _blob_to_record_id(blob: bytes) -> str:
    return "rec:v1:" + bytes(blob).hex()


def _fsync_dir(path: Path):
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_new(path: Path, data: bytes, mode: int = 0o600):
    if path.is_symlink():
        _fail("output-path-symlink")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, mode)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        try:
            path.unlink()
        except OSError:
            pass
        raise


def _dir_bytes(path: Path) -> int:
    total = 0
    if not path.exists():
        return 0
    for item in path.rglob("*"):
        if item.is_symlink():
            _fail("symlink-in-scratch-or-store", str(item))
        if item.is_file():
            total += item.stat().st_size
    return total


class ScratchSampler:
    def __init__(self, root: Path):
        self.root = root
        self.peak = 0

    def sample(self):
        value = _dir_bytes(self.root)
        if value > self.peak:
            self.peak = value
        return value


class FaultInjector:
    def __init__(self, point=None, kind=None):
        self.point = point
        self.kind = kind

    @classmethod
    def from_env(cls):
        return cls(os.environ.get("W5_FAULT_POINT"), os.environ.get("W5_FAULT_KIND"))

    def hit(self, point: str):
        if self.point is None or self.point != point:
            return
        match = re.match(r"^([A-Za-z0-9_.:/-]+)(?:@(\d+))?$", str(self.kind or "EIO"))
        kind = match.group(1) if match else str(self.kind or "EIO")
        count = int(match.group(2)) if match and match.group(2) else 1
        if not hasattr(self, "_counts"):
            self._counts = {}
        self._counts[point] = self._counts.get(point, 0) + 1
        if self._counts[point] != count:
            return
        if kind == "SIGKILL":
            os.kill(os.getpid(), signal.SIGKILL)
        if kind == "ENOSPC":
            raise OSError(errno.ENOSPC, "injected ENOSPC at " + point)
        if kind == "EIO":
            raise OSError(errno.EIO, "injected EIO at " + point)
        raise W5StoreError("unknown-fault-kind:" + kind)


class StoreLock:
    def __init__(self, store_root: Path, fault=None):
        self.store_root = Path(store_root)
        self.fault = fault
        self.fd = None
        self.path = self.store_root / ".w5-write.lock"
        self.stale_bytes = None

    def __enter__(self):
        self.store_root.mkdir(parents=True, exist_ok=True)
        if self.path.is_symlink():
            _fail("lock-path-symlink")
        flags = os.O_RDWR | os.O_CREAT
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        self.fd = os.open(self.path, flags, 0o600)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(self.fd)
            self.fd = None
            _fail("store-locked")
        raw = os.pread(self.fd, 4096, 0)
        if raw:
            self.stale_bytes = raw
        owner = canonical_line({
            "schema": "geocities.w5.write-lock-owner",
            "version": "1.0",
            "pid": os.getpid(),
        })
        os.ftruncate(self.fd, 0)
        os.pwrite(self.fd, owner, 0)
        os.fsync(self.fd)
        return self

    def release(self, truncate=True):
        if self.fd is None:
            return
        try:
            if truncate:
                os.ftruncate(self.fd, 0)
                os.fsync(self.fd)
        finally:
            try:
                fcntl.flock(self.fd, fcntl.LOCK_UN)
            finally:
                os.close(self.fd)
                self.fd = None

    def __exit__(self, exc_type, exc, tb):
        self.release(truncate=True)
        return False


def _quarantine_destination(store_root: Path, name: str) -> Path:
    base = store_root / "quarantine" / name
    if not base.exists():
        return base
    index = 1
    while True:
        candidate = store_root / "quarantine" / f"{name}__{index}"
        if not candidate.exists():
            return candidate
        index += 1


def _move_to_quarantine(store_root: Path, source: Path, category: str):
    target = _quarantine_destination(store_root, f"{category}/{source.name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    os.replace(source, target)
    return str(target.relative_to(store_root))


def _validate_common_content(record_type: str, content: dict, protocol: dict):
    if set(content) != _expected_content_keys(record_type):
        _fail("content-fields-invalid", record_type)
    partition_key = content["partition_key"]
    if not isinstance(partition_key, str) or not 1 <= len(partition_key) <= 160:
        _fail("invalid-partition-key")
    if not isinstance(content["payload_text"], str):
        _fail("invalid-payload-text")
    if not isinstance(content["private_note"], str):
        _fail("invalid-private-note")
    if not isinstance(content["source_pin"], str) or not HEX64_RE.match(content["source_pin"]):
        _fail("invalid-source-pin")
    if content["privacy"] != {"classification": "private-synthetic"}:
        _fail("invalid-private-privacy-classification")
    reasons = content["reason_codes"]
    if (not isinstance(reasons, list) or not reasons
            or reasons != sorted(set(reasons))
            or any(not isinstance(item, str) or not REASON_RE.match(item) for item in reasons)):
        _fail("invalid-reason-codes")
    references = content["references"]
    if (not isinstance(references, list) or references != sorted(set(references))
            or any(not isinstance(item, str) or not RECORD_ID_RE.match(item) for item in references)):
        _fail("invalid-references")
    rev = content["reversibility"]
    if not isinstance(rev, dict) or set(rev) != {"supersedes", "retracts"}:
        _fail("invalid-reversibility-object")
    for key in ("supersedes", "retracts"):
        items = rev[key]
        if (not isinstance(items, list) or items != sorted(set(items))
                or any(not isinstance(item, str) or not RECORD_ID_RE.match(item) for item in items)):
            _fail("invalid-reversibility-list", key)
    if set(rev["supersedes"]) & set(rev["retracts"]):
        _fail("conflicting-reversibility-link")
    status = content["status"]
    tier = content["evidence_tier"]
    if status not in protocol["records"]["statuses"]:
        _fail("invalid-status", str(status))
    if tier not in protocol["records"]["evidence_tiers"]:
        _fail("invalid-evidence-tier", str(tier))
    if record_type == "ObservationRecord":
        if content["observation_kind"] not in (
                "occurrence", "missing-reference", "temporal-claim", "payload-observation"):
            _fail("invalid-observation-kind")
        if status not in ("observed", "candidate-only", "unresolved", "ambiguous", "conflicting", "inferred", "refused"):
            _fail("invalid-observation-status")
        if tier in ("policy-decision", "review-adjudication", "verification-receipt"):
            _fail("invalid-observation-tier")
    elif record_type == "RelationshipRecord":
        if content["relationship"] not in (
                "reference-unresolved", "conflicting-versions", "contextual-candidate",
                "temporal-ambiguity", "source-affine-policy", "case-variant-candidate"):
            _fail("invalid-relationship")
        if status not in ("candidate-only", "unresolved", "ambiguous", "conflicting", "inferred", "refused"):
            _fail("invalid-relationship-status")
        if tier not in ("layer-4-byte-identical-content", "layer-5-probable-intended-resource", "layer-6-ambiguous-or-unresolved"):
            _fail("invalid-relationship-tier")
        if not references:
            _fail("relationship-requires-references")
    elif record_type == "DecisionRecord":
        if content["outcome"] not in (
                "preserve-unresolved", "preserve-conflict", "preserve-ambiguity",
                "show-alternatives-refuse-selection", "refuse-equivalence",
                "display-exact-capture", "display-byte-identical", "defer",
                "show-temporal-uncertainty"):
            _fail("invalid-decision-outcome")
        if status not in ("candidate-only", "unresolved", "ambiguous", "conflicting", "refused"):
            _fail("invalid-decision-status")
        if tier != "policy-decision":
            _fail("invalid-decision-tier")
        if not references:
            _fail("decision-requires-references")
    elif record_type == "ReviewRecord":
        verdict = content["verdict"]
        if verdict not in REVIEW_VERDICTS:
            _fail("invalid-review-verdict")
        targets = content["target_record_ids"]
        if (not isinstance(targets, list) or not targets or targets != sorted(set(targets))
                or any(not isinstance(item, str) or not RECORD_ID_RE.match(item) for item in targets)):
            _fail("invalid-review-targets")
        if not set(targets).issubset(set(references)):
            _fail("review-targets-not-in-references")
        if content["reviewer_kind"] != "simulated-synthetic":
            _fail("invalid-reviewer-kind")
        if status not in ("observed", "refused"):
            _fail("invalid-review-status")
        if tier != "review-adjudication":
            _fail("invalid-review-tier")
        supersedes = rev["supersedes"]
        retracts = rev["retracts"]
        if verdict == "correct":
            if supersedes != targets or retracts:
                _fail("review-correct-link-mismatch")
        elif verdict == "retract":
            if retracts != targets or supersedes:
                _fail("review-retract-link-mismatch")
        elif supersedes or retracts:
            _fail("review-confirm-refuse-must-not-remove")
    elif record_type == "VerificationReceipt":
        checks = content["checks"]
        if (not isinstance(checks, list) or not checks or checks != sorted(set(checks))
                or any(not isinstance(item, str) or not item for item in checks)):
            _fail("invalid-receipt-checks")
        if status not in ("verified-context", "refused"):
            _fail("invalid-receipt-status")
        if tier != "verification-receipt":
            _fail("invalid-receipt-tier")


def _expected_content_keys(record_type: str) -> set:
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
    return common | extra


def validate_record(record, protocol: dict) -> bytes:
    if not isinstance(record, dict) or set(record) != {
            "schema", "schema_version", "record_type", "record_id", "content"}:
        _fail("record-envelope-fields-invalid")
    if record["schema"] != SCHEMA_ID or record["schema_version"] != SCHEMA_VERSION:
        _fail("record-schema-invalid")
    record_type = record["record_type"]
    if record_type not in RECORD_TYPES:
        _fail("record-type-invalid")
    content = record["content"]
    if not isinstance(content, dict):
        _fail("record-content-invalid")
    _validate_common_content(record_type, content, protocol)
    record_id = record["record_id"]
    if not isinstance(record_id, str) or not RECORD_ID_RE.match(record_id):
        _fail("invalid-record-id")
    try:
        content_bytes = canonical_json_bytes(content)
        schema_q = canonical_json_bytes(record["schema"])
        version_q = canonical_json_bytes(record["schema_version"])
        type_q = canonical_json_bytes(record_type)
        id_q = canonical_json_bytes(record_id)
    except W5FixtureError as error:
        _fail(str(error))
    identity = (b'{"content":' + content_bytes + b',"record_type":' + type_q
                + b',"schema":' + schema_q + b',"schema_version":' + version_q + b'}')
    if record_id != "rec:v1:" + sha256_bytes(identity):
        _fail("record-identity-mismatch")
    raw = (b'{"content":' + content_bytes + b',"record_id":' + id_q
           + b',"record_type":' + type_q + b',"schema":' + schema_q
           + b',"schema_version":' + version_q + b'}\n')
    if len(raw) - 1 > protocol["records"]["max_record_bytes"]:
        _fail("record-too-large")
    return raw


def parse_record_line(raw_line: bytes, protocol: dict) -> tuple[dict, bytes]:
    if not raw_line:
        _fail("empty-record-line")
    if not raw_line.endswith(b"\n"):
        _fail("truncated-record-line")
    if len(raw_line) - 1 > protocol["records"]["max_record_bytes"]:
        _fail("record-too-large")
    try:
        record = strict_json_loads(raw_line)
        canonical = validate_record(record, protocol)
    except W5FixtureError as error:
        _fail(str(error))
    if canonical != raw_line:
        _fail("noncanonical-record-bytes")
    return record, raw_line


def _segment_entry_path(set_hex: str, seg_hash: str) -> str:
    return f"segment-sets/{set_hex}/{seg_hash}.jsonl"


def _layout_object(partition_count: int, segments: list) -> dict:
    partitions = []
    for p in range(partition_count):
        segs = [
            {
                "segment_id": item["segment_id"],
                "sha256": item["sha256"],
                "bytes": item["bytes"],
                "record_count": item["record_count"],
            }
            for item in segments if item["partition"] == p
        ]
        segs.sort(key=lambda item: item["segment_id"])
        partitions.append({"partition": p, "segments": segs})
    return {
        "schema": "geocities.w5.layout",
        "version": "1.0",
        "logical_bucket_count": LOGICAL_BUCKET_COUNT,
        "partition_count": partition_count,
        "assignment_rule": PARTITION_ASSIGNMENT_RULE,
        "partitions": partitions,
    }


def _layout_root(partition_count: int, segments: list) -> str:
    return sha256_bytes(canonical_json_bytes(_layout_object(partition_count, segments)))


def _merge_sorted_files(paths: list, scratch: Path, sampler: ScratchSampler,
                        protocol: dict, max_open_files: int):
    """Yield (record, raw_line) in ascending record_id order."""
    if max_open_files > MAX_OPEN_FILES_LIMIT or max_open_files < 2:
        _fail("invalid-max-open-files")
    current = [Path(p) for p in paths]
    pass_no = 0
    while len(current) > max_open_files:
        next_paths = []
        for group_index in range(0, len(current), max_open_files):
            group = current[group_index:group_index + max_open_files]
            target = scratch / f"merge-{pass_no}-{group_index // max_open_files:04d}.jsonl"
            readers = [g.open("rb") for g in group]
            heap = []
            try:
                with target.open("wb") as out:
                    for file_index, reader in enumerate(readers):
                        line = reader.readline()
                        if line:
                            record, _ = parse_record_line(line, protocol)
                            heapq.heappush(heap, (record["record_id"], file_index, line, record))
                    while heap:
                        key, file_index, line, record = heapq.heappop(heap)
                        out.write(line)
                        following = readers[file_index].readline()
                        if following:
                            next_record, _ = parse_record_line(following, protocol)
                            heapq.heappush(heap, (next_record["record_id"], file_index, following, next_record))
            finally:
                for reader in readers:
                    reader.close()
            next_paths.append(target)
            sampler.sample()
        current = next_paths
        pass_no += 1
        # Only intermediate files are removed by the caller's scratch cleanup.
    readers = [p.open("rb") for p in current]
    heap = []
    try:
        for file_index, reader in enumerate(readers):
            line = reader.readline()
            if line:
                record, _ = parse_record_line(line, protocol)
                heapq.heappush(heap, (record["record_id"], file_index, line, record))
        while heap:
            key, file_index, line, record = heapq.heappop(heap)
            yield record, line
            following = readers[file_index].readline()
            if following:
                next_record, _ = parse_record_line(following, protocol)
                heapq.heappush(heap, (next_record["record_id"], file_index, following, next_record))
    finally:
        for reader in readers:
            reader.close()


def _iter_chunk_records(chunk_path: Path, protocol: dict):
    with chunk_path.open("rb") as stream:
        while True:
            line = stream.readline()
            if not line:
                return
            # Chunk line format: partition:<int>\t<record_id>\t<canonical-line>
            first = line.find(b"\t")
            second = line.find(b"\t", first + 1)
            if first < 0 or second < 0:
                _fail("malformed-sort-chunk")
            yield int(line[:first]), line[first + 1:second].decode("ascii"), line[second + 1:]
            # ensure record_id key used in heap parse; we trust chunk line already validated


def _external_sort_input(input_path: Path, scratch: Path, partition_count: int,
                         protocol: dict, sampler: ScratchSampler, fault):
    chunks = []
    buffer = []
    buffer_bytes = 0
    total_records = 0
    with input_path.open("rb") as stream:
        while True:
            line = stream.readline()
            if not line:
                break
            record, raw = parse_record_line(line, protocol)
            if not raw.endswith(b"\n"):
                _fail("truncated-record-line")
            partition = physical_partition(record["content"]["partition_key"], partition_count)
            record_id = record["record_id"]
            buffer.append((partition, record_id, raw))
            buffer_bytes += len(raw)
            total_records += 1
            if len(buffer) >= CHUNK_RECORDS or buffer_bytes >= 16 * 1024 * 1024:
                buffer.sort(key=lambda item: (item[0], item[1]))
                chunk_path = scratch / f"chunk-{len(chunks):06d}.jsonl.gz"
                with chunk_path.open("wb") as raw_out:
                    with gzip.GzipFile(filename="", mode="wb", fileobj=raw_out,
                                       mtime=0, compresslevel=1) as out:
                        for p, rid, raw_line in buffer:
                            out.write(f"{p}\t{rid}\t".encode("ascii") + raw_line)
                chunks.append(chunk_path)
                buffer = []
                buffer_bytes = 0
                sampler.sample()
    if buffer:
        buffer.sort(key=lambda item: (item[0], item[1]))
        chunk_path = scratch / f"chunk-{len(chunks):06d}.jsonl.gz"
        with chunk_path.open("wb") as raw_out:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw_out,
                               mtime=0, compresslevel=1) as out:
                for p, rid, raw_line in buffer:
                    out.write(f"{p}\t{rid}\t".encode("ascii") + raw_line)
        chunks.append(chunk_path)
        buffer = []
        sampler.sample()
    if total_records == 0:
        _fail("empty-input")
    # Multi-pass merge chunks sorted by (partition, record_id), deleting consumed chunks.
    max_open = min(MAX_OPEN_FILES_LIMIT, max(32, len(chunks)))
    pass_no = 0
    current = chunks
    while len(current) > max_open:
        next_chunks = []
        for group_index in range(0, len(current), max_open):
            group = current[group_index:group_index + max_open]
            target = scratch / f"merge-{pass_no}-{group_index // max_open:04d}.chunks.gz"
            readers = [gzip.open(p, "rb") for p in group]
            heap = []
            try:
                with target.open("wb") as raw_out:
                    with gzip.GzipFile(filename="", mode="wb", fileobj=raw_out,
                                       mtime=0, compresslevel=1) as out:
                        for file_index, reader in enumerate(readers):
                            line = reader.readline()
                            if line:
                                parts = line.split(b"\t", 2)
                                heapq.heappush(heap, (int(parts[0]), parts[1], file_index, line))
                        while heap:
                            p, rid, file_index, line = heapq.heappop(heap)
                            out.write(line)
                            following = readers[file_index].readline()
                            if following:
                                parts = following.split(b"\t", 2)
                                heapq.heappush(heap, (int(parts[0]), parts[1], file_index, following))
            finally:
                for reader in readers:
                    reader.close()
            next_chunks.append(target)
            for old in group:
                old.unlink()
            sampler.sample()
        current = next_chunks
        pass_no += 1

    # Final sorted stream builder (segments) handled by caller; yield p, rid, raw.
    readers = [gzip.open(p, "rb") for p in current]
    paths = list(current)
    heap = []
    try:
        for file_index, reader in enumerate(readers):
            line = reader.readline()
            if line:
                parts = line.split(b"\t", 2)
                heapq.heappush(heap, (int(parts[0]), parts[1], file_index, line))
            else:
                reader.close()
                readers[file_index] = None
                try:
                    paths[file_index].unlink()
                except FileNotFoundError:
                    pass
        while heap:
            p, rid_b, file_index, line = heapq.heappop(heap)
            parts = line.split(b"\t", 2)
            raw = parts[2]
            yield p, rid_b.decode("ascii"), raw
            reader = readers[file_index]
            following = reader.readline() if reader is not None else b""
            if following:
                parts2 = following.split(b"\t", 2)
                heapq.heappush(heap, (int(parts2[0]), parts2[1], file_index, following))
            else:
                if reader is not None:
                    reader.close()
                    readers[file_index] = None
                try:
                    paths[file_index].unlink()
                except FileNotFoundError:
                    pass
    finally:
        for reader in readers:
            if reader is not None:
                reader.close()


def _write_segment_set(sorted_stream, scratch: Path, staged_dir: Path,
                       sampler: ScratchSampler, fault):
    staged_dir.mkdir(parents=True, exist_ok=True)
    segments = []
    current_records = 0
    current_bytes = 0
    hasher = None
    temp_path = None
    out_stream = None
    segment_partition = None

    def flush_segment():
        nonlocal current_records, current_bytes, hasher, temp_path, out_stream, segment_partition
        if out_stream is None:
            return
        out_stream.flush()
        os.fsync(out_stream.fileno())
        out_stream.close()
        out_stream = None
        fault.hit("after_stage_segment_write")
        fault.hit("after_stage_segment_fsync")
        digest = hasher.hexdigest()
        target = staged_dir / f"{digest}.jsonl"
        os.replace(temp_path, target)
        segments.append({
            "sha256": digest,
            "segment_id": "seg:v1:" + digest,
            "bytes": current_bytes,
            "record_count": current_records,
            "partition": segment_partition,
        })
        sampler.sample()
        current_records = 0
        current_bytes = 0
        hasher = None
        temp_path = None
        segment_partition = None

    for partition, record_id, raw in sorted_stream:
        if out_stream is not None:
            if (partition != segment_partition or current_records >= MAX_SEGMENT_RECORDS
                    or current_bytes + len(raw) > MAX_SEGMENT_BYTES):
                flush_segment()
        if out_stream is None:
            segment_partition = partition
            hasher = hashlib.sha256()
            temp_path = scratch / f"segment-tmp-{len(segments):06d}.jsonl"
            out_stream = temp_path.open("wb")
        out_stream.write(raw)
        hasher.update(raw)
        current_records += 1
        current_bytes += len(raw)
    flush_segment()
    return segments


def _id_file_streaming_root(paths: list, scratch: Path, sampler: ScratchSampler,
                            protocol: dict, max_open_files: int) -> str:
    hasher = hashlib.sha256()
    for record, raw in _merge_sorted_files(paths, scratch, sampler, protocol, max_open_files):
        record_sha = sha256_bytes(raw)
        hasher.update(canonical_line({
            "record_id": record["record_id"], "record_sha256": record_sha}))
    return hasher.hexdigest()


def _sqlite_connect(path: Path, *, read_only=False):
    if read_only:
        uri = f"file:{path.as_posix()}?mode=ro&immutable=1"
        conn = sqlite3.connect(uri, uri=True, timeout=5)
    else:
        conn = sqlite3.connect(str(path), timeout=10, isolation_level=None)
        conn.execute("PRAGMA journal_mode=OFF")
        conn.execute("PRAGMA synchronous=OFF")
        conn.execute("PRAGMA locking_mode=EXCLUSIVE")
    conn.execute(f"PRAGMA cache_size=-{SQLITE_CACHE_KIB}")
    conn.execute("PRAGMA temp_store=FILE")
    return conn


def _create_work_db(db_path: Path):
    conn = _sqlite_connect(db_path)
    conn.executescript("""
        CREATE TABLE records(
            id BLOB PRIMARY KEY,
            rtype INTEGER NOT NULL,
            state INTEGER,
            remaining INTEGER NOT NULL DEFAULT 0,
            active_incoming INTEGER NOT NULL DEFAULT 0,
            retired_state INTEGER NOT NULL DEFAULT 0
        ) WITHOUT ROWID;
        CREATE TABLE edges(
            source BLOB NOT NULL,
            target BLOB NOT NULL,
            kind INTEGER NOT NULL,
            PRIMARY KEY(source, target, kind)
        ) WITHOUT ROWID;
        CREATE TABLE reviews(
            source BLOB NOT NULL,
            target BLOB NOT NULL,
            verdict TEXT NOT NULL,
            PRIMARY KEY(source, target)
        ) WITHOUT ROWID;
    """)
    return conn


def _global_verify_and_index(segment_paths: list, protocol: dict, scratch: Path,
                             sampler: ScratchSampler, max_open_files: int,
                             fault=None, final_index_path: Path | None = None):
    work_db = scratch / "work.sqlite"
    conn = _create_work_db(work_db)
    logical_hasher = hashlib.sha256()
    edge_hasher = hashlib.sha256()
    record_inserts = []
    edge_inserts = []
    review_inserts = []
    record_count = 0
    edge_count = 0
    reference_count = 0
    removal_count = 0

    def flush_batch():
        nonlocal record_inserts, edge_inserts, review_inserts
        if record_inserts:
            conn.executemany(
                "INSERT INTO records(id, rtype) VALUES (?, ?)", record_inserts)
            conn.executemany(
                "INSERT INTO edges(source, target, kind) VALUES (?, ?, ?)", edge_inserts)
            if review_inserts:
                conn.executemany(
                    "INSERT INTO reviews(source, target, verdict) VALUES (?, ?, ?)",
                    review_inserts)
            record_inserts = []
            edge_inserts = []
            review_inserts = []

    conn.execute("BEGIN")
    try:
        for record, raw in _merge_sorted_files(segment_paths, scratch, sampler, protocol, max_open_files):
            record_id = record["record_id"]
            id_blob = _record_id_to_blob(record_id)
            record_sha = sha256_bytes(raw)
            logical_hasher.update(canonical_line({
                "record_id": record_id, "record_sha256": record_sha}))
            content = record["content"]
            edge_list = []
            for target_id in content["references"]:
                edge_list.append(("reference", target_id))
            for target_id in content["reversibility"]["supersedes"]:
                edge_list.append(("supersedes", target_id))
            for target_id in content["reversibility"]["retracts"]:
                edge_list.append(("retracts", target_id))
            edge_list.sort(key=lambda item: (item[0], item[1]))
            for kind_name, target_id in edge_list:
                if target_id == record_id:
                    _fail("self-reference-edge")
                target_blob = _record_id_to_blob(target_id)
                kind_code = EDGE_KINDS[kind_name]
                edge_inserts.append((id_blob, target_blob, kind_code))
                edge_hasher.update(canonical_line({
                    "source_record_id": record_id,
                    "edge_kind": kind_name,
                    "target_record_id": target_id,
                }))
                edge_count += 1
                if kind_code == 0:
                    reference_count += 1
                else:
                    removal_count += 1
            record_inserts.append((id_blob, TYPE_CODES[record["record_type"]]))
            if record["record_type"] == "ReviewRecord":
                verdict = content["verdict"]
                for target_id in content["target_record_ids"]:
                    review_inserts.append((id_blob, _record_id_to_blob(target_id), verdict))
            record_count += 1
            if len(record_inserts) >= 2000:
                flush_batch()
                conn.execute("COMMIT")
                conn.execute("BEGIN")
            if record_count % 20000 == 0:
                sampler.sample()
        flush_batch()
        conn.execute("COMMIT")
    except sqlite3.IntegrityError as error:
        conn.execute("ROLLBACK")
        conn.close()
        if "records.id" in str(error) or "UNIQUE constraint failed: records.id" in str(error):
            _fail("duplicate-record-id")
        _fail("duplicate-edge-or-review", str(error))
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        conn.close()
        raise
    sampler.sample()
    logical_root = logical_hasher.hexdigest()
    edge_root = edge_hasher.hexdigest()

    # Global semantic checks and active-source traversal.
    try:
        if conn.execute("SELECT 1 FROM edges WHERE source = target LIMIT 1").fetchone():
            _fail("self-edge")
        if conn.execute("""
            SELECT 1 FROM edges e LEFT JOIN records r ON r.id = e.target
            WHERE r.id IS NULL LIMIT 1
        """).fetchone():
            _fail("dangling-reference")
        row = conn.execute("""
            SELECT 1 FROM records d WHERE d.rtype = ?
            AND NOT EXISTS (
                SELECT 1 FROM edges e JOIN records t ON t.id = e.target
                WHERE e.source = d.id AND e.kind = 0 AND t.rtype != ?
            ) LIMIT 1
        """, (TYPE_CODES["DecisionRecord"], TYPE_CODES["DecisionRecord"])).fetchone()
        if row:
            _fail("decision-without-non-decision-basis")
        conn.execute("BEGIN")
        conn.execute("""
            CREATE TABLE incoming(target BLOB PRIMARY KEY, c INTEGER NOT NULL) WITHOUT ROWID
        """)
        conn.execute("""
            INSERT INTO incoming(target, c)
            SELECT target, COUNT(*) FROM edges WHERE kind != 0 GROUP BY target
        """)
        conn.execute("""
            UPDATE records SET remaining = COALESCE(
                (SELECT c FROM incoming WHERE incoming.target = records.id), 0)
        """)
        conn.execute("DROP TABLE incoming")
        conn.execute("""
            CREATE TABLE queue(id BLOB PRIMARY KEY) WITHOUT ROWID
        """)
        conn.execute("INSERT INTO queue SELECT id FROM records WHERE remaining = 0")
        conn.execute("COMMIT")
        processed = 0
        while True:
            rows = conn.execute(
                "SELECT id FROM queue ORDER BY id LIMIT 1000").fetchall()
            if not rows:
                break
            conn.execute("BEGIN")
            for (rid,) in rows:
                conn.execute("DELETE FROM queue WHERE id = ?", (rid,))
                row = conn.execute(
                    "SELECT state, remaining, active_incoming, retired_state FROM records WHERE id = ?",
                    (rid,)).fetchone()
                if row is None:
                    _fail("graph-node-missing")
                state = 0 if row[2] == 0 else row[3]
                conn.execute("UPDATE records SET state = ? WHERE id = ?", (state, rid))
                processed += 1
                outgoing = conn.execute(
                    "SELECT target, kind FROM edges WHERE source = ? AND kind != 0 ORDER BY target, kind",
                    (rid,)).fetchall()
                for target, kind in outgoing:
                    trow = conn.execute(
                        "SELECT remaining, active_incoming, retired_state FROM records WHERE id = ?",
                        (target,)).fetchone()
                    if trow is None:
                        _fail("dangling-removal-target")
                    remaining = trow[0] - 1
                    active_incoming = trow[1]
                    retired = trow[2]
                    if state == 0:
                        active_incoming += 1
                        if active_incoming > 1:
                            _fail("multiple-active-removal-sources")
                        retired = 1 if kind == 1 else 2
                    conn.execute(
                        "UPDATE records SET remaining = ?, active_incoming = ?, retired_state = ? WHERE id = ?",
                        (remaining, active_incoming, retired, target))
                    if remaining == 0:
                        conn.execute("INSERT OR IGNORE INTO queue(id) VALUES (?)", (target,))
            conn.execute("COMMIT")
            sampler.sample()
        if processed != record_count:
            _fail("removal-graph-cycle")
        if conn.execute("""
            SELECT 1 FROM reviews rev JOIN records r ON r.id = rev.source
            WHERE r.state = 0
            GROUP BY rev.target HAVING COUNT(DISTINCT rev.verdict) > 1 LIMIT 1
        """).fetchone():
            _fail("contradictory-active-reviews")
        state_counts = {STATE_NAMES[row[0]]: row[1] for row in conn.execute(
            "SELECT state, COUNT(*) FROM records GROUP BY state")}
        edge_counts = {EDGE_KIND_NAMES[row[0]]: row[1] for row in conn.execute(
            "SELECT kind, COUNT(*) FROM edges GROUP BY kind")}
        # Final persistent index schema: records (with state), edges, meta.
        conn.execute("BEGIN")
        conn.execute("DROP TABLE reviews")
        conn.execute("DROP TABLE queue")
        conn.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID")
        index_hasher = hashlib.sha256()
        for blob, rtype, state in conn.execute(
                "SELECT id, rtype, state FROM records ORDER BY id"):
            index_hasher.update(canonical_line({
                "kind": "record",
                "record_id": _blob_to_record_id(blob),
                "record_type": TYPE_NAMES[rtype],
                "state": STATE_NAMES[state],
            }))
        for source, target, kind in conn.execute(
                "SELECT source, target, kind FROM edges ORDER BY source, target, kind"):
            index_hasher.update(canonical_line({
                "kind": "edge",
                "source_record_id": _blob_to_record_id(source),
                "target_record_id": _blob_to_record_id(target),
                "edge_kind": EDGE_KIND_NAMES[kind],
            }))
        index_root = index_hasher.hexdigest()
        meta = {
            "schema": INDEX_SCHEMA, "version": INDEX_VERSION,
            "logical_record_root_sha256": logical_root,
            "global_edge_root_sha256": edge_root,
            "index_logical_root_sha256": index_root,
            "record_count": str(record_count),
            "edge_count": str(edge_count),
            "active_count": str(state_counts.get("active", 0)),
            "superseded_count": str(state_counts.get("superseded", 0)),
            "retracted_count": str(state_counts.get("retracted", 0)),
        }
        conn.executemany("INSERT INTO meta(key, value) VALUES (?, ?)", sorted(meta.items()))
        conn.execute("COMMIT")
    except sqlite3.IntegrityError as error:
        conn.close()
        _fail("global-integrity-error", str(error))
    except Exception:
        try:
            conn.close()
        except Exception:
            pass
        raise
    # Vacuum into final index path when requested.
    final_path = None
    if final_index_path is not None:
        final_path = Path(final_index_path)
        if final_path.exists():
            final_path.unlink()
        conn.execute("VACUUM INTO ?", (str(final_path),))
    conn.close()
    sampler.sample()
    try:
        os.unlink(work_db)
    except FileNotFoundError:
        pass
    for suffix in ("-journal", "-wal", "-shm"):
        try:
            os.unlink(str(work_db) + suffix)
        except FileNotFoundError:
            pass
    return {
        "logical_record_root_sha256": logical_root,
        "global_edge_root_sha256": edge_root,
        "index_logical_root_sha256": index_root,
        "counts": {
            "record_count": record_count,
            "edge_count": edge_count,
            "reference_edge_count": reference_count,
            "removal_edge_count": removal_count,
            "active_count": state_counts.get("active", 0),
            "superseded_count": state_counts.get("superseded", 0),
            "retracted_count": state_counts.get("retracted", 0),
        },
        "final_index_path": str(final_path) if final_path else None,
    }


def _read_current(store_root: Path, protocol: dict):
    current_path = store_root / "current.json"
    if not current_path.exists():
        return None
    if current_path.is_symlink() or not current_path.is_file():
        _fail("invalid-current-pointer-path")
    raw = current_path.read_bytes()
    if len(raw) > MAX_MANIFEST_BYTES:
        _fail("current-pointer-too-large")
    try:
        current = strict_json_loads(raw)
    except W5FixtureError as error:
        _fail(str(error))
    if canonical_line(current) != raw:
        _fail("noncanonical-current-pointer")
    if set(current) != {"schema", "version", "generation_id", "manifest_sha256"}:
        _fail("invalid-current-pointer-fields")
    if current["schema"] != CURRENT_SCHEMA or current["version"] != CURRENT_VERSION:
        _fail("invalid-current-pointer-schema")
    gen_id = current["generation_id"]
    if not isinstance(gen_id, str) or not gen_id.startswith("gen:v1:") or len(gen_id) != 71:
        _fail("invalid-generation-id")
    if not HEX64_RE.match(current["manifest_sha256"]):
        _fail("invalid-current-manifest-sha")
    manifest_path = store_root / "generations" / (gen_id[7:] + ".json")
    if manifest_path.is_symlink() or not manifest_path.is_file():
        _fail("missing-generation-manifest")
    manifest_raw = manifest_path.read_bytes()
    if sha256_bytes(manifest_raw) != current["manifest_sha256"]:
        _fail("generation-manifest-hash-mismatch")
    try:
        manifest = strict_json_loads(manifest_raw)
    except W5FixtureError as error:
        _fail(str(error))
    if canonical_line(manifest) != manifest_raw:
        _fail("noncanonical-generation-manifest")
    if manifest.get("generation_id") != gen_id:
        _fail("generation-id-mismatch")
    body = dict(manifest)
    body.pop("generation_id", None)
    if "gen:v1:" + sha256_bytes(canonical_json_bytes(body)) != gen_id:
        _fail("generation-id-content-mismatch")
    return current, manifest


def _store_segments_from_manifest(store_root: Path, manifest: dict, verify_hashes=True):
    entries = manifest.get("segments")
    if not isinstance(entries, list):
        _fail("invalid-manifest-segments")
    result = []
    seen_ids = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {
                "segment_id", "path", "set_id", "sha256", "bytes", "record_count", "partition"}:
            _fail("invalid-segment-entry")
        seg_id = entry["segment_id"]
        if not isinstance(seg_id, str) or not seg_id.startswith("seg:v1:") or len(seg_id) != 71:
            _fail("invalid-segment-id")
        sha = entry["sha256"]
        if seg_id != "seg:v1:" + sha or not HEX64_RE.match(sha):
            _fail("segment-id-hash-mismatch")
        if seg_id in seen_ids:
            _fail("duplicate-segment-id")
        seen_ids.add(seg_id)
        set_id = entry["set_id"]
        if not isinstance(set_id, str) or not set_id.startswith("set:v1:") or len(set_id) != 71:
            _fail("invalid-segment-set-id")
        expected_path = _segment_entry_path(set_id[7:], sha)
        if entry["path"] != expected_path:
            _fail("segment-path-mismatch")
        if type(entry["partition"]) is not int or entry["partition"] < 0:
            _fail("invalid-segment-partition")
        if type(entry["bytes"]) is not int or entry["bytes"] < 0:
            _fail("invalid-segment-bytes")
        if type(entry["record_count"]) is not int or entry["record_count"] < 0:
            _fail("invalid-segment-record-count")
        path = store_root / expected_path
        if path.is_symlink() or not path.is_file():
            _fail("missing-or-symlink-segment")
        raw = path.read_bytes()
        if len(raw) != entry["bytes"] or sha256_bytes(raw) != sha:
            _fail("segment-hash-or-size-mismatch")
        result.append((path, entry))
    return result


def _verify_manifest_structure(store_root: Path, manifest: dict, protocol: dict):
    required = {
        "schema", "version", "generation_id", "parent_generation_id",
        "generation_number", "partition_count", "logical_bucket_count",
        "assignment_rule", "segment_sets", "segments", "added_record_root_sha256",
        "added_record_count", "counts", "roots",
    }
    if not isinstance(manifest, dict) or set(manifest) != required:
        _fail("invalid-generation-manifest-fields")
    if manifest["schema"] != GENERATION_SCHEMA or manifest["version"] != GENERATION_VERSION:
        _fail("invalid-generation-schema")
    if manifest["logical_bucket_count"] != LOGICAL_BUCKET_COUNT:
        _fail("invalid-logical-bucket-count")
    if manifest["assignment_rule"] != PARTITION_ASSIGNMENT_RULE:
        _fail("invalid-assignment-rule")
    p = manifest["partition_count"]
    if type(p) is not int or p not in (1, 4, 16, 64):
        _fail("invalid-partition-count")
    gen_num = manifest["generation_number"]
    if type(gen_num) is not int or gen_num < 0:
        _fail("invalid-generation-number")
    if gen_num == 0 and manifest["parent_generation_id"] is not None:
        _fail("initial-generation-has-parent")
    if gen_num > 0 and (not isinstance(manifest["parent_generation_id"], str)
                        or not manifest["parent_generation_id"].startswith("gen:v1:")):
        _fail("missing-parent-generation")
    if not HEX64_RE.match(str(manifest["added_record_root_sha256"])):
        _fail("invalid-added-record-root")
    if type(manifest["added_record_count"]) is not int or manifest["added_record_count"] < 0:
        _fail("invalid-added-record-count")
    counts = manifest["counts"]
    expected_counts = {"record_count", "edge_count", "reference_edge_count",
                       "removal_edge_count", "active_count", "superseded_count", "retracted_count"}
    if not isinstance(counts, dict) or set(counts) != expected_counts:
        _fail("invalid-counts-fields")
    if any(type(v) is not int or v < 0 for v in counts.values()):
        _fail("invalid-count-values")
    roots = manifest["roots"]
    expected_roots = {"logical_record_root_sha256", "global_edge_root_sha256",
                      "layout_root_sha256", "index_logical_root_sha256"}
    if not isinstance(roots, dict) or set(roots) != expected_roots:
        _fail("invalid-roots-fields")
    if any(not isinstance(v, str) or not HEX64_RE.match(v) for v in roots.values()):
        _fail("invalid-root-hash")
    segs = manifest["segments"]
    if not isinstance(segs, list):
        _fail("invalid-segments-list")
    partitions = [{"partition": i, "segment_ids": []} for i in range(p)]
    for entry in segs:
        if type(entry["partition"]) is not int or not 0 <= entry["partition"] < p:
            _fail("segment-partition-out-of-range")
        partitions[entry["partition"]]["segment_ids"].append(entry["segment_id"])
    for part in partitions:
        part["segment_ids"].sort()
    # verify segment sets and set ids
    set_ids = manifest["segment_sets"]
    if not isinstance(set_ids, list) or set_ids != sorted(set(set_ids)):
        _fail("invalid-segment-sets")
    by_set = {}
    for entry in segs:
        by_set.setdefault(entry["set_id"], []).append(entry["sha256"])
    expected_sets = {}
    for set_id, shas in by_set.items():
        body = {"schema": SEGMENT_SET_SCHEMA, "version": SEGMENT_SET_VERSION,
                "segment_sha256s": sorted(shas)}
        if "set:v1:" + sha256_bytes(canonical_json_bytes(body)) != set_id:
            _fail("segment-set-id-mismatch")
        expected_sets[set_id] = sorted(shas)
    if sorted(expected_sets) != set_ids:
        _fail("segment-sets-list-mismatch")
    layout_root = sha256_bytes(canonical_json_bytes(
        _layout_object(p, segs)))
    if layout_root != roots["layout_root_sha256"]:
        _fail("layout-root-mismatch")
    for part in partitions:
        part["segments"] = [
            {"segment_id": e["segment_id"], "sha256": e["sha256"],
             "bytes": e["bytes"], "record_count": e["record_count"]}
            for e in segs if e["partition"] == part["partition"]
        ]
    return p


def _parent_manifest(store_root: Path, manifest: dict):
    parent_id = manifest["parent_generation_id"]
    if parent_id is None:
        return None
    path = store_root / "generations" / (parent_id[7:] + ".json")
    if path.is_symlink() or not path.is_file():
        _fail("missing-parent-manifest")
    raw = path.read_bytes()
    try:
        parent = strict_json_loads(raw)
    except W5FixtureError as error:
        _fail(str(error))
    if canonical_line(parent) != raw or parent.get("generation_id") != parent_id:
        _fail("invalid-parent-manifest")
    body = dict(parent)
    body.pop("generation_id", None)
    if "gen:v1:" + sha256_bytes(canonical_json_bytes(body)) != parent_id:
        _fail("parent-generation-id-mismatch")
    return parent


def _index_meta_and_root(index_path: Path, protocol: dict):
    if index_path.is_symlink() or not index_path.is_file():
        _fail("missing-or-symlink-index")
    try:
        conn = _sqlite_connect(index_path, read_only=True)
        meta_rows = conn.execute("SELECT key, value FROM meta").fetchall()
        meta = {k: v for k, v in meta_rows}
        required = {"schema", "version", "logical_record_root_sha256",
                    "global_edge_root_sha256", "index_logical_root_sha256",
                    "record_count", "edge_count", "active_count", "superseded_count",
                    "retracted_count"}
        if set(meta) != required:
            _fail("index-meta-fields-invalid")
        if meta["schema"] != INDEX_SCHEMA or meta["version"] != INDEX_VERSION:
            _fail("index-schema-invalid")
        hasher = hashlib.sha256()
        record_count = 0
        for blob, rtype, state in conn.execute(
                "SELECT id, rtype, state FROM records ORDER BY id"):
            hasher.update(canonical_line({
                "kind": "record", "record_id": _blob_to_record_id(blob),
                "record_type": TYPE_NAMES[int(rtype)], "state": STATE_NAMES[int(state)]}))
            record_count += 1
        edge_count = 0
        for source, target, kind in conn.execute(
                "SELECT source, target, kind FROM edges ORDER BY source, target, kind"):
            hasher.update(canonical_line({
                "kind": "edge", "source_record_id": _blob_to_record_id(source),
                "target_record_id": _blob_to_record_id(target),
                "edge_kind": EDGE_KIND_NAMES[int(kind)]}))
            edge_count += 1
        root = hasher.hexdigest()
        if root != meta["index_logical_root_sha256"]:
            _fail("stored-index-logical-root-mismatch")
        if str(record_count) != meta["record_count"] or str(edge_count) != meta["edge_count"]:
            _fail("stored-index-count-mismatch")
        return meta, root
    except sqlite3.Error as error:
        _fail("index-sqlite-error", str(error))
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _gen_body(manifest: dict) -> dict:
    return {k: v for k, v in manifest.items() if k != "generation_id"}


def _fault_hit(fault, point):
    if fault is not None:
        fault.hit(point)


def recover_store(store_root, protocol: dict, fault=None):
    store = Path(store_root)
    with StoreLock(store, fault=fault) as lock:
        # stale lock bytes are preserved as quarantine metadata if present.
        quarantined = []
        if lock.stale_bytes:
            q = _quarantine_destination(store, "lock/stale-lock-owner.json")
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_bytes(lock.stale_bytes)
            quarantined.append(str(q.relative_to(store)))
        current = None
        active_chain = set()
        active_sets = set()
        active_manifest = None
        try:
            loaded = _read_current(store, protocol)
        except W5StoreError:
            _fail("corrupt-current-pointer")
        if loaded is not None:
            current, active_manifest = loaded
            _verify_manifest_structure(store, active_manifest, protocol)
            chain = [active_manifest]
            parent_id = active_manifest["parent_generation_id"]
            seen = {active_manifest["generation_id"]}
            while parent_id is not None:
                if parent_id in seen:
                    _fail("parent-generation-cycle")
                seen.add(parent_id)
                parent = _parent_manifest(store, chain[-1])
                if parent is None:
                    break
                _verify_manifest_structure(store, parent, protocol)
                chain.append(parent)
                parent_id = parent["parent_generation_id"]
            active_chain = {m["generation_id"] for m in chain}
            for manifest in chain:
                for entry in manifest["segments"]:
                    active_sets.add(entry["set_id"])
            # verify active segments exist and hashes match
            for manifest in chain:
                _store_segments_from_manifest(store, manifest, verify_hashes=True)
        # quarantine all staging directories
        staging_root = store / ".scratch"
        if staging_root.is_dir() and not staging_root.is_symlink():
            for item in sorted(staging_root.iterdir()):
                if item.is_symlink():
                    _fail("symlink-in-scratch")
                q = _move_to_quarantine(store, item, "staging")
                quarantined.append(q)
        # quarantine orphan generation manifests
        gen_dir = store / "generations"
        if gen_dir.is_dir() and not gen_dir.is_symlink():
            for item in sorted(gen_dir.iterdir()):
                if item.suffix != ".json":
                    q = _move_to_quarantine(store, item, "generations")
                    quarantined.append(q)
                    continue
                gen_id = "gen:v1:" + item.stem
                if gen_id not in active_chain:
                    q = _move_to_quarantine(store, item, "generations")
                    quarantined.append(q)
        # quarantine orphan segment sets
        sets_dir = store / "segment-sets"
        if sets_dir.is_dir() and not sets_dir.is_symlink():
            for item in sorted(sets_dir.iterdir()):
                set_id = "set:v1:" + item.name
                if set_id not in active_sets:
                    q = _move_to_quarantine(store, item, "segment-sets")
                    quarantined.append(q)
        index_rebuilt = False
        if active_manifest is not None:
            expected_index_root = active_manifest["roots"]["index_logical_root_sha256"]
            need_rebuild = True
            try:
                meta, root = _index_meta_and_root(store / "index.sqlite", protocol)
                if (root == expected_index_root
                        and meta["logical_record_root_sha256"] == active_manifest["roots"]["logical_record_root_sha256"]
                        and meta["global_edge_root_sha256"] == active_manifest["roots"]["global_edge_root_sha256"]
                        and int(meta["record_count"]) == active_manifest["counts"]["record_count"]):
                    need_rebuild = False
            except W5StoreError:
                need_rebuild = True
            if need_rebuild:
                # rebuild derived index from committed segments only
                scratch = store / ".scratch" / "recover-index"
                scratch.mkdir(parents=True, exist_ok=True)
                sampler = ScratchSampler(store / ".scratch")
                segment_paths = [store / e["path"] for e in active_manifest["segments"]]
                final_index = scratch / "index.sqlite"
                result = _global_verify_and_index(
                    segment_paths, protocol, scratch, sampler,
                    protocol["partitioning"]["max_open_files"], fault=fault,
                    final_index_path=final_index)
                if (result["logical_record_root_sha256"] != active_manifest["roots"]["logical_record_root_sha256"]
                        or result["global_edge_root_sha256"] != active_manifest["roots"]["global_edge_root_sha256"]
                        or result["index_logical_root_sha256"] != expected_index_root):
                    _fail("recovered-index-roots-mismatch")
                _fault_hit(fault, "before_index_replace")
                os.replace(final_index, store / "index.sqlite")
                _fsync_dir(store)
                _fault_hit(fault, "after_index_replace")
                index_rebuilt = True
                # cleanup recovery scratch
                shutil.rmtree(store / ".scratch", ignore_errors=True)
            else:
                shutil.rmtree(store / ".scratch", ignore_errors=True)
        else:
            index_path = store / "index.sqlite"
            if index_path.exists() or index_path.is_symlink():
                q = _move_to_quarantine(store, index_path, "derived-index")
                quarantined.append(q)
            shutil.rmtree(store / ".scratch", ignore_errors=True)
        _fsync_dir(store)
        return {
            "store": str(store),
            "published_generation_id": current["generation_id"] if current else None,
            "quarantined_paths": sorted(quarantined),
            "index_rebuilt": index_rebuilt,
            "stale_lock_metadata_found": bool(lock.stale_bytes),
            "store_locked": False,
        }


def _build_generation_locked(store: Path, input_paths: list, partition_count: int,
                             protocol: dict, append: bool, fault, sampler: ScratchSampler):
    # Compute input digest for scratch attempt naming.
    input_hasher = hashlib.sha256()
    input_bytes = 0
    for p in input_paths:
        with Path(p).open("rb") as stream:
            while chunk := stream.read(1 << 20):
                input_hasher.update(chunk)
                input_bytes += len(chunk)
    if input_bytes == 0:
        _fail("empty-input")
    parent_current = _read_current(store, protocol)
    if append:
        if parent_current is None:
            _fail("append-without-current-generation")
        parent_manifest = parent_current[1]
        if parent_manifest["partition_count"] != partition_count:
            _fail("append-partition-count-mismatch")
        parent_id = parent_manifest["generation_id"]
        generation_number = parent_manifest["generation_number"] + 1
        parent_segments = list(parent_manifest["segments"])
        parent_segment_paths = [store / e["path"] for e in parent_segments]
        parent_sets = set(parent_manifest["segment_sets"])
    else:
        if parent_current is not None:
            # If store already has published generation and exactly one input
            # whose bytes reproduce it, idempotent restart is handled after build;
            # otherwise reject overwrite of existing published store.
            _fail("base-build-on-existing-store")
        parent_manifest = None
        parent_id = None
        generation_number = 0
        parent_segments = []
        parent_segment_paths = []
        parent_sets = set()
    attempt_id = sha256_bytes(canonical_json_bytes({
        "parent": parent_id, "input_sha256": input_hasher.hexdigest(),
        "append": append, "partitions": partition_count}))[:16]
    scratch_root = store / ".scratch"
    scratch_root.mkdir(parents=True, exist_ok=True)
    scratch = scratch_root / f"attempt-{attempt_id}"
    if scratch.exists():
        _fail("scratch-attempt-already-exists")
    scratch.mkdir(mode=0o700)
    work_scratch = scratch / "work"
    work_scratch.mkdir(mode=0o700)
    segments_staged = scratch / "segments-staged"
    sampler.sample()

    # External sort and segment build over each input file in order.
    total_added = 0
    new_segments = []
    staged_segment_files = {}
    for input_path in input_paths:
        def sorted_stream_for(path=input_path):
            # _external_sort_input validates and returns generator; wrap as iterator.
            return _external_sort_input(Path(path), work_scratch, partition_count,
                                        protocol, sampler, fault)
        stream = sorted_stream_for()
        # _write_segment_set iterates stream and writes segment temp files in scratch/work;
        # staged destination directory is temporary; segment files are hashed.
        # We need per-input segment files isolated? For append multiple inputs
        # represent one added record set; write into same staged dir and accumulate.
        # Implement inline segment builder for this input.
        staged_dir = segments_staged
        staged_dir.mkdir(parents=True, exist_ok=True)
        current_records = 0
        current_bytes = 0
        hasher = None
        temp_path = None
        out_stream = None
        segment_partition = None
        def flush_segment():
            nonlocal current_records, current_bytes, hasher, temp_path, out_stream, segment_partition
            if out_stream is None:
                return
            out_stream.flush()
            os.fsync(out_stream.fileno())
            out_stream.close()
            out_stream = None
            _fault_hit(fault, "after_stage_segment_write")
            _fault_hit(fault, "after_stage_segment_fsync")
            digest = hasher.hexdigest()
            target = staged_dir / f"{digest}.jsonl"
            if target.exists():
                _fail("duplicate-staged-segment-content")
            os.replace(temp_path, target)
            new_segments.append({
                "sha256": digest,
                "segment_id": "seg:v1:" + digest,
                "bytes": current_bytes,
                "record_count": current_records,
                "partition": segment_partition,
            })
            staged_segment_files[digest] = target
            sampler.sample()
            current_records = 0
            current_bytes = 0
            hasher = None
            temp_path = None
            segment_partition = None
        for part, rid, raw in stream:
            if out_stream is not None:
                if (part != segment_partition or current_records >= MAX_SEGMENT_RECORDS
                        or current_bytes + len(raw) > MAX_SEGMENT_BYTES):
                    flush_segment()
            if out_stream is None:
                segment_partition = part
                hasher = hashlib.sha256()
                temp_path = work_scratch / f"segment-tmp-{len(new_segments):06d}-{total_added}.jsonl"
                out_stream = temp_path.open("wb")
            out_stream.write(raw)
            hasher.update(raw)
            current_records += 1
            current_bytes += len(raw)
            total_added += 1
        flush_segment()
    if not new_segments:
        _fail("no-new-records")
    # Remove sort chunks/work tmp files before global verification.
    for item in sorted(work_scratch.iterdir()):
        if item.is_file():
            item.unlink()
        elif item.is_dir():
            shutil.rmtree(item)
    sampler.sample()

    # New segment set identity, staged move into immutable set path, then global verification.
    added_shas = sorted(item["sha256"] for item in new_segments)
    set_body = {"schema": SEGMENT_SET_SCHEMA, "version": SEGMENT_SET_VERSION,
                "segment_sha256s": added_shas}
    set_hex = sha256_bytes(canonical_json_bytes(set_body))
    set_id = "set:v1:" + set_hex
    for item in new_segments:
        item["set_id"] = set_id
        item["path"] = _segment_entry_path(set_hex, item["sha256"])
    set_final = store / "segment-sets" / set_hex
    set_final.parent.mkdir(parents=True, exist_ok=True)
    if set_final.exists():
        if set_final.is_symlink() or not set_final.is_dir():
            _fail("invalid-existing-segment-set")
        for item in new_segments:
            existing = set_final / f"{item['sha256']}.jsonl"
            if existing.is_symlink() or not existing.is_file():
                _fail("existing-segment-set-incomplete")
            if sha256_bytes(existing.read_bytes()) != item["sha256"]:
                _fail("existing-segment-set-corrupt")
        shutil.rmtree(segments_staged)
    else:
        _fault_hit(fault, "before_segment_set_rename")
        os.replace(segments_staged, set_final)
        _fsync_dir(set_final.parent)
        _fault_hit(fault, "after_segment_set_rename")
    all_segments = parent_segments + new_segments
    new_segment_paths = [store / item["path"] for item in new_segments]
    all_segment_paths = parent_segment_paths + new_segment_paths
    sampler.sample()
    # Global verification and index build in scratch; final index temp path.
    index_temp_dir = scratch / "index"
    index_temp_dir.mkdir(mode=0o700)
    final_index_temp = index_temp_dir / "index.sqlite"
    global_result = _global_verify_and_index(
        all_segment_paths, protocol, scratch, sampler,
        protocol["partitioning"]["max_open_files"], fault=fault,
        final_index_path=final_index_temp)
    # Added record root equals global record root for a base generation; for
    # append it covers only the new segments.
    if parent_manifest is None:
        added_root = global_result["logical_record_root_sha256"]
    else:
        added_root = _id_file_streaming_root(
            new_segment_paths, work_scratch, sampler, protocol,
            protocol["partitioning"]["max_open_files"])
    if parent_manifest is not None:
        # Verify new records do not duplicate any existing record IDs: global
        # duplicate PK check already caught duplicates because all old+new
        # segments were merged together.
        pass
    layout_root = _layout_root(partition_count, all_segments)
    segment_sets = sorted(parent_sets | {set_id})
    manifest_body = {
        "schema": GENERATION_SCHEMA,
        "version": GENERATION_VERSION,
        "parent_generation_id": parent_id,
        "generation_number": generation_number,
        "partition_count": partition_count,
        "logical_bucket_count": LOGICAL_BUCKET_COUNT,
        "assignment_rule": PARTITION_ASSIGNMENT_RULE,
        "segment_sets": segment_sets,
        "segments": sorted(all_segments, key=lambda item: (item["partition"], item["segment_id"])),
        "added_record_root_sha256": added_root,
        "added_record_count": total_added,
        "counts": global_result["counts"],
        "roots": {
            "logical_record_root_sha256": global_result["logical_record_root_sha256"],
            "global_edge_root_sha256": global_result["global_edge_root_sha256"],
            "layout_root_sha256": layout_root,
            "index_logical_root_sha256": global_result["index_logical_root_sha256"],
        },
    }
    gen_id = "gen:v1:" + sha256_bytes(canonical_json_bytes(manifest_body))
    manifest = dict(manifest_body)
    manifest["generation_id"] = gen_id
    manifest_bytes = canonical_line(manifest)
    manifest_tmp = scratch / "generation-manifest.json"
    _write_new(manifest_tmp, manifest_bytes)
    _fault_hit(fault, "after_generation_manifest_fsync")
    manifest_final = store / "generations" / (gen_id[7:] + ".json")
    manifest_final.parent.mkdir(parents=True, exist_ok=True)
    # Publish immutable generation manifest.
    if manifest_final.exists():
        if manifest_final.is_symlink() or manifest_final.read_bytes() != manifest_bytes:
            _fail("existing-generation-manifest-conflict")
        manifest_tmp.unlink()
    else:
        _fault_hit(fault, "before_generation_manifest_rename")
        os.replace(manifest_tmp, manifest_final)
        _fsync_dir(manifest_final.parent)
    _fault_hit(fault, "after_generation_manifest_rename")
    # Replace derived index.
    _fault_hit(fault, "before_index_replace")
    os.replace(final_index_temp, store / "index.sqlite")
    _fsync_dir(store)
    _fault_hit(fault, "after_index_replace")
    # Write and atomically replace current pointer (publication point).
    current = {
        "schema": CURRENT_SCHEMA, "version": CURRENT_VERSION,
        "generation_id": gen_id,
        "manifest_sha256": sha256_bytes(manifest_bytes),
    }
    current_bytes = canonical_line(current)
    current_tmp = scratch / "current.json"
    _write_new(current_tmp, current_bytes)
    _fault_hit(fault, "before_current_pointer_replace")
    os.replace(current_tmp, store / "current.json")
    _fsync_dir(store)
    _fault_hit(fault, "after_current_pointer_replace")
    sampler.sample()
    # Cleanup scratch after fully published.
    shutil.rmtree(scratch, ignore_errors=True)
    try:
        if scratch_root.is_dir() and not any(scratch_root.iterdir()):
            scratch_root.rmdir()
    except OSError:
        pass
    return {
        "store": str(store),
        "generation_id": gen_id,
        "parent_generation_id": parent_id,
        "generation_number": generation_number,
        "partition_count": partition_count,
        "added_record_count": total_added,
        "added_record_root_sha256": added_root,
        "record_count": global_result["counts"]["record_count"],
        "counts": global_result["counts"],
        "roots": manifest["roots"],
        "segments": manifest["segments"],
        "segment_sets": segment_sets,
        "scratch_peak_bytes": sampler.peak,
        "input_bytes": input_bytes,
        "fault_points": sorted(FIXED_FAULT_POINTS),
    }


def build_store(store_root, input_paths, partition_count: int, protocol: dict,
                append: bool = False, fault=None):
    store = Path(store_root)
    if store.is_symlink():
        _fail("store-root-symlink")
    if store.exists():
        if not store.is_dir():
            _fail("store-root-not-directory")
    else:
        store.mkdir(parents=True)
    if isinstance(input_paths, (str, Path)):
        input_paths = [input_paths]
    input_paths = [Path(p) for p in input_paths]
    if not input_paths:
        _fail("no-input")
    for p in input_paths:
        if p.is_symlink() or not p.is_file():
            _fail("invalid-input-path")
    fault = fault or FaultInjector(None, None)
    with StoreLock(store, fault=fault) as lock:
        # Recovery under same lock (reuse lock acquisition but avoid nested lock).
        quarantined = []
        if lock.stale_bytes:
            q = _quarantine_destination(store, "lock/stale-lock-owner.json")
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_bytes(lock.stale_bytes)
            quarantined.append(str(q.relative_to(store)))
        # quarantine stale scratch/orphans without requiring nested lock
        current_loaded = _read_current(store, protocol)
        active_manifest = None
        if current_loaded:
            current, active_manifest = current_loaded
            _verify_manifest_structure(store, active_manifest, protocol)
            _store_segments_from_manifest(store, active_manifest, verify_hashes=True)
        active_manifest_chain = set()
        active_sets = set()
        if active_manifest:
            chain = [active_manifest]
            pid = active_manifest["parent_generation_id"]
            seen = {active_manifest["generation_id"]}
            while pid is not None:
                if pid in seen:
                    _fail("parent-generation-cycle")
                seen.add(pid)
                parent = _parent_manifest(store, chain[-1])
                if parent is None:
                    break
                chain.append(parent)
                pid = parent["parent_generation_id"]
            active_manifest_chain = {m["generation_id"] for m in chain}
            for m in chain:
                for entry in m["segments"]:
                    active_sets.add(entry["set_id"])
        staging_root = store / ".scratch"
        if staging_root.is_dir() and not staging_root.is_symlink():
            for item in sorted(staging_root.iterdir()):
                if item.is_symlink():
                    _fail("symlink-in-scratch")
                quarantined.append(_move_to_quarantine(store, item, "staging"))
        gen_dir = store / "generations"
        if gen_dir.is_dir() and not gen_dir.is_symlink():
            for item in sorted(gen_dir.iterdir()):
                gen_id = "gen:v1:" + item.stem if item.suffix == ".json" else None
                if item.suffix != ".json" or gen_id not in active_manifest_chain:
                    quarantined.append(_move_to_quarantine(store, item, "generations"))
        sets_dir = store / "segment-sets"
        if sets_dir.is_dir() and not sets_dir.is_symlink():
            for item in sorted(sets_dir.iterdir()):
                set_id = "set:v1:" + item.name
                if set_id not in active_sets:
                    quarantined.append(_move_to_quarantine(store, item, "segment-sets"))
        sampler = ScratchSampler(store / ".scratch")
        result = _build_generation_locked(
            store, input_paths, partition_count, protocol, append, fault, sampler)
        result["quarantined_paths"] = sorted(quarantined)
        return result


def rebuild_index(store_root, protocol: dict, fault=None):
    store = Path(store_root)
    fault = fault or FaultInjector(None, None)
    with StoreLock(store, fault=fault):
        current, manifest = _read_current(store, protocol)
        if current is None:
            _fail("no-published-generation")
        _verify_manifest_structure(store, manifest, protocol)
        segments = _store_segments_from_manifest(store, manifest, verify_hashes=True)
        scratch_root = store / ".scratch"
        scratch = scratch_root / "rebuild-index"
        if scratch.exists():
            _fail("scratch-attempt-already-exists")
        scratch.mkdir(parents=True, mode=0o700)
        sampler = ScratchSampler(scratch_root)
        final_temp = scratch / "index.sqlite"
        result = _global_verify_and_index(
            [path for path, _ in segments], protocol, scratch, sampler,
            protocol["partitioning"]["max_open_files"], fault=fault,
            final_index_path=final_temp)
        if (result["logical_record_root_sha256"] != manifest["roots"]["logical_record_root_sha256"]
                or result["global_edge_root_sha256"] != manifest["roots"]["global_edge_root_sha256"]
                or result["index_logical_root_sha256"] != manifest["roots"]["index_logical_root_sha256"]
                or result["counts"] != manifest["counts"]):
            _fail("rebuild-index-roots-mismatch")
        _fault_hit(fault, "before_index_replace")
        os.replace(final_temp, store / "index.sqlite")
        _fsync_dir(store)
        _fault_hit(fault, "after_index_replace")
        sampler.sample()
        shutil.rmtree(scratch, ignore_errors=True)
        try:
            if not any(scratch_root.iterdir()):
                scratch_root.rmdir()
        except OSError:
            pass
        return {
            "store": str(store), "generation_id": manifest["generation_id"],
            "index_logical_root_sha256": result["index_logical_root_sha256"],
            "counts": result["counts"], "scratch_peak_bytes": sampler.peak,
        }


def disclose_store(store_root, protocol: dict, scope_label: str,
                   public_output, audit_output, fault=None):
    store = Path(store_root)
    public_out = Path(public_output)
    audit_out = Path(audit_output)
    if public_out.exists() or public_out.is_symlink():
        _fail("public-output-exists")
    if audit_out.exists() or audit_out.is_symlink():
        _fail("audit-output-exists")
    try:
        public_resolved = public_out.resolve()
        audit_resolved = audit_out.resolve()
    except OSError as error:
        _fail("path-resolution-failed", str(error))
    if audit_resolved == public_resolved or public_resolved in audit_resolved.parents:
        _fail("audit-output-inside-public-output")
    scope_id = synthetic_scope_id(protocol["seed"], scope_label)
    current, manifest = _read_current(store, protocol)
    if current is None:
        _fail("no-published-generation")
    _verify_manifest_structure(store, manifest, protocol)
    segments = _store_segments_from_manifest(store, manifest, verify_hashes=True)
    scratch_root = store / ".scratch"
    scratch = scratch_root / ("disclosure-" + sha256_bytes(scope_id.encode())[:16])
    if scratch.exists():
        _fail("disclosure-scratch-exists")
    scratch.mkdir(parents=True, mode=0o700)
    sampler = ScratchSampler(scratch_root)
    map_db = scratch / "mapping.sqlite"
    conn = _sqlite_connect(map_db)
    conn.execute("""
        CREATE TABLE map(
            private_record_id TEXT PRIMARY KEY,
            public_record_id TEXT,
            public_ordinal INTEGER,
            disclosed INTEGER NOT NULL,
            record_type TEXT NOT NULL,
            reason TEXT NOT NULL
        ) WITHOUT ROWID
    """)
    conn.execute("BEGIN")
    public_stage = scratch / "public-stage"
    public_stage.mkdir(mode=0o700)
    registry_path = public_stage / "public-id-registry.jsonl"
    registry_hasher = hashlib.sha256()
    registry_count = 0
    ordinal = 0
    sorter = _merge_sorted_files([path for path, _ in segments], scratch, sampler,
                                 protocol, protocol["partitioning"]["max_open_files"])
    inserts = []
    with registry_path.open("wb") as reg_stream:
        for record, raw in sorter:
            record_type = record["record_type"]
            if record_type in PUBLIC_RECORD_TYPES:
                pub_id = derive_public_record_id(scope_id, ordinal)
                line = canonical_line({"ordinal": ordinal, "public_record_id": pub_id})
                reg_stream.write(line)
                registry_hasher.update(line)
                registry_count += 1
                inserts.append((record["record_id"], pub_id, ordinal, 1, record_type, "public-record"))
                ordinal += 1
            else:
                inserts.append((record["record_id"], None, None, 0, record_type, "withheld-record-type"))
            if len(inserts) >= 2000:
                conn.executemany(
                    "INSERT INTO map(private_record_id, public_record_id, public_ordinal, disclosed, record_type, reason) VALUES (?, ?, ?, ?, ?, ?)",
                    inserts)
                inserts = []
        if inserts:
            conn.executemany(
                "INSERT INTO map(private_record_id, public_record_id, public_ordinal, disclosed, record_type, reason) VALUES (?, ?, ?, ?, ?, ?)",
                inserts)
        conn.execute("COMMIT")
    reg_stream.close()
    sampler.sample()
    public_count = ordinal
    # Pass 2: stream records again, build sanitized public records.
    public_records_path = public_stage / "records.jsonl"
    public_root_hasher = hashlib.sha256()
    allowed_reasons = set(protocol["disclosure_policy"]["allowed_reason_codes"])
    policy = {
        "id": DISCLOSURE_POLICY_ID, "version": DISCLOSURE_POLICY_VERSION,
        "profile": DISCLOSURE_POLICY_PROFILE,
    }
    # Pre-cache mapping lookup? SQLite bounded cache.
    sorter2 = _merge_sorted_files([path for path, _ in segments], scratch, sampler,
                                  protocol, protocol["partitioning"]["max_open_files"])
    with public_records_path.open("wb") as out_stream:
        for record, raw in sorter2:
            record_type = record["record_type"]
            content = record["content"]
            row = conn.execute(
                "SELECT public_record_id, public_ordinal, disclosed FROM map WHERE private_record_id = ?",
                (record["record_id"],)).fetchone()
            if row is None:
                _fail("disclosure-mapping-missing")
            if row[2] == 0:
                continue
            pub_id = row[0]
            pub_ordinal = row[1]
            referenced_ids = set()
            referenced_ids.update(content["references"])
            referenced_ids.update(content["reversibility"]["supersedes"])
            referenced_ids.update(content["reversibility"]["retracts"])
            public_refs = []
            for target_id in sorted(referenced_ids):
                target_row = conn.execute(
                    "SELECT public_record_id, disclosed FROM map WHERE private_record_id = ?",
                    (target_id,)).fetchone()
                if target_row is None:
                    _fail("disclosure-reference-missing-mapping")
                if target_row[1] == 1:
                    public_refs.append(target_row[0])
            public_record = {
                "schema": PUBLIC_SCHEMA_ID,
                "schema_version": PUBLIC_SCHEMA_VERSION,
                "public_record_id": pub_id,
                "public_ordinal": pub_ordinal,
                "record_type": record_type,
                "status": content["status"],
                "evidence_tier": content["evidence_tier"],
                "reason_codes": sorted(set(content["reason_codes"]) & allowed_reasons),
                "public_record_refs": sorted(set(public_refs)),
                "privacy": {"classification": "public"},
                "provenance": PUBLIC_PROVENANCE,
                "disclosure_policy": policy,
            }
            line = canonical_line(public_record)
            out_stream.write(line)
            public_root_hasher.update(line)
    public_record_root = public_root_hasher.hexdigest()
    # Build receipt and manifest
    receipt = {
        "schema": DISCLOSURE_RECEIPT_SCHEMA,
        "version": DISCLOSURE_RECEIPT_VERSION,
        "scope_id": scope_id,
        "disclosure_policy": policy,
        "public_record_count": public_count,
        "public_record_root_sha256": public_record_root,
        "public_id_registry_count": registry_count,
        "public_id_registry_sha256": registry_hasher.hexdigest(),
        "statement": "sanitised synthetic public disclosure records; no private identifiers copied",
    }
    receipt_bytes = canonical_line(receipt)
    _write_new(public_stage / "disclosure-receipt.json", receipt_bytes)
    manifest_pub = {
        "schema": DISCLOSURE_BUNDLE_SCHEMA,
        "version": DISCLOSURE_BUNDLE_VERSION,
        "record_schema": PUBLIC_SCHEMA_ID,
        "record_schema_version": PUBLIC_SCHEMA_VERSION,
        "scope_id": scope_id,
        "disclosure_policy": policy,
        "public_record_count": public_count,
        "public_record_root_sha256": public_record_root,
        "public_id_registry_count": registry_count,
        "public_id_registry_sha256": registry_hasher.hexdigest(),
        "disclosure_receipt_sha256": sha256_bytes(receipt_bytes),
    }
    manifest_bytes = canonical_line(manifest_pub)
    _write_new(public_stage / "manifest.json", manifest_bytes)
    # Private audit (outside public output)
    audit_stage = scratch / "audit-stage"
    audit_stage.mkdir(mode=0o700)
    mapping_path = audit_stage / "mapping.jsonl"
    mapping_hasher = hashlib.sha256()
    mapping_count = 0
    with mapping_path.open("wb") as out_audit:
        for private_id, public_id, public_ordinal, disclosed, record_type, reason in conn.execute(
                "SELECT private_record_id, public_record_id, public_ordinal, disclosed, record_type, reason FROM map ORDER BY private_record_id"):
            line = canonical_line({
                "private_record_id": private_id,
                "public_record_id": public_id,
                "public_ordinal": public_ordinal,
                "disclosed": bool(disclosed),
                "record_type": record_type,
                "reason": reason,
            })
            out_audit.write(line)
            mapping_hasher.update(line)
            mapping_count += 1
    conn.close()
    audit_manifest = {
        "schema": PRIVATE_AUDIT_SCHEMA,
        "version": PRIVATE_AUDIT_VERSION,
        "source_generation_id": manifest["generation_id"],
        "source_logical_record_root_sha256": manifest["roots"]["logical_record_root_sha256"],
        "scope_id": scope_id,
        "public_record_count": public_count,
        "public_record_root_sha256": public_record_root,
        "mapping_count": mapping_count,
        "mapping_root_sha256": mapping_hasher.hexdigest(),
    }
    _write_new(audit_stage / "manifest.json", canonical_line(audit_manifest))
    sampler.sample()
    # Publish public and audit directories atomically (new paths only).
    public_out.parent.mkdir(parents=True, exist_ok=True)
    audit_out.parent.mkdir(parents=True, exist_ok=True)
    os.replace(public_stage, public_out)
    os.replace(audit_stage, audit_out)
    _fsync_dir(public_out.parent)
    _fsync_dir(audit_out.parent)
    # Cleanup scratch (keep public/audit final).
    shutil.rmtree(scratch, ignore_errors=True)
    try:
        if scratch_root.is_dir() and not any(scratch_root.iterdir()):
            scratch_root.rmdir()
    except OSError:
        pass
    return {
        "public_output": str(public_out),
        "audit_output": str(audit_out),
        "scope_id": scope_id,
        "public_record_count": public_count,
        "public_record_root_sha256": public_record_root,
        "public_id_registry_count": registry_count,
        "public_id_registry_sha256": registry_hasher.hexdigest(),
        "disclosure_receipt_sha256": sha256_bytes(receipt_bytes),
        "mapping_count": mapping_count,
        "mapping_root_sha256": mapping_hasher.hexdigest(),
        "scratch_peak_bytes": sampler.peak,
    }


def local_only_validate_store(store_root, protocol: dict) -> dict:
    """Deliberately partition-local-only validator used as a negative control.

    It verifies per-segment canonical bytes, hashes, counts, partition assignment
    and manifest segment structure, but intentionally omits global duplicate-ID,
    cross-reference, cycle, active-source, contradictory-review and global-root
    verification. It can accept globally invalid fixtures; complete verifier must
    reject them.
    """
    store = Path(store_root)
    current, manifest = _read_current(store, protocol)
    if current is None:
        _fail("no-published-generation")
    _verify_manifest_structure(store, manifest, protocol)
    pcount = manifest["partition_count"]
    segment_count = 0
    record_count = 0
    for entry in manifest["segments"]:
        path = store / entry["path"]
        if path.is_symlink() or not path.is_file():
            _fail("missing-segment")
        raw = path.read_bytes()
        if sha256_bytes(raw) != entry["sha256"] or len(raw) != entry["bytes"]:
            _fail("segment-hash-mismatch")
        count = 0
        previous = None
        for line in raw.splitlines(keepends=True):
            record, _ = parse_record_line(line, protocol)
            if previous is not None and record["record_id"] <= previous:
                _fail("segment-order-invalid")
            previous = record["record_id"]
            if physical_partition(record["content"]["partition_key"], pcount) != entry["partition"]:
                _fail("partition-assignment-mismatch")
            count += 1
        if count != entry["record_count"]:
            _fail("segment-record-count-mismatch")
        segment_count += 1
        record_count += count
    if record_count != manifest["counts"]["record_count"]:
        _fail("manifest-count-mismatch")
    return {"result": "PASS", "scope": "partition-local-only", "segments": segment_count,
            "records": record_count, "limitation": "global checks deliberately omitted"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build")
    build.add_argument("--protocol", required=True)
    build.add_argument("--store", required=True)
    build.add_argument("--input", action="append", required=True)
    build.add_argument("--partitions", type=int, required=True)
    build.add_argument("--append", action="store_true")
    disclose = sub.add_parser("disclose")
    disclose.add_argument("--protocol", required=True)
    disclose.add_argument("--store", required=True)
    disclose.add_argument("--scope-label", required=True)
    disclose.add_argument("--public-output", required=True)
    disclose.add_argument("--audit-output", required=True)
    rebuild = sub.add_parser("rebuild-index")
    rebuild.add_argument("--protocol", required=True)
    rebuild.add_argument("--store", required=True)
    recover = sub.add_parser("recover")
    recover.add_argument("--protocol", required=True)
    recover.add_argument("--store", required=True)
    local = sub.add_parser("local-only-check")
    local.add_argument("--protocol", required=True)
    local.add_argument("--store", required=True)
    args = parser.parse_args(argv)
    guard = install_from_env("w5-store")
    try:
        protocol_raw = Path(args.protocol).read_bytes()
        try:
            protocol = strict_json_loads(protocol_raw)
        except W5FixtureError as error:
            raise W5StoreError(str(error)) from error
        fault = FaultInjector.from_env()
        if args.command == "build":
            result = build_store(args.store, args.input, args.partitions,
                                 protocol, append=args.append, fault=fault)
        elif args.command == "disclose":
            result = disclose_store(args.store, protocol, args.scope_label,
                                    args.public_output, args.audit_output, fault=fault)
        elif args.command == "rebuild-index":
            result = rebuild_index(args.store, protocol, fault=fault)
        elif args.command == "recover":
            result = recover_store(args.store, protocol, fault=fault)
        else:
            result = local_only_validate_store(args.store, protocol)
        result["network_attempts"] = guard.attempts
        print(canonical_line(result).decode("utf-8"), end="")
        return 0
    except (OSError, W5StoreError, W5FixtureError, sqlite3.Error, KeyError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
