import json
import sqlite3
from contextlib import closing
from pathlib import Path
import tempfile
import unittest

from storage_comparison_trial import BACKENDS, compare, fixture, verify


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

    def test_mutated_payload_rejected_without_overwriting_and_fresh_recovery(self):
        rows=fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for backend in BACKENDS:
                with self.subTest(backend=backend):
                    bad=root/(backend+"-bad")
                    compare(bad,backend,rows)
                    if backend=="sqlite-shards":
                        with closing(sqlite3.connect(bad/"shard-1.sqlite")) as con, con:
                            con.execute("UPDATE occurrences SET payload=? WHERE ordinal=1",(b"x"*31,))
                    elif backend in ("packed","warc"):
                        index=json.loads((bad/"index.json").read_bytes())
                        with (bad/"objects").open("r+b") as f:
                            f.seek(index[1]["offset"])
                            f.write(b"x")
                    else:
                        with (bad/"object-000001").open("r+b") as f:
                            f.write(b"x")
                    with self.assertRaises(ValueError):
                        verify(bad,backend,rows)
                    # Do not replace or repair a corrupt staging namespace.
                    with self.assertRaises(ValueError):
                        compare(bad,backend,rows)
                    self.assertTrue(compare(root/(backend+"-fresh"),backend,rows)["verified"])
                    with self.assertRaises(ValueError):
                        verify(bad,backend,rows)
