import hashlib
import os
from pathlib import Path
import tempfile
import unittest

from geocities_rebuild.source_inventory import discover, raw_key, verify_volume, reconcile_expected

class SourceInventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "source"
        self.root.mkdir()

    def put(self, path, data=b"synthetic"):
        dest = os.fsencode(self.root) + b"/" + path
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(data)

    def test_full_path_groups_and_case(self):
        for p in (b"A/same.7z.001", b"A/same.7z.002", b"B/same.7z.001",
                  b"A/Same.7z.001", b"A/same.7z.004", b"raw\xff.zip"):
            self.put(p)
        result = discover(self.root)
        groups = {g["stem_b64"]: g for g in result["groups"]}
        self.assertEqual(len(groups), 3)
        self.assertFalse(groups[raw_key(b"A/same.7z")]["contiguous_from_start"])
        self.assertTrue(groups[raw_key(b"B/same.7z")]["contiguous_from_start"])
        self.assertEqual(groups[raw_key(b"B/same.7z")]["completeness"], "unknown")
        self.assertIn(raw_key(b"raw\xff.zip"), [r["path_b64"] for r in result["entries"]])

    def test_tar_zero_start_and_missing_first(self):
        for p in (b"split.tar.000", b"split.tar.001", b"other.7z.002"):
            self.put(p)
        groups = {g["format_hint"]: g for g in discover(self.root)["groups"]}
        self.assertTrue(groups["tar-segment"]["contiguous_from_start"])
        self.assertFalse(groups["7z-volume"]["contiguous_from_start"])

    def test_fixity_and_legacy_md5(self):
        data = b"original\x00bytes"
        self.put(b"part.7z.001", data)
        path = b"part.7z.001"
        sha = hashlib.sha256(data).hexdigest()
        md5 = hashlib.md5(data, usedforsecurity=False).hexdigest()
        self.assertEqual(verify_volume(self.root, path, size=len(data), sha256=sha)["status"], "sha256_match")
        self.assertEqual(verify_volume(self.root, path, md5=md5)["status"], "legacy_md5_match")
        self.assertEqual(verify_volume(self.root, path)["status"], "observed_only")
        self.assertEqual(verify_volume(self.root, path, sha256="0"*64)["status"], "mismatch")
        self.assertEqual(verify_volume(self.root, path, size=0)["status"], "mismatch")
        self.assertEqual(verify_volume(self.root, b"absent")["status"], "missing")
        self.assertEqual((self.root/"part.7z.001").read_bytes(), data)

    def test_symlinks_specials_and_traversal(self):
        self.put(b"inside/actual")
        os.symlink("inside", self.root/"link")
        os.symlink("inside/actual", self.root/"filelink")
        os.mkfifo(self.root/"fifo")
        rows = {r["path_b64"]:r["type"] for r in discover(self.root)["entries"]}
        self.assertEqual(rows[raw_key(b"link")], "symlink")
        self.assertNotIn(raw_key(b"link/actual"), rows)
        for p in (b"link/actual", b"filelink", b"fifo"):
            self.assertEqual(verify_volume(self.root, p)["status"], "unverified")
        for p in (b"../outside", b"/absolute", b"inside//actual"):
            with self.assertRaises(ValueError):
                verify_volume(self.root, p)

    def test_budget_and_invalid_reference(self):
        self.put(b"one", b"123")
        self.put(b"two", b"456")
        with self.assertRaises(ValueError):
            discover(self.root, limit=1)
        self.assertEqual(verify_volume(self.root, b"one", byte_limit=2)["status"], "unverified")
        with self.assertRaises(ValueError):
            verify_volume(self.root, b"one", sha256="not a digest")

    def test_source_root_symlink_rejected(self):
        alias = Path(self.temp.name)/"alias"
        alias.symlink_to(self.root)
        with self.assertRaises(OSError):
            discover(alias)
        self.assertEqual(verify_volume(alias, b"file")["status"], "unverified")


    def test_newline_volume_and_duplicate_number_spelling(self):
        self.put(b"new\nline.7z.001")
        self.put(b"new\nline.7z.0001")
        group = discover(self.root)["groups"][0]
        self.assertEqual(group["stem_b64"], raw_key(b"new\nline.7z"))
        self.assertEqual(group["numbers"], [1, 1])
        self.assertFalse(group["contiguous_from_start"])

    def test_expected_set_reconciliation(self):
        self.put(b"archive.7z.001")
        self.put(b"extra.zip")
        os.symlink("archive.7z.001", self.root/"archive.7z.002")
        result = reconcile_expected(discover(self.root),
                                    [b"archive.7z.001", b"archive.7z.002", b"archive.7z.003"])
        self.assertEqual(result["present"], [raw_key(b"archive.7z.001")])
        self.assertEqual(result["wrong_type"], [raw_key(b"archive.7z.002")])
        self.assertEqual(result["missing"], [raw_key(b"archive.7z.003")])
        self.assertEqual(result["extra_files"], [raw_key(b"extra.zip")])
        self.assertFalse(result["provenance_verified"])
        for expected in ([], [b"same", b"same"], [b"../escape"]):
            with self.assertRaises(ValueError):
                reconcile_expected(discover(self.root), expected)
