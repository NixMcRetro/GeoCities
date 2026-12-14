"""Dedicated large synthetic catalogue benchmark; included in full discovery."""
import json
from contextlib import closing
import sqlite3
from time import perf_counter
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from geocities_rebuild import catalogue
from geocities_rebuild.catalogue import (build_catalogue, benchmark, open_catalogue, file_digest,
    resumable_stage, verify_completed_stage, publish_stage)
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
            # Reuse the same deterministic source instead of generating a second
            # large manifest. Simulate interruption after a committed midpoint.
            stage, published = base/"stage", base/"published"
            pins = dict(expected_manifest_sha256=report["source_manifest_sha256"],
                        expected_summary_sha256=file_digest(root/"summary.json"))
            original_commit = catalogue.commit_stage_batch
            class Midpoint(Exception):
                pass
            def interrupt_after_commit(db, state, processed, complete=False):
                next_state = original_commit(db, state, processed, complete)
                if processed >= 460000 and not complete:
                    raise Midpoint()
                return next_state
            started = perf_counter()
            with patch("geocities_rebuild.catalogue.commit_stage_batch", interrupt_after_commit):
                with self.assertRaises(Midpoint):
                    resumable_stage(root, stage, **pins)
            interrupted_seconds = perf_counter()-started
            with closing(sqlite3.connect(stage/"stage.sqlite3")) as db:
                midpoint = catalogue.stage_checkpoint(db)["processed"]
            self.assertEqual(midpoint, 460000)
            midpoint_bytes = (stage/"stage.sqlite3").stat().st_size
            started = perf_counter()
            staged = resumable_stage(root, stage, resume=True, **pins)
            resumed_seconds = perf_counter()-started
            self.assertEqual(staged["previously_committed"], midpoint)
            self.assertEqual(staged["counts"], report["counts"])
            started = perf_counter()
            verified = verify_completed_stage(root, stage, **pins)
            verification_seconds = perf_counter()-started
            started = perf_counter()
            published_report = publish_stage(root, stage, published, **pins)
            publication_seconds = perf_counter()-started
            self.assertEqual(published_report["source_stage_sha256"], verified["stage_sha256"])
            self.assertEqual(file_digest(stage/"stage.sqlite3"), verified["stage_sha256"])
            started = perf_counter()
            published_benchmark = benchmark(
                published, expected_manifest_sha256=pins["expected_manifest_sha256"],
                expected_database_sha256=published_report["database_sha256"])
            published_reopen_seconds = perf_counter()-started
            self.assertTrue(all(v["indexed_search"] for v in published_benchmark["queries"].values()))
            # Both baseline and new catalogue were checked against the same
            # independently pinned source. Retained files are counted once per
            # inode (the completion and prepared markers share an inode).
            retained = {}
            for directory in (stage, published):
                for file in directory.iterdir():
                    st = file.stat()
                    retained[(st.st_dev, st.st_ino)] = (st.st_size, st.st_blocks*512)
            report["resumable"] = dict(
                committed_midpoint=midpoint, midpoint_database_bytes=midpoint_bytes,
                interrupted_seconds=round(interrupted_seconds,4),
                resumed_seconds=round(resumed_seconds,4),
                independent_verify_seconds=round(verification_seconds,4),
                publication_seconds=round(publication_seconds,4),
                published_reopen_seconds=round(published_reopen_seconds,4),
                stage_database_bytes=(stage/"stage.sqlite3").stat().st_size,
                published_database_bytes=published_report["database_bytes"],
                retained_unique_file_bytes=sum(v[0] for v in retained.values()),
                retained_unique_allocated_bytes=sum(v[1] for v in retained.values()),
                stage_sha256=verified["stage_sha256"],
                published_sha256=published_report["database_sha256"],
                published_benchmark=published_benchmark)
            import resource
            report["peak_process_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            print("SQLITE_CATALOGUE_SCALE "+json.dumps(report,sort_keys=True),flush=True)
