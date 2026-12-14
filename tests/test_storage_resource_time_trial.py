import unittest
from storage_resource_time_trial import ResourceTrial, Response
from test_storage_capture_time_trial import row, evidence, URL, EARLY, LATE

OLDER = "2001-05-31T12:00:00Z"


def trial():
    rows = [
        row(0,b"page",evidence(EARLY)),
        row(1,b"image",evidence(EARLY),url=URL+"image.gif"),
        row(2,b"old",evidence(OLDER),url=URL+"old.gif"),
        row(3,b"new",evidence(LATE),url=URL+"new.gif"),
        row(4,b"unknown",url=URL+"unknown.gif"),
        row(5,b"one",evidence(EARLY),url=URL+"conflict.gif"),
        row(6,b"two",evidence(EARLY),url=URL+"conflict.gif"),
        row(7,b"redirect",evidence(EARLY),url=URL+"go"),
        row(8,b"redirect",evidence(EARLY),url=URL+"loop"),
        row(9,b"redirect",evidence(EARLY),url=URL+"external"),
        row(10,b"redirect",evidence(EARLY),url=URL+"relative"),
        row(11,b"same",evidence(EARLY),url=URL+"status"),
        row(12,b"same",evidence(EARLY),url=URL+"status"),
        row(13,b"old redirect",evidence(OLDER),url=URL+"old-go"),
        row(14,b"redirect",evidence(EARLY),url=URL+"missing-location"),
        row(15,b"response",evidence(EARLY),url=URL+"unknown-status"),
        row(16,b"image",evidence(EARLY),url=URL+"image.gif"),
        row(17,b"redirect",evidence(EARLY),url=URL+"future-go"),
        row(18,b"redirect",evidence(EARLY),url=URL+"chain"),
    ]
    specials = {7:(302,URL+"image.gif"),8:(302,URL+"loop"),
        9:(301,"https://example.com/"),10:(302,"../relative"),
        11:(200,None),12:(404,None),13:(302,URL+"image.gif"),
        14:(302,None),15:(None,None),17:(302,URL+"new.gif"),
        18:(302,URL+"go")}
    return ResourceTrial(rows,[Response(r.ordinal,*specials.get(r.ordinal,(200,None))) for r in rows])


class ResourceTimeTests(unittest.TestCase):
    def test_strict_assets_and_conflicts(self):
        t=trial()
        at=t.page_anchor(0)
        self.assertEqual(at,EARLY)
        d=t.select(URL+"image.gif",at)
        self.assertEqual((d.state,d.ordinals,d.age_seconds),("exact",(1,16),0))
        for name,state in [("old.gif","earlier-outside-window"),("new.gif","future-only"),
            ("unknown.gif","uncertain"),("missing.gif","missing"),
            ("conflict.gif","ambiguous"),("status","ambiguous"),("unknown-status","unknown-status")]:
            with self.subTest(name=name):
                self.assertEqual(t.select(URL+name,at).state,state)
        self.assertEqual(t.select(URL+"new.gif",at).future,(3,))
        self.assertEqual(t.select(URL+"unknown.gif",at).uncertain,(4,))
        with self.assertRaises(ValueError):
            t.page_anchor(4)

    def test_explicit_earlier_window(self):
        t=trial()
        d=t.select(URL+"old.gif",EARLY,max_age_seconds=86400)
        self.assertEqual((d.state,d.selected_at,d.age_seconds),("earlier",OLDER,86400))
        self.assertEqual(t.select(URL+"old.gif",EARLY,max_age_seconds=86399).state,
                         "earlier-outside-window")
        self.assertEqual(t.select(URL+"new.gif",EARLY,max_age_seconds=86400).state,"future-only")
        for bad in (-1,True,367*86400):
            with self.assertRaises(ValueError):
                t.select(URL+"old.gif",EARLY,max_age_seconds=bad)

    def test_redirects_are_inert_and_bounded(self):
        t=trial()
        state, decisions=t.trace(URL+"go",EARLY)
        self.assertEqual(state,"exact")
        self.assertEqual([d.state for _,d in decisions],["redirect","exact"])
        for name,expected in [("loop","loop"),("external","unsupported-location"),
                ("relative","unsupported-location"),("missing-location","missing-location"),
                ("future-go","future-only")]:
            self.assertEqual(t.trace(URL+name,EARLY)[0],expected)
        self.assertEqual(t.trace(URL+"chain",EARLY,max_hops=1)[0],"hop-limit")
        self.assertEqual(t.trace(URL+"chain",EARLY,max_hops=2)[0],"exact")

    def test_redirect_time_never_moves_forward(self):
        t=trial()
        state, decisions=t.trace(URL+"old-go",EARLY,max_age_seconds=86400)
        self.assertEqual(state,"future-only")
        self.assertEqual(decisions[0][1].selected_at,OLDER)
        self.assertEqual(decisions[1][1].anchor,OLDER)
        self.assertEqual(decisions[1][1].future,(1,16))

    def test_invalid_response_evidence(self):
        rows=[row(0,b"x",evidence(EARLY))]
        for responses in ([],[Response(1,200)],[Response(0,True)],
                          [Response(0,302,"x\n")],[Response(0,999)]):
            with self.subTest(responses=responses), self.assertRaises(ValueError):
                ResourceTrial(rows,responses)
