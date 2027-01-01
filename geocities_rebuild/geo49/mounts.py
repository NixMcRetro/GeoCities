"""GEO49 read-only research mount inventory, application, verification and stop.

The production utility is installed root-owned and is called by systemd. It
recreates the exact existing bindfs read-only presentation for entries listed
in an explicit inventory file. It never creates or copies source data, never
removes source data, and never unmounts a mount it did not verify as matching
the inventory entry. All testable functions accept explicit paths and runner
injection so synthetic tests do not need root or FUSE.
"""

import argparse
import grp
import json
import os
import posixpath
import re
import stat
import subprocess
import sys
import time
from pathlib import Path

INVENTORY_MARKER = "# geo49-research-mounts-v1"
DEFAULT_EXPECTED_COUNT = 32
DEFAULT_SOURCE_ROOT = "/home/n100"
DEFAULT_TARGET_ROOT = "/run/geocities-research"
DEFAULT_BINDFS = "/usr/bin/bindfs"
DEFAULT_UMOUNT = "/usr/bin/umount"
DEFAULT_MOUNTINFO = "/proc/self/mountinfo"
NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
# Matches the observed manual restoration command exactly.
BINDFS_OPTIONS = ("-r", "-u", "geocities", "-g", "geocities",
                  "-p", "0000:u+rD", "--xattr-none", "-o",
                  "nodev,nosuid,noexec")


class Geo49Error(Exception):
    """Fail-closed configuration, verification or mount error."""


def _unescape_mountinfo(value):
    def sub(match):
        return chr(int(match.group(1), 8))
    return re.sub(r"\\([0-7]{3})", sub, value)


def read_mountinfo(path):
    """Parse mountinfo into {mountpoint: [Mount, ...]}."""
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="surrogateescape").splitlines()
    except OSError as error:
        raise Geo49Error(f"Cannot read mountinfo: {type(error).__name__}") from error
    mounts = {}
    for line in lines:
        fields = line.split(" ")
        if len(fields) < 10:
            continue
        try:
            separator = fields.index("-")
        except ValueError:
            continue
        if separator + 3 >= len(fields):
            continue
        mountpoint = _unescape_mountinfo(fields[4])
        fstype = fields[separator + 1]
        source = _unescape_mountinfo(fields[separator + 2])
        options = fields[5].split(",")
        super_options = fields[separator + 3].split(",")
        mounts.setdefault(mountpoint, []).append(dict(
            mountpoint=mountpoint, fstype=fstype, source=source,
            options=options, super_options=super_options))
    return mounts


def _validate_absolute_path(value, label):
    if (not isinstance(value, str) or not value or "\x00" in value or
            any(character.isspace() for character in value)):
        raise Geo49Error(f"Invalid {label} path")
    if not value.startswith("/") or posixpath.normpath(value) != value:
        raise Geo49Error(f"Non-canonical absolute {label} path")
    if value == "/" or ".." in value.split("/"):
        raise Geo49Error(f"Unsafe {label} path")
    return value


def load_inventory(path, *, expected_count=DEFAULT_EXPECTED_COUNT,
                   source_root=None, target_root=None):
    """Load and strictly validate an explicit root-owned inventory file."""
    inventory_path = Path(path)
    try:
        info = os.lstat(inventory_path)
    except OSError as error:
        raise Geo49Error(f"Cannot stat inventory: {type(error).__name__}") from error
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise Geo49Error("Inventory must be a regular non-symlink file")
    if info.st_mode & 0o022:
        raise Geo49Error("Inventory must not be group- or world-writable")
    try:
        text = inventory_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        raise Geo49Error("Cannot read inventory as UTF-8") from error
    if source_root is not None:
        source_root = _validate_absolute_path(source_root, "source-root")
    if target_root is not None:
        target_root = _validate_absolute_path(target_root, "target-root")
    entries = []
    marker_seen = False
    names, sources, targets = set(), set(), set()
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip("\r")
        if not line.strip():
            continue
        if line.startswith("#"):
            if line == INVENTORY_MARKER:
                marker_seen = True
            continue
        if not marker_seen:
            raise Geo49Error(f"Inventory marker missing before line {number}")
        fields = line.split("\t")
        if len(fields) != 3:
            raise Geo49Error(f"Expected 3 tab-separated fields at line {number}")
        name, source, target = fields
        if not NAME_RE.fullmatch(name) or name in (".", ".."):
            raise Geo49Error(f"Unsafe inventory name at line {number}")
        source = _validate_absolute_path(source, "source")
        target = _validate_absolute_path(target, "target")
        if source_root is not None and posixpath.dirname(source) != source_root:
            raise Geo49Error(f"Source outside explicit source root at line {number}")
        if target_root is not None:
            expected_target = posixpath.join(target_root, name)
            if target != expected_target:
                raise Geo49Error(f"Target does not match target root/name at line {number}")
        if name in names or source in sources or target in targets:
            raise Geo49Error(f"Duplicate inventory entry at line {number}")
        names.add(name); sources.add(source); targets.add(target)
        entries.append(dict(name=name, source=source, target=target))
    if not marker_seen:
        raise Geo49Error("Inventory marker missing")
    if expected_count is not None and len(entries) != expected_count:
        raise Geo49Error(f"Expected {expected_count} inventory entries, found {len(entries)}")
    if not entries:
        raise Geo49Error("Inventory has no entries")
    return entries


def bindfs_argv(entry, bindfs=DEFAULT_BINDFS):
    return [bindfs, *BINDFS_OPTIONS, entry["source"], entry["target"]]


def _mount_matches(entry, mount):
    if mount["fstype"] != "fuse.bindfs":
        return False
    if mount["source"] != entry["source"] or mount["mountpoint"] != entry["target"]:
        return False
    options = set(mount["options"])
    return "ro" in options and not ("rw" in options) and {
        "nosuid", "nodev", "noexec"} <= options


def verify_entries(entries, mountinfo_path=DEFAULT_MOUNTINFO):
    mounts = read_mountinfo(mountinfo_path)
    failures = []
    for entry in entries:
        present = mounts.get(entry["target"], [])
        matching = [mount for mount in present if _mount_matches(entry, mount)]
        if len(present) == 1 and len(matching) == 1:
            continue
        if not present:
            failures.append(dict(name=entry["name"], reason="absent"))
        elif len(matching) == 1 and len(present) != 1:
            failures.append(dict(name=entry["name"], reason="stacked-mount"))
        elif len(matching) != 1:
            failures.append(dict(name=entry["name"], reason="source-or-options-mismatch"))
        else:
            failures.append(dict(name=entry["name"], reason="unexpected-mount"))
    return failures


def _target_gid(group, supplied_gid):
    if supplied_gid is not None:
        return supplied_gid
    try:
        return grp.getgrnam(group).gr_gid
    except KeyError as error:
        raise Geo49Error("Required geocities group missing") from error


def _ensure_target_parent(target_root, geocities_gid=None):
    root_path = Path(target_root)
    if root_path.is_symlink():
        raise Geo49Error("Target root must not be a symlink")
    if not root_path.exists():
        root_path.mkdir(mode=0o750, parents=False)
    if not root_path.is_dir():
        raise Geo49Error("Target root is not a directory")
    if os.geteuid() == 0:
        os.chown(root_path, 0, _target_gid("geocities", geocities_gid))
        os.chmod(root_path, 0o750)


def _prepare_target_dir(entry, geocities_gid=None):
    target = Path(entry["target"])
    if target.is_symlink():
        raise Geo49Error(f"Mountpoint is a symlink: {entry['name']}")
    if target.exists():
        if not target.is_dir():
            raise Geo49Error(f"Mountpoint is not a directory: {entry['name']}")
        return
    target.mkdir(mode=0o750)
    if os.geteuid() == 0:
        os.chown(target, 0, _target_gid("geocities", geocities_gid))
        os.chmod(target, 0o750)


def _validate_source(entry):
    source = Path(entry["source"])
    try:
        info = os.lstat(source)
    except OSError as error:
        raise Geo49Error(f"Missing source for {entry['name']}") from error
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise Geo49Error(f"Source is not a real directory for {entry['name']}")
    if not os.access(source, os.R_OK | os.X_OK):
        raise Geo49Error(f"Source unreadable for {entry['name']}")


def _run(argv, runner, timeout=30):
    try:
        return runner(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                      text=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError) as error:
        raise Geo49Error(f"Command failed to execute: {type(error).__name__}") from error


def _mounted(entry, mountinfo_path):
    mounts = read_mountinfo(mountinfo_path)
    present = mounts.get(entry["target"], [])
    return any(_mount_matches(entry, mount) for mount in present)


def _wait_for_mount(entry, mountinfo_path, sleep, attempts):
    for attempt in range(attempts):
        if _mounted(entry, mountinfo_path):
            return True
        if attempt + 1 < attempts:
            sleep(0.1)
    return False


def _unmount(entry, umount, runner, mountinfo_path, sleep, attempts):
    result = _run([umount, entry["target"]], runner)
    if result.returncode != 0:
        return False
    for attempt in range(attempts):
        mounts = read_mountinfo(mountinfo_path)
        if entry["target"] not in mounts:
            return True
        if attempt + 1 < attempts:
            sleep(0.1)
    return False


def apply_mounts(entries, *, mountinfo_path=DEFAULT_MOUNTINFO,
                 bindfs=DEFAULT_BINDFS, umount=DEFAULT_UMOUNT,
                 dry_run=False, runner=subprocess.run, sleep=time.sleep,
                 attempts=20, geocities_gid=None):
    mounts_before = read_mountinfo(mountinfo_path)
    planned = applied = skipped = 0
    newly_mounted = []
    try:
        target_roots = {posixpath.dirname(entry["target"]) for entry in entries}
        if len(target_roots) != 1:
            raise Geo49Error("Inventory entries must share one target root")
        target_root = target_roots.pop()
        if not dry_run:
            _ensure_target_parent(target_root, geocities_gid)
        elif Path(target_root).is_symlink():
            raise Geo49Error("Target root must not be a symlink")
        for entry in entries:
            present = mounts_before.get(entry["target"], [])
            if present:
                valid = [mount for mount in present if _mount_matches(entry, mount)]
                if len(present) == 1 and len(valid) == 1:
                    skipped += 1
                    continue
                raise Geo49Error(f"Conflicting existing mount at {entry['name']}")
            _validate_source(entry)
            if dry_run:
                planned += 1
                continue
            _prepare_target_dir(entry, geocities_gid)
            result = _run(bindfs_argv(entry, bindfs), runner)
            if result.returncode != 0:
                raise Geo49Error(f"bindfs failed for {entry['name']}")
            if not _wait_for_mount(entry, mountinfo_path, sleep, attempts):
                _unmount(entry, umount, runner, mountinfo_path, sleep, attempts)
                raise Geo49Error(f"Mount verification failed for {entry['name']}")
            newly_mounted.append(entry)
            applied += 1
        if not dry_run:
            failures = verify_entries(entries, mountinfo_path)
            if failures:
                raise Geo49Error(f"Post-apply verification failed: {failures[0]['reason']}")
        return dict(result="PASS", entries=len(entries), already_mounted=skipped,
                    applied=applied, planned=planned,
                    planned_or_applied=planned + applied, dry_run=bool(dry_run))
    except Exception:
        for entry in reversed(newly_mounted):
            _unmount(entry, umount, runner, mountinfo_path, sleep, attempts)
        raise


def stop_mounts(entries, *, mountinfo_path=DEFAULT_MOUNTINFO,
                umount=DEFAULT_UMOUNT, runner=subprocess.run, sleep=time.sleep,
                attempts=20):
    mounts = read_mountinfo(mountinfo_path)
    unmounted = absent = 0
    for entry in reversed(entries):
        present = mounts.get(entry["target"], [])
        if not present:
            absent += 1
            continue
        matching = [mount for mount in present if mount["fstype"] == "fuse.bindfs" and
                    mount["source"] == entry["source"] and mount["mountpoint"] == entry["target"]]
        if len(present) != 1 or len(matching) != 1:
            raise Geo49Error(f"Refusing to unmount unexpected mount at {entry['name']}")
        if not _unmount(entry, umount, runner, mountinfo_path, sleep, attempts):
            raise Geo49Error(f"Unmount failed or busy at {entry['name']}")
        unmounted += 1
    return dict(result="PASS", entries=len(entries), unmounted=unmounted, already_absent=absent)


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("apply", "verify", "stop"))
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--expected-count", type=int, default=DEFAULT_EXPECTED_COUNT)
    parser.add_argument("--source-root", default=DEFAULT_SOURCE_ROOT)
    parser.add_argument("--target-root", default=DEFAULT_TARGET_ROOT)
    parser.add_argument("--mountinfo", default=DEFAULT_MOUNTINFO)
    parser.add_argument("--bindfs", default=DEFAULT_BINDFS)
    parser.add_argument("--umount", default=DEFAULT_UMOUNT)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        entries = load_inventory(args.inventory, expected_count=args.expected_count,
                                 source_root=args.source_root,
                                 target_root=args.target_root)
        if args.command == "verify":
            failures = verify_entries(entries, args.mountinfo)
            if failures:
                raise Geo49Error(
                    f"Verification failed for {len(failures)} of {len(entries)} entries: " +
                    ", ".join(item["name"] + ":" + item["reason"] for item in failures[:8]))
            result = dict(result="PASS", entries=len(entries), verified=len(entries))
        elif args.command == "apply":
            result = apply_mounts(entries, mountinfo_path=args.mountinfo,
                                  bindfs=args.bindfs, umount=args.umount,
                                  dry_run=args.dry_run)
        else:
            result = stop_mounts(entries, mountinfo_path=args.mountinfo,
                                 umount=args.umount)
        print(json.dumps(result) if args.json else "GEO49_MOUNTS_" + result["result"])
        return 0
    except Geo49Error as error:
        print("GEO49_MOUNTS_FAIL " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
