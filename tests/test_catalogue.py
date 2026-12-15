"""Synthetic-only SQLite catalogue prototype tests."""
from contextlib import closing
import json
import shutil
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from geocities_rebuild.catalogue import (build_catalogue, benchmark, Stream,
                                        open_catalogue, file_digest, resumable_stage,
                                        stage_checkpoint, verify_completed_stage, publish_stage)
from geocities_rebuild.catalogue_queries import CatalogueQueries


def fixture(root, n=6, m=11):
    root.mkdir()
    archive = "a"*64
    digest = "b"*64
    def row(i):
        path = (b"/Logo.gif" if i == 0 else b"/logo.gif" if i == 1 else
                b"/q.html?A" if i == 2 else b"/q.html?a" if i == 3 else
                b"/" + str(i).encode() + b"\xff")
        return dict(id=i, archive_sha256=archive, member_ordinal=i, name_hex=path.hex(),
                    host="example.com", path_hex=path.hex(), sha256=digest, size=1,
                    presentation="r/%d/asset.gif"%i, mtime=946684800)
    # Write fixture incrementally, rather than using large Python lists.
    with (root/"manifest.json").open("w") as f:
        f.write('{"payload_layout":"sha256-v1","archives":'+json.dumps([{"sha256":archive}])+',"records":[')
        for i in range(n):
            if i: f.write(",")
            json.dump(row(i), f)
        f.write('],"missing":[')
        for i in range(m):
            if i: f.write(",")
            json.dump(dict(id=i+1, source_id=i%n, source_archive_sha256=archive,
                           target="http://example.com/missing/"+str(i), role="href",
                           reason="not-captured"), f)
        f.write('],"source_affine":[],"resolution_counts":{"not-captured":'+str(m)+'}}')
    (root/"summary.json").write_text(json.dumps(dict(archive_count=1, entries=n,
                                       missing_references=m, source_affine_references=0)))


class CatalogueTest(unittest.TestCase):
    def test_main_database_page_budget_and_publication(self):
        from geocities_rebuild import catalogue
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); root=base/"input"; fixture(root, 7, 13)
            pins=dict(expected_manifest_sha256=file_digest(root/"manifest.json"),
                      expected_summary_sha256=file_digest(root/"summary.json"))
            reference=base/"reference"
            size=build_catalogue(root, reference)["database_bytes"]
            with patch.object(catalogue, "MAX_DATABASE", size+1):
                out=base/"exact"
                self.assertEqual(build_catalogue(root,out)["database_bytes"],size)
                with closing(open_catalogue(out)) as db:
                    self.assertEqual(db.execute("PRAGMA page_size").fetchone(), (4096,))
            with patch.object(catalogue, "MAX_DATABASE", size-1):
                bad=base/"over-budget"
                with self.assertRaisesRegex(sqlite3.DatabaseError,"full"):
                    build_catalogue(root,bad)
                self.assertFalse((bad/"complete.json").exists())
                with self.assertRaisesRegex(ValueError,"database size"):
                    open_catalogue(reference)
            stage=base/"stage"
            resumable_stage(root,stage,**pins)
            database=stage/"stage.sqlite3"
            stage_size=database.stat().st_size
            before=file_digest(database)
            with patch.object(catalogue,"MAX_DATABASE",stage_size-1):
                with self.assertRaisesRegex(ValueError,"byte budget"):
                    resumable_stage(root,stage,resume=True,**pins)
                with self.assertRaisesRegex(ValueError,"Invalid stage database"):
                    publish_stage(root,stage,base/"bad-publication",**pins)
            self.assertEqual(file_digest(database),before)
            self.assertFalse((base/"bad-publication").exists())
            # Emulate an existing valid stage from a SQLite build with a
            # different default page size. Resume and copy must not change it.
            with closing(sqlite3.connect(database)) as db:
                db.execute("PRAGMA page_size=8192")
                db.execute("VACUUM")
            old_size=database.stat().st_size
            old_pin=file_digest(database)
            with patch.object(catalogue,"MAX_DATABASE",old_size+1):
                resumable_stage(root,stage,resume=True,**pins)
                self.assertEqual(file_digest(database),old_pin)
                out=base/"published"
                report=publish_stage(root,stage,out,**pins)
                self.assertLessEqual(report["database_bytes"],old_size+1)
                with closing(open_catalogue(out)) as db:
                    self.assertEqual(db.execute("PRAGMA page_size").fetchone(),(8192,))
                self.assertEqual(file_digest(database),old_pin)

    def test_roundtrip_and_exact_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); root=base/"input"; out=base/"catalogue"
            fixture(root)
            before=(root/"manifest.json").read_bytes()
            result=build_catalogue(root,out)
            self.assertTrue(result["row_roundtrip_verified"])
            self.assertEqual(result["counts"]["missing"],11)
            self.assertEqual((root/"manifest.json").read_bytes(), before)
            with closing(sqlite3.connect((out/"catalogue.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
                self.assertEqual(db.execute("SELECT id FROM occurrences WHERE host=? AND path=?",
                                            ("example.com",b"/Logo.gif")).fetchall(),[(0,)])
                self.assertEqual(db.execute("SELECT id FROM occurrences WHERE host=? AND folded=? ORDER BY id",
                                            ("example.com",b"/logo.gif")).fetchall(),[(0,),(1,)])
                self.assertEqual(db.execute("SELECT folded FROM occurrences WHERE id IN (2,3)").fetchall(),
                                 [(None,),(None,)])
                self.assertEqual(db.execute("SELECT path FROM occurrences WHERE id=4").fetchone()[0],b"/4\xff")
                self.assertEqual(db.execute("SELECT capture_date,http_last_modified FROM occurrences WHERE id=0").fetchone(),
                                 (None,None))
            self.assertTrue(all(v["indexed_search"] for v in benchmark(out)["queries"].values()))
            with self.assertRaises(FileExistsError):
                build_catalogue(root,out)
            with self.assertRaises(ValueError):
                build_catalogue(root,root/"catalogue")

    def test_reject_incomplete_and_bad_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); root=base/"input"; fixture(root)
            p=root/"manifest.json"; data=p.read_text()
            p.write_text(data.replace('"source_id": 0','"source_id": 999',1))
            with self.assertRaises(sqlite3.IntegrityError):
                build_catalogue(root,base/"bad")
            self.assertFalse((base/"bad/complete.json").exists())
            p.write_text(data[:-1])
            with self.assertRaises(ValueError):
                build_catalogue(root,base/"truncated")
            self.assertFalse((base/"truncated/complete.json").exists())

    def test_chunk_boundaries(self):
        from io import StringIO
        data=json.dumps(dict(archives=[],records=[{"a":123456789,"b":"x"*200}],
                             missing=[],source_affine=[],regular_payload_bytes=1234567))
        with patch("geocities_rebuild.catalogue.CHUNK",7):
            values=list(Stream(StringIO(data)).entries())
        self.assertEqual(values,[("records",{"a":123456789,"b":"x"*200}),
                                 ("metadata",("regular_payload_bytes",1234567))])

    def test_sealed_reopening_and_same_size_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root, out = base/"input", base/"catalogue"
            fixture(root)
            report = build_catalogue(root, out)
            database = out/"catalogue.sqlite3"
            self.assertEqual(report["catalogue_version"], 1)
            self.assertEqual(report["database_sha256"], file_digest(database))
            with CatalogueQueries(out, expected_manifest_sha256=report["source_manifest_sha256"],
                                  expected_database_sha256=report["database_sha256"]) as q:
                self.assertEqual(q.occurrence(0)["size"], 1)
                with self.assertRaises(sqlite3.OperationalError):
                    q.db.execute("UPDATE occurrences SET size=2 WHERE id=0")
            with self.assertRaises(ValueError):
                open_catalogue(out, expected_manifest_sha256="0"*64)
            with self.assertRaises(ValueError):
                open_catalogue(out, expected_database_sha256="0"*64)
            for suffix in ("-journal", "-wal", "-shm"):
                sidecar = out/("catalogue.sqlite3" + suffix)
                sidecar.touch()
                with self.assertRaises(ValueError):
                    open_catalogue(out)
                sidecar.unlink()
            database.chmod(0o600)
            with closing(sqlite3.connect(database)) as db, db:
                db.execute("UPDATE occurrences SET size=2 WHERE id=0")
            self.assertEqual(database.stat().st_size, report["database_bytes"])
            with self.assertRaisesRegex(ValueError, "fixity"):
                CatalogueQueries(out)

    def test_legacy_reopen_full_projection_and_schema_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root, out = base/"input", base/"catalogue"
            fixture(root)
            report = build_catalogue(root, out)
            database = out/"catalogue.sqlite3"
            marker = out/"complete.json"
            database.chmod(0o600)
            with closing(sqlite3.connect(database)) as db, db:
                db.execute("PRAGMA application_id=0")
                db.execute("PRAGMA user_version=0")
            report.pop("catalogue_version")
            report.pop("database_sha256")
            marker.write_text(json.dumps(report))
            verification = dict(legacy_manifest=root/"manifest.json",
                                expected_manifest_sha256=report["source_manifest_sha256"])
            original = file_digest(database)
            with self.assertRaises(ValueError):
                CatalogueQueries(out)
            with self.assertRaises(ValueError):
                CatalogueQueries(out, legacy_manifest=root/"manifest.json")
            with CatalogueQueries(out, **verification) as q:
                self.assertEqual(q.occurrence(0)["size"], 1)
            self.assertEqual(file_digest(database), original)
            self.assertEqual(json.loads(marker.read_text()), report)
            for sql in ("UPDATE occurrences SET size=2 WHERE id=0",
                        "UPDATE metadata SET raw='{}' WHERE key='resolution_counts'",
                        "UPDATE missing SET reason='changed' WHERE id=1"):
                damaged = base/("bad-" + str(len(list(base.iterdir()))))
                shutil.copytree(out, damaged)
                with closing(sqlite3.connect(damaged/"catalogue.sqlite3")) as db, db:
                    db.execute(sql)
                self.assertEqual((damaged/"catalogue.sqlite3").stat().st_size,
                                 report["database_bytes"])
                with self.assertRaises(ValueError):
                    CatalogueQueries(damaged, **verification)
            with closing(sqlite3.connect(database)) as db, db:
                db.execute("DROP INDEX exact_url")
            with self.assertRaisesRegex(ValueError, "schema"):
                CatalogueQueries(out, **verification)

    def test_reopen_rejects_marker_downgrade_and_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root, out = base/"input", base/"catalogue"
            fixture(root)
            report = build_catalogue(root, out)
            marker = out/"complete.json"
            marker.write_text(json.dumps(report)[:-1] + ',"result":"PASS"}')
            with self.assertRaises(ValueError):
                open_catalogue(out)
            report.pop("catalogue_version")
            report.pop("database_sha256")
            marker.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "header identity"):
                open_catalogue(out, legacy_manifest=root/"manifest.json",
                               expected_manifest_sha256=report["source_manifest_sha256"])

    def test_resumable_stage_process_exit_and_prefix_verification(self):
        import subprocess
        import sys
        from geocities_rebuild import catalogue

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base/"input"
            fixture(root, 7, 13)
            manifest, summary = root/"manifest.json", root/"summary.json"
            pins = dict(expected_manifest_sha256=file_digest(manifest),
                        expected_summary_sha256=file_digest(summary), batch_rows=3)
            # Kill a disposable worker immediately before or after its
            # second transaction commit. SQLite must recover the prefix.
            worker = """
import os, sys
from pathlib import Path
from geocities_rebuild import catalogue
root, out = map(Path, sys.argv[1:3])
when, mp, sp = sys.argv[3:]
original = catalogue.commit_stage_batch
calls = 0
def interrupt(db, state, processed, complete=False):
    global calls
    calls += 1
    if calls == 2 and when == 'before':
        # Checkpoint update and inserted rows are still uncommitted.
        db.execute('UPDATE ingestion_checkpoint SET raw=? WHERE id=1',
                   (catalogue.packed(dict(state, processed=processed)),))
        os._exit(71)
    result = original(db, state, processed, complete)
    if calls == 2 and when == 'after':
        os._exit(71)
    return result
catalogue.commit_stage_batch = interrupt
catalogue.resumable_stage(root, out, expected_manifest_sha256=mp,
                          expected_summary_sha256=sp, batch_rows=3)
"""
            clean = base/"clean"
            expected = resumable_stage(root, clean, **pins)
            for when, committed in (("before", 3), ("after", 6)):
                out = base/when
                p = subprocess.run([sys.executable, "-B", "-c", worker,
                                    str(root), str(out), when,
                                    pins["expected_manifest_sha256"],
                                    pins["expected_summary_sha256"]],
                                   timeout=30, check=False)
                self.assertEqual(p.returncode, 71)
                self.assertFalse((out/"complete.json").exists())
                with self.assertRaises(FileExistsError):
                    resumable_stage(root, out, **pins)
                result = resumable_stage(root, out, resume=True, **pins)
                self.assertEqual(result["previously_committed"], committed)
                self.assertEqual(result["counts"], expected["counts"])
                self.assertEqual(result["processed"], expected["processed"])
                with closing(sqlite3.connect(out/"stage.sqlite3")) as actual, closing(
                        sqlite3.connect(clean/"stage.sqlite3")) as reference:
                    for table, order in catalogue.TABLES.values():
                        sql = "SELECT * FROM " + table + " ORDER BY " + order
                        self.assertEqual(actual.execute(sql).fetchall(),
                                         reference.execute(sql).fetchall())
                    self.assertEqual(stage_checkpoint(actual), stage_checkpoint(reference))
                before = file_digest(out/"stage.sqlite3")
                again = resumable_stage(root, out, resume=True, **pins)
                self.assertEqual(again["previously_committed"], expected["processed"])
                self.assertEqual(file_digest(out/"stage.sqlite3"), before)
                with self.assertRaises(ValueError):
                    resumable_stage(root, out, resume=True,
                                    **dict(pins, expected_summary_sha256="0"*64))
                with self.assertRaises(ValueError):
                    CatalogueQueries(out)
            damaged = base/"damaged"
            shutil.copytree(clean, damaged)
            with closing(sqlite3.connect(damaged/"stage.sqlite3")) as db, db:
                db.execute("UPDATE occurrences SET size=2 WHERE id=0")
            with self.assertRaisesRegex(ValueError, "prefix mismatch"):
                resumable_stage(root, damaged, resume=True, **pins)
            self.assertFalse((damaged/"complete.json").exists())
            self.assertEqual(file_digest(manifest), pins["expected_manifest_sha256"])
            self.assertEqual(file_digest(summary), pins["expected_summary_sha256"])


    def test_stage_independent_verification_and_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root, stage, out = base/"input", base/"stage", base/"published"
            fixture(root, 7, 13)
            pins = dict(expected_manifest_sha256=file_digest(root/"manifest.json"),
                        expected_summary_sha256=file_digest(root/"summary.json"))
            resumable_stage(root, stage, batch_rows=3, **pins)
            before = file_digest(stage/"stage.sqlite3")
            verified = verify_completed_stage(root, stage, **pins)
            self.assertEqual(verified["stage_sha256"], before)
            self.assertEqual(file_digest(stage/"stage.sqlite3"), before)
            report = publish_stage(root, stage, out, **pins)
            self.assertEqual(report["source_stage_sha256"], before)
            self.assertEqual(file_digest(stage/"stage.sqlite3"), before)
            self.assertEqual(json.loads((out/"complete.json").read_text()), report)
            with CatalogueQueries(out, expected_manifest_sha256=pins["expected_manifest_sha256"],
                                  expected_database_sha256=report["database_sha256"]) as q:
                self.assertEqual(q.occurrence(0)["id"], 0)
                self.assertEqual(q.db.execute("SELECT COUNT(*) FROM missing").fetchone(), (13,))
                self.assertIsNone(q.db.execute("SELECT name FROM sqlite_schema WHERE "
                                               "name='ingestion_checkpoint'").fetchone())
            self.assertTrue(all(r["indexed_search"] for r in benchmark(out)["queries"].values()))
            with self.assertRaises(FileExistsError):
                publish_stage(root, stage, out, **pins)
            self.assertEqual(file_digest(out/"catalogue.sqlite3"), report["database_sha256"])
            for label, sql in (
                ("prefix", "UPDATE occurrences SET size=2 WHERE id=0"),
                ("incomplete", "UPDATE ingestion_checkpoint SET raw=json_set(raw,'$.complete',json('false'))"),
                ("counter", "UPDATE ingestion_checkpoint SET raw=json_set(raw,'$.processed',999)"),
                ("extra", "INSERT INTO metadata VALUES('extra','null')"),
            ):
                bad = base/label
                shutil.copytree(stage, bad)
                with closing(sqlite3.connect(bad/"stage.sqlite3")) as db, db:
                    db.execute(sql)
                bad_before = file_digest(bad/"stage.sqlite3")
                with self.assertRaises(ValueError):
                    verify_completed_stage(root, bad, **pins)
                with self.assertRaises(ValueError):
                    publish_stage(root, bad, base/(label+"-output"), **pins)
                self.assertFalse((base/(label+"-output")).exists())
                self.assertEqual(file_digest(bad/"stage.sqlite3"), bad_before)
            failed = base/"failed"
            with patch("geocities_rebuild.catalogue.os.link", side_effect=OSError("fixture failure")):
                with self.assertRaises(OSError):
                    publish_stage(root, stage, failed, **pins)
            self.assertTrue((failed/"catalogue.sqlite3").exists())
            self.assertFalse((failed/"complete.json").exists())
            with self.assertRaises(ValueError):
                CatalogueQueries(failed)
            with self.assertRaises(FileExistsError):
                publish_stage(root, stage, failed, **pins)
            self.assertEqual(file_digest(stage/"stage.sqlite3"), before)
            self.assertEqual(file_digest(root/"manifest.json"), pins["expected_manifest_sha256"])
            self.assertEqual(file_digest(root/"summary.json"), pins["expected_summary_sha256"])

    def test_publication_process_exit_boundaries(self):
        import subprocess
        import sys

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root, stage = base/"input", base/"stage"
            fixture(root, 7, 13)
            pins = dict(expected_manifest_sha256=file_digest(root/"manifest.json"),
                        expected_summary_sha256=file_digest(root/"summary.json"))
            resumable_stage(root, stage, batch_rows=3, **pins)
            before = file_digest(stage/"stage.sqlite3")
            worker = """
import os, sys
from pathlib import Path
from geocities_rebuild import catalogue
root, stage, out = map(Path, sys.argv[1:4])
boundary, mp, sp = sys.argv[4:]
original_copy = catalogue.shutil.copyfileobj
original_sync = catalogue.sync_directory
original_link = catalogue.os.link
def copy(src, dst, length=0):
    if boundary == 'partial-copy':
        dst.write(src.read(4096))
        dst.flush()
        os.fsync(dst.fileno())
        os._exit(72)
    original_copy(src, dst, length)
    if boundary == 'copied':
        dst.flush()
        os.fsync(dst.fileno())
        os._exit(72)
def link(src, dst):
    if boundary == 'prepared':
        os._exit(72)
    original_link(src, dst)
    if boundary == 'linked':
        os._exit(72)
def sync(path):
    original_sync(path)
    if boundary == 'synced' and path == out and (out/'complete.json').exists():
        os._exit(72)
catalogue.shutil.copyfileobj = copy
catalogue.os.link = link
catalogue.sync_directory = sync
catalogue.publish_stage(root, stage, out, expected_manifest_sha256=mp,
                        expected_summary_sha256=sp)
"""
            for boundary in ("partial-copy", "copied", "prepared", "linked", "synced"):
                with self.subTest(boundary=boundary):
                    out = base/boundary
                    result = subprocess.run([sys.executable, "-B", "-c", worker,
                        str(root), str(stage), str(out), boundary,
                        pins["expected_manifest_sha256"], pins["expected_summary_sha256"]],
                        timeout=30, check=False)
                    self.assertEqual(result.returncode, 72)
                    self.assertTrue((out/"catalogue.sqlite3").is_file())
                    visible = boundary in ("linked", "synced")
                    self.assertEqual((out/"complete.json").exists(), visible)
                    self.assertEqual((out/"prepared.json").exists(),
                                     boundary in ("prepared", "linked", "synced"))
                    if visible:
                        marker = json.loads((out/"complete.json").read_text())
                        self.assertEqual(marker["source_stage_sha256"], before)
                        with CatalogueQueries(out,
                                expected_manifest_sha256=pins["expected_manifest_sha256"],
                                expected_database_sha256=marker["database_sha256"]) as q:
                            self.assertEqual(q.db.execute("SELECT COUNT(*) FROM occurrences").fetchone(), (7,))
                            self.assertEqual(q.db.execute("SELECT COUNT(*) FROM missing").fetchone(), (13,))
                    else:
                        with self.assertRaises(ValueError):
                            CatalogueQueries(out)
                    old_output = file_digest(out/"catalogue.sqlite3")
                    with self.assertRaises(FileExistsError):
                        publish_stage(root, stage, out, **pins)
                    self.assertEqual(file_digest(out/"catalogue.sqlite3"), old_output)
                    self.assertEqual(file_digest(stage/"stage.sqlite3"), before)
            fresh = publish_stage(root, stage, base/"fresh", **pins)
            self.assertEqual(fresh["source_stage_sha256"], before)
            self.assertEqual(verify_completed_stage(root, stage, **pins)["stage_sha256"], before)
            self.assertEqual(file_digest(root/"manifest.json"), pins["expected_manifest_sha256"])
            self.assertEqual(file_digest(root/"summary.json"), pins["expected_summary_sha256"])
