"""Strict single-stream gzip, bzip2 and XZ USTAR inventory (synthetic only)."""
import bz2
import hashlib
import lzma
import zlib

from .source_manifest import parse_manifest, _id
from .tar_stream import _Reader, _members, _limit, BLOCK, CHUNK, MAX_STREAM, MAX_MEMBERS

FORMATS = {"tar-gz", "tar-bz2", "tar-xz"}
XZ_MEMORY_LIMIT = 64 * 1024 * 1024


class _Expanded:
    """Sequential bounded decoder; hash compressed bytes exactly once."""
    def __init__(self, stream, volume, fmt):
        self.stream = stream
        self.volume = volume
        self.remaining = volume["size"]
        self.sha = hashlib.sha256()
        self.md5 = hashlib.md5(usedforsecurity=False) if volume["md5"] else None
        self.gzip = fmt == "tar-gz"
        self.decoder = (zlib.decompressobj(16+zlib.MAX_WBITS) if self.gzip else
                        bz2.BZ2Decompressor() if fmt == "tar-bz2" else
                        lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=XZ_MEMORY_LIMIT))
        self.pending = b""
        self.done = False

    def _input(self):
        if not self.remaining:
            return b""
        n = min(CHUNK, self.remaining)
        data = self.stream.read(n)
        if type(data) is not bytes or not data or len(data)>n:
            raise ValueError("Truncated or invalid compressed input")
        self.remaining -= len(data)
        self.sha.update(data)
        if self.md5 is not None:
            self.md5.update(data)
        return data

    def _finish(self):
        if self.decoder.unused_data or self.pending or self.remaining:
            raise ValueError("Concatenated or trailing compressed data")
        if self.stream.read(1) != b"":
            raise ValueError("Compressed source exceeds expected length")
        if self.sha.hexdigest() != self.volume["sha256"]:
            raise ValueError("Compressed source SHA-256 mismatch")
        if self.md5 is not None and self.md5.hexdigest() != self.volume["md5"]:
            raise ValueError("Compressed source MD5 mismatch")
        self.done = True

    def read(self, n):
        if type(n) is not int or not 1<=n<=CHUNK:
            raise ValueError("Invalid expanded read length")
        if self.done:
            return b""
        while True:
            if self.gzip:
                data = self.pending or self._input()
            else:
                data = self._input() if self.decoder.needs_input else b""
                if self.decoder.needs_input and not data:
                    raise ValueError("Truncated compressed stream")
            try:
                out = self.decoder.decompress(data, n)
            except (OSError, EOFError, zlib.error, lzma.LZMAError) as exc:
                raise ValueError("Invalid compressed stream") from exc
            self.pending = self.decoder.unconsumed_tail if self.gzip else b""
            if self.decoder.eof:
                self._finish()
                return out
            if out:
                return out
            if self.gzip and not data:
                raise ValueError("Truncated gzip stream")


def inventory_compressed_ustar(manifest, stream, *, manifest_sha256, archive_id,
                               max_compressed_bytes=MAX_STREAM, max_expanded_bytes=MAX_STREAM,
                               max_members=MAX_MEMBERS, max_member_bytes=8*1024*1024,
                               max_payload_bytes=32*1024*1024):
    """Validate and inventory a pinned compressed TAR without intermediate files."""
    return _inventory_compressed_ustar(manifest, stream, manifest_sha256=manifest_sha256,
            archive_id=archive_id, max_compressed_bytes=max_compressed_bytes,
            max_expanded_bytes=max_expanded_bytes, max_members=max_members,
            max_member_bytes=max_member_bytes, max_payload_bytes=max_payload_bytes)


def _inventory_compressed_ustar(manifest, stream, *, manifest_sha256, archive_id,
                               max_compressed_bytes=MAX_STREAM, max_expanded_bytes=MAX_STREAM,
                               max_members=MAX_MEMBERS, max_member_bytes=8*1024*1024,
                               max_payload_bytes=32*1024*1024, capture=None):
    """Inventory a single pinned compressed TAR, with no intermediate TAR file.

    Compressed bytes must match exact manifest size and SHA-256 (and MD5
    where present). Expanded size is measured, not claimed; offsets are
    expanded-stream offsets, never compressed random-access positions.
    No result until both decoder EOF and strict USTAR end validation.
    """
    _limit(max_compressed_bytes, MAX_STREAM, 1)
    _limit(max_expanded_bytes, MAX_STREAM, 2*BLOCK)
    _limit(max_members, MAX_MEMBERS, 1)
    _limit(max_member_bytes, MAX_STREAM)
    _limit(max_payload_bytes, MAX_STREAM)
    _id(archive_id)
    parsed = parse_manifest(manifest)
    if parsed["manifest_sha256"] != manifest_sha256:
        raise ValueError("Manifest pin mismatch")
    archive = next((a for a in parsed["claims"]["archives"] if a["id"] == archive_id), None)
    if archive is None or archive["format"] not in FORMATS:
        raise ValueError("Expected a single-file compressed TAR claim")
    v = archive["volumes"][0]
    if v["sha256"] is None or not 1<=v["size"]<=max_compressed_bytes:
        raise ValueError("Expected SHA-256 and bounded compressed size")
    expanded = _Expanded(stream, v, archive["format"])
    reader = _Reader(expanded, max_expanded_bytes, False)
    records, payload = _members(reader, max_members, max_member_bytes, max_payload_bytes,
                                exact_size=False, capture=capture)
    if not expanded.done:
        raise ValueError("Compressed EOF not verified")
    return {"version":1, "format":"ustar", "compression":archive["format"],
            "manifest_sha256":manifest_sha256, "archive_id":archive_id,
            "collection_id":parsed["claims"]["collection_id"],
            "dataset_role":parsed["claims"]["dataset_role"],
            "volume_path_b64":v["path_b64"], "archive_sha256":v["sha256"],
            "compressed_bytes":v["size"], "expanded_bytes":reader.offset,
            "expanded_sha256":reader.sha.hexdigest(), "offset_space":"expanded",
            "payload_bytes":payload, "member_count":len(records), "members":records,
            "expected_stream_fixity_matched":True, "provenance_verified":False,
            "extracted":False}
