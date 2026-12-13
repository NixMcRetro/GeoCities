import tempfile
import unittest
from pathlib import Path
from dataclasses import replace
from storage_comparison_trial import sha
from storage_historical_coherence_trial import BrowsingTarget
from storage_recursive_reconstruction_trial import build
from storage_reconstruction_revision_trial import RevisionStore
from test_storage_recursive_reconstruction_trial import fixture,req
from test_storage_candidate_registry_trial import GIF
from test_storage_capture_time_trial import EARLY


class ReconstructionRevisionTests(unittest.TestCase):
    def args(self):
        r=fixture([("",b'<html><img src="pic.gif"></html>'),("pic.gif",GIF)])
        return (r,sha(r.manifest()),BrowsingTarget(EARLY),0,"strict",(req(r,0,0,"image",(1,)),))

    def test_revision_retention_and_explicit_reopen(self):
        args=self.args()
        old=build(*args); p=sha(old)
        newer_args=args[:-1]+((replace(args[-1][0],request=replace(args[-1][0].request,
                    quarantine=((1,"synthetic:quarantine:1"),))),),)
        new=build(*newer_args,previous_pin=p); q=sha(new)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"synthetic"
            s=RevisionStore(root,create=True)
            self.assertEqual(s.publish(0,old,p,*args),p)
            self.assertEqual(s.publish(1,new,q,*newer_args,previous_pin=p),q)
            reopened=RevisionStore(root)
            self.assertEqual(reopened.chain(q),((q,new),(p,old)))
            self.assertEqual(reopened.read(p),old)
            with self.assertRaises(FileExistsError):
                s.publish(2,old,p,*args)
            self.assertTrue((s.stages/"stage-02.json").exists())
            self.assertEqual(reopened.chain(q),((q,new),(p,old)))

    def test_interruption_wrong_pin_and_missing_predecessor(self):
        args=self.args(); data=build(*args); p=sha(data)
        with tempfile.TemporaryDirectory() as tmp:
            s=RevisionStore(Path(tmp)/"synthetic",create=True)
            with self.assertRaises(ValueError):
                s.publish(0,data,"0"*64,*args)
            with self.assertRaises(RuntimeError):
                s.publish(0,data,p,*args,interrupt=True)
            self.assertTrue((s.stages/"stage-00.json").exists())
            with self.assertRaises(ValueError):
                s.read(p)
            successor=build(*args,previous_pin=p)
            with self.assertRaises(ValueError):
                s.publish(1,successor,sha(successor),*args,previous_pin=p)
            s.publish(1,data,p,*args)
            s.publish(2,successor,sha(successor),*args,previous_pin=p)
            self.assertEqual(len(s.chain(sha(successor))),2)

    def test_corrupt_revision_not_overwritten(self):
        args=self.args(); data=build(*args); p=sha(data)
        with tempfile.TemporaryDirectory() as tmp:
            s=RevisionStore(Path(tmp)/"synthetic",create=True)
            s.publish(0,data,p,*args)
            dest=s.visible/(p+".json")
            dest.write_bytes(b"damaged synthetic revision")
            with self.assertRaises(ValueError):
                s.read(p)
            with self.assertRaises(FileExistsError):
                s.publish(1,data,p,*args)
            self.assertEqual(dest.read_bytes(),b"damaged synthetic revision")
            self.assertEqual((s.stages/"stage-01.json").read_bytes(),data)
