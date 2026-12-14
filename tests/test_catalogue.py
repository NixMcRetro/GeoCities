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
                                        open_catalogue, file_digest)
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
