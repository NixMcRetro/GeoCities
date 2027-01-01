"""GEO49 owner-run installer/rollback planner for persistent recovery units.

Production installation requires root and is intentionally a separate approval
gate. Synthetic tests stage into a temporary root prefix without systemd.
"""

import argparse
import datetime
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

from . import mounts

PYTHON = "/usr/bin/python3"
LIBEXEC_DIR = "/usr/local/libexec/geocities"
CONFIG_DIR = "/etc/geocities"
SYSTEMD_DIR = "/etc/systemd/system"
STATE_DIR = "/var/lib/geocities/geo49"
INVENTORY_DEST = f"{CONFIG_DIR}/research-mounts.tsv"
UNIT_MOUNTS = "geocities-research-mounts.service"
UNIT_OPENCODE = "geocities-opencode.service"
INSTALL_STATE = "install-state.json"


class InstallError(Exception):
    """Installation/rollback safety error."""


def _sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _template_mapping(args, inventory_path):
    if args.research_mode == "mounts":
        research_requires = ("Requires=geocities-research-mounts.service\n"
                             "BindsTo=geocities-research-mounts.service")
        research_after = "network.target geocities-research-mounts.service"
    else:
        research_requires = "# Research sources are verified directly under canonical /srv/geocities/sources/research."
        research_after = "network.target"
    return {
        "@PYTHON@": PYTHON,
        "@LIBEXEC@": LIBEXEC_DIR,
        "@INVENTORY@": INVENTORY_DEST,
        "@EXPECTED_COUNT@": str(args.expected_count),
        "@SOURCE_ROOT@": args.source_root,
        "@TARGET_ROOT@": args.target_root,
        "@RESEARCH_MODE@": args.research_mode,
        "@DIRECT_SOURCE_ROOT@": args.direct_source_root,
        "@RESEARCH_UNIT_REQUIRES@": research_requires,
        "@RESEARCH_UNIT_AFTER@": research_after,
        "@SRV_ROOT@": args.srv_root,
        "@WORKDIR@": args.workdir,
        "@HOME@": args.home,
        "@OPENCODE_BIN@": args.opencode_bin,
        "@CONFIG_DIR@": args.config_dir,
        "@DATA_DIR@": args.data_dir,
        "@STATE_DIR@": args.state_dir,
        "@USER@": args.user,
        "@GROUP@": args.group,
        "@PORT@": str(args.port),
        "@BINDFS@": args.bindfs,
        "@UMOUNT@": args.umount,
    }


def _render_template(template, mapping):
    result = template
    for key, value in mapping.items():
        result = result.replace(key, value)
    if "@" in result:
        import re
        leftover = sorted(set(re.findall(r"@[A-Z_]+@", result)))
        if leftover:
            raise InstallError("Unrendered template placeholders: " + ", ".join(leftover))
    return result


def _canonical_inventory(entries):
    lines = [mounts.INVENTORY_MARKER]
    for entry in entries:
        lines.append(f"{entry['name']}\t{entry['source']}\t{entry['target']}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def build_install_plan(args, repo_root=None):
    repo = Path(repo_root) if repo_root else Path(__file__).resolve().parents[2]
    entries = mounts.load_inventory(
        args.inventory, expected_count=args.expected_count,
        source_root=args.source_root, target_root=args.target_root)
    for entry in entries:
        source = Path(entry["source"])
        if not source.is_dir() or source.is_symlink():
            raise InstallError(f"Inventory source is not a real directory: {entry['name']}")
    templates = repo / "deploy" / "geo49" / "systemd"
    mapping = _template_mapping(args, args.inventory)
    mounts_unit = _render_template(
        (templates / "geocities-research-mounts.service.in").read_text(encoding="utf-8"),
        mapping)
    opencode_unit = _render_template(
        (templates / "geocities-opencode.service.in").read_text(encoding="utf-8"),
        mapping)
    plan = {
        f"{LIBEXEC_DIR}/geo49_mounts.py": dict(
            bytes=(repo / "geocities_rebuild" / "geo49" / "mounts.py").read_bytes(),
            mode=0o755, uid=0, gid=0),
        f"{LIBEXEC_DIR}/geo49_preflight.py": dict(
            bytes=(repo / "geocities_rebuild" / "geo49" / "preflight.py").read_bytes(),
            mode=0o755, uid=0, gid=0),
        INVENTORY_DEST: dict(
            bytes=_canonical_inventory(entries), mode=0o640, uid=0,
            gid=_group_id(args.group)),
        f"{SYSTEMD_DIR}/{UNIT_MOUNTS}": dict(
            bytes=mounts_unit.encode("utf-8"), mode=0o644, uid=0, gid=0),
        f"{SYSTEMD_DIR}/{UNIT_OPENCODE}": dict(
            bytes=opencode_unit.encode("utf-8"), mode=0o644, uid=0, gid=0),
    }
    return plan, entries


def _group_id(group):
    try:
        import grp
        return grp.getgrnam(group).gr_gid
    except (ImportError, KeyError):
        return None


def _root_path(root_prefix, absolute_path):
    return Path(root_prefix) / absolute_path.lstrip("/")


def _relative_backup_name(absolute_path):
    return absolute_path.lstrip("/").replace("/", "__")


def _write_atomic(path, data, mode, uid=None, gid=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.geo49-tmp-{os.getpid()}")
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        if os.geteuid() == 0:
            if uid is not None and gid is not None:
                os.chown(temporary, uid, gid)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _run(command, *, check=False):
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, check=False)
    if check and result.returncode != 0:
        raise InstallError(f"Command failed ({command[0]}): {result.stderr.strip()[:300]}")
    return result


def _new_backup_id(root_prefix):
    base = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    candidate = base
    index = 1
    backup_root = _root_path(root_prefix, STATE_DIR) / "backups"
    while (backup_root / candidate).exists():
        candidate = f"{base}-{index}"
        index += 1
    return candidate


def _ensure_root_dirs(root_prefix, args):
    for absolute, mode in ((LIBEXEC_DIR, 0o755), (CONFIG_DIR, 0o755),
                           (STATE_DIR, 0o700)):
        path = _root_path(root_prefix, absolute)
        path.mkdir(parents=True, exist_ok=True)
        os.chmod(path, mode)
        if os.geteuid() == 0:
            gid = _group_id(args.group) if absolute == CONFIG_DIR else 0
            if gid is not None:
                os.chown(path, 0, gid)


def _systemctl_available(root_prefix):
    return Path(root_prefix).resolve() == Path("/")


def install(args, *, repo_root=None):
    plan, entries = build_install_plan(args, repo_root)
    root = Path(args.root_prefix)
    production = _systemctl_available(root)
    summary = dict(version=1, dry_run=bool(args.dry_run), root_prefix=str(root),
                   entries=len(entries),
                   files={path: dict(sha256=_sha256_bytes(spec["bytes"]),
                                     mode=oct(spec["mode"]),
                                     bytes=len(spec["bytes"]))
                          for path, spec in sorted(plan.items())})
    if args.dry_run:
        summary.update(result="DRY_RUN", backup_id=None, changed=[], unchanged=[])
        return summary
    if production and os.geteuid() != 0:
        raise InstallError("Production installation requires root approval")
    _ensure_root_dirs(root, args)
    state_root = _root_path(root, STATE_DIR)
    state_path = state_root / INSTALL_STATE
    previous_state_bytes = state_path.read_bytes() if state_path.exists() else None
    changed, unchanged = [], []
    for path, spec in sorted(plan.items()):
        dest = _root_path(root, path)
        if dest.exists() and not dest.is_symlink() and dest.read_bytes() == spec["bytes"]:
            unchanged.append(path)
            # Still enforce declared non-secret metadata.
            os.chmod(dest, spec["mode"])
            if os.geteuid() == 0 and spec["gid"] is not None:
                os.chown(dest, spec["uid"], spec["gid"])
        else:
            changed.append(path)
    backup_id = None
    if changed:
        backup_id = _new_backup_id(root)
        backup_root = state_root / "backups" / backup_id
        (backup_root / "files").mkdir(parents=True, mode=0o700)
        backup_manifest = dict(version=1, backup_id=backup_id, files={},
                               previous_install_state=previous_state_bytes is not None)
        for path in changed:
            dest = _root_path(root, path)
            record = dict(existed=False, mode=None, uid=None, gid=None, sha256=None)
            if dest.exists():
                if dest.is_symlink() or not dest.is_file():
                    raise InstallError(f"Refusing to replace non-regular file: {path}")
                info = os.stat(dest)
                backup_name = "files/" + _relative_backup_name(path)
                backup_target = backup_root / backup_name
                backup_target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(dest, backup_target)
                os.chmod(backup_target, 0o600)
                record = dict(existed=True, mode=info.st_mode & 0o7777,
                              uid=info.st_uid, gid=info.st_gid,
                              sha256=_sha256_file(dest), backup=backup_name)
            backup_manifest["files"][path] = record
        if previous_state_bytes is not None:
            (backup_root / "previous-install-state.json").write_bytes(previous_state_bytes)
        (backup_root / "manifest.json").write_text(
            json.dumps(backup_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.chmod(backup_root / "manifest.json", 0o600)
    try:
        for path in changed:
            spec = plan[path]
            _write_atomic(_root_path(root, path), spec["bytes"], spec["mode"],
                          spec["uid"], spec["gid"])
        if changed or previous_state_bytes is None:
            new_state = dict(version=1, installed_at=datetime.datetime.now(
                datetime.timezone.utc).isoformat(), backup_id=backup_id,
                inventory_sha256=_sha256_bytes(plan[INVENTORY_DEST]["bytes"]),
                files={path: dict(sha256=_sha256_bytes(spec["bytes"]),
                                  mode=spec["mode"], bytes=len(spec["bytes"]))
                       for path, spec in sorted(plan.items())})
            _write_atomic(state_path, (json.dumps(new_state, indent=2, sort_keys=True) + "\n").encode(),
                          0o600, 0, 0)
        if production:
            _run(["systemctl", "daemon-reload"], check=True)
            units_to_verify = [_root_path(root, f"{SYSTEMD_DIR}/{UNIT_OPENCODE}").as_posix()]
            if args.research_mode == "mounts":
                units_to_verify.insert(0, _root_path(root, f"{SYSTEMD_DIR}/{UNIT_MOUNTS}").as_posix())
            _run(["systemd-analyze", "verify", *units_to_verify], check=True)
            if args.enable:
                units_to_enable = [UNIT_OPENCODE]
                if args.research_mode == "mounts":
                    units_to_enable.insert(0, UNIT_MOUNTS)
                _run(["systemctl", "enable", *units_to_enable], check=True)
            if args.start_mounts and args.research_mode == "mounts":
                _run(["systemctl", "start", UNIT_MOUNTS], check=True)
        summary.update(result="PASS", backup_id=backup_id, changed=changed,
                       unchanged=unchanged, production=production)
        return summary
    except Exception:
        if backup_id is not None:
            try:
                rollback(args, backup_id, repo_root=repo_root)
            except Exception as rollback_error:
                raise InstallError(f"Install failed and rollback also failed: {rollback_error}") from rollback_error
        raise


def rollback(args, backup_id, *, repo_root=None):
    root = Path(args.root_prefix)
    production = _systemctl_available(root)
    if production and os.geteuid() != 0:
        raise InstallError("Production rollback requires root approval")
    backup_root = _root_path(root, STATE_DIR) / "backups" / backup_id
    manifest_path = backup_root / "manifest.json"
    if not manifest_path.is_file() or manifest_path.is_symlink():
        raise InstallError("Missing rollback manifest")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("version") != 1 or manifest.get("backup_id") != backup_id:
        raise InstallError("Invalid rollback manifest")
    if production:
        # Stop our units before replacing/removing their files; ignore absent/inactive units.
        _run(["systemctl", "stop", UNIT_OPENCODE, UNIT_MOUNTS])
        _run(["systemctl", "disable", UNIT_MOUNTS, UNIT_OPENCODE])
    restored = removed = 0
    for path, record in sorted(manifest.get("files", {}).items()):
        dest = _root_path(root, path)
        if record.get("existed"):
            backup = backup_root / record["backup"]
            if not backup.is_file() or backup.is_symlink():
                raise InstallError("Missing rollback backup object")
            data = backup.read_bytes()
            if _sha256_bytes(data) != record["sha256"]:
                raise InstallError("Rollback backup checksum mismatch")
            _write_atomic(dest, data, record["mode"], record["uid"], record["gid"])
            restored += 1
        else:
            if dest.exists():
                if dest.is_symlink() or not dest.is_file():
                    raise InstallError("Refusing to remove non-regular installed file")
                dest.unlink()
                removed += 1
    state_path = _root_path(root, STATE_DIR) / INSTALL_STATE
    previous_state = backup_root / "previous-install-state.json"
    if previous_state.is_file() and not previous_state.is_symlink():
        _write_atomic(state_path, previous_state.read_bytes(), 0o600, 0, 0)
    elif state_path.exists():
        state_path.unlink()
    if production:
        _run(["systemctl", "daemon-reload"], check=True)
    return dict(result="PASS", backup_id=backup_id, restored=restored,
                removed=removed, production=production)


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", help="explicit verified research mount inventory")
    parser.add_argument("--expected-count", type=int, default=mounts.DEFAULT_EXPECTED_COUNT)
    parser.add_argument("--source-root", default=mounts.DEFAULT_SOURCE_ROOT)
    parser.add_argument("--target-root", default=mounts.DEFAULT_TARGET_ROOT)
    parser.add_argument("--research-mode", choices=("mounts", "direct"), default="mounts")
    parser.add_argument("--direct-source-root", default="/srv/geocities/sources/research")
    parser.add_argument("--srv-root", default="/srv/geocities")
    parser.add_argument("--home", default="/home/geocities")
    parser.add_argument("--workdir", default="/home/geocities/GeoCities")
    parser.add_argument("--opencode-bin", default="/home/geocities/.opencode/bin/opencode")
    parser.add_argument("--config-dir", default="/home/geocities/.config/opencode")
    parser.add_argument("--data-dir", default="/home/geocities/.local/share/opencode")
    parser.add_argument("--state-dir", default="/home/geocities/.local/state/opencode")
    parser.add_argument("--user", default="geocities")
    parser.add_argument("--group", default="geocities")
    parser.add_argument("--port", type=int, default=49374)
    parser.add_argument("--bindfs", default=mounts.DEFAULT_BINDFS)
    parser.add_argument("--umount", default=mounts.DEFAULT_UMOUNT)
    parser.add_argument("--root-prefix", default="/",
                        help="staging/test root prefix; non-/ skips systemd operations")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-enable", dest="enable", action="store_false", default=True)
    parser.add_argument("--start-mounts", action="store_true",
                        help="after install, start the research mounts unit (never starts OpenCode)")
    parser.add_argument("--rollback", metavar="BACKUP_ID")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.rollback:
            result = rollback(args, args.rollback)
        else:
            if not args.inventory:
                raise InstallError("--inventory is required unless using --rollback")
            result = install(args)
    except (InstallError, mounts.Geo49Error, OSError, ValueError) as error:
        print("GEO49_INSTALL_FAIL " + str(error), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2) if args.json else "GEO49_INSTALL_" + result["result"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
