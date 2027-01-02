"""Bounded read-only adapter from the international pilot manifest to W3 records.

The adapter streams the manifest JSON, uses a disk-backed temporary SQLite
lookup for occurrence identities, externally sorts the generated records and
writes a separate sidecar bundle. It never writes inside the source workspace.
This is research-only code and is not called by the pilot or production serving.
"""

from __future__ import annotations

import argparse
import codecs
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys

from geocities_rebuild.w3_evidence import (
    ExternalBundleWriter,
    SCHEMA_VERSION,
    EvidenceError,
    canonical_json_bytes,
    make_record,
    make_rule,
    occurrence_id,
    reference_id,
    sha256_hex,
)

ADAPTER_PRODUCER = {"id": "geocities-w3-bounded-adapter", "version": "1.0"}
ADAPTER_RULE = make_rule(
    "geocities.manifest-projection-rule", "1.0",
    {"source_format": "international_pilot_manifest_v1", "mode": "read-only-sidecar"},
)
ALLOWED_TOP_LEVEL = {
    "payload_layout", "archives", "regular_payload_bytes", "stored_payload_bytes",
    "records", "missing", "source_affine", "resolution_counts", "archive_sha256",
    "archive_bytes", "gzip_stream_bytes", "bzip2_stream_bytes", "reused_base_objects",
    "reused_base_bytes", "new_objects", "new_object_bytes", "base_reference_resolution_counts",
}
HEX64 = set("0123456789abcdef")


def _is_hex64(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and set(value) <= HEX64


def _reject_constant(value):
    raise ValueError(f"Unsupported JSON constant: {value}")


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise EvidenceError("manifest-duplicate-json-key")
        result[key] = value
    return result


class ManifestStream:
    """Incremental JSON reader for a top-level pilot manifest object."""

    def __init__(self, path, chunk_size: int = 1 << 20,
                 max_item_chars: int = 16 * 1024 * 1024):
        if type(max_item_chars) is not int or max_item_chars < 1:
            raise EvidenceError("max-item-chars-invalid")
        self.max_item_chars = max_item_chars
        self.path = Path(path)
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        self._fd = os.open(self.path, flags)
        self._stream = os.fdopen(self._fd, "rb", buffering=0)
        self._decoder = codecs.getincrementaldecoder("utf-8")("strict")
        self._json = json.JSONDecoder(parse_constant=_reject_constant,
                                      object_pairs_hook=_reject_duplicate_keys)
        self.chunk_size = chunk_size
        self.buf = ""
        self.pos = 0
        self.eof = False

    def close(self):
        try:
            self._stream.close()
        except OSError:
            pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def _compact(self, force: bool = False):
        if self.pos and (force or (self.pos > self.chunk_size and self.pos > len(self.buf) // 2)):
            self.buf = self.buf[self.pos:]
            self.pos = 0

    def _fill(self) -> bool:
        if self.eof:
            return False
        raw = self._stream.read(self.chunk_size)
        if not raw:
            self.eof = True
            tail = self._decoder.decode(b"", final=True)
            if tail:
                self.buf += tail
            return False
        text = self._decoder.decode(raw)
        self._compact()
        self.buf += text
        return True

    def _ensure_char(self) -> str:
        while self.pos >= len(self.buf):
            if not self._fill():
                raise EvidenceError("unexpected-end-of-manifest")
        return self.buf[self.pos]

    def expect(self, char: str):
        if self._ensure_char() != char:
            raise EvidenceError(f"manifest-expected-{char}")
        self.pos += 1

    def skip_ws(self):
        while True:
            if self.pos >= len(self.buf) and not self._fill():
                return
            if self.pos >= len(self.buf):
                return
            if self.buf[self.pos] in " \t\r\n":
                self.pos += 1
                continue
            return

    def decode_value(self):
        while True:
            self.skip_ws()
            if self.pos >= len(self.buf) and not self._fill():
                raise EvidenceError("manifest-truncated")
            try:
                value, end = self._json.raw_decode(self.buf, self.pos)
            except RecursionError as error:
                raise EvidenceError("manifest-nesting-limit") from error
            except json.JSONDecodeError as error:
                if len(self.buf) - self.pos > self.max_item_chars:
                    raise EvidenceError("manifest-record-too-large") from error
                if not self._fill():
                    raise EvidenceError("manifest-truncated") from error
                continue
            if end - self.pos > self.max_item_chars:
                raise EvidenceError("manifest-record-too-large")
            if end == len(self.buf) and not self.eof:
                # Re-check after refill so a number split on a chunk boundary
                # cannot be decoded as a shorter prefix.
                if not self._fill():
                    self.pos = end
                    self._compact()
                    return value
                continue
            self.pos = end
            self._compact()
            return value

    def array_values(self):
        self.skip_ws()
        self.expect("[")
        self.skip_ws()
        if self._ensure_char() == "]":
            self.pos += 1
            return
        while True:
            yield self.decode_value()
            self.skip_ws()
            ch = self._ensure_char()
            if ch == ",":
                self.pos += 1
                continue
            if ch == "]":
                self.pos += 1
                return
            raise EvidenceError("manifest-invalid-array")

    def finish(self):
        self.skip_ws()
        if self.pos < len(self.buf):
            raise EvidenceError("manifest-trailing-content")
        if self._fill() or self.pos < len(self.buf):
            raise EvidenceError("manifest-trailing-content")


class _ManifestObject:
    def __init__(self, stream: ManifestStream):
        self.stream = stream

    def fields(self):
        stream = self.stream
        stream.skip_ws()
        stream.expect("{")
        stream.skip_ws()
        if stream._ensure_char() == "}":
            stream.pos += 1
            return
        first = True
        while True:
            if not first:
                stream.skip_ws()
                stream.expect(",")
                stream.skip_ws()
            key = stream.decode_value()
            if not isinstance(key, str):
                raise EvidenceError("manifest-key-not-string")
            stream.skip_ws()
            stream.expect(":")
            yield key
            first = False
            stream.skip_ws()
            ch = stream._ensure_char()
            if ch == "}":
                stream.pos += 1
                return
            if ch != ",":
                raise EvidenceError("manifest-invalid-object")


def _temporal_for_mtime(mtime) -> dict | None:
    if type(mtime) is not int:
        return None
    try:
        text = datetime.fromtimestamp(mtime, timezone.utc).isoformat().replace("+00:00", "Z")
    except (OverflowError, OSError, ValueError):
        return None
    return {
        "kind": "archive-member-mtime",
        "start": text,
        "end": text,
        "precision": "instant",
        "timezone_known": True,
        "capture_time_claim": False,
    }


def _provenance(source: dict) -> dict:
    return {
        "producer": dict(ADAPTER_PRODUCER),
        "rule": dict(ADAPTER_RULE),
        "source": source,
    }


def _original_reference(text: str) -> dict:
    return {
        "encoding": "hex",
        "bytes_hex": text.encode("utf-8").hex(),
        "raw_bytes_available": False,
        "source_encoding": "utf-8",
    }


def _observation_record(row: dict, manifest_sha: str) -> tuple[dict, str, str]:
    if type(row.get("id")) is not int or row["id"] < 0:
        raise EvidenceError("manifest-invalid-record-id")
    if not _is_hex64(row.get("archive_sha256")) or type(row.get("member_ordinal")) is not int:
        raise EvidenceError("manifest-invalid-source-identity")
    occurrence = occurrence_id(row["archive_sha256"], row["member_ordinal"])
    content = {
        "observation_kind": "occurrence",
        "defines": [{"type": "occurrence", "id": occurrence}],
        "subject_refs": [{"type": "occurrence", "id": occurrence}],
        "status": "observed",
        "evidence_tier": "layer-1-original-recorded-identity",
        "reason_codes": ["manifest-recorded"],
        "provenance": _provenance({
            "kind": "international_pilot_manifest_v1",
            "source_archive_sha256": row["archive_sha256"],
            "member_ordinal": row["member_ordinal"],
            "manifest_record_id": row["id"],
            "input_sha256": manifest_sha,
        }),
        "privacy": {"classification": "private"},
        "reversibility": {"supersedes": [], "retracts": []},
    }
    if isinstance(row.get("url"), str):
        content["original_reference"] = _original_reference(row["url"])
        content["resolution"] = {"basis": "manifest-recorded", "resolved": row["url"]}
    if isinstance(row.get("sha256"), str):
        if not _is_hex64(row["sha256"]):
            raise EvidenceError("manifest-invalid-payload-digest")
        size = row.get("size")
        if type(size) is not int or size < 0:
            raise EvidenceError("manifest-invalid-payload-size")
        content["payload_identity"] = {"sha256": row["sha256"], "byte_length": size}
    temporal = _temporal_for_mtime(row.get("mtime"))
    if temporal is not None:
        content["temporal"] = temporal
    record = make_record("ObservationRecord", content, SCHEMA_VERSION)
    return record, occurrence, record["record_id"]


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def _missing_record(item: dict, manifest_sha: str, occurrences: sqlite3.Connection) -> dict:
    if type(item.get("id")) is not int or type(item.get("source_id")) is not int:
        raise EvidenceError("manifest-invalid-missing-reference")
    source = occurrences.execute(
        "SELECT occurrence_id, record_id, archive_sha256 FROM occurrences WHERE manifest_id=?",
        (item["source_id"],),
    ).fetchone()
    if source is None:
        raise EvidenceError("manifest-missing-source-occurrence")
    source_occ, source_record_id, source_archive = source
    if not _is_hex64(item.get("source_archive_sha256")) or item["source_archive_sha256"] != source_archive:
        raise EvidenceError("manifest-missing-source-archive-mismatch")
    if not isinstance(item.get("target"), str) or not isinstance(item.get("role"), str):
        raise EvidenceError("manifest-invalid-missing-target")
    reason = item.get("reason")
    if reason not in ("not-captured", "conflicting-candidates", "unsupported-url", "malformed-url"):
        raise EvidenceError("manifest-invalid-missing-reason")
    original_text = item.get("ref", item["target"])
    if not isinstance(original_text, str):
        raise EvidenceError("manifest-invalid-missing-original-reference")
    ref_hex = original_text.encode("utf-8").hex()
    ref_id = reference_id(source_occ, item["role"], ref_hex, f"manifest-missing-{item['id']}")
    if reason == "not-captured":
        status, codes = "unresolved", ["not-captured", "no-live-fallback"]
    elif reason == "conflicting-candidates":
        status, codes = "conflicting", ["conflicting-candidates", "conflict-preserved"]
    elif reason == "unsupported-url":
        status, codes = "refused", ["unsupported-url", "unsupported-scheme-no-fetch"]
    else:
        status, codes = "refused", ["malformed-url", "malformed-reference-refused"]
    content = {
        "relationship": "reference-unresolved",
        "defines": [{"type": "reference", "id": ref_id}],
        "subject_refs": [{"type": "occurrence", "id": source_occ}],
        "object_refs": [{"type": "reference", "id": ref_id}],
        "basis_record_ids": [source_record_id],
        "original_reference": _original_reference(original_text),
        "resolution": {
            "basis": "unresolved",
            **({"resolved": item["target"]} if reason in ("not-captured", "conflicting-candidates") else {}),
        },
        "status": status,
        "evidence_tier": "layer-6-ambiguous-or-unresolved",
        "reason_codes": codes,
        "provenance": _provenance({
            "kind": "international_pilot_manifest_v1",
            "source_archive_sha256": source_archive,
            "manifest_record_id": item["source_id"],
            "manifest_reference_id": item["id"],
            "input_sha256": manifest_sha,
        }),
        "privacy": {"classification": "private"},
        "reversibility": {"supersedes": [], "retracts": []},
    }
    return make_record("RelationshipRecord", content, SCHEMA_VERSION)


def _source_affine_record(item: dict, manifest_sha: str, occurrences: sqlite3.Connection,
                          sequence_index: int) -> dict:
    source_id, target_id = item.get("source_id"), item.get("target_id")
    if type(source_id) is not int or type(target_id) is not int:
        raise EvidenceError("manifest-invalid-source-affine")
    source = occurrences.execute(
        "SELECT occurrence_id, record_id, archive_sha256 FROM occurrences WHERE manifest_id=?",
        (source_id,),
    ).fetchone()
    target = occurrences.execute(
        "SELECT occurrence_id, record_id, archive_sha256 FROM occurrences WHERE manifest_id=?",
        (target_id,),
    ).fetchone()
    if source is None or target is None:
        raise EvidenceError("manifest-source-affine-occurrence-missing")
    source_occ, source_record_id, source_archive = source
    target_occ, target_record_id, _ = target
    if not isinstance(item.get("target"), str) or not isinstance(item.get("role"), str):
        raise EvidenceError("manifest-invalid-source-affine-fields")
    method = item.get("method")
    if not isinstance(method, str) or not method:
        raise EvidenceError("manifest-invalid-source-affine-method")
    original_text = item.get("ref", item["target"])
    if not isinstance(original_text, str):
        raise EvidenceError("manifest-invalid-source-affine-reference")
    ref_hex = original_text.encode("utf-8").hex()
    ref_id = reference_id(
        source_occ, item["role"], ref_hex,
        f"source-affine-{source_id}-{target_id}-{method}-{sequence_index}",
    )
    basis_ids = [source_record_id]
    if target_record_id != source_record_id:
        basis_ids.append(target_record_id)
    content = {
        "relationship": "source-affine-policy",
        "defines": [{"type": "reference", "id": ref_id}],
        "subject_refs": [{"type": "occurrence", "id": source_occ}],
        "object_refs": [{"type": "occurrence", "id": target_occ}],
        "alternatives": [{"type": "occurrence", "id": target_occ}],
        "basis_record_ids": basis_ids,
        "original_reference": _original_reference(original_text),
        "resolution": {"basis": "manifest-recorded", "resolved": item["target"]},
        "status": "inferred",
        "evidence_tier": "layer-5-probable-intended-resource",
        "reason_codes": ["source-affine-policy", method],
        "provenance": _provenance({
            "kind": "international_pilot_manifest_v1",
            "source_archive_sha256": source_archive,
            "manifest_record_id": source_id,
            "manifest_reference_id": sequence_index,
            "input_sha256": manifest_sha,
        }),
        "privacy": {"classification": "private"},
        "reversibility": {"supersedes": [], "retracts": []},
    }
    return make_record("RelationshipRecord", content, SCHEMA_VERSION)


def project_baseline(workspace, output_dir, *, chunk_records: int = 4000,
                     max_open_files: int = 64, max_manifest_bytes: int = 2 * 1024 ** 3,
                     max_item_chars: int = 16 * 1024 * 1024) -> dict:
    workspace = Path(workspace).resolve(strict=True)
    manifest_path = workspace / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise EvidenceError("Invalid or missing pilot manifest")
    output = Path(output_dir)
    if output.exists() or output.is_symlink():
        raise EvidenceError("Use a new sidecar output directory outside the workspace")
    if output.resolve().is_relative_to(workspace) or output.parent.resolve().is_relative_to(workspace):
        raise EvidenceError("Sidecar output must not be inside the read-only workspace")
    manifest_bytes = manifest_path.stat().st_size
    if manifest_bytes > max_manifest_bytes:
        raise EvidenceError("Manifest exceeds configured byte limit")
    output.parent.mkdir(parents=True, exist_ok=True)
    import tempfile as _tempfile
    staging = Path(_tempfile.mkdtemp(prefix=f".{output.name}.tmp-", dir=output.parent))
    os.chmod(staging, 0o700)
    work_db = staging / ".adapter-work.sqlite"
    try:
        manifest_sha = _sha256_file(manifest_path)
        connection = sqlite3.connect(work_db)
        try:
            connection.execute("PRAGMA journal_mode=OFF")
            connection.execute("PRAGMA synchronous=OFF")
            connection.execute("PRAGMA temp_store=FILE")
            connection.execute("PRAGMA cache_size=-8192")
            connection.execute(
                "CREATE TABLE occurrences (manifest_id INTEGER PRIMARY KEY, "
                "occurrence_id TEXT NOT NULL, record_id TEXT NOT NULL, "
                "archive_sha256 TEXT NOT NULL)"
            )
            writer = ExternalBundleWriter(staging, chunk_records=chunk_records,
                                          max_open_files=max_open_files)
            counts = {"ObservationRecord": 0, "RelationshipRecord": 0}
            observation_kinds = {"occurrence": 0}
            scalar = {}
            archives = []
            seen = set()
            with ManifestStream(manifest_path, max_item_chars=max_item_chars) as stream:
                fields = _ManifestObject(stream)
                for key in fields.fields():
                    if key not in ALLOWED_TOP_LEVEL:
                        raise EvidenceError(f"manifest-unsupported-field:{key}")
                    if key in seen:
                        raise EvidenceError(f"manifest-duplicate-field:{key}")
                    seen.add(key)
                    if key == "archives":
                        for value in stream.array_values():
                            archives.append(value)
                    elif key == "records":
                        for item in stream.array_values():
                            if not isinstance(item, dict):
                                raise EvidenceError("manifest-invalid-record")
                            record, occurrence, record_id = _observation_record(item, manifest_sha)
                            connection.execute(
                                "INSERT INTO occurrences(manifest_id, occurrence_id, record_id, archive_sha256) "
                                "VALUES(?,?,?,?)",
                                (item["id"], occurrence, record_id, item["archive_sha256"]),
                            )
                            writer.add(record)
                            counts["ObservationRecord"] += 1
                            observation_kinds["occurrence"] += 1
                    elif key == "missing":
                        for item in stream.array_values():
                            if not isinstance(item, dict):
                                raise EvidenceError("manifest-invalid-missing-reference")
                            record = _missing_record(item, manifest_sha, connection)
                            writer.add(record)
                            counts["RelationshipRecord"] += 1
                    elif key == "source_affine":
                        for sequence_index, item in enumerate(stream.array_values(), 1):
                            if not isinstance(item, dict):
                                raise EvidenceError("manifest-invalid-source-affine")
                            record = _source_affine_record(
                                item, manifest_sha, connection, sequence_index)
                            writer.add(record)
                            counts["RelationshipRecord"] += 1
                    else:
                        value = stream.decode_value()
                        if key == "payload_layout":
                            if value != "sha256-v1":
                                raise EvidenceError("manifest-unsupported-payload-layout")
                        scalar[key] = value
                stream.finish()
            connection.commit()
        finally:
            connection.close()
        result = writer.finish()
        records_bytes = (staging / "records.jsonl").stat().st_size
        report = {
            "result": "PASS",
            "input_manifest_sha256": manifest_sha,
            "input_manifest_bytes": manifest_bytes,
            "record_count": result["record_count"],
            "record_types": counts,
            "observation_kinds": observation_kinds,
            "records_jsonl_bytes": records_bytes,
            "record_root_sha256": result["record_root_sha256"],
            "archives_seen": len(archives),
            "merge_passes": result.get("merge_passes", 0),
            "disclosure_policy": "none (private sidecar output; no public disclosure)",
        }
        (staging / "adapter-report.json").write_bytes(canonical_json_bytes(report) + b"\n")
        try:
            work_db.unlink()
        except FileNotFoundError:
            pass
        if output.exists() or output.is_symlink():
            raise EvidenceError("Sidecar output appeared during projection")
        staging.rename(output)
        return report
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    finally:
        try:
            work_db.unlink()
        except FileNotFoundError:
            pass


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    project = sub.add_parser("project-baseline", help="Read-only private evidence sidecar of a pilot workspace")
    project.add_argument("--workspace", required=True)
    project.add_argument("--output", required=True)
    project.add_argument("--chunk-records", type=int, default=4000)
    project.add_argument("--max-open-files", type=int, default=64)
    project.add_argument("--max-manifest-bytes", type=int, default=2 * 1024 ** 3)
    project.add_argument("--max-item-chars", type=int, default=16 * 1024 * 1024)
    args = parser.parse_args(argv)
    try:
        result = project_baseline(
            args.workspace, args.output, chunk_records=args.chunk_records,
            max_open_files=args.max_open_files, max_manifest_bytes=args.max_manifest_bytes,
            max_item_chars=args.max_item_chars)
    except (EvidenceError, OSError, ValueError, sqlite3.Error) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
