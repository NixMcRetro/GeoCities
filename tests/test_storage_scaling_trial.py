import json
from pathlib import Path
import tempfile
import unittest

from storage_scaling_trial import PROFILES, COUNT, REQUESTS, run_profile


class StorageScalingTests(unittest.TestCase):
    def test_profiles_and_indexed_random_access(self):
        results={}
        with tempfile.TemporaryDirectory() as tmp:
            for profile in PROFILES:
                with self.subTest(profile=profile):
                    root=Path(tmp)/profile
                    root.mkdir()
                    results[profile]=run_profile(root,profile)
                    values=list(results[profile].values())
                    self.assertEqual(len({v["manifest_sha256"] for v in values}),1)
                    self.assertEqual(len({v["payload_bytes"] for v in values}),1)
                    for v in values:
                        self.assertEqual(v["occurrences"],COUNT)
                        self.assertEqual(v["requests"],REQUESTS)
                        self.assertEqual(v["retrieved_bytes"],2*v["payload_bytes"])
                        self.assertTrue(v["verified"] and v["all_verified"])
        print("GEOCITIES_STORAGE_SCALING "+json.dumps(results,sort_keys=True),flush=True)
