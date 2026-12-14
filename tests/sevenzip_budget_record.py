"""Parent-observed, bounded synthetic decoder job evidence; not attestation."""
import hashlib
import json
import math
import re
import uuid

CAP=8192
LIMITS=dict(max_wall=25,max_cpu=6,max_ipc=196608,max_scratch=262144,
            max_allocated=1048576,max_packet=65536)
SCHEMA="synthetic-parent-job-budget-v1"


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),
                      allow_nan=False).encode("ascii")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok):
    if not ok:
        raise ValueError("Invalid parent resource-budget record")


def identity(mode,pins,outcome):
    code,ipc,diagnostic,timed_out=outcome
    archive,manifest,size,volumes=pins
    return dict(mode=mode,archive_sha256=archive,source_manifest_sha256=manifest,
                input_bytes=size,volume_count=volumes,decoder_ipc_sha256=sha(ipc),
                diagnostic_sha256=sha(diagnostic),code=code,timed_out=timed_out)


def observe(budget,mode,pins,outcome):
    """Called by the launching parent, not by a publication caller."""
    require(budget._observation is None)
    budget._observation=canonical(dict(schema=SCHEMA,job_id=uuid.uuid4().hex,
        identity=identity(mode,pins,outcome),
        limits={k:getattr(budget,k) for k in LIMITS},accounting=budget.report()))
    budget._observed_outcome=outcome


def number(value,cap):
    return type(value) in (int,float) and 0<=value<=cap and math.isfinite(value)


def integer(value,cap):
    return type(value) is int and 0<=value<=cap


def validate(data,pin,mode,pins,outcome):
    """Check independently retained parent pin AND strict semantics on reopen."""
    require(type(data) is bytes and 0<len(data)<=CAP and sha(data)==pin)
    try:
        record=json.loads(data)
        require(canonical(record)==data and type(record) is dict and
                set(record)=={"schema","job_id","identity","limits","accounting"})
        require(record["schema"]==SCHEMA and type(record["job_id"]) is str and
                re.fullmatch("[0-9a-f]{32}",record["job_id"]) is not None)
        expected=identity(mode,pins,outcome)
        require(canonical(record["identity"])==canonical(expected) and
                type(expected["code"]) is int and expected["code"]==0 and
                expected["timed_out"] is False and outcome[2]==b"")
        require(mode in ("solid","disk-multipart","external-encoded","reconstruction"))
        limits=record["limits"]
        require(type(limits) is dict and set(limits)==set(LIMITS))
        for key,cap in LIMITS.items():
            value=limits[key]
            require((number(value,cap) if key in ("max_wall","max_cpu")
                     else integer(value,cap)) and value>0)
        report=record["accounting"]
        require(type(report) is dict and set(report)=={"scope","wall_seconds",
                "cpu_seconds","ipc_bytes","scratch_bytes","allocated_bytes",
                "packet_bytes","stages","failed","kernel_aggregate_quota"})
        require(report["scope"]=="serial-synthetic-post-stage" and
                report["failed"] is False and report["kernel_aggregate_quota"] is False)
        require(number(report["wall_seconds"],limits["max_wall"]) and
                report["wall_seconds"]<limits["max_wall"])
        stages=report["stages"]
        names=["prepare","decode"] if mode.startswith("external-") else ["decode"]
        require(type(stages) is list and len(stages)==len(names))
        for stage,name in zip(stages,names):
            require(type(stage) is dict and set(stage)=={"stage","cpu_seconds",
                "ipc_bytes","ipc_allocated_bytes","scratch_bytes",
                "scratch_allocated_bytes","scratch_entries"} and stage["stage"]==name)
            require(number(stage["cpu_seconds"],limits["max_cpu"]))
            for key,cap in (("ipc_bytes",limits["max_ipc"]),
                            ("ipc_allocated_bytes",limits["max_allocated"]),
                            ("scratch_bytes",limits["max_scratch"]),
                            ("scratch_allocated_bytes",limits["max_allocated"]),
                            ("scratch_entries",128)):
                require(integer(stage[key],cap))
        packet=8+4*pins[3]+pins[2]
        require(integer(report["packet_bytes"],limits["max_packet"]) and
                report["packet_bytes"]==packet)
        if len(stages)==2:
            require(stages[0]["ipc_bytes"]==packet)
        require(stages[-1]["ipc_bytes"]==len(outcome[1])+len(outcome[2]))
        totals=dict(cpu_seconds=sum(s["cpu_seconds"] for s in stages),
                    ipc_bytes=sum(s["ipc_bytes"] for s in stages),
                    scratch_bytes=sum(s["scratch_bytes"] for s in stages),
                    allocated_bytes=sum(s["scratch_allocated_bytes"]+
                                        s["ipc_allocated_bytes"] for s in stages))
        for field,limit in (("cpu_seconds","max_cpu"),("ipc_bytes","max_ipc"),
                ("scratch_bytes","max_scratch"),("allocated_bytes","max_allocated")):
            value=report[field]
            require((number(value,limits[limit]) if field=="cpu_seconds"
                     else integer(value,limits[limit])) and value==totals[field])
        return record
    except (TypeError,KeyError,ValueError,OverflowError,RecursionError) as exc:
        raise ValueError("Invalid parent resource-budget record") from exc


def for_publication(budget,mode,pins,outcome):
    budget.finish(external=mode.startswith("external-"))
    require(budget._observed_outcome is outcome and
            type(budget._observation) is bytes)
    data=budget._observation
    record=validate(data,sha(data),mode,pins,outcome)
    # Do not let changed live stage counters or limits replace the frozen observation.
    current=budget.report()
    current["wall_seconds"]=record["accounting"]["wall_seconds"]
    require(canonical(current)==canonical(record["accounting"]) and
            canonical({k:getattr(budget,k) for k in LIMITS})==canonical(record["limits"]))
    return data
