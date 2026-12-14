"""Read-only C4B capture primitives for an already-owned diagnostic group.

The caller must independently establish delegation, ownership and the private
namespace. This module never creates groups, writes controls, launches or kills
processes. Ordinary-file fixtures test identity checks, not kernel enforcement.
An O_PATH reference to cgroup.kill is identity evidence only, not a kill handle.
"""
import os
import re
import stat
from pathlib import Path

from sevenzip_native_contract import CONTROLS, DESCRIPTORS, MEMBERSHIP, MEMORY, FILES

CAP = 4096


def require(ok):
    if not ok:
        raise ValueError("Invalid diagnostic capture")


def bounded(fd, cap=CAP):
    data = bytearray()
    while len(data) <= cap:
        chunk = os.pread(fd, min(4096, cap+1-len(data)), len(data))
        if not chunk:
            return bytes(data)
        data.extend(chunk)
    raise ValueError("Diagnostic capture extent")


def identity(fd):
    """Read actual mount ID plus fstat identity; do not substitute st_dev."""
    before = os.fstat(fd)
    with open("/proc/self/fdinfo/"+str(fd), "rb") as f:
        raw = f.read(CAP+1)
    require(len(raw) <= CAP)
    rows = re.findall(rb"(?m)^mnt_id:\s*([0-9]+)$", raw)
    require(len(rows) == 1 and int(rows[0]) > 0)
    after = os.fstat(fd)
    require((before.st_dev, before.st_ino, before.st_mode) ==
            (after.st_dev, after.st_ino, after.st_mode))
    return dict(mount_id=int(rows[0]), device=after.st_dev, inode=after.st_ino)


def process_observation(pid):
    """Return observed PID/start ticks and immediate parent PID; no authority."""
    require(type(pid) is int and 0 < pid < (1 << 31))
    path = Path("/proc") / str(pid) / "stat"
    def read():
        with path.open("rb") as f:
            raw = f.read(CAP+1)
        require(len(raw) <= CAP and raw.startswith(str(pid).encode()+b" ("))
        # comm can contain spaces and parentheses, so split after last ')'.
        close = raw.rfind(b")")
        require(close > 0)
        fields = raw[close+2:].split()
        require(len(fields) >= 20 and fields[1].isdigit() and fields[19].isdigit())
        start = int(fields[19])
        require(start > 0)
        return dict(pid=pid, start_ticks=start), int(fields[1])
    first = read()
    require(read() == first)
    return first


class SnapshotReader:
    """Hold read descriptors for one supplied leaf; verify path binding each time."""
    def __init__(self, root_fd, leaf_fd):
        self.root = None
        self.leaf = None
        self.fds = {}
        try:
            self.root = os.dup(root_fd)
            self.leaf = os.dup(leaf_fd)
            require(stat.S_ISDIR(os.fstat(self.root).st_mode)
                    and stat.S_ISDIR(os.fstat(self.leaf).st_mode))
            self.root_identity = identity(self.root)
            self.group_identity = identity(self.leaf)
            for name in sorted(DESCRIPTORS):
                # Do not open a writable control or kill descriptor.
                flags = os.O_PATH if name == "cgroup.kill" else os.O_RDONLY | os.O_NONBLOCK
                self.fds[name] = os.open(name, flags | os.O_CLOEXEC | os.O_NOFOLLOW,
                                         dir_fd=self.leaf)
                require(stat.S_ISREG(os.fstat(self.fds[name]).st_mode))
            self.descriptors = {n: identity(fd) for n, fd in self.fds.items()}
            self.verify()
        except BaseException:
            self.close()
            raise

    def close(self):
        for fd in self.fds.values():
            os.close(fd)
        self.fds.clear()
        for attr in ("leaf", "root"):
            fd = getattr(self, attr)
            if fd is not None:
                os.close(fd)
                setattr(self, attr, None)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    @staticmethod
    def named_identity(directory, name, is_dir=False):
        fd = os.open(name, os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC,
                     dir_fd=directory)
        try:
            mode = os.fstat(fd).st_mode
            require(stat.S_ISDIR(mode) if is_dir else stat.S_ISREG(mode))
            return identity(fd)
        finally:
            os.close(fd)

    def verify(self):
        require(self.root is not None and self.leaf is not None)
        require(identity(self.root) == self.root_identity
                and identity(self.leaf) == self.group_identity
                and self.named_identity(self.root, "worker", True) == self.group_identity)
        captured = {}
        for name, fd in self.fds.items():
            observed = identity(fd)
            require(observed == self.descriptors[name]
                    and self.named_identity(self.leaf, name) == observed)
            captured[name] = observed
        require(set(captured) == DESCRIPTORS)
        return identity(self.leaf), captured

    def snapshot(self):
        before, descriptors_before = self.verify()
        def read(name):
            return bounded(self.fds[name]).decode("ascii")
        controls = {}
        for name, value in CONTROLS.items():
            raw = read(name)
            require(raw == value+"\n")
            controls[name] = value
        records = {n: read(n) for n in FILES}
        membership = {n: read(n) for n in MEMBERSHIP}
        memory = {n: read(n) for n in MEMORY}
        after, descriptors_after = self.verify()
        return dict(before=before, after=after, descriptors_before=descriptors_before,
                    descriptors_after=descriptors_after, controls=controls, records=records,
                    membership=membership, memory=memory)
