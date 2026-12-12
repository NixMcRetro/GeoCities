"""Phase 4 bounded read-only source discovery and explicit volume fixity pilot."""
import base64
import hashlib
import os
import re
import stat
from contextlib import contextmanager

MAX_ENTRIES = 20000
CHUNK = 1024 * 1024
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
PART = re.compile(rb"(.+\.(?:7z|tar))\.([0-9]{3,})$", re.DOTALL)

def raw_key(path):
    return base64.b64encode(path).decode("ascii")

def components(path):
    if not isinstance(path, bytes) or b"\0" in path:
        raise ValueError("Expected raw relative path bytes")
    parts = path.split(b"/")
    if any(p in (b"", b".", b"..") for p in parts):
        raise ValueError("Unsafe path")
    return parts

@contextmanager
def directory(root):
    # Reject symlinks in every component, including ancestors of the source.
    path = os.fsencode(os.path.abspath(root))
    fd = os.open(b"/", DIR_FLAGS)
    try:
        for part in path.split(b"/")[1:]:
            if not part:
                continue
            new = os.open(part, DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = new
        if path == b"/":
            raise ValueError("Source cannot be filesystem root")
        yield fd
    finally:
        os.close(fd)

def classify(path):
    match = PART.fullmatch(path)
    if match:
        stem, digits = match.groups()
        return ("7z-volume" if stem.endswith(b".7z") else "tar-segment",
                stem, int(digits))
    for suffix, kind in ((b".tar.xz", "tar-xz"), (b".tar.bz2", "tar-bz2"),
                         (b".tar.gz", "tar-gz"), (b".tgz", "tar-gz"),
                         (b".tar", "tar"), (b".zip", "zip"), (b".7z", "7z"),
                         (b".torrent", "torrent"), (b".xml", "xml"),
                         (b".sha256", "checksum"), (b".md5", "checksum")):
        if path.endswith(suffix):
            return kind, None, None
    return "other", None, None

def discover(root, *, limit=MAX_ENTRIES):
    """Metadata only; bounded pilot, not a completeness assertion."""
    if type(limit) is not int or not 1 <= limit <= MAX_ENTRIES:
        raise ValueError("Invalid entry limit")
    rows, groups = [], {}
    def walk(fd, prefix=b"", depth=0):
        if depth > 64:
            raise ValueError("Directory depth limit exceeded")
        with os.scandir(fd) as entries:
            for entry in entries:
                if len(rows) >= limit:
                    raise ValueError("Entry limit exceeded; no complete inventory")
                name = os.fsencode(entry.name)
                path = prefix + name
                info = entry.stat(follow_symlinks=False)
                kind = ("directory" if stat.S_ISDIR(info.st_mode) else
                        "file" if stat.S_ISREG(info.st_mode) else
                        "symlink" if stat.S_ISLNK(info.st_mode) else "special")
                row = {"path_b64": raw_key(path), "type": kind,
                       "size": info.st_size, "mtime_ns": info.st_mtime_ns}
                rows.append(row)
                if kind == "directory":
                    child = os.open(name, DIR_FLAGS, dir_fd=fd)
                    try:
                        walk(child, path+b"/", depth+1)
                    finally:
                        os.close(child)
                elif kind == "file":
                    fmt, stem, number = classify(path)
                    row["format_hint"] = fmt
                    if stem is not None:
                        groups.setdefault((fmt, stem), []).append(number)
    with directory(root) as fd:
        walk(fd)
    result = []
    for (kind, stem), numbers in sorted(groups.items()):
        numbers.sort()
        first = 1 if kind == "7z-volume" else 0
        contiguous = all(n == first+i for i, n in enumerate(numbers))
        result.append({"format_hint": kind, "stem_b64": raw_key(stem),
                       "numbers": numbers, "contiguous_from_start": contiguous,
                       "completeness": "unknown"})
    return {"entries": sorted(rows, key=lambda row: row["path_b64"]),
            "groups": result, "completeness": "unknown"}

def signature(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def volume_identity(root, path):
    """Read-only identity probe. Metadata is not a content hash."""
    parts = components(path)
    with directory(root) as rootfd:
        rootinfo = os.fstat(rootfd)
        fd = os.dup(rootfd)
        try:
            for part in parts[:-1]:
                new = os.open(part, DIR_FLAGS, dir_fd=fd)
                os.close(fd)
                fd = new
            info = os.stat(parts[-1], dir_fd=fd, follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Not a regular file")
            return [rootinfo.st_dev, rootinfo.st_ino, *signature(info)]
        finally:
            os.close(fd)


def verify_volume(root, path, *, size=None, sha256=None, md5=None,
                  byte_limit=64*1024*1024):
    """Hash one explicit volume. No repair, extraction or source writes."""
    parts = components(path)
    if type(byte_limit) is not int or byte_limit < 0:
        raise ValueError("Invalid byte limit")
    if size is not None and (type(size) is not int or size < 0):
        raise ValueError("Invalid expected size")
    for digest, length in ((sha256, 64), (md5, 32)):
        if digest is not None and (not isinstance(digest, str) or
                                  not re.fullmatch("[0-9a-fA-F]{%d}" % length, digest)):
            raise ValueError("Invalid expected digest")
    result = {"path_b64": raw_key(path), "expected_size": size,
              "expected_sha256": sha256, "expected_md5": md5}
    try:
        with directory(root) as rootfd:
            rootinfo = os.fstat(rootfd)
            fd = os.dup(rootfd)
            try:
                for part in parts[:-1]:
                    new = os.open(part, DIR_FLAGS, dir_fd=fd)
                    os.close(fd)
                    fd = new
                observed = os.stat(parts[-1], dir_fd=fd, follow_symlinks=False)
                if not stat.S_ISREG(observed.st_mode):
                    raise ValueError("Not a regular file")
                filefd = os.open(parts[-1], FILE_FLAGS, dir_fd=fd)
                with os.fdopen(filefd, "rb") as stream:
                    before = os.fstat(stream.fileno())
                    if not stat.S_ISREG(before.st_mode) or signature(observed) != signature(before):
                        raise ValueError("Not a regular file")
                    if before.st_size > byte_limit:
                        raise ValueError("Volume exceeds explicit byte budget")
                    h = hashlib.sha256()
                    old = hashlib.md5(usedforsecurity=False) if md5 is not None else None
                    total = 0
                    while True:
                        data = stream.read(min(CHUNK, byte_limit-total+1))
                        if not data:
                            break
                        total += len(data)
                        if total > byte_limit:
                            raise ValueError("Volume exceeds explicit byte budget")
                        h.update(data)
                        if old is not None:
                            old.update(data)
                    after = os.fstat(stream.fileno())
                    current = os.stat(parts[-1], dir_fd=fd, follow_symlinks=False)
                    if (signature(before) != signature(after) or
                        signature(after) != signature(current) or total != before.st_size):
                        raise ValueError("Volume changed during read")
            finally:
                os.close(fd)
    except FileNotFoundError:
        return dict(result, status="missing")
    except (OSError, ValueError) as exc:
        return dict(result, status="unverified", reason=str(exc))
    actual_sha, actual_md5 = h.hexdigest(), old.hexdigest() if old else None
    matches = ((size is None or total == size) and
               (sha256 is None or actual_sha == sha256.lower()) and
               (md5 is None or actual_md5 == md5.lower()))
    status = ("mismatch" if not matches else "sha256_match" if sha256 else
              "legacy_md5_match" if md5 else "observed_only")
    return dict(result, status=status, size=total, sha256=actual_sha, md5=actual_md5,
                source_identity=[rootinfo.st_dev, rootinfo.st_ino, *signature(after)])


def reconcile_expected(inventory, expected_paths):
    """Compare one explicitly supplied expected file set with observed files.

    The caller supplies the scope; this does not infer the final part number
    or authenticate a publisher manifest. All paths are raw relative bytes.
    """
    expected = set()
    for path in expected_paths:
        components(path)
        key = raw_key(path)
        if key in expected:
            raise ValueError("Duplicate expected path")
        if len(expected) >= MAX_ENTRIES:
            raise ValueError("Expected set exceeds pilot cap")
        expected.add(key)
    if not expected:
        raise ValueError("Expected set cannot be empty")
    observed = {}
    for row in inventory["entries"]:
        key = row["path_b64"]
        if key in observed:
            raise ValueError("Duplicate observed path")
        observed[key] = row["type"]
    files = {key for key, kind in observed.items() if kind == "file"}
    return {
        "missing": sorted(expected - observed.keys()),
        "wrong_type": sorted(key for key in expected & observed.keys()
                             if observed[key] != "file"),
        "extra_files": sorted(files - expected),
        "present": sorted(expected & files),
        "scope": "supplied_expected_set_only",
        "provenance_verified": False,
    }
