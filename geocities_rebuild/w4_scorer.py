"""Independent scoring, controls and acceptance metrics for W4 synthetic demo.

The scorer receives hidden synthetic truth after the producer and reviewer
roles have completed. It computes aggregate metrics only and never changes
frozen protocol thresholds.
"""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import sys

from geocities_rebuild.w4_fixtures import (
    canonical_bytes,
    canonical_line,
    load_protocol,
    load_public_fixtures,
    sha256_bytes,
    strict_json_loads,
    validate_hidden_truth_file,
)
from geocities_rebuild.w4_netguard import install_from_env


EVALUATION_SCHEMA = "geocities.w4.synthetic.evaluation"
EVALUATION_VERSION = "1.0"
RECEIPT_SCHEMA = "geocities.w4.synthetic.role-receipt"
RECEIPT_VERSION = "1.0"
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
EXEMPT_AUTO_OUTCOMES = {"escalate-human", "unresolved", "unresolved-disagreement"}
ACCEPTANCE_DISPOSITIONS = {"definitive", "scope-limited", "conflict-detected"}


def load_jsonl(path) -> list:
    source = Path(path)
    if source.is_symlink():
        raise ValueError("JSONL input must not be a symlink")
    data = source.read_bytes()
    if not data:
        return []
    records = []
    for line in data.splitlines():
        if not line:
            raise ValueError("Blank JSONL line")
        records.append(strict_json_loads(line))
    return records


def basis_points_rounded(numerator: int, denominator: int) -> int:
    if denominator <= 0:
        raise ValueError("Invalid coverage denominator")
    return (numerator * 20000 + denominator) // (2 * denominator)


def fraction_stats(pairs: list) -> dict:
    total = len(pairs)
    if total == 0:
        return {
            "total_pairs": 0,
            "agreeing_pairs": 0,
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


def finalize_outcomes(decisions: list, reviews: list) -> dict:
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


def _per_stratum_coverage(truth: dict, outcomes: dict,
                          min_percent: int) -> dict:
    strata = sorted({row["stratum"] for row in truth.values()})
    result = {}
    for stratum in strata:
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


def _coverage_block(truth: dict, outcomes: dict, min_overall: int,
                    min_stratum: int) -> dict:
    correct = sum(1 for cid, row in truth.items()
                  if outcomes[cid] == row["truth_label"])
    total = len(truth)
    per_stratum = _per_stratum_coverage(truth, outcomes, min_stratum)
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


def _permute_truth_labels(protocol: dict, truth: dict) -> dict:
    cases = sorted(truth)
    labels = [truth[cid]["truth_label"] for cid in cases]
    order = sorted(
        range(len(cases)),
        key=lambda index: sha256_bytes(canonical_bytes({
            "seed": protocol["label_permutation_seed"], "index": index})))
    return {cases[index]: labels[order[index]] for index in range(len(cases))}


def _outcome_counts(outcomes: dict, case_ids: list) -> dict:
    counts = {}
    for cid in case_ids:
        value = outcomes[cid]
        counts[value] = counts.get(value, 0) + 1
    return {key: counts[key] for key in sorted(counts)}


def _required_fields_missing(records: list, fields: tuple) -> int:
    missing = 0
    for record in records:
        if not isinstance(record, dict):
            missing += len(fields)
            continue
        for field in fields:
            if field not in record or record[field] is None:
                missing += 1
    return missing


def _touch_accounting(selection: dict, reviews: list) -> dict:
    setup_reviews = [r for r in reviews if r["review_stage"] == "setup"]
    eval_reviews = [r for r in reviews if r["review_stage"] != "setup"]
    by_stage = {}
    for stage in ("audit", "independent-audit", "escalation"):
        by_stage[stage] = sum(1 for r in reviews if r["review_stage"] == stage)
    eval_unique = sorted({r["case_id"] for r in eval_reviews})
    repeat = len(eval_reviews) - len(eval_unique)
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
            "repeat_or_independent_touches": repeat,
            "escalation_cases_double_reviewed": len(
                selection["escalations"]["case_ids"]),
            "independent_audit_subset_cases": selection["audit"]["independent_subset_total"],
        },
        "total_simulated_touches": len(reviews),
        "total_touches_with_setup": len(reviews),
    }


def score_bundle(protocol: dict, packets: dict, manifest: dict,
                 decisions: list, reviews: list, selection: dict,
                 review_summary: dict, truth: dict) -> dict:
    eval_packets = packets["eval"]
    if sorted(eval_packets) != sorted(truth):
        raise ValueError("Evaluation packet and hidden truth case sets differ")
    if sorted(d["case_id"] for d in decisions) != sorted(truth):
        raise ValueError("Decision and hidden truth case sets differ")
    decisions_by_case = {d["case_id"]: d for d in decisions}
    automated = {cid: decisions_by_case[cid]["outcome"] for cid in truth}
    final = finalize_outcomes(decisions, reviews)

    computed_touches = _touch_accounting(selection, reviews)
    if computed_touches != review_summary.get("touch_accounting"):
        raise ValueError("Review summary touch accounting does not match reviews")

    packet_hash_mismatch = sum(
        1 for d in decisions
        if d.get("packet_sha256") != sha256_bytes(canonical_line(
            eval_packets[d["case_id"]])))
    required_missing = (
        _required_fields_missing(decisions, DECISION_FIELDS)
        + _required_fields_missing(reviews, REVIEW_FIELDS))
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
    stratum_min = protocol["useful_resolution_rules"]["per_stratum_targets_percent"]
    coverage_rules = protocol["useful_resolution_rules"]
    if len(set(stratum_min.values())) != 1:
        raise ValueError("Per-stratum threshold assumption violated")
    min_stratum = next(iter(stratum_min.values()))
    final_coverage = _coverage_block(
        truth, final, overall_min, min_stratum)
    automated_coverage = _coverage_block(
        truth, automated, overall_min, min_stratum)

    all_abstain = {cid: "unknown/insufficient" for cid in truth}
    all_abstain_coverage = _coverage_block(
        truth, all_abstain, overall_min, min_stratum)

    permuted_labels = _permute_truth_labels(protocol, truth)
    permuted_truth = {
        cid: {"case_id": cid, "split": "eval",
              "stratum": truth[cid]["stratum"],
              "truth_label": permuted_labels[cid]}
        for cid in truth
    }
    permutation_final_coverage = _coverage_block(
        permuted_truth, final, overall_min, min_stratum)
    permutation_automated_coverage = _coverage_block(
        permuted_truth, automated, overall_min, min_stratum)

    per_stratum = {}
    for stratum in sorted({row["stratum"] for row in truth.values()}):
        case_ids = sorted(cid for cid, row in truth.items()
                          if row["stratum"] == stratum)
        truth_label = truth[case_ids[0]]["truth_label"]
        auto_correct = sum(
            1 for cid in case_ids if automated[cid] == truth_label)
        final_correct = sum(
            1 for cid in case_ids if final[cid] == truth_label)
        per_stratum[stratum] = {
            "truth_label": truth_label,
            "case_count": len(case_ids),
            "automated_correct": auto_correct,
            "final_correct": final_correct,
            "automated_outcomes": _outcome_counts(automated, case_ids),
            "final_outcomes": _outcome_counts(final, case_ids),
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
    primary_pairs = []
    independent_pairs = []
    for review in reviews:
        if review["review_stage"] == "audit":
            primary_pairs.append((
                review["label"], automated[review["case_id"]]))
        elif review["review_stage"] == "independent-audit":
            independent_pairs.append((
                review["label"], automated[review["case_id"]]))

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
        and all(
            final[item["case_id"]] == "unresolved-disagreement"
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
    # Ensure the coverage rule target keys match the protocol's frozen strata.
    if sorted(coverage_rules["per_stratum_targets_percent"]) != sorted(
            per_stratum):
        raise ValueError("Coverage strata mismatch with protocol")

    evaluation = {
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
            "outcome_counts": _outcome_counts(automated, sorted(truth)),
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
            "outcome_counts": _outcome_counts(final, sorted(truth)),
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
    return evaluation


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--fixtures", required=True)
    parser.add_argument("--decisions", required=True)
    parser.add_argument("--reviews", required=True)
    parser.add_argument("--selection", required=True)
    parser.add_argument("--review-summary", required=True)
    parser.add_argument("--truth", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    guard = install_from_env("scorer")
    try:
        protocol, _, protocol_raw_sha = load_protocol(args.protocol)
        packets, manifest, manifest_raw_sha = load_public_fixtures(
            args.fixtures, protocol)
        decisions = load_jsonl(args.decisions)
        reviews = load_jsonl(args.reviews)
        selection = strict_json_loads(Path(args.selection).read_bytes())
        review_summary = strict_json_loads(
            Path(args.review_summary).read_bytes())
        truth = validate_hidden_truth_file(
            args.truth, sorted(packets["eval"]),
            manifest["splits"]["eval"], protocol)
        evaluation = score_bundle(
            protocol, packets, manifest, decisions, reviews, selection,
            review_summary, truth)
        data = canonical_line(evaluation)
        output = Path(args.output)
        output.mkdir(parents=True, exist_ok=True)
        (output / "evaluation.json").write_bytes(data)
        receipt = {
            "schema": RECEIPT_SCHEMA,
            "version": RECEIPT_VERSION,
            "role": "scorer",
            "protocol_id": protocol["protocol_id"],
            "protocol_version": protocol["protocol_version"],
            "protocol_file_sha256": protocol_raw_sha,
            "protocol_canonical_sha256": sha256_bytes(canonical_bytes(protocol)),
            "fixture_manifest_sha256": manifest_raw_sha,
            "inputs": {
                "decisions_sha256": sha256_bytes(Path(args.decisions).read_bytes()),
                "reviews_sha256": sha256_bytes(Path(args.reviews).read_bytes()),
                "selection_sha256": sha256_bytes(Path(args.selection).read_bytes()),
                "review_summary_sha256": sha256_bytes(
                    Path(args.review_summary).read_bytes()),
                "truth_sha256": sha256_bytes(Path(args.truth).read_bytes()),
            },
            "outputs": [{
                "name": "evaluation.json",
                "sha256": sha256_bytes(data),
                "bytes": len(data),
                "record_count": 1,
            }],
            "network_attempts": guard.attempts,
            "role_boundary": {
                "hidden_truth_input": True,
                "human_review_input": False,
                "model_used": False,
            },
            "deterministic": True,
        }
        (output / "role-receipt-scorer.json").write_bytes(canonical_line(receipt))
        print(json.dumps({
            "role": "scorer",
            "useful_coverage_basis_points": evaluation["final"][
                "basis_points_rounded"],
            "criteria": {
                key: value["pass"] for key, value in evaluation["criteria"].items()},
            "network_attempts": guard.attempts,
        }, sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
