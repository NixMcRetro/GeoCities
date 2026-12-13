"""Versioned synthetic containment receipt, never live publication authority.

The trusted test parent holds the expected receipt and budget pins separately.
The transcript is hypothetical, not an attestation or kernel observation.
"""
from dataclasses import dataclass, asdict
import json
import re

from sevenzip_budget_record import canonical, sha, identity, validate as validate_budget
from sevenzip_containment_evidence import GroupIdentity
from sevenzip_containment_lifecycle import Lifecycle, MODEL
from sevenzip_parent_validation import validate_result
from sevenzip_input_packet import pack_parts, unpack_parts

SCHEMA = "synthetic-contained-decoder-receipt-v1"
TWO_STAGE_SCHEMA = "synthetic-contained-decoder-receipt-v2"
EXTERNAL_PINS = ("6ccda07eef52b9da7523a44669bebf50f2aec16ac99781988954574dabdf761a",
    "a71216ff3d36975c24af9c4fab1c6df818ba11e1ac67e1631a9f33a0a42fa356", 226, 1)
CAP = 65536


def require(ok):
    if not ok:
        raise ValueError("Invalid synthetic containment receipt")


def digest(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


@dataclass(frozen=True)
class Anchor:
    job_id: str
    group: GroupIdentity
    receipt_sha256: str
    budget_sha256: str
    preparation_sha256: str | None = None

    def __post_init__(self):
        require(type(self.job_id) is str and re.fullmatch("[0-9a-f]{32}", self.job_id)
                is not None and type(self.group) is GroupIdentity
                and digest(self.receipt_sha256) and digest(self.budget_sha256)
                and (self.preparation_sha256 is None or digest(self.preparation_sha256)))


def group(value):
    require(type(value) is dict and set(value) == {"mount_id", "device", "inode"})
    return GroupIdentity(**value)


def replay(trace, expected, *, two_stage=False):
    require(type(trace) is list and 5 <= len(trace) <= 16)
    require(all(type(e) is dict and set(e) == {"op", "args"} and
                type(e["args"]) is dict and type(e["op"]) is str for e in trace))
    ops = [e["op"] for e in trace]
    require(type(two_stage) is bool)
    stage = r" begin(?: observe)* end"
    require(re.fullmatch("configure arm" + stage * (2 if two_stage else 1) +
                         " finish", " ".join(ops)) is not None)
    j = Lifecycle(expected, external=two_stage)
    actions = dict(configure=j.configure, arm=j.arm, begin=j.begin,
                   observe=j.observe, end=j.end, finish=j.finish)
    for event in trace:
        op = event["op"]
        args = dict(event["args"])
        if op != "arm":
            for field in ("before", "after"):
                args[field] = group(args[field])
            records = args["records"]
            require(type(records) is dict and all(type(v) is str and len(v) <= 4096
                                                for v in records.values()))
            args["records"] = {k: v.encode("ascii") for k, v in records.items()}
        if op == "configure":
            require(args["controllers"] == ["cpu", "memory", "pids"])
        result = actions[op](**args)
        require(result == ("accepted-model-only" if op == "finish" else MODEL))
    require(j.completed == (2 if two_stage else 1) and j.state == "accepted-model-only")
    return asdict(j.gate.last)


def preparation_identity(mode, pins, preparation):
    """Bind actual fixed synthetic preparation IPC, not a claim of containment."""
    from test_sevenzip_decoder_trial import input_pins
    require(mode == "external-encoded" and pins == EXTERNAL_PINS)
    require(type(preparation) is tuple and len(preparation) == 4)
    code, packet, diagnostic, timed_out = preparation
    require(type(code) is int and code == 0 and timed_out is False
            and type(diagnostic) is bytes and diagnostic == b""
            and type(packet) is bytes)
    parts = unpack_parts(packet)
    require(pack_parts(parts) == packet and input_pins(parts) == EXTERNAL_PINS)
    return dict(code=code, timed_out=timed_out, bytes=len(packet),
                packet_sha256=sha(packet), diagnostic_sha256=sha(diagnostic))


def record(job_id, expected_group, budget_pin, mode, pins, outcome, trace, *,
           preparation=None):
    """Build a hypothetical record; validation is separate and mandatory."""
    from test_sevenzip_decoder_trial import hand_parts
    require(type(expected_group) is GroupIdentity)
    if preparation is None:
        require(mode == "solid")
        packet_pin = sha(pack_parts(hand_parts(mode)))
        extra = {}
    else:
        prep = preparation_identity(mode, pins, preparation)
        packet_pin = prep["packet_sha256"]
        extra = {"preparation": prep}
    return canonical(dict(schema=SCHEMA if preparation is None else TWO_STAGE_SCHEMA,
        scope="synthetic-model-only", job_id=job_id,
        group=asdict(expected_group), budget_sha256=budget_pin,
        identity=identity(mode, pins, outcome), packet_sha256=packet_pin, trace=trace,
        live_containment_verified=False, live_scratch_quota_verified=False,
        immutable_source_verified=False) | extra)


def validate(data, anchor, budget_data, mode, pins, outcome, *, preparation=None):
    """Reopen from independent parent expectations; returns model state only."""
    from test_sevenzip_decoder_trial import hand_parts, input_pins, expected_entries
    try:
        require(type(anchor) is Anchor and type(data) is bytes and
                0 < len(data) <= CAP and sha(data) == anchor.receipt_sha256)
        two_stage = anchor.preparation_sha256 is not None
        if two_stage:
            prep = preparation_identity(mode, pins, preparation)
            require(prep["packet_sha256"] == anchor.preparation_sha256)
        else:
            require(preparation is None and mode == "solid"
                    and pins == input_pins(hand_parts(mode)))
        ledger = validate_budget(budget_data, anchor.budget_sha256, mode, pins, outcome)
        require(ledger["job_id"] == anchor.job_id)
        validate_result(mode, *outcome, expected_entries(mode), pins)
        parsed = json.loads(data)
        require(type(parsed) is dict and canonical(parsed) == data)
        require(set(parsed) == {"schema", "scope", "job_id", "group", "budget_sha256",
            "identity", "packet_sha256", "trace", "live_containment_verified",
            "live_scratch_quota_verified", "immutable_source_verified"} |
                ({"preparation"} if two_stage else set()))
        # Reconstruct all fixed fields from the independent parent context.
        require(record(anchor.job_id, anchor.group, anchor.budget_sha256,
                       mode, pins, outcome, parsed["trace"],
                       preparation=preparation) == data)
        terminal = replay(parsed["trace"], anchor.group, two_stage=two_stage)
        return dict(scope="synthetic-model-only", terminal=terminal,
                    live_publication_authorised=False)
    except (TypeError, KeyError, ValueError, UnicodeError, OverflowError, RecursionError) as exc:
        raise ValueError("Invalid synthetic containment receipt") from exc
