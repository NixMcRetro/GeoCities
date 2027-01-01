"""GEO49 read-only research mount inventory, application, verification and stop.

Production invocation is root-owned and systemd-managed. The manager records
which mounts it created (owned state) separately from pre-existing/manual
mounts so stop/rollback never unmounts manually established mounts. All
state-changing paths fail closed and reject symlinked ancestors, unexpected
nested mounts, unsafe ownership and conflicting existing mounts.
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
DEFAULT_STATE_FILENAME = ".geo49-owned-mounts.json"
STATE_VERSION = 1
NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
# Matches the observed manual restoration command exactly.
BINDFS_OPTIONS = ("-r", "-u", "geocities", "-g", "geocities",
                  "-p", "0000:u+rD", "--xattr-none", "-o",
                  "nodev,nosuid,noexec")


class Geo49Error(Exception):
    """Fail-closed configuration, verification or mount error."""


class Geo49RollbackError(Geo49Error):
    """Mount operation failed and one or more rollback actions also failed."""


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
            mountpoint=mountpoint, major_minor=fields[2], fstype=fstype,
            source=source, options=options, super_options=super_options))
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


def _assert_real_ancestors(path, *, allow_missing_leaf=False):
    """Reject symlinks and non-directories in all existing path components."""
    target = Path(path)
    if not target.is_absolute():
        raise Geo49Error("Path must be absolute")
    parts = target.parts[1:]
    current = Path("/")
    for index, part in enumerate(parts):
        current = current / part
        leaf = index == len(parts) - 1
        try:
            info = os.lstat(current)
        except FileNotFoundError:
            if leaf and allow_missing_leaf:
                return
            raise Geo49Error("Missing path component")
        except OSError as error:
            raise Geo49Error(f"Cannot inspect path component: {type(error).__name__}") from error
        if stat.S_ISLNK(info.st_mode):
            raise Geo49Error("Symlink in managed path")
        if not leaf and not stat.S_ISDIR(info.st_mode):
            raise Geo49Error("Non-directory managed path ancestor")
        if leaf and not stat.S_ISDIR(info.st_mode):
            raise Geo49Error("Managed leaf is not a directory")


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


def _nested_mounts(entries, mounts):
    """Return descriptions of mounts nested beneath a source or target."""
    nested = []
    protected = [(entry["target"], "target") for entry in entries]
    protected += [(entry["source"], "source") for entry in entries]
    for point in mounts:
        for base, kind in protected:
            if point.startswith(base + "/"):
                nested.append((kind, point))
    return nested


def verify_entries(entries, mountinfo_path=DEFAULT_MOUNTINFO):
    mounts = read_mountinfo(mountinfo_path)
    nested = _nested_mounts(entries, mounts)
    nested_targets = {point for kind, point in nested if kind == "target"}
    nested_sources = {point for kind, point in nested if kind == "source"}
    failures = []
    for entry in entries:
        present = mounts.get(entry["target"], [])
        matching = [mount for mount in present if _mount_matches(entry, mount)]
        if any(point.startswith(entry["target"] + "/") for point in nested_targets):
            failures.append(dict(name=entry["name"], reason="nested-target-mount"))
        elif any(point.startswith(entry["source"] + "/") for point in nested_sources):
            failures.append(dict(name=entry["name"], reason="nested-source-mount"))
        elif not present:
            failures.append(dict(name=entry["name"], reason="absent"))
        elif len(present) == 1 and len(matching) == 1:
            continue
        elif len(matching) == 1 and len(present) != 1:
            failures.append(dict(name=entry["name"], reason="stacked-mount"))
        else:
            failures.append(dict(name=entry["name"], reason="source-or-options-mismatch"))
    return failures


def _target_gid(group, supplied_gid):
    if supplied_gid is not None:
        return supplied_gid
    try:
        return grp.getgrnam(group).gr_gid
    except KeyError as error:
        raise Geo49Error("Required geocities group missing") from error


def _check_root_directory(path, geocities_gid=None, *, root_target=False):
    info = os.lstat(path)
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise Geo49Error("Managed target is not a real directory")
    if os.geteuid() == 0:
        if info.st_uid != 0:
            raise Geo49Error("Managed target directory must be root-owned")
        if info.st_mode & 0o022:
            raise Geo49Error("Managed target directory is group/world writable")
        if root_target and geocities_gid is not None and info.st_gid != geocities_gid:
            raise Geo49Error("Target root group mismatch")


def _ensure_target_parent(target_root, geocities_gid=None):
    _assert_real_ancestors(target_root, allow_missing_leaf=True)
    root_path = Path(target_root)
    if not root_path.exists():
        root_path.mkdir(mode=0o750, parents=False)
    _check_root_directory(root_path, geocities_gid, root_target=True)
    if os.geteuid() == 0:
        os.chown(root_path, 0, _target_gid("geocities", geocities_gid))
        os.chmod(root_path, 0o750)


def _prepare_target_dir(entry, geocities_gid=None):
    target = entry["target"]
    _assert_real_ancestors(target, allow_missing_leaf=True)
    target_path = Path(target)
    if not target_path.exists():
        target_path.mkdir(mode=0o750)
        if os.geteuid() == 0:
            os.chown(target_path, 0, _target_gid("geocities", geocities_gid))
            os.chmod(target_path, 0o750)
    _check_root_directory(target_path, geocities_gid)


def _validate_source(entry):
    source = Path(entry["source"])
    _assert_real_ancestors(source)
    try:
        info = os.lstat(source)
    except OSError as error:
        raise Geo49Error(f"Missing source for {entry['name']}") from error
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise Geo49Error(f"Source is not a real directory for {entry['name']}")
    if not os.access(source, os.R_OK | os.X_OK):
        raise Geo49Error(f"Source unreadable for {entry['name']}")


def _state_file_for(target_root, state_path=None):
    if state_path is None:
        return str(Path(target_root) / DEFAULT_STATE_FILENAME)
    path = str(state_path)
    _validate_absolute_path(path, "state-file")
    if posixpath.dirname(path) != target_root:
        raise Geo49Error("Owned-state file must be directly under target root")
    return path


def _load_owned_state(state_path, entries):
    path = Path(state_path)
    if not path.exists():
        return {}
    info = os.lstat(path)
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise Geo49Error("Owned-mount state must be a regular non-symlink file")
    if info.st_mode & 0o077 and os.geteuid() == 0:
        raise Geo49Error("Owned-mount state permissions are too broad")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Geo49Error("Invalid owned-mount state file") from error
    if (not isinstance(data, dict) or data.get("version") != STATE_VERSION or
            not isinstance(data.get("owned"), list)):
        raise Geo49Error("Unexpected owned-mount state schema")
    by_target = {entry["target"]: entry for entry in entries}
    owned = {}
    for item in data["owned"]:
        if (not isinstance(item, dict) or item.get("target") not in by_target or
                item.get("source") != by_target[item["target"]]["source"] or
                item.get("name") != by_target[item["target"]]["name"]):
            raise Geo49Error("Owned-mount state references unknown or changed entry")
        owned[item["target"]] = by_target[item["target"]]
    return owned


def _write_owned_state(state_path, owned):
    path = Path(state_path)
    _assert_real_ancestors(str(path.parent), allow_missing_leaf=False)
    if path.is_symlink():
        raise Geo49Error("Owned-mount state must not be a symlink")
    payload = json.dumps(dict(version=STATE_VERSION, owned=[
        dict(name=entry["name"], source=entry["source"], target=entry["target"])
        for entry in sorted(owned.values(), key=lambda value: value["target"])
    ]), sort_keys=True, indent=2).encode("utf-8") + b"\n"
    temporary = path.with_name(f".{path.name}.geo49-tmp-{os.getpid()}")
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        os.chmod(temporary, 0o600)
        if os.geteuid() == 0:
            os.chown(temporary, 0, 0)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _run(argv, runner, timeout=30):
    try:
        return runner(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                      text=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError) as error:
        raise Geo49Error(f"Command failed to execute: {type(error).__name__}") from error


def _mounted(entry, mountinfo_path):
    mounts = read_mountinfo(mountinfo_path)
    present = mounts.get(entry["target"], [])
    return len(present) == 1 and _mount_matches(entry, present[0])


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


def _rollback_new_mounts(newly_mounted, owned, state_path, umount, runner,
                        mountinfo_path, sleep, attempts):
    failures = []
    for entry in reversed(newly_mounted):
        if _unmount(entry, umount, runner, mountinfo_path, sleep, attempts):
            owned.pop(entry["target"], None)
        else:
            failures.append(entry["name"])
    if newly_mounted:
        try:
            _write_owned_state(state_path, owned)
        except Geo49Error as error:
            failures.append("state:" + str(error))
    return failures


def apply_mounts(entries, *, mountinfo_path=DEFAULT_MOUNTINFO,
                 bindfs=DEFAULT_BINDFS, umount=DEFAULT_UMOUNT,
                 dry_run=False, runner=subprocess.run, sleep=time.sleep,
                 attempts=20, geocities_gid=None, state_path=None):
    target_roots = {posixpath.dirname(entry["target"]) for entry in entries}
    if len(target_roots) != 1:
        raise Geo49Error("Inventory entries must share one target root")
    target_root = target_roots.pop()
    state_path = _state_file_for(target_root, state_path)
    mounts_before = read_mountinfo(mountinfo_path)
    planned = applied = skipped_owned = preexisting = 0
    newly_mounted = []
    owned = _load_owned_state(state_path, entries)
    try:
        if dry_run:
            _assert_real_ancestors(target_root, allow_missing_leaf=True)
            if Path(target_root).exists():
                _assert_real_ancestors(posixpath.dirname(state_path), allow_missing_leaf=False)
        else:
            _ensure_target_parent(target_root, geocities_gid)
            _assert_real_ancestors(posixpath.dirname(state_path), allow_missing_leaf=False)
        for entry in entries:
            present = mounts_before.get(entry["target"], [])
            if present:
                valid = [mount for mount in present if _mount_matches(entry, mount)]
                if len(present) == 1 and len(valid) == 1:
                    if entry["target"] in owned:
                        skipped_owned += 1
                    else:
                        preexisting += 1
                    continue
                raise Geo49Error(f"Conflicting existing mount at {entry['name']}")
            if any(point.startswith(entry["target"] + "/") for point in mounts_before):
                raise Geo49Error(f"Nested mount beneath target at {entry['name']}")
            _validate_source(entry)
            if any(point.startswith(entry["source"] + "/") for point in mounts_before):
                raise Geo49Error(f"Nested mount beneath source at {entry['name']}")
            if dry_run:
                planned += 1
                continue
            _prepare_target_dir(entry, geocities_gid)
            target_fd = None
            try:
                try:
                    target_fd = os.open(entry["target"],
                                        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                except OSError as error:
                    raise Geo49Error(f"Target open failed for {entry['name']}") from error
                before_link = os.readlink(f"/proc/self/fd/{target_fd}")
                if before_link != entry["target"]:
                    raise Geo49Error(f"Target path mismatch for {entry['name']}")
                result = _run(bindfs_argv(entry, bindfs), runner)
                if result.returncode != 0:
                    raise Geo49Error(f"bindfs failed for {entry['name']}")
                try:
                    after_link = os.readlink(f"/proc/self/fd/{target_fd}")
                except OSError:
                    after_link = ""
                if after_link != entry["target"]:
                    _unmount(entry, umount, runner, mountinfo_path, sleep, attempts)
                    raise Geo49Error(f"Target directory changed during mount for {entry['name']}")
                if not _wait_for_mount(entry, mountinfo_path, sleep, attempts):
                    _unmount(entry, umount, runner, mountinfo_path, sleep, attempts)
                    raise Geo49Error(f"Mount verification failed for {entry['name']}")
            finally:
                if target_fd is not None:
                    os.close(target_fd)
            newly_mounted.append(entry)
            owned[entry["target"]] = entry
            try:
                _write_owned_state(state_path, owned)
            except Geo49Error:
                owned.pop(entry["target"], None)
                _unmount(entry, umount, runner, mountinfo_path, sleep, attempts)
                newly_mounted.pop()
                raise
            applied += 1
        if not dry_run:
            failures = verify_entries(entries, mountinfo_path)
            if failures:
                raise Geo49Error(f"Post-apply verification failed: {failures[0]['reason']}")
        return dict(result="PASS", entries=len(entries),
                    already_mounted=preexisting + skipped_owned,
                    already_owned=skipped_owned, preexisting=preexisting,
                    applied=applied, planned=planned,
                    planned_or_applied=planned + applied, dry_run=bool(dry_run))
    except Exception as error:
        rollback_failures = _rollback_new_mounts(
            newly_mounted, owned, state_path, umount, runner, mountinfo_path, sleep, attempts)
        if rollback_failures:
            raise Geo49RollbackError(
                f"{error}; rollback incomplete for {len(rollback_failures)} entries") from error
        raise


def stop_mounts(entries, *, mountinfo_path=DEFAULT_MOUNTINFO,
                umount=DEFAULT_UMOUNT, runner=subprocess.run, sleep=time.sleep,
                attempts=20, state_path=None):
    target_roots = {posixpath.dirname(entry["target"]) for entry in entries}
    if len(target_roots) != 1:
        raise Geo49Error("Inventory entries must share one target root")
    target_root = target_roots.pop()
    state_path = _state_file_for(target_root, state_path)
    owned = _load_owned_state(state_path, entries)
    mounts = read_mountinfo(mountinfo_path)
    unmounted = absent = left_preexisting = 0
    failures = []
    changed = False
    for entry in reversed(entries):
        present = mounts.get(entry["target"], [])
        if not present:
            absent += 1
            if entry["target"] in owned:
                owned.pop(entry["target"], None); changed = True
            continue
        if entry["target"] not in owned:
            if len(present) == 1 and _mount_matches(entry, present[0]):
                left_preexisting += 1
            else:
                failures.append(entry["name"] + ":unexpected-preexisting")
            continue
        matching = [mount for mount in present if mount["fstype"] == "fuse.bindfs" and
                    mount["source"] == entry["source"] and mount["mountpoint"] == entry["target"]]
        if len(present) != 1 or len(matching) != 1:
            failures.append(entry["name"] + ":unexpected-mount")
            continue
        if not _unmount(entry, umount, runner, mountinfo_path, sleep, attempts):
            failures.append(entry["name"] + ":busy-or-unmount-failed")
            continue
        unmounted += 1
        owned.pop(entry["target"], None); changed = True
    if changed:
        try:
            _write_owned_state(state_path, owned)
        except Geo49Error as error:
            failures.append("state:" + str(error))
    if failures:
        raise Geo49Error(f"Stop incomplete ({len(failures)} failures): " +
                         ", ".join(failures[:8]))
    return dict(result="PASS", entries=len(entries), unmounted=unmounted,
                already_absent=absent, left_preexisting=left_preexisting)


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("apply", "verify", "stop"))
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--expected-count", type=int, default=DEFAULT_EXPECTED_COUNT)
    parser.add_argument("--source-root", default=DEFAULT_SOURCE_ROOT)
    parser.add_argument("--target-root", default=DEFAULT_TARGET_ROOT)
    parser.add_argument("--state-file")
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
                                  dry_run=args.dry_run,
                                  state_path=args.state_file)
        else:
            result = stop_mounts(entries, mountinfo_path=args.mountinfo,
                                 umount=args.umount, state_path=args.state_file)
        print(json.dumps(result) if args.json else "GEO49_MOUNTS_" + result["result"])
        return 0
    except Geo49Error as error:
        print("GEO49_MOUNTS_FAIL " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
