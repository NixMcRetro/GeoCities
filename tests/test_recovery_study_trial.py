"""Regression tests for the Phase 1 synthetic R10/R3 recovery trial."""
from dataclasses import replace
import hashlib
import inspect
import json
import unittest

from recovery_study_trial import (
    CONFIRMED_CLASSES, INFERRED_CLASSES, METHOD_FINGERPRINT, METHOD_NAMES,
    METHOD_VERSION, Outcome, RecoveryBudgetError, ResourceGuard, RunBudget,
    SyntheticAlias, SyntheticCapture, SyntheticCase, MissingView, Truth,
    build_synthetic_cases, isolate_candidate_view, page_impact_metrics,
    project_candidate_view, run_synthetic_study, score_synthetic,
    serialize_candidate_view, _METHOD_FUNCS, _METHOD_FINGERPRINT_INPUT,
)


def _without_cost(aggregate):
    return {k: v for k, v in aggregate.items() if k != "cost"}


class RecoveryStudyTrialTests(unittest.TestCase):
    def test_synthetic_fixtures_cover_families_and_negative_controls(self):
        cases = build_synthetic_cases()
        self.assertGreaterEqual(len(cases), 100)
        self.assertEqual(len(cases), 108)
        families = {case.scenario_family for case in cases}
        self.assertGreaterEqual(len(families), 16)
        self.assertEqual(len(families), 18)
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
        self.assertEqual(score["labelled_cases"], 108)
        self.assertEqual(score["matched_expected"], 108)
        self.assertEqual(score["mismatched"], 0)
        self.assertGreaterEqual(score["negative_controls"], 84)
        self.assertEqual(score["negative_control_false_confirmed"], 0)
        self.assertEqual(score["policy_tier_violations"], 0)
        aggregate = result["aggregate"]
        self.assertEqual(aggregate["result"], "PASS")
        self.assertEqual(aggregate["method_version"], METHOD_VERSION)
        self.assertEqual(aggregate["method_fingerprint"], METHOD_FINGERPRINT)
        self.assertEqual(aggregate["case_count"], 108)
        self.assertEqual(aggregate["pairs_evaluated"], 108 * len(METHOD_NAMES))
        self.assertEqual(aggregate["confirmed_url_availability_total"], 24)
        self.assertEqual(aggregate["confirmed_temporally_compatible_total"], 12)
        self.assertEqual(aggregate["inferred_substitution_total"], 24)
        self.assertEqual(aggregate["overflow_pairs_total"], 0)
        self.assertEqual(aggregate["truncated_pairs_total"], 0)
        self.assertFalse(aggregate["visual_fidelity_claimed"])
        methods = aggregate["by_method"]
        self.assertEqual(methods["M0-baseline"]["classes"]["unresolved"], 108)
        self.assertEqual(methods["M1-exact-url"]["confirmed_url_availability"], 18)
        self.assertEqual(methods["M1-exact-url"]["ambiguous"], 6)
        self.assertEqual(methods["M2-dated-alias"]["confirmed_url_availability"], 6)
        self.assertEqual(methods["M2-dated-alias"]["confirmed_temporally_compatible"], 6)
        self.assertEqual(methods["M2-dated-alias"]["ambiguous"], 6)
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
        self.assertEqual(METHOD_FINGERPRINT,
                         hashlib.sha256(_METHOD_FINGERPRINT_INPUT.encode()).hexdigest())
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
        self.assertEqual(overflow["result"], "PASS")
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
        self.assertEqual(changed["matched_expected"], 107)
        self.assertEqual(changed["mismatched"], 1)
        negative_index = next(i for i, o in enumerate(altered)
                              if o.target_ordinal == 24 and o.method == "M3-payload")
        altered[negative_index] = replace(
            altered[negative_index], classification="confirmed-url-capture",
            temporal="dated-compatible")
        changed = score_synthetic(cases, dict(result, outcomes=altered))
        self.assertGreaterEqual(changed["negative_control_false_confirmed"], 1)
        self.assertGreaterEqual(changed["policy_tier_violations"], 1)


if __name__ == "__main__":
    unittest.main()
