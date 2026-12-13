"""Synthetic digest-addressed revision retention in a trusted temporary namespace.

Exclusive publication visibility, not immutable storage or power-loss proof.
"""
import json
import os
import re
import stat
from storage_comparison_trial import canonical, sha, put, sync_dir
from storage_recursive_reconstruction_trial import verify, VERSION, MAX_MANIFEST

MAX_REVISIONS=8
MAX_STAGES=16


def valid_pin(pin):
    if type(pin) is not str or not re.fullmatch("[0-9a-f]{64}",pin):
        raise ValueError("Invalid revision pin")
    return pin


def read_file(path,pin):
    valid_pin(pin)
    try:
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    except OSError as exc:
        raise ValueError("Revision unavailable") from exc
    with os.fdopen(fd,"rb") as f:
        before=os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or not 0<before.st_size<=MAX_MANIFEST:
            raise ValueError("Invalid revision file or size")
        data=f.read(MAX_MANIFEST+1)
        after=os.fstat(f.fileno())
    if (len(data)!=before.st_size or sha(data)!=pin or
            (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)):
        raise ValueError("Revision bytes or identity changed")
    return data


def metadata(data):
    try:
        obj=json.loads(data)
        if (type(obj) is not dict or obj.get("schema")!=VERSION
                or canonical(obj)!=data):
            raise ValueError("Invalid canonical revision")
        roots=[r for r in obj["reports"] if r["ordinal"]==obj["root"]]
        if len(roots)!=1:
            raise ValueError("Missing root report")
        root=roots[0]
        prev=obj["previous_manifest_sha256"]
        if prev is not None:
            valid_pin(prev)
        identity=(obj["requested"],root["document_url"],root["payload_sha256"],obj["policy"])
        return prev,identity
    except (KeyError,TypeError,UnicodeError,RecursionError) as exc:
        raise ValueError("Invalid revision record") from exc


class RevisionStore:
    def __init__(self,root,*,create=False):
        self.root=root
        self.stages=root/"stages"
        self.visible=root/"revisions"
        if create:
            root.mkdir()
            self.stages.mkdir()
            self.visible.mkdir()
            sync_dir(root)
            sync_dir(root.parent)
        if (root.is_symlink() or not root.is_dir()
                or any(p.is_symlink() or not p.is_dir() for p in (self.stages,self.visible))
                or {p.name for p in root.iterdir()}!={"stages","revisions"}):
            raise ValueError("Expected trusted revision namespace")

    def read(self,pin):
        return read_file(self.visible/(valid_pin(pin)+".json"),pin)

    def chain(self,pin):
        seen=set()
        records=[]
        identity=None
        while pin is not None:
            if len(records)>=MAX_REVISIONS or pin in seen:
                raise ValueError("Revision chain cap or loop")
            seen.add(pin)
            data=self.read(pin)
            prev,current=metadata(data)
            if identity is not None and current!=identity:
                raise ValueError("Revision root, policy or requested date mismatch")
            identity=current
            records.append((pin,data))
            pin=prev
        return tuple(records)

    def publish(self,slot,data,expected_pin,*args,interrupt=False,**kwargs):
        if type(slot) is not int or not 0<=slot<MAX_STAGES or type(interrupt) is not bool:
            raise ValueError("Invalid synthetic stage")
        valid_pin(expected_pin)
        # Independent expected canonical plan, never a digest alone.
        verify(data,expected_pin,*args,**kwargs)
        previous,identity=metadata(data)
        if previous is not None:
            history=self.chain(previous)
            if len(history)>=MAX_REVISIONS or metadata(history[0][1])[1]!=identity:
                raise ValueError("Invalid predecessor or chain cap")
        if len(list(self.visible.iterdir()))>=MAX_REVISIONS:
            raise ValueError("Revision namespace cap")
        stage=self.stages/("stage-%02d.json"%slot)
        destination=self.visible/(expected_pin+".json")
        put(stage,data)
        sync_dir(self.stages)
        if read_file(stage,expected_pin)!=data:
            raise ValueError("Staged revision mismatch")
        if interrupt:
            raise RuntimeError("Synthetic interruption before publication")
        # Hard link is same-filesystem and exclusive. Both names remain retained.
        os.link(stage,destination,follow_symlinks=False)
        sync_dir(self.visible)
        if self.read(expected_pin)!=data:
            raise ValueError("Published revision mismatch")
        return expected_pin
