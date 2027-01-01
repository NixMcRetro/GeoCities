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
import re
import stat
import sys
from pathlib import Path

try:
    from . import mounts
except ImportError:  # installed as a standalone root-owned utility
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import geo49_mounts as mounts

UUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\Z")
REQUIRED_OPTIONS = ("rw", "nosuid", "nodev", "noexec")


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
                     "OpenCode data directory", "OpenCode state directory"):
            raise PreflightError(f"{label} ownership mismatch")
    return info


def load_storage_identity(path):
    try:
        info = os.lstat(path)
    except OSError as error:
        raise PreflightError("Missing storage identity file") from error
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise PreflightError("Storage identity must be a regular non-symlink file")
    if info.st_mode & 0o022:
        raise PreflightError("Storage identity file is group/world writable")
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise PreflightError("Invalid storage identity file") from error
    if (not isinstance(data, dict) or data.get("version") != 1 or
            data.get("fstype") != "ext4" or
            not isinstance(data.get("mountpoint"), str) or
            not data["mountpoint"].startswith("/") or
            not isinstance(data.get("source"), str) or
            not data["source"].startswith("/") or
            "\x00" in data["source"] or any(c.isspace() for c in data["source"]) or
            not isinstance(data.get("uuid"), str) or not UUID_RE.fullmatch(data["uuid"]) or
            not isinstance(data.get("options"), list) or
            not all(isinstance(item, str) and item for item in data["options"]) or
            not set(REQUIRED_OPTIONS) <= set(data["options"])):
        raise PreflightError("Unexpected or insufficient storage identity")
    return data


def _default_uuid_device_numbers(uuid_value):
    info = os.stat(f"/dev/disk/by-uuid/{uuid_value}")
    return os.major(info.st_rdev), os.minor(info.st_rdev)


def _default_srv_device_numbers(srv_root):
    info = os.stat(srv_root)
    return os.major(info.st_dev), os.minor(info.st_dev)


def check_srv_mount(srv_root, mountinfo_path, identity=None, *,
                    uuid_device_numbers=None, srv_device_numbers=None):
    if identity is None:
        raise PreflightError("Storage identity missing")
    normalize = posixpath.normpath(srv_root)
    if identity["mountpoint"] != normalize:
        raise PreflightError("Storage identity mountpoint mismatch")
    try:
        mounts._assert_real_ancestors(normalize)
        info = os.lstat(normalize)
    except mounts.Geo49Error as error:
        raise PreflightError("Encrypted workspace path has a symlink or unsafe ancestor") from error
    except OSError as error:
        raise PreflightError("Encrypted workspace path missing") from error
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise PreflightError("Encrypted workspace path must be a real directory")
    mounts_by_point = mounts.read_mountinfo(mountinfo_path)
    found = mounts_by_point.get(normalize, [])
    if len(found) != 1:
        raise PreflightError("Encrypted workspace mount is absent or stacked")
    mount = found[0]
    if mount["fstype"] != identity["fstype"]:
        raise PreflightError("Encrypted workspace fstype mismatch")
    if mount["source"] != identity["source"]:
        raise PreflightError("Encrypted workspace source mismatch")
    options = set(mount["options"])
    if not set(identity["options"]) <= options:
        raise PreflightError("Encrypted workspace mount options do not match approved identity")
    if not re.fullmatch(r"[0-9]+:[0-9]+", mount["major_minor"]):
        raise PreflightError("Encrypted workspace major/minor unavailable")
    mount_major, mount_minor = (int(part) for part in mount["major_minor"].split(":"))
    matrix_path = Path(mountinfo_path)
    if not matrix_path.is_file() or matrix_path.is_symlink():
        raise PreflightError("Mountinfo path invalid")
    uuid_resolver = uuid_device_numbers or _default_uuid_device_numbers
    srv_resolver = srv_device_numbers or _default_srv_device_numbers
    try:
        uuid_numbers = uuid_resolver(identity["uuid"])
        srv_numbers = srv_resolver(normalize)
    except OSError as error:
        raise PreflightError("Cannot verify approved filesystem UUID device") from error
    if tuple(uuid_numbers) != (mount_major, mount_minor):
        raise PreflightError("Approved filesystem UUID does not match mounted device")
    if tuple(srv_numbers) != (mount_major, mount_minor):
        raise PreflightError("Workspace root device does not match mounted filesystem")


def _check_tree_node(path, tree_root, access, kind):
    if not access(path, os.R_OK if kind == "file" else (os.R_OK | os.X_OK)):
        raise PreflightError("Direct research source is not readable/traversable")
    if access(path, os.W_OK):
        raise PreflightError("Direct research source descendant is geocities-writable")


SYMLINK_MAX_HOPS = 40


def _classify_research_symlink(link_path, tree_root, real_tree):
    """Resolve a research-tree symlink without writing or following directory traversal.

    Returns ("directory"|"file"|"dangling", final_path).
    Permitted historical dangling links are relative, lexically contained in the
    same research tree, resolve through existing components without escaping, are
    non-cyclic, and have a nonexistent terminal target. Absolute targets, escapes,
    cycles, excessive chains, and special-file targets are rejected.
    """
    tree_abs = os.path.abspath(os.fspath(tree_root))
    current = os.path.abspath(os.fspath(link_path))
    seen = set()
    hops = 0
    while True:
        try:
            common = os.path.commonpath([current, tree_abs])
        except ValueError as error:
            raise PreflightError("Direct research symlink escapes source tree") from error
        if common != tree_abs:
            raise PreflightError("Direct research symlink escapes source tree")
        try:
            real_current = os.path.realpath(current)
        except OSError as error:
            raise PreflightError("Cannot resolve direct source symlink") from error
        if (real_current != real_tree and
                not real_current.startswith(real_tree + os.sep)):
            raise PreflightError("Direct research symlink escapes source tree")
        try:
            info = os.lstat(current)
        except FileNotFoundError:
            return "dangling", current
        except OSError as error:
            raise PreflightError("Cannot inspect direct research symlink target") from error
        if not stat.S_ISLNK(info.st_mode):
            if stat.S_ISDIR(info.st_mode):
                return "directory", current
            if stat.S_ISREG(info.st_mode):
                return "file", current
            raise PreflightError("Direct research symlink target is special")
        if current in seen:
            raise PreflightError("Direct research symlink cycle")
        if hops >= SYMLINK_MAX_HOPS:
            raise PreflightError("Direct research symlink chain limit exceeded")
        seen.add(current)
        hops += 1
        try:
            target = os.readlink(current)
        except OSError as error:
            raise PreflightError("Cannot read direct research symlink") from error
        if not target or "\x00" in target or os.path.isabs(target):
            raise PreflightError("Direct research symlink target must be relative")
        current = os.path.normpath(os.path.join(os.path.dirname(current), target))


def check_direct_sources(direct_root, entries, access=os.access):
    root = Path(direct_root)
    try:
        mounts._assert_real_ancestors(str(root))
        root_info = os.lstat(root)
    except mounts.Geo49Error as error:
        raise PreflightError("Direct research source root path is unsafe") from error
    except OSError as error:
        raise PreflightError("Missing direct research source root") from error
    if stat.S_ISLNK(root_info.st_mode) or not stat.S_ISDIR(root_info.st_mode):
        raise PreflightError("Direct research source root must be a real directory")
    if not (access(root, os.R_OK | os.X_OK) and not access(root, os.W_OK)):
        raise PreflightError("Direct research source root access matrix mismatch")
    count = 0
    dangling_symlinks = 0
    for entry in entries:
        tree = root / entry["name"]
        try:
            tree_info = os.lstat(tree)
        except OSError as error:
            raise PreflightError("Missing direct research source entry") from error
        if stat.S_ISLNK(tree_info.st_mode) or not stat.S_ISDIR(tree_info.st_mode):
            raise PreflightError("Direct research source entry must be a real directory")
        if not (access(tree, os.R_OK | os.X_OK) and not access(tree, os.W_OK)):
            raise PreflightError("Direct research source entry access mismatch")
        real_tree = os.path.realpath(tree)
        stack = [tree]
        while stack:
            current = stack.pop()
            try:
                with os.scandir(current) as iterator:
                    children = list(iterator)
            except OSError as error:
                raise PreflightError("Cannot inspect direct research source tree") from error
            for child in children:
                child_path = Path(child.path)
                try:
                    info = os.lstat(child_path)
                except OSError as error:
                    raise PreflightError("Cannot lstat direct research descendant") from error
                count += 1
                if stat.S_ISLNK(info.st_mode):
                    kind, _final_path = _classify_research_symlink(child_path, tree, real_tree)
                    if kind == "dangling":
                        # Historical dangling link: relative, contained, non-cyclic;
                        # target absent in both original and migrated trees. Link is
                        # read-only via its already-validated non-writable parent dirs.
                        dangling_symlinks += 1
                    else:
                        _check_tree_node(child_path, tree, access, kind)
                elif stat.S_ISDIR(info.st_mode):
                    _check_tree_node(child_path, tree, access, "dir")
                    stack.append(child_path)
                elif stat.S_ISREG(info.st_mode):
                    _check_tree_node(child_path, tree, access, "file")
                else:
                    raise PreflightError("Unsupported special file in direct research source")
    return len(entries), count, dangling_symlinks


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


def _check_private_file(path, label, owner_uid=None, *, required=True,
                        expected_device=None):
    if owner_uid is None:
        owner_uid = os.geteuid()
    if os.path.realpath(path) != os.path.abspath(path):
        raise PreflightError(f"{label} path must not contain symlinks")
    try:
        info = os.lstat(path)
    except FileNotFoundError as error:
        if not required:
            return False
        raise PreflightError(f"Missing {label}") from error
    except OSError as error:
        raise PreflightError(f"Missing {label}") from error
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise PreflightError(f"{label} must be a regular non-symlink file")
    if info.st_uid != owner_uid:
        raise PreflightError(f"{label} ownership mismatch")
    if info.st_mode & 0o077:
        raise PreflightError(f"{label} permissions are too broad")
    if expected_device is not None and info.st_dev != expected_device:
        raise PreflightError(f"{label} is not on the working filesystem")
    return True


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
    runtime_device = os.stat(workdir).st_dev
    for path, label in ((config_dir, "OpenCode config directory"),
                        (data_dir, "OpenCode data directory"),
                        (state_dir, "OpenCode state directory")):
        info = _real_directory(path, label, owner_uid)
        if os.path.realpath(path) != os.path.abspath(path):
            raise PreflightError(f"{label} path must not contain symlinks")
        if info.st_mode & 0o022:
            raise PreflightError(f"{label} is group/world writable")
        if info.st_dev != runtime_device:
            raise PreflightError(f"{label} is not on the working filesystem")
    _check_private_file(os.path.join(config_dir, "service.json"),
                        "OpenCode service config metadata", owner_uid,
                        expected_device=runtime_device)
    # State service.json is runtime metadata: OpenCode v2.7.0 creates it while
    # the server runs and removes it on clean shutdown. It is optional before
    # startup but validated for path/type/owner/device/permissions when present.
    _check_private_file(os.path.join(state_dir, "service.json"),
                        "OpenCode service state metadata", owner_uid,
                        required=False, expected_device=runtime_device)
    _check_private_file(os.path.join(data_dir, "opencode.db"),
                        "OpenCode session database metadata", owner_uid,
                        expected_device=runtime_device)


def run_preflight(*, inventory, expected_count, source_root, target_root,
                  mountinfo_path, srv_root, home, workdir, opencode_bin,
                  config_dir, data_dir, state_dir, research_mode="mounts",
                  direct_source_root="/srv/geocities/sources/research",
                  storage_identity="/etc/geocities/storage-identity.json",
                  effective_uid=None, current_user=None, owner_uid=None,
                  access=os.access, uuid_device_numbers=None,
                  srv_device_numbers=None):
    entries = mounts.load_inventory(inventory, expected_count=expected_count,
                                    source_root=source_root,
                                    target_root=target_root)
    identity = load_storage_identity(storage_identity)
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
    check_srv_mount(srv_root, mountinfo_path, identity,
                    uuid_device_numbers=uuid_device_numbers,
                    srv_device_numbers=srv_device_numbers)
    dangling_symlinks = 0
    if research_mode == "mounts":
        failures = mounts.verify_entries(entries, mountinfo_path)
        if failures:
            raise PreflightError("Research mounts failed verification")
    elif research_mode == "direct":
        _entries, _descendants, dangling_symlinks = check_direct_sources(
            direct_source_root, entries, access=access)
    else:
        raise PreflightError("Unknown research mode")
    check_access_matrix(srv_root, access=access)
    check_runtime_metadata(home, workdir, opencode_bin, config_dir, data_dir,
                           state_dir, owner_uid=owner_uid, access=access)
    return dict(result="PASS", research_mode=research_mode,
                research_entries=len(entries), research_mounts=len(entries),
                research_dangling_symlinks_permitted=dangling_symlinks,
                srv_mount="verified", storage_identity="verified",
                access_matrix="verified", runtime_metadata="verified")


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--expected-count", type=int, default=mounts.DEFAULT_EXPECTED_COUNT)
    parser.add_argument("--source-root", default=mounts.DEFAULT_SOURCE_ROOT)
    parser.add_argument("--target-root", default=mounts.DEFAULT_TARGET_ROOT)
    parser.add_argument("--research-mode", choices=("mounts", "direct"), default="mounts")
    parser.add_argument("--direct-source-root", default="/srv/geocities/sources/research")
    parser.add_argument("--storage-identity", default="/etc/geocities/storage-identity.json")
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
            direct_source_root=args.direct_source_root,
            storage_identity=args.storage_identity)
    except (PreflightError, mounts.Geo49Error) as error:
        print("GEO49_PREFLIGHT_FAIL " + str(error), file=sys.stderr)
        return 1
    print(json.dumps(result) if args.json else "GEO49_PREFLIGHT_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
