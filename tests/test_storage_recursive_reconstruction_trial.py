import json
import unittest
from storage_comparison_trial import sha
from storage_manifest_trial import ManifestTrial,Provenance
from storage_resource_time_trial import Response
from storage_candidate_registry_trial import Registry,Collection
from storage_historical_coherence_trial import BrowsingTarget
from storage_reconstruction_policy_trial import PayloadProof
from storage_reconstruction_manifest_trial import Request
from storage_recursive_reconstruction_trial import build,verify,BoundRequest,MAX_DEPTH
from storage_static_dependency_trial import scan
from test_storage_candidate_registry_trial import GIF
from test_storage_capture_time_trial import row,evidence,EARLY,URL
from test_storage_manifest_trial import claim


def fixture(documents):
    rows=[row(i,data,evidence(EARLY),url=URL+name) for i,(name,data) in enumerate(documents)]
    t=ManifestTrial(rows,[Response(r.ordinal,200) for r in rows],
        [Provenance(r.ordinal,"synthetic:original","synthetic:a","a"*64,r.ordinal,
            "member:"+str(r.ordinal),(claim("A"),)) for r in rows])
    return Registry(t,sha(t.manifest()),(Collection("synthetic:original","original","synthetic:role:1"),))


def req(r,i,n,kind,selected,doc="html"):
    ref=scan(r.trial,r.parent_pin,i,doc).edges[n].reference
    proofs=tuple(PayloadProof(j,r.trial.index.rows[j].digest,"synthetic:payload-oracle:"+str(j)) for j in selected)
    return BoundRequest(i,Request(ref.start,ref.end,kind,proofs=proofs))


class RecursiveReconstructionTests(unittest.TestCase):
    def test_nested_frames_stylesheets_cycles_and_shared_assets(self):
        r=fixture([("",b'<html><link href="a.css"><frame src="f.html"><img src="missing.gif"></html>'),
                   ("a.css",b'@import "b.css"; .a{background:url(pic.gif)}'),
                   ("b.css",b'@import "a.css";'),
                   ("f.html",b'<html><img src="pic.gif"></html>'),
                   ("pic.gif",GIF)])
        requests=(req(r,0,0,"css",(1,)),req(r,0,1,"html",(3,)),
                  req(r,1,0,"css",(2,),"css"),req(r,1,1,"image",(4,),"css"),
                  req(r,2,0,"css",(1,),"css"),req(r,3,0,"image",(4,)))
        args=(r,sha(r.manifest()),BrowsingTarget(EARLY),0,"strict",requests)
        data=build(*args)
        self.assertTrue(verify(data,sha(data),*args))
        self.assertEqual(data,build(*args[:-1],requests[::-1]))
        obj=json.loads(data)
        self.assertEqual([x["ordinal"] for x in obj["reports"]],[0,1,2,3])
        self.assertEqual(sum(c["state"]=="cycle" for e in obj["edges"] for c in e["children"]),1)
        self.assertEqual(sum(c["ordinal"]==4 for e in obj["edges"] for c in e["children"]),2)
        self.assertTrue(any(e["state"]=="unassessed-resource" for e in obj["edges"]))
        self.assertTrue(all(e["decision"]["page_ordinal"]==0 for e in obj["edges"] if e["decision"]))

    def test_no_implicit_child_and_unused_request(self):
        r=fixture([("",b'<html><frame src="f.html"></html>'),("f.html",b'<html><img src="x"></html>')])
        args=(r,sha(r.manifest()),BrowsingTarget(EARLY),0,"strict")
        data=build(*args,())
        self.assertEqual(len(json.loads(data)["reports"]),1)
        with self.assertRaises(ValueError):
            build(*args,(req(r,1,0,"image",()),))
        with self.assertRaises(ValueError):
            build(*args,(req(r,0,0,"image",(1,)),))
        data=build(*args,(req(r,0,0,"html",()),))
        self.assertEqual(len(json.loads(data)["reports"]),1)

    def test_depth_bound(self):
        r=fixture([("p"+str(i),('<html><frame src="p%d"></html>'%(i+1)).encode())
                   for i in range(MAX_DEPTH+1)])
        requests=tuple(req(r,i,0,"html",(i+1,)) for i in range(MAX_DEPTH))
        with self.assertRaisesRegex(ValueError,"depth"):
            build(r,sha(r.manifest()),BrowsingTarget(EARLY),0,"strict",requests)
