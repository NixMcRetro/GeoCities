"""C4A diagnostic-native receipt contract, exercised with hypothetical observations.

No kernel reads, process launch, kill, publication or authority to admit a job.
An independently retained anchor is a trusted parent expectation, not a signature
or remote attestation. C4B must supply actual descriptor-bound observations.
"""
from dataclasses import dataclass, asdict
import json
import re

from sevenzip_budget_record import canonical, sha
from sevenzip_containment_evidence import GroupIdentity, FILES, sample, counters, MAX_COUNTER
from sevenzip_input_packet import pack_parts, unpack_parts
from sevenzip_parent_validation import validate_result, MAX_IPC

SCHEMA = "diagnostic-native-contract-v1"
SCOPE = "diagnostic-native-contract-only"
CAP = 1048576
DEADLINE_NS = 8_000_000_000
OBSERVATION_GRACE_NS = 1_500_000_000
CPU_THRESHOLD = 6_000_000
CONTROLS = {"cpu.max": "50000 100000", "memory.max": "67108864",
            "memory.swap.max": "0", "memory.oom.group": "1", "pids.max": "4"}
MEMBERSHIP = {"cgroup.procs", "cgroup.threads"}
MEMORY = {"memory.current", "memory.peak"}
DESCRIPTORS = set(FILES) | set(CONTROLS) | MEMBERSHIP | MEMORY | {"cgroup.kill"}
PINS = ("9ab905a0dfced83999ebe2a6f69cd034634c3df77255e032d94558498f87b140",
        "cf255b822ebeabc1ff11fd62b2da8d8d7449e3008c20213fda9f5e6477312436", 206, 1)
PACKET_SHA = "6620139239c3400aa23b5d3f96818c6906628e5c171b06d68feb61c826c77419"
CAPS = {"prepare.packet": 65536, "prepare.diagnostic": MAX_IPC,
        "decode.ipc": MAX_IPC, "decode.diagnostic": MAX_IPC}


def require(ok):
    if not ok:
        raise ValueError("Invalid diagnostic-native contract evidence")


def keys(obj, fields):
    require(type(obj) is dict and set(obj) == set(fields.split()))


def number(n, low=0, high=MAX_COUNTER):
    require(type(n) is int and low <= n <= high)
    return n


def hex_id(v, size):
    require(type(v) is str and re.fullmatch("[0-9a-f]{%d}" % size, v) is not None)
    return v


def group(v):
    keys(v, "mount_id device inode")
    return GroupIdentity(**v)


def process(v):
    keys(v, "pid start_ticks")
    number(v["pid"], 1, (1 << 31)-1)
    number(v["start_ticks"], 1)
    return v["pid"], v["start_ticks"]


@dataclass(frozen=True)
class Anchor:
    job_id: str
    context_sha256: str
    receipt_sha256: str

    def __post_init__(self):
        hex_id(self.job_id, 32)
        hex_id(self.context_sha256, 64)
        hex_id(self.receipt_sha256, 64)


def context_check(c):
    keys(c, "job_id invocation_id boot_id clock group descriptors supervisor watchdog source_tree oracle_sha256 implementation controls")
    for k in ("job_id", "invocation_id", "boot_id"):
        hex_id(c[k], 32)
    require(c["clock"] == "CLOCK_MONOTONIC")
    g = group(c["group"])
    require(type(c["descriptors"]) is dict and set(c["descriptors"]) == DESCRIPTORS)
    identities = [group(v) for v in c["descriptors"].values()]
    require(all(x.mount_id == g.mount_id and x.device == g.device and x != g for x in identities))
    require(len(set(identities)) == len(identities))
    require(process(c["supervisor"])[0] != process(c["watchdog"])[0])
    hex_id(c["source_tree"], 40)
    hex_id(c["oracle_sha256"], 64)
    keys(c["implementation"], "launcher supervisor watchdog prepare_adapter")
    for v in c["implementation"].values():
        hex_id(v, 64)
    require(c["controls"] == CONTROLS)
    return g


def inventory(artifacts):
    require(type(artifacts) is dict and set(artifacts) <= CAPS.keys())
    require(all(type(b) is bytes and len(b) <= CAPS[n] for n, b in artifacts.items()))
    return {n: {"bytes": len(b), "sha256": sha(b)} for n, b in artifacts.items()}


def record(context, trace, artifacts):
    """Construct candidate bytes; this function confers no validation or authority."""
    return canonical(dict(schema=SCHEMA, scope=SCOPE, context=context, trace=trace,
                          artifacts=inventory(artifacts)))


def prep_valid(packet):
    from test_sevenzip_decoder_trial import input_pins
    try:
        parts = unpack_parts(packet)
        return (pack_parts(parts) == packet and sha(packet) == PACKET_SHA
                and input_pins(parts) == PINS)
    except ValueError:
        return False


def decoder_valid(ipc, diagnostic):
    from test_sevenzip_decoder_trial import expected_entries
    try:
        validate_result("external-solid", 0, ipc, diagnostic, False,
                        expected_entries("external-solid"), PINS)
        return True
    except (ValueError, KeyError, TypeError, UnicodeError, OverflowError, RecursionError):
        return False


def member_ids(raw):
    require(type(raw) is str and len(raw) <= 4096)
    if raw == "":
        return set()
    require(raw.endswith("\n"))
    rows = raw[:-1].split("\n")
    require(len(rows) <= 4 and all(re.fullmatch(r"[1-9][0-9]{0,9}", v) for v in rows))
    values = {number(int(v), 1, (1 << 31)-1) for v in rows}
    require(len(values) == len(rows))
    return values


def memory_value(raw):
    require(type(raw) is str and re.fullmatch(r"(0|[1-9][0-9]{0,19})\n", raw) is not None)
    return number(int(raw), 0, int(CONTROLS["memory.max"]))


def replay(c, trace, artifacts):
    g = context_check(c)
    require(type(trace) is list and 7 <= len(trace) <= 192)
    pos = 0
    last_ns = -1
    previous = None
    peak = 0
    start = None
    seen = {process(c["supervisor"])[0], process(c["watchdog"])[0]}
    used = set()

    def take(op, fields):
        nonlocal pos, last_ns
        require(pos < len(trace))
        e = trace[pos]
        pos += 1
        keys(e, "op ns " + fields)
        require(e["op"] == op)
        ns = number(e["ns"])
        require(ns >= last_ns)
        last_ns = ns
        return e

    def observe(e, *, empty=False, worker_pid=None):
        nonlocal previous, peak
        o = e["snapshot"]
        keys(o, "before after descriptors_before descriptors_after controls records membership memory")
        require(group(o["before"]) == g and group(o["after"]) == g)
        require(canonical(o["descriptors_before"]) == canonical(c["descriptors"])
                and canonical(o["descriptors_after"]) == canonical(c["descriptors"])
                and o["controls"] == CONTROLS)
        raw = o["records"]
        require(type(raw) is dict and raw.keys() == FILES.keys()
                and all(type(v) is str and len(v) <= 4096 for v in raw.values()))
        current = sample(g, g, g, {k: v.encode("ascii") for k, v in raw.items()},
                         (e["ns"] - start)//1000)
        require(current.pids_current <= 4)
        require(all(v == 0 for name in ("memory.events", "pids.events")
                    for v in counters(raw[name].encode("ascii"), FILES[name]).values()))
        require(counters(raw["cgroup.events"].encode("ascii"), ("populated", "frozen"))["frozen"] == 0)
        require(type(o["membership"]) is dict and set(o["membership"]) == MEMBERSHIP)
        members, threads = (member_ids(o["membership"][n]) for n in ("cgroup.procs", "cgroup.threads"))
        require(type(o["memory"]) is dict and set(o["memory"]) == MEMORY)
        used_memory = memory_value(o["memory"]["memory.current"])
        new_peak = memory_value(o["memory"]["memory.peak"])
        require(new_peak >= peak and new_peak >= used_memory)
        peak = new_peak
        if previous is not None:
            require(all(getattr(current, k) >= getattr(previous, k)
                        for k in vars(current) if k not in ("pids_current", "populated")))
        require(not any((current.oom, current.oom_kill, current.oom_group_kill,
                         current.memory_max_events, current.pids_max_events)))
        if empty:
            require(current.pids_current == current.populated == 0 and not members and not threads)
        if worker_pid is not None:
            require(current.pids_current == current.populated == 1 and members == threads == {worker_pid})
        previous = current
        return current

    baseline = take("baseline", "snapshot")
    start = baseline["ns"]
    require(not any(vars(observe(baseline, empty=True)).values()) and peak == 0)
    arm = take("arm", "watchdog kill_descriptor deadline_origin_ns deadline_ns")
    require(process(arm["watchdog"]) == process(c["watchdog"]))
    require(group(arm["kill_descriptor"]) == group(c["descriptors"]["cgroup.kill"]))
    deadline = number(arm["deadline_ns"])
    origin = number(arm["deadline_origin_ns"], baseline["ns"], arm["ns"])
    require(deadline == origin + DEADLINE_NS and arm["ns"] < deadline)

    def stage(name):
        begin = take("release", "stage worker parent launcher launcher_parent atomic member_verified descriptor_policy stage_policy_ready sealed_packet_sha256 snapshot")
        launcher = process(begin["launcher"])
        require(begin["stage"] == name and process(begin["launcher_parent"]) == process(c["supervisor"])
                and process(begin["parent"]) == launcher)
        worker = process(begin["worker"])
        require(launcher[0] not in seen and worker[0] not in seen and launcher[0] != worker[0]
                and arm["ns"] <= begin["ns"] < deadline)
        seen.update((launcher[0], worker[0]))
        require(all(begin[k] is True for k in
                    ("atomic", "member_verified", "descriptor_policy", "stage_policy_ready")))
        require(begin["sealed_packet_sha256"] == (None if name == "prepare" else PACKET_SHA))
        require(observe(begin, worker_pid=worker[0]).cpu_usec < CPU_THRESHOLD)
        while pos < len(trace) and trace[pos].get("op") == "sample":
            e = take("sample", "stage snapshot")
            require(e["stage"] == name and e["ns"] < deadline)
            require(observe(e).cpu_usec < CPU_THRESHOLD)
        end = take("reap", "stage worker launcher signal code")
        require(end["stage"] == name and process(end["worker"]) == worker
                and process(end["launcher"]) == launcher)
        sig = number(end["signal"], 0, 64)
        if sig:
            require(end["code"] is None)
        else:
            number(end["code"], 0, 255)
        drain = take("drain", "stage snapshot")
        require(drain["stage"] == name and drain["ns"] <= deadline + OBSERVATION_GRACE_NS)
        observe(drain, empty=True)
        return begin, end, drain

    pb, pe, pd = stage("prepare")
    used.update(("prepare.packet", "prepare.diagnostic"))
    require(used <= artifacts.keys())
    require(pe["signal"] == 0 and pe["ns"] < deadline and pd["ns"] < deadline)
    require(previous.cpu_usec < CPU_THRESHOLD)
    if pe["code"] != 0 or artifacts["prepare.diagnostic"]:
        classification = "preparation-failed"
    elif not prep_valid(artifacts["prepare.packet"]):
        classification = "transition-packet-rejected"
    else:
        transition = take("transition", "packet_sha256 archive_sha256 manifest_sha256")
        require(transition["ns"] < deadline and transition["packet_sha256"] == PACKET_SHA
                and transition["archive_sha256"] == PINS[0] and transition["manifest_sha256"] == PINS[1])
        db, de, dd = stage("decode")
        used.update(("decode.ipc", "decode.diagnostic"))
        require(used <= artifacts.keys())
        if de["signal"] == 9:
            classification = "deadline-rejected"
        else:
            require(de["ns"] < deadline and dd["ns"] < deadline)
            require(previous.cpu_usec < CPU_THRESHOLD)
            classification = ("completed-diagnostic" if de["signal"] == de["code"] == 0
                              and decoder_valid(artifacts["decode.ipc"], artifacts["decode.diagnostic"])
                              else "decoder-rejected")
    require(set(artifacts) == used)

    report = take("watchdog", "watchdog kill_descriptor deadline_ns action action_ns first_cpu_usec last_cpu_usec samples")
    require(process(report["watchdog"]) == process(c["watchdog"])
            and group(report["kill_descriptor"]) == group(c["descriptors"]["cgroup.kill"])
            and number(report["deadline_ns"]) == deadline
            and number(report["first_cpu_usec"]) == 0
            and number(report["last_cpu_usec"]) <= previous.cpu_usec)
    number(report["samples"], 1, 200)
    require(report["last_cpu_usec"] < CPU_THRESHOLD)
    action = number(report["action_ns"], arm["ns"], report["ns"])
    if classification == "deadline-rejected":
        require(report["action"] == "deadline-kill"
                and db["ns"] < deadline <= action <= de["ns"]
                and action <= deadline + 500_000_000
                and de["ns"] <= deadline + OBSERVATION_GRACE_NS)
    else:
        require(report["action"] == "drained" and action < deadline
                and action >= (dd["ns"] if "decode.ipc" in used else pd["ns"])
                and report["last_cpu_usec"] == previous.cpu_usec)

    terminal = take("terminal", "snapshot")
    final = observe(terminal, empty=True)
    require(final.cpu_usec == report["last_cpu_usec"] if classification != "deadline-rejected"
            else final.cpu_usec >= report["last_cpu_usec"])
    cleanup = take("cleanup", "scratch_removed leaf_removed watchdog_joined unit_collected")
    require(all(cleanup[k] is True for k in
                ("scratch_removed", "leaf_removed", "watchdog_joined", "unit_collected")))
    require(pos == len(trace))
    return dict(scope=SCOPE, classification=classification, cpu_usec=final.cpu_usec,
                live_publication_authorised=False)


def validate(data, anchor, artifacts):
    """Replay a bounded candidate from independent expectations, never live authority."""
    try:
        require(type(anchor) is Anchor and type(data) is bytes and 0 < len(data) <= CAP
                and sha(data) == anchor.receipt_sha256)
        parsed = json.loads(data)
        keys(parsed, "schema scope context trace artifacts")
        require(parsed["schema"] == SCHEMA and parsed["scope"] == SCOPE
                and canonical(parsed) == data and parsed["context"]["job_id"] == anchor.job_id
                and sha(canonical(parsed["context"])) == anchor.context_sha256
                and parsed["artifacts"] == inventory(artifacts)
                and record(parsed["context"], parsed["trace"], artifacts) == data)
        return replay(parsed["context"], parsed["trace"], artifacts)
    except (AttributeError, TypeError, KeyError, ValueError, UnicodeError, OverflowError,
            RecursionError) as exc:
        raise ValueError("Invalid diagnostic-native contract evidence") from exc
