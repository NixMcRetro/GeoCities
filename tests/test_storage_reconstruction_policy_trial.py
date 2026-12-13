import json
import unittest
from dataclasses import replace
from storage_comparison_trial import sha
from storage_manifest_trial import ManifestTrial,Provenance
from storage_resource_time_trial import Response
from storage_candidate_registry_trial import Registry, Collection, Coverage, Mapping
from storage_historical_coherence_trial import BrowsingTarget
from storage_reconstruction_policy_trial import decide,PayloadProof,Recovery,Restoration
from storage_reconstruction_manifest_trial import build,verify,Request
from storage_static_dependency_trial import scan
from test_storage_candidate_registry_trial import GIF,ERROR
from test_storage_capture_time_trial import row,evidence,EARLY,LATE,URL
from test_storage_historical_coherence_trial import AFTER,WINDOW
from test_storage_manifest_trial import claim

TARGET=URL+"Picture.GIF"
MIRROR="http://mirror.invalid/picture.gif"
PAGE=b'<img src="Picture.GIF"><img src="Missing.gif"><a href="next.html">next</a>'
COLS=(Collection("synthetic:original","original","synthetic:role:1"),
      Collection("synthetic:mirror","external-mirror","synthetic:role:2"))

def fixture(mode="window"):
    rows=[row(0,PAGE,evidence(EARLY)),
          row(1,GIF,evidence(AFTER if mode=="window" else LATE),url=TARGET),
          row(2,GIF,evidence(EARLY),url=MIRROR)]
    if mode=="exact":
        rows[1]=row(1,GIF,evidence(EARLY),url=TARGET)
    if mode=="bad":
        rows[1]=row(1,ERROR,evidence(EARLY),url=TARGET)
    if mode=="conflict":
        rows.append(row(3,ERROR,evidence(EARLY),url=TARGET))
        rows[1]=row(1,GIF,evidence(EARLY),url=TARGET)
    sources=[Provenance(r.ordinal,"synthetic:mirror" if r.ordinal==2 else "synthetic:original",
        "synthetic:a","a"*64,r.ordinal,"member:"+str(r.ordinal),(claim("A"),)) for r in rows]
    t=ManifestTrial(rows,[Response(r.ordinal,200) for r in rows],sources)
    p=sha(t.manifest())
    return Registry(t,p,COLS,(Coverage("synthetic:original",TARGET,"indexed-scope","synthetic:coverage:1"),),
                    (Mapping(2,TARGET,"synthetic:mapping:1"),))

def proof(r,i):
    return PayloadProof(i,r.trial.index.rows[i].digest,"synthetic:payload-oracle:"+str(i))

def recovery(r):
    return Recovery(2,0,TARGET,r.trial.index.rows[2].digest,"synthetic:recovery:1")

def decision(r,policy,**kwargs):
    return decide(r,sha(r.manifest()),BrowsingTarget(EARLY),0,TARGET,"image",policy,**kwargs)

class ReconstructionPolicyTests(unittest.TestCase):
    def test_matched_three_policies(self):
        r=fixture()
        proofs=(proof(r,1),proof(r,2))
        strict=decision(r,"strict",proofs=proofs)
        historical=decision(r,"historical",proofs=proofs,window=WINDOW,tolerance=10)
        restored=decision(r,"restored",proofs=proofs,restoration=Restoration(2,"synthetic:restoration:1"))
        self.assertEqual(strict["selected"],())
        self.assertEqual((historical["state"],historical["selected"]),("evidence-backed-window",(1,)))
        self.assertEqual((restored["state"],restored["selected"]),("explicit-restoration",(2,)))
        self.assertTrue(historical["candidates"][0]["after_request"])
        self.assertEqual([len(x["candidates"]) for x in (strict,historical,restored)],[2,2,2])
        self.assertIn("substitution",restored["disclosure"])
        self.assertEqual(decision(r,"restored",proofs=proofs)["selected"],())

    def test_recovery_requires_independent_evidence_and_time(self):
        r=fixture("late")
        kw=dict(proofs=(proof(r,1),proof(r,2)),window=WINDOW,tolerance=10)
        self.assertEqual(decision(r,"historical",**kw)["selected"],())
        d=decision(r,"historical",recoveries=(recovery(r),),**kw)
        self.assertEqual((d["state"],d["selected"]),("evidence-backed-recovery",(2,)))
        with self.assertRaises(ValueError):
            decision(r,"historical",recoveries=(replace(recovery(r),target_url=URL+"wrong"),),**kw)
        self.assertEqual(decision(r,"strict",proofs=kw["proofs"])["selected"],())

    def test_original_precedence_conflict_and_unverified(self):
        r=fixture("exact")
        p=(proof(r,1),proof(r,2))
        self.assertEqual(decision(r,"strict",proofs=p)["selected"],(1,))
        self.assertEqual(decision(r,"strict")["selected"],())
        with self.assertRaises(ValueError):
            decision(r,"restored",proofs=p,restoration=Restoration(2,"synthetic:restoration:1"))
        for mode in ("bad","conflict"):
            r=fixture(mode)
            d=decision(r,"historical",proofs=(proof(r,1),proof(r,2)),
                       recoveries=(recovery(r),),window=WINDOW,tolerance=10)
            self.assertEqual(d["selected"],())
        r=fixture("late")
        d=decision(r,"restored",proofs=(proof(r,2),),restoration=Restoration(2,"synthetic:restoration:1"),
                   quarantine={2:"synthetic:quarantine:1"})
        self.assertEqual(d["state"],"unusable-restoration")
        self.assertEqual(d["selected"],())

    def test_proof_binding_and_policy_validation(self):
        r=fixture()
        for p in (replace(proof(r,1),sha256="0"*64),replace(proof(r,1),ordinal=0)):
            with self.assertRaises(ValueError):
                decision(r,"strict",proofs=(p,))
        with self.assertRaises(ValueError):
            decision(r,"historical",window=WINDOW,tolerance=0)
        with self.assertRaises(ValueError):
            decision(r,"strict",restoration=Restoration(2,"synthetic:restoration:1"))

class ReconstructionManifestTests(unittest.TestCase):
    def args(self,r,policy="strict"):
        p=sha(r.manifest())
        report=scan(r.trial,r.parent_pin,0,"html")
        ref=report.edges[0].reference
        req=Request(ref.start,ref.end,"image",proofs=(proof(r,1),proof(r,2)))
        return (r,p,BrowsingTarget(EARLY),0,policy,(req,))

    def test_manifest_pins_all_edges_and_rejection(self):
        r=fixture("exact"); args=self.args(r)
        data=build(*args); pin=sha(data)
        self.assertTrue(verify(data,pin,*args))
        obj=json.loads(data)
        self.assertEqual(obj["edges"][0]["decision"]["selected"],[1])
        self.assertEqual(obj["edges"][1]["state"],"unassessed-resource")
        self.assertEqual(obj["edges"][2]["state"],"not-embedded")
        self.assertEqual(obj["page"]["payload_sha256"],sha(PAGE))
        self.assertEqual(len(obj["edges"][0]["decision"]["candidates"]),2)
        obj["edges"][0]["decision"]["selected"]=[2]
        tampered=json.dumps(obj,sort_keys=True,separators=(",",":")).encode()
        with self.assertRaises(ValueError):
            verify(tampered,sha(tampered),*args)

    def test_revision_and_changed_evidence_do_not_rewrite_old_plan(self):
        r=fixture("exact"); args=self.args(r)
        data=build(*args); pin=sha(data)
        new_req=replace(args[-1][0],quarantine=((1,"synthetic:quarantine:1"),))
        new_args=args[:-1]+((new_req,),)
        new=build(*new_args,previous_pin=pin)
        self.assertNotEqual(sha(new),pin)
        self.assertEqual(json.loads(new)["previous_manifest_sha256"],pin)
        self.assertEqual(json.loads(new)["edges"][0]["decision"]["selected"],[])
        self.assertTrue(verify(data,pin,*args))
        with self.assertRaises(ValueError):
            verify(data,pin,*new_args)
        with self.assertRaises(ValueError):
            build(*args[:-1],(replace(args[-1][0],start=9999),))
