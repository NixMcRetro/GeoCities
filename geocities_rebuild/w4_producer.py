"""Deterministic dependency-free evidence assessor for the W4 demonstration.

This module implements the frozen deterministic rules over public synthetic
packets. It never reads hidden truth, reviewer records or real archive data.
"""
import argparse
import json
from pathlib import Path
import sys

from geocities_rebuild.w4_fixtures import (
    canonical_bytes,
    canonical_line,
    load_protocol,
    load_public_fixtures,
    sha256_bytes,
)
from geocities_rebuild.w4_netguard import install_from_env


DECISION_SCHEMA = "geocities.w4.synthetic.decision"
DECISION_VERSION = "1.0"
RECEIPT_SCHEMA = "geocities.w4.synthetic.role-receipt"
RECEIPT_VERSION = "1.0"
DECISION_FIELDS = (
    "schema", "version", "case_id", "packet_sha256", "protocol_id",
    "protocol_version", "rule_set_id", "rule_set_version", "rule_id",
    "outcome", "disposition", "reason_code", "basis_ids", "evidence_summary",
    "sufficiency", "evidence_scope", "automated", "human_reviewed",
)


def _basis_ids(packet: dict, rule_id: str) -> list:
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


def assess_packet(packet: dict, protocol: dict) -> dict:
    """Apply the frozen deterministic rule priority to one packet."""
    evidence = packet["evidence"]
    rule_set = protocol["rule_set"]
    exact = evidence["exact_candidates"]
    distinct_digests = sorted({item["payload_sha256"] for item in exact})
    duplicate_copies = sum(1 for item in exact if item["duplicate_copy"])

    if evidence["reference_error"] is not None:
        rule_id = "reference_error_refusal"
        outcome = "unsupported/malformed"
        reason_code = "reference-error:" + evidence["reference_error"]["kind"]
    elif not evidence["completeness"]["attested"]:
        rule_id = "incomplete_packet_escalation"
        outcome = "escalate-human"
        reason_code = (
            "incomplete-packet:" + evidence["completeness"]["missing_reason"])
    elif len(distinct_digests) > 1:
        rule_id = "exact_candidate_digest_conflict"
        outcome = "ambiguous/conflicting"
        reason_code = "exact-digest-conflict"
    elif len(distinct_digests) == 1:
        rule_id = "exact_candidate_unique_acceptance"
        outcome = "exact-verified"
        reason_code = "exact-digest-match"
    elif evidence["temporal_claims"]:
        rule_id = "temporal_uncertainty_abstention"
        outcome = "unknown/insufficient"
        reason_code = "temporal-uncertainty"
    elif evidence["contextual_candidates"]:
        rule_id = "contextual_only_scope_limited"
        outcome = "contextual-only"
        reason_code = "contextual-candidates-only"
    elif not exact:
        rule_id = "complete_no_evidence_scope_limited"
        outcome = "no-evidence-in-packet"
        reason_code = "bounded-no-evidence"
    else:
        rule_id = "unclassified_escalation"
        outcome = "escalate-human"
        reason_code = "unclassified-evidence-pattern"

    if rule_id not in rule_set["priority"]:
        raise ValueError("Unknown W4 decision rule: " + rule_id)
    if outcome not in protocol["outcomes"]:
        raise ValueError("Unknown W4 outcome: " + outcome)
    disposition = protocol["outcome_dispositions"][outcome]
    packet_sha = sha256_bytes(canonical_line(packet))
    completeness = evidence["completeness"]
    summary = {
        "completeness_attested": completeness["attested"],
        "manifest_sha256": completeness["manifest_sha256"],
        "missing_reason": completeness["missing_reason"],
        "reference_error_kind": (
            evidence["reference_error"]["kind"]
            if evidence["reference_error"] is not None else None),
        "exact_candidate_count": len(exact),
        "exact_distinct_payload_count": len(distinct_digests),
        "duplicate_copy_count": duplicate_copies,
        "contextual_candidate_count": len(evidence["contextual_candidates"]),
        "temporal_claim_count": len(evidence["temporal_claims"]),
        "temporal_conflict": any(
            claim["conflict"] for claim in evidence["temporal_claims"]),
    }
    decision = {
        "schema": DECISION_SCHEMA,
        "version": DECISION_VERSION,
        "case_id": packet["case_id"],
        "packet_sha256": packet_sha,
        "protocol_id": protocol["protocol_id"],
        "protocol_version": protocol["protocol_version"],
        "rule_set_id": rule_set["id"],
        "rule_set_version": rule_set["version"],
        "rule_id": rule_id,
        "outcome": outcome,
        "disposition": disposition,
        "reason_code": reason_code,
        "basis_ids": _basis_ids(packet, rule_id),
        "evidence_summary": summary,
        "sufficiency": (
            "complete-attested" if completeness["attested"]
            else "incomplete-unattested"),
        "evidence_scope": protocol["evidence_scope"],
        "automated": True,
        "human_reviewed": False,
    }
    if tuple(decision.keys()) != DECISION_FIELDS:
        raise ValueError("Decision field order changed unexpectedly")
    return decision


def produce_decisions(protocol: dict, packets: dict, split: str = "eval") -> list:
    return [assess_packet(packets[split][case_id], protocol)
            for case_id in sorted(packets[split])]


def decision_jsonl(decisions: list) -> bytes:
    return b"".join(canonical_line(item) for item in decisions)


def validate_decision_record(decision: dict, protocol: dict) -> None:
    if not isinstance(decision, dict) or set(decision) != set(DECISION_FIELDS):
        raise ValueError("Invalid W4 decision fields")
    if decision["schema"] != DECISION_SCHEMA or decision["version"] != DECISION_VERSION:
        raise ValueError("Unsupported W4 decision schema/version")
    if decision["outcome"] not in protocol["outcomes"]:
        raise ValueError("Invalid W4 decision outcome")
    if decision["disposition"] != protocol["outcome_dispositions"][decision["outcome"]]:
        raise ValueError("Invalid W4 decision disposition")
    for field in DECISION_FIELDS:
        if field not in decision or decision[field] is None:
            raise ValueError("Missing required W4 decision field: " + field)
    if not isinstance(decision["basis_ids"], list) or not decision["basis_ids"]:
        raise ValueError("Missing W4 decision basis IDs")
    if decision["automated"] is not True or decision["human_reviewed"] is not False:
        raise ValueError("Invalid W4 decision role flags")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--fixtures", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--split", default="eval", choices=("dev", "eval"))
    args = parser.parse_args(argv)
    guard = install_from_env("producer")
    try:
        protocol, protocol_raw, protocol_raw_sha = load_protocol(args.protocol)
        packets, manifest, manifest_raw_sha = load_public_fixtures(
            args.fixtures, protocol)
        decisions = produce_decisions(protocol, packets, args.split)
        for decision in decisions:
            validate_decision_record(decision, protocol)
        data = decision_jsonl(decisions)
        output = Path(args.output)
        output.mkdir(parents=True, exist_ok=True)
        decisions_path = output / "decisions.jsonl"
        decisions_path.write_bytes(data)
        receipt = {
            "schema": RECEIPT_SCHEMA,
            "version": RECEIPT_VERSION,
            "role": "producer",
            "protocol_id": protocol["protocol_id"],
            "protocol_version": protocol["protocol_version"],
            "protocol_file_sha256": protocol_raw_sha,
            "protocol_canonical_sha256": sha256_bytes(canonical_bytes(protocol)),
            "fixture_manifest_sha256": manifest_raw_sha,
            "split": args.split,
            "outputs": [{
                "name": "decisions.jsonl",
                "sha256": sha256_bytes(data),
                "bytes": len(data),
                "record_count": len(decisions),
            }],
            "network_attempts": guard.attempts,
            "role_boundary": {
                "hidden_truth_input": False,
                "reviewer_input": False,
                "public_packets_input": True,
                "human_reviewed": False,
            },
            "deterministic": True,
        }
        (output / "role-receipt-producer.json").write_bytes(canonical_line(receipt))
        print(json.dumps({
            "role": "producer",
            "records": len(decisions),
            "decisions_sha256": sha256_bytes(data),
            "network_attempts": guard.attempts,
        }, sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
