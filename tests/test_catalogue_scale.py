"""Dedicated large synthetic catalogue benchmark; included in full discovery."""
import json
from contextlib import closing
import sqlite3
from time import perf_counter
from pathlib import Path
import tempfile
import unittest

from geocities_rebuild.catalogue import build_catalogue, benchmark, open_catalogue, file_digest
from test_catalogue import fixture


class CatalogueScaleTest(unittest.TestCase):
    def test_beyond_pilot_record_scale(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); root=base/"input"; fixture(root,120000,800000)
            report=build_catalogue(root,base/"catalogue")
            self.assertEqual(report["counts"]["records"],120000)
            self.assertEqual(report["counts"]["missing"],800000)
            out = base/"catalogue"
            database = out/"catalogue.sqlite3"
            marker_path = out/"complete.json"
            marker = json.loads(marker_path.read_text())
            started = perf_counter()
            report["benchmark"] = benchmark(
                out, expected_manifest_sha256=report["source_manifest_sha256"],
                expected_database_sha256=report["database_sha256"])
            report["sealed_reopen_and_lookup_seconds"] = round(perf_counter()-started, 4)
            self.assertEqual(file_digest(database), report["database_sha256"])
            self.assertEqual(json.loads(marker_path.read_text()), marker)
            # Synthetic fixture only: emulate the previous unsealed header and
            # marker after sealed verification, then verify without reimport.
            database.chmod(0o600)
            with closing(sqlite3.connect(database)) as db, db:
                db.execute("PRAGMA application_id=0")
                db.execute("PRAGMA user_version=0")
            marker.pop("catalogue_version")
            marker.pop("database_sha256")
            marker_path.write_text(json.dumps(marker))
            legacy_digest = file_digest(database)
            started = perf_counter()
            with closing(open_catalogue(
                    out, legacy_manifest=root/"manifest.json",
                    expected_manifest_sha256=report["source_manifest_sha256"])) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM occurrences").fetchone(),
                                 (120000,))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM missing").fetchone(),
                                 (800000,))
            report["legacy_reopen_seconds"] = round(perf_counter()-started, 4)
            self.assertEqual(file_digest(database), legacy_digest)
            self.assertEqual(json.loads(marker_path.read_text()), marker)
            self.assertTrue(all(v["indexed_search"] for v in report["benchmark"]["queries"].values()))
            import resource
            report["peak_process_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            print("SQLITE_CATALOGUE_SCALE "+json.dumps(report,sort_keys=True),flush=True)
