"""Strict synthetic 7z volume and outer-header preflight; no decoder."""
import hashlib
import struct
import zlib

from .source_inventory import raw_key
from .source_manifest import parse_manifest, _id
from .tar_stream import _Reader, _limit, CHUNK, MAX_STREAM

MAGIC = b"7z\xbc\xaf\x27\x1c"
MAX_VOLUMES = 256
MAX_HEADER = 4*1024*1024


class _Volumes:
    """Read pinned volumes in manifest ordinal order, never concatenate to disk."""
    def __init__(self, volumes, streams):
        self.volumes = volumes
        self.streams = streams
        self.index = 0
        self.reader = None
        self.offset = 0
        self.sha = hashlib.sha256()
        self.observed = []

    def exact(self, n):
        if not 0 <= n <= CHUNK:
            raise ValueError("Invalid 7z read request")
        result = bytearray()
        while len(result)<n:
            if self.index == len(self.volumes):
                raise ValueError("Truncated logical 7z stream")
            v = self.volumes[self.index]
            if self.reader is None:
                self.reader = _Reader(self.streams[v["path_b64"]],v["size"],v["md5"] is not None)
            reader = self.reader
            k = min(n-len(result),v["size"]-reader.offset)
            result.extend(reader.exact(k))
            if reader.offset == v["size"]:
                reader.finish(v["sha256"],v["md5"])
                self.observed.append({"ordinal":v["ordinal"],"path_b64":v["path_b64"],
                    "logical_offset":self.offset+len(result)-v["size"],
                    "size":v["size"],"sha256":reader.sha.hexdigest(),
                    "md5":reader.md5.hexdigest() if reader.md5 else None})
                self.index += 1
                self.reader = None
        self.offset += n
        self.sha.update(result)
        return bytes(result)

    def drain(self,n):
        while n:
            k = min(CHUNK,n)
            self.exact(k)
            n -= k


def preflight_7z(manifest, streams, *, manifest_sha256, archive_id,
                 max_input_bytes=MAX_STREAM, max_volumes=MAX_VOLUMES,
                 max_next_header_bytes=MAX_HEADER):
    """Check supplied streams at byte zero against pinned single/multipart 7z.

    Keys are canonical base64 raw manifest paths. All must be present exactly
    once with distinct stream objects. Caller owns streams. No seeking,
    decoding, header database interpretation, filesystem writes or extraction.
    Strict v0.4 envelope ending exactly at next-header end. Report only after
    every volume SHA-256, optional MD5, size and EOF match, plus header CRCs.
    """
    _limit(max_input_bytes,MAX_STREAM,32)
    _limit(max_volumes,MAX_VOLUMES,1)
    _limit(max_next_header_bytes,MAX_HEADER)
    _id(archive_id)
    parsed = parse_manifest(manifest)
    if parsed["manifest_sha256"] != manifest_sha256:
        raise ValueError("Manifest pin mismatch")
    archive = next((a for a in parsed["claims"]["archives"] if a["id"]==archive_id),None)
    if archive is None or archive["format"] not in ("7z","7z-volume"):
        raise ValueError("Expected 7z archive claim")
    volumes = sorted(archive["volumes"],key=lambda v:v["ordinal"])
    synthetic = {e["id"] for e in parsed["claims"]["evidence"] if e["kind"]=="synthetic"}
    if archive["evidence_id"] not in synthetic or any(v["evidence_id"] not in synthetic for v in volumes):
        raise ValueError("Only synthetic evidence claims permitted")
    total = sum(v["size"] for v in volumes)
    if (len(volumes)>max_volumes or not 32<=total<=max_input_bytes or
            any(v["sha256"] is None or v["size"]==0 for v in volumes)):
        raise ValueError("7z volume size, digest or count budget invalid")
    if (type(streams) is not dict or set(streams)!={v["path_b64"] for v in volumes} or
            len({id(s) for s in streams.values()})!=len(volumes) or
            any(not callable(getattr(s,"read",None)) for s in streams.values())):
        raise ValueError("Exact distinct volume streams required")
    reader = _Volumes(volumes,dict(streams))
    header = reader.exact(32)
    if header[:8] != MAGIC+b"\0\x04":
        raise ValueError("Unsupported 7z signature or version")
    start_crc, next_offset, next_size, next_crc = struct.unpack("<IQQI",header[8:])
    if zlib.crc32(header[12:]) != start_crc:
        raise ValueError("7z start header CRC mismatch")
    if (next_size>max_next_header_bytes or 32+next_offset+next_size!=total or
            (not next_size and (next_offset or next_crc))):
        raise ValueError("7z next-header extent or budget invalid")
    reader.drain(next_offset)
    remaining = next_size
    sha = hashlib.sha256()
    crc = 0
    kind = "empty"
    while remaining:
        k = min(CHUNK,remaining)
        block = reader.exact(k)
        if remaining==next_size:
            kind = {1:"plain_header",0x17:"encoded_header"}.get(block[0])
            if kind is None:
                raise ValueError("Unsupported 7z next-header marker")
        sha.update(block)
        crc = zlib.crc32(block,crc)
        remaining -= k
    if crc!=next_crc or reader.index!=len(volumes) or reader.offset!=total:
        raise ValueError("7z next header CRC or stream length mismatch")
    return {"version":1,"format":archive["format"],"manifest_sha256":manifest_sha256,
            "archive_id":archive_id,"collection_id":parsed["claims"]["collection_id"],
            "dataset_role":parsed["claims"]["dataset_role"],"logical_bytes":total,
            "logical_sha256":reader.sha.hexdigest(),"volumes":reader.observed,
            "signature_header_b64":raw_key(header),"start_header_crc32":f"{start_crc:08x}",
            "next_header":{"offset":32+next_offset,"size":next_size,"kind_hint":kind,
                           "crc32":f"{crc:08x}","sha256":sha.hexdigest()},
            "expected_volume_fixity_matched":True,"outer_header_crc_matched":True,
            "member_inventory_verified":False,"solid_status":"unknown",
            "provenance_verified":False,"extracted":False}
