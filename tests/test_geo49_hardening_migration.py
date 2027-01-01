"""GEO49.1 hardening tests: metadata preservation, timestamps, backup path safety."""
import copy
import errno
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile
import unittest

from geocities_rebuild.geo49 import migration


class Geo49HardeningMigrationTests(unittest.TestCase):
    def _fixture(self, base):
        source = base / "source"
        (source / "sub").mkdir(parents=True)
        (source / "alpha.txt").write_text("alpha\n")
        (source / "sub" / "beta.bin").write_bytes(b"\x00\x01\x02")
        os.link(source / "alpha.txt", source / "hardlink.txt")
        os.symlink("alpha.txt", source / "link")
        return source

    def test_xattrs_acls_hardlinks_and_precise_timestamps_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = self._fixture(base)
            exact_time = 1700000000123456789
            os.utime(source / "alpha.txt", ns=(exact_time, exact_time),
                     follow_symlinks=False)
            xattr_ok = True
            try:
                os.setxattr(source / "alpha.txt", "user.geo49", b"synthetic-value")
            except OSError as error:
                if error.errno not in (errno.EOPNOTSUPP, errno.ENOTSUP, errno.EPERM):
                    raise
                xattr_ok = False
            acl_ok = True
            acl_blob = (struct.pack("<I", 2) + b"".join(
                struct.pack("<HHI", tag, perm, 0xFFFFFFFF)
                for tag, perm in ((1, 7), (4, 5), (16, 5), (32, 4))))
            try:
                os.setxattr(source / "alpha.txt", "system.posix_acl_access", acl_blob)
            except OSError as error:
                if error.errno not in (errno.EOPNOTSUPP, errno.ENOTSUP, errno.EPERM):
                    raise
                acl_ok = False
            manifest = migration.manifest_tree(source)
            entries = {entry["path_hex"]: entry for entry in manifest["entries"]}
            alpha = entries[b"alpha.txt".hex()]
            hard = entries[b"hardlink.txt".hex()]
            self.assertEqual(alpha["mtime_ns"], exact_time)
            self.assertIsNotNone(alpha["link_group"])
            self.assertEqual(alpha["link_group"], hard["link_group"])
            if xattr_ok:
                names = {name for name, _value in alpha["xattrs"]}
                self.assertIn("user.geo49", names)
            if acl_ok:
                names = {name for name, _value in alpha["xattrs"]}
                self.assertIn("system.posix_acl_access", names)
            if not shutil.which("rsync"):
                self.skipTest("rsync unavailable for preservation fixture")
            destination = base / "copy"
            applied = migration.copy_tree(source, destination, apply=True,
                                          check_metadata=True)
            self.assertEqual(applied["result"], "PASS")
            self.assertEqual(migration.verify_trees(source, destination,
                                                    check_metadata=True)["result"], "PASS")
            dest_alpha = os.stat(destination / "alpha.txt")
            dest_hard = os.stat(destination / "hardlink.txt")
            self.assertEqual(dest_alpha.st_ino, dest_hard.st_ino)
            self.assertEqual(dest_alpha.st_mtime_ns, exact_time)
            if xattr_ok:
                self.assertEqual(os.getxattr(destination / "alpha.txt", "user.geo49"),
                                 b"synthetic-value")
            if acl_ok:
                self.assertIn("system.posix_acl_access",
                              os.listxattr(destination / "alpha.txt"))
            # Metadata tampering is detected.
            if xattr_ok:
                os.setxattr(destination / "alpha.txt", "user.geo49", b"changed")
                failed = migration.verify_trees(source, destination, check_metadata=True)
                self.assertEqual(failed["result"], "FAIL")
                self.assertGreaterEqual(failed["metadata_mismatches"], 1)
            # Break hard-link equivalence on destination and verify detection.
            destination2 = base / "copy2"
            if migration.verify_trees(source, destination)["result"] == "PASS":
                broken = destination / "hardlink.txt"
                broken.unlink()
                broken.write_text("alpha\n")
                broken_manifest = migration.manifest_tree(destination)
                result = migration.compare_manifests(manifest, broken_manifest,
                                                     check_metadata=True)
                self.assertEqual(result["result"], "FAIL")

    def test_manifest_metadata_mutation_detection_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = self._fixture(base)
            manifest = migration.manifest_tree(source)
            for field, value in (("mode", 0o777), ("uid", 12345), ("gid", 12345),
                                 ("mtime_ns", 1), ("xattrs", [["user.fake", "00"]]),
                                 ("link_group", 999)):
                changed = copy.deepcopy(manifest)
                for entry in changed["entries"]:
                    if entry["kind"] == "file":
                        entry[field] = value
                        break
                result = migration.compare_manifests(manifest, changed,
                                                     check_metadata=True)
                self.assertEqual(result["result"], "FAIL", field)
                self.assertGreaterEqual(result["metadata_mismatches"], 1, field)

    def test_backup_destination_inside_srv_rejected_regardless_of_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source"; source.mkdir()
            for destination in (
                    Path("/srv/geocities/backup-placeholder/copy"),
                    Path("/srv/geocities"),
            ):
                with self.assertRaisesRegex(migration.MigrationError, "/srv/geocities"):
                    migration.backup_precheck(source, destination, independent_confirmed=True)
            link = base / "srv-link"
            try:
                link.symlink_to("/srv/geocities")
            except OSError:
                link = None
            if link is not None:
                with self.assertRaisesRegex(migration.MigrationError, "/srv/geocities"):
                    migration.backup_precheck(source, link / "backup", independent_confirmed=True)
            # Confirmation is still required before any destination acceptance.
            with self.assertRaises(migration.MigrationError):
                migration.backup_precheck(source, base / "backup", independent_confirmed=False)

    def test_copy_requires_mounted_root_and_cli_refuses_outside_srv(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source"; source.mkdir()
            (source / "file.txt").write_text("data")
            mounted_root = base / "mounted"; mounted_root.mkdir()
            destination = mounted_root / "dest"
            mountinfo = base / "mountinfo"
            mountinfo.write_text(
                f"1 0 0:1 / {mounted_root} rw - ext4 /dev/fake rw\n")
            dry = migration.copy_tree(
                source, destination, apply=False, require_mounted_root=str(mounted_root),
                mountinfo_path=str(mountinfo))
            self.assertEqual(dry["result"], "DRY_RUN")
            # Missing mount entry fails even if path exists under root.
            mountinfo.write_text("")
            with self.assertRaisesRegex(migration.MigrationError, "not mounted"):
                migration.copy_tree(
                    source, destination, apply=False, require_mounted_root=str(mounted_root),
                    mountinfo_path=str(mountinfo))
            # Destination outside required root fails.
            outside = base / "outside"
            with self.assertRaisesRegex(migration.MigrationError, "outside the required"):
                migration.copy_tree(
                    source, outside, apply=False, require_mounted_root=str(mounted_root),
                    mountinfo_path=str(mountinfo))
            # CLI default requires /srv/geocities mounted and destination below it.
            rc = migration.main(["copy", str(source), str(base / "cli-dest")])
            self.assertEqual(rc, 1)
            self.assertFalse((base / "cli-dest").exists())


if __name__ == "__main__":
    unittest.main()
