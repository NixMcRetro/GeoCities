"""Fixed synthetic decoder IPC to parent-owned manifest and publication trial."""
import json
import os
import stat
from storage_capture_time_trial import Observation
from storage_resource_time_trial import Response
from storage_manifest_trial import ManifestTrial, Provenance
from storage_comparison_trial import BACKENDS,canonical,sha,put,sync_dir
from storage_temporal_publication_trial import marker,MARKER_CAP
import storage_normalised_trial as normalised
from sevenzip_parent_validation import validate_result,POSITIVE,MAX_IPC
from sevenzip_job_budget import JobBudget
from sevenzip_budget_record import CAP as BUDGET_CAP, for_publication, validate as validate_budget

VERSION="synthetic-decoder-publication-v3"
FORMAT="normalised-cohort-v1"
ATTEMPTS=("attempt-a","attempt-b")
PREPARE_BOUNDARIES=("retained","budget","budget-pin","receipt","partial","payload","staged")
COMMIT_BOUNDARIES=("prepared","linked","synced")
MODES=("solid","disk-multipart","external-encoded","reconstruction")
EXTERNAL_PINS=("6ccda07eef52b9da7523a44669bebf50f2aec16ac99781988954574dabdf761a",
               "a71216ff3d36975c24af9c4fab1c6df818ba11e1ac67e1631a9f33a0a42fa356",226,1)


def trial_from_entries(entries,archive_pin,*,records=None):
    rows=[]; responses=[]; sources=[]
    for i,(name,known,time,kind) in enumerate(entries):
        raw=name.encode("utf-16le").hex()
        if records is None:
            payload=known
        else:
            rec=records[i]
            raw=rec["parsed_raw_utf16le_hex"]
            payload=bytes.fromhex(rec["payload_hex"])
            time=rec["mtime"]
        # Explicit fixture-only locator, not a recovered historical URL.
        # Hash the raw name for a bounded locator, preserving the complete name separately.
        # Equal raw names deliberately share a synthetic lookup identity.
        rows.append(Observation(i,"http://synthetic.invalid/member/"+sha(bytes.fromhex(raw)),raw,
                                time*1000000000,payload,sha(payload),()))
        responses.append(Response(i,None))
        sources.append(Provenance(i,"synthetic:decoder-fixtures","synthetic:7z",
            archive_pin,i,"synthetic:member:"+str(i)+":"+kind,()))
    return ManifestTrial(rows,responses,sources)


def expected_trial(mode,pins):
    # Import fixed fixture expectations only in the trusted parent.
    from test_sevenzip_decoder_trial import expected_entries,hand_parts,input_pins
    if mode not in MODES or mode not in POSITIVE:
        raise ValueError("Fixed positive synthetic fixture required")
    expected_pins=EXTERNAL_PINS if mode=="external-encoded" else input_pins(hand_parts(mode))
    if pins!=expected_pins:
        raise ValueError("Independent source pins mismatch")
    entries=expected_entries(mode)
    return entries,trial_from_entries(entries,pins[0])


def fingerprint(st):
    return (st.st_dev,st.st_ino,st.st_mode,st.st_nlink,st.st_size,
            st.st_mtime_ns,st.st_ctime_ns)


def checked_read(path,cap,*,links=1):
    # Open the leaf once, do not follow links or block on a substituted FIFO.
    # Still assumes a trusted parent namespace; not a dirfd traversal sandbox.
    before=path.lstat()
    if (not stat.S_ISREG(before.st_mode) or before.st_nlink!=links
            or not 0<=before.st_size<=cap):
        raise ValueError("Invalid retained artifact")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
    try:
        expected=fingerprint(before)
        if fingerprint(os.fstat(fd))!=expected:
            raise ValueError("Retained artifact replaced before read")
        data=bytearray()
        while len(data)<before.st_size:
            block=os.read(fd,min(65536,before.st_size-len(data)))
            if not block:
                raise ValueError("Retained artifact short read")
            data.extend(block)
        if (os.read(fd,1) or fingerprint(os.fstat(fd))!=expected
                or fingerprint(path.lstat())!=expected):
            raise ValueError("Retained artifact changed during read")
        return bytes(data),expected
    finally:
        os.close(fd)


def bounded_read(path,cap):
    return checked_read(path,cap)[0]


def derive(mode,pins,ipc,diagnostic,status,budget_pin):
    entries,expected=expected_trial(mode,pins)
    if type(status) is not dict or set(status)!={"code","timed_out"}:
        raise ValueError("Invalid retained status")
    result=validate_result(mode,status["code"],ipc,diagnostic,status["timed_out"],entries,pins)
    actual=trial_from_entries(entries,pins[0],records=result["records"])
    pin=sha(expected.manifest())
    actual.verify(actual.manifest(),pin)
    # Keep actual decoder identity and every raw name, member kind, CRC and
    # source pin; the storage schema alone does not encode all decoder fields.
    receipt=canonical(dict(schema=VERSION,mode=mode,archive_sha256=pins[0],
        source_manifest_sha256=pins[1],input_bytes=pins[2],volume_count=pins[3],
        storage_manifest_sha256=pin,decoder_ipc_sha256=sha(ipc),
        resource_budget_sha256=budget_pin,
        records=[{k:v for k,v in r.items() if k!="payload_hex"} for r in result["records"]],
        native_exact_header=result["native_exact_header"],
        snapshot_rechecked=result["snapshot_rechecked"]))
    return actual,expected,pin,receipt


def prepare(root,backend,name,mode,pins,outcome,budget,*,stop=None,crash=False):
    if (name not in ATTEMPTS or backend not in BACKENDS or type(crash) is not bool
            or stop not in (None,*PREPARE_BOUNDARIES) or stop in ("partial","payload") and not crash):
        raise ValueError("Fixed synthetic attempt required")
    if type(budget) is not JobBudget:
        raise ValueError("Parent job ledger required")
    code,ipc,diagnostic,timed_out=outcome
    if (type(ipc) is not bytes or len(ipc)>MAX_IPC or type(diagnostic) is not bytes
            or len(diagnostic)>MAX_IPC or type(code) is not int or type(timed_out) is not bool):
        raise ValueError("Bounded decoder IPC required")
    attempt=root/name
    attempt.mkdir()
    # Retain bounded failed or partial IPC in the isolated attempt namespace.
    put(attempt/"decoder.json",ipc)
    put(attempt/"diagnostic",diagnostic)
    status=dict(code=code,timed_out=timed_out)
    put(attempt/"status.json",canonical(status))
    sync_dir(attempt); sync_dir(root)
    if stop=="retained":
        if crash:
            os._exit(71)
        raise RuntimeError("Synthetic interruption after IPC retention")
    budget_data=for_publication(budget,mode,pins,outcome)
    budget_pin=sha(budget_data)
    actual,expected,pin,receipt=derive(mode,pins,ipc,diagnostic,status,budget_pin)
    put(attempt/"budget.json",budget_data)
    sync_dir(attempt)
    if stop=="budget":
        if crash:
            os._exit(71)
        raise RuntimeError("Synthetic interruption after budget record")
    # Separate parent-owned pin, not derived from the candidate or its marker.
    # This is a trusted synthetic namespace, not tamper-proof external storage.
    put(root/(name+".budget-pin"),budget_pin.encode("ascii"))
    sync_dir(root)
    if stop=="budget-pin":
        if crash:
            os._exit(71)
        raise RuntimeError("Synthetic interruption after independent budget pin")
    put(attempt/"receipt.json",receipt)
    sync_dir(attempt)
    if stop=="receipt":
        if crash:
            os._exit(71)
        raise RuntimeError("Synthetic interruption after receipt")
    normalised.stage(attempt/"stage-a",backend,actual,pin,compact_index=True,
                     stop=stop if stop in ("partial","payload") else None)
    sync_dir(attempt)
    if stop=="staged":
        if crash:
            os._exit(71)
        raise RuntimeError("Synthetic interruption after stage")
    return pin


def candidate(root,backend,name,mode,pins):
    if name not in ATTEMPTS or backend not in BACKENDS:
        raise ValueError("Invalid synthetic attempt")
    attempt=root/name
    try:
        if not stat.S_ISDIR(attempt.lstat().st_mode):
            raise ValueError("Invalid attempt directory")
        if {p.name for p in attempt.iterdir()}!={"decoder.json","diagnostic","status.json","budget.json","receipt.json","stage-a"}:
            raise ValueError("Incomplete or unexpected attempt artifacts")
        ipc=bounded_read(attempt/"decoder.json",MAX_IPC)
        diagnostic=bounded_read(attempt/"diagnostic",MAX_IPC)
        status_bytes=bounded_read(attempt/"status.json",1024)
        status=json.loads(status_bytes)
        if canonical(status)!=status_bytes:
            raise ValueError("Noncanonical status")
        if type(status) is not dict or set(status)!={"code","timed_out"}:
            raise ValueError("Invalid retained status")
        budget_pin=bounded_read(root/(name+".budget-pin"),64).decode("ascii")
        budget_data=bounded_read(attempt/"budget.json",BUDGET_CAP)
        validate_budget(budget_data,budget_pin,mode,pins,
                        (status["code"],ipc,diagnostic,status["timed_out"]))
        actual,expected,pin,receipt=derive(mode,pins,ipc,diagnostic,status,budget_pin)
        if bounded_read(attempt/"receipt.json",MAX_IPC)!=receipt:
            raise ValueError("Decoder receipt mismatch")
        stage_record=marker(attempt,backend,"stage-a",expected,pin,format=FORMAT)
        return dict(schema=VERSION,attempt=name,backend=backend,mode=mode,
            source_manifest_sha256=pins[1],archive_sha256=pins[0],receipt_sha256=sha(receipt),
            ipc_sha256=sha(ipc),status_sha256=sha(status_bytes),diagnostic_sha256=sha(diagnostic),
            resource_budget_sha256=budget_pin,
            storage=stage_record)
    except (OSError,TypeError,KeyError,ValueError) as exc:
        raise ValueError("Invalid retained decoder attempt") from exc


def commit(root,backend,name,mode,pins,*,stop=None):
    if stop not in (None,*COMMIT_BOUNDARIES):
        raise ValueError("Invalid synthetic commit boundary")
    data=canonical(candidate(root,backend,name,mode,pins))
    if len(data)>MARKER_CAP:
        raise ValueError("Marker cap")
    prepared=root/(name+".prepared")
    put(prepared,data)
    sync_dir(root)
    if stop=="prepared":
        os._exit(71)
    try:
        os.link(prepared,root/"commit.json",follow_symlinks=False)
    except FileExistsError:
        return False
    if stop=="linked":
        os._exit(71)
    sync_dir(root)
    if stop=="synced":
        os._exit(71)
    return True


def inspect(root,backend,mode,pins):
    p=root/"commit.json"
    try:
        st=p.lstat()
    except FileNotFoundError:
        return None
    try:
        data,identity=checked_read(p,MARKER_CAP,links=2)
        if not data or fingerprint(st)!=identity:
            raise ValueError("Invalid decoder publication marker")
        record=json.loads(data)
        if (type(record) is not dict or canonical(record)!=data
                or record.get("attempt") not in ATTEMPTS):
            raise ValueError("Invalid decoder marker record")
        prepared=root/(record["attempt"]+".prepared")
        if checked_read(prepared,MARKER_CAP,links=2)!=(data,identity):
            raise ValueError("Publication link identity mismatch")
        if record!=candidate(root,backend,record["attempt"],mode,pins):
            raise ValueError("Decoder publication identity mismatch")
        # Recheck both names after semantic verification. A copied marker,
        # missing prepared link, or changed winner must not be accepted.
        if (checked_read(p,MARKER_CAP,links=2)!=(data,identity)
                or checked_read(prepared,MARKER_CAP,links=2)!=(data,identity)):
            raise ValueError("Publication marker changed during verification")
        return record
    except (OSError,TypeError,KeyError,ValueError,RecursionError) as exc:
        raise ValueError("Invalid committed decoder state") from exc


def contained_preflight(operation, backend, data, anchor, budget_data, mode, pins, outcome, *,
                        preparation=None):
    """Separate strict boundary: model validation cannot authorise publication.

    Legacy prepare/commit/inspect above remain synthetic test interfaces only.
    This entrypoint performs no staging, commit, reopen or filesystem mutation.
    """
    from sevenzip_containment_receipt import validate
    from sevenzip_containment_model import require_live_containment
    if operation not in ("prepare", "commit", "inspect") or backend not in BACKENDS:
        raise ValueError("Invalid contained publication operation")
    validate(data, anchor, budget_data, mode, pins, outcome, preparation=preparation)
    require_live_containment()
    raise RuntimeError("No contained publication implementation")


def contained_retained_preflight(operation, backend, root, anchor, mode, pins):
    """Reopen parent-owned synthetic evidence, then refuse all live publication."""
    from sevenzip_containment_retention import reopen
    from sevenzip_containment_model import require_live_containment
    if operation not in ("prepare", "commit", "inspect") or backend not in BACKENDS:
        raise ValueError("Invalid contained publication operation")
    reopen(root, anchor, mode, pins)
    require_live_containment()
    raise RuntimeError("No contained publication implementation")
