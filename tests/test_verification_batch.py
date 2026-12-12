import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from geocities_rebuild.source_inventory import raw_key
from geocities_rebuild.verification_batch import verify_batch
from geocities_rebuild.verification_checkpoint import verify_checkpointed
from geocities_rebuild.multi_publisher import reconcile_publishers
from test_publisher_metadata import torrent


class BatchTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.src, self.work = Path(t.name)/"source", Path(t.name)/"state"
        self.src.mkdir()
        self.work.mkdir(mode=0o700)
        archives = []
        for n, payload in enumerate((b"abc", b"defg", b"h")):
            path = f"{n}.zip"
            (self.src/path).write_bytes(payload)
            archives.append({"id":f"a{n}","format":"zip","evidence_id":"e","expected_count":1,
                             "volumes":[{"path_b64":raw_key(path.encode()),"ordinal":0,
                             "size":len(payload),"sha256":hashlib.sha256(payload).hexdigest(),
                             "md5":None,"evidence_id":"e"}]})
        self.data = json.dumps({"version":1,"dataset_role":"original","collection_id":"fixture",
                                "evidence":[{"id":"e","kind":"synthetic","sha256":"a"*64}],
                                "archives":archives}).encode()
        self.pin = hashlib.sha256(self.data).hexdigest()

    def batch(self, **opts):
        return verify_batch(self.data,self.src,self.work,
                            **({"manifest_sha256":self.pin,"snapshot_id":"fixture"}|opts))

    def test_budget_and_cursor(self):
        a = self.batch(max_bytes=4)
        self.assertEqual((a["next_index"],a["reserved_read_bytes"],a["stop"]),(1,4,"byte_budget"))
        b = self.batch(start=a["next_index"],max_volumes=1)
        self.assertEqual((b["next_index"],b["stop"]),(2,"volume_limit"))
        c = self.batch(start=b["next_index"])
        self.assertEqual(c["stop"],"end_of_claims")
        self.assertFalse(c["all_claims_verified"])

    def test_defer_and_no_silent_success(self):
        r = self.batch(per_volume_bytes=2)
        self.assertEqual([x["status"] for x in r["results"]],
                         ["deferred_volume_limit","deferred_volume_limit","sha256_match"])
        self.assertEqual(r["reserved_read_bytes"],2)

    def test_invalid_options(self):
        for opts in [{"manifest_sha256":"0"*64},{"start":4},{"max_volumes":0},
                     {"max_bytes":0},{"per_volume_bytes":-1}]:
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                self.batch(**opts)

    def test_reuse_is_charged_and_labelled(self):
        self.batch()
        r = self.batch(reuse=True,max_bytes=4)
        self.assertEqual(r["results"][0]["checkpoint"],"reused")
        self.assertEqual(r["reserved_read_bytes"],4)

    def test_process_exit_during_publication(self):
        # Deliberately terminate a disposable child at either side of rename.
        # No actual archive or host service is touched.
        for after in (False, True):
            with self.subTest(after=after):
                state = self.work/str(after)
                state.mkdir(mode=0o700)
                script = """
import os, sys
from unittest.mock import patch
from geocities_rebuild.verification_checkpoint import verify_checkpointed
data=bytes.fromhex(sys.argv[1])
original=os.rename
def interrupt(*args,**kwargs):
    if sys.argv[4]=="True":
        original(*args,**kwargs)
    os._exit(73)
with patch("geocities_rebuild.verification_checkpoint.os.rename",side_effect=interrupt):
    verify_checkpointed(data,sys.argv[2],sys.argv[3],b"0.zip",snapshot_id="fixture")
"""
                p = subprocess.run([sys.executable,"-c",script,self.data.hex(),
                                    str(self.src),str(state),str(after)],timeout=15)
                self.assertEqual(p.returncode,73)
                r = verify_checkpointed(self.data,self.src,state,b"0.zip",
                                        snapshot_id="fixture",reuse=True)
                self.assertEqual(r["checkpoint"],"reused" if after else "saved")
                self.assertEqual(r["status"],"sha256_match")
                self.assertEqual((self.src/"0.zip").read_bytes(),b"abc")


class MultiPublisherTests(unittest.TestCase):
    def test_conflicts_and_unmatched(self):
        tor,_=torrent([{b"path":[b"A",b"x.zip"],b"length":3},
                       {b"path":[b"B",b"x.zip"],b"length":4}])
        def pub(size,digest):
            xml=(f'<files><file name="x.zip"><size>{size}</size><md5>{digest}</md5>'
                 '</file><file name="unmapped"/></files>').encode()
            return (xml,hashlib.sha256(xml).hexdigest(),[(b"x.zip",b"A/x.zip")])
        a,b=pub(3,"a"*32),pub(4,"b"*32)
        r=reconcile_publishers(tor,torrent_sha256=hashlib.sha256(tor).hexdigest(),publishers=[a,b])
        self.assertEqual(r["rows"][0]["conflicting_fields"],["size","md5"])
        self.assertEqual(len(r["rows"][0]["claims"]),2)
        self.assertEqual(r["rows"][1]["status"],"unmapped")
        self.assertEqual(len(r["publishers"][0]["unmapped_publisher"]),1)
        self.assertFalse(r["payload_fixity_verified"])
        with self.assertRaises(ValueError):
            reconcile_publishers(tor,torrent_sha256=hashlib.sha256(tor).hexdigest(),publishers=[a,a])
