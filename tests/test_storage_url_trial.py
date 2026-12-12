import json
from pathlib import Path
import tempfile
import unittest

from storage_url_trial import KEYS, MISSING, fixture, index_trial, key_bytes, run_profile
from storage_scaling_trial import PROFILES, COUNT


class StorageURLTests(unittest.TestCase):
    def test_exact_keys_and_conflicting_occurrences(self):
        rows = fixture("mixed")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for kind in ("json", "sqlite"):
                _, results = index_trial(root / kind, kind, rows, list(KEYS) + [MISSING])
                self.assertEqual(results[-1], [])
                for i, ids in enumerate(results[:-1]):
                    self.assertEqual(ids, list(range(i, COUNT, len(KEYS))))
                self.assertNotEqual(results[0], results[1])
                self.assertNotEqual(results[2], results[3])
                self.assertNotEqual(results[4], results[5])
                self.assertNotEqual(results[6], results[10])
                self.assertNotEqual(results[7], results[8])
                self.assertNotEqual(results[0], results[9])
                self.assertNotEqual(results[4], results[11])
                # A single exact key can contain repeats and different payloads.
                ids = results[1]
                self.assertGreater(len({rows[i][0]["sha256"] for i in ids}), 1)
                self.assertLess(len({rows[i][0]["sha256"] for i in ids}), len(ids))

    def test_bounds(self):
        for bad in ("", "a"*513, "a\n", "é", b"x", None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                key_bytes(bad)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "index"
            with self.assertRaises(ValueError):
                index_trial(root, "json", fixture("tiny"), [KEYS[0]]*65)
            self.assertFalse(root.exists())

    def test_url_to_payload_all_backends(self):
        results = {}
        with tempfile.TemporaryDirectory() as tmp:
            for profile in PROFILES:
                root = Path(tmp) / profile
                root.mkdir()
                result = run_profile(root, profile)
                self.assertEqual(result["misses"], 2)
                for v in result["indexes"].values():
                    self.assertEqual(v["matches"], 2*COUNT)
                    self.assertEqual(v["requests"], 26)
                    self.assertTrue(v["all_verified"])
                for v in result["stores"].values():
                    self.assertEqual(v["requests"], 2*COUNT)
                    self.assertEqual(v["retrieved_bytes"], 2*v["payload_bytes"])
                    self.assertTrue(v["all_verified"])
                results[profile] = result
        print("GEOCITIES_STORAGE_URL " + json.dumps(results, sort_keys=True), flush=True)
