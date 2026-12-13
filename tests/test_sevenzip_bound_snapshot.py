"""Manifest binding and snapshot lifecycle tests; verity mocked explicitly."""
import hashlib
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from test_sevenzip_preflight import claims
from sevenzip_verity_trial import Pin,name_for
from sevenzip_bound_snapshot import BoundWindow


class BoundSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.fd=os.open(self.tmp.name,os.O_RDONLY|os.O_DIRECTORY)
        self.addCleanup(os.close,self.fd)
        self.parts=[b"first",b"second"]
        self.pins=[]
        for slot,data in enumerate(self.parts,1):
            path=os.path.join(self.tmp.name,name_for(slot))
            with open(path,"xb") as f:
                f.write(data)
            s=os.stat(path)
            self.pins.append(Pin(slot,s.st_dev,s.st_ino,s.st_size,
                         hashlib.sha256(data).digest(),bytes([slot])*32))
        self.manifest=claims(self.parts)
        def measure(fd):
            inode=os.fstat(fd).st_ino
            return next((p.verity for p in self.pins if p.inode==inode),b"x"*32)
        self.patcher=patch("sevenzip_verity_trial.measure",side_effect=measure)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def open(self,manifest=None,pins=None,**opts):
        if manifest is None:
            manifest=self.manifest
        if pins is None:
            pins=self.pins
        w=BoundWindow(self.fd,manifest,pins,**(
            dict(manifest_sha256=hashlib.sha256(manifest).hexdigest(),archive_id="a")|opts))
        self.addCleanup(w.close)
        return w

    def test_exact_manifest_and_detached_record(self):
        w=self.open()
        identity=w.snapshot_sha256
        record=w.record()
        self.assertEqual(record["manifest_sha256"],hashlib.sha256(self.manifest).hexdigest())
        self.assertEqual(record["volumes"][0]["source_ordinal"],1)
        self.assertEqual(record["volumes"][0]["path_b64"],
                         json.loads(self.manifest)["archives"][0]["volumes"][0]["path_b64"])
        record["volumes"][0]["size"]=999
        self.assertEqual(w.record()["volumes"][0]["size"],5)
        self.assertEqual(w.read(1,0,5),b"first")
        self.assertEqual(w.read(2,1,3),b"eco")
        result=w.finish()
        self.assertEqual(result["snapshot_sha256"],identity)
        self.assertEqual((result["reopens"],result["logical_bytes"],result["identity_checks"]),(2,8,4))
        self.assertEqual(result["fixity_bytes"],2*sum(map(len,self.parts)))
        with self.assertRaises(ValueError):
            w.read(1,0,1)

    def test_reject_wrong_manifest_volume_and_evidence(self):
        with self.assertRaises(ValueError):
            self.open(manifest_sha256="0"*64)
        with self.assertRaises(ValueError):
            self.open(pins=self.pins[::-1])
        with self.assertRaises(ValueError):
            self.open(archive_id="other")
        for kind in ("publisher-metadata","local-observation"):
            obj=json.loads(self.manifest)
            obj["evidence"][0]["kind"]=kind
            with self.assertRaisesRegex(ValueError,"Synthetic evidence"):
                self.open(json.dumps(obj).encode())
        obj=json.loads(self.manifest)
        obj["archives"][0]["volumes"][0]["sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"volume pin"):
            self.open(json.dumps(obj).encode())

    def test_role_preserved_and_manifest_identity_distinct(self):
        w=self.open()
        historical=self.open(claims(self.parts,role="historical-comparison"))
        self.assertNotEqual(w.snapshot_sha256,historical.snapshot_sha256)
        self.assertEqual(historical.record()["dataset_role"],"historical-comparison")
        reordered=json.loads(self.manifest)
        reordered["archives"][0]["volumes"].reverse()
        other=self.open(json.dumps(reordered).encode())
        self.assertNotEqual(w.snapshot_sha256,other.snapshot_sha256)
        self.assertEqual(w.record()["volumes"],other.record()["volumes"])

    def test_final_whole_set_replacement_fails(self):
        w=self.open()
        self.assertEqual(w.read(1,0,5),b"first")
        path=os.path.join(self.tmp.name,name_for(2))
        os.rename(path,path+".old")
        with open(path,"xb") as f:
            f.write(self.parts[1])
        with self.assertRaisesRegex(ValueError,"identity mismatch"):
            w.finish()
        self.assertTrue(w.failed)
        with self.assertRaises(ValueError):
            w.read(1,0,1)

    def test_owned_dirfd_and_single_source_ordinal(self):
        single=claims([self.parts[0]],multipart=False)
        duplicate=os.dup(self.fd)
        try:
            w=BoundWindow(duplicate,single,self.pins[:1],
                manifest_sha256=hashlib.sha256(single).hexdigest(),archive_id="a")
        finally:
            os.close(duplicate)
        with w:
            self.assertEqual(w.record()["volumes"][0]["source_ordinal"],0)
            self.assertEqual(w.read(1,0,5),b"first")
            w.finish()
        with self.assertRaises(ValueError):
            w.read(1,0,1)

    def test_same_inode_same_size_mutation_rejected_at_both_checks(self):
        # Mocked measure deliberately cannot detect changed bytes: independent
        # streamed SHA-256 still rejects. This is not a live verity bypass.
        path=os.path.join(self.tmp.name,name_for(2))
        before=os.stat(path)
        with open(path,"r+b") as f:
            f.write(b"SECOND")
        after=os.stat(path)
        self.assertEqual((before.st_dev,before.st_ino,before.st_size),
                         (after.st_dev,after.st_ino,after.st_size))
        with self.assertRaisesRegex(ValueError,"streamed fixity"):
            self.open()
        with open(path,"r+b") as f:
            f.write(self.parts[1])
        w=self.open()
        self.assertEqual(w.read(1,0,5),b"first")
        with open(path,"r+b") as f:
            f.write(b"SECOND")
        with self.assertRaisesRegex(ValueError,"streamed fixity"):
            w.finish()
        self.assertTrue(w.failed)
        self.assertEqual(w.fixity_bytes,2*sum(map(len,self.parts)))
        with self.assertRaises(ValueError):
            w.finish()

    def test_failed_open_and_finish_do_not_leak_descriptors(self):
        # Linux-only target; count live descriptors with the directory scanner
        # closed before comparison. Failed construction must close its own FD.
        def count():
            return len(os.listdir("/proc/self/fd"))
        path=os.path.join(self.tmp.name,name_for(2))
        with open(path,"r+b") as f:
            f.write(b"SECOND")
        baseline=count()
        for _ in range(8):
            with self.assertRaisesRegex(ValueError,"streamed fixity"):
                self.open()
            self.assertEqual(count(),baseline)
        with open(path,"r+b") as f:
            f.write(self.parts[1])
        w=self.open()
        self.assertEqual(count(),baseline+1)
        with open(path,"r+b") as f:
            f.write(b"SECOND")
        with self.assertRaisesRegex(ValueError,"streamed fixity"):
            w.finish()
        self.assertEqual(count(),baseline+1)
        w.close()
        w.close()
        self.assertEqual(count(),baseline)

    def test_reopened_hardlink_and_symlink_reject(self):
        path=os.path.join(self.tmp.name,name_for(2))
        for kind in ("hardlink","symlink"):
            with self.subTest(kind=kind):
                w=self.open()
                old=path+".retained-"+kind
                if kind=="hardlink":
                    os.link(path,old)
                else:
                    os.rename(path,old)
                    os.symlink(old,path)
                with self.assertRaises((OSError,ValueError)):
                    w.finish()
                self.assertTrue(w.failed)
                w.close()
                if kind=="hardlink":
                    os.unlink(old)
                else:
                    os.unlink(path)
                    os.rename(old,path)
