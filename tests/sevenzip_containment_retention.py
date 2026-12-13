"""Synthetic parent-owned evidence retention; not a live containment authority.

The caller supplies a trusted private root and independently retained Anchor
and input pins. A receipt stored beside its candidate is not an independent
anchor. No source archives, backend staging, publication, or cleanup deletion.
"""
import json
import stat

from sevenzip_budget_record import CAP as BUDGET_CAP, canonical, sha
from sevenzip_containment_receipt import Anchor, CAP as RECEIPT_CAP, validate
from sevenzip_parent_validation import MAX_IPC
from storage_comparison_trial import put, sync_dir

SCHEMA = "synthetic-contained-evidence-bundle-v1"
TWO_STAGE_SCHEMA = "synthetic-contained-evidence-bundle-v2"
CAPS = {"receipt.json": RECEIPT_CAP, "budget.json": BUDGET_CAP,
        "decoder.json": MAX_IPC, "diagnostic": MAX_IPC, "status.json": 1024}
COMPLETE = "complete.json"
COMPLETE_CAP = 4096
PREP_CAPS = {"prepare.packet": 65536, "prepare.diagnostic": MAX_IPC,
             "prepare.status.json": 1024}


def caps_for(anchor):
    return CAPS if anchor.preparation_sha256 is None else CAPS | PREP_CAPS


def require(ok):
    if not ok:
        raise ValueError("Invalid retained containment bundle")


def location(root, anchor):
    require(type(anchor) is Anchor)
    require(stat.S_ISDIR(root.lstat().st_mode))
    return root / ("job-" + anchor.job_id)


def completion(anchor, files):
    return canonical(dict(schema=SCHEMA if anchor.preparation_sha256 is None
        else TWO_STAGE_SCHEMA, job_id=anchor.job_id,
        scope="synthetic-model-only", files={
            name: dict(bytes=len(data), sha256=sha(data))
            for name, data in files.items()}))


def retain(root, anchor, receipt, budget, mode, pins, outcome, *, stop=None,
           preparation=None):
    """Validate first, write once, sync, mark complete last. Keep failed attempts."""
    require(type(anchor) is Anchor)
    caps = caps_for(anchor)
    require(stop is None or stop in caps)
    validate(receipt, anchor, budget, mode, pins, outcome, preparation=preparation)
    code, ipc, diagnostic, timed_out = outcome
    require(type(diagnostic) is bytes)
    files = {"receipt.json": receipt, "budget.json": budget,
             "decoder.json": ipc, "diagnostic": diagnostic,
             "status.json": canonical(dict(code=code, timed_out=timed_out))}
    if preparation is not None:
        pcode, packet, pdiagnostic, ptimed_out = preparation
        files |= {"prepare.packet": packet, "prepare.diagnostic": pdiagnostic,
                  "prepare.status.json": canonical(dict(code=pcode, timed_out=ptimed_out))}
    require(set(files) == set(caps) and all(type(data) is bytes and len(data) <= caps[name]
                for name, data in files.items()))
    path = location(root, anchor)
    path.mkdir(mode=0o700)  # Exclusive job namespace; never overwrite or repair.
    sync_dir(root)
    for name, data in files.items():
        put(path/name, data)
        sync_dir(path)
        if stop == name:
            raise RuntimeError("Synthetic interruption during evidence retention")
    put(path/COMPLETE, completion(anchor, files))
    sync_dir(path)
    sync_dir(root)
    return path


def reopen(root, anchor, mode, pins):
    """Reconstruct from retained bytes, not caller-supplied IPC; require external pins."""
    from storage_decoder_publication_trial import checked_read, fingerprint
    try:
        path = location(root, anchor)
        root_identity = fingerprint(root.lstat())
        before = path.lstat()
        require(stat.S_ISDIR(before.st_mode))
        directory_identity = fingerprint(before)
        expected_caps = caps_for(anchor)
        names = set(expected_caps) | {COMPLETE}
        require({p.name for p in path.iterdir()} == names)
        caps = expected_caps | {COMPLETE: COMPLETE_CAP}
        captured = {name: checked_read(path/name, cap) for name, cap in caps.items()}
        files = {name: captured[name][0] for name in expected_caps}
        require(captured[COMPLETE][0] == completion(anchor, files))
        status = json.loads(files["status.json"])
        require(type(status) is dict and set(status) == {"code", "timed_out"}
                and canonical(status) == files["status.json"]
                and type(status["code"]) is int and type(status["timed_out"]) is bool)
        outcome = (status["code"], files["decoder.json"], files["diagnostic"],
                   status["timed_out"])
        preparation = None
        if anchor.preparation_sha256 is not None:
            pstatus = json.loads(files["prepare.status.json"])
            require(type(pstatus) is dict and set(pstatus) == {"code", "timed_out"}
                    and canonical(pstatus) == files["prepare.status.json"]
                    and type(pstatus["code"]) is int and type(pstatus["timed_out"]) is bool)
            preparation = (pstatus["code"], files["prepare.packet"],
                           files["prepare.diagnostic"], pstatus["timed_out"])
        result = validate(files["receipt.json"], anchor, files["budget.json"],
                          mode, pins, outcome, preparation=preparation)
        # Detect changes during semantic replay in the trusted test namespace.
        require(all(checked_read(path/name, cap) == captured[name]
                    for name, cap in caps.items()))
        require({p.name for p in path.iterdir()} == names
                and fingerprint(path.lstat()) == directory_identity
                and fingerprint(root.lstat()) == root_identity)
        return result
    except (OSError, TypeError, KeyError, ValueError, RecursionError) as exc:
        raise ValueError("Invalid retained containment bundle") from exc
