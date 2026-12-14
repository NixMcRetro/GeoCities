"""Synthetic disk-backed 7z cursor with verified blocks, never path opens.

Read-only descriptors are not intrinsically immutable. Capture chunk digests
during pinned preflight, then validate complete touched chunks before exposing
any bytes. A final validation checks all chunks again. Not a filesystem
snapshot or production-scale volume adapter.
"""
from bisect import bisect_right
import fcntl
import hashlib
import json
import os
import stat

from .source_manifest import parse_manifest, _id
from .sevenzip_preflight import preflight_7z, MAX_VOLUMES, MAX_HEADER
from .sevenzip_virtual import _Virtual, MAX_READ_WORK, MAX_OPERATIONS
from .tar_stream import _limit, CHUNK, MAX_STREAM


def _identity(fd):
    s = os.fstat(fd)
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        raise ValueError("Single-link regular file required")
    return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns,
            s.st_nlink,s.st_uid,s.st_gid)


class _Part:
    def __init__(self, fd, size):
        self.fd = os.dup(fd)
        try:
            if fcntl.fcntl(self.fd, fcntl.F_GETFL) & os.O_ACCMODE != os.O_RDONLY:
                raise ValueError("Read-only descriptor required")
            self.identity = _identity(self.fd)
            if self.identity[3] != size:
                raise ValueError("Volume length mismatch")
            self.size = size
            self.position = 0
            self.pending = bytearray()
            self.hashes = []
            self.finished = False
        except BaseException:
            os.close(self.fd)
            raise

    def check(self):
        if _identity(self.fd) != self.identity:
            raise ValueError("Volume descriptor identity changed")

    def _pread(self,n,offset):
        self.check()
        raw = os.pread(self.fd,n,offset)
        self.check()
        return raw

    def read(self,n):
        """Preflight only; derive chunk digests from the exact hashed bytes."""
        if self.finished or not 0 < n <= CHUNK:
            raise ValueError("Invalid preflight read")
        if self.position == self.size:
            if self._pread(1,self.position):
                raise ValueError("Unexpected volume tail")
            if self.pending:
                self.hashes.append(hashlib.sha256(self.pending).digest())
                self.pending.clear()
            self.hashes = tuple(self.hashes)
            self.finished = True
            return b""
        count = min(n,self.size-self.position)
        raw = self._pread(count,self.position)
        if len(raw) != count:
            raise ValueError("Short disk preflight read")
        self.position += len(raw)
        self.pending.extend(raw)
        if len(self.pending) >= CHUNK:
            self.hashes.append(hashlib.sha256(self.pending[:CHUNK]).digest())
            del self.pending[:CHUNK]
        return raw

    def block(self,index):
        if not self.finished or not 0 <= index < len(self.hashes):
            raise ValueError("Unverified block")
        offset = index*CHUNK
        count = min(CHUNK,self.size-offset)
        raw = self._pread(count,offset)
        if len(raw)!=count or hashlib.sha256(raw).digest()!=self.hashes[index]:
            raise ValueError("Snapshot block digest mismatch")
        return raw

    def close(self):
        os.close(self.fd)


class _DiskVirtual(_Virtual):
    def __init__(self,parts,offsets,total,read_limit,operation_limit,
                 physical_limit,physical_ops,snapshot_identity,report):
        super().__init__(parts,offsets,total,read_limit,operation_limit,report)
        self._physical_limit = physical_limit
        self._physical_ops = physical_ops
        self._physical_bytes = 0
        self._physical_calls = 0
        self._snapshot_identity = snapshot_identity

    def _block(self,part,index):
        n = min(CHUNK,part.size-index*CHUNK)
        if (self._physical_calls >= self._physical_ops or
                n > self._physical_limit-self._physical_bytes):
            raise ValueError("Disk block work budget exceeded")
        # Charge attempted work even on a short read or digest mismatch.
        self._physical_bytes += n
        self._physical_calls += 1
        return part.block(index)

    def read(self,size=-1):
        self._active()
        if type(size) is not int or not 0<=size<=CHUNK:
            raise ValueError("Explicit bounded virtual read required")
        n = min(size,self._total-self._position)
        self._charge(n)
        self._reads += 1
        result = bytearray()
        position = self._position
        try:
            while len(result)<n:
                i = bisect_right(self._offsets,position)-1
                part = self._parts[i]
                local = position-self._offsets[i]
                block = self._block(part,local//CHUNK)
                start = local%CHUNK
                count = min(len(block)-start,n-len(result))
                result.extend(block[start:start+count])
                position += count
        except BaseException:
            self._failed = True
            raise
        self._position = position
        return bytes(result)

    def verify_snapshot(self):
        """Reread every block under the same physical-work cap before release.

        This is a complete sequential recheck, not a simultaneous filesystem
        snapshot. Does not validate the caller's pathnames or future stability.
        """
        self._active()
        try:
            for part in self._parts:
                for i in range(len(part.hashes)):
                    self._block(part,i)
            for part in self._parts:
                part.check()
        except BaseException:
            self._failed = True
            raise
        return self._snapshot_identity

    def usage(self):
        return super().usage() | {
            "physical_block_bytes": self._physical_bytes,
            "physical_block_calls": self._physical_calls,
            "snapshot_identity": self._snapshot_identity,
        }

    def close(self):
        for part in self._parts:
            part.close()
        super().close()


def open_disk_virtual_7z(manifest,fds,*,manifest_sha256,archive_id,
                         max_input_bytes=MAX_STREAM,max_volumes=MAX_VOLUMES,
                         max_next_header_bytes=MAX_HEADER,
                         max_read_bytes=MAX_READ_WORK,max_operations=MAX_OPERATIONS,
                         max_physical_bytes=MAX_READ_WORK,
                         max_physical_calls=MAX_OPERATIONS):
    """Return disk cursor and report for pinned synthetic-only volume claims.

    Caller opens read-only regular file descriptors, retains ownership and
    supplies exact canonical manifest keys. The cursor owns duplicated fds.
    No path lookup, source writes, concatenation or whole-volume copies.
    Metadata identity checks and per-chunk digest verification are distinct.
    Preflight reads total source bytes plus one EOF probe per volume; subsequent
    physical block work (including final verify_snapshot) has its own limits.
    """
    _limit(max_input_bytes,MAX_STREAM,32)
    _limit(max_volumes,MAX_VOLUMES,1)
    _limit(max_next_header_bytes,MAX_HEADER)
    _limit(max_read_bytes,MAX_READ_WORK)
    _limit(max_operations,MAX_OPERATIONS,1)
    _limit(max_physical_bytes,MAX_READ_WORK)
    _limit(max_physical_calls,MAX_OPERATIONS,1)
    _id(archive_id)
    parsed = parse_manifest(manifest)
    if parsed["manifest_sha256"]!=manifest_sha256:
        raise ValueError("Manifest pin mismatch")
    obj = parsed["claims"]
    archive = next((a for a in obj["archives"] if a["id"]==archive_id),None)
    if archive is None or archive["format"] not in ("7z","7z-volume"):
        raise ValueError("Expected 7z archive claim")
    vols = sorted(archive["volumes"],key=lambda v:v["ordinal"])
    synthetic = {e["id"] for e in obj["evidence"] if e["kind"]=="synthetic"}
    if archive["evidence_id"] not in synthetic or any(v["evidence_id"] not in synthetic for v in vols):
        raise ValueError("Only synthetic evidence claims permitted")
    total = sum(v["size"] for v in vols)
    if (len(vols)>max_volumes or not 32<=total<=max_input_bytes or
            any(not v["size"] or v["sha256"] is None for v in vols)):
        raise ValueError("Invalid volume bounds or digest")
    if type(fds) is not dict or set(fds)!={v["path_b64"] for v in vols}:
        raise ValueError("Exact volume descriptor mapping required")
    if any(type(x) is not int or x<0 for x in fds.values()):
        raise ValueError("Invalid descriptor")
    parts = []
    try:
        for v in vols:
            part = _Part(fds[v["path_b64"]],v["size"])
            parts.append(part)
        if len({p.identity[:2] for p in parts})!=len(parts):
            raise ValueError("Aliased physical volume descriptors")
        streams = {v["path_b64"]:p for v,p in zip(vols,parts)}
        report = preflight_7z(manifest,streams,manifest_sha256=manifest_sha256,
                 archive_id=archive_id,max_input_bytes=max_input_bytes,
                 max_volumes=max_volumes,max_next_header_bytes=max_next_header_bytes)
        records = []
        for v,p in zip(vols,parts):
            p.check()
            if not p.finished or len(p.hashes)!=(p.size+CHUNK-1)//CHUNK:
                raise ValueError("Incomplete preflight block index")
            records.append({"ordinal":v["ordinal"],"path_b64":v["path_b64"],
                 "descriptor_identity":p.identity,"block_sha256":[h.hex() for h in p.hashes]})
        key = {"version":1,"manifest_sha256":manifest_sha256,
               "archive_id":archive_id,"block_bytes":CHUNK,"volumes":records}
        identity = hashlib.sha256(json.dumps(key,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        report = report | {"snapshot_identity":identity,
             "snapshot_key":key,"filesystem_snapshot_verified":False,
             "preflight_bytes":total,"preflight_eof_probes":len(parts)}
        cursor = _DiskVirtual(parts,[v["logical_offset"] for v in report["volumes"]],
                    total,max_read_bytes,max_operations,max_physical_bytes,
                    max_physical_calls,identity,report)
        return cursor, report
    except BaseException:
        for part in parts:
            part.close()
        raise
