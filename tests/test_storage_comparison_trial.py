import json
from pathlib import Path
import tempfile
import unittest

from storage_comparison_trial import BACKENDS, compare, fixture


class StorageComparisonTests(unittest.TestCase):
    def test_identical_occurrences_and_backend_fixity(self):
        rows=fixture()
        self.assertEqual(len(rows),96)
        self.assertLess(len({m["raw_name_hex"] for m,_ in rows}),len(rows))
        self.assertLess(len({m["sha256"] for m,_ in rows}),len(rows))
        self.assertGreater(len({m["sha256"] for m,_ in rows if m["raw_name_hex"]==b"duplicate".hex()}),1)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            evidence={b:compare(root/b,b,rows) for b in BACKENDS}
            self.assertEqual(len({v["manifest_sha256"] for v in evidence.values()}),1)
            self.assertEqual(len({v["payload_bytes"] for v in evidence.values()}),1)
            for v in evidence.values():
                self.assertTrue(v["verified"])
                self.assertEqual(v["occurrences"],96)
                self.assertGreaterEqual(v["logical_file_bytes"],v["payload_bytes"])
            print("GEOCITIES_STORAGE_BASELINE "+json.dumps(evidence,sort_keys=True),flush=True)
