import json
from contextlib import closing
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from storage_comparison_trial import BACKENDS, canonical, sha, usage
from storage_resource_time_trial import Response
from storage_manifest_trial import CohortClaim, Provenance, ManifestTrial, stage, verify_stage
from test_storage_capture_time_trial import row, evidence, URL, EARLY, LATE


def claim(crawl, issuer="synthetic:issuer"):
    return CohortClaim(issuer, crawl, "crawl-log:1", "raw crawl evidence")


def fixture():
    rows = [row(0,b"page",evidence(EARLY)),
            row(1,b"same",evidence(EARLY),url=URL+"asset"),
            row(2,b"same",evidence(EARLY),url=URL+"asset"),
            row(3,b"same",evidence(EARLY),url=URL+"asset"),
            row(4,b"closure",evidence(LATE),url=URL+"asset"),
            row(5,b"same",evidence(EARLY),url=URL+"asset"),
            row(6,b"same",evidence(EARLY),url=URL+"asset")]
    cohorts = [(claim("A"),), (claim("A"),), (claim("B"),), (),
               (claim("A"),), (claim("A"),claim("B")),
               (claim("A","synthetic:other"),)]
    sources = [Provenance(i,"synthetic:collection","synthetic:archive",
                          "a"*64,i,"member:"+str(i),c) for i,c in enumerate(cohorts)]
    responses = [Response(i,200) for i in range(len(rows))]
    return rows,responses,sources


class TemporalManifestTests(unittest.TestCase):
    def test_explicit_cohort_not_timestamp_or_payload(self):
        rows,responses,sources=fixture()
        trial=ManifestTrial(rows,responses,sources)
        self.assertEqual(trial.cohort_candidates(0,URL+"asset"),(1,))
        self.assertEqual(trial.cohort_candidates(3,URL+"asset"),())
        self.assertEqual(trial.cohort_candidates(5,URL+"asset"),())
        self.assertEqual(sources[5].cohort(),("disputed",None))
        self.assertEqual(replace(sources[1],cohorts=(claim("A"),claim(None))).cohort(),
                         ("disputed",None))
        self.assertEqual(trial.index.as_of(URL+"asset",LATE).selected.ordinals,(4,))

    def test_independent_record_oracle(self):
        r=row(0,b"x",evidence(EARLY))
        p=Provenance(0,"synthetic:c","synthetic:a","a"*64,12,"member:12",(claim("A"),))
        t=ManifestTrial([r],[Response(0,302,URL)],[p])
        expected={"schema":"synthetic-temporal-provenance-v1","records":[{
            "ordinal":0,"url":URL,"raw_name_hex":"696e6465782e68746d6c",
            "member_mtime_ns":946684800000000000,"size":1,
            "sha256":"2d711642b726b04401627ca9fbac32f5c8530fb1903cc4db02258717921a4881",
            "time_evidence":[{"meaning":"capture","raw":EARLY,"source":"synthetic:timeline-v1",
                              "locator":"record:1","precision":"second"}],
            "time_state":"instant","time_bounds":["2001-06-01T12:00:00+00:00",None],
            "response":{"ordinal":0,"status":302,"location":URL},
            "provenance":{"ordinal":0,"collection":"synthetic:c","archive":"synthetic:a",
                "source_sha256":"a"*64,"member_ordinal":12,"locator":"member:12",
                "cohorts":[{"issuer":"synthetic:issuer","crawl_id":"A","locator":"crawl-log:1",
                            "raw":"raw crawl evidence"}]},
            "cohort_state":"claimed","cohort_key":["synthetic:issuer","A"]}]}
        data=json.dumps(expected,sort_keys=True,separators=(",",":")).encode("ascii")
        self.assertEqual(t.manifest(),data)
        self.assertTrue(t.verify(data,sha(data)))

    def test_manifest_corruption_missing_and_cross_occurrence_swap(self):
        rows,responses,sources=fixture()
        t=ManifestTrial(rows,responses,sources)
        data=t.manifest()
        pin=sha(data)
        self.assertEqual(ManifestTrial(rows[::-1],responses[::-1],sources[::-1]).manifest(),data)
        mutations=[(rows,[replace(responses[0],status=404),*responses[1:]],sources),
            ([replace(rows[0],evidence=(evidence(LATE),)),*rows[1:]],responses,sources),
            (rows,responses,[replace(sources[0],locator="changed"),*sources[1:]]),
            (rows,responses,[sources[0],replace(sources[1],ordinal=2),
                              replace(sources[2],ordinal=1),*sources[3:]]),
            (rows[:-1],responses[:-1],sources[:-1])]
        for args in mutations:
            with self.subTest(args=args):
                changed=ManifestTrial(*args)
                with self.assertRaises(ValueError):
                    changed.verify(changed.manifest(),pin)
                with self.assertRaises(ValueError):
                    changed.verify(data,pin)
        for bad in (data+b" ",data[:-1]):
            with self.assertRaises(ValueError):
                t.verify(bad,pin)

    def test_invalid_provenance(self):
        rows,responses,sources=fixture()
        for bad in (sources[:-1], [sources[0],*sources[:-1]],
                    [replace(sources[0],member_ordinal=1),*sources[1:]],
                    [replace(sources[0],source_sha256="bad"),*sources[1:]]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                ManifestTrial(rows,responses,bad)

    def test_combined_stage_all_backends_and_corrupt_index(self):
        t=ManifestTrial(*fixture())
        pin=sha(t.manifest())
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                with self.subTest(backend=backend):
                    root=Path(tmp)/backend
                    stage(root,backend,t,pin)
                    self.assertTrue(verify_stage(root,backend,t,pin))
                    print("TEMPORAL_STAGE",backend,usage(root),flush=True)
                    with self.assertRaises(ValueError):
                        stage(root,backend,t,pin)
                    with closing(sqlite3.connect(root/"temporal"/"captures.sqlite")) as con:
                        con.execute("DELETE FROM captures WHERE ordinal=1")
                        con.commit()
                    with self.assertRaises(ValueError):
                        verify_stage(root,backend,t,pin)
                    fresh=root.with_name(backend+"-fresh")
                    stage(fresh,backend,t,pin)
                    self.assertTrue(verify_stage(fresh,backend,t,pin))
                    with self.assertRaises(ValueError):
                        verify_stage(root,backend,t,pin)
