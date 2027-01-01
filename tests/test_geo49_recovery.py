"""Synthetic GEO49 Stage A recovery tests (no root, mounts or live system)."""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import types
import unittest

from geocities_rebuild.geo49 import install as geo_install
from geocities_rebuild.geo49 import mounts
from geocities_rebuild.geo49 import preflight


def mount_line(mountpoint, source, *, fstype="fuse.bindfs",
               options="ro,nosuid,nodev,noexec,relatime",
               super_options="rw,nosuid,nodev,exec,relatime"):
    return f"1 0 0:1 / {mountpoint} {options} - {fstype} {source} {super_options}\n"


def write_inventory(path, entries, marker=mounts.INVENTORY_MARKER):
    lines = [marker] if marker else []
    lines.extend(f"{name}\t{source}\t{target}" for name, source, target in entries)
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(path, 0o640)
    return Path(path)


def install_args(root_prefix, inventory, source_root, target_root, *, dry_run=False):
    return types.SimpleNamespace(
        inventory=str(inventory), expected_count=2, source_root=str(source_root),
        target_root=str(target_root), research_mode="mounts",
        direct_source_root="/srv/geocities/sources/research",
        srv_root="/srv/geocities",
        home="/home/geocities", workdir="/home/geocities/GeoCities",
        opencode_bin="/home/geocities/.opencode/bin/opencode",
        config_dir="/home/geocities/.config/opencode",
        data_dir="/home/geocities/.local/share/opencode",
        state_dir="/home/geocities/.local/state/opencode",
        user="geocities", group="geocities", port=49374,
        storage_uuid="00000000-0000-4000-8000-000000000001",
        storage_source="/dev/mapper/geocities-data",
        storage_fstype="ext4", storage_options="rw,nosuid,nodev,noexec",
        bindfs="/usr/bin/bindfs", umount="/usr/bin/umount",
        root_prefix=str(root_prefix), dry_run=dry_run, enable=True,
        start_mounts=False, rollback=None, json=True)


class Geo49RecoveryTests(unittest.TestCase):
    def test_inventory_validation_and_exact_bindfs_argv(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sources = base / "sources"; sources.mkdir()
            (sources / "Alpha").mkdir(); (sources / "Beta").mkdir()
            target_root = base / "target"
            inventory = write_inventory(base / "inventory.tsv", [
                ("Alpha", str(sources / "Alpha"), str(target_root / "Alpha")),
                ("Beta", str(sources / "Beta"), str(target_root / "Beta")),
            ])
            entries = mounts.load_inventory(inventory, expected_count=2,
                                            source_root=str(sources),
                                            target_root=str(target_root))
            self.assertEqual([entry["name"] for entry in entries], ["Alpha", "Beta"])
            self.assertEqual(
                mounts.bindfs_argv(entries[0]),
                ["/usr/bin/bindfs", "-r", "-u", "geocities", "-g", "geocities",
                 "-p", "0000:u+rD", "--xattr-none", "-o", "nodev,nosuid,noexec",
                 str(sources / "Alpha"), str(target_root / "Alpha")])
            with self.assertRaises(mounts.Geo49Error):
                mounts.load_inventory(inventory, expected_count=3,
                                      source_root=str(sources), target_root=str(target_root))
            with self.assertRaises(mounts.Geo49Error):
                write_inventory(base / "bad-marker.tsv", [
                    ("Alpha", str(sources / "Alpha"), str(target_root / "Alpha"))],
                    marker="")
                mounts.load_inventory(base / "bad-marker.tsv", expected_count=1,
                                      source_root=str(sources), target_root=str(target_root))
            with self.assertRaises(mounts.Geo49Error):
                write_inventory(base / "bad-name.tsv", [
                    ("../Alpha", str(sources / "Alpha"), str(target_root / "Alpha"))])
                mounts.load_inventory(base / "bad-name.tsv", expected_count=1,
                                      source_root=str(sources), target_root=str(target_root))
            with self.assertRaises(mounts.Geo49Error):
                write_inventory(base / "outside.tsv", [
                    ("Alpha", str(base / "Alpha"), str(target_root / "Alpha"))])
                mounts.load_inventory(base / "outside.tsv", expected_count=1,
                                      source_root=str(sources), target_root=str(target_root))
            with self.assertRaises(mounts.Geo49Error):
                write_inventory(base / "duplicate.tsv", [
                    ("Alpha", str(sources / "Alpha"), str(target_root / "Alpha")),
                    ("Alpha", str(sources / "Beta"), str(target_root / "Alpha"))])
                mounts.load_inventory(base / "duplicate.tsv", expected_count=2,
                                      source_root=str(sources), target_root=str(target_root))
            writable = write_inventory(base / "writable.tsv", [
                ("Alpha", str(sources / "Alpha"), str(target_root / "Alpha"))])
            os.chmod(writable, 0o666)
            with self.assertRaises(mounts.Geo49Error):
                mounts.load_inventory(writable, expected_count=1,
                                      source_root=str(sources), target_root=str(target_root))
            symlink = base / "link.tsv"; symlink.symlink_to(inventory)
            with self.assertRaises(mounts.Geo49Error):
                mounts.load_inventory(symlink, expected_count=2,
                                      source_root=str(sources), target_root=str(target_root))

    def _fixture(self, base):
        sources = base / "sources"; sources.mkdir()
        (sources / "Alpha").mkdir(); (sources / "Beta").mkdir()
        (sources / "Alpha" / "file.txt").write_text("alpha")
        target_root = base / "target"
        inventory = write_inventory(base / "inventory.tsv", [
            ("Alpha", str(sources / "Alpha"), str(target_root / "Alpha")),
            ("Beta", str(sources / "Beta"), str(target_root / "Beta")),
        ])
        entries = mounts.load_inventory(inventory, expected_count=2,
                                        source_root=str(sources),
                                        target_root=str(target_root))
        mountinfo = base / "mountinfo"; mountinfo.write_text("")
        return entries, mountinfo

    def test_apply_verify_idempotent_conflict_and_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            entries, mountinfo = self._fixture(base)
            calls, unmounts = [], []
            active = {}

            def runner(argv, **kwargs):
                calls.append(argv)
                if argv[0] == "/usr/bin/bindfs":
                    target, source = argv[-1], argv[-2]
                    active[target] = source
                    mountinfo.write_text("".join(
                        mount_line(point, src) for point, src in sorted(active.items())))
                    return types.SimpleNamespace(returncode=0, stdout="", stderr="")
                if argv[0] == "/usr/bin/umount":
                    unmounts.append(argv[-1])
                    active.pop(argv[-1], None)
                    mountinfo.write_text("".join(
                        mount_line(point, src) for point, src in sorted(active.items())))
                    return types.SimpleNamespace(returncode=0, stdout="", stderr="")
                return types.SimpleNamespace(returncode=1, stdout="", stderr="bad")

            dry = mounts.apply_mounts(entries, mountinfo_path=mountinfo, dry_run=True,
                                      geocities_gid=0, runner=runner, sleep=lambda _: None, attempts=2)
            self.assertEqual(dry["planned_or_applied"], 2)
            self.assertEqual(calls, [])
            self.assertFalse((base / "target").exists())
            result = mounts.apply_mounts(entries, mountinfo_path=mountinfo,
                                         geocities_gid=0, runner=runner, sleep=lambda _: None, attempts=2)
            self.assertEqual(result["already_mounted"], 0)
            self.assertEqual(result["planned_or_applied"], 2)
            self.assertEqual(mounts.verify_entries(entries, mountinfo), [])
            again = mounts.apply_mounts(entries, mountinfo_path=mountinfo,
                                        geocities_gid=0, runner=runner, sleep=lambda _: None, attempts=2)
            self.assertEqual(again["already_mounted"], 2)
            self.assertEqual(len(calls), 2)
            stopped = mounts.stop_mounts(entries, mountinfo_path=mountinfo,
                                         runner=runner, sleep=lambda _: None, attempts=2)
            self.assertEqual(stopped["unmounted"], 2)
            self.assertEqual(len(unmounts), 2)
            absent = mounts.stop_mounts(entries, mountinfo_path=mountinfo,
                                        runner=runner, sleep=lambda _: None, attempts=2)
            self.assertEqual(absent["already_absent"], 2)
            mountinfo.write_text(mount_line(entries[0]["target"], entries[0]["source"],
                                            options="rw,nosuid,nodev,noexec"))
            failures = mounts.verify_entries(entries, mountinfo)
            self.assertEqual({item["reason"] for item in failures},
                             {"source-or-options-mismatch", "absent"})
            conflict_info = base / "conflict"
            conflict_info.write_text(mount_line(entries[0]["target"], "/wrong/source"))
            with self.assertRaises(mounts.Geo49Error):
                mounts.apply_mounts(entries, mountinfo_path=conflict_info,
                                    geocities_gid=0, runner=runner, sleep=lambda _: None, attempts=1)
            with self.assertRaises(mounts.Geo49Error):
                mounts.stop_mounts(entries, mountinfo_path=conflict_info,
                                   runner=runner, sleep=lambda _: None, attempts=1)

    def test_apply_rolls_back_new_mounts_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            entries, mountinfo = self._fixture(base)
            active, unmounted = {}, []

            def runner(argv, **kwargs):
                if argv[0] == "/usr/bin/bindfs":
                    # Second bindfs silently fails to appear in mountinfo.
                    if argv[-1].endswith("Beta"):
                        return types.SimpleNamespace(returncode=0, stdout="", stderr="")
                    active[argv[-1]] = argv[-2]
                    mountinfo.write_text("".join(
                        mount_line(point, src) for point, src in sorted(active.items())))
                    return types.SimpleNamespace(returncode=0, stdout="", stderr="")
                if argv[0] == "/usr/bin/umount":
                    unmounted.append(argv[-1]); active.pop(argv[-1], None)
                    mountinfo.write_text("".join(
                        mount_line(point, src) for point, src in sorted(active.items())))
                    return types.SimpleNamespace(returncode=0, stdout="", stderr="")
                return types.SimpleNamespace(returncode=1, stdout="", stderr="bad")

            with self.assertRaises(mounts.Geo49Error):
                mounts.apply_mounts(entries, mountinfo_path=mountinfo, geocities_gid=0,
                                    runner=runner, sleep=lambda _: None, attempts=2)
            self.assertEqual(active, {})
            self.assertIn(entries[0]["target"], unmounted)
            self.assertEqual(mountinfo.read_text(), "")

    def _preflight_fixture(self, base):
        sources = base / "sources"; sources.mkdir()
        (sources / "Alpha").mkdir(); (sources / "Beta").mkdir()
        target_root = base / "target"
        entries = [
            dict(name="Alpha", source=str(sources / "Alpha"),
                 target=str(target_root / "Alpha")),
            dict(name="Beta", source=str(sources / "Beta"),
                 target=str(target_root / "Beta")),
        ]
        inventory = write_inventory(base / "inventory.tsv", [
            (entry["name"], entry["source"], entry["target"]) for entry in entries])
        mountinfo = base / "mountinfo"
        srv = base / "srv"; srv.mkdir(mode=0o755)
        (srv / "sources").mkdir(mode=0o500)
        (srv / "work").mkdir(mode=0o700)
        (srv / "preservation").mkdir(mode=0o000)
        home = base / "home"; home.mkdir()
        workdir = home / "repo"; workdir.mkdir()
        binary = home / "opencode"; binary.write_text("#!/bin/sh\n"); binary.chmod(0o755)
        config = home / ".config" / "opencode"; config.mkdir(parents=True, mode=0o700)
        data = home / ".local" / "share" / "opencode"; data.mkdir(parents=True, mode=0o700)
        state = home / ".local" / "state" / "opencode"; state.mkdir(parents=True, mode=0o700)
        for path in (config / "service.json", state / "service.json", data / "opencode.db"):
            path.write_text("{}"); os.chmod(path, 0o600)
        mountinfo.write_text(
            "".join(mount_line(entry["target"], entry["source"], options="ro,nosuid,nodev,noexec")
                    for entry in entries) +
            mount_line(str(srv), "/dev/mapper/geocities-data", fstype="ext4",
                       options="rw,nosuid,nodev,noexec,relatime",
                       super_options="rw,relatime"))
        identity = base / "storage-identity.json"
        identity.write_text(json.dumps(dict(
            version=1, mountpoint=str(srv), source="/dev/mapper/geocities-data",
            fstype="ext4", uuid="00000000-0000-4000-8000-000000000001",
            options=["rw", "nosuid", "nodev", "noexec"]), indent=2) + "\n")
        os.chmod(identity, 0o644)
        return dict(inventory=inventory, expected_count=2, source_root=str(sources),
                    target_root=str(target_root), mountinfo_path=mountinfo,
                    srv_root=str(srv), home=str(home), workdir=str(workdir),
                    opencode_bin=str(binary), config_dir=str(config),
                    data_dir=str(data), state_dir=str(state),
                    storage_identity=str(identity),
                    uuid_device_numbers=lambda _uuid: (0, 1),
                    srv_device_numbers=lambda _path: (0, 1))

    def test_preflight_success_and_fail_closed_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            kwargs = self._preflight_fixture(base)
            real_uid = os.geteuid()
            def mode_access(path, mode):
                info = os.stat(path)
                bits = info.st_mode
                if info.st_uid == real_uid:
                    grant = (bits >> 6) & 0o7
                else:
                    grant = bits & 0o7
                return (grant & (mode & 0o7)) == (mode & 0o7) if mode & 0o7 else True
            injected = dict(kwargs, effective_uid=1000 if real_uid == 0 else real_uid,
                            current_user="geocities", owner_uid=real_uid,
                            access=mode_access)
            result = preflight.run_preflight(**injected)
            self.assertEqual(result["result"], "PASS")
            self.assertEqual(result["research_mounts"], 2)
            self.assertEqual(result["srv_mount"], "verified")
            self.assertEqual(result["access_matrix"], "verified")
            # Missing research mount
            missing = base / "missing-mountinfo"
            lines = kwargs["mountinfo_path"].read_text().splitlines(keepends=True)
            missing.write_text("".join(lines[1:]))
            broken = dict(injected, mountinfo_path=missing)
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**broken)
            # Wrong mount options
            wrong = base / "wrong-mountinfo"
            wrong.write_text(kwargs["mountinfo_path"].read_text().replace(
                "rw,nosuid,nodev,noexec,relatime", "rw,relatime"))
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**dict(injected, mountinfo_path=wrong))
            # Access matrix violations
            os.chmod(base / "srv" / "sources", 0o700)
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**injected)
            os.chmod(base / "srv" / "sources", 0o500)
            os.chmod(base / "srv" / "preservation", 0o700)
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**injected)
            os.chmod(base / "srv" / "preservation", 0o000)
            # Secret/state metadata mode check without reading contents
            os.chmod(Path(kwargs["config_dir"]) / "service.json", 0o644)
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**injected)
            os.chmod(Path(kwargs["config_dir"]) / "service.json", 0o600)
            # Add an unexpected stacked mount
            stacked = base / "stacked-mountinfo"
            stacked.write_text(kwargs["mountinfo_path"].read_text() +
                               mount_line(kwargs["target_root"] + "/Alpha",
                                          kwargs["source_root"] + "/Alpha"))
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**dict(injected, mountinfo_path=stacked))
            # Direct-source mode validates canonical directories instead of mounts.
            direct_root = base / "direct-sources"; direct_root.mkdir()
            for name in ("Alpha", "Beta"):
                (direct_root / name).mkdir(mode=0o500)
            os.chmod(direct_root, 0o500)
            srv_only = base / "srv-only-mountinfo"
            srv_only.write_text(
                mount_line(str(base / "srv"), "/dev/mapper/geocities-data", fstype="ext4",
                           options="rw,nosuid,nodev,noexec,relatime",
                           super_options="rw,relatime"))
            direct = preflight.run_preflight(
                **dict(injected, mountinfo_path=srv_only, research_mode="direct",
                       direct_source_root=str(direct_root)))
            self.assertEqual(direct["research_mode"], "direct")
            self.assertEqual(direct["research_entries"], 2)
            os.chmod(direct_root / "Beta", 0o700)
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(
                    **dict(injected, mountinfo_path=srv_only, research_mode="direct",
                           direct_source_root=str(direct_root)))
            os.chmod(direct_root / "Beta", 0o500)
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(
                    **dict(injected, mountinfo_path=srv_only, research_mode="direct",
                           direct_source_root=str(base / "missing-direct")))
            # Root must be rejected as service preflight account.
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**dict(injected, effective_uid=0,
                                               owner_uid=real_uid))
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = preflight.main([
                    "--inventory", str(kwargs["inventory"]), "--expected-count", "2",
                    "--source-root", kwargs["source_root"],
                    "--target-root", kwargs["target_root"],
                    "--mountinfo", str(kwargs["mountinfo_path"]),
                    "--srv-root", kwargs["srv_root"], "--home", kwargs["home"],
                    "--workdir", kwargs["workdir"],
                    "--opencode-bin", kwargs["opencode_bin"],
                    "--config-dir", kwargs["config_dir"],
                    "--data-dir", kwargs["data_dir"],
                    "--state-dir", kwargs["state_dir"],
                    "--storage-identity", kwargs["storage_identity"], "--json"])
            self.assertEqual(rc, 1)
            self.assertIn("GEO49_PREFLIGHT_FAIL", err.getvalue())

    def test_installer_staging_idempotency_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sources = base / "sources"; sources.mkdir()
            (sources / "Alpha").mkdir(); (sources / "Beta").mkdir()
            target_root = base / "target"
            inventory = write_inventory(base / "inventory.tsv", [
                ("Alpha", str(sources / "Alpha"), str(target_root / "Alpha")),
                ("Beta", str(sources / "Beta"), str(target_root / "Beta")),
            ])
            root = base / "stage"; root.mkdir()
            args = install_args(root, inventory, sources, target_root, dry_run=True)
            dry = geo_install.install(args)
            self.assertEqual(dry["result"], "DRY_RUN")
            self.assertFalse((root / "etc").exists())
            args.dry_run = False
            # Seed one pre-existing managed file to test backup restoration.
            old_path = root / "usr/local/libexec/geocities/geo49_mounts.py"
            old_path.parent.mkdir(parents=True)
            old_path.write_text("old utility\n")
            os.chmod(old_path, 0o640)
            result = geo_install.install(args)
            self.assertEqual(result["result"], "PASS")
            self.assertFalse(result["production"])
            self.assertIsNotNone(result["backup_id"])
            self.assertIn("/usr/local/libexec/geocities/geo49_mounts.py", result["changed"])
            first_backup = result["backup_id"]
            unit = (root / "etc/systemd/system/geocities-opencode.service").read_text()
            self.assertIn("ExecStart=/home/geocities/.opencode/bin/opencode serve --service --hostname 127.0.0.1 --port 49374", unit)
            self.assertIn("Requires=geocities-research-mounts.service", unit)
            self.assertIn("BindsTo=geocities-research-mounts.service", unit)
            self.assertIn("RequiresMountsFor=/srv/geocities", unit)
            self.assertIn("Restart=on-failure", unit)
            self.assertNotIn("@", unit.replace("Documentation", ""))
            mounts_unit = (root / "etc/systemd/system/geocities-research-mounts.service").read_text()
            self.assertIn(" --inventory /etc/geocities/research-mounts.tsv ", mounts_unit)
            self.assertIn("RemainAfterExit=yes", mounts_unit)
            installed_inventory = (root / "etc/geocities/research-mounts.tsv").read_text()
            self.assertIn(mounts.INVENTORY_MARKER, installed_inventory)
            self.assertEqual(len(installed_inventory.strip().splitlines()), 3)
            self.assertEqual(os.stat(root / "etc/geocities/research-mounts.tsv").st_mode & 0o777, 0o640)
            self.assertEqual(os.stat(old_path).st_mode & 0o777, 0o755)
            state = json.loads((root / "var/lib/geocities/geo49/install-state.json").read_text())
            self.assertEqual(state["backup_id"], first_backup)
            again = geo_install.install(args)
            self.assertEqual(again["result"], "PASS")
            self.assertEqual(again["changed"], [])
            self.assertEqual(len(again["unchanged"]), 8)
            rolled = geo_install.rollback(args, first_backup)
            self.assertEqual(rolled["result"], "PASS")
            self.assertEqual(rolled["restored"], 1)
            self.assertEqual(rolled["removed"], 7)
            self.assertEqual(old_path.read_text(), "old utility\n")
            self.assertEqual(os.stat(old_path).st_mode & 0o777, 0o640)
            self.assertFalse((root / "etc/systemd/system/geocities-opencode.service").exists())
            self.assertFalse((root / "etc/geocities/research-mounts.tsv").exists())
            self.assertFalse((root / "var/lib/geocities/geo49/install-state.json").exists())

    def test_installer_direct_mode_renders_direct_preflight_without_mount_dependency(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sources = base / "sources"; sources.mkdir()
            (sources / "Alpha").mkdir(); (sources / "Beta").mkdir()
            target_root = base / "target"
            inventory = write_inventory(base / "inventory.tsv", [
                ("Alpha", str(sources / "Alpha"), str(target_root / "Alpha")),
                ("Beta", str(sources / "Beta"), str(target_root / "Beta")),
            ])
            args = install_args(base / "stage", inventory, sources, target_root, dry_run=True)
            args.research_mode = "direct"
            plan, _ = geo_install.build_install_plan(args)
            unit = plan["/etc/systemd/system/geocities-opencode.service"]["bytes"].decode()
            self.assertNotIn("Requires=geocities-research-mounts.service", unit)
            self.assertNotIn("BindsTo=geocities-research-mounts.service", unit)
            self.assertIn("--research-mode direct --direct-source-root /srv/geocities/sources/research", unit)
            self.assertIn("After=network.target", unit)

    def test_production_install_requires_root_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sources = base / "sources"; sources.mkdir()
            (sources / "Alpha").mkdir(); (sources / "Beta").mkdir()
            target_root = base / "target"
            inventory = write_inventory(base / "inventory.tsv", [
                ("Alpha", str(sources / "Alpha"), str(target_root / "Alpha")),
                ("Beta", str(sources / "Beta"), str(target_root / "Beta")),
            ])
            args = install_args(Path("/"), inventory, sources, target_root, dry_run=False)
            if os.geteuid() == 0:
                self.skipTest("non-root refusal test requires unprivileged account")
            target = Path("/etc/geocities/research-mounts.tsv")
            before = None
            try:
                st = target.stat()
                before = (st.st_ino, st.st_size, st.st_mode, st.st_mtime_ns)
            except FileNotFoundError:
                pass
            with self.assertRaises(geo_install.InstallError):
                geo_install.install(args)
            if before is None:
                self.assertFalse(target.exists())
            else:
                st = target.stat()
                self.assertEqual((st.st_ino, st.st_size, st.st_mode, st.st_mtime_ns), before)


if __name__ == "__main__":
    unittest.main()
