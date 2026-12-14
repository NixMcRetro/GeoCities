import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from geocities_rebuild.multi_publisher import reconcile_publishers
from geocities_rebuild.reviewed_manifest import convert_reviewed, report_pin
from geocities_rebuild.source_inventory import raw_key
from geocities_rebuild.verification_ledger import run_ledger
from test_publisher_metadata import torrent


class ReviewTests(unittest.TestCase):
    def test_review_and_quarantine(self):
        tor,_ = torrent([{b"path":[b"a.zip"],b"length":3},
                         {b"path":[b"b.zip"],b"length":4},
                         {b"path":[b"c.zip"],b"length":2}])
        pin = hashlib.sha256(tor).hexdigest()
        def pub(xml, mapping):
            return (xml,hashlib.sha256(xml).hexdigest(),mapping)
        a = pub(b'<files><file name="a"><size>3</size><md5>'+b'a'*32+
                b'</md5></file><file name="b"><size>4</size></file><file name="unmatched"/></files>',
                [(b"a",b"a.zip"),(b"b",b"b.zip")])
        b = pub(b'<files><file name="b"><size>5</size></file></files>',[(b"b",b"b.zip")])
        opts = dict(torrent_sha256=pin,publishers=[a,b])
        report = reconcile_publishers(tor,**opts)
        vol = {"path_b64":raw_key(b"a.zip"),"ordinal":0,"publisher_sha256":a[1]}
        review = {"version":1,"report_sha256":report_pin(report),"reviewer":"fixture-review",
                  "collection_id":"fixture","archives":[{"id":"a","format":"zip",
                  "expected_count":1,"volumes":[vol]}]}
        result = convert_reviewed(tor,review=review,**opts)
        self.assertEqual(result["reconciliation"],report)
        self.assertEqual(set(result["unpromoted_paths"]),{raw_key(b"b.zip"),raw_key(b"c.zip")})
        self.assertEqual(result["manifest_sha256"],hashlib.sha256(result["manifest"]).hexdigest())
        self.assertFalse(result["completeness_verified"])
        for name in (b"b.zip",b"c.zip"):
            vol["path_b64"]=raw_key(name)
            with self.assertRaises(ValueError):
                convert_reviewed(tor,review=review,**opts)
        vol["path_b64"]=raw_key(b"a.zip")
        review["report_sha256"]="0"*64
        with self.assertRaises(ValueError):
            convert_reviewed(tor,review=review,**opts)

    def test_known_multipart_omission_rejected(self):
        tor,_ = torrent([{b"path":[b"A",b"x.7z.001"],b"length":3},
                         {b"path":[b"A",b"x.7z.002"],b"length":4}])
        xml = (b'<files><file name="a"><size>3</size><md5>'+b'a'*32+
               b'</md5></file><file name="b"><size>4</size><md5>'+b'b'*32+b'</md5></file></files>')
        pin = hashlib.sha256(xml).hexdigest()
        opts = dict(torrent_sha256=hashlib.sha256(tor).hexdigest(),
                    publishers=[(xml,pin,[(b"a",b"A/x.7z.001"),(b"b",b"A/x.7z.002")])])
        report = reconcile_publishers(tor,**opts)
        group = {"id":"x","format":"7z-volume","expected_count":1,
                 "volumes":[{"path_b64":raw_key(b"A/x.7z.001"),"ordinal":1,"publisher_sha256":pin}]}
        review = {"version":1,"report_sha256":report_pin(report),"reviewer":"fixture-review",
                  "collection_id":"fixture","archives":[group]}
        with self.assertRaises(ValueError):
            convert_reviewed(tor,review=review,**opts)
        group["expected_count"]=2
        group["volumes"].append({"path_b64":raw_key(b"A/x.7z.002"),"ordinal":2,"publisher_sha256":pin})
        r=convert_reviewed(tor,review=review,**opts)
        self.assertEqual(r["unpromoted_paths"],[])
        self.assertEqual(hashlib.sha256(r["audit_bytes"]).hexdigest(),r["audit_sha256"])
        self.assertEqual(json.loads(r["audit_bytes"])["manifest_sha256"],r["manifest_sha256"])


class LedgerTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.src,self.work=Path(t.name)/"source",Path(t.name)/"ledger"
        self.src.mkdir()
        self.work.mkdir(mode=0o700)
        archives=[]
        for i,payload in enumerate((b"abc",b"defg",b"h")):
            name=f"{i}.zip"
            (self.src/name).write_bytes(payload)
            archives.append({"id":f"a{i}","format":"zip","evidence_id":"e","expected_count":1,
                             "volumes":[{"path_b64":raw_key(name.encode()),"ordinal":0,"size":len(payload),
                             "sha256":hashlib.sha256(payload).hexdigest(),"md5":None,"evidence_id":"e"}]})
        self.data=json.dumps({"version":1,"dataset_role":"original","collection_id":"fixture",
                              "evidence":[{"id":"e","kind":"synthetic","sha256":"a"*64}],
                              "archives":archives}).encode()
        self.pin=hashlib.sha256(self.data).hexdigest()

    def run_batch(self,**opts):
        return run_ledger(self.data,self.src,self.work,**(
            {"manifest_sha256":self.pin,"snapshot_id":"fixture"}|opts))

    def test_status_retry_identity(self):
        (self.src/"1.zip").unlink()
        r=self.run_batch(per_volume_bytes=3)
        self.assertEqual((r["counts"]["fresh"],r["counts"]["deferred"]),(2,1))
        r=self.run_batch(indices=[1])
        self.assertEqual(r["counts"]["missing"],1)
        (self.src/"1.zip").write_bytes(b"xxxx")
        r=self.run_batch(indices=[1,0],reuse=True)
        self.assertEqual((r["counts"]["failed"],r["counts"]["cached"]),(1,1))
        (self.src/"0.zip").write_bytes(b"xxx")
        r=self.run_batch(indices=[0],reuse=True)
        self.assertEqual((r["counts"]["failed"],r["counts"]["cached"]),(2,0))
        self.assertFalse(r["all_claims_verified"])
        self.assertEqual(r["committed_batches"],4)

    def test_binding_and_malformed(self):
        self.run_batch(max_volumes=1)
        with self.assertRaises(ValueError):
            self.run_batch(snapshot_id="different")
        with self.assertRaises(ValueError):
            run_ledger(self.data+b" ",self.src,self.work,
                       manifest_sha256=hashlib.sha256(self.data+b" ").hexdigest(),snapshot_id="fixture")
        (self.work/"ledger.json").write_bytes(b'{"bad":true}')
        with self.assertRaises(ValueError):
            self.run_batch()

    def test_storage_and_budget(self):
        with self.assertRaises(ValueError):
            self.run_batch(state_bytes=1024)
        self.assertFalse((self.work/"ledger.json").exists())
        r=self.run_batch(max_bytes=4)
        self.assertEqual(r["reserved_read_bytes"],4)
        self.assertEqual(r["counts"]["deferred"],2)
        self.assertLessEqual(2*r["logical_state_bytes"],r["state_budget_bytes"])

    def test_interruption(self):
        script = """
import os,sys
from unittest.mock import patch
from geocities_rebuild.verification_ledger import run_ledger
original=os.replace
def stop(*a,**kw):
    if sys.argv[5]=="after":
        original(*a,**kw)
    os._exit(79)
with patch("geocities_rebuild.verification_ledger.os.replace",side_effect=stop):
    run_ledger(bytes.fromhex(sys.argv[1]),sys.argv[2],sys.argv[3],
               manifest_sha256=sys.argv[4],snapshot_id="fixture",max_volumes=1)
"""
        for when in ("before","after"):
            state=self.work/when
            state.mkdir(mode=0o700)
            p=subprocess.run([sys.executable,"-c",script,self.data.hex(),str(self.src),
                              str(state),self.pin,when],timeout=15)
            self.assertEqual(p.returncode,79)
            r=run_ledger(self.data,self.src,state,manifest_sha256=self.pin,snapshot_id="fixture",
                         max_volumes=1)
            self.assertEqual(r["counts"]["fresh"],1 if when=="before" else 2)
            self.assertFalse((state/".ledger-pending").exists())

    def test_root_replacement(self):
        self.run_batch(max_volumes=1)
        self.src.rename(self.src.with_name("old"))
        self.src.mkdir()
        with self.assertRaises(ValueError):
            self.run_batch()
