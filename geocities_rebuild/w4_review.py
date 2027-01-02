"""Deterministic simulated reviewer mechanics and stratified audit selection.

The reviewer profiles are deterministic synthetic mechanisms only. They never
receive hidden truth, automated outcome suggestions or real archive material.
Simulated touches are workload proxies and are not measured human time.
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
    strict_json_loads,
)
from geocities_rebuild.w4_netguard import install_from_env


REVIEW_SCHEMA = "geocities.w4.synthetic.review"
REVIEW_VERSION = "1.0"
SELECTION_SCHEMA = "geocities.w4.synthetic.review-selection"
SELECTION_VERSION = "1.0"
SUMMARY_SCHEMA = "geocities.w4.synthetic.review-summary"
SUMMARY_VERSION = "1.0"
RECEIPT_SCHEMA = "geocities.w4.synthetic.role-receipt"
RECEIPT_VERSION = "1.0"
REVIEW_FIELDS = (
    "schema", "version", "review_id", "review_stage", "case_id",
    "packet_sha256", "profile_id", "profile_identity", "profile_version",
    "reviewer_kind", "human_actual", "blind", "suggestion_exposed", "label",
    "reason_code", "confidence_category", "profile_limitations",
)
STAGE_ORDER = {
    "setup": 0,
    "audit": 1,
    "independent-audit": 2,
    "escalation": 3,
}


def stable_key(seed: str, namespace: str, identifier: str) -> str:
    return sha256_bytes(canonical_bytes([seed, namespace, identifier]))


def stable_order(seed: str, namespace: str, identifiers) -> list:
    return sorted(identifiers,
                  key=lambda item: (stable_key(seed, namespace, item), item))


def _ceil_percent(count: int, percent: int) -> int:
    return (count * percent + 99) // 100


def build_selection(protocol: dict, dev_packets: dict, eval_decisions: list) -> dict:
    setup_policy = protocol["setup_policy"]
    setup_ids = stable_order(
        setup_policy["selection_seed"], "setup", sorted(dev_packets))
    setup_selected = sorted(setup_ids[:setup_policy["review_case_count"]])

    audit_policy = protocol["audit_policy"]
    percent = audit_policy["percent_per_auto_decision_category"]
    minimum = audit_policy["minimum_per_category"]
    subset_count = audit_policy["independent_subset_per_category"]
    by_outcome = {}
    for decision in eval_decisions:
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
        wanted = min(len(case_ids), max(minimum, _ceil_percent(len(case_ids), percent)))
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
        decision["case_id"] for decision in eval_decisions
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


def simulate_profile(packet: dict, profile_id: str) -> tuple[str, str]:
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


def build_review_record(packet: dict, protocol: dict, stage: str,
                        profile_id: str) -> dict:
    profile = protocol["reviewer_policy"]["profiles"][profile_id]
    label, reason = simulate_profile(packet, profile_id)
    review_id = "review-" + sha256_bytes(canonical_bytes([
        stage, packet["case_id"], profile_id]))[:16]
    record = {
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
    if tuple(record.keys()) != REVIEW_FIELDS:
        raise ValueError("Review field order changed unexpectedly")
    return record


def build_reviews(protocol: dict, dev_packets: dict, eval_packets: dict,
                  eval_decisions: list, selection: dict) -> list:
    decision_by_case = {item["case_id"]: item for item in eval_decisions}
    records = []
    for case_id in selection["setup"]["case_ids"]:
        records.append(build_review_record(
            dev_packets[case_id], protocol, "setup", "reviewer-b"))
    for category in selection["audit"]["categories"].values():
        for case_id in category["selected_case_ids"]:
            records.append(build_review_record(
                eval_packets[case_id], protocol, "audit", "reviewer-b"))
        for case_id in category["independent_subset_case_ids"]:
            records.append(build_review_record(
                eval_packets[case_id], protocol, "independent-audit", "reviewer-a"))
    for case_id in selection["escalations"]["case_ids"]:
        if decision_by_case[case_id]["outcome"] != "escalate-human":
            raise ValueError("Escalation selection mismatch")
        for profile_id in selection["escalations"]["profiles"]:
            records.append(build_review_record(
                eval_packets[case_id], protocol, "escalation", profile_id))
    records.sort(key=lambda item: (
        STAGE_ORDER[item["review_stage"]], item["case_id"], item["profile_id"]))
    return records


def review_summary(protocol: dict, decisions: list, reviews: list,
                   selection: dict) -> dict:
    decision_by_case = {item["case_id"]: item for item in decisions}
    setup_reviews = [r for r in reviews if r["review_stage"] == "setup"]
    eval_reviews = [r for r in reviews if r["review_stage"] != "setup"]
    by_stage = {}
    for stage in ("audit", "independent-audit", "escalation"):
        by_stage[stage] = sum(
            1 for r in reviews if r["review_stage"] == stage)
    eval_unique = sorted({r["case_id"] for r in eval_reviews})
    profile_counts = {}
    for profile_id in sorted(protocol["reviewer_policy"]["profiles"]):
        profile_counts[profile_id] = sum(
            1 for r in reviews if r["profile_id"] == profile_id)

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


def validate_review_record(record: dict, protocol: dict) -> None:
    if not isinstance(record, dict) or set(record) != set(REVIEW_FIELDS):
        raise ValueError("Invalid W4 review fields")
    if record["schema"] != REVIEW_SCHEMA or record["version"] != REVIEW_VERSION:
        raise ValueError("Unsupported W4 review schema/version")
    for field in REVIEW_FIELDS:
        if field not in record or record[field] is None:
            raise ValueError("Missing required W4 review field: " + field)
    if record["profile_id"] not in protocol["reviewer_policy"]["profiles"]:
        raise ValueError("Unknown simulated reviewer profile")
    if record["reviewer_kind"] != "simulated" or record["human_actual"] is not False:
        raise ValueError("W4 demonstration permits simulated reviewers only")
    if record["blind"] is not True or record["suggestion_exposed"] is not False:
        raise ValueError("Reviewer simulation must remain blind and unexposed")


def load_decisions(path) -> list:
    data = Path(path).read_bytes()
    if not data:
        return []
    records = []
    for line in data.splitlines():
        if not line:
            raise ValueError("Blank line in decisions JSONL")
        records.append(strict_json_loads(line))
    return records


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--fixtures", required=True)
    parser.add_argument("--decisions", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    guard = install_from_env("review")
    try:
        protocol, protocol_raw, protocol_raw_sha = load_protocol(args.protocol)
        packets, manifest, manifest_raw_sha = load_public_fixtures(
            args.fixtures, protocol)
        decisions = load_decisions(args.decisions)
        for decision in decisions:
            if decision.get("schema") != "geocities.w4.synthetic.decision":
                raise ValueError("Invalid decision record passed to reviewer")
        selection = build_selection(protocol, packets["dev"], decisions)
        for record in selection["audit"]["categories"].values():
            for case_id in record["selected_case_ids"]:
                if case_id not in packets["eval"]:
                    raise ValueError("Unknown eval case in audit selection")
        reviews = build_reviews(
            protocol, packets["dev"], packets["eval"], decisions, selection)
        for record in reviews:
            validate_review_record(record, protocol)
        summary = review_summary(protocol, decisions, reviews, selection)
        output = Path(args.output)
        output.mkdir(parents=True, exist_ok=True)
        selection_bytes = canonical_line(selection)
        review_bytes = b"".join(canonical_line(item) for item in reviews)
        summary_bytes = canonical_line(summary)
        (output / "selection.json").write_bytes(selection_bytes)
        (output / "reviews.jsonl").write_bytes(review_bytes)
        (output / "review-summary.json").write_bytes(summary_bytes)
        receipt = {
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
                "sha256": sha256_bytes(Path(args.decisions).read_bytes()),
            }],
            "outputs": [
                {"name": "selection.json", "sha256": sha256_bytes(selection_bytes),
                 "bytes": len(selection_bytes)},
                {"name": "reviews.jsonl", "sha256": sha256_bytes(review_bytes),
                 "bytes": len(review_bytes), "record_count": len(reviews)},
                {"name": "review-summary.json", "sha256": sha256_bytes(summary_bytes),
                 "bytes": len(summary_bytes)},
            ],
            "network_attempts": guard.attempts,
            "role_boundary": {
                "hidden_truth_input": False,
                "automated_suggestion_exposed": False,
                "public_packets_input": True,
                "human_actual": False,
            },
            "deterministic": True,
        }
        (output / "role-receipt-review.json").write_bytes(canonical_line(receipt))
        print(json.dumps({
            "role": "review",
            "review_records": len(reviews),
            "eval_touches": summary["touch_accounting"]["evaluation"]["total_touches"],
            "total_touches": summary["touch_accounting"]["total_touches_with_setup"],
            "network_attempts": guard.attempts,
        }, sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
