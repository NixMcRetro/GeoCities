"""Dedicated large synthetic catalogue benchmark; included in full discovery."""
import json
from pathlib import Path
import tempfile
import unittest

from geocities_rebuild.catalogue import build_catalogue, benchmark
from test_catalogue import fixture


class CatalogueScaleTest(unittest.TestCase):
    def test_beyond_pilot_record_scale(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); root=base/"input"; fixture(root,120000,800000)
            report=build_catalogue(root,base/"catalogue")
            self.assertEqual(report["counts"]["records"],120000)
            self.assertEqual(report["counts"]["missing"],800000)
            report["benchmark"]=benchmark(base/"catalogue")
            self.assertTrue(all(v["indexed_search"] for v in report["benchmark"]["queries"].values()))
            import resource
            report["peak_process_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            print("SQLITE_CATALOGUE_SCALE "+json.dumps(report,sort_keys=True),flush=True)
