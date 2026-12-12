"""Strict synthetic single-disk ZIP inventory, without extraction or seeks."""
import hashlib
import re
import stat
import struct
import zlib

from .source_inventory import components, raw_key
from .source_manifest import parse_manifest, _id
from .tar_stream import _Reader, _limit, CHUNK, MAX_STREAM, MAX_MEMBERS

LOCAL, CENTRAL, END = b"PK\x03\x04", b"PK\x01\x02", b"PK\x05\x06"
MAX_METADATA = 8*1024*1024
MAX_NAME = 4096


def _name(raw, flags):
    if not raw or b"\\" in raw or re.match(rb"[A-Za-z]:", raw):
        raise ValueError("Unsafe or unsupported ZIP name")
    directory = raw.endswith(b"/")
    components(raw[:-1] if directory else raw)
    if flags & 0x800:
        try:
            raw.decode("utf-8")
        except UnicodeError as exc:
            raise ValueError("Invalid UTF-8 flag/name combination") from exc
    return directory


def _payload(reader, method, compressed, size, expected_crc, target=None):
    sha = hashlib.sha256()
    crc, total = 0, 0

    def observe(data):
        nonlocal crc, total
        total += len(data)
        if total > size:
            raise ValueError("Expanded ZIP member exceeds declared length")
        sha.update(data)
        if target is not None:
            target.extend(data)
        crc = zlib.crc32(data, crc)

    remaining = compressed
    if method == 0:
        if compressed != size:
            raise ValueError("Stored ZIP member length mismatch")
        while remaining:
            n = min(CHUNK, remaining)
            observe(reader.exact(n))
            remaining -= n
    else:
        decoder = zlib.decompressobj(-zlib.MAX_WBITS)
        try:
            while remaining:
                n = min(CHUNK, remaining)
                data = reader.exact(n)
                remaining -= n
                while data:
                    out = decoder.decompress(data, min(CHUNK, size-total+1))
                    observe(out)
                    if decoder.eof:
                        if decoder.unused_data or decoder.unconsumed_tail or remaining:
                            raise ValueError("Trailing data in ZIP DEFLATE member")
                        break
                    tail = decoder.unconsumed_tail
                    if tail == data and not out:
                        raise ValueError("ZIP decoder made no progress")
                    data = tail
            while not decoder.eof:
                out = decoder.decompress(b"", min(CHUNK, size-total+1))
                observe(out)
                if not out and not decoder.eof:
                    raise ValueError("Truncated ZIP DEFLATE stream")
        except zlib.error as exc:
            raise ValueError("Invalid ZIP DEFLATE stream") from exc
    if total != size or crc != expected_crc:
        raise ValueError("ZIP member length or CRC mismatch")
    return sha.hexdigest()


def inventory_zip(manifest, stream, *, manifest_sha256, archive_id,
                  max_archive_bytes=MAX_STREAM, max_members=MAX_MEMBERS,
                  max_member_bytes=8*1024*1024, max_payload_bytes=32*1024*1024,
                  max_metadata_bytes=MAX_METADATA):
    """Validate and inventory a pinned strict ZIP32 stream without extraction."""
    return _inventory_zip(manifest, stream, manifest_sha256=manifest_sha256,
            archive_id=archive_id, max_archive_bytes=max_archive_bytes,
            max_members=max_members, max_member_bytes=max_member_bytes,
            max_payload_bytes=max_payload_bytes, max_metadata_bytes=max_metadata_bytes)


def _inventory_zip(manifest, stream, *, manifest_sha256, archive_id,
                  max_archive_bytes=MAX_STREAM, max_members=MAX_MEMBERS,
                  max_member_bytes=8*1024*1024, max_payload_bytes=32*1024*1024,
                  max_metadata_bytes=MAX_METADATA, capture=None):
    """Inventory a strict ZIP32 subset in physical local-header order.

    Stored/DEFLATE members, no descriptors, extras, encryption, split disks,
    ZIP64, preamble or trailing data. Raw names, both headers, DOS time fields
    and comments survive; central records must exactly identify local records.
    Input must start at byte zero. No extraction, callbacks or partial result.
    """
    _limit(max_archive_bytes, MAX_STREAM, 22)
    _limit(max_members, MAX_MEMBERS, 1)
    _limit(max_member_bytes, MAX_STREAM)
    _limit(max_payload_bytes, MAX_STREAM)
    _limit(max_metadata_bytes, MAX_METADATA, 22)
    _id(archive_id)
    parsed = parse_manifest(manifest)
    if parsed["manifest_sha256"] != manifest_sha256:
        raise ValueError("Manifest pin mismatch")
    archive = next((a for a in parsed["claims"]["archives"] if a["id"] == archive_id), None)
    if archive is None or archive["format"] != "zip":
        raise ValueError("Expected a single-file ZIP claim")
    v = archive["volumes"][0]
    if v["sha256"] is None or not 22 <= v["size"] <= max_archive_bytes:
        raise ValueError("Expected SHA-256 and bounded ZIP length")
    reader = _Reader(stream, v["size"], v["md5"] is not None)
    metadata = 0

    def meta(n):
        nonlocal metadata
        if n > max_metadata_bytes-metadata:
            raise ValueError("ZIP metadata exceeds budget")
        metadata += n
        return reader.exact(n)

    rows, by_offset, payload = [], {}, 0
    sig = meta(4)
    while sig == LOCAL:
        offset = reader.offset-4
        if len(rows) >= max_members:
            raise ValueError("ZIP member count exceeds budget")
        fixed = sig+meta(26)
        _, need, flags, method, tm, date, crc, cs, us, nl, el = struct.unpack("<4s5H3I2H", fixed)
        if (need not in (10,20) or method not in (0,8) or
                flags & ~(0x800 | (6 if method == 8 else 0)) or
                (method == 8 and need < 20) or el or not 1<=nl<=MAX_NAME):
            raise ValueError("Unsupported ZIP local header feature")
        name = meta(nl)
        is_dir = _name(name, flags)
        if (is_dir and us or us > max_member_bytes or us > max_payload_bytes-payload or
                cs > reader.size-reader.offset-22):
            raise ValueError("ZIP payload or extent exceeds budget")
        data_offset = reader.offset
        target = capture.begin(len(rows), us, is_dir) if capture is not None else None
        digest = _payload(reader, method, cs, us, crc, target)
        payload += us
        row = {"ordinal":len(rows), "header_offset":offset, "data_offset":data_offset,
               "path_b64":raw_key(name), "local_header_b64":raw_key(fixed+name),
               "type":"directory" if is_dir else "file", "size":us, "compressed_size":cs,
               "flags":flags, "method":method, "dos_time":tm, "dos_date":date,
               "crc32":f"{crc:08x}", "sha256":None if is_dir else digest}
        rows.append(row)
        by_offset[offset]=(row, name, (need,flags,method,tm,date,crc,cs,us))
        sig = meta(4)
    central_start = reader.offset-4
    seen = set()
    while sig == CENTRAL:
        if len(seen) >= len(rows):
            raise ValueError("Unexpected ZIP central member")
        fixed = sig+meta(42)
        (_, made, need, flags, method, tm, date, crc, cs, us,
         nl, el, cl, disk, internal, external, offset) = struct.unpack("<4s6H3I5H2I", fixed)
        if el or disk or not 1<=nl<=MAX_NAME or offset in seen or offset not in by_offset:
            raise ValueError("Unsupported or duplicate ZIP central record")
        name, comment = meta(nl), meta(cl)
        row, expected_name, fields = by_offset[offset]
        if name != expected_name or (need,flags,method,tm,date,crc,cs,us) != fields:
            raise ValueError("ZIP local/central mismatch")
        is_dir = row["type"] == "directory"
        # Unix host attributes can identify symlinks and special file types.
        host = made >> 8
        if host not in (0,3):
            raise ValueError("Unsupported ZIP creator host")
        kind = stat.S_IFMT(external >> 16) if host == 3 else 0
        if (kind not in (0, stat.S_IFDIR if is_dir else stat.S_IFREG) or
                external & 8 or (external & 16 and not is_dir)):
            raise ValueError("Unsupported ZIP member attributes")
        row.update(central_ordinal=len(seen), central_header_b64=raw_key(fixed+name+comment),
                   creator_version=made, external_attributes=external,
                   internal_attributes=internal, comment_b64=raw_key(comment))
        seen.add(offset)
        sig = meta(4)
    central_size = reader.offset-4-central_start
    if sig != END or len(seen) != len(rows):
        raise ValueError("Missing or incomplete ZIP central directory")
    fixed = sig+meta(18)
    _, disk, cd_disk, disk_count, count, cd_size, cd_offset, cl = struct.unpack("<4s4H2IH", fixed)
    if (disk or cd_disk or disk_count != count or count != len(rows) or
            cd_size != central_size or cd_offset != central_start):
        raise ValueError("ZIP end directory disagrees with observed layout")
    comment = meta(cl)
    reader.finish(v["sha256"], v["md5"])
    return {"version":1, "format":"zip32", "manifest_sha256":manifest_sha256,
            "archive_id":archive_id, "collection_id":parsed["claims"]["collection_id"],
            "dataset_role":parsed["claims"]["dataset_role"], "volume_path_b64":v["path_b64"],
            "archive_sha256":v["sha256"], "stream_bytes":reader.offset,
            "metadata_bytes":metadata, "payload_bytes":payload, "member_count":len(rows),
            "members":rows, "end_header_b64":raw_key(fixed+comment),
            "archive_comment_b64":raw_key(comment), "expected_stream_fixity_matched":True,
            "provenance_verified":False, "extracted":False}
