"""Bounded index cardinality comparison; not production scale."""
import json
from pathlib import Path
import tempfile
import unittest
from storage_url_trial import index_trial
from storage_scaling_trial import rows_for, COUNT
from storage_comparison_trial import BACKENDS, compare


class URLCardinalityTests(unittest.TestCase):
    def test_index_cardinality_and_combined_allocation(self):
        report = {}
        with tempfile.TemporaryDirectory() as tmp:
            for cardinality in (1, 12, 192):
                root = Path(tmp) / str(cardinality)
                root.mkdir()
                keys = ["http://synthetic.invalid/Area/%04d" % i
                        for i in range(cardinality)]
                rows = [(dict(m, url_identity=keys[i % cardinality]), p)
                        for i,(m,p) in enumerate(rows_for("tiny"))]
                # Complete independent verification during setup; fixed sample
                # of at most 48 distinct hit keys plus a miss for timed queries.
                stride = max(1, cardinality//48)
                queries = keys[::stride]+["http://synthetic.invalid/missing"]
                indexes = {}
                for kind in ("json","sqlite"):
                    evidence, ids = index_trial(root/kind,kind,rows,queries)
                    self.assertEqual(ids[-1],[])
                    self.assertTrue(evidence["all_verified"])
                    self.assertEqual(sum(map(len,ids)),len(queries[:-1])*(COUNT//cardinality))
                    indexes[kind] = evidence
                stores = {}
                for backend in BACKENDS:
                    v = compare(root/backend,backend,rows)
                    self.assertTrue(v["verified"])
                    stores[backend] = dict(payload_store_allocated=v["allocated_bytes"],
                        combined_allocated={k:v["allocated_bytes"]+e["allocated_bytes"]
                                            for k,e in indexes.items()})
                report[str(cardinality)] = dict(indexes=indexes,stores=stores)
        print("GEOCITIES_URL_CARDINALITY "+json.dumps(report,sort_keys=True),flush=True)
