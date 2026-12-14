"""Bounded expected-volume claim format; never downloads or extracts anything."""
import base64
import binascii
import hashlib
import json
import re

from .source_inventory import MAX_ENTRIES, classify, components, raw_key, verify_volume

MAX_MANIFEST_BYTES = 16 * 1024 * 1024
MAX_PATH_BYTES = 4096
MAX_SIZE = (1 << 63) - 1
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
EVIDENCE_KINDS = {"publisher-metadata", "historical-note", "local-observation", "synthetic"}
SINGLE = {"7z", "zip", "tar", "tar-xz", "tar-bz2", "tar-gz"}
MULTI = {"7z-volume": 1, "tar-segment": 0}


def _fields(obj, keys):
    if not isinstance(obj, dict) or set(obj) != set(keys.split()):
        raise ValueError("Unexpected or missing manifest fields")


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _id(value):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ValueError("Invalid identifier")
    return value


def _number(value, maximum=MAX_SIZE):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError("Invalid integer")
    return value


def _digest(value, length, optional=False):
    if value is None and optional:
        return
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{%d}" % length, value):
        raise ValueError("Invalid digest")


def _path(value):
    if not isinstance(value, str) or len(value) > 4 * ((MAX_PATH_BYTES + 2) // 3):
        raise ValueError("Invalid path encoding")
    try:
        path = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("Invalid path encoding") from exc
    if len(path) > MAX_PATH_BYTES or raw_key(path) != value:
        raise ValueError("Noncanonical or oversized path")
    components(path)
    return path


def _list(value):
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_ENTRIES:
        raise ValueError("Invalid list length")
    return value


def parse_manifest(data):
    """Validate exact version-1 claims; return pinned bytes identity and claims.

    SHA-256 of evidence bytes is a locator/fixity pin, not evidence authentication.
    Completeness is a claim, even when a publisher is named.
    """
    if not isinstance(data, bytes) or not 1 <= len(data) <= MAX_MANIFEST_BYTES:
        raise ValueError("Manifest byte budget exceeded or invalid input")
    try:
        obj = json.loads(data.decode("utf-8"), object_pairs_hook=_pairs)
    except (UnicodeError, RecursionError) as exc:
        raise ValueError("Malformed manifest") from exc
    _fields(obj, "version dataset_role collection_id evidence archives")
    if type(obj["version"]) is not int or obj["version"] != 1:
        raise ValueError("Unsupported manifest version")
    if obj["dataset_role"] not in ("original", "historical-comparison"):
        raise ValueError("Invalid dataset role")
    _id(obj["collection_id"])
    evidence = set()
    for item in _list(obj["evidence"]):
        _fields(item, "id kind sha256")
        ident = _id(item["id"])
        if (ident in evidence or not isinstance(item["kind"], str) or
                item["kind"] not in EVIDENCE_KINDS):
            raise ValueError("Duplicate or invalid evidence")
        _digest(item["sha256"], 64)
        evidence.add(ident)
    archives, paths, multipart_stems = set(), set(), set()
    for archive in _list(obj["archives"]):
        _fields(archive, "id format evidence_id expected_count volumes")
        ident = _id(archive["id"])
        if ident in archives or _id(archive["evidence_id"]) not in evidence:
            raise ValueError("Duplicate archive or unknown evidence")
        archives.add(ident)
        fmt = archive["format"]
        if not isinstance(fmt, str) or fmt not in SINGLE | MULTI.keys():
            raise ValueError("Unsupported format claim")
        count = _number(archive["expected_count"], MAX_ENTRIES)
        volumes = _list(archive["volumes"])
        if count != len(volumes):
            raise ValueError("Expected volume count differs from supplied claims")
        if fmt in SINGLE and count != 1:
            raise ValueError("Single-file archive must have one volume")
        numbers, stems = set(), set()
        for volume in volumes:
            _fields(volume, "path_b64 ordinal size sha256 md5 evidence_id")
            path = _path(volume["path_b64"])
            if path in paths or len(paths) >= MAX_ENTRIES:
                raise ValueError("Duplicate path or total volume cap exceeded")
            paths.add(path)
            if _id(volume["evidence_id"]) not in evidence:
                raise ValueError("Unknown volume evidence")
            ordinal = _number(volume["ordinal"], MAX_ENTRIES)
            _number(volume["size"])
            _digest(volume["sha256"], 64, optional=True)
            _digest(volume["md5"], 32, optional=True)
            actual_fmt, stem, part = classify(path)
            if actual_fmt != fmt:
                raise ValueError("Path suffix conflicts with format claim")
            if fmt in MULTI:
                if ordinal != part or ordinal in numbers:
                    raise ValueError("Duplicate or inconsistent volume ordinal")
                numbers.add(ordinal)
                stems.add(stem)
            elif ordinal != 0:
                raise ValueError("Single-file archive ordinal must be zero")
        if fmt in MULTI:
            start = MULTI[fmt]
            if len(stems) != 1 or numbers != set(range(start, start + count)):
                raise ValueError("Multipart claim has missing parts or mixed stems")
            stem_key = (fmt, next(iter(stems)))
            if stem_key in multipart_stems:
                raise ValueError("Duplicate multipart archive stem")
            multipart_stems.add(stem_key)
    return {"manifest_sha256": hashlib.sha256(data).hexdigest(),
            "claims": obj, "provenance_verified": False}


def compare_observations(data, inventory):
    """Compare metadata only, for the caller's explicitly supplied scope."""
    parsed = parse_manifest(data)
    expected = {v["path_b64"]: v for a in parsed["claims"]["archives"]
                for v in a["volumes"]}
    observed = {}
    for row in inventory["entries"]:
        key = row["path_b64"]
        _path(key)
        if key in observed or len(observed) >= MAX_ENTRIES:
            raise ValueError("Duplicate observation or entry cap exceeded")
        observed[key] = row
    present, missing, wrong_type, wrong_size = [], [], [], []
    for key, volume in sorted(expected.items()):
        row = observed.get(key)
        if row is None:
            missing.append(key)
        elif row["type"] != "file":
            wrong_type.append(key)
        elif row["size"] != volume["size"]:
            wrong_size.append(key)
        else:
            present.append(key)
    extra = sorted(k for k, row in observed.items()
                   if k not in expected and row["type"] == "file")
    return {"manifest_sha256": parsed["manifest_sha256"], "present_size_match": present,
            "missing": missing, "wrong_type": wrong_type, "wrong_size": wrong_size,
            "extra_files": extra, "provenance_verified": False,
            "payload_fixity_verified": False, "scope": "supplied_collection_claim"}


def verify_claim(data, root, path, *, byte_limit=64 * 1024 * 1024):
    """Explicitly verify one claimed file, never authenticate the claim itself."""
    parsed = parse_manifest(data)
    components(path)
    for archive in parsed["claims"]["archives"]:
        for volume in archive["volumes"]:
            if volume["path_b64"] == raw_key(path):
                result = verify_volume(root, path, size=volume["size"],
                                       sha256=volume["sha256"], md5=volume["md5"],
                                       byte_limit=byte_limit)
                return dict(result, manifest_sha256=parsed["manifest_sha256"],
                            collection_id=parsed["claims"]["collection_id"],
                            dataset_role=parsed["claims"]["dataset_role"],
                            archive_id=archive["id"], provenance_verified=False)
    raise ValueError("Path not claimed by manifest")
