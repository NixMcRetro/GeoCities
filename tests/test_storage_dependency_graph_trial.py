import unittest
from storage_comparison_trial import sha
from storage_manifest_trial import ManifestTrial, Provenance
from storage_resource_time_trial import Response
from storage_static_dependency_trial import scan
from storage_dependency_graph_trial import discover, MAX_DEPTH
from test_storage_capture_time_trial import row, evidence, EARLY, LATE, URL
from test_storage_manifest_trial import claim


def fixture():
    rows=[row(0,b'<link href="a.css"><frame src="frame.html"><img src="missing.gif"><a href="a.css">nav</a>',evidence(EARLY)),
          row(1,b'@import "b.css"; .x{background:url(pic.gif)}',evidence(EARLY),url=URL+"a.css"),
          row(2,b'@import "a.css";',evidence(EARLY),url=URL+"b.css"),
          row(3,b'<img src="pic.gif">',evidence(EARLY),url=URL+"frame.html"),
          row(4,b"gif1",evidence(EARLY),url=URL+"pic.gif"),
          row(5,b"gif2",evidence(LATE),url=URL+"pic.gif"),
          row(6,b'@import "b.css";',evidence(LATE),url=URL+"a.css")]
    return trial(rows)


def trial(rows):
    return ManifestTrial(rows,[Response(r.ordinal,200) for r in rows],
        [Provenance(r.ordinal,"synthetic:c","synthetic:a","a"*64,r.ordinal,
                    "member:"+str(r.ordinal),(claim("A"),)) for r in rows])


def key(t,pin,i,n,kind):
    r=scan(t,pin,i,kind).edges[n].reference
    return i,r.start,r.end


class DependencyGraphTests(unittest.TestCase):
    def test_cycles_shared_assets_and_candidates(self):
        t=fixture(); pin=sha(t.manifest())
        kinds={0:"html",1:"css",2:"css",3:"html"}
        bindings={key(t,pin,0,0,"html"):1,key(t,pin,0,1,"html"):3,
                  key(t,pin,1,0,"css"):2,key(t,pin,1,1,"css"):4,
                  key(t,pin,2,0,"css"):1,key(t,pin,3,0,"html"):4}
        g=discover(t,pin,0,kinds,bindings)
        self.assertEqual(g,discover(t,pin,0,kinds,bindings))
        self.assertEqual([r.ordinal for r in g.reports],[0,1,2,3])
        self.assertEqual(g.edges[0].candidates,(1,6))
        self.assertEqual([e.state for e in g.edges].count("cycle"),1)
        images=[e for e in g.edges if e.edge.literal_url==URL+"pic.gif"]
        self.assertEqual([e.candidates for e in images],[(4,5),(4,5)])
        self.assertEqual([e.bound_ordinal for e in images],[4,4])
        self.assertTrue(any(e.state=="no-indexed-candidate" for e in g.edges))
        self.assertTrue(any(e.state=="not-embedded" for e in g.edges))
        self.assertFalse(g.complete)

    def test_no_implicit_selection_or_wrong_source(self):
        t=fixture(); pin=sha(t.manifest())
        g=discover(t,pin,0,{0:"html",1:"css"}, {})
        self.assertEqual(len(g.reports),1)
        self.assertEqual(g.edges[0].state,"unbound-candidates")
        self.assertIsNone(g.edges[0].bound_ordinal)
        for b in ({key(t,pin,0,0,"html"):4},
                  {key(t,pin,0,3,"html"):1},
                  {key(t,pin,1,0,"css"):2}):
            with self.assertRaises(ValueError):
                discover(t,pin,0,{0:"html",1:"css"},b)
        with self.assertRaises(ValueError):
            discover(t,"0"*64,0,{0:"html"},{})

    def test_depth_bound(self):
        rows=[row(i,('<frame src="p%d">'%(i+1)).encode(),evidence(EARLY),
                  url=URL+"p"+str(i)) for i in range(MAX_DEPTH+1)]
        t=trial(rows); pin=sha(t.manifest())
        kinds={i:"html" for i in range(MAX_DEPTH+1)}
        bindings={key(t,pin,i,0,"html"):i+1 for i in range(MAX_DEPTH)}
        with self.assertRaisesRegex(ValueError,"depth"):
            discover(t,pin,0,kinds,bindings)
