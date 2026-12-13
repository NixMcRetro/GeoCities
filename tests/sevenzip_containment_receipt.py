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
from sevenzip_input_packet import pack_parts

SCHEMA = "synthetic-contained-decoder-receipt-v1"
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

    def __post_init__(self):
        require(type(self.job_id) is str and re.fullmatch("[0-9a-f]{32}", self.job_id)
                is not None and type(self.group) is GroupIdentity
                and digest(self.receipt_sha256) and digest(self.budget_sha256))


def group(value):
    require(type(value) is dict and set(value) == {"mount_id", "device", "inode"})
    return GroupIdentity(**value)


def replay(trace, expected):
    require(type(trace) is list and 5 <= len(trace) <= 16)
    require(all(type(e) is dict and set(e) == {"op", "args"} and
                type(e["args"]) is dict and type(e["op"]) is str for e in trace))
    ops = [e["op"] for e in trace]
    require(ops == ["configure", "arm", "begin"] +
            ["observe"] * (len(trace)-5) + ["end", "finish"])
    j = Lifecycle(expected)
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
    require(j.completed == 1 and j.state == "accepted-model-only")
    return asdict(j.gate.last)


def record(job_id, expected_group, budget_pin, mode, pins, outcome, trace):
    """Build a hypothetical record; validation is separate and mandatory."""
    from test_sevenzip_decoder_trial import hand_parts
    require(mode == "solid" and type(expected_group) is GroupIdentity)
    return canonical(dict(schema=SCHEMA, scope="synthetic-model-only",
        job_id=job_id, group=asdict(expected_group), budget_sha256=budget_pin,
        identity=identity(mode, pins, outcome),
        packet_sha256=sha(pack_parts(hand_parts(mode))), trace=trace,
        live_containment_verified=False, live_scratch_quota_verified=False,
        immutable_source_verified=False))


def validate(data, anchor, budget_data, mode, pins, outcome):
    """Reopen from independent parent expectations; returns model state only."""
    from test_sevenzip_decoder_trial import hand_parts, input_pins, expected_entries
    try:
        require(type(anchor) is Anchor and type(data) is bytes and
                0 < len(data) <= CAP and sha(data) == anchor.receipt_sha256)
        require(mode == "solid" and pins == input_pins(hand_parts(mode)))
        ledger = validate_budget(budget_data, anchor.budget_sha256, mode, pins, outcome)
        require(ledger["job_id"] == anchor.job_id)
        validate_result(mode, *outcome, expected_entries(mode), pins)
        parsed = json.loads(data)
        require(type(parsed) is dict and canonical(parsed) == data)
        require(set(parsed) == {"schema", "scope", "job_id", "group", "budget_sha256",
            "identity", "packet_sha256", "trace", "live_containment_verified",
            "live_scratch_quota_verified", "immutable_source_verified"})
        # Reconstruct all fixed fields from the independent parent context.
        require(record(anchor.job_id, anchor.group, anchor.budget_sha256,
                       mode, pins, outcome, parsed["trace"]) == data)
        terminal = replay(parsed["trace"], anchor.group)
        return dict(scope="synthetic-model-only", terminal=terminal,
                    live_publication_authorised=False)
    except (TypeError, KeyError, ValueError, UnicodeError, OverflowError, RecursionError) as exc:
        raise ValueError("Invalid synthetic containment receipt") from exc
