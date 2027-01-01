"""GEO49 owner-run transactional installer/rollback planner.

Production installation must be run from a root-controlled, checksum-verified
release package; rollback and installed helpers never import code from an
agent-writable checkout. Staging via --root-prefix is for synthetic tests only.
"""

import argparse
import ast
import datetime
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from . import mounts
except ImportError:  # installed standalone root-owned utility
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import geo49_mounts as mounts

GEO49_VERSION = "1.1.0"
PYTHON = "/usr/bin/python3"
LIBEXEC_DIR = "/usr/local/libexec/geocities"
CONFIG_DIR = "/etc/geocities"
SYSTEMD_DIR = "/etc/systemd/system"
STATE_DIR = "/var/lib/geocities/geo49"
INVENTORY_DEST = f"{CONFIG_DIR}/research-mounts.tsv"
STORAGE_IDENTITY_DEST = f"{CONFIG_DIR}/storage-identity.json"
UNIT_MOUNTS = "geocities-research-mounts.service"
UNIT_OPENCODE = "geocities-opencode.service"
MANAGED_UNITS = (UNIT_MOUNTS, UNIT_OPENCODE)
INSTALL_STATE = "install-state.json"
UUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\Z")
BACKUP_ID_RE = re.compile(r"[0-9A-Za-z._-]{1,80}\Z")
ALLOWED_INSTALL_PREFIXES = (LIBEXEC_DIR + "/", CONFIG_DIR + "/", SYSTEMD_DIR + "/",
                            STATE_DIR + "/")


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


def verify_package_manifest(package_root):
    root = Path(package_root)
    root_info = os.lstat(root)
    if stat.S_ISLNK(root_info.st_mode) or not stat.S_ISDIR(root_info.st_mode):
        raise InstallError("Package root must be a real directory")
    manifest = root / "MANIFEST.sha256"
    try:
        manifest_info = os.lstat(manifest)
    except OSError as error:
        raise InstallError("Package manifest missing") from error
    if stat.S_ISLNK(manifest_info.st_mode) or not stat.S_ISREG(manifest_info.st_mode):
        raise InstallError("Package manifest must be a regular file")
    manifest_bytes = manifest.read_bytes()
    entries = {}
    for number, raw in enumerate(manifest_bytes.decode("utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        match = re.fullmatch(r"([0-9a-f]{64})  ([^\x00]+)", raw)
        if not match:
            raise InstallError(f"Malformed package manifest line {number}")
        digest, relative = match.groups()
        if relative.startswith("/") or ".." in Path(relative).parts or "\\" in relative:
            raise InstallError("Unsafe package manifest path")
        if relative == "MANIFEST.sha256" or relative in entries:
            raise InstallError("Duplicate or self-referential package manifest entry")
        path = root / relative
        current = root
        for part in Path(relative).parts:
            current = current / part
            info = os.lstat(current)
            if stat.S_ISLNK(info.st_mode):
                raise InstallError("Package contains a symlink")
        if not info.st_mode or not stat.S_ISREG(info.st_mode):
            raise InstallError("Package manifest entry is not a regular file")
        if _sha256_file(path) != digest:
            raise InstallError("Package checksum mismatch")
        entries[relative] = digest
    actual = set()
    for directory, dirs, files in os.walk(root):
        for name in dirs:
            if os.path.islink(os.path.join(directory, name)):
                raise InstallError("Package contains a symlinked directory")
        for name in files:
            path = Path(directory) / name
            relative = path.relative_to(root).as_posix()
            if relative == "MANIFEST.sha256":
                continue
            actual.add(relative)
    if actual != set(entries):
        raise InstallError("Package manifest does not cover exact file set")
    return dict(manifest_sha256=_sha256_bytes(manifest_bytes), files=entries)


def verify_root_controlled_package(package_root):
    root = Path(package_root).resolve(strict=True)
    # Every component from / to package root must be root-owned and not group/world writable.
    current = Path("/")
    for part in root.parts[1:]:
        current = current / part
        info = os.lstat(current)
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise InstallError("Package path contains symlink or non-directory")
        if info.st_uid != 0 or info.st_mode & 0o022:
            raise InstallError("Package path is not root-controlled")
    for directory, dirs, files in os.walk(root):
        for name in dirs + files:
            info = os.lstat(os.path.join(directory, name))
            if stat.S_ISLNK(info.st_mode):
                raise InstallError("Package contains symlink")
            if info.st_uid != 0:
                raise InstallError("Package files must be root-owned")
            if info.st_mode & 0o022:
                raise InstallError("Package files must not be group/world writable")
    return root


class PackageSources:
    def __init__(self, kind, root, manifest=None):
        self.kind = kind
        self.root = root
        self.manifest = manifest


def resolve_package_sources(package_root=None, repo_root=None, *, production=False):
    if package_root is not None:
        root = Path(package_root).resolve(strict=True)
        manifest = verify_package_manifest(root)
        ln = root / "lib"
        templates = root / "systemd"
        if not ln.is_dir() or not templates.is_dir():
            raise InstallError("Release package layout incomplete")
        if production:
            verify_root_controlled_package(root)
        return PackageSources("release", root, manifest), ln, templates
    here = Path(__file__).resolve().parent
    candidate = here.parent
    if ((candidate / "MANIFEST.sha256").is_file() and (candidate / "lib").is_dir() and
            (candidate / "systemd").is_dir()):
        manifest = verify_package_manifest(candidate)
        if production:
            verify_root_controlled_package(candidate)
        return PackageSources("release", candidate, manifest), candidate / "lib", candidate / "systemd"
    if production:
        raise InstallError("Production installation requires verified root-controlled release package")
    repo = Path(repo_root) if repo_root else Path(__file__).resolve().parents[2]
    modules = repo / "geocities_rebuild" / "geo49"
    templates = repo / "deploy" / "geo49" / "systemd"
    if not modules.is_dir() or not templates.is_dir():
        raise InstallError("Development package layout missing")
    return PackageSources("development", repo, None), modules, templates


def _template_mapping(args):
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
        "@STORAGE_IDENTITY@": STORAGE_IDENTITY_DEST,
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
    leftover = sorted(set(re.findall(r"@[A-Z_]+@", result)))
    if leftover:
        raise InstallError("Unrendered template placeholders: " + ", ".join(leftover))
    return result


def _canonical_inventory(entries):
    lines = [mounts.INVENTORY_MARKER]
    for entry in entries:
        lines.append(f"{entry['name']}\t{entry['source']}\t{entry['target']}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def _storage_identity(args):
    if not UUID_RE.fullmatch(getattr(args, "storage_uuid", "") or ""):
        raise InstallError("A valid --storage-uuid is required")
    source = getattr(args, "storage_source", "/dev/mapper/geocities-data")
    if (not source.startswith("/") or "\x00" in source or
            any(character.isspace() for character in source)):
        raise InstallError("Invalid storage source")
    fstype = getattr(args, "storage_fstype", "ext4")
    if fstype != "ext4":
        raise InstallError("Only the approved ext4 storage profile is supported")
    options = [item for item in getattr(args, "storage_options", "rw,nosuid,nodev,noexec").split(",") if item]
    if not {"rw", "nosuid", "nodev", "noexec"} <= set(options):
        raise InstallError("Storage identity must require rw,nosuid,nodev,noexec")
    return dict(version=1, mountpoint=args.srv_root, source=source, fstype=fstype,
                uuid=args.storage_uuid, options=options)


def _group_id(group):
    try:
        import grp
        return grp.getgrnam(group).gr_gid
    except (ImportError, KeyError):
        return None


def build_install_plan(args, repo_root=None, package_root=None):
    sources, module_dir, template_dir = resolve_package_sources(
        package_root if package_root is not None else getattr(args, "package_root", None),
        repo_root, production=False)
    entries = mounts.load_inventory(
        args.inventory, expected_count=args.expected_count,
        source_root=args.source_root, target_root=args.target_root)
    for entry in entries:
        source = Path(entry["source"])
        if not source.is_dir() or source.is_symlink():
            raise InstallError(f"Inventory source is not a real directory: {entry['name']}")
    mapping = _template_mapping(args)
    mounts_unit = _render_template(
        (template_dir / "geocities-research-mounts.service.in").read_text(encoding="utf-8"),
        mapping)
    opencode_unit = _render_template(
        (template_dir / "geocities-opencode.service.in").read_text(encoding="utf-8"),
        mapping)
    names = ("geo49_mounts.py", "geo49_preflight.py", "geo49_install.py", "geo49_migration.py")
    if sources.kind == "release":
        module_bytes = {name: (module_dir / name).read_bytes() for name in names}
    else:
        module_bytes = {
            "geo49_mounts.py": (module_dir / "mounts.py").read_bytes(),
            "geo49_preflight.py": (module_dir / "preflight.py").read_bytes(),
            "geo49_install.py": (module_dir / "install.py").read_bytes(),
            "geo49_migration.py": (module_dir / "migration.py").read_bytes(),
        }
    identity = json.dumps(_storage_identity(args), indent=2, sort_keys=True).encode() + b"\n"
    plan = {}
    for name in names:
        plan[f"{LIBEXEC_DIR}/{name}"] = dict(bytes=module_bytes[name], mode=0o755,
                                             uid=0, gid=0)
    plan[INVENTORY_DEST] = dict(bytes=_canonical_inventory(entries), mode=0o640,
                                uid=0, gid=_group_id(args.group))
    plan[STORAGE_IDENTITY_DEST] = dict(bytes=identity, mode=0o644, uid=0, gid=0)
    plan[f"{SYSTEMD_DIR}/{UNIT_MOUNTS}"] = dict(bytes=mounts_unit.encode("utf-8"),
                                                mode=0o644, uid=0, gid=0)
    plan[f"{SYSTEMD_DIR}/{UNIT_OPENCODE}"] = dict(bytes=opencode_unit.encode("utf-8"),
                                                  mode=0o644, uid=0, gid=0)
    return plan, entries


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
        if os.geteuid() == 0 and uid is not None and gid is not None:
            os.chown(temporary, uid, gid)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _run_command(argv, runner=None, env=None):
    run = runner or subprocess.run
    try:
        return run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                   text=True, check=False, env=env)
    except OSError as error:
        raise InstallError(f"Cannot execute {argv[0]}") from error


def _run_required(argv, runner=None, env=None, label=None):
    result = _run_command(argv, runner, env=env)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()[:300]
        raise InstallError(f"Required command failed ({label or argv[0]}): {detail}")
    return result


def _unit_states(runner):
    states = {}
    for unit in MANAGED_UNITS:
        result = _run_required(["systemctl", "show", "--property=LoadState,ActiveState,UnitFileState", unit],
                               runner, label="systemctl show")
        state = {}
        for line in result.stdout.splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                state[key.strip()] = value.strip()
        if not {"LoadState", "ActiveState", "UnitFileState"} <= set(state):
            raise InstallError("Incomplete systemd unit state")
        states[unit] = state
    return states


def _is_active_state(value):
    return value in ("active", "activating", "reloading")


def _verify_stopped(unit, runner):
    result = _run_command(["systemctl", "is-active", unit], runner)
    output = (result.stdout or "").strip()
    if output in ("active", "activating", "reloading"):
        raise InstallError("Unit did not stop")


def _verify_enablement(unit, desired, runner):
    result = _run_command(["systemctl", "is-enabled", unit], runner)
    output = (result.stdout or "").strip()
    if desired in ("enabled", "enabled-runtime"):
        if result.returncode != 0 or output not in ("enabled", "enabled-runtime"):
            raise InstallError("Unit enablement verification failed")
    elif desired == "disabled":
        if output != "disabled":
            raise InstallError("Unit disablement verification failed")
    elif desired in ("static", "indirect", "generated"):
        if output != desired:
            raise InstallError("Unit fixed enablement verification failed")
    elif desired in ("not-found", "masked"):
        if output not in ("not-found", "masked") and not (result.returncode != 0 and not output):
            if desired == "not-found" and output not in ("not-found", ""):
                raise InstallError("Unit absence verification failed")
    else:
        # Unknown systemd state: require exact output match or explicit absent.
        if output != desired and not (result.returncode != 0 and not output):
            raise InstallError("Unit enablement state mismatch")


def _verify_live_storage(args, runner=None):
    if not UUID_RE.fullmatch(args.storage_uuid):
        raise InstallError("Invalid approved storage UUID")
    result = _run_required(["findmnt", "-rn", "-o", "UUID,SOURCE,FSTYPE,OPTIONS",
                            "--target", args.srv_root], runner, label="findmnt storage")
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    if len(lines) != 1:
        raise InstallError("Expected one approved storage mount")
    parts = lines[0].split()
    if len(parts) < 4:
        raise InstallError("Incomplete storage mount identity")
    uuid_value, source, fstype, options = parts[0], parts[1], parts[2], parts[3]
    expected_options = set(args.storage_options.split(","))
    if (uuid_value.lower() != args.storage_uuid.lower() or source != args.storage_source or
            fstype != args.storage_fstype or
            not expected_options <= set(options.split(","))):
        raise InstallError("Live storage mount does not match approved filesystem identity")


def _compile_planned_scripts(plan):
    for path, spec in plan.items():
        if path.startswith(LIBEXEC_DIR + "/") and path.endswith(".py"):
            try:
                compile(spec["bytes"].decode("utf-8"), path, "exec")
            except (SyntaxError, UnicodeError) as error:
                raise InstallError("Planned script fails syntax validation") from error


def _stage_and_verify_units(plan, runner, env=None):
    with tempfile.TemporaryDirectory(prefix="geo49-unit-verify-") as directory:
        staged = []
        for unit in MANAGED_UNITS:
            path = Path(directory) / unit
            path.write_bytes(plan[f"{SYSTEMD_DIR}/{unit}"]["bytes"])
            os.chmod(path, 0o644)
            staged.append(str(path))
        verify_env = dict(os.environ)
        verify_env["SYSTEMD_UNIT_PATH"] = (
            directory + ":/run/systemd/generator:/etc/systemd/system:/usr/lib/systemd/system")
        _run_required(["systemd-analyze", "verify", "--man=no", *staged], runner,
                      env=verify_env, label="systemd-analyze verify")


def _check_destination_files(root, plan):
    for path in plan:
        if not path.startswith(ALLOWED_INSTALL_PREFIXES):
            raise InstallError("Planned path outside allowed managed prefixes")
        dest = _root_path(root, path)
        current = root
        for part in Path(path).parts[:-1]:
            current = current / part
            if current.exists() and (current.is_symlink() or not current.is_dir()):
                raise InstallError("Unsafe managed destination ancestor")
        if dest.exists() or dest.is_symlink():
            info = os.lstat(dest)
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
                raise InstallError("Refusing to replace non-regular managed file")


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


def _create_backup(root, plan, changed, previous_state_bytes, unit_states):
    backup_id = _new_backup_id(root)
    state_root = _root_path(root, STATE_DIR)
    backup_root = state_root / "backups" / backup_id
    (backup_root / "files").mkdir(parents=True, mode=0o700)
    manifest = dict(version=2, backup_id=backup_id, package_version=GEO49_VERSION,
                    files={}, previous_install_state=previous_state_bytes is not None,
                    unit_states=unit_states)
    for path in changed:
        dest = _root_path(root, path)
        record = dict(existed=False, mode=None, uid=None, gid=None, sha256=None)
        if dest.exists():
            info = os.lstat(dest)
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
                raise InstallError(f"Refusing to backup non-regular file: {path}")
            backup_name = "files/" + _relative_backup_name(path)
            backup_target = backup_root / backup_name
            backup_target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(dest, backup_target)
            os.chmod(backup_target, 0o600)
            record = dict(existed=True, mode=stat.S_IMODE(info.st_mode),
                          uid=info.st_uid, gid=info.st_gid,
                          sha256=_sha256_file(dest), backup=backup_name)
        manifest["files"][path] = record
    if previous_state_bytes is not None:
        (backup_root / "previous-install-state.json").write_bytes(previous_state_bytes)
        os.chmod(backup_root / "previous-install-state.json", 0o600)
    (backup_root / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.chmod(backup_root / "manifest.json", 0o600)
    if os.geteuid() == 0:
        for path in (backup_root, backup_root / "files"):
            os.chown(path, 0, 0)
    return backup_id


def _load_rollback_manifest(root, backup_id):
    if not BACKUP_ID_RE.fullmatch(backup_id):
        raise InstallError("Unsafe backup identifier")
    backup_root = _root_path(root, STATE_DIR) / "backups" / backup_id
    manifest_path = backup_root / "manifest.json"
    if not manifest_path.is_file() or manifest_path.is_symlink():
        raise InstallError("Missing rollback manifest")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise InstallError("Invalid rollback manifest") from error
    if not isinstance(manifest, dict) or manifest.get("version") not in (1, 2) \
            or manifest.get("backup_id") != backup_id:
        raise InstallError("Invalid rollback manifest identity")
    files = manifest.get("files")
    if not isinstance(files, dict):
        raise InstallError("Invalid rollback file manifest")
    backups = {}
    for path, record in files.items():
        if (not isinstance(path, str) or not path.startswith(ALLOWED_INSTALL_PREFIXES) or
                not isinstance(record, dict)):
            raise InstallError("Unsafe rollback destination")
        if record.get("existed"):
            backup_relative = record.get("backup")
            if (not isinstance(backup_relative, str) or
                    not backup_relative.startswith("files/") or
                    ".." in Path(backup_relative).parts or
                    backup_relative.startswith("/")):
                raise InstallError("Unsafe rollback backup reference")
            backup_path = backup_root / backup_relative
            try:
                info = os.lstat(backup_path)
            except OSError as error:
                raise InstallError("Missing rollback backup object") from error
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
                raise InstallError("Rollback backup object must be a regular file")
            data = backup_path.read_bytes()
            if _sha256_bytes(data) != record.get("sha256"):
                raise InstallError("Rollback backup checksum mismatch")
            if not isinstance(record.get("mode"), int) or not isinstance(record.get("uid"), int) \
                    or not isinstance(record.get("gid"), int):
                raise InstallError("Invalid rollback metadata")
            backups[path] = data
    previous_state = None
    if manifest.get("previous_install_state"):
        previous_path = backup_root / "previous-install-state.json"
        if not previous_path.is_file() or previous_path.is_symlink():
            raise InstallError("Missing previous install state in rollback")
        previous_state = previous_path.read_bytes()
    unit_states = manifest.get("unit_states", {})
    if unit_states is None:
        unit_states = {}
    if not isinstance(unit_states, dict) or set(unit_states) - set(MANAGED_UNITS):
        raise InstallError("Invalid rollback unit states")
    for unit, state in unit_states.items():
        if (not isinstance(state, dict) or
                not {"LoadState", "ActiveState", "UnitFileState"} <= set(state) or
                not all(isinstance(value, str) for value in state.values())):
            raise InstallError("Incomplete rollback unit state")
    return manifest, backups, previous_state, unit_states


def _stop_current_units_for_rollback(runner, pre_states):
    stopped = []
    current = _unit_states(runner)
    for unit in MANAGED_UNITS:
        pre_active = _is_active_state(pre_states.get(unit, {}).get("ActiveState", "inactive"))
        current_active = _is_active_state(current[unit]["ActiveState"])
        if current_active and not pre_active:
            result = _run_command(["systemctl", "stop", unit], runner)
            if result.returncode != 0:
                for prior in reversed(stopped):
                    if not _is_active_state(pre_states.get(prior, {}).get("ActiveState", "inactive")):
                        _run_command(["systemctl", "start", prior], runner)
                raise InstallError("Required unit stop failed; rollback aborted before file changes")
            _verify_stopped(unit, runner)
            stopped.append(unit)
    for unit in MANAGED_UNITS:
        desired_enable = pre_states.get(unit, {}).get("UnitFileState", "not-found")
        if current[unit].get("UnitFileState") == "enabled" and desired_enable not in ("enabled", "enabled-runtime"):
            result = _run_command(["systemctl", "disable", unit], runner)
            if result.returncode != 0:
                for prior in reversed(stopped):
                    _run_command(["systemctl", "start", prior], runner)
                raise InstallError("Required unit disable failed; rollback aborted")
            check = _run_command(["systemctl", "is-enabled", unit], runner)
            if (check.stdout or "").strip() in ("enabled", "enabled-runtime"):
                for prior in reversed(stopped):
                    _run_command(["systemctl", "start", prior], runner)
                raise InstallError("Unit disablement verification failed")
    return stopped


def _restore_unit_states(pre_states, runner):
    if not pre_states:
        return
    current = _unit_states(runner)
    for unit in MANAGED_UNITS:
        state = pre_states.get(unit)
        if not isinstance(state, dict):
            continue
        desired_enable = state.get("UnitFileState", "not-found")
        if desired_enable in ("enabled", "enabled-runtime"):
            if current[unit].get("UnitFileState") != desired_enable:
                _run_required(["systemctl", "enable", unit], runner, label="systemctl enable restore")
        elif desired_enable == "disabled":
            if current[unit].get("UnitFileState") != "disabled":
                _run_required(["systemctl", "disable", unit], runner, label="systemctl disable restore")
        _verify_enablement(unit, desired_enable, runner)
        desired_active = _is_active_state(state.get("ActiveState", "inactive"))
        status = _run_command(["systemctl", "is-active", unit], runner)
        is_active = (status.stdout or "").strip() in ("active", "activating", "reloading")
        if desired_active:
            if not is_active:
                _run_required(["systemctl", "start", unit], runner, label="systemctl start restore")
            status = _run_required(["systemctl", "is-active", unit], runner, label="systemctl is-active restore")
            if (status.stdout or "").strip() != "active":
                raise InstallError("Unit active state restoration verification failed")
        else:
            if is_active:
                _run_required(["systemctl", "stop", unit], runner, label="systemctl stop restore")
                _verify_stopped(unit, runner)


def install(args, *, repo_root=None, package_root=None, production_override=None,
            require_root=True, enforce_package_owner=True, systemd_runner=None):
    root = Path(args.root_prefix)
    production = (_systemctl_available(root) if production_override is None else production_override)
    if production and require_root and os.geteuid() != 0:
        raise InstallError("Production installation requires root approval")
    sources, module_dir, template_dir = resolve_package_sources(
        package_root if package_root is not None else getattr(args, "package_root", None),
        repo_root, production=bool(production and enforce_package_owner))
    if production and sources.manifest is not None:
        expected_manifest = getattr(args, "expected_manifest_sha256", None)
        if (not isinstance(expected_manifest, str) or
                not re.fullmatch(r"[0-9a-fA-F]{64}", expected_manifest) or
                expected_manifest.lower() != sources.manifest["manifest_sha256"]):
            raise InstallError("Release manifest hash does not match approved expected checksum")
    # Reuse resolved sources for plan generation.
    saved_entries = mounts.load_inventory(args.inventory, expected_count=args.expected_count,
                                          source_root=args.source_root,
                                          target_root=args.target_root)
    for entry in saved_entries:
        source = Path(entry["source"])
        if not source.is_dir() or source.is_symlink():
            raise InstallError(f"Inventory source is not a real directory: {entry['name']}")
    plan, entries = build_install_plan(args, repo_root, package_root=sources.root if sources.kind == "release" else None)
    _compile_planned_scripts(plan)
    summary_identity = _storage_identity(args)
    if production:
        _verify_live_storage(args, systemd_runner)
        _stage_and_verify_units(plan, systemd_runner)
    _check_destination_files(root, plan)
    summary = dict(version=GEO49_VERSION, dry_run=bool(args.dry_run),
                   root_prefix=str(root), entries=len(entries),
                   package_kind=sources.kind,
                   package_manifest_sha256=sources.manifest["manifest_sha256"] if sources.manifest else None,
                   files={path: dict(sha256=_sha256_bytes(spec["bytes"]),
                                     mode=oct(spec["mode"]), bytes=len(spec["bytes"]))
                          for path, spec in sorted(plan.items())})
    if args.dry_run:
        summary.update(result="DRY_RUN", backup_id=None, changed=[], unchanged=[])
        return summary
    unit_states = _unit_states(systemd_runner) if production else {}
    _ensure_root_dirs(root, args)
    state_root = _root_path(root, STATE_DIR)
    state_path = state_root / INSTALL_STATE
    previous_state_bytes = state_path.read_bytes() if state_path.exists() else None
    changed, unchanged = [], []
    for path, spec in sorted(plan.items()):
        dest = _root_path(root, path)
        if dest.exists() and not dest.is_symlink() and dest.read_bytes() == spec["bytes"]:
            unchanged.append(path)
            os.chmod(dest, spec["mode"])
            if os.geteuid() == 0 and spec["gid"] is not None:
                os.chown(dest, spec["uid"], spec["gid"])
        else:
            changed.append(path)
    backup_id = None
    if changed or production:
        backup_id = _create_backup(root, plan, changed, previous_state_bytes, unit_states)
    try:
        for path in changed:
            spec = plan[path]
            _write_atomic(_root_path(root, path), spec["bytes"], spec["mode"],
                          spec["uid"], spec["gid"])
        if changed or previous_state_bytes is None or production:
            new_state = dict(version=2, geo49_version=GEO49_VERSION,
                             installed_at=datetime.datetime.now(
                                 datetime.timezone.utc).isoformat(),
                             backup_id=backup_id,
                             package_manifest_sha256=summary["package_manifest_sha256"],
                             inventory_sha256=_sha256_bytes(plan[INVENTORY_DEST]["bytes"]),
                             storage_identity=summary_identity,
                             files={path: dict(sha256=_sha256_bytes(spec["bytes"]),
                                               mode=spec["mode"], bytes=len(spec["bytes"]))
                                    for path, spec in sorted(plan.items())})
            _write_atomic(state_path, (json.dumps(new_state, indent=2, sort_keys=True) + "\n").encode(),
                          0o600, 0, 0)
        if production:
            _run_required(["systemctl", "daemon-reload"], systemd_runner, label="systemctl daemon-reload")
            if args.enable:
                units_to_enable = [UNIT_OPENCODE]
                if args.research_mode == "mounts":
                    units_to_enable.insert(0, UNIT_MOUNTS)
                _run_required(["systemctl", "enable", *units_to_enable], systemd_runner,
                              label="systemctl enable")
                for unit in units_to_enable:
                    _verify_enablement(unit, "enabled", systemd_runner)
            if args.start_mounts and args.research_mode == "mounts":
                _run_required(["systemctl", "start", UNIT_MOUNTS], systemd_runner,
                              label="systemctl start mounts")
            # Verify previously active units remain active after reload.
            for unit in MANAGED_UNITS:
                if unit_states[unit]["ActiveState"] == "active":
                    status = _run_required(["systemctl", "is-active", unit], systemd_runner,
                                           label="systemctl is-active pre-existing")
                    if (status.stdout or "").strip() != "active":
                        raise InstallError("Pre-existing active unit did not remain active")
        summary.update(result="PASS", backup_id=backup_id, changed=changed,
                       unchanged=unchanged, production=production)
        return summary
    except Exception as error:
        if backup_id is not None:
            try:
                rollback(args, backup_id, repo_root=repo_root, package_root=package_root,
                         production_override=production, require_root=False,
                         systemd_runner=systemd_runner)
            except Exception as rollback_error:
                raise InstallError(f"Install failed and rollback also failed: {rollback_error}") from error
            # Rollback restored pre-existing state; report original failure.
            raise InstallError(f"Install failed and was rolled back: {error}") from error
        raise


def rollback(args, backup_id, *, repo_root=None, package_root=None,
             production_override=None, require_root=True, systemd_runner=None):
    root = Path(args.root_prefix)
    production = (_systemctl_available(root) if production_override is None else production_override)
    if production and require_root and os.geteuid() != 0:
        raise InstallError("Production rollback requires root approval")
    manifest, backups, previous_state, pre_states = _load_rollback_manifest(root, backup_id)
    if production and (manifest.get("version") != 2 or not pre_states):
        raise InstallError("Legacy rollback manifest lacks service states; use manual recovery")
    # All rollback material is validated before touching live services/files.
    if production:
        _stop_current_units_for_rollback(systemd_runner, pre_states)
    restored = removed = 0
    for path, record in sorted(manifest.get("files", {}).items()):
        dest = _root_path(root, path)
        if record.get("existed"):
            _write_atomic(dest, backups[path], record["mode"], record["uid"], record["gid"])
            restored += 1
        else:
            if dest.exists():
                info = os.lstat(dest)
                if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
                    raise InstallError("Refusing to remove non-regular installed file")
                dest.unlink()
                removed += 1
    state_path = _root_path(root, STATE_DIR) / INSTALL_STATE
    if previous_state is not None:
        _write_atomic(state_path, previous_state, 0o600, 0, 0)
    elif state_path.exists():
        state_path.unlink()
    if production:
        _run_required(["systemctl", "daemon-reload"], systemd_runner,
                      label="systemctl daemon-reload rollback")
        _restore_unit_states(pre_states, systemd_runner)
    return dict(result="PASS", backup_id=backup_id, restored=restored,
                removed=removed, production=production,
                restored_unit_states=bool(pre_states))


def _systemctl_available(root_prefix):
    return Path(root_prefix).resolve() == Path("/")


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", help="explicit verified research mount inventory")
    parser.add_argument("--expected-count", type=int, default=mounts.DEFAULT_EXPECTED_COUNT)
    parser.add_argument("--source-root", default=mounts.DEFAULT_SOURCE_ROOT)
    parser.add_argument("--target-root", default=mounts.DEFAULT_TARGET_ROOT)
    parser.add_argument("--research-mode", choices=("mounts", "direct"), default="mounts")
    parser.add_argument("--direct-source-root", default="/srv/geocities/sources/research")
    parser.add_argument("--srv-root", default="/srv/geocities")
    parser.add_argument("--storage-uuid", required=False)
    parser.add_argument("--storage-source", default="/dev/mapper/geocities-data")
    parser.add_argument("--storage-fstype", default="ext4")
    parser.add_argument("--storage-options", default="rw,nosuid,nodev,noexec")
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
    parser.add_argument("--package-root", help="root-controlled release package directory")
    parser.add_argument("--expected-manifest-sha256",
                        help="published SHA-256 of the release MANIFEST.sha256")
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
