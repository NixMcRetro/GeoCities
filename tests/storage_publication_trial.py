"""Test-only publication visibility on trusted, bounded synthetic storage.

No production API, untrusted filesystem traversal, power-loss guarantee,
live quota or immutable storage claim. Stage names and job are fixed.
"""
import json
import os
import stat
import sqlite3
from pathlib import Path

from storage_comparison_trial import BACKENDS, canonical, compare, fixture, put, sha, sync_dir, verify

STAGES=("stage-a","stage-b")
PHASES=("partial","staged","prepared","linked","synced")
CAP=4*1024*1024
JOB="synthetic-storage-publication-v1"


def inventory(stage):
    if not stat.S_ISDIR(stage.lstat().st_mode):
        raise ValueError("Expected generated stage directory")
    files=[]
    total=0
    for p in sorted(stage.iterdir()):
        st=p.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:
            raise ValueError("Unexpected stage entry")
        total+=st.st_size
        if len(files)>=128 or total>CAP:
            raise ValueError("Synthetic inventory cap")
        data=p.read_bytes()
        if len(data)!=st.st_size:
            raise ValueError("Stage length changed")
        files.append({"name":p.name,"size":len(data),"sha256":sha(data)})
    return files


def marker(root,backend,stage):
    if backend not in BACKENDS or stage not in STAGES:
        raise ValueError("Fixed synthetic job required")
    rows=fixture()
    files=inventory(root/stage)
    try:
        verify(root/stage,backend,rows)
    except (OSError,sqlite3.Error,KeyError,TypeError,ValueError) as exc:
        raise ValueError("Incomplete or invalid stage") from exc
    return {"job":JOB,"backend":backend,"stage":stage,
        "manifest_sha256":sha(canonical([m for m,_ in rows])),
        "occurrences":len(rows),"files":files}


def publish(root,backend,stage,stop=None):
    if backend not in BACKENDS or stage not in STAGES or stop not in (*PHASES,None):
        raise ValueError("Fixed synthetic job required")
    def checkpoint(phase):
        if stop==phase:
            # Simulate process death, not power loss; no Python cleanup.
            os._exit(71)
    compare(root/stage,backend,fixture(),interrupt_partial=stop=="partial")
    checkpoint("staged")
    record=marker(root,backend,stage)
    candidate=root/(stage+".prepared")
    put(candidate,canonical(record))
    sync_dir(root)
    checkpoint("prepared")
    # Atomic, exclusive same-filesystem marker publication; hard link rather
    # than replacing rename. Candidate is closed/synced, never edited.
    try:
        os.link(candidate,root/"commit.json",follow_symlinks=False)
    except FileExistsError:
        return False
    checkpoint("linked")
    sync_dir(root)
    checkpoint("synced")
    return True


def inspect(root,backend):
    """A missing marker is uncommitted; any invalid marker rejects."""
    if backend not in BACKENDS:
        raise ValueError("Unknown backend")
    p=root/"commit.json"
    try:
        st=p.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(st.st_mode) or not 0<st.st_size<=65536:
        raise ValueError("Invalid commit marker")
    data=p.read_bytes()
    try:
        record=json.loads(data)
        if type(record) is not dict or canonical(record)!=data:
            raise ValueError("Noncanonical commit")
        if record!=marker(root,backend,record.get("stage")):
            raise ValueError("Commit identity or fixity mismatch")
    except (OSError,KeyError,TypeError,UnicodeError,ValueError) as exc:
        raise ValueError("Invalid committed synthetic state") from exc
    return record
