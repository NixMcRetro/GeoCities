"""End-to-end fixed synthetic decoder publication to recursive revision."""
import json
import tempfile
import unittest
from pathlib import Path

from storage_comparison_trial import BACKENDS,canonical,sha
from storage_decoder_publication_trial import prepare,commit,candidate
from storage_decoder_reconstruction_trial import reopen,fixture_claims,MODE,AT
from storage_historical_coherence_trial import BrowsingTarget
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
