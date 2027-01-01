"""Synthetic GEO49 Stage B migration/copy/verification tests."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import types
import unittest

from geocities_rebuild.geo49 import migration


class Geo49MigrationTests(unittest.TestCase):
    def _fixture(self, base):
        source = base / "source"
        (source / "sub").mkdir(parents=True)
        (source / "alpha.txt").write_text("alpha\n")
        (source / "sub" / "beta.bin").write_bytes(b"\x00\x01\x02")
        os.symlink("alpha.txt", source / "link")
        os.chmod(source / "alpha.txt", 0o640)
        return source

    def test_manifest_verification_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = self._fixture(base)
            destination = base / "copy"
            shutil.copytree(source, destination, symlinks=True)
            manifest = migration.manifest_tree(source)
            self.assertEqual(manifest["version"], 1)
            self.assertEqual(len(manifest["entries"]), 4)
            summary = migration.manifest_summary(manifest)
            self.assertEqual(summary["kinds"], {"directory": 1, "file": 2, "symlink": 1})
            self.assertEqual(summary["file_bytes"], 9)
            manifest_path = base / "manifest.json"
            migration.write_manifest(manifest, manifest_path)
            self.assertEqual(migration.read_manifest(manifest_path), manifest)
            with self.assertRaises(migration.MigrationError):
                migration.write_manifest(manifest, manifest_path)
            passed = migration.verify_trees(source, destination, check_metadata=True)
            self.assertEqual(passed["result"], "PASS")
            self.assertEqual(passed["content_or_type_mismatches"], 0)
            self.assertEqual(passed["metadata_mismatches"], 0)
            (destination / "alpha.txt").write_text("changed\n")
            failed = migration.verify_trees(source, destination)
            self.assertEqual(failed["result"], "FAIL")
            self.assertEqual(failed["content_or_type_mismatches"], 1)
            (destination / "alpha.txt").write_text("alpha\n")
            (destination / "extra.txt").write_text("extra")
            extra = migration.verify_trees(source, destination)
            self.assertEqual(extra["result"], "FAIL")
            self.assertEqual(extra["extra"], 1)
            (destination / "extra.txt").unlink()
            os.chmod(destination / "alpha.txt", 0o600)
            content_ok = migration.verify_trees(source, destination)
            self.assertEqual(content_ok["result"], "PASS")
            meta_failed = migration.verify_trees(source, destination, check_metadata=True)
            self.assertEqual(meta_failed["result"], "FAIL")
            self.assertEqual(meta_failed["metadata_mismatches"], 1)
            symlink_target = destination / "link"
            symlink_target.unlink()
            symlink_target.symlink_to("sub/beta.bin")
            mismatch = migration.verify_trees(source, destination)
            self.assertEqual(mismatch["result"], "FAIL")
            self.assertEqual(mismatch["content_or_type_mismatches"], 1)

    def test_symlink_target_mismatch_and_special_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = self._fixture(base)
            manifest = migration.manifest_tree(source)
            dest = base / "copy"
            shutil.copytree(source, dest, symlinks=True)
            (dest / "link").unlink()
            (dest / "link").symlink_to("sub/beta.bin")
            result = migration.verify_trees(source, dest)
            self.assertEqual(result["result"], "FAIL")
            self.assertEqual(result["content_or_type_mismatches"], 1)
            inventory = migration.inventory_summary(source)
            self.assertEqual(inventory["counts"],
                             {"directory": 1, "file": 2, "symlink": 1, "special": 0})
            self.assertEqual(inventory["file_bytes"], 9)

    def test_copy_tree_dry_run_refusals_and_rsync_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = self._fixture(base)
            destination = base / "stage" / "copy"
            destination.parent.mkdir()
            dry = migration.copy_tree(source, destination, apply=False)
            self.assertEqual(dry["result"], "DRY_RUN")
            self.assertIn("--dry-run", dry["command"])
            self.assertNotIn("--delete", dry["command"])
            self.assertIn("--checksum", dry["command"])
            self.assertIn("--fsync", dry["command"])
            self.assertFalse(destination.exists())
            with self.assertRaises(migration.MigrationError):
                migration.copy_tree(source, source / "nested", apply=False)
            destination.mkdir()
            (destination / "occupied").write_text("x")
            with self.assertRaises(migration.MigrationError):
                migration.copy_tree(source, destination, apply=False)
            (destination / "occupied").unlink()
            if not shutil.which("rsync"):
                self.skipTest("rsync unavailable for integration fixture")
            manifest_out = base / "copy-manifest.json"
            applied = migration.copy_tree(source, destination, apply=True,
                                          check_metadata=True,
                                          manifest_path=manifest_out)
            self.assertEqual(applied["result"], "PASS")
            self.assertTrue(manifest_out.is_file())
            self.assertEqual(migration.verify_trees(source, destination,
                                                    check_metadata=True)["result"], "PASS")
            with self.assertRaises(migration.MigrationError):
                migration.copy_tree(source, destination, apply=True)
            resumed = migration.copy_tree(source, destination, apply=True, resume=True)
            self.assertEqual(resumed["result"], "PASS")
            # Fake rsync failure must fail closed.
            def failing_runner(argv, **kwargs):
                return types.SimpleNamespace(returncode=23, stdout="", stderr="synthetic failure")
            failed_dest = base / "failed-copy"
            with self.assertRaises(migration.MigrationError):
                migration.copy_tree(source, failed_dest, apply=True, runner=failing_runner)
            self.assertTrue(failed_dest.is_dir())
            with self.assertRaises(migration.MigrationError):
                migration.write_manifest(migration.manifest_tree(source), manifest_out)

    def test_backup_precheck_requires_independence_and_different_device(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source"; source.mkdir()
            backup_parent = base / "backup-placeholder"; backup_parent.mkdir()
            destination = backup_parent / "copy"
            with self.assertRaises(migration.MigrationError):
                migration.backup_precheck(source, destination, independent_confirmed=False)
            with self.assertRaises(migration.MigrationError):
                migration.backup_precheck(source, destination, independent_confirmed=True)
            def fake_stat(path):
                text = str(path)
                if "backup-placeholder" in text or text == str(destination):
                    return types.SimpleNamespace(st_dev=2)
                return types.SimpleNamespace(st_dev=1)
            source_real, destination_path = migration.backup_precheck(
                source, destination, independent_confirmed=True, stat_func=fake_stat)
            self.assertEqual(source_real, source.resolve())
            self.assertEqual(destination_path, destination)
            dry = migration.copy_tree(source, destination, apply=False)
            self.assertEqual(dry["result"], "DRY_RUN")
            with self.assertRaises(migration.MigrationError):
                migration.backup_precheck(source, source / "inside",
                                          independent_confirmed=True, stat_func=fake_stat)


if __name__ == "__main__":
    unittest.main()
