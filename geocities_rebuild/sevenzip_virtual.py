"""Bounded seek access to verified immutable synthetic 7z volume bytes."""
from bisect import bisect_right
import io
import hashlib
import json

from .source_manifest import parse_manifest, _id
from .sevenzip_preflight import preflight_7z, MAX_VOLUMES, MAX_HEADER
from .tar_stream import _limit, CHUNK, MAX_STREAM

MAX_READ_WORK = 256*1024*1024
MAX_OPERATIONS = 100000


class _Virtual:
    """Private cursor over immutable bytes; no filesystem or decoder."""
    def __init__(self, parts, offsets, total, read_limit, operation_limit, report):
        # Store immutable canonical bytes, not a reference to the caller's report.
        self._report_bytes = self._canonical_report(report)
        self._parts = tuple(parts)
        self._offsets = tuple(offsets)
        self._total = total
        self._read_limit = read_limit
        self._operation_limit = operation_limit
        self._position = 0
        self._read_bytes = 0
        self._operations = 0
        self._reads = 0
        self._seeks = 0
        self._failed = False
        self._closed = False

    @staticmethod
    def _canonical_report(report):
        if type(report) is not dict:
            raise ValueError("Preflight report must be a dictionary")
        try:
            return json.dumps(report, sort_keys=True, separators=(",", ":"),
                              allow_nan=False).encode("ascii")
        except (TypeError, ValueError, RecursionError) as exc:
            raise ValueError("Invalid preflight report") from exc

    def _bound_report(self, report):
        """Validate complete report content before any reads; return detached data.

        Equal JSON content is acceptable (including an independently copied
        report for identical pinned bytes). Not an adversarial Python sandbox.
        """
        self._active()
        if self._canonical_report(report) != self._report_bytes:
            raise ValueError("Cursor/preflight report identity mismatch")
        return json.loads(self._report_bytes)

    @property
    def report_sha256(self):
        return hashlib.sha256(self._report_bytes).hexdigest()

    @property
    def closed(self):
        return self._closed

    def _active(self):
        if self._closed or self._failed:
            raise ValueError("Virtual stream closed or budget exhausted")

    def _charge(self, n=0):
        self._active()
        if (self._operations >= self._operation_limit or
                n > self._read_limit-self._read_bytes):
            self._failed = True
            raise ValueError("Virtual stream work budget exceeded")
        self._operations += 1
        self._read_bytes += n

    def tell(self):
        self._active()
        return self._position

    def readable(self):
        return not self._closed and not self._failed

    def seekable(self):
        return self.readable()

    def seek(self, offset, whence=0):
        self._active()
        if type(offset) is not int or type(whence) is not int or whence not in (0,1,2):
            raise ValueError("Invalid virtual seek")
        position = (0,self._position,self._total)[whence]+offset
        if not 0<=position<=self._total:
            raise ValueError("Virtual seek outside archive")
        self._charge()
        self._seeks += 1
        self._position = position
        return position

    def read(self, size=-1):
        self._active()
        if type(size) is not int or not 0<=size<=CHUNK:
            raise ValueError("Explicit bounded virtual read required")
        n = min(size,self._total-self._position)
        self._charge(n)
        self._reads += 1
        if not n:
            return b""
        end = self._position+n
        result = bytearray()
        while self._position<end:
            index = bisect_right(self._offsets,self._position)-1
            local = self._position-self._offsets[index]
            count = min(end-self._position,len(self._parts[index])-local)
            result.extend(self._parts[index][local:local+count])
            self._position += count
        return bytes(result)

    def usage(self):
        return {"read_bytes":self._read_bytes,"operations":self._operations,
                "read_calls":self._reads,"seek_calls":self._seeks,
                "budget_exhausted":self._failed,"closed":self._closed}

    def close(self):
        self._closed = True
        self._parts = ()
        self._offsets = ()

    def __enter__(self):
        self._active()
        return self

    def __exit__(self,*exc):
        self.close()


def open_virtual_7z(manifest, parts, *, manifest_sha256, archive_id,
                    max_input_bytes=MAX_STREAM,max_volumes=MAX_VOLUMES,
                    max_next_header_bytes=MAX_HEADER,
                    max_read_bytes=MAX_READ_WORK,max_operations=MAX_OPERATIONS):
    """Return a fresh virtual cursor and preflight report, synthetic only.

    Exact raw-path mapping to immutable bytes, not bytearrays, memoryviews,
    filesystem paths or arbitrary streams. Verify the same immutable objects
    that will supply later reads. Copy the mapping, not the concatenated
    payload. No mutable source or on-disk snapshot assurance is implied.
    Decoder read work (including rereads) and successful read/seek calls
    are capped separately from one full preflight pass. No read-all.
    """
    _limit(max_input_bytes,MAX_STREAM,32)
    _limit(max_volumes,MAX_VOLUMES,1)
    _limit(max_next_header_bytes,MAX_HEADER)
    _limit(max_read_bytes,MAX_READ_WORK)
    _limit(max_operations,MAX_OPERATIONS,1)
    _id(archive_id)
    parsed = parse_manifest(manifest)
    if parsed["manifest_sha256"]!=manifest_sha256:
        raise ValueError("Manifest pin mismatch")
    archive = next((a for a in parsed["claims"]["archives"] if a["id"]==archive_id),None)
    if archive is None or archive["format"] not in ("7z","7z-volume"):
        raise ValueError("Expected 7z archive claim")
    volumes = sorted(archive["volumes"],key=lambda v:v["ordinal"])
    total = sum(v["size"] for v in volumes)
    if (len(volumes)>max_volumes or not 32<=total<=max_input_bytes or
            any(not v["size"] or v["sha256"] is None for v in volumes)):
        raise ValueError("Invalid volume bounds or digest")
    if type(parts) is not dict or set(parts)!={v["path_b64"] for v in volumes}:
        raise ValueError("Exact immutable volume mapping required")
    snapshot = dict(parts)
    if any(type(snapshot[v["path_b64"]]) is not bytes or
           len(snapshot[v["path_b64"]])!=v["size"] for v in volumes):
        raise ValueError("Immutable bytes and exact volume lengths required")
    streams = {k:io.BytesIO(v) for k,v in snapshot.items()}
    try:
        report = preflight_7z(manifest,streams,manifest_sha256=manifest_sha256,
                  archive_id=archive_id,max_input_bytes=max_input_bytes,
                  max_volumes=max_volumes,max_next_header_bytes=max_next_header_bytes)
    finally:
        for s in streams.values():
            s.close()
    offsets = [v["logical_offset"] for v in report["volumes"]]
    cursor = _Virtual([snapshot[v["path_b64"]] for v in volumes],offsets,total,
                      max_read_bytes,max_operations,report)
    return cursor,report
