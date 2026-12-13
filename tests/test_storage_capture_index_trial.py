import json
from pathlib import Path
import sqlite3
from contextlib import closing
import tempfile
import unittest

from storage_capture_index_trial import create, verified_open, compare_queries
from test_storage_capture_time_trial import fixture, row, evidence, URL, EARLY, MID, LATE


class PersistentCaptureTests(unittest.TestCase):
    def test_reopen_queries_and_index_plan(self):
        rows=fixture()
        queries=[]
        for url in (URL,URL+"image.gif",URL+"missing",URL.replace("synthetic","SYNTHETIC")):
            queries.append(("timeline",(url,)))
            for at in ("2000-01-01T00:00:00Z",EARLY,MID,LATE,"2010-01-01T00:00:00Z"):
                queries.append(("as_of",(url,at)))
            queries.append(("range",(url,EARLY,LATE)))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"index"
            stats=compare_queries(root,rows,queries)
            self.assertEqual(stats["requests"],28)
            with verified_open(root,rows) as reader:
                self.assertEqual(reader.as_of(URL,LATE).selected.ordinals,(7,8))
                plan=reader.con.execute("EXPLAIN QUERY PLAN SELECT start FROM captures "
                    "WHERE host=? AND target=? AND state='instant' AND start<=? "
                    "ORDER BY start DESC LIMIT 1",("synthetic.invalid","/Area/1234/",LATE)).fetchall()
                self.assertTrue(any("timeline" in str(line) for line in plan))
            print("GEOCITIES_CAPTURE_INDEX "+json.dumps(stats,sort_keys=True),flush=True)

    def test_cardinality_and_temporal_density(self):
        results={}
        with tempfile.TemporaryDirectory() as tmp:
            for cardinality in (1,12,192):
                rows=[row(i,bytes([i%8]),evidence("200%d-01-01T00:00:00Z"%(i%10)),
                           url=URL+str(i%cardinality)) for i in range(192)]
                queries=[]
                for i in range(0,cardinality,max(1,cardinality//48)):
                    url=URL+str(i)
                    queries.extend([("timeline",(url,)),("as_of",(url,MID)),
                                    ("range",(url,EARLY,LATE))])
                results[str(cardinality)]=compare_queries(Path(tmp)/str(cardinality),rows,queries)
        print("GEOCITIES_CAPTURE_DENSITY "+json.dumps(results,sort_keys=True),flush=True)

    def test_tampering_rejected_and_fresh_stage_retained(self):
        rows=fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"index"
            create(root,rows)
            with self.assertRaises(ValueError):
                create(root,rows)
            # Semantically valid SQLite mutation must fail the independent pin.
            with closing(sqlite3.connect(root/"captures.sqlite")) as con, con:
                con.execute("UPDATE captures SET start=? WHERE ordinal=1",(LATE,))
            with self.assertRaises(ValueError):
                with verified_open(root,rows):
                    self.fail("Altered temporal metadata accepted")
            fresh=Path(tmp)/"fresh"
            create(fresh,rows)
            with verified_open(fresh,rows) as reader:
                self.assertEqual(reader.as_of(URL,EARLY).selected.ordinals,(1,2))
            self.assertTrue(root.exists())
            (fresh/"manifest.sha256").write_text("0"*64)
            with self.assertRaises(ValueError):
                with verified_open(fresh,rows):
                    self.fail("Altered manifest accepted")
