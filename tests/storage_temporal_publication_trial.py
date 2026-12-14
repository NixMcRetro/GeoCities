"""Test-only canonical temporal publication marker on a trusted filesystem."""
import json
import os
import sqlite3
import stat

from storage_comparison_trial import BACKENDS, canonical, put, sha, sync_dir
from storage_manifest_trial import stage, verify_stage
import storage_normalised_trial as normalised

STAGES = ("stage-a", "stage-b")
PHASES = ("partial", "payload", "staged", "prepared", "linked", "synced")
MAX_FILES = 256
MAX_BYTES = 16 * 1024 * 1024
MARKER_CAP = 128 * 1024
FORMATS = ("full-v1","normalised-cohort-v1")


def inventory(root, backend, trial, *, format="full-v1"):
    """Fixed generated directory layout; no archive-supplied paths."""
    if not stat.S_ISDIR(root.lstat().st_mode):
        raise ValueError("Invalid stage directory")
    if format not in FORMATS:
        raise ValueError("Unknown synthetic stage format")
    manifest_name="manifest.json" if format=="full-v1" else "normalised.json"
    if {p.name for p in root.iterdir()} != {manifest_name,"payload","temporal"}:
        raise ValueError("Unexpected stage namespace")
    dirs = {"payload":root/"payload", "temporal":root/"temporal"}
    expected = {"temporal":{"captures.sqlite","manifest.sha256"}}
    expected["payload"] = (
        {"shard-0.sqlite","shard-1.sqlite"} if backend=="sqlite-shards" else
        {"objects","index.json"} if backend in ("packed","warc") else
        {"index.json", *("object-%06d"%i for i in trial.index.rows)})
    paths = [(manifest_name,root/manifest_name)]
    for name,d in dirs.items():
        if not stat.S_ISDIR(d.lstat().st_mode):
            raise ValueError("Invalid generated directory")
        if {p.name for p in d.iterdir()} != expected[name]:
            raise ValueError("Unexpected or missing stage artifact")
        paths.extend((name+"/"+p.name,p) for p in d.iterdir())
    if len(paths)>MAX_FILES:
        raise ValueError("File count cap")
    files=[]
    total=0
    for name,p in sorted(paths):
        st=p.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:
            raise ValueError("Invalid generated file")
        total+=st.st_size
        if total>MAX_BYTES:
            raise ValueError("Stage byte cap")
        data=p.read_bytes()
        if len(data)!=st.st_size:
            raise ValueError("Stage length changed")
        files.append(dict(name=name,size=len(data),sha256=sha(data)))
    return files


def marker(root, backend, name, trial, pin, *, format="full-v1"):
    if backend not in BACKENDS or name not in STAGES:
        raise ValueError("Fixed synthetic stage required")
    # Validate bounded namespace before the existing backend readers open it.
    try:
        files=inventory(root/name,backend,trial,format=format)
        if format=="full-v1":
            verify_stage(root/name,backend,trial,pin)
        else:
            normalised.verify_stage(root/name,backend,trial,pin,compact_index=True)
        if files!=inventory(root/name,backend,trial,format=format):
            raise ValueError("Stage changed during validation")
    except (OSError,sqlite3.Error,KeyError,TypeError,ValueError) as exc:
        raise ValueError("Invalid temporal stage") from exc
    schema=("synthetic-temporal-publication-v1" if format=="full-v1" else
            "synthetic-normalised-cohort-publication-v1")
    return dict(schema=schema,backend=backend,stage=name,
                manifest_sha256=pin,occurrences=len(trial.index.rows),files=files)


def publish(root,backend,name,trial,pin,stop=None,*,format="full-v1"):
    if backend not in BACKENDS or name not in STAGES or stop not in (*PHASES,None):
        raise ValueError("Fixed synthetic publication required")
    def checkpoint(phase):
        if stop==phase:
            os._exit(71)
    stage_stop=stop if stop in ("partial","payload") else None
    if format=="full-v1":
        stage(root/name,backend,trial,pin,stop=stage_stop)
    elif format=="normalised-cohort-v1":
        normalised.stage(root/name,backend,trial,pin,compact_index=True,stop=stage_stop)
    else:
        raise ValueError("Unknown synthetic stage format")
    checkpoint("staged")
    data=canonical(marker(root,backend,name,trial,pin,format=format))
    if len(data)>MARKER_CAP:
        raise ValueError("Marker cap")
    candidate=root/(name+".prepared")
    put(candidate,data)
    sync_dir(root)
    checkpoint("prepared")
    try:
        os.link(candidate,root/"commit.json",follow_symlinks=False)
    except FileExistsError:
        return False
    checkpoint("linked")
    sync_dir(root)
    checkpoint("synced")
    return True


def inspect(root,backend,trial,pin,*,format="full-v1"):
    if backend not in BACKENDS or format not in FORMATS:
        raise ValueError("Unknown backend or stage format")
    p=root/"commit.json"
    try:
        st=p.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(st.st_mode) or not 0<st.st_size<=MARKER_CAP:
        raise ValueError("Invalid marker file")
    data=p.read_bytes()
    try:
        record=json.loads(data)
        if type(record) is not dict or canonical(record)!=data:
            raise ValueError("Noncanonical marker")
        if record!=marker(root,backend,record.get("stage"),trial,pin,format=format):
            raise ValueError("Marker identity mismatch")
    except (OSError,UnicodeError,TypeError,KeyError,ValueError) as exc:
        raise ValueError("Invalid committed temporal state") from exc
    return record
