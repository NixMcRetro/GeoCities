import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from geocities_rebuild.source_inventory import raw_key
from geocities_rebuild.source_reconciliation import reconcile
from geocities_rebuild.verification_checkpoint import verify_checkpointed
from test_publisher_metadata import torrent


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.xml = (b'<files><file name="x.7z.001"><size>3</size><md5>'+b'a'*32+
                    b'</md5></file><file name="other"><size>9</size></file></files>')
        self.torrent, _ = torrent([{b"path":[b"A",b"x.7z.001"],b"length":3},
                                  {b"path":[b"B",b"x.7z.001"],b"length":4}])

    def compare(self, mappings, **opts):
        pins = dict(xml_sha256=hashlib.sha256(self.xml).hexdigest(),
                    torrent_sha256=hashlib.sha256(self.torrent).hexdigest())
        return reconcile(self.xml, self.torrent, mappings=mappings, **(pins|opts))

    def test_explicit_mapping_and_unmatched(self):
        report = self.compare([(b"x.7z.001",b"A/x.7z.001")])
        self.assertEqual(report["paired"][0]["status"], "size_agreement")
        self.assertEqual(len(report["unmapped_publisher"]), 1)
        self.assertEqual(len(report["unmapped_torrent"]), 1)
        self.assertFalse(report["payload_fixity_verified"])
        self.assertEqual(len(self.compare([])["paired"]), 0)

    def test_conflict_and_bad_pin(self):
        r = self.compare([(b"x.7z.001",b"B/x.7z.001")])
        self.assertEqual(r["paired"][0]["status"],"size_conflict")
        with self.assertRaises(ValueError):
            self.compare([], xml_sha256="0"*64)

    def test_invalid_mapping(self):
        for pairs in [[(b"x.7z.001",b"A/x.7z.001")]*2,
                      [(b"other",b"missing")], [(b"../bad",b"A/x.7z.001")],
                      [(b"other",b"A/x.7z.001"),(b"x.7z.001",b"A/x.7z.001")]]:
            with self.subTest(pairs=pairs), self.assertRaises(ValueError):
                self.compare(pairs)


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.src = Path(temp.name)/"source"
        self.work = Path(temp.name)/"state"
        self.src.mkdir()
        self.work.mkdir(mode=0o700)
        self.file = self.src/"file.zip"
        self.file.write_bytes(b"abc")
        self.manifest = {"version":1,"dataset_role":"original","collection_id":"fixture",
                         "evidence":[{"id":"e","kind":"synthetic","sha256":"a"*64}],
                         "archives":[{"id":"a","format":"zip","evidence_id":"e",
                         "expected_count":1,"volumes":[{"path_b64":raw_key(b"file.zip"),
                         "ordinal":0,"size":3,"sha256":hashlib.sha256(b"abc").hexdigest(),
                         "md5":None,"evidence_id":"e"}]}]}

    def run_check(self, **opts):
        return verify_checkpointed(json.dumps(self.manifest).encode(),self.src,self.work,
                                   b"file.zip",**({"snapshot_id":"synthetic"}|opts))

    def test_resume_and_fresh_default(self):
        self.assertEqual(self.run_check()["checkpoint"],"saved")
        with patch("geocities_rebuild.verification_checkpoint.verify_claim",
                   side_effect=AssertionError("unexpected rehash")):
            result = self.run_check(reuse=True)
            self.assertEqual(result["checkpoint"],"reused")
            self.assertFalse(result["fresh_hash"])
        self.assertTrue(self.run_check()["fresh_hash"])
        self.assertEqual(len(list(self.work.glob("*.json"))),1)

    def test_changed_source_and_snapshot(self):
        self.run_check()
        self.assertEqual(self.run_check(reuse=True,snapshot_id="other")["checkpoint"],"saved")
        self.file.write_bytes(b"bad")
        result = self.run_check(reuse=True)
        self.assertEqual(result["status"],"mismatch")
        self.assertEqual(result["checkpoint"],"not_saved")

    def test_replaced_inode_and_manifest(self):
        self.run_check()
        self.file.unlink()
        self.file.write_bytes(b"abc")
        self.assertEqual(self.run_check(reuse=True)["checkpoint"],"saved")
        self.manifest["collection_id"]="other"
        self.assertEqual(self.run_check(reuse=True)["checkpoint"],"saved")

    def test_budget_and_missing(self):
        self.assertEqual(self.run_check(byte_limit=2)["checkpoint"],"not_saved")
        self.file.unlink()
        self.assertEqual(self.run_check()["status"],"missing")
        self.assertEqual(list(self.work.iterdir()),[])

    def test_disjoint_private_workspace(self):
        data=json.dumps(self.manifest).encode()
        with self.assertRaises(ValueError):
            verify_checkpointed(data,self.src,self.src,b"file.zip",snapshot_id="synthetic")
        self.work.chmod(0o755)
        with self.assertRaises(ValueError):
            self.run_check()

    def test_corrupt_checkpoint_and_symlink(self):
        self.run_check()
        record=next(self.work.glob("*.json"))
        record.write_text("{}")
        with self.assertRaises(ValueError):
            self.run_check(reuse=True)
        record.unlink()
        record.symlink_to(self.file)
        with self.assertRaises(OSError):
            self.run_check(reuse=True)
        self.assertEqual(self.file.read_bytes(),b"abc")

    def test_no_digest_no_checkpoint(self):
        self.manifest["archives"][0]["volumes"][0]["sha256"]=None
        self.assertEqual(self.run_check()["status"],"observed_only")
        self.assertEqual(list(self.work.iterdir()),[])
