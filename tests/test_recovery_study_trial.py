"""Regression tests for the Phase 1 synthetic R10/R3 recovery trial."""
from dataclasses import replace
import hashlib
import inspect
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest

from recovery_study_trial import (
    BASELINE_ADAPTER_VERSION, CONFIRMED_CLASSES, DEFAULT_GLOBAL_ROW_LIMIT,
    DEFAULT_MAX_CANDIDATES, INFERRED_CLASSES, METHOD_FINGERPRINT, METHOD_NAMES,
    METHOD_VERSION, Outcome, RecoveryBudgetError, ResourceGuard,
    ReconstructionBaselineAdapter, RunBudget, SCHEMA_VERSION, SyntheticAlias,
    SyntheticCapture, SyntheticCase, SyntheticPayloadHint, TEMPORAL_POLICY,
    TEMPORAL_POLICY_FINGERPRINT, TemporalPolicy, Truth, GuardedReader,
    GuardedScratch, MissingView, assess_alias_temporal, build_synthetic_cases,
    host_capacity_preflight, isolate_candidate_view, page_impact_metrics,
    project_candidate_view, run_synthetic_study, run_with_watchdog,
    score_synthetic, serialize_candidate_view, study_fingerprint,
    write_failure_receipt, _METHOD_FUNCS,
)
import recovery_study_trial as trial_impl


def _without_cost(aggregate):
    return {k: v for k, v in aggregate.items() if k != "cost"}


class RecoveryStudyTrialTests(unittest.TestCase):
    def test_synthetic_fixtures_cover_families_and_negative_controls(self):
        cases = build_synthetic_cases()
        self.assertGreaterEqual(len(cases), 100)
        self.assertEqual(len(cases), 126)
        families = {case.scenario_family for case in cases}
        self.assertGreaterEqual(len(families), 16)
        self.assertEqual(len(families), 21)
        for case in cases:
            self.assertIn(case.expected_method, METHOD_NAMES)
            self.assertIn(case.missing.target_url.split(":", 1)[0],
                          ("http", "https", "mailto", "javascript", "ftp", "data", "tel"))
            if (case.missing.target_url.startswith(("http://", "https://"))
                    and "://[" not in case.missing.target_url):
                self.assertIn(".invalid", case.missing.target_url)
        result = run_synthetic_study(cases)
        self.assertEqual(result["result"], "PASS")
        self.assertFalse(result["global_truncated"])
        self.assertEqual(result["budget_receipt"], None)
        score = score_synthetic(cases, result)
        self.assertEqual(score["labelled_cases"], 126)
        self.assertEqual(score["matched_expected"], 126)
        self.assertEqual(score["mismatched"], 0)
        self.assertEqual(score["negative_controls"], 102)
        self.assertEqual(score["negative_control_false_confirmed"], 0)
        self.assertEqual(score["policy_tier_violations"], 0)
        aggregate = result["aggregate"]
        self.assertEqual(aggregate["result"], "PASS")
        self.assertEqual(aggregate["method_version"], METHOD_VERSION)
        self.assertEqual(aggregate["method_fingerprint"], METHOD_FINGERPRINT)
        self.assertEqual(aggregate["case_count"], 126)
        self.assertEqual(aggregate["pairs_evaluated"], 126 * len(METHOD_NAMES))
        self.assertEqual(aggregate["confirmed_url_availability_total"], 24)
        self.assertEqual(aggregate["confirmed_temporally_compatible_total"], 12)
        self.assertEqual(aggregate["inferred_substitution_total"], 24)
        self.assertEqual(aggregate["overflow_pairs_total"], 0)
        self.assertEqual(aggregate["truncated_pairs_total"], 0)
        self.assertFalse(aggregate["visual_fidelity_claimed"])
        methods = aggregate["by_method"]
        self.assertEqual(methods["M0-baseline"]["classes"]["unresolved"], 126)
        self.assertEqual(methods["M1-exact-url"]["confirmed_url_availability"], 18)
        self.assertEqual(methods["M1-exact-url"]["ambiguous"], 6)
        self.assertEqual(methods["M2-dated-alias"]["confirmed_url_availability"], 6)
        self.assertEqual(methods["M2-dated-alias"]["confirmed_temporally_compatible"], 6)
        self.assertEqual(methods["M2-dated-alias"]["ambiguous"], 12)
        self.assertEqual(methods["M3-payload"]["inferred_substitution"], 12)
        self.assertEqual(methods["M3-payload"]["ambiguous"], 6)
        self.assertEqual(methods["M4-contextual"]["inferred_substitution"], 12)
        self.assertEqual(methods["M4-contextual"]["ambiguous"], 12)
        for method in METHOD_NAMES:
            self.assertEqual(methods[method]["policy_tier_violations"], 0)
        # Byte-identical different-URL/host matches are never confirmed.
        for ordinal in (24, 30):  # first case of families 5 and 6
            for method in METHOD_NAMES:
                outcome = [o for o in result["outcomes"]
                           if o.target_ordinal == ordinal and o.method == method][0]
                self.assertNotIn(outcome.classification, CONFIRMED_CLASSES)
        # Same-URL payload conflict is retained, not flattened.
        conflict = [o for o in result["outcomes"]
                    if o.target_ordinal == 12 and o.method == "M1-exact-url"][0]
        self.assertEqual(conflict.classification, "ambiguous")
        self.assertTrue(conflict.conflict)
        # Authored meta-refresh remains observation-only/unresolved.
        meta = [o for o in result["outcomes"]
                if o.target_ordinal == 90 and o.method == "M2-dated-alias"][0]
        self.assertEqual(meta.classification, "unresolved")
        self.assertTrue(meta.observation_only)
        # Deterministic rerun preserves aggregate counts and ledger.
        second = run_synthetic_study(cases)
        self.assertEqual(_without_cost(aggregate), _without_cost(second["aggregate"]))
        self.assertEqual(result["outcomes"], second["outcomes"])
        self.assertEqual(result["ledger"], second["ledger"])
        # Public aggregate is sanitised: no target, host, path, ref, locator or hash.
        text = json.dumps(aggregate)
        tokens = set()
        for case in cases:
            tokens.update((case.missing.case_id, case.missing.page_id,
                           case.missing.original_ref, case.missing.target_url))
            for capture in case.captures:
                tokens.update((capture.url, capture.payload_sha256, capture.source_locator))
            for alias in case.aliases:
                tokens.update((alias.to_url, alias.evidence_locator))
            for capture in case.truth.withheld_captures:
                tokens.update((capture.url, capture.payload_sha256, capture.source_locator))
        for token in tokens:
            self.assertNotIn(token, text)
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)
        self.assertNotIn(".invalid", text)

    def test_ground_truth_isolation_projection_and_frozen_methods(self):
        cases = build_synthetic_cases()
        self.assertEqual(len(cases[0].truth.withheld_captures), 1)
        isolated = isolate_candidate_view(cases[0])
        isolated_text = json.dumps(serialize_candidate_view(isolated))
        self.assertNotIn("confirmed-url-capture", isolated_text)
        self.assertNotIn("negative_control", isolated_text)
        self.assertNotIn("withheld", isolated_text)
        for capture in cases[0].truth.withheld_captures:
            for token in (capture.url, capture.payload_sha256, capture.source_locator):
                self.assertNotIn(token, isolated_text)
        # Projection removes withheld occurrences before rebuilding every index.
        visible = cases[0].captures[0]
        hidden = SyntheticCapture(
            url="http://hidden.invalid/private/secret.gif",
            payload_sha256=hashlib.sha256(b"hidden-secret-payload").hexdigest(),
            payload_size=21,
            source_locator="synthetic:withheld:secret-locator",
            captured_at="2001-01-01",
        )
        view = project_candidate_view(
            cases[0].missing, cases[0].captures + (hidden,), cases[0].aliases,
            withheld_locators=(hidden.source_locator,))
        projected = serialize_candidate_view(view)
        projected_text = json.dumps(projected)
        for token in (hidden.url, hidden.payload_sha256, hidden.source_locator,
                      "hidden.invalid", "secret.gif", "secret-locator"):
            self.assertNotIn(token, projected_text)
        self.assertEqual(len(view.captures), 1)
        self.assertEqual(view.captures[0].source_locator, visible.source_locator)
        self.assertNotIn(hidden.url, view.exact)
        self.assertNotIn(hidden.payload_sha256, view.by_payload)
        self.assertTrue(all(hidden.url != capture.url for captures in view.exact.values()
                            for capture in captures))
        # Candidate methods are frozen and accept only the projected view.
        self.assertEqual(tuple(_METHOD_FUNCS), METHOD_NAMES)
        self.assertEqual(METHOD_FINGERPRINT, study_fingerprint())
        self.assertEqual(METHOD_FINGERPRINT,
                         study_fingerprint(max_candidates=DEFAULT_MAX_CANDIDATES,
                                           global_limit=DEFAULT_GLOBAL_ROW_LIMIT))
        for method in METHOD_NAMES:
            parameters = list(inspect.signature(_METHOD_FUNCS[method]).parameters)
            self.assertEqual(parameters, ["view"])

    def test_candidate_overflow_and_global_truncation_are_deterministic(self):
        base_host = "overflow.invalid"
        missing = MissingView("OVERFLOW-1", "page-overflow", "shared.gif",
                              f"http://{base_host}/site/shared.gif", "src")
        captures = tuple(
            SyntheticCapture(
                url=f"http://{base_host}/dir-{index}/shared.gif",
                payload_sha256=hashlib.sha256(f"overflow-{index}".encode()).hexdigest(),
                payload_size=10,
                source_locator=f"synthetic:archive:overflow:{index}",
            )
            for index in range(7)
        )
        case = SyntheticCase(
            missing=missing, captures=captures, aliases=(),
            truth=Truth("ambiguous", "undated-unknown", True),
            scenario_family="overflow-custom", expected_method="M4-contextual",
        )
        overflow = run_synthetic_study((case,), max_candidates=5)
        self.assertEqual(overflow["result"], "PASS", overflow.get("budget_receipt"))
        outcome = [o for o in overflow["outcomes"]
                   if o.method == "M4-contextual"][0]
        self.assertEqual(outcome.classification, "ambiguous-truncated")
        self.assertTrue(outcome.overflow)
        self.assertTrue(outcome.truncated)
        self.assertEqual(outcome.proposal_count, 7)
        self.assertEqual(outcome.retained_count, 5)
        self.assertEqual(outcome.dropped_count, 2)
        self.assertNotIn(outcome.classification, CONFIRMED_CLASSES + INFERRED_CLASSES)
        m4 = overflow["aggregate"]["by_method"]["M4-contextual"]
        self.assertEqual(m4["overflow_pairs"], 1)
        self.assertEqual(m4["truncated_pairs"], 1)
        self.assertEqual(m4["dropped_rows_by_overflow"], 2)
        self.assertEqual(m4["inferred_substitution"], 0)
        self.assertEqual(m4["policy_tier_violations"], 0)
        self.assertEqual(len([row for row in overflow["ledger"]
                              if row["method"] == "M4-contextual"]), 5)
        second_overflow = run_synthetic_study((case,), max_candidates=5)
        self.assertEqual(_without_cost(overflow["aggregate"]),
                         _without_cost(second_overflow["aggregate"]))
        self.assertEqual(overflow["ledger"], second_overflow["ledger"])

        cases = build_synthetic_cases()[:2]
        truncated = run_synthetic_study(cases, global_limit=1)
        self.assertEqual(truncated["result"], "TRUNCATED")
        self.assertTrue(truncated["global_truncated"])
        self.assertEqual(len(truncated["ledger"]), 1)
        marker = truncated["cutoff_marker"]
        self.assertEqual(marker[:3], (1, "M1-exact-url", 1))
        self.assertIsInstance(marker[3], tuple)
        self.assertEqual(truncated["aggregate"]["cutoff_target_ordinal"], 1)
        self.assertEqual(truncated["aggregate"]["cutoff_method"], "M1-exact-url")
        self.assertEqual(truncated["aggregate"]["cutoff_row_index"], 1)
        self.assertGreater(truncated["aggregate"]["not_evaluated_pairs_total"], 0)
        for outcome in truncated["outcomes"]:
            if outcome.target_ordinal == 1:
                self.assertNotIn(outcome.classification,
                                 CONFIRMED_CLASSES + INFERRED_CLASSES)
                if outcome.method != "M0-baseline":
                    self.assertEqual(outcome.classification, "not-evaluated-truncated")
                    self.assertTrue(outcome.truncated)
                    self.assertTrue(outcome.not_evaluated)
        repeat = run_synthetic_study(cases, global_limit=1)
        self.assertEqual(truncated["cutoff_marker"], repeat["cutoff_marker"])
        self.assertEqual(truncated["ledger"], repeat["ledger"])
        self.assertEqual(_without_cost(truncated["aggregate"]),
                         _without_cost(repeat["aggregate"]))
        for method in METHOD_NAMES:
            self.assertEqual(
                truncated["aggregate"]["by_method"][method]["policy_tier_violations"], 0)
        # Public aggregate of the truncated run leaks no candidate sort key.
        self.assertNotIn(".invalid", json.dumps(truncated["aggregate"]))

    def test_resource_guard_caps_separate_integrity_reads_and_receipts(self):
        ticks = [0.0]
        clock = lambda: ticks[0]
        budget = RunBudget(wall_seconds=5.0, max_rss_kib=1000,
                           max_analysis_payload_bytes=10, max_scratch_bytes=8)
        guard = ResourceGuard(budget, clock=clock, rss_kib=lambda: 10)
        ticks[0] = 6.0
        with self.assertRaises(RecoveryBudgetError) as ctx:
            guard.check("case-wall")
        receipt = ctx.exception.receipt
        self.assertEqual(receipt["result"], "BUDGET_EXCEEDED")
        self.assertEqual(receipt["reason"], "wall-time")
        self.assertEqual(receipt["phase"], "case-wall")
        self.assertEqual(receipt["limit"], 5.0)
        self.assertEqual(receipt["observed"], 6.0)
        self.assertTrue(receipt["mainframe_untouched"])

        mem_guard = ResourceGuard(budget, clock=lambda: 0.0, rss_kib=lambda: 2000)
        with self.assertRaises(RecoveryBudgetError) as ctx:
            mem_guard.check("case-memory")
        receipt = ctx.exception.receipt
        self.assertEqual(receipt["reason"], "aggregate-memory")
        self.assertEqual(receipt["observed"], 2000)
        self.assertEqual(receipt["limit"], 1000)

        payload_guard = ResourceGuard(budget, clock=lambda: 0.0, rss_kib=lambda: 10)
        # Mandatory integrity verification reads are accounted separately.
        payload_guard.record_integrity_read(10_000_000)
        self.assertEqual(payload_guard.integrity_verification_bytes_read, 10_000_000)
        payload_guard.charge_payload_read(6, phase="candidate-read")
        with self.assertRaises(RecoveryBudgetError) as ctx:
            payload_guard.charge_payload_read(5, phase="candidate-read")
        receipt = ctx.exception.receipt
        self.assertEqual(receipt["reason"], "candidate-payload-read")
        self.assertEqual(receipt["limit"], 10)
        self.assertEqual(receipt["observed"], 11)
        self.assertEqual(receipt["candidate_payload_bytes_read"], 6)
        self.assertEqual(receipt["integrity_verification_bytes_read"], 10_000_000)
        self.assertEqual(payload_guard.candidate_payload_bytes_read, 6)

        scratch_guard = ResourceGuard(budget, clock=lambda: 0.0, rss_kib=lambda: 10)
        scratch_guard.charge_scratch(5, phase="scratch")
        with self.assertRaises(RecoveryBudgetError) as ctx:
            scratch_guard.charge_scratch(4, phase="scratch")
        receipt = ctx.exception.receipt
        self.assertEqual(receipt["reason"], "scratch-storage")
        self.assertEqual(receipt["limit"], 8)
        self.assertEqual(receipt["observed"], 9)
        self.assertEqual(receipt["scratch_bytes"], 5)

        # A bounded run terminates with a preserved receipt and no aggregate PASS.
        advancing = [0.0]
        def failing_clock():
            advancing[0] += 1000.0
            return advancing[0]
        result = run_synthetic_study(
            build_synthetic_cases()[:2],
            budget=RunBudget(wall_seconds=10),
            clock=failing_clock,
            rss_kib=lambda: 10,
        )
        self.assertEqual(result["result"], "BUDGET_EXCEEDED")
        self.assertIsNone(result["aggregate"])
        receipt = result["budget_receipt"]
        self.assertEqual(receipt["result"], "BUDGET_EXCEEDED")
        self.assertEqual(receipt["reason"], "wall-time")
        self.assertTrue(receipt["phase"].startswith("case-0:"))
        self.assertEqual(len(receipt["partial_ledger_sha256"]), 64)
        self.assertTrue(receipt["mainframe_untouched"])
        self.assertEqual(receipt["completed_units"], 0)

    def test_page_impact_metrics_use_all_original_missing_references(self):
        confirmed_undated = Outcome(0, "M1-exact-url", "confirmed-url-capture",
                                    "undated-unknown")
        confirmed_dated = Outcome(0, "M2-dated-alias", "confirmed-dated-alias",
                                  "dated-compatible")
        inferred = Outcome(0, "M3-payload", "inferred-payload-substitution",
                           "undated-unknown")
        ambiguous = Outcome(0, "M1-exact-url", "ambiguous", "undated-unknown",
                            conflict=True)
        pages = {
            "page-partial": ("p1", "p2", "p3", "p4"),
            "page-url-complete": ("u1", "u2"),
            "page-temporal-complete": ("t1", "t2"),
            "page-inferred": ("i1",),
            "page-ambiguous": ("a1",),
        }
        outcomes = {
            "p1": confirmed_undated, "p2": confirmed_undated,
            "u1": confirmed_undated, "u2": confirmed_undated,
            "t1": confirmed_dated, "t2": confirmed_dated,
            "i1": inferred, "a1": ambiguous,
        }
        aggregate, pages_report = page_impact_metrics(pages, outcomes)
        self.assertEqual(aggregate["affected_pages"], 5)
        self.assertEqual(aggregate["original_missing_references"], 10)
        self.assertEqual(aggregate["sampled_missing_references"], 8)
        self.assertEqual(aggregate["unsampled_missing_references"], 2)
        self.assertEqual(aggregate["sampled_coverage_fraction"], 0.8)
        self.assertEqual(aggregate["fully_sampled_pages"], 4)
        self.assertEqual(aggregate["confirmed_url_availability_references"], 6)
        self.assertEqual(aggregate["confirmed_url_availability_fraction"], 0.6)
        self.assertEqual(aggregate["confirmed_temporally_compatible_references"], 2)
        self.assertEqual(aggregate["confirmed_temporally_compatible_fraction"], 0.2)
        self.assertEqual(aggregate["confirmed_url_complete_pages"], 2)
        self.assertEqual(aggregate["temporally_compatible_complete_pages"], 1)
        self.assertEqual(aggregate["inferred_candidate_references"], 1)
        self.assertEqual(aggregate["ambiguous_references"], 1)
        self.assertTrue(aggregate["sampled_coverage_reported_separately"])
        self.assertTrue(aggregate["original_missing_denominator_used"])
        self.assertFalse(aggregate["visual_fidelity_claimed"])
        by_page = {page["page_id"]: page for page in pages_report}
        partial = by_page["page-partial"]
        self.assertEqual(partial["original_missing_count"], 4)
        self.assertEqual(partial["sampled_missing_count"], 2)
        self.assertEqual(partial["sampled_fraction"], 0.5)
        self.assertEqual(partial["confirmed_url_availability_count"], 2)
        self.assertEqual(partial["confirmed_url_availability_fraction"], 0.5)
        self.assertFalse(partial["confirmed_url_complete"])
        self.assertFalse(partial["temporally_compatible_complete"])
        self.assertTrue(by_page["page-url-complete"]["confirmed_url_complete"])
        self.assertFalse(by_page["page-url-complete"]["temporally_compatible_complete"])
        self.assertTrue(by_page["page-temporal-complete"]["confirmed_url_complete"])
        self.assertTrue(by_page["page-temporal-complete"]["temporally_compatible_complete"])
        self.assertFalse(by_page["page-inferred"]["confirmed_url_complete"])
        self.assertEqual(by_page["page-inferred"]["inferred_candidate_count"], 1)
        self.assertFalse(by_page["page-ambiguous"]["confirmed_url_complete"])
        self.assertEqual(by_page["page-ambiguous"]["ambiguous_count"], 1)

    def test_provenance_preservation_and_scoring_policy_violation_detection(self):
        cases = build_synthetic_cases()
        result = run_synthetic_study(cases)
        # Family 4 duplicate same-payload captures merge only provenance rows.
        duplicate_rows = [row for row in result["ledger"]
                          if row["target_ordinal"] == 18
                          and row["method"] == "M1-exact-url"]
        self.assertEqual(len(duplicate_rows), 1)
        self.assertEqual(set(duplicate_rows[0]["source_locators"]),
                         {"synthetic:archive:f4-0:a", "synthetic:archive:f4-0:b"})
        # Synthetic construction-time truth is never in the candidate view.
        view_text = json.dumps(serialize_candidate_view(
            isolate_candidate_view(cases[0])))
        self.assertNotIn("confirmed-url-capture", view_text)
        self.assertIn("item-0.gif", view_text)
        # Scoring catches altered outcomes and a false confirmed negative control.
        altered = list(result["outcomes"])
        first_index = next(i for i, o in enumerate(altered)
                           if o.target_ordinal == 0 and o.method == cases[0].expected_method)
        altered[first_index] = replace(altered[first_index], classification="unresolved")
        changed = score_synthetic(cases, dict(result, outcomes=altered))
        self.assertEqual(changed["matched_expected"], 125)
        self.assertEqual(changed["mismatched"], 1)
        negative_index = next(i for i, o in enumerate(altered)
                              if o.target_ordinal == 24 and o.method == "M3-payload")
        altered[negative_index] = replace(
            altered[negative_index], classification="confirmed-url-capture",
            temporal="dated-compatible")
        changed = score_synthetic(cases, dict(result, outcomes=altered))
        self.assertGreaterEqual(changed["negative_control_false_confirmed"], 1)
        self.assertGreaterEqual(changed["policy_tier_violations"], 1)

    def test_temporal_policy_and_alias_destination_negative_cases(self):
        self.assertEqual(TEMPORAL_POLICY.alias_observation_max_days, 1)
        self.assertEqual(TEMPORAL_POLICY.destination_capture_max_days, 1)
        self.assertTrue(TEMPORAL_POLICY.require_identity_evidence)
        self.assertTrue(TEMPORAL_POLICY.require_destination_capture_date)
        self.assertTrue(TEMPORAL_POLICY.rationale)
        self.assertEqual(
            TEMPORAL_POLICY_FINGERPRINT,
            hashlib.sha256(json.dumps(
                {"policy_version": TEMPORAL_POLICY.policy_version,
                 "alias_observation_max_days": TEMPORAL_POLICY.alias_observation_max_days,
                 "destination_capture_max_days": TEMPORAL_POLICY.destination_capture_max_days,
                 "require_identity_evidence": TEMPORAL_POLICY.require_identity_evidence,
                 "require_destination_capture_date": TEMPORAL_POLICY.require_destination_capture_date,
                 "rationale": TEMPORAL_POLICY.rationale},
                sort_keys=True).encode("utf-8")).hexdigest())
        alias = SyntheticAlias(
            "http://temporal.invalid/from.gif", "http://temporal.invalid/to.gif",
            "dated-link", "synthetic:alias:temporal", observed_date="2001-05-01",
            page_date="2001-05-01", identity_established=True,
            identity_evidence_locator="synthetic:identity:temporal")
        dest_ok = SyntheticCapture(
            "http://temporal.invalid/to.gif", "a" * 64, 1,
            "synthetic:archive:temporal-ok", captured_at="2001-05-02")
        dest_late = replace(dest_ok, captured_at="2001-05-04")
        dest_unknown = replace(dest_ok, captured_at=None)
        self.assertEqual(
            assess_alias_temporal("2001-05-01", alias, (dest_ok,)),
            ("dated-compatible", ""))
        self.assertEqual(
            assess_alias_temporal("2001-05-01", replace(alias, observed_date="2001-05-03"),
                                  (dest_ok,)),
            ("dated-conflicting", "alias-observation-window-exceeded"))
        self.assertEqual(
            assess_alias_temporal("2001-05-01", alias, (dest_unknown,)),
            ("undated-unknown", "destination-capture-date-unknown"))
        self.assertEqual(
            assess_alias_temporal("2001-05-01", alias, (dest_late,)),
            ("dated-conflicting", "destination-capture-date-conflict"))

        cases = build_synthetic_cases()
        result = run_synthetic_study(cases)
        outcomes = {(o.target_ordinal, o.method): o for o in result["outcomes"]}
        # Family 19: alias observation dates compatible, destination capture date unknown.
        for ordinal in range(108, 114):
            outcome = outcomes[(ordinal, "M2-dated-alias")]
            self.assertEqual(outcome.classification, "unresolved")
            self.assertEqual(outcome.temporal, "undated-unknown")
            self.assertEqual(outcome.reason, "destination-capture-date-unknown")
            self.assertNotIn(outcome.classification, CONFIRMED_CLASSES)
        # Family 20: alias observation dates compatible, destination capture date incompatible.
        for ordinal in range(114, 120):
            outcome = outcomes[(ordinal, "M2-dated-alias")]
            self.assertEqual(outcome.classification, "ambiguous")
            self.assertEqual(outcome.temporal, "dated-conflicting")
            self.assertEqual(outcome.reason, "destination-capture-date-conflict")
            self.assertNotIn(outcome.classification, CONFIRMED_CLASSES)
        # Family 21: dated link/directory/profile observations lack identity evidence.
        kinds = set()
        for ordinal in range(120, 126):
            case = cases[ordinal]
            kinds.add(case.aliases[0].evidence_kind)
            self.assertFalse(case.aliases[0].identity_established)
            outcome = outcomes[(ordinal, "M2-dated-alias")]
            self.assertEqual(outcome.classification, "unresolved")
            self.assertEqual(outcome.reason, "alias-identity-evidence-missing")
            self.assertTrue(outcome.observation_only)
        self.assertEqual(kinds, {"dated-link", "dated-directory", "dated-profile"})
        # Only the positively evidenced, destination-capture-dated alias family confirms.
        confirmed_aliases = [
            outcome for outcome in result["outcomes"]
            if outcome.method == "M2-dated-alias"
            and outcome.classification == "confirmed-dated-alias"]
        self.assertEqual(len(confirmed_aliases), 6)
        self.assertTrue(all(o.target_ordinal in range(96, 102)
                            for o in confirmed_aliases))

    def test_adversarial_ground_truth_leakage_all_routes(self):
        def cap(url, tag, locator=None, captured_at=None, archive="synthetic-archive"):
            data = ("synthetic-payload:" + tag).encode()
            return SyntheticCapture(
                url=url, payload_sha256=hashlib.sha256(data).hexdigest(),
                payload_size=len(data), source_locator=locator or ("synthetic:archive:" + tag),
                captured_at=captured_at, archive_id=archive)
        hidden = cap("http://hidden.invalid/private/truth.gif", "hidden",
                     locator="synthetic:withheld:secret", captured_at="2001-01-01")
        visible = cap("http://visible.invalid/ok.gif", "visible",
                      locator="synthetic:archive:visible", captured_at="2001-01-01")
        hidden_baseline = cap("http://hidden.invalid/baseline/truth.gif", "hidden-baseline",
                              locator="synthetic:withheld:baseline-secret",
                              captured_at="2001-01-01", archive="synthetic-archive-b")
        visible_baseline = cap("http://visible.invalid/baseline/ok.gif", "visible-baseline",
                               locator="synthetic:archive:visible-baseline",
                               captured_at="2001-01-01", archive="synthetic-archive-b")
        withheld_alias = SyntheticAlias(
            "http://missing.invalid/target.gif", hidden.url, "dated-link",
            "synthetic:withheld-alias:secret", observed_date="2001-01-01",
            page_date="2001-01-01", identity_established=True,
            identity_evidence_locator="synthetic:withheld-identity:secret")
        alias_to_hidden = SyntheticAlias(
            "http://missing.invalid/target.gif", hidden.url, "dated-link",
            "synthetic:alias:points-hidden", observed_date="2001-01-01",
            page_date="2001-01-01", identity_established=True,
            identity_evidence_locator="synthetic:identity:other")
        alias_identity_withheld = SyntheticAlias(
            "http://missing.invalid/target.gif", visible.url, "dated-link",
            "synthetic:alias:identity-hidden", observed_date="2001-01-01",
            page_date="2001-01-01", identity_established=True,
            identity_evidence_locator="synthetic:withheld:secret")
        visible_alias = SyntheticAlias(
            "http://missing.invalid/target.gif", visible.url, "dated-link",
            "synthetic:alias:visible", observed_date="2001-01-01",
            page_date="2001-01-01", identity_established=True,
            identity_evidence_locator="synthetic:identity:visible")
        valid_hint_matching_hidden = SyntheticPayloadHint(
            hidden.payload_sha256, "synthetic:independent:hint:test", True)
        withheld_provenance_hint = SyntheticPayloadHint(
            hashlib.sha256(b"other").hexdigest(), "synthetic:withheld:secret", True)
        invalid_hint = SyntheticPayloadHint(
            hashlib.sha256(b"other").hexdigest(), "not-independent", True)
        base_missing = MissingView(
            "ADV-1", "page-adv", "target.gif",
            "http://missing.invalid/target.gif", "src", page_date="2001-01-01",
            payload_hint=valid_hint_matching_hidden)
        view = project_candidate_view(
            base_missing,
            captures=(visible, hidden, hidden),
            aliases=(withheld_alias, alias_to_hidden, alias_identity_withheld,
                     visible_alias, visible_alias),
            withheld_captures=(hidden, hidden_baseline),
            withheld_aliases=(withheld_alias,),
            baseline_captures=(visible_baseline, hidden_baseline),
        )
        serialized = json.dumps(serialize_candidate_view(view))
        for token in (hidden.url, hidden.payload_sha256, hidden.source_locator,
                      hidden_baseline.url, hidden_baseline.payload_sha256,
                      hidden_baseline.source_locator, withheld_alias.evidence_locator,
                      withheld_alias.identity_evidence_locator, hidden.url,
                      "withheld-identity", "points-hidden"):
            self.assertNotIn(token, serialized)
        self.assertEqual(view.captures, (visible,))
        self.assertEqual(view.baseline_captures, (visible_baseline,))
        self.assertIsNone(view.missing.payload_hint)
        self.assertEqual(view.aliases_by_from["http://missing.invalid/target.gif"],
                         (visible_alias, visible_alias))
        self.assertNotIn(hidden.url, view.exact)
        self.assertNotIn(hidden.payload_sha256, view.by_payload)
        self.assertTrue(all(hidden.url not in key and hidden.payload_sha256 not in key
                            for key in view.by_host_basename_fold))
        # Each hint rejection route is independently effective.
        for hint in (withheld_provenance_hint, invalid_hint):
            view2 = project_candidate_view(
                replace(base_missing, payload_hint=hint), (), (),
                withheld_captures=(hidden,))
            self.assertIsNone(view2.missing.payload_hint)
        # Adapter-resolved baseline evidence is also withheld from indexes and receipts.
        adapter = ReconstructionBaselineAdapter(view)
        self.assertEqual([row["source_locator"] for row in adapter.rows],
                         [visible_baseline.source_locator])
        # A forged/invalid hint must not drive payload matching.
        forged_missing = replace(base_missing, payload_hint=replace(
            valid_hint_matching_hidden, independently_established=False))
        forged_capture = cap("http://visible.invalid/data.gif", "hidden")
        forged_case = SyntheticCase(
            forged_missing, (forged_capture,), (),
            Truth("unresolved", "undated-unknown", True), "adversarial", "M3-payload")
        forged_result = run_synthetic_study((forged_case,))
        forged_outcome = [o for o in forged_result["outcomes"]
                          if o.method == "M3-payload"][0]
        self.assertEqual(forged_outcome.classification, "unresolved")
        # Isolated case removes duplicated withheld captures, aliases and hint.
        withheld_dup = SyntheticCase(
            base_missing,
            captures=(visible, hidden, hidden),
            aliases=(withheld_alias, visible_alias),
            truth=Truth("confirmed-url-capture", "undated-unknown", False,
                        withheld_captures=(hidden,), withheld_aliases=(withheld_alias,)),
            scenario_family="isolation", expected_method="M1-exact-url",
        )
        isolated = serialize_candidate_view(isolate_candidate_view(withheld_dup))
        self.assertEqual(len(isolated["captures"]), 1)
        self.assertEqual(len(isolated["aliases"]), 1)
        self.assertNotIn(hidden.source_locator, json.dumps(isolated))

    def test_method_fingerprint_binds_content_policy_config_and_schema(self):
        base = study_fingerprint()
        self.assertEqual(base, METHOD_FINGERPRINT)
        sources = {name: inspect.getsource(_METHOD_FUNCS[name]) for name in METHOD_NAMES}
        changed_sources = dict(sources)
        changed_sources["M1-exact-url"] += "\n# substantive method source change\n"
        self.assertNotEqual(study_fingerprint(method_sources=changed_sources), base)
        helper_sources = {
            name: inspect.getsource(getattr(trial_impl, name))
            for name in trial_impl.FINGERPRINTED_HELPERS}
        changed_helpers = dict(helper_sources)
        changed_helpers["_classify"] += "\n# substantive helper source change\n"
        self.assertNotEqual(study_fingerprint(helper_sources=changed_helpers), base)
        self.assertNotEqual(study_fingerprint(
            temporal_policy=replace(TEMPORAL_POLICY, destination_capture_max_days=2)), base)
        self.assertNotEqual(study_fingerprint(
            temporal_policy=replace(TEMPORAL_POLICY, policy_version="other-policy")), base)
        self.assertNotEqual(study_fingerprint(
            method_order=tuple(reversed(METHOD_NAMES))), base)
        self.assertNotEqual(study_fingerprint(
            max_candidates=DEFAULT_MAX_CANDIDATES + 1), base)
        self.assertNotEqual(study_fingerprint(
            global_limit=DEFAULT_GLOBAL_ROW_LIMIT + 1), base)
        self.assertNotEqual(study_fingerprint(schema_version=SCHEMA_VERSION + "-next"), base)
        self.assertNotEqual(study_fingerprint(method_version=METHOD_VERSION + "-next"), base)
        self.assertNotEqual(study_fingerprint(
            baseline_adapter_version=BASELINE_ADAPTER_VERSION + "-next"), base)
        custom = run_synthetic_study(build_synthetic_cases()[:1], max_candidates=4)
        self.assertEqual(custom["aggregate"]["method_fingerprint"],
                         study_fingerprint(max_candidates=4))
        self.assertNotEqual(custom["aggregate"]["method_fingerprint"], base)
        self.assertEqual(custom["aggregate"]["temporal_policy"]["fingerprint"],
                         TEMPORAL_POLICY_FINGERPRINT)
        self.assertEqual(custom["aggregate"]["schema_version"], SCHEMA_VERSION)
        self.assertEqual(custom["aggregate"]["temporal_policy"]["version"],
                         TEMPORAL_POLICY.policy_version)
        self.assertFalse(custom["aggregate"]["baseline_adapter"]["synthetic_placeholder"])

    def test_reconstruction_baseline_adapter_is_tested_not_placeholder(self):
        def cap(url, tag, archive="synthetic-archive-a", captured_at="2001-01-01"):
            data = ("synthetic-payload:" + tag).encode()
            return SyntheticCapture(
                url=url, payload_sha256=hashlib.sha256(data).hexdigest(),
                payload_size=len(data), source_locator="synthetic:archive:" + tag,
                captured_at=captured_at, archive_id=archive)
        missing = MissingView(
            "BASE-1", "page-base", "page.html",
            "http://baseline.invalid/site/page.html", "href",
            page_date="2001-01-01")
        def props(missing_obj, baseline_caps):
            view = project_candidate_view(missing_obj, (), (),
                                          baseline_captures=tuple(baseline_caps))
            return view, ReconstructionBaselineAdapter(view).resolve_proposals()
        _, exact = props(missing, [cap("http://baseline.invalid/site/page.html", "exact")])
        self.assertEqual(len(exact), 1)
        self.assertEqual(exact[0].proposed_class, "confirmed-url-capture")
        self.assertTrue(exact[0].reason.startswith("baseline:exact"))
        case_missing = replace(missing, target_url="http://baseline.invalid/site/Page.html")
        _, case_res = props(case_missing, [
            cap("http://baseline.invalid/site/page.html", "case")])
        self.assertEqual(case_res[0].proposed_class, "confirmed-url-capture")
        self.assertTrue(case_res[0].reason.startswith("baseline:unique-case"))
        directory_missing = replace(missing, target_url="http://baseline.invalid/site/dir/")
        _, directory_res = props(directory_missing, [
            cap("http://baseline.invalid/site/dir/Index.html", "directory")])
        self.assertEqual(directory_res[0].proposed_class, "confirmed-url-capture")
        self.assertTrue(directory_res[0].reason.startswith("baseline:directory-index"))
        conflict_missing = replace(
            missing, target_url="http://baseline.invalid/site/conflict.gif",
            source_archive_sha256="synthetic-archive-b")
        _, affine = props(conflict_missing, [
            cap("http://baseline.invalid/site/conflict.gif", "a", archive="synthetic-archive-a"),
            cap("http://baseline.invalid/site/conflict.gif", "b", archive="synthetic-archive-b"),
        ])
        self.assertEqual(len(affine), 1)
        self.assertEqual(affine[0].proposed_class, "confirmed-url-capture")
        self.assertTrue(affine[0].reason.startswith("baseline:same-source-exact"))
        unrelated_missing = replace(conflict_missing,
                                    source_archive_sha256="synthetic-archive-c")
        _, conflict = props(unrelated_missing, [
            cap("http://baseline.invalid/site/conflict.gif", "a", archive="synthetic-archive-a"),
            cap("http://baseline.invalid/site/conflict.gif", "b", archive="synthetic-archive-b"),
        ])
        self.assertEqual(len(conflict), 2)
        self.assertTrue(all(p.proposed_class == "ambiguous" for p in conflict))
        self.assertTrue(all(p.reason == "baseline:conflicting-candidates" for p in conflict))
        base_case = SyntheticCase(
            missing, (), (), Truth("confirmed-url-capture", "dated-compatible", False),
            "baseline-adapter", "M0-baseline",
            baseline_captures=(cap("http://baseline.invalid/site/page.html", "case-run"),))
        run = run_synthetic_study((base_case,))
        self.assertEqual(run["result"], "PASS")
        m0 = [o for o in run["outcomes"] if o.method == "M0-baseline"][0]
        self.assertEqual(m0.classification, "confirmed-url-capture")
        self.assertEqual(m0.temporal, "dated-compatible")
        self.assertEqual(score_synthetic((base_case,), run)["matched_expected"], 1)
        self.assertEqual(run["aggregate"]["baseline_adapter"]["adapter_version"],
                         BASELINE_ADAPTER_VERSION)
        self.assertEqual(run["aggregate"]["baseline_adapter"]["implementation"],
                         "geocities_rebuild.international_pilot.reference_candidates+choose_reference")
        self.assertFalse(run["aggregate"]["baseline_adapter"]["synthetic_placeholder"])

    def test_host_preflight_guarded_io_and_atomic_failure_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            budget = RunBudget(wall_seconds=5, max_rss_kib=1024,
                               max_analysis_payload_bytes=10, max_scratch_bytes=8)
            actual = host_capacity_preflight(
                root, budget=budget, host_memory_reserve_bytes=1024**2,
                host_disk_reserve_bytes=1024**2, ledger_reserve_bytes=1024**2)
            self.assertEqual(actual["result"], "PASS")
            self.assertTrue(actual["mainframe_untouched"])
            fake_meminfo = root / "meminfo.synthetic"
            fake_meminfo.write_text("MemTotal: 1000 kB\nMemAvailable: 1 kB\n")
            failed = host_capacity_preflight(
                root, budget=budget, host_memory_reserve_bytes=2 * 1024**2,
                host_disk_reserve_bytes=2 * 1024**2, ledger_reserve_bytes=1024**2,
                meminfo_path=str(fake_meminfo),
                disk_usage=lambda _: SimpleNamespace(free=1))
            self.assertEqual(failed["result"], "FAIL")
            self.assertIn("insufficient-available-memory", failed["reasons"])
            self.assertIn("insufficient-free-disk", failed["reasons"])
            fake_meminfo.write_text("MemAvailable: 100000 kB\n")
            passed_fake = host_capacity_preflight(
                root, budget=budget, host_memory_reserve_bytes=1024**2,
                host_disk_reserve_bytes=1024**2, ledger_reserve_bytes=1024**2,
                meminfo_path=str(fake_meminfo),
                disk_usage=lambda _: SimpleNamespace(free=10**9))
            self.assertEqual(passed_fake["result"], "PASS")

            payload_file = root / "synthetic-payload.bin"
            payload_file.write_bytes(b"0123456789")
            guard = ResourceGuard(budget, clock=lambda: 0.0, rss_kib=lambda: 10)
            guard.record_integrity_read(10**6)
            reader = GuardedReader(guard)
            total, digest = reader.read_file(payload_file, chunk_size=4)
            self.assertEqual(total, 10)
            self.assertEqual(digest, hashlib.sha256(b"0123456789").hexdigest())
            self.assertEqual(guard.candidate_payload_bytes_read, 10)
            self.assertEqual(guard.integrity_verification_bytes_read, 10**6)
            extra = root / "synthetic-extra.bin"
            extra.write_bytes(b"X")
            with self.assertRaises(RecoveryBudgetError) as ctx:
                reader.read_file(extra)
            self.assertEqual(ctx.exception.receipt["reason"], "candidate-payload-read")
            self.assertEqual(ctx.exception.receipt["observed"], 11)
            self.assertEqual(ctx.exception.receipt["integrity_verification_bytes_read"],
                             10**6)

            scratch_root = root / "scratch.synthetic"
            scratch_root.mkdir()
            scratch_guard = ResourceGuard(budget, clock=lambda: 0.0, rss_kib=lambda: 10)
            scratch = GuardedScratch(scratch_guard, scratch_root)
            written = scratch.write("a.bin", b"12345")
            self.assertEqual(Path(written).read_bytes(), b"12345")
            self.assertEqual(stat.S_IMODE(os.stat(written).st_mode), 0o600)
            with self.assertRaises(RecoveryBudgetError) as ctx:
                scratch.write("b.bin", b"1234")
            self.assertEqual(ctx.exception.receipt["reason"], "scratch-storage")
            self.assertEqual(ctx.exception.receipt["observed"], 9)
            self.assertFalse((scratch_root / "b.bin").exists())
            with self.assertRaises(ValueError):
                scratch.write("../escape.bin", b"x")
            self.assertFalse((root / "escape.bin").exists())

            receipt_path = root / "failure-receipt.json"
            receipt = {"result": "BUDGET_EXCEEDED", "reason": "synthetic-test",
                       "mainframe_untouched": True}
            published = write_failure_receipt(receipt_path, receipt)
            self.assertEqual(Path(published), receipt_path.resolve())
            self.assertEqual(stat.S_IMODE(receipt_path.stat().st_mode), 0o600)
            self.assertEqual(json.loads(receipt_path.read_text()), receipt)
            self.assertEqual(sorted(path.name for path in root.iterdir()
                                    if path.name.startswith(".failure-receipt")), [])
            with self.assertRaises(FileExistsError):
                write_failure_receipt(receipt_path, {"changed": True})
            self.assertEqual(json.loads(receipt_path.read_text()), receipt)

            advancing = [0.0]
            def failing_clock():
                advancing[0] += 1000.0
                return advancing[0]
            run_receipt = root / "run-failure.json"
            result = run_synthetic_study(
                build_synthetic_cases()[:1], budget=RunBudget(wall_seconds=1),
                clock=failing_clock, rss_kib=lambda: 10, receipt_path=run_receipt)
            self.assertEqual(result["result"], "BUDGET_EXCEEDED")
            self.assertEqual(stat.S_IMODE(run_receipt.stat().st_mode), 0o600)
            saved = json.loads(run_receipt.read_text())
            self.assertEqual(saved["reason"], "wall-time")
            self.assertEqual(saved["result"], "BUDGET_EXCEEDED")
            self.assertEqual(len(saved["partial_ledger_sha256"]), 64)

    def test_external_watchdog_timeout_memory_and_interrupt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            timeout_receipt = root / "watchdog-timeout.json"
            timeout = run_with_watchdog(
                [sys.executable, "-B", "-c", "import time; time.sleep(10)"],
                timeout_seconds=0.25, max_memory_bytes=200 * 1024 * 1024,
                receipt_path=timeout_receipt, poll_interval=0.02,
                terminate_grace=0.2)
            self.assertEqual(timeout["result"], "BUDGET_EXCEEDED")
            self.assertEqual(timeout["reason"], "timeout")
            self.assertLess(timeout["elapsed_seconds"], 2.0)
            self.assertTrue(timeout_receipt.is_file())
            saved = json.loads(timeout_receipt.read_text())
            self.assertEqual(saved["result"], "BUDGET_EXCEEDED")
            self.assertEqual(saved["reason"], "timeout")
            self.assertTrue(saved["mainframe_untouched"])
            self.assertEqual(stat.S_IMODE(timeout_receipt.stat().st_mode), 0o600)
            with self.assertRaises(ProcessLookupError):
                os.kill(timeout["child_pid"], 0)

            memory_receipt = root / "watchdog-memory.json"
            allocate = (
                "import time\n"
                "blocks=[]\n"
                "for _ in range(30):\n"
                "    blocks.append(bytearray(4*1024*1024))\n"
                "    time.sleep(0.05)\n"
            )
            memory = run_with_watchdog(
                [sys.executable, "-B", "-c", allocate],
                timeout_seconds=10, max_memory_bytes=64 * 1024 * 1024,
                receipt_path=memory_receipt, poll_interval=0.02,
                terminate_grace=0.2)
            self.assertEqual(memory["result"], "BUDGET_EXCEEDED")
            self.assertEqual(memory["reason"], "memory-limit")
            self.assertGreaterEqual(memory["peak_rss_bytes"], 64 * 1024 * 1024)
            saved = json.loads(memory_receipt.read_text())
            self.assertEqual(saved["reason"], "memory-limit")
            self.assertEqual(stat.S_IMODE(memory_receipt.stat().st_mode), 0o600)
            with self.assertRaises(ProcessLookupError):
                os.kill(memory["child_pid"], 0)

            interrupt_receipt = root / "watchdog-interrupt.json"
            tests_dir = str(Path(__file__).resolve().parent)
            environment = dict(os.environ)
            environment["PYTHONPATH"] = tests_dir + (
                os.pathsep + environment["PYTHONPATH"] if environment.get("PYTHONPATH")
                else "")
            wrapper_code = (
                "import json,sys\n"
                "from recovery_study_trial import run_with_watchdog\n"
                "c=json.loads(sys.argv[1])\n"
                "r=run_with_watchdog(c['cmd'], **c['kw'])\n"
                "print(json.dumps(r), flush=True)\n"
                "raise SystemExit(0 if r['result']=='PASS' else 1)\n"
            )
            wrapper_config = {
                "cmd": [sys.executable, "-B", "-c", "import time; time.sleep(10)"],
                "kw": {
                    "timeout_seconds": 10,
                    "max_memory_bytes": 200 * 1024 * 1024,
                    "receipt_path": str(interrupt_receipt),
                    "poll_interval": 0.02,
                    "terminate_grace": 0.2,
                },
            }
            wrapper = subprocess.Popen(
                [sys.executable, "-B", "-c", wrapper_code, json.dumps(wrapper_config)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                env=environment)
            try:
                time.sleep(0.5)
                wrapper.send_signal(signal.SIGINT)
                stdout, stderr = wrapper.communicate(timeout=5)
            finally:
                if wrapper.poll() is None:
                    wrapper.kill()
                    wrapper.wait()
            self.assertNotEqual(wrapper.returncode, 0, stderr)
            wrapper_result = json.loads(stdout.strip().splitlines()[-1])
            self.assertEqual(wrapper_result["result"], "INTERRUPTED")
            self.assertEqual(wrapper_result["reason"], "interrupted")
            self.assertEqual(wrapper_result["signal"], int(signal.SIGINT))
            saved = json.loads(interrupt_receipt.read_text())
            self.assertEqual(saved["result"], "INTERRUPTED")
            self.assertEqual(saved["reason"], "interrupted")
            self.assertEqual(saved["signal"], int(signal.SIGINT))
            self.assertEqual(stat.S_IMODE(interrupt_receipt.stat().st_mode), 0o600)
            with self.assertRaises(ProcessLookupError):
                os.kill(wrapper_result["child_pid"], 0)


if __name__ == "__main__":
    unittest.main()
