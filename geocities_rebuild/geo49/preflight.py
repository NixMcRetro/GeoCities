"""GEO49 fail-closed preflight for the native GeoCities OpenCode service.

Runs as the unprivileged GeoCITIES account before systemd starts OpenCode.
Checks only metadata and permissions; never reads service secrets or database
contents, never creates files and never starts processes.
"""

import argparse
import json
import os
import posixpath
import pwd
import stat
import sys
from pathlib import Path

try:
    from . import mounts
except ImportError:  # installed as a standalone root-owned utility
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import geo49_mounts as mounts


class PreflightError(Exception):
    """Fail-closed preflight failure."""


def _real_directory(path, label, owner_uid=None):
    if owner_uid is None:
        owner_uid = os.geteuid()
    try:
        info = os.lstat(path)
    except OSError as error:
        raise PreflightError(f"Missing {label}") from error
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise PreflightError(f"{label} must be a real directory")
    if info.st_uid != owner_uid:
        if label in ("working directory", "preservation", "OpenCode config directory",
                     "OpenCode state directory"):
            raise PreflightError(f"{label} ownership mismatch")
    return info


def check_srv_mount(srv_root, mountinfo_path):
    normalize = posixpath.normpath(srv_root)
    mounts_by_point = mounts.read_mountinfo(mountinfo_path)
    found = mounts_by_point.get(normalize, [])
    if len(found) != 1:
        raise PreflightError("Encrypted workspace mount is absent or stacked")
    mount = found[0]
    if mount["fstype"] != "ext4":
        raise PreflightError("Encrypted workspace is not ext4")
    options = set(mount["options"])
    if not {"rw", "nosuid", "nodev", "noexec"} <= options:
        raise PreflightError("Encrypted workspace mount options do not match verified profile")


def check_direct_sources(direct_root, entries, access=os.access):
    root = Path(direct_root)
    try:
        info = os.lstat(root)
    except OSError as error:
        raise PreflightError("Missing direct research source root") from error
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise PreflightError("Direct research source root must be a real directory")
    for entry in entries:
        path = root / entry["name"]
        try:
            child = os.lstat(path)
        except OSError as error:
            raise PreflightError("Missing direct research source entry") from error
        if stat.S_ISLNK(child.st_mode) or not stat.S_ISDIR(child.st_mode):
            raise PreflightError("Direct research source entry must be a real directory")
        if not (access(path, os.R_OK | os.X_OK) and not access(path, os.W_OK)):
            raise PreflightError("Direct research source access matrix mismatch")
    return len(entries)


def check_access_matrix(srv_root, access=os.access):
    root = Path(srv_root)
    for name in ("sources", "work", "preservation"):
        path = root / name
        try:
            info = os.lstat(path)
        except OSError as error:
            raise PreflightError(f"Missing {name} directory") from error
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise PreflightError(f"{name} must be a real directory")
    if not (access(root / "sources", os.R_OK | os.X_OK) and
            not access(root / "sources", os.W_OK)):
        raise PreflightError("sources access matrix mismatch (need read/traverse, no write)")
    if not (access(root / "work", os.R_OK | os.W_OK | os.X_OK)):
        raise PreflightError("work access matrix mismatch (need read/write/traverse)")
    if any(access(root / "preservation", bit) for bit in (os.R_OK, os.W_OK, os.X_OK)):
        raise PreflightError("preservation access matrix mismatch (must be denied)")


def _check_private_file(path, label, owner_uid=None):
    if owner_uid is None:
        owner_uid = os.geteuid()
    try:
        info = os.lstat(path)
    except OSError as error:
        raise PreflightError(f"Missing {label}") from error
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise PreflightError(f"{label} must be a regular non-symlink file")
    if info.st_uid != owner_uid:
        raise PreflightError(f"{label} ownership mismatch")
    if info.st_mode & 0o077:
        raise PreflightError(f"{label} permissions are too broad")


def check_runtime_metadata(home, workdir, opencode_bin, config_dir, data_dir,
                           state_dir, owner_uid=None, access=os.access):
    if owner_uid is None:
        owner_uid = os.geteuid()
    _real_directory(home, "home", owner_uid)
    _real_directory(workdir, "working directory", owner_uid)
    try:
        binary = os.lstat(opencode_bin)
    except OSError as error:
        raise PreflightError("Missing OpenCode binary") from error
    if stat.S_ISLNK(binary.st_mode) or not stat.S_ISREG(binary.st_mode):
        raise PreflightError("OpenCode binary must be a regular non-symlink file")
    if not access(opencode_bin, os.X_OK):
        raise PreflightError("OpenCode binary is not executable")
    for path, label in ((config_dir, "OpenCode config directory"),
                        (data_dir, "OpenCode data directory"),
                        (state_dir, "OpenCode state directory")):
        info = _real_directory(path, label, owner_uid)
        if info.st_mode & 0o022:
            raise PreflightError(f"{label} is group/world writable")
    _check_private_file(os.path.join(config_dir, "service.json"),
                        "OpenCode service config metadata", owner_uid)
    _check_private_file(os.path.join(state_dir, "service.json"),
                        "OpenCode service state metadata", owner_uid)
    _check_private_file(os.path.join(data_dir, "opencode.db"),
                        "OpenCode session database metadata", owner_uid)


def run_preflight(*, inventory, expected_count, source_root, target_root,
                  mountinfo_path, srv_root, home, workdir, opencode_bin,
                  config_dir, data_dir, state_dir, research_mode="mounts",
                  direct_source_root="/srv/geocities/sources/research",
                  effective_uid=None, current_user=None, owner_uid=None,
                  access=os.access):
    entries = mounts.load_inventory(inventory, expected_count=expected_count,
                                    source_root=source_root,
                                    target_root=target_root)
    if research_mode == "mounts":
        failures = mounts.verify_entries(entries, mountinfo_path)
        if failures:
            raise PreflightError("Research mounts failed verification")
    elif research_mode == "direct":
        check_direct_sources(direct_source_root, entries, access=access)
    else:
        raise PreflightError("Unknown research mode")
    check_srv_mount(srv_root, mountinfo_path)
    if effective_uid is None:
        effective_uid = os.geteuid()
    if owner_uid is None:
        owner_uid = os.geteuid()
    if effective_uid == 0:
        raise PreflightError("Preflight must run as the unprivileged GeoCities account")
    if current_user is None:
        try:
            current_user = pwd.getpwuid(effective_uid).pw_name
        except KeyError as error:
            raise PreflightError("Unknown current user") from error
    if current_user != "geocities":
        raise PreflightError("Preflight must run as geocities")
    check_access_matrix(srv_root, access=access)
    check_runtime_metadata(home, workdir, opencode_bin, config_dir, data_dir,
                           state_dir, owner_uid=owner_uid, access=access)
    return dict(result="PASS", research_mode=research_mode,
                research_entries=len(entries), research_mounts=len(entries),
                srv_mount="verified", access_matrix="verified",
                runtime_metadata="verified")


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--expected-count", type=int, default=mounts.DEFAULT_EXPECTED_COUNT)
    parser.add_argument("--source-root", default=mounts.DEFAULT_SOURCE_ROOT)
    parser.add_argument("--target-root", default=mounts.DEFAULT_TARGET_ROOT)
    parser.add_argument("--research-mode", choices=("mounts", "direct"), default="mounts")
    parser.add_argument("--direct-source-root", default="/srv/geocities/sources/research")
    parser.add_argument("--mountinfo", default=mounts.DEFAULT_MOUNTINFO)
    parser.add_argument("--srv-root", default="/srv/geocities")
    parser.add_argument("--home", default="/home/geocities")
    parser.add_argument("--workdir", default="/home/geocities/GeoCities")
    parser.add_argument("--opencode-bin", default="/home/geocities/.opencode/bin/opencode")
    parser.add_argument("--config-dir", default="/home/geocities/.config/opencode")
    parser.add_argument("--data-dir", default="/home/geocities/.local/share/opencode")
    parser.add_argument("--state-dir", default="/home/geocities/.local/state/opencode")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        result = run_preflight(
            inventory=args.inventory, expected_count=args.expected_count,
            source_root=args.source_root, target_root=args.target_root,
            mountinfo_path=args.mountinfo, srv_root=args.srv_root,
            home=args.home, workdir=args.workdir, opencode_bin=args.opencode_bin,
            config_dir=args.config_dir, data_dir=args.data_dir,
            state_dir=args.state_dir, research_mode=args.research_mode,
            direct_source_root=args.direct_source_root)
    except (PreflightError, mounts.Geo49Error) as error:
        print("GEO49_PREFLIGHT_FAIL " + str(error), file=sys.stderr)
        return 1
    print(json.dumps(result) if args.json else "GEO49_PREFLIGHT_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
