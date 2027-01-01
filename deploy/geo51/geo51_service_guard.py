#!/usr/bin/python3
"""Read-only pre-start guard for the GEO51 persistent OpenCode service.

Installed root-owned and run as the unprivileged geocities user by systemd
ExecStartPre. It never writes files, never reads service secrets or database
contents and never opens a network connection.
"""
import os
import pwd
import stat
import sys

SRV_ROOT = "/srv/geocities"
OPENCODE_BIN = "/home/geocities/.opencode/bin/opencode"
PORT = 49374
EXPECTED_ENV = {
    "HOME": "/home/geocities",
    "XDG_CONFIG_HOME": "/srv/geocities/work/opencode/xdg-config",
    "XDG_DATA_HOME": "/srv/geocities/work/opencode/xdg-data",
    "XDG_STATE_HOME": "/srv/geocities/work/opencode/xdg-state",
    "XDG_CACHE_HOME": "/srv/geocities/work/opencode/xdg-cache",
    "TMPDIR": "/srv/geocities/work/tmp",
    "OPENCODE_DB": "/srv/geocities/work/opencode/xdg-data/opencode/opencode.db",
}
REQUIRED_DIRS = (
    "/srv/geocities/work/GeoCities",
    "/srv/geocities/work/opencode",
    "/srv/geocities/work/opencode/xdg-config/opencode",
    "/srv/geocities/work/opencode/xdg-data/opencode",
    "/srv/geocities/work/opencode/xdg-state/opencode",
    "/srv/geocities/work/opencode/xdg-cache/opencode",
    "/srv/geocities/work/tmp",
    "/srv/geocities/work/tmp/opencode",
)
REQUIRED_FILES = (
    "/srv/geocities/work/opencode/xdg-config/opencode/service.json",
    "/srv/geocities/work/opencode/xdg-data/opencode/opencode.db",
)
# Runtime state metadata is created when the server starts and removed on clean
# shutdown; it is optional before startup but validated when present.
OPTIONAL_RUNTIME_FILES = (
    "/srv/geocities/work/opencode/xdg-state/opencode/service.json",
)


class GuardError(Exception):
    pass


def _real_path(path):
    return os.path.realpath(path) == os.path.abspath(path)


def _mount_entry(mountinfo_path="/proc/self/mountinfo"):
    matches = []
    try:
        with open(mountinfo_path, encoding="utf-8") as stream:
            for line in stream:
                left, separator, right = line.partition(" - ")
                if not separator:
                    raise GuardError("malformed mountinfo")
                fields = left.split()
                tail = right.split()
                if len(fields) >= 6 and len(tail) >= 2 and fields[4] == SRV_ROOT:
                    matches.append((fields, tail))
    except OSError as error:
        raise GuardError("cannot read mount table") from error
    return matches


def _check_mount():
    if not _real_path(SRV_ROOT):
        raise GuardError("Samsung workspace path has a symlink ancestor")
    try:
        info = os.lstat(SRV_ROOT)
    except OSError as error:
        raise GuardError("Samsung workspace mount is missing") from error
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise GuardError("Samsung workspace must be a real directory")
    matches = _mount_entry()
    if len(matches) != 1:
        raise GuardError("Samsung workspace mount is absent or stacked")
    fields, tail = matches[0]
    if tail[0] != "ext4":
        raise GuardError("Samsung workspace mount is not ext4")
    options = set(fields[5].split(","))
    if not {"rw", "nosuid", "nodev", "noexec"} <= options:
        raise GuardError("Samsung workspace mount options mismatch")
    try:
        major, minor = (int(part) for part in fields[2].split(":"))
    except (ValueError, TypeError) as error:
        raise GuardError("Samsung workspace device identity invalid") from error
    if (os.major(info.st_dev), os.minor(info.st_dev)) != (major, minor):
        raise GuardError("Samsung workspace device mismatch")
    return info.st_dev


def _validate_runtime_file(path, srv_device, required):
    if not _real_path(path):
        raise GuardError("application file has a symlink ancestor")
    try:
        info = os.lstat(path)
    except FileNotFoundError as error:
        if required:
            raise GuardError("required application file is missing") from error
        return False
    except OSError as error:
        raise GuardError("application file metadata unavailable") from error
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise GuardError("application file is not a regular file")
    if info.st_dev != srv_device:
        raise GuardError("application file is not on the Samsung mount")
    if info.st_uid != os.geteuid():
        raise GuardError("application file ownership mismatch")
    if info.st_mode & 0o077:
        raise GuardError("application file permissions are too broad")
    return True


def _check_paths(srv_device):
    if not _real_path(OPENCODE_BIN):
        raise GuardError("OpenCode binary path has a symlink ancestor")
    try:
        binary = os.lstat(OPENCODE_BIN)
    except OSError as error:
        raise GuardError("OpenCode binary is missing") from error
    if stat.S_ISLNK(binary.st_mode) or not stat.S_ISREG(binary.st_mode):
        raise GuardError("OpenCode binary must be a regular file")
    if not os.access(OPENCODE_BIN, os.X_OK):
        raise GuardError("OpenCode binary is not executable")
    for path in REQUIRED_DIRS:
        if not _real_path(path):
            raise GuardError("application storage path has a symlink ancestor")
        try:
            info = os.lstat(path)
        except OSError as error:
            raise GuardError("required application directory is missing") from error
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise GuardError("required application directory is not a real directory")
        if info.st_dev != srv_device:
            raise GuardError("application storage path is not on the Samsung mount")
        if info.st_mode & 0o022:
            raise GuardError("application directory is group/world writable")
    for path in REQUIRED_FILES:
        _validate_runtime_file(path, srv_device, required=True)
    for path in OPTIONAL_RUNTIME_FILES:
        _validate_runtime_file(path, srv_device, required=False)


def _check_environment():
    for key, expected in EXPECTED_ENV.items():
        if os.environ.get(key) != expected:
            raise GuardError("service environment mismatch: " + key)


def _check_port():
    hex_port = f"{PORT:04X}"
    for path in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            with open(path, encoding="utf-8") as stream:
                header = next(stream, None)
                if header is None:
                    raise GuardError("listener inspection unavailable")
                for line in stream:
                    fields = line.split()
                    if len(fields) < 4 or fields[3] != "0A":
                        continue
                    local = fields[1]
                    if ":" in local and local.rsplit(":", 1)[1].upper() == hex_port:
                        raise GuardError("OpenCode port is already in use")
        except OSError as error:
            raise GuardError("listener inspection unavailable") from error


def _check_competing_server():
    try:
        proc_entries = os.listdir("/proc")
    except OSError as error:
        raise GuardError("process inspection unavailable") from error
    expected_binary = os.path.realpath(OPENCODE_BIN)
    own_uid = os.geteuid()
    for name in proc_entries:
        if not name.isdigit() or int(name) == os.getpid():
            continue
        try:
            if os.stat(f"/proc/{name}").st_uid != own_uid:
                continue
        except FileNotFoundError:
            continue
        except OSError as error:
            raise GuardError("process inspection unavailable") from error
        try:
            executable = os.path.realpath(os.readlink(f"/proc/{name}/exe"))
            with open(f"/proc/{name}/cmdline", "rb") as stream:
                raw = stream.read()
        except (FileNotFoundError, ProcessLookupError):
            continue
        except OSError as error:
            raise GuardError("process inspection unavailable") from error
        args = [part.decode("utf-8", "surrogateescape")
                for part in raw.split(b"\x00") if part]
        if (executable == expected_binary and args
                and "serve" in args and "--service" in args):
            raise GuardError("another OpenCode service process is already running")


def main():
    try:
        if os.geteuid() == 0:
            raise GuardError("guard must not run as root")
        try:
            account = pwd.getpwuid(os.geteuid()).pw_name
        except KeyError as error:
            raise GuardError("unknown service account") from error
        if account != "geocities":
            raise GuardError("guard must run as geocities")
        _check_environment()
        device = _check_mount()
        _check_paths(device)
        _check_port()
        _check_competing_server()
    except (GuardError, OSError) as error:
        print("GEO51_SERVICE_GUARD_FAIL " + str(error), file=sys.stderr)
        return 1
    print("GEO51_SERVICE_GUARD_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
