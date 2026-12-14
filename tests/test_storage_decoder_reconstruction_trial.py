"""End-to-end fixed synthetic decoder publication to recursive revision."""
import json
from dataclasses import replace
import tempfile
import unittest
from pathlib import Path

from storage_comparison_trial import BACKENDS,canonical,sha
from storage_decoder_publication_trial import prepare,commit,candidate
from storage_decoder_reconstruction_trial import reopen,fixture_claims,MODE,AT,ROOT
from storage_historical_coherence_trial import BrowsingTarget,CrawlWindow
from storage_reconstruction_policy_trial import PayloadProof,Restoration
from storage_recursive_reconstruction_trial import build,verify
from storage_reconstruction_revision_trial import RevisionStore
from test_storage_recursive_reconstruction_trial import req
import test_sevenzip_decoder_trial as decoder


class DecoderReconstructionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        decoder.DecoderTrial.setUpClass()

    def launch(self):
        worker=decoder.DecoderTrial()
        outcome=worker.launch_worker(MODE,timeout=15)
        worker.accept_result(MODE,*outcome)
        return worker.prepared_pins,outcome,worker.job_budget

    def test_decoded_html_css_gif_to_persistent_revision_all_backends(self):
        pins,outcome,budget=self.launch()
        claims=fixture_claims(pins); claim_pin=sha(claims)
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                with self.subTest(backend=backend):
                    root=Path(tmp)/backend; root.mkdir()
                    prepare(root,backend,"attempt-a",MODE,pins,outcome,budget)
                    publication_pin=sha(canonical(candidate(root,backend,"attempt-a",MODE,pins)))
                    self.assertTrue(commit(root,backend,"attempt-a",MODE,pins))
                    r=reopen(root,backend,pins,publication_pin=publication_pin,
                             claims=claims,claims_pin=claim_pin)
                    self.assertTrue(all(row.chronology()[0]=="instant" for row in r.trial.index.rows.values()))
                    self.assertTrue(all(row.member_mtime_ns//1000000000==decoder.TIMES[i]
                                        for i,row in r.trial.index.rows.items()))
                    self.assertTrue(all(publication_pin in s.locator and claim_pin in s.locator
                                        for s in r.trial.sources.values()))
                    args=(r,sha(r.manifest()),BrowsingTarget(AT),0,"strict",
                          (req(r,0,0,"css",(1,)),req(r,1,0,"image",(2,),"css")))
                    data=build(*args); pin=sha(data)
                    self.assertTrue(verify(data,pin,*args))
                    obj=json.loads(data)
                    self.assertEqual([x["ordinal"] for x in obj["reports"]],[0,1])
                    self.assertEqual([e["decision"]["selected"] for e in obj["edges"]],[[1],[2]])
                    store=RevisionStore(root/"plans",create=True)
                    self.assertEqual(store.publish(0,data,pin,*args),pin)
                    self.assertEqual(RevisionStore(root/"plans").read(pin),data)
                    r2=reopen(root,backend,pins,publication_pin=publication_pin,
                              claims=claims,claims_pin=claim_pin)
                    self.assertEqual(r2.manifest(),r.manifest())

    def test_missing_repin_and_cross_job_claims_rejected(self):
        pins,outcome,budget=self.launch()
        other_pins,other_outcome,other_budget=self.launch()
        self.assertEqual(pins,other_pins)
        claims=fixture_claims(pins); cp=sha(claims)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name,job,ledger in (("attempt-a",outcome,budget),("attempt-b",other_outcome,other_budget)):
                prepare(root,"packed",name,MODE,pins,job,ledger)
            ap=sha(canonical(candidate(root,"packed","attempt-a",MODE,pins)))
            bp=sha(canonical(candidate(root,"packed","attempt-b",MODE,pins)))
            self.assertIsNone(__import__("storage_decoder_publication_trial").inspect(root,"packed",MODE,pins))
            with self.assertRaises(ValueError):
                reopen(root,"packed",pins,publication_pin=ap,claims=claims,claims_pin=cp)
            self.assertTrue(commit(root,"packed","attempt-a",MODE,pins))
            self.assertNotEqual(ap,bp)
            with self.assertRaises(ValueError):
                reopen(root,"packed",pins,publication_pin=bp,claims=claims,claims_pin=cp)
            for field,value in (("capture","2009-10-26T10:00:00Z"),("status",None),
                                ("url","http://synthetic.invalid/other"),("ordinal",1)):
                obj=json.loads(claims); obj["records"][0][field]=value
                changed=canonical(obj)
                with self.assertRaises(ValueError):
                    reopen(root,"packed",pins,publication_pin=ap,claims=changed,claims_pin=sha(changed))
            with self.assertRaises(ValueError):
                reopen(root,"packed",pins,publication_pin=ap,claims=b"",claims_pin=sha(b""))
            r=reopen(root,"packed",pins,publication_pin=ap,claims=claims,claims_pin=cp)
            self.assertEqual(len(r.trial.index.rows),3)

    def test_incomplete_and_disputed_claims_preserve_decoded_members_and_revisions(self):
        pins,outcome,budget=self.launch()
        window=CrawlWindow("synthetic:fixture-crawl","fixed-crawl",
            "2001-06-01T11:59:00Z","2001-06-01T12:01:00Z","synthetic:window:fixture")
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                with self.subTest(backend=backend):
                    root=Path(tmp)/backend; root.mkdir()
                    prepare(root,backend,"attempt-a",MODE,pins,outcome,budget)
                    pub=sha(canonical(candidate(root,backend,"attempt-a",MODE,pins)))
                    self.assertTrue(commit(root,backend,"attempt-a",MODE,pins))
                    def registry(profile):
                        claims=fixture_claims(pins,profile)
                        return reopen(root,backend,pins,publication_pin=pub,
                            claims=claims,claims_pin=sha(claims),profile=profile)
                    complete=registry("complete")
                    full_pin=sha(complete.manifest())
                    gif_url=ROOT+decoder.RECON_NAMES[2]
                    def requests(r,has_mapping,restore=False):
                        css=req(r,0,0,"css",())
                        css=replace(css,request=replace(css.request,proofs=(
                            PayloadProof(1,sha(decoder.RECON_PAYLOADS[1]),
                                         "synthetic:payload-oracle:fixed-css"),)))
                        image=req(r,1,0,"image",(),"css")
                        proof=(PayloadProof(2,sha(decoder.RECON_PAYLOADS[2]),
                                            "synthetic:payload-oracle:fixed-gif"),) if has_mapping else ()
                        restoration=Restoration(2,"synthetic:restoration:fixed-gif") if restore else None
                        return (css,replace(image,request=replace(image.request,
                            proofs=proof,restoration=restoration)))
                    store=RevisionStore(root/"plans",create=True)
                    previous=None
                    for slot,(profile,chronology,cohort,status,strict_state) in enumerate((
                            ("missing","unknown","unknown",None,"not-yet-indexed"),
                            ("unknown-capture","unknown","unknown",None,"temporal-incompatibility"),
                            ("unknown-response","instant","claimed",None,"unusable-capture"),
                            ("conflict","disputed","disputed",200,"temporal-incompatibility"),
                            ("complete","instant","claimed",200,"exact"))):
                        with self.subTest(profile=profile):
                            r=registry(profile); pin=sha(r.manifest())
                            self.assertEqual(set(r.trial.index.rows),{0,1,2})
                            for i,row in r.trial.index.rows.items():
                                old=complete.trial.index.rows[i]
                                self.assertEqual((row.payload,row.digest,row.raw_name_hex,row.member_mtime_ns),
                                    (old.payload,old.digest,old.raw_name_hex,old.member_mtime_ns))
                                src=r.trial.sources[i]; orig=complete.trial.sources[i]
                                self.assertEqual((src.collection,src.archive,src.source_sha256,src.member_ordinal),
                                    (orig.collection,orig.archive,orig.source_sha256,orig.member_ordinal))
                                self.assertIn(pub,src.locator)
                                self.assertIn(sha(fixture_claims(pins,profile)),src.locator)
                            self.assertEqual(r.trial.index.rows[2].chronology()[0],chronology)
                            self.assertEqual(r.trial.sources[2].cohort()[0],cohort)
                            self.assertEqual(r.trial.resource.responses[2].status,status)
                            self.assertEqual(r.trial.index.rows[2].url==gif_url,profile!="missing")
                            self.assertEqual(len(r.discover(pin,gif_url,"image")["candidates"]),
                                0 if profile=="missing" else 1)
                            args=(r,pin,BrowsingTarget(AT),0,"strict",requests(r,profile!="missing"))
                            data=build(*args,previous_pin=previous); dp=sha(data)
                            decision=json.loads(data)["edges"][-1]["decision"]
                            self.assertEqual(decision["state"],strict_state)
                            self.assertEqual(decision["selected"],[2] if profile=="complete" else [])
                            self.assertEqual(store.publish(slot,data,dp,*args,previous_pin=previous),dp)
                            self.assertEqual(store.read(dp),data)
                            previous=dp
                            historical=build(r,pin,BrowsingTarget(AT),0,"historical",
                                requests(r,profile!="missing"),window=window,tolerance=60)
                            self.assertEqual(json.loads(historical)["edges"][-1]["decision"]["selected"],
                                [2] if profile=="complete" else [])
                            if profile in ("conflict","unknown-response","unknown-capture"):
                                restored=build(r,pin,BrowsingTarget(AT),0,"restored",requests(r,True,True))
                                rd=json.loads(restored)["edges"][-1]["decision"]
                                self.assertEqual(rd["state"],"explicit-restoration" if profile=="conflict"
                                    else "unusable-restoration")
                                self.assertEqual(rd["selected"],[2] if profile=="conflict" else [])
                    history=store.chain(previous)
                    self.assertEqual(len(history),5)
                    self.assertEqual(json.loads(history[0][1])["registry_sha256"],full_pin)
                    self.assertEqual(json.loads(history[-1][1])["edges"][-1]["decision"]["selected"],[])
                    # The independently selected expected profile cannot be
                    # switched by providing valid bytes and a new candidate pin.
                    for profile in ("missing","unknown-capture","unknown-response","conflict"):
                        claims=fixture_claims(pins,profile)
                        with self.assertRaises(ValueError):
                            reopen(root,backend,pins,publication_pin=pub,
                                   claims=claims,claims_pin=sha(claims))
                    self.assertEqual(registry("complete").manifest(),complete.manifest())
