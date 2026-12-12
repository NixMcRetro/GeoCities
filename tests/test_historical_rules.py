import copy
import unittest

from geocities_rebuild.historical_rules import classify, compare, load, validate, unique_object


class HistoricalRulesTests(unittest.TestCase):
    def test_counts_and_comparison(self):
        rows = compare()
        self.assertEqual(sum(row["archived"] for row in rows), 1167)
        self.assertEqual(sum(row["wip"] for row in rows), 826)
        self.assertEqual(sum(row["shared_exact_lines"] for row in rows), 593)
        self.assertEqual([row["archived_only"] for row in rows], [180, 53, 2, 329, 10])
        self.assertEqual([row["wip_only"] for row in rows], [180, 52, 0, 1, 0])

    def test_review_only(self):
        for branch in ("2022-archived", "WIP-Ubuntu-22.04"):
            data = load(branch)
            for f in data["files"]:
                self.assertTrue(all(e["status"] == "review_required" for e in f["entries"]))

    def test_reject_tampering(self):
        data = load("2022-archived")
        for key, value in (("status", "approved"), ("line", 0), ("tags", []),
                           ("text", "# comment"), ("execute", True)):
            with self.subTest(key=key):
                changed = copy.deepcopy(data)
                changed["files"][0]["entries"][0][key] = value
                with self.assertRaises(ValueError):
                    validate(changed, "2022-archived")

    def test_reject_unknown_source_and_duplicate_json_key(self):
        with self.assertRaises(ValueError):
            load("../outside")
        with self.assertRaises(ValueError):
            unique_object([("status", "review_required"), ("status", "approved")])

    def test_classification_is_lexical_not_authorisation(self):
        self.assertEqual(classify("cd example && convmv --notest * && rm x"),
                         ["removal", "encoding"])
        self.assertEqual(classify("find . -empty -type d -delete"), ["removal", "traversal"])
        self.assertEqual(classify("done"), ["other_or_control"])


if __name__ == "__main__":
    unittest.main()
