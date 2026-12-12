"""Strict, bounded synthetic USTAR inventory; no extraction or output writes."""
import hashlib
import re

from .source_inventory import components, raw_key
from .source_manifest import parse_manifest, _id

BLOCK = 512
CHUNK = 64 * 1024
MAX_STREAM = 64 * 1024 * 1024
MAX_MEMBERS = 10000


def _limit(value, maximum, minimum=0):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("Invalid stream limit")
    return value


def _octal(field):
    if not re.fullmatch(rb" *[0-7]+[\0 ]*", field):
        raise ValueError("Unsupported or malformed USTAR number")
    return int(field.strip(b" \0"), 8)


def _cstring(field):
    value, sep, tail = field.partition(b"\0")
    if sep and any(tail):
        raise ValueError("Nonzero data after USTAR string terminator")
    return value


class _Reader:
    def __init__(self, stream, size, legacy):
        self.stream = stream
        self.size = size
        self.offset = 0
        self.sha = hashlib.sha256()
        self.md5 = hashlib.md5(usedforsecurity=False) if legacy else None

    def exact(self, n):
        if not 0 <= n <= CHUNK or n > self.size-self.offset:
            raise ValueError("Truncated archive or declared size exceeded")
        parts = bytearray()
        while len(parts) < n:
            requested = n-len(parts)
            data = self.stream.read(requested)
            if type(data) is not bytes or not data or len(data) > requested:
                raise ValueError("Truncated archive or invalid binary stream")
            parts.extend(data)
        self.offset += n
        self.sha.update(parts)
        if self.md5 is not None:
            self.md5.update(parts)
        return bytes(parts)

    def zeroes(self, n):
        while n:
            k = min(n, CHUNK)
            if any(self.exact(k)):
                raise ValueError("Nonzero padding or trailing archive data")
            n -= k

    def zero_tail(self):
        """Drain unknown-length expanded TAR padding within the hard cap."""
        while True:
            n = min(CHUNK, self.size-self.offset+1)
            data = self.stream.read(n)
            if type(data) is not bytes or len(data)>n:
                raise ValueError("Invalid binary stream")
            if not data:
                break
            if len(data)>self.size-self.offset or any(data):
                raise ValueError("Expanded byte limit or nonzero TAR trailing data")
            self.offset += len(data)
            self.sha.update(data)
        if self.offset % BLOCK:
            raise ValueError("Unaligned TAR trailing data")

    def finish(self, sha256, md5):
        if self.offset != self.size or self.stream.read(1) != b"":
            raise ValueError("Stream differs from expected size")
        if self.sha.hexdigest() != sha256:
            raise ValueError("Archive SHA-256 mismatch")
        if md5 is not None and self.md5.hexdigest() != md5:
            raise ValueError("Archive historical MD5 mismatch")


def inventory_ustar(manifest, stream, *, manifest_sha256, archive_id,
                    max_stream_bytes=MAX_STREAM, max_members=MAX_MEMBERS,
                    max_member_bytes=8*1024*1024, max_payload_bytes=32*1024*1024):
    """Validate and inventory a pinned USTAR stream without extraction."""
    return _inventory_ustar(manifest, stream, manifest_sha256=manifest_sha256,
                            archive_id=archive_id, max_stream_bytes=max_stream_bytes,
                            max_members=max_members, max_member_bytes=max_member_bytes,
                            max_payload_bytes=max_payload_bytes)


def _inventory_ustar(manifest, stream, *, manifest_sha256, archive_id,
                    max_stream_bytes=MAX_STREAM, max_members=MAX_MEMBERS,
                    max_member_bytes=8*1024*1024, max_payload_bytes=32*1024*1024, capture=None):
    """Inventory one pinned single-file TAR claim from a caller-supplied stream.

    Stream must be positioned at its beginning. No seek or filesystem lookup.
    Return records only after checking the entire source stream, including
    padding and trailing zero blocks, against expected size and SHA-256.
    Only POSIX USTAR regular files and directories are supported. Raw headers,
    original path bytes and duplicate occurrences are retained; no extraction,
    execution, callbacks, partial results or production replay.
    """
    _limit(max_stream_bytes, MAX_STREAM, 2*BLOCK)
    _limit(max_members, MAX_MEMBERS, 1)
    _limit(max_member_bytes, MAX_STREAM)
    _limit(max_payload_bytes, MAX_STREAM)
    _id(archive_id)
    parsed = parse_manifest(manifest)
    if parsed["manifest_sha256"] != manifest_sha256:
        raise ValueError("Manifest pin mismatch")
    archive = next((a for a in parsed["claims"]["archives"] if a["id"] == archive_id), None)
    if archive is None or archive["format"] != "tar":
        raise ValueError("Expected a single-file uncompressed TAR claim")
    v = archive["volumes"][0]
    size = v["size"]
    if v["sha256"] is None or size < 2*BLOCK or size % BLOCK or size > max_stream_bytes:
        raise ValueError("Expected SHA-256 and bounded block-aligned TAR size")
    reader = _Reader(stream, size, v["md5"] is not None)
    records, payload = _members(reader, max_members, max_member_bytes, max_payload_bytes,
                                exact_size=True, capture=capture)
    reader.finish(v["sha256"], v["md5"])
    return {"version":1, "format":"ustar", "manifest_sha256":manifest_sha256,
            "archive_id":archive_id, "collection_id":parsed["claims"]["collection_id"],
            "dataset_role":parsed["claims"]["dataset_role"],
            "volume_path_b64":v["path_b64"], "archive_sha256":v["sha256"],
            "stream_bytes":reader.offset, "payload_bytes":payload,
            "member_count":len(records), "members":records,
            "expected_stream_fixity_matched":True, "provenance_verified":False,
            "extracted":False}


def _members(reader, max_members, max_member_bytes, max_payload_bytes, *, exact_size, capture=None):
    records, payload = [], 0
    while True:
        offset = reader.offset
        h = reader.exact(BLOCK)
        if not any(h):
            reader.zeroes(BLOCK)
            if exact_size:
                reader.zeroes(reader.size-reader.offset)
            else:
                reader.zero_tail()
            break
        if len(records) >= max_members:
            raise ValueError("Member count exceeds budget")
        if h[257:265] != b"ustar\00000" or any(h[500:]):
            raise ValueError("Unsupported USTAR header format")
        if _octal(h[148:156]) != sum(h[:148])+8*32+sum(h[156:]):
            raise ValueError("USTAR header checksum mismatch")
        flag = h[156:157]
        if flag not in (b"0", b"\0", b"5") or any(h[157:257]):
            raise ValueError("Unsupported USTAR member type or link")
        name, prefix = _cstring(h[:100]), _cstring(h[345:500])
        if not name:
            raise ValueError("Empty USTAR member name")
        path = prefix+b"/"+name if prefix else name
        is_dir = flag == b"5"
        # Keep trailing slash in the occurrence, remove exactly one only for
        # path validation. Do not normalise case, encodings, dot components.
        if not is_dir and path.endswith(b"/"):
            raise ValueError("Regular member has directory-style name")
        components(path[:-1] if is_dir and path.endswith(b"/") else path)
        n, mtime = _octal(h[124:136]), _octal(h[136:148])
        if is_dir and n:
            raise ValueError("Directory has a payload")
        if n > max_member_bytes or n > max_payload_bytes-payload:
            raise ValueError("Expanded payload exceeds budget")
        # Reserve payload, padding and mandatory end blocks before reading.
        pad = (-n) % BLOCK
        if n+pad+2*BLOCK > reader.size-reader.offset:
            raise ValueError("Truncated USTAR member")
        target = capture.begin(len(records), n, is_dir) if capture is not None else None
        digest = hashlib.sha256()
        remaining = n
        while remaining:
            k = min(CHUNK, remaining)
            data = reader.exact(k)
            digest.update(data)
            if target is not None:
                target.extend(data)
            remaining -= k
        reader.zeroes(pad)
        payload += n
        records.append({"ordinal":len(records), "header_offset":offset,
                        "data_offset":offset+BLOCK, "path_b64":raw_key(path),
                        "header_b64":raw_key(h), "typeflag_b64":raw_key(flag),
                        "type":"directory" if is_dir else "file",
                        "size":n, "mtime_seconds":mtime,
                        "sha256":None if is_dir else digest.hexdigest()})
    return records, payload
