import json
from pathlib import Path
import tempfile
import unittest

from storage_comparison_trial import BACKENDS
from storage_temporal_scaling_trial import PROFILES, run


class TemporalScalingTests(unittest.TestCase):
    def test_combined_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            for profile, cardinalities in PROFILES.items():
                with self.subTest(profile=profile):
                    root=Path(tmp)/profile
                    root.mkdir()
                    result=run(root,profile)
                    self.assertEqual(set(result),set(BACKENDS))
                    self.assertEqual(len({x["manifest_sha256"] for x in result.values()}),1)
                    self.assertEqual(len({x["payload_bytes"] for x in result.values()}),1)
                    for x in result.values():
                        self.assertEqual(x["temporal_queries"]["requests"],384)
                        self.assertEqual(x["ordinal_queries"]["requests"],384)
                        self.assertTrue(x["ordinal_queries"]["all_verified"])
                        self.assertGreaterEqual(x["published"]["allocated_bytes"],
                                                x["stage"]["allocated_bytes"])
                    print("GEOCITIES_TEMPORAL_SCALE "+json.dumps(
                        dict(profile=profile,cardinalities=cardinalities,backends=result),
                        sort_keys=True),flush=True)
