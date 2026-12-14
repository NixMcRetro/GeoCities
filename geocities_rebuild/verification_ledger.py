"""Bounded synthetic verification ledger; latest observations, not live certification."""
import fcntl
import hashlib
import json
import os
import stat

from .source_inventory import directory, volume_identity, FILE_FLAGS
from .source_manifest import parse_manifest, verify_claim, _id, _path, _pairs, _digest
from .verification_batch import MAX_BATCH_BYTES, MAX_BATCH_VOLUMES
from .reviewed_manifest import canonical

MATCH = {"sha256_match", "legacy_md5_match"}
STATUSES = {"deferred", "missing", "failed", "observed_only", "fresh", "cached"}
MAX_STATE = 32 * 1024 * 1024
FINAL, PENDING = "ledger.json", ".ledger-pending"
MAX_COUNTER = (1 << 63) - 1


def _read(fd, name, cap):
    try:
        f = os.open(name, FILE_FLAGS, dir_fd=fd)
    except FileNotFoundError:
        return None
    with os.fdopen(f, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > cap:
            raise ValueError("Unsafe or oversized ledger file")
        data = stream.read(cap+1)
        if len(data) > cap:
            raise ValueError("Ledger file exceeds cap")
        return data


def _encode(state):
    return canonical({"state":state, "sha256":hashlib.sha256(canonical(state)).hexdigest()})


def _validate(raw, binding, volumes):
    try:
        envelope = json.loads(raw, object_pairs_hook=_pairs)
        state = envelope["state"]
        if raw != _encode(state) or set(state) != {"binding","rows","reserved","batches"}:
            raise ValueError("Malformed ledger envelope")
        if state["binding"] != binding or not isinstance(state["rows"], dict):
            raise ValueError("Ledger binding mismatch")
        for n in (state["reserved"], state["batches"]):
            if type(n) is not int or not 0 <= n <= MAX_COUNTER:
                raise ValueError("Invalid ledger counter")
        for k, row in state["rows"].items():
            i = int(k)
            if str(i) != k or not 0 <= i < len(volumes):
                raise ValueError("Invalid ledger index")
            if set(row) != {"status","attempts","identity","sha256","md5","match"}:
                raise ValueError("Invalid ledger row")
            if row["status"] not in STATUSES or type(row["attempts"]) is not int or not 1 <= row["attempts"] <= state["batches"]:
                raise ValueError("Invalid observation")
            if row["status"] in ("fresh","cached"):
                v = volumes[i]
                ident = row["identity"]
                _digest(row["sha256"],64)
                _digest(row["md5"],32,optional=True)
                if (not isinstance(ident,list) or len(ident)!=7
                        or any(type(n) is not int for n in ident)
                        or ident[:2] != binding["root"] or ident[4] != v["size"]
                        or row["match"] != ("sha256_match" if v["sha256"] else "legacy_md5_match")
                        or not (v["sha256"] or v["md5"])
                        or (v["sha256"] and row["sha256"] != v["sha256"])
                        or row["md5"] != v["md5"]):
                    raise ValueError("Cached observation disagrees with claim")
            elif any(row[x] is not None for x in ("identity","sha256","md5","match")):
                raise ValueError("Unexpected nonmatch evidence")
        return state
    except (TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError) as exc:
        raise ValueError("Malformed ledger state") from exc


def run_ledger(data, source, workspace, *, manifest_sha256, snapshot_id,
               indices=None, reuse=False, max_volumes=32, max_bytes=64*1024*1024,
               per_volume_bytes=64*1024*1024, state_bytes=MAX_STATE):
    """Commit one bounded batch atomically, retry only explicitly selected rows.

    Fresh by default. reuse=True requires caller-validated immutable snapshot.
    Dedicated private workspace holds only final and fixed pending ledger files;
    logical state limit includes a reservation for both copies. No separate
    per-volume checkpoint files are produced. Interrupted batches repeat.
    """
    parsed = parse_manifest(data)
    if parsed["manifest_sha256"] != manifest_sha256:
        raise ValueError("Manifest pin mismatch")
    _id(snapshot_id)
    if (type(reuse) is not bool or type(max_volumes) is not int or not 1 <= max_volumes <= MAX_BATCH_VOLUMES
            or type(max_bytes) is not int or not 1 <= max_bytes <= MAX_BATCH_BYTES
            or type(per_volume_bytes) is not int or not 0 <= per_volume_bytes <= MAX_BATCH_BYTES
            or type(state_bytes) is not int or not 1024 <= state_bytes <= MAX_STATE):
        raise ValueError("Invalid ledger limits")
    volumes = [v for a in parsed["claims"]["archives"] for v in a["volumes"]]
    src, work = map(os.path.abspath, (os.fsdecode(source), os.fsdecode(workspace)))
    if os.path.commonpath((src,work)) in (src,work):
        raise ValueError("Source and workspace must be disjoint")
    with directory(src) as root, directory(work) as fd:
        s, w = os.fstat(root), os.fstat(fd)
        if w.st_uid != os.geteuid() or stat.S_IMODE(w.st_mode)&0o077 or (s.st_dev,s.st_ino)==(w.st_dev,w.st_ino):
            raise ValueError("Unsafe ledger workspace")
        binding = {"version":1,"manifest_sha256":manifest_sha256,
                   "snapshot_id":snapshot_id,"root":[s.st_dev,s.st_ino]}
        fcntl.flock(fd,fcntl.LOCK_EX)
        cap = state_bytes//2
        # Refuse unknown files; do not silently prune other checkpoints.
        with os.scandir(fd) as entries:
            for entry in entries:
                if entry.name not in (FINAL,PENDING):
                    raise ValueError("Ledger requires dedicated workspace")
        raw = _read(fd,FINAL,cap)
        state = _validate(raw,binding,volumes) if raw is not None else {
            "binding":binding,"rows":{},"reserved":0,"batches":0}
        # Only a known, inert temporary publication is discarded on restart.
        if _read(fd,PENDING,cap) is not None:
            os.unlink(PENDING,dir_fd=fd)
            os.fsync(fd)
        if indices is None:
            indices = [i for i in range(len(volumes)) if str(i) not in state["rows"]][:max_volumes]
        if (not isinstance(indices,(list,tuple)) or len(indices)>max_volumes
                or any(type(i) is not int or not 0<=i<len(volumes) for i in indices)
                or len(set(indices))!=len(indices)):
            raise ValueError("Invalid explicit ledger indices")
        # Conservative preflight before source reads; includes old/new copies.
        if len(_encode(state))+1024*len(indices)+64 > cap:
            raise ValueError("Ledger storage reservation exceeds cap")
        reserved, processed = 0, []
        for i in indices:
            v = volumes[i]
            old = state["rows"].get(str(i))
            row = {"status":"deferred","attempts":(old["attempts"] if old else 0)+1,
                   "identity":None,"sha256":None,"md5":None,"match":None}
            if v["size"] <= per_volume_bytes and v["size"]+1 <= max_bytes-reserved:
                reserved += v["size"]+1
                path = _path(v["path_b64"])
                identity = None
                try:
                    identity = volume_identity(src,path)
                except (OSError,ValueError):
                    pass
                if (reuse and old and old["status"] in ("fresh","cached") and
                        identity == old["identity"] and volume_identity(src,path)==identity):
                    row = dict(old,status="cached",attempts=row["attempts"])
                else:
                    result = verify_claim(data,src,path,byte_limit=v["size"])
                    status = result["status"]
                    if status in MATCH:
                        if (result["source_identity"] != identity or
                                volume_identity(src,path)!=identity or identity[:2]!=binding["root"]):
                            raise ValueError("Source changed during verification")
                        row.update(status="fresh",identity=identity,sha256=result["sha256"],
                                   md5=result["md5"],match=status)
                    else:
                        row["status"] = status if status in ("missing","observed_only") else "failed"
            state["rows"][str(i)] = row
            processed.append(i)
        if processed:
            state["batches"] += 1
            state["reserved"] += reserved
            blob = _encode(state)
            if len(blob)>cap:
                raise ValueError("Ledger exceeds storage cap")
            _validate(blob,binding,volumes)
            out = os.open(PENDING,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
            with os.fdopen(out,"wb") as stream:
                stream.write(blob)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(PENDING,FINAL,src_dir_fd=fd,dst_dir_fd=fd)
            os.fsync(fd)
        counts = {k:0 for k in sorted(STATUSES)}
        for row in state["rows"].values():
            counts[row["status"]] += 1
        counts["unattempted"] = len(volumes)-len(state["rows"])
        return {"binding":binding,"counts":counts,"rows":state["rows"],
                "processed":processed,"reserved_read_bytes":reserved,
                "committed_reserved_bytes":state["reserved"],"committed_batches":state["batches"],
                "logical_state_bytes":len(_encode(state)) if processed or raw is not None else 0,
                "state_budget_bytes":state_bytes,"all_claims_verified":False,
                "provenance_verified":False}
