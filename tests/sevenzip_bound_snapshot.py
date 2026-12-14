"""Synthetic-only manifest-bound snapshot window; no production source access."""
import hashlib
import json
import os
import stat

from geocities_rebuild.source_manifest import parse_manifest
from sevenzip_verity_trial import Window, Pin, name_for, MAX_VOLUMES, MAX_VOLUME, stream_digest


class BoundWindow:
    """Own a directory FD; bind exact claims and trusted synthetic file pins.

    Synthetic slot names are independent of original raw path claims. The
    caller must be a trusted preparer that obtained pins after sealing.
    """
    def __init__(self, directory, manifest, pins, *, manifest_sha256, archive_id,
                 max_reads=64, max_bytes=2097152):
        if (type(manifest) is not bytes or not 0<len(manifest)<=65536
                or hashlib.sha256(manifest).hexdigest()!=manifest_sha256):
            raise ValueError("Snapshot manifest pin mismatch")
        parsed=parse_manifest(manifest)["claims"]
        if any(e["kind"]!="synthetic" for e in parsed["evidence"]):
            raise ValueError("Synthetic evidence required")
        if len(parsed["archives"])!=1:
            raise ValueError("One synthetic archive required")
        archive=parsed["archives"][0]
        if archive["id"]!=archive_id or archive["format"] not in ("7z","7z-volume"):
            raise ValueError("Snapshot archive mismatch")
        claims=sorted(archive["volumes"],key=lambda v:v["ordinal"])
        pins=tuple(pins)
        if not 1<=len(claims)==len(pins)<=MAX_VOLUMES:
            raise ValueError("Snapshot volume count")
        volumes=[]
        for slot,(claim,pin) in enumerate(zip(claims,pins),1):
            if (not isinstance(pin,Pin) or pin.ordinal!=slot
                    or claim["size"]!=pin.size
                    or claim["sha256"]!=pin.sha256.hex()):
                raise ValueError("Snapshot volume pin mismatch")
            volumes.append(dict(slot=slot,source_ordinal=claim["ordinal"],
                path_b64=claim["path_b64"],size=pin.size,
                sha256=pin.sha256.hex(),verity=pin.verity.hex(),
                device=pin.device,inode=pin.inode))
        self._fd=os.dup(directory)
        self.failed=False
        self.finished=False
        self.checks=0
        self.fixity_bytes=0
        # Explicit independent cap for initial and terminal full streaming checks.
        # This is additional to the decoder-facing read budget, not free work.
        self.max_fixity_bytes=2*sum(p.size for p in pins)
        if self.max_fixity_bytes>2*MAX_VOLUMES*MAX_VOLUME:
            self.close()
            raise ValueError("Snapshot fixity work cap")
        try:
            s=os.fstat(self._fd)
            if not stat.S_ISDIR(s.st_mode):
                raise ValueError("Snapshot directory required")
            self._directory_identity=(s.st_dev,s.st_ino)
            record=dict(manifest_sha256=manifest_sha256,archive_id=archive_id,
                collection_id=parsed["collection_id"],dataset_role=parsed["dataset_role"],
                archive_format=archive["format"],directory=list(self._directory_identity),
                volumes=volumes,scope="synthetic-verity-trial")
            self._record=json.dumps(record,sort_keys=True,separators=(",",":")).encode("ascii")
            self.snapshot_sha256=hashlib.sha256(self._record).hexdigest()
            self._window=Window(self._fd,pins,max_reads=max_reads,max_bytes=max_bytes)
            self._check_all()
        except BaseException:
            self.close()
            raise

    def _active(self):
        if self._fd is None or self.failed or self.finished:
            raise ValueError("Snapshot window inactive")
        s=os.fstat(self._fd)
        if (s.st_dev,s.st_ino)!=self._directory_identity or not stat.S_ISDIR(s.st_mode):
            raise ValueError("Snapshot directory identity mismatch")

    def _check_all(self):
        self._active()
        for pin in self._window.pins:
            fd=os.open(name_for(pin.ordinal),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,
                       dir_fd=self._fd)
            try:
                self._window.verify(fd,pin)
                if self.fixity_bytes+pin.size>self.max_fixity_bytes:
                    raise ValueError("Snapshot fixity work cap")
                # Charge before reading, even if a short read or digest fails.
                self.fixity_bytes+=pin.size
                if stream_digest(fd,pin.size)!=pin.sha256:
                    raise ValueError("Snapshot streamed fixity mismatch")
                self._window.verify(fd,pin)
                self.checks+=1
            finally:
                os.close(fd)

    def record(self):
        return json.loads(self._record)

    def read(self,ordinal,offset,size):
        try:
            self._active()
            return self._window.read(ordinal,offset,size)
        except (OSError,ValueError):
            self.failed=True
            raise

    def finish(self):
        """Final whole-set identity recheck; not durable publication."""
        try:
            self._check_all()
            self.finished=True
            return dict(snapshot_sha256=self.snapshot_sha256,
                        reopens=self._window.reads,logical_bytes=self._window.work,
                        identity_checks=self.checks,fixity_bytes=self.fixity_bytes,
                        scope="synthetic-verity-trial")
        except (OSError,ValueError):
            self.failed=True
            raise

    def close(self):
        if self._fd is not None:
            fd,self._fd=self._fd,None
            os.close(fd)

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.close()
