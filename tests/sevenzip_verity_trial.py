"""Test-only Linux x86-64 fs-verity and one-descriptor-window experiment."""
from dataclasses import dataclass
import errno
import fcntl
import hashlib
import os
import stat
import struct

# Linux UAPI include/uapi/linux/fsverity.h, x86-64 ioctl encoding.
ENABLE_VERITY = 0x40806685
MEASURE_VERITY = 0xc0046686
ENABLE_ARG = struct.pack("<IIIIQIIQ11Q", 1, 1, 4096, 0, 0, 0, 0, 0, *([0]*11))
MAX_VOLUME = 1024 * 1024
MAX_VOLUMES = 8
CHUNK = 65536


class VerityUnavailable(OSError):
    """The enable ioctl specifically is unavailable or not permitted."""


def name_for(ordinal):
    if type(ordinal) is not int or not 1 <= ordinal <= MAX_VOLUMES:
        raise ValueError("Invalid synthetic ordinal")
    return f"synthetic-{ordinal:03d}"


def measure(fd):
    data = bytearray(struct.pack("<HH", 0, 32) + bytes(32))
    fcntl.ioctl(fd, MEASURE_VERITY, data, True)
    if struct.unpack_from("<HH", data) != (1, 32):
        raise ValueError("Unexpected verity digest")
    return bytes(data[4:])


def identity(fd):
    s = os.fstat(fd)
    if (not stat.S_ISREG(s.st_mode) or s.st_nlink != 1
            or fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE != os.O_RDONLY):
        raise ValueError("Not a read-only single-link regular descriptor")
    return s.st_dev, s.st_ino, s.st_size


def stream_digest(fd, size):
    digest = hashlib.sha256()
    offset = 0
    while offset < size:
        block = os.pread(fd, min(CHUNK, size-offset), offset)
        if not block:
            raise ValueError("Short synthetic source")
        digest.update(block)
        offset += len(block)
    if os.pread(fd, 1, offset):
        raise ValueError("Extra synthetic source bytes")
    return digest.digest()


@dataclass(frozen=True)
class Pin:
    ordinal: int
    device: int
    inode: int
    size: int
    sha256: bytes
    verity: bytes

    def __post_init__(self):
        name_for(self.ordinal)
        if (any(type(n) is not int or n < 0 for n in
                (self.device, self.inode, self.size))
                or not 0 < self.size <= MAX_VOLUME
                or any(type(d) is not bytes or len(d) != 32
                       for d in (self.sha256, self.verity))):
            raise ValueError("Invalid synthetic pin")


def create_fixture(directory, ordinal, payload, expected_sha256):
    """Create a NEW synthetic file only; no original input or external paths."""
    name = name_for(ordinal)
    if (type(payload) is not bytes or not 0 < len(payload) <= MAX_VOLUME
            or hashlib.sha256(payload).digest() != expected_sha256):
        raise ValueError("Synthetic fixture digest or size")
    # Exclusive creation, caller owns a disposable private test directory.
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600, dir_fd=directory)
    with os.fdopen(fd, "wb") as writer:
        for offset in range(0, len(payload), CHUNK):
            writer.write(payload[offset:offset+CHUNK])
        writer.flush()
        os.fsync(writer.fileno())
        s = os.fstat(writer.fileno())
        original = (s.st_dev, s.st_ino, s.st_size)
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    try:
        if identity(fd) != original or original[2] != len(payload):
            raise ValueError("Synthetic fixture replaced before seal")
        try:
            fcntl.ioctl(fd, ENABLE_VERITY, ENABLE_ARG)
        except OSError as exc:
            if exc.errno in (errno.ENOTTY, errno.EOPNOTSUPP, errno.ENOSYS,
                             errno.EPERM, errno.EACCES):
                raise VerityUnavailable(exc.errno, exc.strerror) from exc
            raise
        verity = measure(fd)
        if (stream_digest(fd, len(payload)) != expected_sha256
                or identity(fd) != original or measure(fd) != verity):
            raise ValueError("Synthetic fixture fixity after seal")
        return Pin(ordinal, *original, expected_sha256, verity)
    finally:
        os.close(fd)


class Window:
    """One open file per request, no decoder integration; caller owns dirfd."""
    def __init__(self, directory, pins, *, max_reads=64, max_bytes=2*MAX_VOLUME):
        self.directory = directory
        self.pins = tuple(pins)
        if (not 1 <= len(self.pins) <= MAX_VOLUMES
                or any(not isinstance(p, Pin) for p in self.pins)
                or [p.ordinal for p in self.pins] != list(range(1, len(self.pins)+1))
                or len({(p.device, p.inode) for p in self.pins}) != len(self.pins)
                or type(max_reads) is not int or not 1 <= max_reads <= 64
                or type(max_bytes) is not int or not 1 <= max_bytes <= 2*MAX_VOLUME):
            raise ValueError("Invalid synthetic descriptor window")
        self.max_reads, self.max_bytes = max_reads, max_bytes
        self.reads = self.work = 0
        self.failed = False

    @staticmethod
    def verify(fd, pin):
        if (identity(fd) != (pin.device, pin.inode, pin.size)
                or measure(fd) != pin.verity):
            raise ValueError("Synthetic snapshot identity mismatch")

    def read(self, ordinal, offset, size):
        if self.failed:
            raise ValueError("Synthetic descriptor window failed")
        try:
            if (type(ordinal) is not int or not 1 <= ordinal <= len(self.pins)
                    or type(offset) is not int or type(size) is not int
                    or offset < 0 or not 0 < size <= CHUNK):
                raise ValueError("Invalid synthetic read")
            pin = self.pins[ordinal-1]
            if (offset+size > pin.size or self.reads >= self.max_reads
                    or self.work+size > self.max_bytes):
                raise ValueError("Synthetic window budget")
            self.reads += 1
            self.work += size
            fd = os.open(name_for(ordinal), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                         dir_fd=self.directory)
            try:
                self.verify(fd, pin)
                block = os.pread(fd, size, offset)
                if len(block) != size:
                    raise ValueError("Short synthetic window read")
                self.verify(fd, pin)
                return block
            finally:
                os.close(fd)
        except (OSError, ValueError):
            self.failed = True
            raise
