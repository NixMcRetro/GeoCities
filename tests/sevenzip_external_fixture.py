"""Fixed tiny independent 7zz fixtures; no arbitrary input or path extraction."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import zlib


def _run(tool, *args):
    # Dedicated resource-capped trusted preparer, separate from decoder. Child
    # inherits file/CPU/AS limits; parent supervisor also bounds wall time.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        proc = subprocess.run([tool, *args], stdin=subprocess.DEVNULL,
            stdout=out, stderr=err, timeout=5, check=False)
        out.seek(0)
        data = out.read(65537)
        err.seek(0)
        diagnostic = err.read(65537)
    if proc.returncode or len(data)>65536 or len(diagnostic)>65536:
        raise ValueError("7zz oracle failure: " + repr(diagnostic[:1024]) +
                         " stdout: " + repr(data[:1024]))
    return data


def generate(mode):
    tool = os.environ["GEOCITIES_7ZZ"]
    if b"26.06" not in _run(tool, "i"):
        raise ValueError("Unexpected oracle version")
    names = ("a.txt", "b.txt", "unicode-\U0001f600.txt")
    if mode in ("external-encoded","external-encoded-wide","external-encoded-multipart"):
        prefix = "common-"*(24 if mode=="external-encoded-wide" else 16)
        names = tuple(prefix+n for n in names)
    payloads = (b"A"*41, b"B"*43, b"C"*47)
    times = (1600000000, 1600000001, 1600000002)
    expected = {n:(b,t,"stream") for n,b,t in zip(names,payloads,times)}
    if mode == "external-empty":
        names += ("empty.txt","empty-dir")
        expected["empty.txt"] = (b"",1600000003,"empty_file")
        expected["empty-dir"] = (b"",1600000004,"directory")
    for name, (payload, timestamp, kind) in expected.items():
        if kind=="directory":
            os.mkdir(name)
        else:
            with open(name, "xb") as stream:
                stream.write(payload)
        # Normalise archived Unix attributes, not the private scratch root.
        os.chmod(name, 0o755 if kind == "directory" else 0o644)
        os.utime(name, (timestamp, timestamp))
    archive = "oracle.7z"
    codec = "LZMA" if mode == "external-unsupported" else "LZMA2"
    solid = "off" if mode in ("external-non-solid","external-encoded-wide") else "on"
    compressed = "on" if mode in ("external-encoded", "external-encrypted", "external-encoded-wide", "external-encoded-multipart") else "off"
    switches = ["-t7z", "-mx=1", "-m0="+codec, "-md=4k", "-mmt=1",
                "-ms="+solid, "-mhc="+compressed, "-mtm=on", "-mtc=off",
                "-mta=off", "-bd", "-sccUTF-8", "-y"]
    password = []
    if mode == "external-encrypted":
        password = ["-pfixture-only"]
        switches += password + ["-mhe=on"]
    if mode in ("external-multipart","external-encoded-multipart"):
        switches.append("-v64b")
    _run(tool, "a", *switches, archive, *names)
    paths = sorted(Path(".").glob("oracle.7z.*")) if mode in ("external-multipart","external-encoded-multipart") else [Path(archive)]
    if mode in ("external-multipart","external-encoded-multipart"):
        if len(paths)<2 or [p.name for p in paths] != [
                "oracle.7z.%03d" % i for i in range(1,len(paths)+1)]:
            raise ValueError("Independent multipart generation failed")
    if not paths or len(paths)>32 or sum(p.stat().st_size for p in paths)>65536:
        raise ValueError("Independent fixture size limit")
    parts = [p.read_bytes() for p in paths]
    target = paths[0].name
    listing = _run(tool, "l", "-slt", "-ba", "-sccUTF-8", *password, target).decode("utf-8")
    records = []
    for block in listing.replace("\r\n", "\n").split("\n\n"):
        fields = dict(line.split(" = ", 1) for line in block.splitlines() if " = " in line)
        if "Path" not in fields or "Size" not in fields:
            continue
        name = fields["Path"]
        if name not in expected or name in [r["name"] for r in records]:
            raise ValueError("Unexpected independent oracle member")
        payload, timestamp, kind = expected[name]
        if int(fields["Size"]) != len(payload):
            raise ValueError("Independent oracle size mismatch")
        attributes = fields.get("Attributes","")
        if (attributes.startswith("D")) != (kind=="directory"):
            raise ValueError("Independent oracle directory mismatch")
        if kind=="stream" and int(fields["CRC"],16) != zlib.crc32(payload):
            raise ValueError("Independent oracle CRC mismatch")
        if kind!="stream" and fields.get("CRC") not in ("",None,"00000000"):
            raise ValueError("Unexpected empty-entry CRC")
        data = b"" if kind=="directory" else _run(tool, "x", "-so", "-spd", "-bd", "-sccUTF-8", *password, target, name)
        if data != payload:
            raise ValueError("Independent oracle payload mismatch")
        records.append({"name":name, "payload":data, "time":timestamp,"kind":kind,
                        "sha256":hashlib.sha256(data).hexdigest()})
    if len(records)!=len(names):
        raise ValueError("Missing independent oracle occurrence")
    return parts, records
