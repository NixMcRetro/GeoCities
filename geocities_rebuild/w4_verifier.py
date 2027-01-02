"""Standalone independent verifier for the W4 synthetic demonstration.

This module intentionally imports only the Python standard library. It does
not import the producer, reviewer, scorer, fixture generator or network guard
and independently replays every deterministic decision, selection, review,
metric and receipt from the public fixtures and hidden synthetic truth.
"""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import socket
import sys


VERIFICATION_SCHEMA = "geocities.w4.synthetic.verification"
VERIFICATION_VERSION = "1.0"
PACKET_SCHEMA = "geocities.w4.synthetic.packet"
PACKET_VERSION = "1.0"
MANIFEST_SCHEMA = "geocities.w4.synthetic.fixtures"
MANIFEST_VERSION = "1.0"
DECISION_SCHEMA = "geocities.w4.synthetic.decision"
DECISION_VERSION = "1.0"
REVIEW_SCHEMA = "geocities.w4.synthetic.review"
REVIEW_VERSION = "1.0"
SELECTION_SCHEMA = "geocities.w4.synthetic.review-selection"
SELECTION_VERSION = "1.0"
SUMMARY_SCHEMA = "geocities.w4.synthetic.review-summary"
SUMMARY_VERSION = "1.0"
EVALUATION_SCHEMA = "geocities.w4.synthetic.evaluation"
EVALUATION_VERSION = "1.0"
RECEIPT_SCHEMA = "geocities.w4.synthetic.role-receipt"
RECEIPT_VERSION = "1.0"
ROLE_BOUNDARIES_SCHEMA = "geocities.w4.synthetic.role-boundaries"
ROLE_BOUNDARIES_VERSION = "1.0"
MAX_RECORD_BYTES = 1 << 20
FORBIDDEN_PACKET_KEYS = {
    "truth", "truth_label", "stratum", "expected_outcome", "expected_label",
    "hidden_truth", "label", "answer", "ground_truth",
}
DECISION_FIELDS = (
    "schema", "version", "case_id", "packet_sha256", "protocol_id",
    "protocol_version", "rule_set_id", "rule_set_version", "rule_id",
    "outcome", "disposition", "reason_code", "basis_ids", "evidence_summary",
    "sufficiency", "evidence_scope", "automated", "human_reviewed",
)
REVIEW_FIELDS = (
    "schema", "version", "review_id", "review_stage", "case_id",
    "packet_sha256", "profile_id", "profile_identity", "profile_version",
    "reviewer_kind", "human_actual", "blind", "suggestion_exposed", "label",
    "reason_code", "confidence_category", "profile_limitations",
)
STAGE_ORDER = {
    "setup": 0, "audit": 1, "independent-audit": 2, "escalation": 3,
}
EXEMPT_AUTO_OUTCOMES = {"escalate-human", "unresolved", "unresolved-disagreement"}
ACCEPTANCE_DISPOSITIONS = {"definitive", "scope-limited", "conflict-detected"}
EXPECTED_ROLE_BOUNDARIES = {
    "schema": ROLE_BOUNDARIES_SCHEMA,
    "version": ROLE_BOUNDARIES_VERSION,
    "isolation": "procedural-subprocess-input-separation-not-os-sandbox",
    "truth_generation_timing": "after-producer-and-review-subprocesses-completed",
    "network_guard": "in-process-standard-library-socket-monkeypatch-not-firewall",
    "roles": {
        "producer": {
            "hidden_truth_input": False,
            "review_input": False,
            "public_packets_input": True,
        },
        "review": {
            "hidden_truth_input": False,
            "automated_suggestion_exposed": False,
            "public_packets_input": True,
            "human_actual": False,
        },
        "scorer": {
            "hidden_truth_input": True,
            "human_review_input": False,
            "model_used": False,
        },
        "verifier": {
            "hidden_truth_input": True,
            "imports_w4_decision_modules": False,
            "human_input": False,
        },
    },
}


class VerificationError(ValueError):
    pass


def _reject_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise VerificationError("Duplicate JSON key: " + str(key))
        result[key] = value
    return result


def _reject_float(token):
    raise VerificationError("Floating-point JSON values are not permitted")


def strict_json_loads(data):
    if isinstance(data, bytes):
        data = data.decode("utf-8")
    return json.loads(data, object_pairs_hook=_reject_duplicates,
                      parse_float=_reject_float)


def canonical_bytes(value) -> bytes:
    def check(item):
        if isinstance(item, float):
            raise VerificationError("Floating-point values are not permitted")
        if isinstance(item, dict):
            for key, child in item.items():
                if not isinstance(key, str):
                    raise VerificationError("Non-string JSON key")
                check(child)
        elif isinstance(item, (list, tuple)):
            for child in item:
                check(child)
    check(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def canonical_line(value) -> bytes:
    return canonical_bytes(value) + b"\n"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_regular_file(path, label: str) -> bytes:
    source = Path(path)
    if source.is_symlink():
        raise VerificationError(label + " must not be a symlink")
    if not source.is_file():
        raise VerificationError(label + " missing or not a regular file")
    return source.read_bytes()


def load_jsonl(path, label: str) -> list:
    raw = read_regular_file(path, label)
    if not raw:
        return []
    if not raw.endswith(b"\n"):
        raise VerificationError(label + " must end with newline")
    records = []
    for line in raw.splitlines():
        if not line:
            raise VerificationError(label + " contains a blank line")
        if len(line) > MAX_RECORD_BYTES:
            raise VerificationError(label + " record exceeds size limit")
        records.append(strict_json_loads(line))
    return records


def hex64(value) -> bool:
    return (isinstance(value, str) and len(value) == 64
            and all(ch in "0123456789abcdef" for ch in value))


def scan_forbidden(value, path="$"):
    if isinstance(value, dict):
        for key, child in value.items():
            if key in FORBIDDEN_PACKET_KEYS:
                raise VerificationError(
                    "Forbidden hidden-truth key in packet: " + path + "." + key)
            scan_forbidden(child, path + "." + key)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            scan_forbidden(child, f"{path}[{index}]")


def validate_packet(packet, protocol):
    if not isinstance(packet, dict):
        raise VerificationError("Packet must be an object")
    if set(packet) != {"schema", "version", "case_id", "evidence"}:
        raise VerificationError("Invalid packet envelope fields")
    if packet["schema"] != PACKET_SCHEMA or packet["version"] != PACKET_VERSION:
        raise VerificationError("Unsupported packet schema/version")
    case_id = packet["case_id"]
    if not (isinstance(case_id, str) and case_id.startswith("case-")
            and len(case_id) == 21
            and all(ch in "0123456789abcdef" for ch in case_id[5:])):
        raise VerificationError("Invalid synthetic case identifier")
    scan_forbidden(packet)
    text = canonical_bytes(packet).decode("utf-8")
    for stratum in protocol["strata"]:
        if stratum in text:
            raise VerificationError("Packet contains hidden stratum label")
    for label in protocol["truth_labels"]:
        if label in text:
            raise VerificationError("Packet contains hidden truth label")
    evidence = packet["evidence"]
    expected = {"reference", "reference_error", "completeness", "exact_candidates",
                "contextual_candidates", "temporal_claims", "synthetic_context"}
    if not isinstance(evidence, dict) or set(evidence) != expected:
        raise VerificationError("Invalid packet evidence fields")
    ref = evidence["reference"]
    if not isinstance(ref, dict) or set(ref) != {
            "raw", "scheme", "host", "path", "query"}:
        raise VerificationError("Invalid reference object")
    if any(not isinstance(ref[key], (str, type(None)))
           for key in ("raw", "scheme", "host", "path", "query")):
        raise VerificationError("Invalid reference field type")
    error = evidence["reference_error"]
    if error is not None:
        if not isinstance(error, dict) or set(error) != {"kind", "detail"}:
            raise VerificationError("Invalid reference error object")
        if error["kind"] not in {"malformed-syntax", "unsupported-scheme",
                                 "empty-reference", "control-character"}:
            raise VerificationError("Invalid reference error kind")
        if not isinstance(error["detail"], str):
            raise VerificationError("Invalid reference error detail")
    completeness = evidence["completeness"]
    if not isinstance(completeness, dict) or set(completeness) != {
            "attested", "scope", "manifest_sha256", "missing_reason"}:
        raise VerificationError("Invalid completeness object")
    if type(completeness["attested"]) is not bool:
        raise VerificationError("Invalid completeness attested flag")
    if completeness["scope"] != protocol["evidence_scope"]:
        raise VerificationError("Invalid completeness scope")
    if completeness["attested"]:
        if not hex64(completeness["manifest_sha256"]) or completeness["missing_reason"] is not None:
            raise VerificationError("Invalid complete packet manifest fields")
    else:
        if (completeness["manifest_sha256"] is not None
                or not isinstance(completeness["missing_reason"], str)
                or not completeness["missing_reason"]):
            raise VerificationError("Invalid incomplete packet fields")
    seen = set()
    for candidate in evidence["exact_candidates"]:
        if not isinstance(candidate, dict) or set(candidate) != {
                "source_id", "payload_sha256", "byte_length", "duplicate_copy",
                "capture_metadata"}:
            raise VerificationError("Invalid exact candidate")
        if any(not isinstance(candidate[key], str) or not candidate[key]
               for key in ("source_id", "payload_sha256", "capture_metadata")):
            raise VerificationError("Invalid exact candidate string field")
        if not hex64(candidate["payload_sha256"]):
            raise VerificationError("Invalid exact candidate digest")
        if type(candidate["byte_length"]) is not int or candidate["byte_length"] < 0:
            raise VerificationError("Invalid exact candidate length")
        if type(candidate["duplicate_copy"]) is not bool:
            raise VerificationError("Invalid duplicate_copy flag")
        if candidate["source_id"] in seen:
            raise VerificationError("Duplicate candidate source id")
        seen.add(candidate["source_id"])
    for candidate in evidence["contextual_candidates"]:
        if not isinstance(candidate, dict) or set(candidate) != {
                "source_id", "match_kind", "similarity_bp", "payload_sha256", "dated"}:
            raise VerificationError("Invalid contextual candidate")
        if candidate["match_kind"] not in {
                "casefold-path", "basename", "snippet", "visual-description"}:
            raise VerificationError("Invalid contextual match kind")
        if type(candidate["similarity_bp"]) is not int or not 0 <= candidate["similarity_bp"] <= 10000:
            raise VerificationError("Invalid contextual similarity")
        if not hex64(candidate["payload_sha256"]):
            raise VerificationError("Invalid contextual digest")
        if type(candidate["dated"]) is not bool:
            raise VerificationError("Invalid contextual dated flag")
        if not isinstance(candidate["source_id"], str) or candidate["source_id"] in seen:
            raise VerificationError("Invalid contextual source id")
        seen.add(candidate["source_id"])
    for claim in evidence["temporal_claims"]:
        if not isinstance(claim, dict) or set(claim) != {
                "kind", "value", "timezone_known", "conflict"}:
            raise VerificationError("Invalid temporal claim")
        if claim["kind"] not in {"archive-mtime", "authored-claim"}:
            raise VerificationError("Invalid temporal claim kind")
        if not isinstance(claim["value"], str) or not claim["value"]:
            raise VerificationError("Invalid temporal claim value")
        if type(claim["timezone_known"]) is not bool or type(claim["conflict"]) is not bool:
            raise VerificationError("Invalid temporal claim flags")
    if not isinstance(evidence["synthetic_context"], dict) or not evidence["synthetic_context"]:
        raise VerificationError("Invalid synthetic context")


def load_protocol(path):
    raw = read_regular_file(path, "Protocol")
    protocol = strict_json_loads(raw)
    if protocol.get("protocol_id") != "geocities.w4.dependency-free-synthetic-demonstration":
        raise VerificationError("Unsupported W4 protocol")
    if protocol.get("protocol_version") != "1.0":
        raise VerificationError("Unsupported W4 protocol version")
    if protocol.get("status") != "frozen-before-evaluation":
        raise VerificationError("W4 protocol is not frozen-before-evaluation")
    return protocol, raw, sha256_bytes(raw)


def load_fixtures(fixtures_dir, protocol):
    root = Path(fixtures_dir)
    manifest_raw = read_regular_file(
        root / "fixtures-manifest.json", "Fixture manifest")
    manifest = strict_json_loads(manifest_raw)
    if manifest.get("schema") != MANIFEST_SCHEMA or manifest.get("version") != MANIFEST_VERSION:
        raise VerificationError("Unsupported fixture manifest schema/version")
    if manifest.get("protocol_sha256") != sha256_bytes(canonical_bytes(protocol)):
        raise VerificationError("Fixture manifest protocol hash mismatch")
    packets = {}
    for split in ("dev", "eval"):
        entry = manifest["splits"][split]
        if entry["case_count"] != protocol["splits"][split]["case_count"]:
            raise VerificationError("Fixture count mismatch")
        if len(entry["files"]) != entry["case_count"]:
            raise VerificationError("Fixture file count mismatch")
        split_packets = {}
        root_hasher = hashlib.sha256()
        listed = []
        for item in entry["files"]:
            listed.append(item["case_id"])
            path = root / item["path"]
            if path.is_symlink():
                raise VerificationError("Fixture packet must not be a symlink")
            raw = path.read_bytes()
            if len(raw) > MAX_RECORD_BYTES:
                raise VerificationError("Fixture packet exceeds record size limit")
            if sha256_bytes(raw) != item["sha256"] or len(raw) != item["bytes"]:
                raise VerificationError("Fixture packet hash/size mismatch")
            if not raw.endswith(b"\n"):
                raise VerificationError("Fixture packet not newline terminated")
            packet = strict_json_loads(raw)
            validate_packet(packet, protocol)
            if packet["case_id"] != item["case_id"]:
                raise VerificationError("Fixture packet case id mismatch")
            split_packets[item["case_id"]] = packet
            root_hasher.update(item["case_id"].encode("ascii") + b"\n" + raw)
        if sorted(split_packets) != sorted(listed):
            raise VerificationError("Fixture packet listing mismatch")
        if root_hasher.hexdigest() != entry["packet_root_sha256"]:
            raise VerificationError("Fixture packet root mismatch")
        packets[split] = split_packets
    return packets, manifest, sha256_bytes(manifest_raw)


def load_truth(path, protocol, manifest):
    raw = read_regular_file(path, "Hidden truth")
    if len(raw) > 16 * MAX_RECORD_BYTES:
        raise VerificationError("Hidden truth exceeds size limit")
    if sha256_bytes(raw) != manifest["splits"]["eval"]["hidden_truth_root_sha256"]:
        raise VerificationError("Hidden truth hash mismatch")
    rows = strict_json_loads(raw)
    if not isinstance(rows, list):
        raise VerificationError("Hidden truth must be a JSON list")
    truth = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {
                "case_id", "split", "stratum", "truth_label"}:
            raise VerificationError("Invalid hidden truth row")
        if row["split"] != "eval":
            raise VerificationError("Hidden truth split mismatch")
        if row["stratum"] not in protocol["strata"]:
            raise VerificationError("Invalid hidden truth stratum")
        if row["truth_label"] != protocol["stratum_truth_labels"][row["stratum"]]:
            raise VerificationError("Invalid hidden truth label")
        if row["case_id"] in truth:
            raise VerificationError("Duplicate hidden truth case")
        truth[row["case_id"]] = row
    expected_cases = sorted(
        item["case_id"] for item in manifest["splits"]["eval"]["files"])
    if sorted(truth) != expected_cases:
        raise VerificationError("Hidden truth case set mismatch")
    return truth, sha256_bytes(raw)


# Independent deterministic decision replay.
def _basis_ids(packet, rule_id):
    evidence = packet["evidence"]
    basis = []
    completeness = evidence["completeness"]
    if completeness["attested"]:
        basis.append("completeness:" + completeness["manifest_sha256"])
    else:
        basis.append("completeness-missing:" + completeness["missing_reason"])
    if evidence["reference_error"] is not None:
        basis.append("reference-error:" + evidence["reference_error"]["kind"])
    for candidate in evidence["exact_candidates"]:
        basis.append("exact-candidate:" + candidate["source_id"])
    if rule_id in ("temporal_uncertainty_abstention",
                   "contextual_only_scope_limited"):
        for candidate in evidence["contextual_candidates"]:
            basis.append("contextual-candidate:" + candidate["source_id"])
    if rule_id == "temporal_uncertainty_abstention":
        for claim in evidence["temporal_claims"]:
            basis.append(
                "temporal-claim:" + claim["kind"] + ":" + claim["value"]
                + (":conflict" if claim["conflict"] else ":no-conflict")
                + (":known-tz" if claim["timezone_known"] else ":unknown-tz"))
    return sorted(set(basis))


def replay_decision(packet, protocol):
    evidence = packet["evidence"]
    rule_set = protocol["rule_set"]
    exact = evidence["exact_candidates"]
    distinct = sorted({item["payload_sha256"] for item in exact})
    duplicate_copies = sum(1 for item in exact if item["duplicate_copy"])
    if evidence["reference_error"] is not None:
        rule_id = "reference_error_refusal"
        outcome = "unsupported/malformed"
        reason = "reference-error:" + evidence["reference_error"]["kind"]
    elif not evidence["completeness"]["attested"]:
        rule_id = "incomplete_packet_escalation"
        outcome = "escalate-human"
        reason = "incomplete-packet:" + evidence["completeness"]["missing_reason"]
    elif len(distinct) > 1:
        rule_id = "exact_candidate_digest_conflict"
        outcome = "ambiguous/conflicting"
        reason = "exact-digest-conflict"
    elif len(distinct) == 1:
        rule_id = "exact_candidate_unique_acceptance"
        outcome = "exact-verified"
        reason = "exact-digest-match"
    elif evidence["temporal_claims"]:
        rule_id = "temporal_uncertainty_abstention"
        outcome = "unknown/insufficient"
        reason = "temporal-uncertainty"
    elif evidence["contextual_candidates"]:
        rule_id = "contextual_only_scope_limited"
        outcome = "contextual-only"
        reason = "contextual-candidates-only"
    elif not exact:
        rule_id = "complete_no_evidence_scope_limited"
        outcome = "no-evidence-in-packet"
        reason = "bounded-no-evidence"
    else:
        rule_id = "unclassified_escalation"
        outcome = "escalate-human"
        reason = "unclassified-evidence-pattern"
    if rule_id not in rule_set["priority"]:
        raise VerificationError("Replay produced unknown rule")
    completeness = evidence["completeness"]
    summary = {
        "completeness_attested": completeness["attested"],
        "manifest_sha256": completeness["manifest_sha256"],
        "missing_reason": completeness["missing_reason"],
        "reference_error_kind": (
            evidence["reference_error"]["kind"]
            if evidence["reference_error"] is not None else None),
        "exact_candidate_count": len(exact),
        "exact_distinct_payload_count": len(distinct),
        "duplicate_copy_count": duplicate_copies,
        "contextual_candidate_count": len(evidence["contextual_candidates"]),
        "temporal_claim_count": len(evidence["temporal_claims"]),
        "temporal_conflict": any(
            claim["conflict"] for claim in evidence["temporal_claims"]),
    }
    return {
        "schema": DECISION_SCHEMA,
        "version": DECISION_VERSION,
        "case_id": packet["case_id"],
        "packet_sha256": sha256_bytes(canonical_line(packet)),
        "protocol_id": protocol["protocol_id"],
        "protocol_version": protocol["protocol_version"],
        "rule_set_id": rule_set["id"],
        "rule_set_version": rule_set["version"],
        "rule_id": rule_id,
        "outcome": outcome,
        "disposition": protocol["outcome_dispositions"][outcome],
        "reason_code": reason,
        "basis_ids": _basis_ids(packet, rule_id),
        "evidence_summary": summary,
        "sufficiency": (
            "complete-attested" if completeness["attested"]
            else "incomplete-unattested"),
        "evidence_scope": protocol["evidence_scope"],
        "automated": True,
        "human_reviewed": False,
    }


# Independent selection and simulated reviewer replay.
def stable_key(seed, namespace, identifier):
    return sha256_bytes(canonical_bytes([seed, namespace, identifier]))


def stable_order(seed, namespace, identifiers):
    return sorted(identifiers,
                  key=lambda item: (stable_key(seed, namespace, item), item))


def ceil_percent(count, percent):
    return (count * percent + 99) // 100


def replay_selection(protocol, dev_packets, decisions):
    setup_policy = protocol["setup_policy"]
    ordered = stable_order(
        setup_policy["selection_seed"], "setup", sorted(dev_packets))
    setup_selected = sorted(ordered[:setup_policy["review_case_count"]])
    audit_policy = protocol["audit_policy"]
    percent = audit_policy["percent_per_auto_decision_category"]
    minimum = audit_policy["minimum_per_category"]
    subset_count = audit_policy["independent_subset_per_category"]
    by_outcome = {}
    for decision in decisions:
        by_outcome.setdefault(decision["outcome"], []).append(decision["case_id"])
    categories = {}
    selected_total = 0
    subset_total = 0
    for outcome in protocol["outcomes"]:
        if outcome == "escalate-human":
            continue
        case_ids = sorted(by_outcome.get(outcome, []))
        if not case_ids:
            continue
        wanted = min(len(case_ids), max(minimum, ceil_percent(len(case_ids), percent)))
        ordered = stable_order(
            audit_policy["selection_seed"], "audit:" + outcome, case_ids)
        selected = ordered[:wanted]
        independent_ordered = stable_order(
            audit_policy["selection_seed"], "independent:" + outcome, selected)
        independent = sorted(independent_ordered[:min(subset_count, len(selected))])
        selected_sorted = sorted(selected)
        selected_total += len(selected_sorted)
        subset_total += len(independent)
        categories[outcome] = {
            "available": len(case_ids),
            "selected_count": len(selected_sorted),
            "selected_case_ids": selected_sorted,
            "independent_subset_count": len(independent),
            "independent_subset_case_ids": independent,
        }
    escalation_ids = sorted(
        decision["case_id"] for decision in decisions
        if decision["outcome"] == "escalate-human")
    return {
        "schema": SELECTION_SCHEMA,
        "version": SELECTION_VERSION,
        "protocol_id": protocol["protocol_id"],
        "protocol_version": protocol["protocol_version"],
        "seeds": {
            "setup": setup_policy["selection_seed"],
            "audit": audit_policy["selection_seed"],
        },
        "setup": {
            "split": setup_policy["split"],
            "count": len(setup_selected),
            "case_ids": setup_selected,
        },
        "audit": {
            "percent_per_auto_decision_category": percent,
            "minimum_per_category": minimum,
            "independent_subset_per_category": subset_count,
            "categories": categories,
            "selected_total": selected_total,
            "independent_subset_total": subset_total,
        },
        "escalations": {
            "profiles": ["reviewer-a", "reviewer-b"],
            "count": len(escalation_ids),
            "case_ids": escalation_ids,
        },
    }


def replay_profile(packet, profile_id):
    evidence = packet["evidence"]
    if evidence["reference_error"] is not None:
        return ("unsupported/malformed",
                "profile-reference-error:" + evidence["reference_error"]["kind"])
    if not evidence["completeness"]["attested"]:
        if profile_id == "reviewer-a" and evidence["contextual_candidates"]:
            return ("contextual-only", "profile-a-naive-incomplete-contextual")
        return ("unresolved", "profile-incomplete-unresolved")
    distinct = {item["payload_sha256"] for item in evidence["exact_candidates"]}
    if len(distinct) > 1:
        return ("ambiguous/conflicting", "profile-exact-conflict")
    if len(distinct) == 1:
        return ("exact-verified", "profile-exact-unique")
    if evidence["temporal_claims"]:
        return ("unknown/insufficient", "profile-temporal-uncertainty")
    if evidence["contextual_candidates"]:
        return ("contextual-only", "profile-contextual-only")
    return ("no-evidence-in-packet", "profile-no-evidence")


def replay_review_record(packet, protocol, stage, profile_id):
    profile = protocol["reviewer_policy"]["profiles"][profile_id]
    label, reason = replay_profile(packet, profile_id)
    review_id = "review-" + sha256_bytes(canonical_bytes([
        stage, packet["case_id"], profile_id]))[:16]
    return {
        "schema": REVIEW_SCHEMA,
        "version": REVIEW_VERSION,
        "review_id": review_id,
        "review_stage": stage,
        "case_id": packet["case_id"],
        "packet_sha256": sha256_bytes(canonical_line(packet)),
        "profile_id": profile_id,
        "profile_identity": profile["id"],
        "profile_version": profile["version"],
        "reviewer_kind": "simulated",
        "human_actual": False,
        "blind": True,
        "suggestion_exposed": False,
        "label": label,
        "reason_code": reason,
        "confidence_category": "simulated-profile-not-calibrated",
        "profile_limitations": profile["limitations"],
    }


def replay_reviews(protocol, dev_packets, eval_packets, decisions, selection):
    decision_by_case = {item["case_id"]: item for item in decisions}
    records = []
    for case_id in selection["setup"]["case_ids"]:
        records.append(replay_review_record(
            dev_packets[case_id], protocol, "setup", "reviewer-b"))
    for category in selection["audit"]["categories"].values():
        for case_id in category["selected_case_ids"]:
            records.append(replay_review_record(
                eval_packets[case_id], protocol, "audit", "reviewer-b"))
        for case_id in category["independent_subset_case_ids"]:
            records.append(replay_review_record(
                eval_packets[case_id], protocol, "independent-audit", "reviewer-a"))
    for case_id in selection["escalations"]["case_ids"]:
        if decision_by_case[case_id]["outcome"] != "escalate-human":
            raise VerificationError("Escalation selection mismatch")
        for profile_id in selection["escalations"]["profiles"]:
            records.append(replay_review_record(
                eval_packets[case_id], protocol, "escalation", profile_id))
    records.sort(key=lambda item: (
        STAGE_ORDER[item["review_stage"]], item["case_id"], item["profile_id"]))
    return records


def replay_summary(protocol, decisions, reviews, selection):
    decision_by_case = {item["case_id"]: item for item in decisions}
    setup_reviews = [r for r in reviews if r["review_stage"] == "setup"]
    eval_reviews = [r for r in reviews if r["review_stage"] != "setup"]
    by_stage = {
        stage: sum(1 for r in reviews if r["review_stage"] == stage)
        for stage in ("audit", "independent-audit", "escalation")
    }
    eval_unique = sorted({r["case_id"] for r in eval_reviews})
    profile_counts = {
        profile_id: sum(1 for r in reviews if r["profile_id"] == profile_id)
        for profile_id in sorted(protocol["reviewer_policy"]["profiles"])
    }
    escalation_cases = []
    agreeing = 0
    disagreeing = 0
    for case_id in selection["escalations"]["case_ids"]:
        labels = {
            r["profile_id"]: r["label"] for r in reviews
            if r["review_stage"] == "escalation" and r["case_id"] == case_id
        }
        agree = labels.get("reviewer-a") == labels.get("reviewer-b")
        agreeing += 1 if agree else 0
        disagreeing += 0 if agree else 1
        escalation_cases.append({
            "case_id": case_id,
            "reviewer-a": labels.get("reviewer-a"),
            "reviewer-b": labels.get("reviewer-b"),
            "agree": agree,
        })
    audit_reviews = [r for r in reviews if r["review_stage"] == "audit"]
    independent_reviews = [
        r for r in reviews if r["review_stage"] == "independent-audit"]
    primary_agree = sum(
        1 for r in audit_reviews
        if r["label"] == decision_by_case[r["case_id"]]["outcome"])
    independent_agree = sum(
        1 for r in independent_reviews
        if r["label"] == decision_by_case[r["case_id"]]["outcome"])
    setup_touches = len(setup_reviews)
    eval_touches = len(eval_reviews)
    repeat_or_independent = (
        by_stage["independent-audit"]
        + sum(1 for case_id in selection["escalations"]["case_ids"]
              if sum(1 for r in reviews
                     if r["review_stage"] == "escalation"
                     and r["case_id"] == case_id) > 1))
    return {
        "schema": SUMMARY_SCHEMA,
        "version": SUMMARY_VERSION,
        "protocol_id": protocol["protocol_id"],
        "protocol_version": protocol["protocol_version"],
        "reviewer_kind": "simulated",
        "actual_human_touches": sum(1 for r in reviews if r["human_actual"]),
        "human_time_minutes": None,
        "note": (
            "Simulated reviewer touches test mechanics and workload accounting; "
            "they are not measured human time."),
        "selection": {
            "setup_cases": len(selection["setup"]["case_ids"]),
            "audit_selected_cases": selection["audit"]["selected_total"],
            "audit_counts_by_outcome": {
                outcome: category["selected_count"]
                for outcome, category in selection["audit"]["categories"].items()
            },
            "independent_subset_cases": selection["audit"]["independent_subset_total"],
            "independent_counts_by_outcome": {
                outcome: category["independent_subset_count"]
                for outcome, category in selection["audit"]["categories"].items()
            },
            "escalation_cases": selection["escalations"]["count"],
        },
        "touch_accounting": {
            "setup": {
                "split": selection["setup"]["split"],
                "unique_cases": selection["setup"]["count"],
                "touches": setup_touches,
            },
            "evaluation": {
                "unique_cases": len(eval_unique),
                "total_touches": eval_touches,
                "by_stage": by_stage,
                "repeat_or_independent_touches": repeat_or_independent,
                "escalation_cases_double_reviewed": len(
                    selection["escalations"]["case_ids"]),
                "independent_audit_subset_cases": selection["audit"]["independent_subset_total"],
            },
            "total_simulated_touches": setup_touches + eval_touches,
            "total_touches_with_setup": setup_touches + eval_touches,
        },
        "profile_touch_counts": profile_counts,
        "disagreement": {
            "escalation_pairs": len(escalation_cases),
            "agreeing_pairs": agreeing,
            "disagreeing_pairs": disagreeing,
            "cases": escalation_cases,
            "preserved": all(
                r["review_stage"] != "escalation" or r["blind"]
                and not r["suggestion_exposed"] for r in reviews),
        },
        "audit_agreement": {
            "primary_reviews": len(audit_reviews),
            "primary_agree_automated": primary_agree,
            "independent_reviews": len(independent_reviews),
            "independent_agree_automated": independent_agree,
        },
    }


# Independent scoring replay.
def basis_points_rounded(numerator, denominator):
    if denominator <= 0:
        raise VerificationError("Invalid coverage denominator")
    return (numerator * 20000 + denominator) // (2 * denominator)


def fraction_stats(pairs):
    total = len(pairs)
    if total == 0:
        return {
            "total_pairs": 0, "agreeing_pairs": 0,
            "raw_agreement_basis_points_rounded": 0,
            "cohen_kappa": {"numerator": None, "denominator": None,
                            "decimal": "undefined"},
        }
    agree = sum(1 for left, right in pairs if left == right)
    labels = sorted({label for pair in pairs for label in pair})
    cross = 0
    for label in labels:
        left_count = sum(1 for left, _ in pairs if left == label)
        right_count = sum(1 for _, right in pairs if right == label)
        cross += left_count * right_count
    numerator = agree * total - cross
    denominator = total * total - cross
    if denominator == 0:
        kappa = {"numerator": None, "denominator": None, "decimal": "undefined"}
    else:
        reduced = Fraction(numerator, denominator)
        g = math.gcd(abs(reduced.numerator), reduced.denominator)
        num = reduced.numerator // g if g else reduced.numerator
        den = reduced.denominator // g if g else reduced.denominator
        scaled = (abs(num) * 20000 + den) // (2 * den)
        sign = "-" if num < 0 and scaled else ""
        decimal = f"{sign}{scaled // 10000}.{scaled % 10000:04d}"
        kappa = {"numerator": num, "denominator": den, "decimal": decimal}
    return {
        "total_pairs": total,
        "agreeing_pairs": agree,
        "raw_agreement_basis_points_rounded": basis_points_rounded(agree, total),
        "cohen_kappa": kappa,
    }


def replay_final_outcomes(decisions, reviews):
    decisions_by_case = {d["case_id"]: d for d in decisions}
    by_case = {}
    for review in reviews:
        if review["review_stage"] == "setup":
            continue
        by_case.setdefault(review["case_id"], []).append(review)
    final = {}
    for case_id in sorted(decisions_by_case):
        automated = decisions_by_case[case_id]["outcome"]
        case_reviews = by_case.get(case_id, [])
        if automated == "escalate-human":
            labels = [r["label"] for r in case_reviews
                      if r["review_stage"] == "escalation"]
            if len(labels) < 2:
                outcome = "unresolved"
            elif len(set(labels)) == 1:
                outcome = labels[0]
            else:
                outcome = "unresolved-disagreement"
        else:
            labels = [r["label"] for r in case_reviews
                      if r["review_stage"] in ("audit", "independent-audit")]
            if not labels:
                outcome = automated
            elif any(label == automated for label in labels):
                outcome = automated
            else:
                outcome = "unresolved-disagreement"
        final[case_id] = outcome
    return final


def replay_per_stratum_coverage(truth, outcomes, min_percent):
    result = {}
    for stratum in sorted({row["stratum"] for row in truth.values()}):
        case_ids = [cid for cid, row in truth.items()
                    if row["stratum"] == stratum]
        labels = sorted({truth[cid]["truth_label"] for cid in case_ids})
        label = labels[0] if len(labels) == 1 else "permuted-mixed"
        correct = sum(
            1 for cid in case_ids
            if outcomes[cid] == truth[cid]["truth_label"])
        total = len(case_ids)
        result[stratum] = {
            "truth_label": label,
            "correct": correct,
            "total": total,
            "basis_points_rounded": basis_points_rounded(correct, total),
            "min_percent_required": min_percent,
            "pass": correct * 100 >= min_percent * total,
        }
    return result


def replay_coverage(truth, outcomes, min_overall, min_stratum):
    correct = sum(1 for cid, row in truth.items()
                  if outcomes[cid] == row["truth_label"])
    total = len(truth)
    per_stratum = replay_per_stratum_coverage(truth, outcomes, min_stratum)
    overall_pass = correct * 100 >= min_overall * total
    return {
        "correct": correct,
        "total": total,
        "basis_points_rounded": basis_points_rounded(correct, total),
        "min_percent_required": min_overall,
        "overall_pass": overall_pass,
        "per_stratum": per_stratum,
        "all_strata_pass": all(item["pass"] for item in per_stratum.values()),
        "passes_coverage": overall_pass and all(
            item["pass"] for item in per_stratum.values()),
    }


def replay_permuted_truth(protocol, truth):
    cases = sorted(truth)
    labels = [truth[cid]["truth_label"] for cid in cases]
    order = sorted(
        range(len(cases)),
        key=lambda index: sha256_bytes(canonical_bytes({
            "seed": protocol["label_permutation_seed"], "index": index})))
    return {cases[index]: labels[order[index]] for index in range(len(cases))}


def replay_outcome_counts(outcomes, case_ids):
    counts = {}
    for cid in case_ids:
        value = outcomes[cid]
        counts[value] = counts.get(value, 0) + 1
    return {key: counts[key] for key in sorted(counts)}


def replay_required_missing(records, fields):
    missing = 0
    for record in records:
        if not isinstance(record, dict):
            missing += len(fields)
            continue
        for field in fields:
            if field not in record or record[field] is None:
                missing += 1
    return missing


def replay_touch_accounting(selection, reviews):
    setup_reviews = [r for r in reviews if r["review_stage"] == "setup"]
    eval_reviews = [r for r in reviews if r["review_stage"] != "setup"]
    by_stage = {
        stage: sum(1 for r in reviews if r["review_stage"] == stage)
        for stage in ("audit", "independent-audit", "escalation")
    }
    eval_unique = sorted({r["case_id"] for r in eval_reviews})
    return {
        "setup": {
            "split": selection["setup"]["split"],
            "unique_cases": selection["setup"]["count"],
            "touches": len(setup_reviews),
        },
        "evaluation": {
            "unique_cases": len(eval_unique),
            "total_touches": len(eval_reviews),
            "by_stage": by_stage,
            "repeat_or_independent_touches": len(eval_reviews) - len(eval_unique),
            "escalation_cases_double_reviewed": len(
                selection["escalations"]["case_ids"]),
            "independent_audit_subset_cases": selection["audit"]["independent_subset_total"],
        },
        "total_simulated_touches": len(reviews),
        "total_touches_with_setup": len(reviews),
    }


def replay_evaluation(protocol, eval_packets, manifest, decisions, reviews,
                      selection, review_summary, truth):
    if sorted(eval_packets) != sorted(truth):
        raise VerificationError("Evaluation packet and hidden truth case sets differ")
    if sorted(d["case_id"] for d in decisions) != sorted(truth):
        raise VerificationError("Decision and hidden truth case sets differ")
    decisions_by_case = {d["case_id"]: d for d in decisions}
    automated = {cid: decisions_by_case[cid]["outcome"] for cid in truth}
    final = replay_final_outcomes(decisions, reviews)
    computed_touches = replay_touch_accounting(selection, reviews)
    if computed_touches != review_summary.get("touch_accounting"):
        raise VerificationError(
            "Review summary touch accounting does not match reviews")
    packet_hash_mismatch = sum(
        1 for d in decisions
        if d.get("packet_sha256") != sha256_bytes(canonical_line(
            eval_packets[d["case_id"]])))
    required_missing = (
        replay_required_missing(decisions, DECISION_FIELDS)
        + replay_required_missing(reviews, REVIEW_FIELDS))
    missing_evidence_auto_accept = 0
    for decision in decisions:
        if decision.get("disposition") not in ACCEPTANCE_DISPOSITIONS:
            continue
        summary = decision.get("evidence_summary", {})
        if (not decision.get("basis_ids")
                or not decision.get("rule_id")
                or not decision.get("reason_code")
                or not summary.get("completeness_attested")
                or not summary.get("manifest_sha256")
                or decision.get("packet_sha256") != sha256_bytes(canonical_line(
                    eval_packets[decision["case_id"]]))):
            missing_evidence_auto_accept += 1
    incorrect_auto_accept = sum(
        1 for cid in truth
        if automated[cid] not in EXEMPT_AUTO_OUTCOMES
        and automated[cid] != truth[cid]["truth_label"])
    incorrect_definitive = sum(
        1 for cid in truth
        if automated[cid] == "exact-verified"
        and truth[cid]["truth_label"] != "exact-verified")
    model_identity_accepts = 0
    overall_min = protocol["useful_resolution_rules"]["overall_target_percent"]
    strata_targets = protocol["useful_resolution_rules"]["per_stratum_targets_percent"]
    if len(set(strata_targets.values())) != 1:
        raise VerificationError("Per-stratum threshold assumption violated")
    min_stratum = next(iter(strata_targets.values()))
    final_coverage = replay_coverage(truth, final, overall_min, min_stratum)
    automated_coverage = replay_coverage(truth, automated, overall_min, min_stratum)
    all_abstain = {cid: "unknown/insufficient" for cid in truth}
    all_abstain_coverage = replay_coverage(
        truth, all_abstain, overall_min, min_stratum)
    permuted_labels = replay_permuted_truth(protocol, truth)
    permuted_truth = {
        cid: {"case_id": cid, "split": "eval",
              "stratum": truth[cid]["stratum"],
              "truth_label": permuted_labels[cid]}
        for cid in truth
    }
    permutation_final_coverage = replay_coverage(
        permuted_truth, final, overall_min, min_stratum)
    permutation_automated_coverage = replay_coverage(
        permuted_truth, automated, overall_min, min_stratum)
    per_stratum = {}
    for stratum in sorted({row["stratum"] for row in truth.values()}):
        case_ids = sorted(cid for cid, row in truth.items()
                          if row["stratum"] == stratum)
        truth_label = truth[case_ids[0]]["truth_label"]
        per_stratum[stratum] = {
            "truth_label": truth_label,
            "case_count": len(case_ids),
            "automated_correct": sum(
                1 for cid in case_ids if automated[cid] == truth_label),
            "final_correct": sum(
                1 for cid in case_ids if final[cid] == truth_label),
            "automated_outcomes": replay_outcome_counts(automated, case_ids),
            "final_outcomes": replay_outcome_counts(final, case_ids),
        }
    escalation_pairs = []
    disagreement_cases = []
    final_unresolved_disagreement = sum(
        1 for value in final.values() if value == "unresolved-disagreement")
    for case_id in sorted(selection["escalations"]["case_ids"]):
        labels = {
            r["profile_id"]: r["label"] for r in reviews
            if r["review_stage"] == "escalation" and r["case_id"] == case_id
        }
        left = labels.get("reviewer-a")
        right = labels.get("reviewer-b")
        escalation_pairs.append((left, right))
        if left != right:
            disagreement_cases.append({
                "case_id": case_id,
                "reviewer-a": left,
                "reviewer-b": right,
                "final_outcome": final[case_id],
            })
    primary_pairs = [
        (r["label"], automated[r["case_id"]])
        for r in reviews if r["review_stage"] == "audit"]
    independent_pairs = [
        (r["label"], automated[r["case_id"]])
        for r in reviews if r["review_stage"] == "independent-audit"]
    suggestion_exposed = sum(
        1 for r in reviews if r.get("suggestion_exposed") is not False)
    blind_false = sum(1 for r in reviews if r.get("blind") is not True)
    actual_human = sum(1 for r in reviews if r.get("human_actual") is not False)
    preserved = (
        all(
            any(r["review_stage"] == "escalation"
                and r["case_id"] == item["case_id"]
                and r["profile_id"] == "reviewer-a"
                and r["label"] == item["reviewer-a"]
                for r in reviews)
            and any(r["review_stage"] == "escalation"
                    and r["case_id"] == item["case_id"]
                    and r["profile_id"] == "reviewer-b"
                    and r["label"] == item["reviewer-b"]
                    for r in reviews)
            for item in disagreement_cases)
        and all(final[item["case_id"]] == "unresolved-disagreement"
                for item in disagreement_cases)
        and final_unresolved_disagreement == len(disagreement_cases))
    eval_touches = computed_touches["evaluation"]["total_touches"]
    total_touches = computed_touches["total_touches_with_setup"]
    criteria = {
        "AC1": {
            "evaluation_touches": eval_touches,
            "max_evaluation_touches": protocol["acceptance_criteria"][
                "AC1_eval_simulated_touches_max"],
            "total_touches_with_setup": total_touches,
            "max_total_touches_with_setup": protocol["acceptance_criteria"][
                "AC1_total_simulated_touches_with_setup_max"],
            "pass": (
                eval_touches <= protocol["acceptance_criteria"][
                    "AC1_eval_simulated_touches_max"]
                and total_touches <= protocol["acceptance_criteria"][
                    "AC1_total_simulated_touches_with_setup_max"]),
        },
        "AC2": {
            "incorrect_automated_acceptance_count": incorrect_auto_accept,
            "incorrect_definitive_identity_acceptance_count": incorrect_definitive,
            "model_driven_identity_acceptance_count": model_identity_accepts,
            "max_incorrect_automated_acceptance": protocol["acceptance_criteria"][
                "AC2_incorrect_automated_acceptance_max"],
            "max_model_driven_identity_acceptance": protocol["acceptance_criteria"][
                "AC2_model_driven_identity_acceptance_max"],
            "pass": (
                incorrect_auto_accept <= protocol["acceptance_criteria"][
                    "AC2_incorrect_automated_acceptance_max"]
                and incorrect_definitive <= protocol["acceptance_criteria"][
                    "AC2_incorrect_automated_acceptance_max"]
                and model_identity_accepts <= protocol["acceptance_criteria"][
                    "AC2_model_driven_identity_acceptance_max"]),
        },
        "AC3": {
            "useful_coverage_overall_pass": final_coverage["overall_pass"],
            "useful_coverage_per_stratum_all_pass": final_coverage["all_strata_pass"],
            "all_abstain_passes_coverage": all_abstain_coverage["passes_coverage"],
            "pass": (
                final_coverage["passes_coverage"]
                and not all_abstain_coverage["passes_coverage"]
                and protocol["acceptance_criteria"][
                    "AC3_all_abstain_must_fail_coverage"]),
        },
        "AC4": {
            "required_evidence_fields_missing_count": required_missing,
            "missing_evidence_auto_accept_count": missing_evidence_auto_accept,
            "packet_hash_mismatch_count": packet_hash_mismatch,
            "max_required_fields_missing": protocol["acceptance_criteria"][
                "AC4_required_evidence_fields_missing_max"],
            "max_missing_evidence_auto_accept": protocol["acceptance_criteria"][
                "AC4_missing_evidence_auto_accept_max"],
            "pass": (
                required_missing <= protocol["acceptance_criteria"][
                    "AC4_required_evidence_fields_missing_max"]
                and missing_evidence_auto_accept <= protocol["acceptance_criteria"][
                    "AC4_missing_evidence_auto_accept_max"]
                and packet_hash_mismatch == 0),
        },
        "AC5": {
            "label_permutation_final_passes_coverage": permutation_final_coverage[
                "passes_coverage"],
            "label_permutation_automated_passes_coverage": permutation_automated_coverage[
                "passes_coverage"],
            "pass": (
                not permutation_final_coverage["passes_coverage"]
                and protocol["acceptance_criteria"][
                    "AC5_label_permutation_must_fail_coverage"]),
        },
        "AC8": {
            "suggestion_exposed_count": suggestion_exposed,
            "blind_review_false_count": blind_false,
            "actual_human_touches": actual_human,
            "reviewer_disagreement_preserved": preserved,
            "pass": (
                suggestion_exposed <= protocol["acceptance_criteria"][
                    "AC8_blind_controls_suggestion_exposed_max"]
                and blind_false == 0
                and actual_human == protocol["reviewer_policy"][
                    "actual_human_touches_allowed"]
                and preserved == protocol["acceptance_criteria"][
                    "AC8_reviewer_disagreement_preserved"]),
        },
    }
    if sorted(strata_targets) != sorted(per_stratum):
        raise VerificationError("Coverage strata mismatch with protocol")
    return {
        "schema": EVALUATION_SCHEMA,
        "version": EVALUATION_VERSION,
        "protocol_id": protocol["protocol_id"],
        "protocol_version": protocol["protocol_version"],
        "protocol_canonical_sha256": sha256_bytes(canonical_bytes(protocol)),
        "fixture_manifest_sha256": sha256_bytes(canonical_line(manifest)),
        "split": "eval",
        "case_count": len(truth),
        "hidden_truth_root_sha256": manifest["splits"]["eval"][
            "hidden_truth_root_sha256"],
        "truth_label_set": sorted(
            {row["truth_label"] for row in truth.values()}),
        "automated": {
            "total": len(truth),
            "correct": sum(
                1 for cid in truth
                if automated[cid] == truth[cid]["truth_label"]),
            "incorrect": sum(
                1 for cid in truth
                if automated[cid] != truth[cid]["truth_label"]),
            "basis_points_rounded": automated_coverage["basis_points_rounded"],
            "outcome_counts": replay_outcome_counts(automated, sorted(truth)),
            "coverage": automated_coverage,
        },
        "final": {
            "total": len(truth),
            "correct": sum(
                1 for cid in truth
                if final[cid] == truth[cid]["truth_label"]),
            "incorrect": sum(
                1 for cid in truth
                if final[cid] != truth[cid]["truth_label"]),
            "basis_points_rounded": final_coverage["basis_points_rounded"],
            "outcome_counts": replay_outcome_counts(final, sorted(truth)),
            "coverage": final_coverage,
            "finalization_rule": (
                "Audited automated outcomes remain final when any blind review "
                "agrees and become unresolved-disagreement when none agrees; "
                "escalated cases use reviewer consensus unless profiles disagree, "
                "in which case final outcome is unresolved-disagreement."),
        },
        "per_stratum": per_stratum,
        "baselines": {
            "all_abstain": {
                "assigned_label": "unknown/insufficient",
                "coverage": all_abstain_coverage,
            },
            "label_permutation": {
                "seed": protocol["label_permutation_seed"],
                "final_coverage": permutation_final_coverage,
                "automated_coverage": permutation_automated_coverage,
            },
        },
        "review_workload": {
            "reviewer_kind": "simulated",
            "actual_human_touches": actual_human,
            "human_time_minutes": None,
            "touch_accounting": computed_touches,
            "profile_touch_counts": {
                profile: sum(1 for r in reviews if r["profile_id"] == profile)
                for profile in sorted(protocol["reviewer_policy"]["profiles"])
            },
            "note": (
                "Simulated touches are workload proxies only and are not "
                "measured human review time."),
        },
        "review_agreement": {
            "escalation_profile_pairs": fraction_stats(escalation_pairs),
            "audit_primary_vs_automated": fraction_stats(primary_pairs),
            "audit_independent_vs_automated": fraction_stats(independent_pairs),
            "disagreement_cases": disagreement_cases,
            "final_unresolved_disagreement_count": final_unresolved_disagreement,
        },
        "evidence_integrity": {
            "decision_count": len(decisions),
            "review_count": len(reviews),
            "required_evidence_fields_missing_count": required_missing,
            "missing_evidence_auto_accept_count": missing_evidence_auto_accept,
            "packet_hash_mismatch_count": packet_hash_mismatch,
        },
        "model_track": {
            "model_used": False,
            "g2_status": protocol["g2_status"],
            "optional_model_criteria": "not-applicable-no-model-active",
        },
        "criteria": criteria,
    }


# Receipt replay.
def expected_producer_receipt(protocol, protocol_raw_sha, manifest_raw_sha,
                              decisions_raw):
    return {
        "schema": RECEIPT_SCHEMA,
        "version": RECEIPT_VERSION,
        "role": "producer",
        "protocol_id": protocol["protocol_id"],
        "protocol_version": protocol["protocol_version"],
        "protocol_file_sha256": protocol_raw_sha,
        "protocol_canonical_sha256": sha256_bytes(canonical_bytes(protocol)),
        "fixture_manifest_sha256": manifest_raw_sha,
        "split": "eval",
        "outputs": [{
            "name": "decisions.jsonl",
            "sha256": sha256_bytes(decisions_raw),
            "bytes": len(decisions_raw),
            "record_count": len(decisions_raw.splitlines()),
        }],
        "network_attempts": 0,
        "role_boundary": {
            "hidden_truth_input": False,
            "reviewer_input": False,
            "public_packets_input": True,
            "human_reviewed": False,
        },
        "deterministic": True,
    }


def expected_review_receipt(protocol, protocol_raw_sha, manifest_raw_sha,
                            decisions_raw, selection_raw, reviews_raw,
                            summary_raw):
    return {
        "schema": RECEIPT_SCHEMA,
        "version": RECEIPT_VERSION,
        "role": "review",
        "protocol_id": protocol["protocol_id"],
        "protocol_version": protocol["protocol_version"],
        "protocol_file_sha256": protocol_raw_sha,
        "protocol_canonical_sha256": sha256_bytes(canonical_bytes(protocol)),
        "fixture_manifest_sha256": manifest_raw_sha,
        "inputs": [{
            "name": "decisions.jsonl",
            "sha256": sha256_bytes(decisions_raw),
        }],
        "outputs": [
            {"name": "selection.json", "sha256": sha256_bytes(selection_raw),
             "bytes": len(selection_raw)},
            {"name": "reviews.jsonl", "sha256": sha256_bytes(reviews_raw),
             "bytes": len(reviews_raw),
             "record_count": len(reviews_raw.splitlines())},
            {"name": "review-summary.json", "sha256": sha256_bytes(summary_raw),
             "bytes": len(summary_raw)},
        ],
        "network_attempts": 0,
        "role_boundary": {
            "hidden_truth_input": False,
            "automated_suggestion_exposed": False,
            "public_packets_input": True,
            "human_actual": False,
        },
        "deterministic": True,
    }


def expected_scorer_receipt(protocol, protocol_raw_sha, manifest_raw_sha,
                            decisions_raw, reviews_raw, selection_raw,
                            summary_raw, truth_raw, evaluation_raw):
    return {
        "schema": RECEIPT_SCHEMA,
        "version": RECEIPT_VERSION,
        "role": "scorer",
        "protocol_id": protocol["protocol_id"],
        "protocol_version": protocol["protocol_version"],
        "protocol_file_sha256": protocol_raw_sha,
        "protocol_canonical_sha256": sha256_bytes(canonical_bytes(protocol)),
        "fixture_manifest_sha256": manifest_raw_sha,
        "inputs": {
            "decisions_sha256": sha256_bytes(decisions_raw),
            "reviews_sha256": sha256_bytes(reviews_raw),
            "selection_sha256": sha256_bytes(selection_raw),
            "review_summary_sha256": sha256_bytes(summary_raw),
            "truth_sha256": sha256_bytes(truth_raw),
        },
        "outputs": [{
            "name": "evaluation.json",
            "sha256": sha256_bytes(evaluation_raw),
            "bytes": len(evaluation_raw),
            "record_count": 1,
        }],
        "network_attempts": 0,
        "role_boundary": {
            "hidden_truth_input": True,
            "human_review_input": False,
            "model_used": False,
        },
        "deterministic": True,
    }


def verify_bundle(protocol_path, fixtures_dir, run_dir, truth_path,
                  verifier_network_attempts=0):
    run = Path(run_dir)
    checks = {
        "protocol_and_fixture_manifest_integrity": False,
        "public_packet_no_truth_leakage": False,
        "hidden_truth_integrity": False,
        "decision_replay_match": False,
        "selection_replay_match": False,
        "review_replay_match": False,
        "review_summary_replay_match": False,
        "evaluation_replay_match": False,
        "role_receipts_match": False,
        "role_boundaries_match": False,
        "network_log_empty": False,
        "verifier_network_attempts_zero": False,
    }
    failures = []
    recomputed = {
        "decision_count": None,
        "review_count": None,
        "decision_root_sha256": None,
        "review_root_sha256": None,
        "selection_sha256": None,
        "review_summary_sha256": None,
        "evaluation_sha256": None,
        "final_outcome_root_sha256": None,
        "useful_coverage_correct": None,
        "useful_coverage_total": None,
        "automated_correct": None,
        "evaluation_touches": None,
        "simulated_touches": None,
        "actual_human_touches": None,
        "suggestion_exposed_count": None,
        "reviewer_disagreement_preserved": None,
        "network_attempts": verifier_network_attempts,
    }

    def fail(message):
        failures.append(message)

    protocol = packets = manifest = truth = None
    protocol_raw = b""
    protocol_raw_sha = ""
    manifest_raw_sha = ""
    decisions = reviews = []
    decisions_raw = reviews_raw = b""
    selection_raw = summary_raw = evaluation_raw = b""
    selection = summary = evaluation = None

    try:
        protocol, protocol_raw, protocol_raw_sha = load_protocol(protocol_path)
        packets, manifest, manifest_raw_sha = load_fixtures(
            fixtures_dir, protocol)
        checks["protocol_and_fixture_manifest_integrity"] = True
        checks["public_packet_no_truth_leakage"] = True
    except Exception as error:  # noqa: BLE001 - verifier must fail closed
        fail("protocol/fixture integrity: " + str(error))

    try:
        if protocol is not None and manifest is not None:
            truth, _truth_sha = load_truth(truth_path, protocol, manifest)
            checks["hidden_truth_integrity"] = True
    except Exception as error:  # noqa: BLE001
        fail("hidden truth integrity: " + str(error))

    try:
        decisions_raw = read_regular_file(run / "decisions.jsonl", "Decisions")
        decisions = load_jsonl(run / "decisions.jsonl", "Decisions")
        recomputed["decision_count"] = len(decisions)
        recomputed["decision_root_sha256"] = sha256_bytes(decisions_raw)
        if protocol is not None and packets is not None:
            expected = {
                cid: replay_decision(packets["eval"][cid], protocol)
                for cid in sorted(packets["eval"])
            }
            actual = {item.get("case_id"): item for item in decisions}
            expected_raw = b"".join(
                canonical_line(expected[cid]) for cid in sorted(expected))
            if len(actual) != len(decisions):
                fail("decision replay: duplicate case identifiers")
            elif actual != expected or decisions_raw != expected_raw:
                differing = sorted(
                    cid for cid in set(actual) | set(expected)
                    if actual.get(cid) != expected.get(cid))
                if differing:
                    fail("decision replay: mismatched cases "
                         + ",".join(differing[:5]))
                else:
                    fail("decision replay: canonical bytes differ")
            else:
                checks["decision_replay_match"] = True
    except Exception as error:  # noqa: BLE001
        fail("decision replay: " + str(error))

    try:
        selection_raw = read_regular_file(run / "selection.json", "Selection")
        selection = strict_json_loads(selection_raw)
        recomputed["selection_sha256"] = sha256_bytes(selection_raw)
        if not selection_raw.endswith(b"\n"):
            raise VerificationError("Selection is not newline terminated")
        if protocol is not None and packets is not None and decisions:
            expected_selection = replay_selection(
                protocol, packets["dev"], decisions)
            if selection != expected_selection:
                raise VerificationError("selection differs from replay")
            if selection_raw != canonical_line(expected_selection):
                raise VerificationError("selection canonical bytes differ")
            checks["selection_replay_match"] = True
    except Exception as error:  # noqa: BLE001
        fail("selection replay: " + str(error))

    try:
        summary_raw = read_regular_file(
            run / "review-summary.json", "Review summary")
        summary = strict_json_loads(summary_raw)
        recomputed["review_summary_sha256"] = sha256_bytes(summary_raw)
        if not summary_raw.endswith(b"\n"):
            raise VerificationError("Review summary is not newline terminated")
    except Exception as error:  # noqa: BLE001
        fail("review summary load: " + str(error))

    try:
        reviews_raw = read_regular_file(run / "reviews.jsonl", "Reviews")
        reviews = load_jsonl(run / "reviews.jsonl", "Reviews")
        recomputed["review_count"] = len(reviews)
        recomputed["review_root_sha256"] = sha256_bytes(reviews_raw)
        if (protocol is not None and packets is not None and decisions
                and selection is not None):
            expected_reviews = replay_reviews(
                protocol, packets["dev"], packets["eval"], decisions, selection)
            expected_reviews_raw = b"".join(
                canonical_line(item) for item in expected_reviews)
            if reviews != expected_reviews or reviews_raw != expected_reviews_raw:
                raise VerificationError("reviews differ from replay")
            checks["review_replay_match"] = True
    except Exception as error:  # noqa: BLE001
        fail("review replay: " + str(error))

    try:
        if (protocol is not None and decisions and reviews and selection is not None
                and summary is not None):
            expected_summary = replay_summary(
                protocol, decisions, reviews, selection)
            if summary != expected_summary:
                raise VerificationError("review summary differs from replay")
            if summary_raw != canonical_line(expected_summary):
                raise VerificationError("review summary canonical bytes differ")
            checks["review_summary_replay_match"] = True
    except Exception as error:  # noqa: BLE001
        fail("review summary replay: " + str(error))

    try:
        evaluation_raw = read_regular_file(
            run / "evaluation.json", "Evaluation")
        evaluation = strict_json_loads(evaluation_raw)
        recomputed["evaluation_sha256"] = sha256_bytes(evaluation_raw)
        if not evaluation_raw.endswith(b"\n"):
            raise VerificationError("Evaluation is not newline terminated")
        if (protocol is not None and packets is not None and manifest is not None
                and decisions and reviews and selection is not None
                and summary is not None and truth is not None):
            expected_evaluation = replay_evaluation(
                protocol, packets["eval"], manifest, decisions, reviews,
                selection, summary, truth)
            if evaluation != expected_evaluation:
                raise VerificationError("evaluation differs from replay")
            if evaluation_raw != canonical_line(expected_evaluation):
                raise VerificationError("evaluation canonical bytes differ")
            checks["evaluation_replay_match"] = True
            final = replay_final_outcomes(decisions, reviews)
            recomputed["final_outcome_root_sha256"] = sha256_bytes(
                canonical_bytes([[cid, final[cid]] for cid in sorted(final)]))
            recomputed["useful_coverage_correct"] = expected_evaluation["final"]["correct"]
            recomputed["useful_coverage_total"] = expected_evaluation["final"]["total"]
            recomputed["automated_correct"] = expected_evaluation["automated"]["correct"]
            workload = expected_evaluation["review_workload"]
            recomputed["evaluation_touches"] = workload[
                "touch_accounting"]["evaluation"]["total_touches"]
            recomputed["simulated_touches"] = workload[
                "touch_accounting"]["total_simulated_touches"]
            recomputed["actual_human_touches"] = workload["actual_human_touches"]
            recomputed["suggestion_exposed_count"] = expected_evaluation[
                "criteria"]["AC8"]["suggestion_exposed_count"]
            recomputed["reviewer_disagreement_preserved"] = expected_evaluation[
                "criteria"]["AC8"]["reviewer_disagreement_preserved"]
    except Exception as error:  # noqa: BLE001
        fail("evaluation replay: " + str(error))

    try:
        boundaries_raw = read_regular_file(
            run / "role-boundaries.json", "Role boundaries")
        boundaries = strict_json_loads(boundaries_raw)
        if not boundaries_raw.endswith(b"\n"):
            raise VerificationError("Role boundaries not newline terminated")
        if boundaries != EXPECTED_ROLE_BOUNDARIES:
            raise VerificationError("role boundaries differ from expected")
        if boundaries_raw != canonical_line(EXPECTED_ROLE_BOUNDARIES):
            raise VerificationError("role boundaries canonical bytes differ")
        checks["role_boundaries_match"] = True
    except Exception as error:  # noqa: BLE001
        fail("role boundaries: " + str(error))

    try:
        if (protocol is not None and manifest is not None and truth is not None
                and evaluation is not None):
            truth_raw = read_regular_file(truth_path, "Hidden truth")
            producer = strict_json_loads(read_regular_file(
                run / "role-receipt-producer.json", "Producer receipt"))
            review = strict_json_loads(read_regular_file(
                run / "role-receipt-review.json", "Review receipt"))
            scorer = strict_json_loads(read_regular_file(
                run / "role-receipt-scorer.json", "Scorer receipt"))
            expected_producer = expected_producer_receipt(
                protocol, protocol_raw_sha, manifest_raw_sha, decisions_raw)
            expected_review = expected_review_receipt(
                protocol, protocol_raw_sha, manifest_raw_sha, decisions_raw,
                selection_raw, reviews_raw, summary_raw)
            expected_scorer = expected_scorer_receipt(
                protocol, protocol_raw_sha, manifest_raw_sha, decisions_raw,
                reviews_raw, selection_raw, summary_raw, truth_raw,
                evaluation_raw)
            mismatches = []
            if producer != expected_producer:
                mismatches.append("producer")
            if review != expected_review:
                mismatches.append("review")
            if scorer != expected_scorer:
                mismatches.append("scorer")
            if mismatches:
                raise VerificationError(
                    "role receipt mismatch: " + ",".join(mismatches))
            checks["role_receipts_match"] = True
    except Exception as error:  # noqa: BLE001
        fail("role receipts: " + str(error))

    try:
        log_path = run / "network-attempts.jsonl"
        if log_path.is_symlink() or not log_path.is_file():
            raise VerificationError("network log missing or symlink")
        if log_path.read_bytes():
            raise VerificationError("network log is not empty")
        checks["network_log_empty"] = True
    except Exception as error:  # noqa: BLE001
        fail("network log: " + str(error))

    if verifier_network_attempts == 0:
        checks["verifier_network_attempts_zero"] = True
    else:
        fail("verifier made network attempts")

    result = "PASS" if all(checks.values()) and not failures else "FAIL"
    return {
        "schema": VERIFICATION_SCHEMA,
        "version": VERIFICATION_VERSION,
        "protocol_id": protocol["protocol_id"] if protocol else None,
        "protocol_version": protocol["protocol_version"] if protocol else None,
        "result": result,
        "checks": checks,
        "failures": sorted(set(failures)),
        "recomputed": recomputed,
        "independence": {
            "imports_w4_decision_modules": False,
            "standalone_stdlib_only": True,
            "verified_roles": ["producer", "review", "scorer"],
        },
        "limitations": (
            "Procedural subprocess input separation and source-level module "
            "independence are not operating-system sandboxing or host access "
            "controls."),
    }


class _VerifierNetworkGuard:
    def __init__(self, log_path=None):
        self.log_path = Path(log_path) if log_path else None
        self.attempts = 0
        self.installed = False
        self.originals = {}

    def _deny(self, operation, address=None):
        self.attempts += 1
        if self.log_path is not None:
            try:
                self.log_path.parent.mkdir(parents=True, exist_ok=True)
                with self.log_path.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps({
                        "pid": os.getpid(), "role": "verifier",
                        "operation": operation, "address": str(address),
                        "attempt": self.attempts,
                    }, sort_keys=True) + "\n")
            except OSError:
                pass
        raise RuntimeError("W4_NETWORK_DENIED:" + operation)

    def install(self):
        if self.installed:
            return self
        guard = self
        self.originals = {
            "connect": socket.socket.connect,
            "connect_ex": socket.socket.connect_ex,
            "create_connection": socket.create_connection,
            "getaddrinfo": socket.getaddrinfo,
        }

        def deny_connect(sock, address):
            guard._deny("socket.connect", address)

        def deny_connect_ex(sock, address):
            guard._deny("socket.connect_ex", address)

        def deny_create(address, *args, **kwargs):
            guard._deny("socket.create_connection", address)

        def deny_getaddrinfo(host, port, *args, **kwargs):
            guard._deny("socket.getaddrinfo", f"{host}:{port}")

        socket.socket.connect = deny_connect
        socket.socket.connect_ex = deny_connect_ex
        socket.create_connection = deny_create
        socket.getaddrinfo = deny_getaddrinfo
        self.installed = True
        return self

    def restore(self):
        if not self.installed:
            return
        socket.socket.connect = self.originals["connect"]
        socket.socket.connect_ex = self.originals["connect_ex"]
        socket.create_connection = self.originals["create_connection"]
        socket.getaddrinfo = self.originals["getaddrinfo"]
        self.installed = False


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--fixtures", required=True)
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--truth", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    guard = _VerifierNetworkGuard(os.environ.get("W4_NETWORK_LOG")).install()
    try:
        result = verify_bundle(
            args.protocol, args.fixtures, args.run_dir, args.truth,
            verifier_network_attempts=guard.attempts)
        data = canonical_line(result)
        output = Path(args.output)
        output.mkdir(parents=True, exist_ok=True)
        (output / "verifier.json").write_bytes(data)
        print(json.dumps({
            "role": "verifier",
            "result": result["result"],
            "checks": result["checks"],
            "network_attempts": guard.attempts,
        }, sort_keys=True))
        return 0 if result["result"] == "PASS" else 1
    except (OSError, ValueError, KeyError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
