"""Synthetic-only SQLite catalogue prototype tests."""
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from geocities_rebuild.catalogue import build_catalogue, benchmark, Stream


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
            with sqlite3.connect((out/"catalogue.sqlite3").as_uri()+"?mode=ro",uri=True) as db:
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
