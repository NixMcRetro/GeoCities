"""Synthetic-only per-volume durable checkpoint pilot.

Workspace must be private, trusted, on a separate non-source path. Reuse
requires an independently stable immutable snapshot supplied by the caller.
"""
import fcntl
import hashlib
import json
import os
import re
import stat
import uuid

from .source_inventory import directory, volume_identity, raw_key, FILE_FLAGS
from .source_manifest import parse_manifest, verify_claim, _id

MAX_RECORD = 65536
MATCHES = {"sha256_match", "legacy_md5_match"}


def _read(fd, name):
    try:
        f = os.open(name, FILE_FLAGS, dir_fd=fd)
    except FileNotFoundError:
        return None
    with os.fdopen(f, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Unsafe checkpoint record")
        raw = stream.read(MAX_RECORD+1)
        if len(raw) > MAX_RECORD:
            raise ValueError("Checkpoint record exceeds budget")
        try:
            return json.loads(raw)
        except (ValueError, RecursionError) as exc:
            raise ValueError("Invalid checkpoint record") from exc


def _publish(fd, name, record):
    data = json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
    if len(data) > MAX_RECORD:
        raise ValueError("Checkpoint record exceeds budget")
    temp = ".pending-"+uuid.uuid4().hex
    out = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                  0o600, dir_fd=fd)
    try:
        with os.fdopen(out, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        # Serialize cooperating writers; publish a single-link record by rename.
        # A crash after rename cannot leave a second link to the final record.
        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            existing = _read(fd, name)
            if existing is None:
                os.rename(temp, name, src_dir_fd=fd, dst_dir_fd=fd)
            elif existing != record:
                raise ValueError("Conflicting checkpoint record")
            os.fsync(fd)
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        try:
            os.unlink(temp, dir_fd=fd)
        except FileNotFoundError:
            pass
        os.fsync(fd)


def _validate(record, key, volume):
    if type(record) is not dict or record.get("key") != key:
        raise ValueError("Invalid checkpoint identity")
    result = record.get("result")
    if type(result) is not dict or result.get("status") not in MATCHES:
        raise ValueError("Invalid checkpoint result")
    sha = result.get("sha256")
    if not isinstance(sha, str) or not re.fullmatch("[0-9a-f]{64}", sha):
        raise ValueError("Invalid observed hash")
    expected = "sha256_match" if volume["sha256"] else "legacy_md5_match"
    if (result.get("status") != expected or
        not (volume["sha256"] or volume["md5"]) or
        result.get("size") != volume["size"] or
        (volume["sha256"] and sha != volume["sha256"]) or
        (volume["md5"] and result.get("md5") != volume["md5"]) or
        result.get("source_identity") != key["source_identity"] or
        result.get("manifest_sha256") != key["manifest_sha256"] or
        result.get("path_b64") != key["path_b64"] or
        result.get("provenance_verified") is not False):
        raise ValueError("Checkpoint disagrees with current claim")
    return result


def verify_checkpointed(data, source, workspace, path, *, snapshot_id,
                        reuse=False, byte_limit=64*1024*1024):
    """Verify one volume; record only matching expected checksums.

    Fresh hashing is default. reuse=True is only for a caller-validated
    immutable snapshot. A reuse is labelled as cached, never a fresh hash.
    Interrupted hashes restart at the beginning of that volume.
    """
    _id(snapshot_id)
    if type(reuse) is not bool or type(byte_limit) is not int or byte_limit < 0:
        raise ValueError("Invalid verification options")
    parsed = parse_manifest(data)
    path_b64 = raw_key(path)
    volume = next((v for a in parsed["claims"]["archives"]
                   for v in a["volumes"] if v["path_b64"] == path_b64), None)
    if volume is None:
        raise ValueError("Path not claimed by manifest")
    src, work = map(os.path.abspath, (os.fsdecode(source), os.fsdecode(workspace)))
    if os.path.commonpath((src, work)) in (src, work):
        raise ValueError("Source and workspace must be disjoint")
    with directory(work) as fd:
        # Require a private workspace and never follow symlinked ancestors.
        info = os.fstat(fd)
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
            raise ValueError("Checkpoint workspace must be private")
        try:
            identity = volume_identity(src, path)
        except (OSError, ValueError):
            result = verify_claim(data, src, path, byte_limit=byte_limit)
            return dict(result, checkpoint="not_saved", fresh_hash="sha256" in result)
        key = {"version": 1, "manifest_sha256": parsed["manifest_sha256"],
               "snapshot_id": snapshot_id, "path_b64": path_b64,
               "source_identity": identity}
        name = hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()+".json"
        if reuse:
            record = _read(fd, name)
            if record is not None:
                result = _validate(record, key, volume)
                if volume_identity(src, path) != identity:
                    raise ValueError("Source changed during checkpoint lookup")
                return dict(result, checkpoint="reused", fresh_hash=False)
        result = verify_claim(data, src, path, byte_limit=byte_limit)
        if result["status"] in MATCHES:
            if result["source_identity"] != identity or volume_identity(src, path) != identity:
                raise ValueError("Source changed during verification")
            record = {"key": key, "result": result}
            _validate(record, key, volume)
            _publish(fd, name, record)
            return dict(result, checkpoint="saved", fresh_hash=True)
        return dict(result, checkpoint="not_saved", fresh_hash="sha256" in result)
