from dataclasses import replace
import unittest
from storage_comparison_trial import sha
from storage_manifest_trial import ManifestTrial, Provenance
from storage_resource_time_trial import Response
from storage_historical_coherence_trial import BrowsingTarget, CrawlWindow, asset
from test_storage_capture_time_trial import row, evidence, URL, EARLY, LATE
from test_storage_manifest_trial import claim

BEFORE="2001-06-01T11:59:50Z"
AFTER="2001-06-01T12:00:10Z"
OLD="2001-05-01T00:00:00Z"
ASSET=URL+"image.gif"
WINDOW=CrawlWindow("synthetic:issuer","A",BEFORE,AFTER,"synthetic:window:1")

def fixture():
    rows=[row(0,b"homepage",evidence(EARLY)),
          row(1,b"closure notice",evidence(LATE)),
          row(2,b"second page",evidence(OLD),url=URL+"second"),
          row(3,b"target at request",evidence(EARLY),url=URL+"third"),
          row(4,b"old target",evidence(OLD),url=URL+"third"),
          row(5,b"gif",evidence(AFTER),url=ASSET),
          row(6,b"new gif",evidence(LATE),url=ASSET),
          row(7,b"gif",evidence(EARLY),url=ASSET),
          row(8,b"gif",evidence(EARLY),url=ASSET),
          row(9,b"gif",evidence(EARLY),url=ASSET),
          row(10,b"undated",url=ASSET)]
    claims=[(claim("A"),),(claim("closure"),),(claim("old"),),
            (claim("A"),),(claim("old"),),(claim("A"),),(claim("closure"),),
            (claim("A","synthetic:other"),),(),(claim("A"),claim("B")),(claim("A"),)]
    sources=[Provenance(i,"synthetic:c","synthetic:a","a"*64,i,"member:"+str(i),c)
             for i,c in enumerate(claims)]
    return rows,[Response(i,200) for i in range(len(rows))],sources

class HistoricalCoherenceTests(unittest.TestCase):
    def test_sticky_2001_home_2009_closure_and_no_drift(self):
        t=ManifestTrial(*fixture())
        s=BrowsingTarget(EARLY)
        self.assertEqual(s.navigate(t,URL).selected.ordinals,(0,))
        self.assertEqual(s.navigate(t,URL+"second").selected.ordinals,(2,))
        self.assertEqual(s.navigate(t,URL+"third").selected.ordinals,(3,))
        self.assertEqual(s.requested,EARLY)
        self.assertEqual(s.change_date(LATE).navigate(t,URL).selected.ordinals,(1,))
        self.assertEqual(s.navigate(t,URL).selected.ordinals,(0,))
        self.assertIsNone(s.change_date("2000-01-01T00:00:00Z").navigate(t,URL).selected)
        with self.assertRaises(ValueError):
            asset(t,s,1,ASSET,indexed=True,payload_states={},policy="strict")

    def test_strict_baseline_and_explicit_window(self):
        t=ManifestTrial(*fixture())
        s=BrowsingTarget(EARLY)
        strict=asset(t,s,0,ASSET,indexed=True,payload_states={5:"valid"},policy="strict")
        self.assertEqual(t.cohort_candidates(0,ASSET),())
        self.assertEqual(strict.selected,())
        d=asset(t,s,0,ASSET,indexed=True,payload_states={5:"valid"},
                policy="historical",window=WINDOW,tolerance=10)
        self.assertEqual((d.state,d.selected),("evidence-backed-window",(5,)))
        self.assertEqual(d.page_capture,EARLY)
        self.assertEqual(d.requested,EARLY)
        byid={c.ordinal:c for c in d.candidates}
        self.assertTrue(byid[5].after_page and byid[5].after_request)
        self.assertEqual(byid[5].captured,AFTER)
        self.assertEqual([byid[i].relationship for i in (5,6,7,8,9)],
                         ["same-cohort","cross-cohort","cross-cohort","unknown","disputed"])
        self.assertIn("time-unknown",byid[10].reasons)
        self.assertIn("temporal-incompatibility",byid[6].reasons)

    def test_wrong_or_missing_window_and_tolerance(self):
        t=ManifestTrial(*fixture())
        for w in (None,replace(WINDOW,issuer="synthetic:other"),
                  replace(WINDOW,start="2000-01-01T00:00:00Z"),
                  replace(WINDOW,evidence_locator="not-evidence")):
            with self.subTest(w=w),self.assertRaises(ValueError):
                asset(t,BrowsingTarget(EARLY),0,ASSET,indexed=True,payload_states={},
                      policy="historical",window=w,tolerance=10)
        d=asset(t,BrowsingTarget(EARLY),0,ASSET,indexed=True,payload_states={5:"valid"},
                policy="historical",window=WINDOW,tolerance=9)
        self.assertEqual(d.selected,())

    def test_coverage_and_reference_failures(self):
        t=ManifestTrial(*fixture())
        for url,indexed,state in [(URL+"missing",False,"not-yet-indexed"),
                                  (URL+"missing",True,"no-known-capture"),
                                  ("http://example.org/image",True,"external-dependency"),
                                  ("../unresolved",True,"url-resolution-failure")]:
            d=asset(t,BrowsingTarget(EARLY),0,url,indexed=indexed,payload_states={},policy="strict")
            self.assertEqual(d.state,state)

    def test_http_and_payload_failures_not_success(self):
        rows,responses,sources=fixture()
        rows[5]=replace(rows[5],evidence=(evidence(EARLY),))
        for status,assessment,reason in [(404,"valid","captured-http-error"),
                 (200,"suspected-soft-404","suspected-soft-404"),
                 (200,"invalid-payload","invalid-payload"),
                 (200,"unsupported-format","unsupported-format"),
                 (200,"quarantined","quarantined"),(200,"replay-failure","replay-failure"),
                 (None,"valid","unknown-http-status"),(200,"unverified","unverified")]:
            t=ManifestTrial(rows,[replace(r,status=status) if r.ordinal==5 else r
                                  for r in responses],sources)
            d=asset(t,BrowsingTarget(EARLY),0,ASSET,indexed=True,payload_states={5:assessment},
                    policy="strict")
            self.assertEqual(d.state,"unusable-capture")
            self.assertFalse(d.selected)
            self.assertIn(reason,next(c for c in d.candidates if c.ordinal==5).reasons)

    def test_exact_regression_and_conflicting_capture(self):
        rows,responses,sources=fixture()
        rows[5]=replace(rows[5],evidence=(evidence(EARLY),))
        t=ManifestTrial(rows,responses,sources)
        d=asset(t,BrowsingTarget(EARLY),0,ASSET,indexed=True,payload_states={5:"valid"},
                policy="strict")
        self.assertEqual(d.selected,t.cohort_candidates(0,ASSET))
        self.assertEqual(d.state,"exact")
        rows[7]=replace(rows[7],payload=b"different",digest=sha(b"different"))
        sources[7]=replace(sources[7],cohorts=(claim("A"),))
        t=ManifestTrial(rows,responses,sources)
        d=asset(t,BrowsingTarget(EARLY),0,ASSET,indexed=True,
                payload_states={5:"valid",7:"valid"},policy="strict")
        self.assertEqual(d.state,"conflicting-occurrences")
        self.assertFalse(d.selected)
