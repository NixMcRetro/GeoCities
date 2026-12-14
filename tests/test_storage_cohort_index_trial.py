import tempfile
import sqlite3
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from storage_comparison_trial import sha
from storage_manifest_trial import ManifestTrial
from storage_cohort_index_trial import create, verified_open
from test_storage_manifest_trial import fixture, claim
from test_storage_capture_time_trial import URL, EARLY, LATE, evidence, row
from storage_resource_time_trial import Response


class PersistentCohortTests(unittest.TestCase):
    def test_cohort_candidates_exclusions_and_response_conflicts(self):
        rows,responses,sources=fixture()
        # Add matching same-cohort occurrence with conflicting HTTP status.
        rows.append(row(7,b"same",evidence(EARLY),url=URL+"asset"))
        sources.append(replace(sources[1],ordinal=7,member_ordinal=7,locator="member:7"))
        responses.append(Response(7,404))
        rows.append(row(8,b"unknown",url=URL+"asset"))
        sources.append(replace(sources[1],ordinal=8,member_ordinal=8,locator="member:8"))
        responses.append(Response(8,None))
        t=ManifestTrial(rows,responses,sources)
        pin=sha(t.manifest())
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"index"
            create(p,t,pin)
            with verified_open(p,t,pin) as reader:
                d=reader.cohort(0,URL+"asset")
                self.assertEqual(d.state,"ambiguous")
                self.assertEqual(d.ordinals,(1,7))
                self.assertEqual(d.ordinals,t.cohort_candidates(0,URL+"asset"))
                self.assertEqual(d.other_exact,(2,3,5,6))
                self.assertEqual(d.future,(4,))
                self.assertEqual(d.uncertain,(8,))
                self.assertIsNone(d.response)
                self.assertEqual(reader.cohort(3,URL+"asset").state,"anchor-unknown")
                self.assertEqual(reader.cohort(5,URL+"asset").state,"anchor-disputed")
                self.assertEqual(reader.cohort(4,URL+"asset").ordinals,(4,))
                self.assertEqual(reader.cohort(4,URL+"asset").earlier,(1,2,3,5,6,7))
                self.assertEqual(reader.response(7),(404,None))
                self.assertEqual(reader.response(8),(None,None))
                self.assertEqual(reader.timeline(URL+"asset"),t.index.timeline(URL+"asset"))
                self.assertEqual(reader.as_of(URL+"asset",EARLY),t.index.as_of(URL+"asset",EARLY))
                with self.assertRaises(ValueError):
                    reader.cohort(8,URL+"asset")
                plan=reader.con.execute("EXPLAIN QUERY PLAN SELECT ordinal FROM captures "
                    "WHERE host=? AND target=? AND state=? AND start=? AND cohort_state=? "
                    "AND issuer=? AND crawl_id=? ORDER BY ordinal",
                    ("synthetic.invalid","/Area/1234/asset","instant",EARLY,"claimed","synthetic:issuer","A")).fetchall()
                self.assertTrue(any("cohort" in str(x) for x in plan))

    def test_wrong_pin_and_tampered_persistent_response(self):
        t=ManifestTrial(*fixture())
        pin=sha(t.manifest())
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"index"
            create(root,t,pin)
            with verified_open(root,t,pin) as reader:
                d=reader.cohort(0,URL+"asset")
                self.assertEqual((d.state,d.ordinals,d.response),("exact",(1,),(200,None)))
            with self.assertRaises(ValueError):
                with verified_open(root,t,"0"*64):
                    self.fail("Wrong pin accepted")
            with closing(sqlite3.connect(root/"captures.sqlite")) as con:
                con.execute("UPDATE captures SET status=404 WHERE ordinal=1")
                con.commit()
            with self.assertRaises(ValueError):
                with verified_open(root,t,pin):
                    self.fail("Changed response accepted")
            fresh=root.with_name("fresh")
            create(fresh,t,pin)
            with verified_open(fresh,t,pin) as reader:
                self.assertEqual(reader.response(1),(200,None))
            self.assertTrue(root.exists())
