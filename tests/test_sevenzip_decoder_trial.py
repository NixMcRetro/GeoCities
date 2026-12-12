"""Synthetic-only libarchive 7z trial. No arbitrary input or extraction."""
import ctypes as C
import hashlib
import json
import locale
import lzma
import os
import resource
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import zlib
from contextlib import ExitStack

from geocities_rebuild.sevenzip_virtual import open_virtual_7z
from geocities_rebuild.sevenzip_disk import open_disk_virtual_7z
from geocities_rebuild.sevenzip_header import read_header_identity
from test_sevenzip_preflight import claims, envelope

NAMES = ("same", "same", "A\U0001f600")
PAYLOADS = (b"A"*41, b"B"*43, b"C"*47)
TIMES = (1600000000, 1600000001, 1600000002)
AS_LIMIT = 256*1024*1024
IPC_LIMIT = 64*1024


def number(x):
    for i in range(8):
        if x < 1 << (7*(i+1)):
            return bytes([((0xff << (8-i)) & 255) | (x >> (8*i))]) + (
                x & ((1 << (8*i))-1)).to_bytes(i, "little")
    return b"\xff"+x.to_bytes(8, "little")


def crc(x):
    return struct.pack("<I", zlib.crc32(x))


def fixture(solid, bad_crc=False):
    # Plain header, one LZMA2 coder per folder, per-member CRCs.
    groups = [b"".join(PAYLOADS)] if solid else PAYLOADS
    packed = [lzma.compress(g, format=lzma.FORMAT_RAW,
              filters=[{"id": lzma.FILTER_LZMA2, "dict_size": 4096}])
              for g in groups]
    h = b"\x01\x04\x06\x00"+number(len(groups))+b"\x09"
    h += b"".join(number(len(g)) for g in packed)
    h += b"\x00\x07\x0b"+number(len(groups))+b"\x00"
    h += b"\x01\x21\x21\x01\x00"*len(groups)+b"\x0c"
    h += b"".join(number(len(g)) for g in groups)+b"\x00\x08"
    if solid:
        h += b"\x0d"+number(len(PAYLOADS))+b"\x09"
        h += b"".join(number(len(g)) for g in PAYLOADS[:-1])
    h += b"\x0a\x01"+b"".join(crc(g) for g in PAYLOADS)
    if bad_crc:
        h = h[:-12]+b"\0"*4+h[-8:]
    h += b"\x00\x00\x05"+number(len(NAMES))
    raw_names = b"\x00"+b"".join(s.encode("utf-16le")+b"\0\0" for s in NAMES)
    h += b"\x11"+number(len(raw_names))+raw_names
    mtimes = b"\x01\x00"+b"".join(struct.pack("<Q",
             (t+11644473600)*10000000) for t in TIMES)
    h += b"\x14"+number(len(mtimes))+mtimes+b"\x00\x00"
    return envelope(b"".join(packed), h)


def decode(cursor, metadata):
    """Converted names are observations, never authoritative raw metadata."""
    lib = C.CDLL("libarchive.so.13")
    P, I, S, Q = C.c_void_p, C.c_int, C.c_size_t, C.c_int64
    READ = C.CFUNCTYPE(C.c_ssize_t, P, P, C.POINTER(P))
    SEEK = C.CFUNCTYPE(Q, P, P, Q, I)

    def api(name, ret, *args):
        f = getattr(lib, name)
        f.restype, f.argtypes = ret, args
        return f

    new = api("archive_read_new", P)
    support = api("archive_read_support_format_7zip", I, P)
    setseek = api("archive_read_set_seek_callback", I, P, SEEK)
    op = api("archive_read_open2", I, P, P, P, READ, P, P)
    nxt = api("archive_read_next_header", I, P, C.POINTER(P))
    read = api("archive_read_data", C.c_ssize_t, P, P, S)
    name = api("archive_entry_pathname_utf8", C.c_char_p, P)
    size = api("archive_entry_size", Q, P)
    mtime = api("archive_entry_mtime", C.c_long, P)
    ns = api("archive_entry_mtime_nsec", C.c_long, P)
    filetype = api("archive_entry_filetype", I, P)
    encrypted = api("archive_entry_is_encrypted", I, P)
    version = api("archive_version_string", C.c_char_p)
    err = api("archive_error_string", C.c_char_p, P)
    free = api("archive_read_free", I, P)
    buffer = C.create_string_buffer(65536)
    output = C.create_string_buffer(65536)
    failure = []

    @READ
    def read_cb(_a, _d, out):
        try:
            block = cursor.read(len(buffer))
            C.memmove(buffer, block, len(block))
            out[0] = C.addressof(buffer)
            return len(block)
        except Exception:
            failure.append("read")
            return -1

    @SEEK
    def seek_cb(_a, _d, offset, whence):
        try:
            return cursor.seek(offset, whence)
        except Exception:
            failure.append("seek")
            return -30

    a = new()
    if not a:
        raise ValueError("archive allocation")
    def check(status):
        if status != 0 or failure:
            raise ValueError("decoder failure: "+str(err(a))+" "+str(failure))
    records = []
    try:
        check(support(a))
        check(setseek(a, seek_cb))
        check(op(a, None, None, read_cb, None, None))
        entry = P()
        total = 0
        while True:
            status = nxt(a, C.byref(entry))
            if status == 1 and not failure:
                break
            check(status)
            ordinal = len(records)
            if ordinal >= len(NAMES) or filetype(entry) != 0o100000 or encrypted(entry):
                raise ValueError("unexpected member")
            expected = PAYLOADS[ordinal]
            observed = metadata["members"][ordinal]
            if (not observed["valid_utf16"] or observed["kind"]!="stream" or
                    observed["raw_utf16le_hex"]!=NAMES[ordinal].encode("utf-16le").hex() or
                    observed["size"]!=len(expected) or observed["crc32"]!=zlib.crc32(expected) or
                    observed["mtime_filetime"]!=(TIMES[ordinal]+11644473600)*10000000):
                raise ValueError("Independent header metadata mismatch")
            if (name(entry) != NAMES[ordinal].encode("utf-8") or
                    size(entry) != len(expected) or mtime(entry) != TIMES[ordinal] or ns(entry)):
                raise ValueError("unexpected converted identity or metadata")
            digest, checksum, count = hashlib.sha256(), 0, 0
            while True:
                k = read(a, output, len(output))
                if k < 0 or failure:
                    raise ValueError("decoder data failure")
                if k == 0:
                    break
                count += k
                total += k
                if count > len(expected) or total > 1024:
                    raise ValueError("output cap")
                chunk = output.raw[:k]
                digest.update(chunk)
                checksum = zlib.crc32(chunk, checksum)
            if (count != len(expected) or digest.digest() != hashlib.sha256(expected).digest()
                    or checksum != zlib.crc32(expected)):
                raise ValueError("independent payload mismatch")
            records.append({"ordinal": ordinal, "fixture_raw_utf16le_hex":
                NAMES[ordinal].encode("utf-16le").hex(),
                "parsed_raw_utf16le_hex": observed["raw_utf16le_hex"],
                "converted_utf8_hex": name(entry).hex(), "size": count,
                "mtime": mtime(entry), "crc32": checksum, "sha256": digest.hexdigest()})
        if len(records) != len(NAMES):
            raise ValueError("missing occurrence")
    finally:
        close_status = free(a)
    if close_status != 0 or failure:
        raise ValueError("decoder cleanup failure")
    return version().decode("ascii"), records


def worker(mode):
    # No user archive path, no extraction, no decoder output files.
    resource.setrlimit(resource.RLIMIT_AS, (AS_LIMIT, AS_LIMIT))
    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (IPC_LIMIT, IPC_LIMIT))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    locale.setlocale(locale.LC_ALL, "C.UTF-8")
    raw = fixture(mode != "non-solid", bad_crc=mode == "bad-crc")
    if mode == "bad-packed":
        # Independently repin the corrupted archive; valid outer metadata
        # must not be mistaken for verified compressed member data.
        raw = raw[:32] + b"\x03" + raw[33:]
    if mode == "encoded":
        from test_sevenzip_header import encoded
        raw = encoded(raw)
    parts = [raw[:9], raw[9:32], raw[32:40], raw[40:]] if mode in ("multipart","disk-multipart") else [raw]
    manifest = claims(parts, multipart=len(parts)>1)
    volumes = json.loads(manifest)["archives"][0]["volumes"]
    mapping = {v["path_b64"]: b for v,b in zip(volumes, parts)}
    opts = dict(manifest_sha256=hashlib.sha256(manifest).hexdigest(),
        archive_id="a", max_input_bytes=65536,
        max_read_bytes=1 if mode == "read-cap" else 262144,max_operations=256)
    scratch_allocated = 0
    snapshot_rechecked = None
    with ExitStack() as stack:
        if mode == "disk-multipart":
            root = stack.enter_context(tempfile.TemporaryDirectory())
            fds = {}
            for i,(key,data) in enumerate(mapping.items()):
                path = os.path.join(root,str(i))
                with open(path,"wb") as f:
                    f.write(data)
                fd = os.open(path,os.O_RDONLY)
                stack.callback(os.close,fd)
                fds[key] = fd
                scratch_allocated += os.fstat(fd).st_blocks*512
            cursor, report = open_disk_virtual_7z(manifest,fds,**opts)
        else:
            cursor, report = open_virtual_7z(manifest,mapping,**opts)
        start = time.monotonic()
        with cursor:
            metadata = read_header_identity(cursor,report)
            version, records = decode(cursor,metadata)
            if mode == "disk-multipart":
                snapshot_rechecked = cursor.verify_snapshot() == report["snapshot_identity"]
                if not snapshot_rechecked:
                    raise ValueError("snapshot identity mismatch")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    print(json.dumps({"version": version, "mode": mode, "records": records,
        "archive_sha256": report["logical_sha256"], "manifest_sha256": hashlib.sha256(manifest).hexdigest(),
        "input_bytes": len(raw), "cursor": cursor.usage(), "peak_rss_kib": usage.ru_maxrss,
        "cpu_seconds": usage.ru_utime+usage.ru_stime, "decode_seconds": time.monotonic()-start,
        "output_payload_bytes": sum(r["size"] for r in records),
        "scratch_allocated_bytes": scratch_allocated, "snapshot_rechecked": snapshot_rechecked}))


class DecoderTrial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            C.CDLL("libarchive.so.13")
        except OSError:
            if os.environ.get("GEOCITIES_REQUIRE_LIBARCHIVE") == "1":
                raise
            raise unittest.SkipTest("optional libarchive synthetic trial unavailable")

    def run_worker(self, mode, expect=True):
        # Anonymous files limit IPC disk size via worker RLIMIT_FSIZE; no pipes
        # with unbounded parent capture. Parent enforces wall-clock termination.
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": os.getcwd(),
               "PYTHONDONTWRITEBYTECODE": "1", "LANG": "C.UTF-8"}
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            p = subprocess.run([sys.executable, __file__, mode], env=env,
                stdin=subprocess.DEVNULL, stdout=out, stderr=err, timeout=10)
            out.seek(0)
            data = out.read(IPC_LIMIT+1)
            err.seek(0)
            diagnostic = err.read(IPC_LIMIT)
            if not expect:
                self.assertNotEqual(p.returncode, 0)
                self.assertEqual(data, b"")
                self.assertIn(b"ValueError", diagnostic)
                return
            self.assertEqual(p.returncode, 0, diagnostic)
            self.assertLessEqual(len(data), IPC_LIMIT)
            result = json.loads(data)
            self.assertEqual(len(result["records"]), 3)
            self.assertEqual(result["output_payload_bytes"], 131)
            if mode == "disk-multipart":
                self.assertTrue(result["snapshot_rechecked"])
                self.assertGreater(result["cursor"]["physical_block_bytes"],result["input_bytes"])
            print("7Z_TRIAL "+json.dumps(result, sort_keys=True), flush=True)

    def test_solid(self):
        self.run_worker("solid")

    def test_non_solid(self):
        self.run_worker("non-solid")

    def test_multipart_solid(self):
        self.run_worker("multipart")

    def test_disk_multipart_solid(self):
        self.run_worker("disk-multipart")

    def test_encoded_header(self):
        self.run_worker("encoded")

    def test_bad_crc(self):
        self.run_worker("bad-crc", False)

    def test_corrupt_packed_data(self):
        self.run_worker("bad-packed", False)

    def test_read_budget(self):
        self.run_worker("read-cap", False)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("solid", "non-solid", "multipart", "disk-multipart", "encoded", "bad-crc", "bad-packed", "read-cap"):
        raise SystemExit("synthetic mode required")
    worker(sys.argv[1])
