"""Regression tests for Phase 2 real-input adapter and scorer preparation."""
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import unittest

import recovery_study_trial as trial
import recovery_study_phase2 as phase2


def _digest(tag):
    return sha256(tag.encode("utf-8")).hexdigest()


def _capture(url, tag, *, locator=None, archive="archive-a", size=10,
             captured_at=None, soft404=False, quarantined=False):
    return trial.SyntheticCapture(
        url=url,
        payload_sha256=_digest(tag),
        payload_size=size,
        source_locator=locator or f"{archive}:0",
        captured_at=captured_at,
        soft404=soft404,
        quarantined=quarantined,
        archive_id=archive,
    )


def _target(ordinal, target_url, *, sample_id=None, stratum="S1_test",
            occurrence_ids=None, weight=None, contexts=None):
    occurrence_ids = tuple(occurrence_ids or (ordinal + 1,))
    weight = len(occurrence_ids) if weight is None else weight
    contexts = tuple(contexts or (phase2.OccurrenceContext("archive-a"),))
    return phase2.TargetSpec(
        ordinal=ordinal,
        sample_id=sample_id or f"T{ordinal + 1}",
        target_url=target_url,
        stratum=stratum,
        occurrence_ids=occurrence_ids,
        missing_reference_count=weight,
        contexts=contexts,
    )


def _outcomes_for(targets, overrides=None):
    overrides = overrides or {}
    outcomes = []
    for target in targets:
        for method in trial.METHOD_NAMES:
            kwargs = overrides.get((target.ordinal, method), {})
            outcomes.append(trial.Outcome(
                target.ordinal, method,
                kwargs.get("classification", "unresolved"),
                kwargs.get("temporal", "undated-unknown"),
                kwargs.get("conflict", False),
                kwargs.get("overflow", False),
                kwargs.get("truncated", False),
                kwargs.get("not_evaluated", False),
                kwargs.get("observation_only", False),
                kwargs.get("proposal_count", 0),
                kwargs.get("retained_count", 0),
                kwargs.get("dropped_count", 0),
                kwargs.get("reason", ""),
            ))
    return outcomes


def _ledger_row(ordinal, method, proposed_class, url="http://example.invalid/candidate"):
    return {
        "target_ordinal": ordinal,
        "method": method,
        "proposed_class": proposed_class,
        "candidate_url": url,
        "payload_sha256": _digest(f"{ordinal}:{method}:{proposed_class}"),
        "source_locators": [f"archive-{ordinal}:0"],
        "temporal": "undated-unknown",
        "reason": "test",
        "observation_only": False,
    }


class RecoveryStudyPhase2Tests(unittest.TestCase):
    def test_frozen_configuration_and_resource_limits(self):
        frozen = phase2.frozen_configuration()
        self.assertEqual(frozen["method_fingerprint"],
                         phase2.EXPECTED_METHOD_FINGERPRINT)
        self.assertEqual(frozen["temporal_policy_fingerprint"],
                         phase2.EXPECTED_TEMPORAL_POLICY_FINGERPRINT)
        self.assertEqual(frozen["method_order"], list(trial.METHOD_NAMES))
        self.assertEqual(frozen["per_method_target_candidate_limit"], 5)
        self.assertEqual(frozen["global_row_limit"], 2000)
        budget = phase2.phase2_budget()
        self.assertEqual(budget.wall_seconds, 1200.0)
        self.assertEqual(budget.max_rss_kib, 2 * 1024 * 1024)
        self.assertEqual(budget.max_analysis_payload_bytes, 64 * 1024 ** 2)
        self.assertEqual(budget.max_scratch_bytes, 256 * 1024 ** 2)
        self.assertEqual(phase2.PHASE2_MAX_LEDGER_BYTES, 20 * 1024 ** 2)
        # Host requirement includes 2 GiB process + 2 GiB reserve and
        # 256 MiB scratch + 20 MiB ledger + 1 GiB reserve.
        self.assertEqual(
            budget.max_rss_kib * 1024 + phase2.PHASE2_HOST_MEMORY_RESERVE_BYTES,
            4 * 1024 ** 3)
        self.assertEqual(
            budget.max_scratch_bytes + phase2.PHASE2_MAX_LEDGER_BYTES
            + phase2.PHASE2_HOST_DISK_RESERVE_BYTES,
            1_363_148_800)

    def test_private_ledger_cap_and_exclusive_write(self):
        with tempfile.TemporaryDirectory() as directory:
            os.chmod(directory, 0o700)
            path = Path(directory) / "ledger.json"
            info = phase2.write_private_ledger(path, [{"a": 1}], max_bytes=1024)
            self.assertEqual(info["bytes"], len(b'[{"a":1}]\n'))
            self.assertEqual(info["mode"], "0o600")
            self.assertTrue(path.is_file())
            with self.assertRaises(FileExistsError):
                phase2.write_private_ledger(path, [{"a": 2}])
            big = Path(directory) / "too-big.json"
            with self.assertRaises(phase2.LedgerLimitExceeded):
                phase2.write_private_ledger(big, ["x" * 100], max_bytes=10)
            self.assertFalse(big.exists())

    def test_sample_manifest_validation_and_adapter_mapping(self):
        d_a = _digest("a")
        d_b = _digest("b")
        manifest = {
            "records": [
                {"id": 1, "url": "http://example.invalid/a/index.html",
                 "sha256": d_a, "size": 10, "archive_sha256": "A",
                 "member_ordinal": 1},
                {"id": 2, "url": "http://example.invalid/b/index.html",
                 "sha256": d_b, "size": 20, "archive_sha256": "B",
                 "member_ordinal": 1},
                {"id": 4, "url": "http://example.invalid/page1.html",
                 "charset": "windows-1252", "archive_sha256": "A",
                 "member_ordinal": 4},
                {"id": 5, "url": "http://example.invalid/page2.html",
                 "charset": None, "archive_sha256": "B", "member_ordinal": 5},
            ],
            "missing": [
                {"id": 1, "source_id": 4, "source_archive_sha256": "A",
                 "target": "http://example.invalid/dir", "role": "href"},
                {"id": 2, "source_id": 5, "source_archive_sha256": "B",
                 "target": "http://example.invalid/dir", "role": "href"},
                {"id": 3, "source_id": 4, "source_archive_sha256": "A",
                 "target": "http://example.invalid/other", "role": "src"},
            ],
        }
        sample = {
            "schema": "geo51-r10-r3-phase0-sample-manifest-v1",
            "selected_count": 1,
            "selected_stratum_counts": {"S1_test": 1},
            "shortfalls": {},
            "targets": [{
                "sample_id": "T1",
                "target": "http://example.invalid/dir",
                "stratum": "S1_test",
                "occurrence_ids": [1, 2],
                "missing_reference_count": 2,
            }],
        }
        registration = {
            "schema": "geo51-r10-r3-phase0-registration-v1",
            "selected_count": 1,
            "selected_stratum_counts": {"S1_test": 1},
            "shortfalls": {},
            "quota_per_nonempty_stratum": 25,
            "maximum_unique_targets": 200,
        }
        summary = phase2.validate_sample_manifest(registration, sample)
        self.assertEqual(summary["selected_targets"], 1)
        self.assertEqual(summary["strata"], 1)
        self.assertEqual(summary["selected_occurrences"], 2)
        broken = dict(sample, selected_count=2)
        with self.assertRaises(ValueError):
            phase2.validate_sample_manifest(registration, broken)

        targets = phase2.sample_targets_from_manifest(sample, manifest)
        self.assertEqual(len(targets), 1)
        self.assertEqual(len(targets[0].contexts), 2)
        self.assertEqual(
            {context.source_encoding for context in targets[0].contexts},
            {"windows-1252", "utf-8"})
        pages = phase2.page_occurrences_for_sample(targets, manifest)
        self.assertEqual(pages, {4: (1, 3), 5: (2,)})
        material = phase2.build_candidate_material(manifest)
        self.assertEqual(len(material.captures), 2)
        self.assertEqual({c.archive_id for c in material.captures}, {"A", "B"})
        filtered = phase2.build_candidate_material(
            manifest, excluded_locators={"A:1"},
            quarantined_locators={"B:1"})
        self.assertEqual(len(filtered.captures), 1)
        self.assertTrue(filtered.captures[0].quarantined)
        aliases = phase2.normalise_aliases([{
            "from_url": "http://example.invalid/old",
            "to_url": "http://example.invalid/new",
            "evidence_kind": "meta-refresh",
            "evidence_locator": "evidence:meta",
        }])
        self.assertEqual(len(aliases), 1)
        self.assertEqual(aliases[0].evidence_kind, "meta-refresh")

    def test_m0_target_union_preserves_cross_context_conflict(self):
        captures = (
            _capture("http://example.invalid/dir/index.html", "payload-a",
                     locator="archive-a:0", archive="archive-a"),
            _capture("http://example.invalid/dir/index.html", "payload-b",
                     locator="archive-b:0", archive="archive-b"),
        )
        material = phase2.CandidateMaterial(tuple(sorted(
            captures, key=trial._capture_sort_key)))
        target = _target(
            0, "http://example.invalid/dir",
            contexts=(phase2.OccurrenceContext("archive-a"),
                      phase2.OccurrenceContext("archive-b")))
        result = phase2.run_candidate_study(
            (target,), material, max_candidates=5, global_limit=2000)
        self.assertEqual(result["result"], "PASS")
        self.assertEqual(result["m0_context_counts"], [2])
        outcome = [o for o in result["outcomes"] if o.method == "M0-baseline"][0]
        self.assertEqual(outcome.classification, "ambiguous")
        self.assertTrue(outcome.conflict)
        m0_rows = [row for row in result["ledger"] if row["method"] == "M0-baseline"]
        self.assertEqual(len(m0_rows), 2)
        self.assertEqual({row["payload_sha256"] for row in m0_rows},
                         {_digest("payload-a"), _digest("payload-b")})
        self.assertEqual({row["source_locators"][0] for row in m0_rows},
                         {"archive-a:0", "archive-b:0"})

    def test_m0_single_context_is_confirmed_and_overflow_is_bounded(self):
        captures = (
            _capture("http://example.invalid/dir/index.html", "payload-a",
                     locator="archive-a:0", archive="archive-a"),
            _capture("http://example.invalid/dir/index.html", "payload-b",
                     locator="archive-b:0", archive="archive-b"),
        )
        material = phase2.CandidateMaterial(tuple(sorted(
            captures, key=trial._capture_sort_key)))
        target = _target(0, "http://example.invalid/dir")
        result = phase2.run_candidate_study((target,), material)
        m0 = [o for o in result["outcomes"] if o.method == "M0-baseline"][0]
        self.assertEqual(m0.classification, "confirmed-url-capture")
        # Six conflicting baseline captures in an unrelated source context
        # overflow the five-row retention cap and must remain truncated.
        many = []
        for index in range(6):
            many.append(_capture(
                "http://example.invalid/many/index.html", f"payload-{index}",
                locator=f"archive-{index}:0", archive=f"archive-{index}"))
        overflow_material = phase2.CandidateMaterial(tuple(sorted(
            many, key=trial._capture_sort_key)))
        overflow_target = _target(
            0, "http://example.invalid/many",
            contexts=(phase2.OccurrenceContext("archive-other"),))
        overflow_result = phase2.run_candidate_study(
            (overflow_target,), overflow_material)
        overflow_m0 = [
            o for o in overflow_result["outcomes"]
            if o.method == "M0-baseline"][0]
        self.assertEqual(overflow_m0.classification, "ambiguous-truncated")
        self.assertTrue(overflow_m0.overflow)
        self.assertTrue(overflow_m0.truncated)
        self.assertEqual(overflow_m0.dropped_count, 1)
        self.assertEqual(
            len([row for row in overflow_result["ledger"]
                 if row["method"] == "M0-baseline"]), 5)

    def test_methods_aliases_payload_hint_limit_and_withheld_projection(self):
        captures = (
            _capture("http://example.invalid/asset.gif", "exact",
                     locator="archive-a:0"),
            _capture("http://example.invalid/dest.gif", "dest",
                     locator="archive-a:1", captured_at="2001-05-02"),
            _capture("http://example.invalid/actual/IMG.GIF", "payload",
                     locator="archive-a:2"),
        )
        material = phase2.CandidateMaterial(tuple(sorted(
            captures, key=trial._capture_sort_key)))
        exact_target = _target(0, "http://example.invalid/asset.gif")
        result = phase2.run_candidate_study((exact_target,), material)
        m1 = [o for o in result["outcomes"] if o.method == "M1-exact-url"][0]
        self.assertEqual(m1.classification, "confirmed-url-capture")
        self.assertEqual(m1.temporal, "undated-unknown")

        meta_target = _target(0, "http://example.invalid/meta")
        meta_aliases = phase2.normalise_aliases([{
            "from_url": "http://example.invalid/meta",
            "to_url": "http://example.invalid/dest.gif",
            "evidence_kind": "meta-refresh",
            "evidence_locator": "evidence:meta",
        }])
        meta_result = phase2.run_candidate_study(
            (meta_target,), material, aliases=meta_aliases)
        meta_m2 = [
            o for o in meta_result["outcomes"] if o.method == "M2-dated-alias"][0]
        self.assertEqual(meta_m2.classification, "unresolved")
        self.assertTrue(meta_m2.observation_only)

        dated_target = _target(0, "http://example.invalid/old")
        dated_aliases = phase2.normalise_aliases([{
            "from_url": "http://example.invalid/old",
            "to_url": "http://example.invalid/dest.gif",
            "evidence_kind": "dated-link",
            "evidence_locator": "evidence:dated",
            "observed_date": "2001-05-01",
            "page_date": "2001-05-01",
            "identity_established": True,
            "identity_evidence_locator": "evidence:identity",
        }])
        dated_result = phase2.run_candidate_study(
            (dated_target,), material, aliases=dated_aliases)
        dated_m2 = [
            o for o in dated_result["outcomes"] if o.method == "M2-dated-alias"][0]
        self.assertEqual(dated_m2.classification, "confirmed-dated-alias")
        self.assertEqual(dated_m2.temporal, "dated-compatible")

        payload_target = _target(0, "http://example.invalid/needed.gif")
        good_hint = trial.SyntheticPayloadHint(
            _digest("payload"), "synthetic:independent:test", True)
        payload_result = phase2.run_candidate_study(
            (payload_target,), material,
            payload_hints={"T1": good_hint})
        m3 = [o for o in payload_result["outcomes"] if o.method == "M3-payload"][0]
        self.assertEqual(m3.classification, "inferred-payload-substitution")
        realish_hint = trial.SyntheticPayloadHint(
            _digest("payload"), "archive:evidence:1", True)
        realish_result = phase2.run_candidate_study(
            (payload_target,), material,
            payload_hints={"T1": realish_hint})
        realish_m3 = [
            o for o in realish_result["outcomes"] if o.method == "M3-payload"][0]
        self.assertEqual(realish_m3.classification, "unresolved")

        contextual_target = _target(0, "http://example.invalid/img.gif")
        contextual_result = phase2.run_candidate_study(
            (contextual_target,), material)
        m4 = [o for o in contextual_result["outcomes"]
              if o.method == "M4-contextual"][0]
        self.assertEqual(m4.classification, "inferred-contextual-substitution")

        withheld = captures[0]
        isolated_result = phase2.run_candidate_study(
            (exact_target,), material, withheld_captures=(withheld,))
        isolated_m1 = [
            o for o in isolated_result["outcomes"] if o.method == "M1-exact-url"][0]
        self.assertEqual(isolated_m1.classification, "unresolved")
        self.assertEqual(isolated_result["ledger"], [])

    def test_global_truncation_determinism_and_budget_failure(self):
        captures = (
            _capture("http://example.invalid/a.gif", "a", locator="archive-a:0"),
            _capture("http://example.invalid/b.gif", "b", locator="archive-a:1"),
        )
        material = phase2.CandidateMaterial(tuple(sorted(
            captures, key=trial._capture_sort_key)))
        targets = (
            _target(0, "http://example.invalid/a.gif"),
            _target(1, "http://example.invalid/b.gif"),
        )
        first = phase2.run_candidate_study(
            targets, material, global_limit=1)
        second = phase2.run_candidate_study(
            targets, material, global_limit=1)
        self.assertEqual(first["result"], "TRUNCATED")
        self.assertTrue(first["global_truncated"])
        self.assertIsNotNone(first["cutoff_marker"])
        self.assertEqual(first["outcomes"], second["outcomes"])
        self.assertEqual(first["ledger"], second["ledger"])
        self.assertEqual(len(first["ledger"]), 1)
        for outcome in first["outcomes"]:
            if outcome.not_evaluated:
                self.assertNotIn(
                    outcome.classification,
                    trial.CONFIRMED_CLASSES + trial.INFERRED_CLASSES)

        budget = trial.RunBudget(
            wall_seconds=10.0, max_rss_kib=1,
            max_analysis_payload_bytes=1024, max_scratch_bytes=1024)
        guard = trial.ResourceGuard(budget, rss_kib=lambda: 2)
        failed = phase2.run_candidate_study(
            targets, material, guard=guard, global_limit=2000)
        self.assertEqual(failed["result"], "BUDGET_EXCEEDED")
        self.assertEqual(failed["budget_receipt"]["reason"], "aggregate-memory")
        self.assertIn("partial_ledger_sha256", failed["budget_receipt"])

    def test_scorer_separates_target_occurrence_page_and_candidate_metrics(self):
        targets = (
            _target(0, "http://example.invalid/t1", sample_id="T1",
                    stratum="S1_platform", occurrence_ids=(1,), weight=10),
            _target(1, "http://example.invalid/t2", sample_id="T2",
                    stratum="S2_prefix", occurrence_ids=(2,), weight=90),
            _target(2, "http://example.invalid/t3", sample_id="T3",
                    stratum="S7_conflicting_candidates", occurrence_ids=(3,),
                    weight=5),
            _target(3, "http://example.invalid/t4", sample_id="T4",
                    stratum="S8_unsupported_malformed_negative_controls",
                    occurrence_ids=(4,), weight=5),
        )
        outcomes = _outcomes_for(targets, {
            (0, "M1-exact-url"): {
                "classification": "confirmed-url-capture",
                "temporal": "undated-unknown"},
            (1, "M2-dated-alias"): {
                "classification": "confirmed-dated-alias",
                "temporal": "dated-compatible"},
            (2, "M1-exact-url"): {
                "classification": "ambiguous", "conflict": True},
        })
        ledger = [
            _ledger_row(0, "M1-exact-url", "confirmed-url-capture"),
            _ledger_row(1, "M2-dated-alias", "confirmed-dated-alias"),
            _ledger_row(1, "M3-payload", "inferred-payload-substitution"),
        ]
        target_labels = {
            "T1": "exact-url-evidence",
            "T2": "dated-alias-evidence",
            "T3": "ambiguous/conflicting",
            "T4": "no-evidence",
        }
        candidate_labels = {"0": "supported", "1": "contradicted", "2": "supported"}
        blinded = phase2.blinded_adjudication_rows(ledger)
        self.assertEqual([row["row_id"] for row in blinded], ["0", "1", "2"])
        blinded_text = json.dumps(blinded)
        for hidden in ("method", "reason", "proposed_class", "temporal",
                       "M1-exact-url", "M2-dated-alias", "M3-payload"):
            self.assertNotIn(hidden, blinded_text)
        self.assertIn("http://example.invalid/candidate", blinded_text)
        pages = {10: (1, 2, 99), 11: (3, 4)}
        aggregate = phase2.score_phase2_study(
            targets, outcomes, ledger, target_labels, candidate_labels,
            page_occurrences=pages,
            m0_context_counts=(1, 2, 1, 1),
            frozen_target_labels_sha256=phase2.canonical_sha256(target_labels),
            frozen_candidate_labels_sha256=phase2.canonical_sha256(candidate_labels),
        )
        self.assertEqual(aggregate["sample"]["targets"], 4)
        self.assertEqual(aggregate["sample"]["occurrences"], 110)
        self.assertEqual(aggregate["sample"]["largest_target_occurrences"], 90)
        self.assertAlmostEqual(
            aggregate["sample"]["largest_target_occurrence_share"], 90 / 110)
        self.assertEqual(
            aggregate["target_level"]["by_method"]["M1-exact-url"]
            ["confirmed_url_availability"], 1)
        self.assertEqual(
            aggregate["target_level"]["by_method"]["M2-dated-alias"]
            ["confirmed_temporally_compatible"], 1)
        self.assertEqual(
            aggregate["occurrence_weighted"]["by_method"]["M1-exact-url"]
            ["confirmed_url_availability"], 10)
        self.assertEqual(
            aggregate["occurrence_weighted"]["by_method"]["M2-dated-alias"]
            ["confirmed_temporally_compatible"], 90)
        self.assertEqual(
            aggregate["occurrence_weighted"]["by_method"]["M1-exact-url"]
            ["excluding_largest_target"]["confirmed_url_availability"], 10)
        self.assertEqual(
            aggregate["occurrence_weighted"]["by_method"]["M2-dated-alias"]
            ["excluding_largest_target"]["confirmed_temporally_compatible"], 0)
        self.assertEqual(
            aggregate["m0_target_union"]["multi_context_targets"], 1)
        self.assertEqual(
            aggregate["m0_target_union"]["total_occurrence_contexts"], 5)
        m1 = aggregate["candidate_metrics"]["M1-exact-url"]
        self.assertEqual((m1["confirmed_tp"], m1["confirmed_fp"]), (1, 0))
        self.assertEqual(m1["confirmed_precision"], 1.0)
        m2 = aggregate["candidate_metrics"]["M2-dated-alias"]
        self.assertEqual((m2["confirmed_tp"], m2["confirmed_fp"]), (0, 1))
        self.assertEqual(m2["confirmed_precision"], 0.0)
        m3 = aggregate["candidate_metrics"]["M3-payload"]
        self.assertEqual((m3["inferred_tp"], m3["inferred_fp"]), (1, 0))
        self.assertEqual(m3["inferred_support_precision"], 1.0)
        self.assertEqual(
            aggregate["negative_controls"]["by_method"]["M1-exact-url"]
            ["negative_controls"], 2)
        self.assertEqual(
            aggregate["negative_controls"]["by_method"]["M1-exact-url"]
            ["false_positive_controls"], 0)
        page_m1 = aggregate["page_impact"]["M1-exact-url"]
        self.assertEqual(page_m1["original_missing_references"], 5)
        self.assertEqual(page_m1["sampled_missing_references"], 4)
        self.assertEqual(page_m1["unsampled_missing_references"], 1)
        self.assertEqual(page_m1["confirmed_url_availability_references"], 1)
        self.assertAlmostEqual(page_m1["confirmed_url_availability_fraction"], 0.2)
        self.assertFalse(page_m1["visual_fidelity_claimed"])
        self.assertNotIn("private_page_reports", aggregate)
        private_scored = phase2.score_phase2_study(
            targets, outcomes, ledger, target_labels, candidate_labels,
            page_occurrences=pages, include_private_page_reports=True)
        self.assertIn("private_page_reports", private_scored)
        # Public aggregate must not expose target strings, URLs, digests,
        # locators, sample IDs or candidate labels.
        text = json.dumps(aggregate)
        for secret in ["http://example.invalid", "archive-", "T1", "T2", "T3",
                       "T4", "http://example.invalid/candidate",
                       _digest("payload")]:
            self.assertNotIn(secret, text)
        # Digest and complete-coverage checks.
        with self.assertRaises(ValueError):
            phase2.score_phase2_study(
                targets, outcomes, ledger, target_labels, candidate_labels,
                frozen_target_labels_sha256="0" * 64)
        incomplete = dict(target_labels)
        incomplete.pop("T4")
        with self.assertRaises(ValueError):
            phase2.score_phase2_study(
                targets, outcomes, ledger, incomplete, candidate_labels)

    def test_policy_tier_violation_and_negative_control_detection(self):
        targets = (
            _target(0, "http://example.invalid/t1", sample_id="T1",
                    stratum="S8_unsupported_malformed_negative_controls"),
        )
        outcomes = _outcomes_for(targets, {
            (0, "M1-exact-url"): {
                "classification": "confirmed-url-capture",
                "temporal": "undated-unknown"},
        })
        ledger = [_ledger_row(0, "M1-exact-url", "confirmed-url-capture")]
        target_labels = {"T1": "payload-only-different-url"}
        candidate_labels = {"0": "supported"}
        aggregate = phase2.score_phase2_study(
            targets, outcomes, ledger, target_labels, candidate_labels)
        self.assertGreater(
            aggregate["policy_tier_violations"]["M1-exact-url"], 0)
        self.assertEqual(aggregate["result"], "VIOLATION")
        self.assertEqual(
            aggregate["negative_controls"]["by_method"]["M1-exact-url"]
            ["false_confirmed_controls"], 1)
        self.assertEqual(
            aggregate["negative_controls"]["by_method"]["M1-exact-url"]
            ["false_positive_controls"], 1)


if __name__ == "__main__":
    unittest.main()
