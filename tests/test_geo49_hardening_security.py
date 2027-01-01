"""GEO49.1 hardening tests: mount ownership, storage identity, transactional install/release."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

from geocities_rebuild.geo49 import install as geo_install
from geocities_rebuild.geo49 import mounts
from geocities_rebuild.geo49 import preflight

REPO = Path(__file__).resolve().parents[1]
SYNTH_UUID = "00000000-0000-4000-8000-000000000001"


def result(code=0, stdout="", stderr=""):
    return types.SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)


def mount_line(mountpoint, source, *, fstype="fuse.bindfs",
               options="ro,nosuid,nodev,noexec,relatime",
               super_options="rw,nosuid,nodev,exec,relatime", major_minor="0:1"):
    return f"1 0 {major_minor} / {mountpoint} {options} - {fstype} {source} {super_options}\n"


def write_inventory(path, entries, marker=mounts.INVENTORY_MARKER):
    lines = [marker]
    lines.extend(f"{name}\t{source}\t{target}" for name, source, target in entries)
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(path, 0o640)
    return Path(path)


class FakeSystemd:
    def __init__(self, states=None):
        self.states = {
            "geocities-research-mounts.service": copy.deepcopy(
                {"LoadState": "not-found", "ActiveState": "inactive", "UnitFileState": "not-found"}),
            "geocities-opencode.service": copy.deepcopy(
                {"LoadState": "not-found", "ActiveState": "inactive", "UnitFileState": "not-found"}),
        }
        for unit, state in (states or {}).items():
            self.states[unit].update(state)
        self.calls = []
        self.fail_verify = False
        self.fail_enable = False
        self.fail_disable = False
        self.fail_start = set()
        self.fail_stop = set()
        self.findmnt_output = (
            f"{SYNTH_UUID} /dev/mapper/geocities-data ext4 rw,nosuid,nodev,noexec,relatime\n")

    def __call__(self, argv, **kwargs):
        self.calls.append(tuple(argv))
        if argv[0] == "findmnt":
            return result(0, self.findmnt_output)
        if argv[0] == "systemd-analyze":
            return result(1 if self.fail_verify else 0, "", "verify failed" if self.fail_verify else "")
        if argv[0] == "systemctl":
            command = argv[1]
            if command == "show":
                unit = argv[-1]
                state = self.states.get(unit, {"LoadState": "not-found",
                                               "ActiveState": "inactive",
                                               "UnitFileState": "not-found"})
                return result(0, "".join(f"{key}={value}\n" for key, value in state.items()))
            if command == "daemon-reload":
                return result(0)
            if command in ("is-active", "is-enabled"):
                unit = argv[2]
                state = self.states.get(unit, {"LoadState": "not-found",
                                               "ActiveState": "inactive",
                                               "UnitFileState": "not-found"})
                if command == "is-active":
                    value = state["ActiveState"]
                    return result(0 if value == "active" else 3, value + "\n")
                value = state["UnitFileState"]
                return result(0 if value in ("enabled", "static", "indirect", "generated") else 1,
                              value + "\n")
            if command == "enable":
                if self.fail_enable:
                    return result(1, "", "enable failed")
                for unit in argv[2:]:
                    self.states.setdefault(unit, {}).update(
                        {"LoadState": "loaded", "UnitFileState": "enabled"})
                return result(0)
            if command == "disable":
                if self.fail_disable:
                    return result(1, "", "disable failed")
                for unit in argv[2:]:
                    self.states.setdefault(unit, {}).update({"UnitFileState": "disabled"})
                return result(0)
            if command == "start":
                unit = argv[2]
                if unit in self.fail_start:
                    return result(1, "", "start failed")
                self.states.setdefault(unit, {}).update(
                    {"LoadState": "loaded", "ActiveState": "active"})
                return result(0)
            if command == "stop":
                unit = argv[2]
                if unit in self.fail_stop:
                    return result(1, "", "stop failed")
                self.states.setdefault(unit, {}).update({"ActiveState": "inactive"})
                return result(0)
        raise AssertionError("Unexpected command: " + repr(argv))


class Geo49HardeningSecurityTests(unittest.TestCase):
    def _entries_fixture(self, base, count=2):
        sources = base / "sources"; sources.mkdir()
        target_root = base / "target"
        records = []
        for index in range(count):
            name = ("Alpha", "Beta", "Gamma")[index]
            (sources / name).mkdir()
            records.append((name, str(sources / name), str(target_root / name)))
        inventory = write_inventory(base / "inventory.tsv", records)
        entries = mounts.load_inventory(inventory, expected_count=count,
                                        source_root=str(sources),
                                        target_root=str(target_root))
        mountinfo = base / "mountinfo"; mountinfo.write_text("")
        return entries, mountinfo

    def _runner(self, mountinfo, active):
        def runner(argv, **kwargs):
            if argv[0] == "/usr/bin/bindfs":
                active[argv[-1]] = argv[-2]
            elif argv[0] == "/usr/bin/umount":
                active.pop(argv[-1], None)
            else:
                return result(1, "", "bad")
            mountinfo.write_text("".join(
                mount_line(point, src) for point, src in sorted(active.items())))
            return result(0)
        return runner

    def test_manual_mounts_are_distinguished_and_left_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            entries, mountinfo = self._entries_fixture(base)
            active = {entries[0]["target"]: entries[0]["source"]}
            mountinfo.write_text(mount_line(entries[0]["target"], entries[0]["source"]))
            runner = self._runner(mountinfo, active)
            applied = mounts.apply_mounts(entries, mountinfo_path=mountinfo,
                                          runner=runner, sleep=lambda _: None,
                                          attempts=2, geocities_gid=0)
            self.assertEqual(applied["preexisting"], 1)
            self.assertEqual(applied["applied"], 1)
            self.assertEqual(applied["already_owned"], 0)
            state = json.loads((Path(entries[0]["target"]).parent /
                                mounts.DEFAULT_STATE_FILENAME).read_text())
            self.assertEqual([item["name"] for item in state["owned"]], ["Beta"])
            stopped = mounts.stop_mounts(entries, mountinfo_path=mountinfo, runner=runner,
                                         sleep=lambda _: None, attempts=2)
            self.assertEqual(stopped["unmounted"], 1)
            self.assertEqual(stopped["left_preexisting"], 1)
            self.assertIn(entries[0]["target"], active)
            self.assertNotIn(entries[1]["target"], active)

    def test_nested_mounts_symlinks_ownership_and_partial_rollback_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            entries, mountinfo = self._entries_fixture(base)
            # Nested target mount is rejected by verification and apply.
            nested = mount_line(entries[0]["target"], entries[0]["source"])
            nested += mount_line(entries[0]["target"] + "/nested", "/somewhere",
                                 fstype="tmpfs", options="rw")
            mountinfo.write_text(nested)
            failures = mounts.verify_entries(entries, mountinfo)
            reasons = {item["name"]: item["reason"] for item in failures}
            self.assertEqual(reasons.get("Alpha"), "nested-target-mount")
            with self.assertRaises(mounts.Geo49Error):
                mounts.apply_mounts(entries, mountinfo_path=mountinfo, runner=lambda *a, **k: result(0),
                                    sleep=lambda _: None, attempts=1, geocities_gid=0)
            # Symlinked ancestor of target root rejected.
            real = base / "real"; real.mkdir()
            link = base / "link"; link.symlink_to(real)
            link_entries = [dict(entry, target=str(link / entry["name"])) for entry in entries]
            mountinfo.write_text("")
            with self.assertRaises(mounts.Geo49Error):
                mounts.apply_mounts(link_entries, mountinfo_path=mountinfo,
                                    runner=self._runner(mountinfo, {}), sleep=lambda _: None,
                                    attempts=1, geocities_gid=0, state_path=str(link / ".state"))
            # Target directory ownership/group-write rejected when checking as root.
            owned_dir = base / "owned"; owned_dir.mkdir(mode=0o755)
            with mock.patch("geocities_rebuild.geo49.mounts.os.geteuid", return_value=0):
                with mock.patch("geocities_rebuild.geo49.mounts.os.lstat",
                                return_value=types.SimpleNamespace(
                                    st_mode=0o40755, st_uid=1000, st_gid=0)):
                    with self.assertRaises(mounts.Geo49Error):
                        mounts._check_root_directory(owned_dir, 0)
            with mock.patch("geocities_rebuild.geo49.mounts.os.geteuid", return_value=0):
                with mock.patch("geocities_rebuild.geo49.mounts.os.lstat",
                                return_value=types.SimpleNamespace(
                                    st_mode=0o40777, st_uid=0, st_gid=0)):
                    with self.assertRaises(mounts.Geo49Error):
                        mounts._check_root_directory(owned_dir, 0)
            # Partial rollback failure retains owned state for retry.
            mountinfo.write_text("")
            active = {}
            unmount_fails = set()
            def runner(argv, **kwargs):
                if argv[0] == "/usr/bin/bindfs":
                    if argv[-1].endswith("Beta"):
                        return result(0)  # silently does not mount
                    active[argv[-1]] = argv[-2]
                    mountinfo.write_text("".join(mount_line(p, s) for p, s in active.items()))
                    return result(0)
                if argv[0] == "/usr/bin/umount":
                    if argv[-1] in unmount_fails:
                        return result(1)
                    active.pop(argv[-1], None)
                    mountinfo.write_text("".join(mount_line(p, s) for p, s in active.items()))
                    return result(0)
                return result(1)
            unmount_fails.add(entries[0]["target"])
            with self.assertRaises(mounts.Geo49RollbackError):
                mounts.apply_mounts(entries, mountinfo_path=mountinfo, runner=runner,
                                    sleep=lambda _: None, attempts=1, geocities_gid=0)
            state = json.loads((Path(entries[0]["target"]).parent /
                                mounts.DEFAULT_STATE_FILENAME).read_text())
            self.assertIn("Alpha", [item["name"] for item in state["owned"]])
            unmount_fails.clear()
            stopped = mounts.stop_mounts(entries, mountinfo_path=mountinfo, runner=runner,
                                         sleep=lambda _: None, attempts=1)
            self.assertEqual(stopped["unmounted"], 1)

    def test_directory_replacement_during_mount_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            entries, mountinfo = self._entries_fixture(base, count=1)
            def runner(argv, **kwargs):
                if argv[0] == "/usr/bin/bindfs":
                    target = Path(argv[-1])
                    target.rmdir()
                    target.symlink_to(base)
                    mountinfo.write_text(mount_line(str(target), argv[-2]))
                    return result(0)
                if argv[0] == "/usr/bin/umount":
                    return result(0)
                return result(1)
            with self.assertRaises(mounts.Geo49Error):
                mounts.apply_mounts(entries, mountinfo_path=mountinfo, runner=runner,
                                    sleep=lambda _: None, attempts=1, geocities_gid=0)

    def _preflight_fixture(self, base):
        sources = base / "sources"; sources.mkdir()
        (sources / "Alpha").mkdir(); (sources / "Beta").mkdir()
        target_root = base / "target"
        entries = [dict(name=name, source=str(sources / name),
                        target=str(target_root / name)) for name in ("Alpha", "Beta")]
        inventory = write_inventory(base / "inventory.tsv", [
            (entry["name"], entry["source"], entry["target"]) for entry in entries])
        srv = base / "srv"; srv.mkdir()
        (srv / "sources").mkdir(mode=0o500)
        (srv / "work").mkdir(mode=0o700)
        (srv / "preservation").mkdir(mode=0o000)
        home = base / "home"; home.mkdir()
        workdir = home / "repo"; workdir.mkdir()
        binary = home / "opencode"; binary.write_text("#!/bin/sh\n"); binary.chmod(0o755)
        config = home / ".config/opencode"; config.mkdir(parents=True, mode=0o700)
        data = home / ".local/share/opencode"; data.mkdir(parents=True, mode=0o700)
        state = home / ".local/state/opencode"; state.mkdir(parents=True, mode=0o700)
        for path in (config / "service.json", state / "service.json", data / "opencode.db"):
            path.write_text("{}"); os.chmod(path, 0o600)
        mountinfo = base / "mountinfo"
        mountinfo.write_text(
            "".join(mount_line(entry["target"], entry["source"], options="ro,nosuid,nodev,noexec")
                    for entry in entries) +
            mount_line(str(srv), "/dev/mapper/geocities-data", fstype="ext4",
                       options="rw,nosuid,nodev,noexec,relatime"))
        identity = base / "storage-identity.json"
        identity.write_text(json.dumps(dict(version=1, mountpoint=str(srv),
                                            source="/dev/mapper/geocities-data",
                                            fstype="ext4", uuid=SYNTH_UUID,
                                            options=["rw", "nosuid", "nodev", "noexec"])) + "\n")
        os.chmod(identity, 0o644)
        real_uid = os.geteuid()
        def mode_access(path, mode):
            info = os.stat(path)
            bits = info.st_mode
            grant = (bits >> 6) & 7 if info.st_uid == real_uid else bits & 7
            return (grant & (mode & 7)) == (mode & 7) if mode & 7 else True
        return dict(inventory=inventory, expected_count=2, source_root=str(sources),
                    target_root=str(target_root), mountinfo_path=mountinfo,
                    srv_root=str(srv), home=str(home), workdir=str(workdir),
                    opencode_bin=str(binary), config_dir=str(config), data_dir=str(data),
                    state_dir=str(state), storage_identity=str(identity),
                    uuid_device_numbers=lambda _uuid: (0, 1),
                    srv_device_numbers=lambda _path: (0, 1),
                    effective_uid=1000 if real_uid == 0 else real_uid,
                    current_user="geocities", owner_uid=real_uid, access=mode_access)

    def test_storage_identity_and_direct_tree_hardening(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            kwargs = self._preflight_fixture(base)
            self.assertEqual(preflight.run_preflight(**kwargs)["result"], "PASS")
            # Wrong filesystem UUID device, wrong mount source, absent mount, wrong options.
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**dict(kwargs, uuid_device_numbers=lambda _: (0, 2)))
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**dict(kwargs, srv_device_numbers=lambda _: (0, 2)))
            missing_mount = base / "no-srv-mount"
            missing_mount.write_text("")
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**dict(kwargs, mountinfo_path=missing_mount))
            bad_source = base / "bad-source-mount"
            bad_source.write_text(kwargs["mountinfo_path"].read_text().replace(
                "/dev/mapper/geocities-data", "/dev/mapper/other"))
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**dict(kwargs, mountinfo_path=bad_source))
            # Recursive direct-source protection.
            direct_root = base / "direct"; direct_root.mkdir()
            for name in ("Alpha", "Beta"):
                tree = direct_root / name; tree.mkdir(mode=0o700)
                (tree / "sub").mkdir(mode=0o700)
                (tree / "sub" / "file.txt").write_text("ok")
                os.chmod(tree / "sub" / "file.txt", 0o400)
                os.chmod(tree / "sub", 0o500)
            os.symlink("sub/file.txt", direct_root / "Alpha" / "link.txt")
            for name in ("Alpha", "Beta"):
                os.chmod(direct_root / name, 0o500)
            os.chmod(direct_root, 0o500)
            srv_only = base / "srv-only"
            srv_only.write_text(mount_line(kwargs["srv_root"], "/dev/mapper/geocities-data",
                                           fstype="ext4", options="rw,nosuid,nodev,noexec"))
            direct_kwargs = dict(kwargs, mountinfo_path=srv_only, research_mode="direct",
                                 direct_source_root=str(direct_root))
            result_direct = preflight.run_preflight(**direct_kwargs)
            self.assertEqual(result_direct["research_mode"], "direct")
            # Descendant write permission fails.
            os.chmod(direct_root / "Alpha/sub/file.txt", 0o600)
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**direct_kwargs)
            os.chmod(direct_root / "Alpha/sub/file.txt", 0o400)
            # Escaping symlink fails.
            os.chmod(direct_root, 0o700)
            os.chmod(direct_root / "Beta", 0o700)
            outside = base / "outside.txt"; outside.write_text("x")
            (direct_root / "Beta" / "escape").symlink_to(outside)
            os.chmod(direct_root / "Beta", 0o500)
            os.chmod(direct_root, 0o500)
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**direct_kwargs)
            os.chmod(direct_root, 0o700)
            os.chmod(direct_root / "Beta", 0o700)
            (direct_root / "Beta" / "escape").unlink()
            # A relative, internally resolving, non-cyclic historical dangling
            # symlink is permitted and counted; no historical link is changed.
            (direct_root / "Beta" / "historical-dangling").symlink_to("missing")
            os.chmod(direct_root / "Beta", 0o500)
            os.chmod(direct_root, 0o500)
            dangling_result = preflight.run_preflight(**direct_kwargs)
            self.assertEqual(dangling_result["result"], "PASS")
            self.assertEqual(dangling_result["research_dangling_symlinks_permitted"], 1)
            self.assertEqual(os.readlink(direct_root / "Beta" / "historical-dangling"),
                             "missing")
            os.chmod(direct_root, 0o700)
            os.chmod(direct_root / "Beta", 0o700)

    def test_runtime_metadata_optional_state_and_unsafe_existing_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            kwargs = self._preflight_fixture(base)
            config_service = Path(kwargs["config_dir"]) / "service.json"
            state_service = Path(kwargs["state_dir"]) / "service.json"
            database = Path(kwargs["data_dir"]) / "opencode.db"

            # Clean shutdown: OpenCode v2.7.0 removes runtime state service.json;
            # persistent config service.json and session database remain required.
            state_service.unlink()
            self.assertEqual(preflight.run_preflight(**kwargs)["result"], "PASS")

            config_service.unlink()
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**kwargs)
            config_service.write_text("{}", encoding="utf-8")
            os.chmod(config_service, 0o600)

            database.unlink()
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**kwargs)
            database.write_text("{}", encoding="utf-8")
            os.chmod(database, 0o600)

            # Present runtime state metadata still receives full validation.
            state_service.write_text("{}", encoding="utf-8")
            os.chmod(state_service, 0o600)
            self.assertEqual(preflight.run_preflight(**kwargs)["result"], "PASS")

            os.chmod(state_service, 0o644)
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**kwargs)
            state_service.unlink()

            target = base / "outside-state.json"
            target.write_text("{}", encoding="utf-8")
            os.chmod(target, 0o600)
            state_service.symlink_to(target)
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**kwargs)
            state_service.unlink()

            state_service.mkdir()
            with self.assertRaises(preflight.PreflightError):
                preflight.run_preflight(**kwargs)
            state_service.rmdir()

            # An existing metadata file on a different device is rejected.
            state_service.write_text("{}", encoding="utf-8")
            os.chmod(state_service, 0o600)
            with self.assertRaises(preflight.PreflightError):
                preflight._check_private_file(
                    str(state_service), "OpenCode service state metadata",
                    kwargs["owner_uid"], expected_device=os.stat(state_service).st_dev + 1)

            # Runtime metadata directory on a different device is rejected.
            real_stat = os.stat
            workdir = kwargs["workdir"]
            def mismatched_stat(path, *args, **call_kwargs):
                if os.fspath(path) == workdir:
                    original = real_stat(path, *args, **call_kwargs)
                    class Mismatch:
                        st_dev = original.st_dev + 1
                    return Mismatch()
                return real_stat(path, *args, **call_kwargs)
            with mock.patch.object(preflight.os, "stat", side_effect=mismatched_stat):
                with self.assertRaises(preflight.PreflightError):
                    preflight.check_runtime_metadata(
                        kwargs["home"], kwargs["workdir"], kwargs["opencode_bin"],
                        kwargs["config_dir"], kwargs["data_dir"], kwargs["state_dir"],
                        owner_uid=kwargs["owner_uid"], access=kwargs["access"])
            self.assertEqual(preflight.run_preflight(**kwargs)["result"], "PASS")

    def test_direct_dangling_symlink_policy_permits_verified_internal_and_rejects_unsafe(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            kwargs = self._preflight_fixture(base)
            direct_root = base / "direct"; direct_root.mkdir(mode=0o700)
            for name in ("Alpha", "Beta"):
                tree = direct_root / name; tree.mkdir(mode=0o700)
                (tree / "sub").mkdir(mode=0o700)
                (tree / "sub" / "file.txt").write_text("ok")
                os.chmod(tree / "sub" / "file.txt", 0o400)
                os.chmod(tree / "sub", 0o500)
            srv_only = base / "srv-only"
            srv_only.write_text(mount_line(kwargs["srv_root"], "/dev/mapper/geocities-data",
                                           fstype="ext4", options="rw,nosuid,nodev,noexec"))
            direct_kwargs = dict(kwargs, mountinfo_path=srv_only, research_mode="direct",
                                 direct_source_root=str(direct_root))

            def unlock(name):
                os.chmod(direct_root, 0o700)
                os.chmod(direct_root / name, 0o700)

            def lock():
                for name in ("Alpha", "Beta"):
                    os.chmod(direct_root / name, 0o500)
                os.chmod(direct_root, 0o500)

            try:
                # Safe historical dangling links: relative, internal, non-cyclic,
                # including a two-link internal dangling chain.
                (direct_root / "Alpha" / "historical-dangling").symlink_to("sub/absent/file")
                (direct_root / "Beta" / "nested-dangling").symlink_to("../Beta/absent")
                (direct_root / "Beta" / "chain-a").symlink_to("chain-b")
                (direct_root / "Beta" / "chain-b").symlink_to("absent")
                lock()
                result = preflight.run_preflight(**direct_kwargs)
                self.assertEqual(result["result"], "PASS")
                self.assertEqual(result["research_dangling_symlinks_permitted"], 4)
                self.assertEqual(os.readlink(direct_root / "Alpha" / "historical-dangling"),
                                 "sub/absent/file")
                self.assertEqual(os.readlink(direct_root / "Beta" / "nested-dangling"),
                                 "../Beta/absent")

                unsafe_links = [
                    ("Alpha", "escape-dangling", "../../outside-missing"),
                    ("Alpha", "absolute-dangling", "/nonexistent-geo49-target"),
                    ("Beta", "self-cycle", "self-cycle"),
                ]
                for tree_name, link_name, target in unsafe_links:
                    unlock(tree_name)
                    (direct_root / tree_name / link_name).symlink_to(target)
                    lock()
                    with self.assertRaises(preflight.PreflightError):
                        preflight.run_preflight(**direct_kwargs)
                    unlock(tree_name)
                    (direct_root / tree_name / link_name).unlink()

                # Two-node cycle must be rejected.
                unlock("Beta")
                (direct_root / "Beta" / "cycle-a").symlink_to("cycle-b")
                (direct_root / "Beta" / "cycle-b").symlink_to("cycle-a")
                lock()
                with self.assertRaises(preflight.PreflightError):
                    preflight.run_preflight(**direct_kwargs)
                unlock("Beta")
                (direct_root / "Beta" / "cycle-a").unlink()
                (direct_root / "Beta" / "cycle-b").unlink()

                # Existing symlink to a readable read-only internal file remains valid.
                unlock("Alpha")
                (direct_root / "Alpha" / "internal-file-link").symlink_to("sub/file.txt")
                lock()
                valid = preflight.run_preflight(**direct_kwargs)
                self.assertEqual(valid["research_dangling_symlinks_permitted"], 4)
            finally:
                os.chmod(direct_root, 0o700)
                for name in ("Alpha", "Beta"):
                    os.chmod(direct_root / name, 0o700)
                    os.chmod(direct_root / name / "sub", 0o700)

    def _install_args(self, root, inventory, sources, target_root, *, dry_run=False):
        return types.SimpleNamespace(
            inventory=str(inventory), expected_count=2, source_root=str(sources),
            target_root=str(target_root), research_mode="mounts",
            direct_source_root="/srv/geocities/sources/research",
            srv_root="/srv/geocities",
            storage_uuid=SYNTH_UUID, storage_source="/dev/mapper/geocities-data",
            storage_fstype="ext4", storage_options="rw,nosuid,nodev,noexec",
            home="/home/geocities", workdir="/home/geocities/GeoCities",
            opencode_bin="/home/geocities/.opencode/bin/opencode",
            config_dir="/home/geocities/.config/opencode",
            data_dir="/home/geocities/.local/share/opencode",
            state_dir="/home/geocities/.local/state/opencode",
            user="geocities", group="geocities", port=49374,
            bindfs="/usr/bin/bindfs", umount="/usr/bin/umount",
            root_prefix=str(root), dry_run=dry_run, enable=True,
            start_mounts=False, rollback=None, json=True, package_root=None)

    def _install_fixture(self, base):
        sources = base / "sources"; sources.mkdir()
        (sources / "Alpha").mkdir(); (sources / "Beta").mkdir()
        target_root = base / "target"
        inventory = write_inventory(base / "inventory.tsv", [
            ("Alpha", str(sources / "Alpha"), str(target_root / "Alpha")),
            ("Beta", str(sources / "Beta"), str(target_root / "Beta")),
        ])
        return self._install_args(base / "root", inventory, sources, target_root)

    def test_transactional_install_preserves_and_restores_service_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            args = self._install_fixture(base)
            fake = FakeSystemd({
                "geocities-research-mounts.service": {"LoadState": "loaded", "ActiveState": "inactive",
                                                       "UnitFileState": "disabled"},
                "geocities-opencode.service": {"LoadState": "loaded", "ActiveState": "active",
                                               "UnitFileState": "enabled"},
            })
            old_unit = Path(args.root_prefix) / "etc/systemd/system/geocities-opencode.service"
            old_unit.parent.mkdir(parents=True)
            old_unit.write_text("old unit\n")
            result_install = geo_install.install(
                args, production_override=True, require_root=False,
                enforce_package_owner=False, systemd_runner=fake)
            self.assertEqual(result_install["result"], "PASS")
            self.assertTrue(result_install["production"])
            self.assertEqual(fake.states["geocities-opencode.service"]["ActiveState"], "active")
            self.assertEqual(fake.states["geocities-research-mounts.service"]["UnitFileState"], "enabled")
            new_unit = old_unit.read_text()
            self.assertIn("BindsTo=srv-geocities.mount", new_unit)
            self.assertIn("-I -P -B", new_unit)
            self.assertIn("--storage-identity /etc/geocities/storage-identity.json", new_unit)
            self.assertIn("EnvironmentFile=-/etc/geocities/opencode.env", new_unit)
            backup = result_install["backup_id"]
            manifest = json.loads((Path(args.root_prefix) / "var/lib/geocities/geo49/backups" /
                                   backup / "manifest.json").read_text())
            self.assertEqual(manifest["unit_states"]["geocities-opencode.service"]["ActiveState"], "active")
            fake.calls.clear()
            rolled = geo_install.rollback(
                args, backup, production_override=True, require_root=False,
                systemd_runner=fake)
            self.assertEqual(rolled["result"], "PASS")
            self.assertEqual(old_unit.read_text(), "old unit\n")
            self.assertEqual(fake.states["geocities-opencode.service"]["ActiveState"], "active")
            self.assertEqual(fake.states["geocities-opencode.service"]["UnitFileState"], "enabled")
            self.assertEqual(fake.states["geocities-research-mounts.service"]["ActiveState"], "inactive")
            self.assertEqual(fake.states["geocities-research-mounts.service"]["UnitFileState"], "disabled")
            # Pre-existing active OpenCode was never stopped/interrupted by rollback.
            self.assertFalse(any(call[:2] == ("systemctl", "stop") and
                                 call[2] == "geocities-opencode.service" for call in fake.calls))
            self.assertTrue(any(call[:2] == ("systemctl", "disable") and
                                call[2] == "geocities-research-mounts.service" for call in fake.calls))

    def test_install_failure_before_live_changes_and_rollback_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            args = self._install_fixture(base)
            old_unit = Path(args.root_prefix) / "etc/systemd/system/geocities-opencode.service"
            old_unit.parent.mkdir(parents=True)
            old_unit.write_text("old unit\n")
            fake = FakeSystemd()
            fake.fail_verify = True
            with self.assertRaises(geo_install.InstallError):
                geo_install.install(args, production_override=True, require_root=False,
                                    enforce_package_owner=False, systemd_runner=fake)
            self.assertEqual(old_unit.read_text(), "old unit\n")
            self.assertFalse((Path(args.root_prefix) / "etc/geocities/research-mounts.tsv").exists())
            fake.fail_verify = False
            installed = geo_install.install(
                args, production_override=True, require_root=False,
                enforce_package_owner=False, systemd_runner=fake)
            backup = installed["backup_id"]
            backup_root = Path(args.root_prefix) / "var/lib/geocities/geo49/backups" / backup
            backup_object = next((backup_root / "files").rglob("*"))
            while backup_object.is_dir():
                backup_object = next(backup_object.iterdir())
            backup_object.write_bytes(b"corrupted")
            fake.calls.clear()
            with self.assertRaises(geo_install.InstallError):
                geo_install.rollback(args, backup, production_override=True,
                                     require_root=False, systemd_runner=fake)
            self.assertEqual(fake.calls, [])
            self.assertIn("BindsTo=srv-geocities.mount", old_unit.read_text())

    def test_install_enable_failure_rolls_back_and_rollback_stop_disable_failures_abort(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            args = self._install_fixture(base)
            fake = FakeSystemd()
            fake.fail_enable = True
            with self.assertRaises(geo_install.InstallError):
                geo_install.install(args, production_override=True, require_root=False,
                                    enforce_package_owner=False, systemd_runner=fake)
            self.assertFalse((Path(args.root_prefix) / "etc/geocities/research-mounts.tsv").exists())
            fake = FakeSystemd({
                "geocities-opencode.service": {"LoadState": "loaded", "ActiveState": "inactive",
                                               "UnitFileState": "enabled"}})
            installed = geo_install.install(
                args, production_override=True, require_root=False,
                enforce_package_owner=False, systemd_runner=fake)
            unit_path = Path(args.root_prefix) / "etc/systemd/system/geocities-opencode.service"
            new_unit = unit_path.read_text()
            fake.calls.clear()
            # A unit started newly by the install would require successful stop on rollback.
            fake.states["geocities-opencode.service"]["ActiveState"] = "active"
            fake.fail_stop.add("geocities-opencode.service")
            with self.assertRaises(geo_install.InstallError):
                geo_install.rollback(args, installed["backup_id"], production_override=True,
                                     require_root=False, systemd_runner=fake)
            self.assertEqual(unit_path.read_text(), new_unit)
            fake.fail_stop.clear()
            fake.states["geocities-opencode.service"]["ActiveState"] = "inactive"
            # Disable failure also aborts before file restoration.
            fake.fail_disable = True
            fake.calls.clear()
            with self.assertRaises(geo_install.InstallError):
                geo_install.rollback(args, installed["backup_id"], production_override=True,
                                     require_root=False, systemd_runner=fake)
            self.assertEqual(unit_path.read_text(), new_unit)

    def test_release_package_manifest_import_isolation_and_installed_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            release_root = base / "release"
            built = subprocess.run([sys.executable, str(REPO / "deploy/geo49/build_release.py"),
                                    "--output-root", str(release_root)],
                                   capture_output=True, text=True, cwd=REPO)
            self.assertEqual(built.returncode, 0, built.stderr)
            package = release_root / f"geo49-{geo_install.GEO49_VERSION}"
            manifest = geo_install.verify_package_manifest(package)
            self.assertIn("lib/geo49_install.py", manifest["files"])
            self.assertIn("docs/GEO49-SECURITY-REVIEW.md", manifest["files"])
            # Tampering and symlink replacement fail manifest verification.
            tampered = base / "tampered"
            shutil.copytree(package, tampered, symlinks=True)
            (tampered / "VERSION").write_text("tampered\n")
            with self.assertRaises(geo_install.InstallError):
                geo_install.verify_package_manifest(tampered)
            symlinked = base / "symlinked"
            shutil.copytree(package, symlinked, symlinks=True)
            (symlinked / "VERSION").unlink()
            (symlinked / "VERSION").symlink_to("/etc/passwd")
            with self.assertRaises(geo_install.InstallError):
                geo_install.verify_package_manifest(symlinked)
            # Agent-writable checkout is not accepted as production package root.
            with self.assertRaises(geo_install.InstallError):
                geo_install.verify_root_controlled_package(package)
            with self.assertRaises(geo_install.InstallError):
                geo_install.resolve_package_sources(REPO, production=True)
            # Malicious cwd/PYTHONPATH modules must not be imported.
            malicious = base / "malicious"; malicious.mkdir()
            marker = base / "pwned"
            for name in ("geo49_install.py", "geo49_mounts.py", "hashlib.py"):
                (malicious / name).write_text(
                    f"open({str(marker)!r}, 'w').write('pwned')\n")
            env = dict(os.environ, PYTHONPATH=str(malicious))
            run = subprocess.run([sys.executable, "-I", "-P", "-B", str(package / "install.py"), "--help"],
                                 cwd=malicious, env=env, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertFalse(marker.exists())
            run2 = subprocess.run([sys.executable, "-P", "-B", str(package / "install.py"), "--help"],
                                  cwd=malicious, env=env, capture_output=True, text=True)
            self.assertEqual(run2.returncode, 0, run2.stderr)
            self.assertFalse(marker.exists())
            # Installed scripts can restore from root-owned staging copy without repo checkout.
            args = self._install_fixture(base)
            old_unit = Path(args.root_prefix) / "etc/systemd/system/geocities-opencode.service"
            old_unit.parent.mkdir(parents=True)
            old_unit.write_text("old unit\n")
            mismatched = self._install_args(base / "mismatch-root", args.inventory,
                                            Path(args.source_root), Path(args.target_root))
            mismatched.expected_manifest_sha256 = "0" * 64
            with self.assertRaisesRegex(geo_install.InstallError, "approved expected checksum"):
                geo_install.install(mismatched, package_root=package,
                                    production_override=True, require_root=False,
                                    enforce_package_owner=False,
                                    systemd_runner=FakeSystemd())
            self.assertFalse((base / "mismatch-root").exists())
            installed = geo_install.install(
                args, package_root=package, production_override=False,
                enforce_package_owner=False)
            installed_script = (Path(args.root_prefix) /
                                "usr/local/libexec/geocities/geo49_install.py")
            fake = FakeSystemd()
            roll = subprocess.run(
                [sys.executable, "-I", "-P", "-B", str(installed_script),
                 "--root-prefix", str(args.root_prefix), "--rollback", installed["backup_id"]],
                cwd=malicious, env=env, capture_output=True, text=True)
            self.assertEqual(roll.returncode, 0, roll.stderr)
            self.assertEqual(old_unit.read_text(), "old unit\n")
            self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
