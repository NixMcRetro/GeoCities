"""CI-only pinned upstream 7zz generator/oracle; never use on original data."""
import hashlib
import io
import os
from pathlib import Path
import sys
import tarfile
import urllib.request

URL = "https://github.com/ip7z/7zip/releases/download/26.06/7z2606-linux-x64.tar.xz"
SIZE = 1575552
SHA256 = "2b539cf067b2ad48e1baa5093dbaa8818b73542d1222a0ffde9dc5f2922ea62e"


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Expected new CI-only binary output path")
    dest = Path(sys.argv[1])
    if dest.exists() or dest.parent.exists():
        raise ValueError("Oracle workspace must be new")
    with urllib.request.urlopen(URL, timeout=30) as response:
        raw = response.read(SIZE+1)
    if len(raw) != SIZE or hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("Pinned upstream release size or digest mismatch")
    binary = None
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:xz") as archive:
        for member in archive:
            if member.name not in ("7zz", "./7zz"):
                continue
            if binary is not None or not member.isreg() or not 0 < member.size <= 8*1024*1024:
                raise ValueError("Unexpected oracle binary member")
            with archive.extractfile(member) as stream:
                binary = stream.read(member.size+1)
            if len(binary) != member.size:
                raise ValueError("Truncated oracle binary")
    if binary is None or not binary.startswith(b"\x7fELF"):
        raise ValueError("Expected Linux ELF binary")
    dest.parent.mkdir(mode=0o700)
    with open(dest, "xb") as stream:
        stream.write(binary)
    os.chmod(dest, 0o700)
    print("7Z_ORACLE_RELEASE", SHA256, "bytes", SIZE,
          "binary_sha256", hashlib.sha256(binary).hexdigest(), flush=True)


if __name__ == "__main__":
    main()
