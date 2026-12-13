"""Synthetic-only libarchive 7z trial. No arbitrary input or extraction."""
import ctypes as C
import hashlib
import json
import locale
import lzma
import os
import resource
import errno
import signal
import socket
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
from geocities_rebuild.sevenzip_header import read_header_identity, _Header, _streams
from test_sevenzip_preflight import claims, envelope
from sevenzip_worker_limits import install_filter, preload_decoder
from sevenzip_parent_validation import validate_result
from sevenzip_input_packet import seal_packet, read_packet, pack_parts, unpack_parts
from sevenzip_job_budget import JobBudget, child_cpu, scratch_usage
from sevenzip_budget_record import observe as observe_budget
from sevenzip_lzma1ext_trial import preload as preload_lzma1ext, verify_exact

NAMES = ("same", "same", "A\U0001f600")
PAYLOADS = (b"A"*41, b"B"*43, b"C"*47)
TIMES = (1600000000, 1600000001, 1600000002)
RECON_NAMES = ("index.html", "site.css", "pic.gif")
RECON_PAYLOADS = (b'<html><link rel="stylesheet" href="site.css"></html>',
                  b'.a{background:url(pic.gif)}',
                  bytes.fromhex("47494638396101000100800000000000ffffff2c00000000010001000002024401003b"))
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


def fixture(solid, bad_crc=False, *, names=NAMES, payloads=PAYLOADS, times=TIMES):
    # Plain header, one LZMA2 coder per folder, per-member CRCs.
    groups = [b"".join(payloads)] if solid else payloads
    packed = [lzma.compress(g, format=lzma.FORMAT_RAW,
              filters=[{"id": lzma.FILTER_LZMA2, "dict_size": 4096}])
              for g in groups]
    h = b"\x01\x04\x06\x00"+number(len(groups))+b"\x09"
    h += b"".join(number(len(g)) for g in packed)
    h += b"\x00\x07\x0b"+number(len(groups))+b"\x00"
    h += b"\x01\x21\x21\x01\x00"*len(groups)+b"\x0c"
    h += b"".join(number(len(g)) for g in groups)+b"\x00\x08"
    if solid:
        h += b"\x0d"+number(len(payloads))+b"\x09"
        h += b"".join(number(len(g)) for g in payloads[:-1])
    h += b"\x0a\x01"+b"".join(crc(g) for g in payloads)
    if bad_crc:
        h = h[:-12]+b"\0"*4+h[-8:]
    h += b"\x00\x00\x05"+number(len(names))
    raw_names = b"\x00"+b"".join(s.encode("utf-16le")+b"\0\0" for s in names)
    h += b"\x11"+number(len(raw_names))+raw_names
    mtimes = b"\x01\x00"+b"".join(struct.pack("<Q",
             (t+11644473600)*10000000) for t in times)
    h += b"\x14"+number(len(mtimes))+mtimes+b"\x00\x00"
    return envelope(b"".join(packed), h)


def decode(cursor, metadata, lib, names=NAMES, payloads=PAYLOADS, times=TIMES, kinds=None):
    """Converted names are observations, never authoritative raw metadata."""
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
    kinds = kinds if kinds is not None else ("stream",)*len(names)
    try:
        if len(metadata["members"])!=len(names):
            raise ValueError("Unexpected independent metadata count")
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
            if ordinal >= len(names) or encrypted(entry):
                raise ValueError("unexpected member")
            kind = kinds[ordinal]
            expected = payloads[ordinal]
            observed = metadata["members"][ordinal]
            expected_crc = zlib.crc32(expected) if kind=="stream" else None
            if (not observed["valid_utf16"] or observed["kind"]!=kind or
                    observed["raw_utf16le_hex"]!=names[ordinal].encode("utf-16le").hex() or
                    observed["size"]!=len(expected) or observed["crc32"]!=expected_crc or
                    observed["mtime_filetime"]!=(times[ordinal]+11644473600)*10000000):
                raise ValueError("Independent header metadata mismatch")
            expected_name = names[ordinal].encode("utf-8")
            permitted_names = (expected_name,expected_name+b"/") if kind=="directory" else (expected_name,)
            if (name(entry) not in permitted_names or
                    filetype(entry)!=(0o040000 if kind=="directory" else 0o100000) or
                    size(entry) != len(expected) or mtime(entry) != times[ordinal] or ns(entry)):
                raise ValueError("unexpected converted identity or metadata")
            digest, checksum, count = hashlib.sha256(), 0, 0
            payload = bytearray()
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
                payload.extend(chunk)
                digest.update(chunk)
                checksum = zlib.crc32(chunk, checksum)
            if (count != len(expected) or digest.digest() != hashlib.sha256(expected).digest()
                    or checksum != zlib.crc32(expected)):
                raise ValueError("independent payload mismatch")
            records.append({"ordinal": ordinal, "kind":kind,"fixture_raw_utf16le_hex":
                names[ordinal].encode("utf-16le").hex(),
                "parsed_raw_utf16le_hex": observed["raw_utf16le_hex"],
                "converted_utf8_hex": name(entry).hex(), "size": count,
                "mtime": mtime(entry), "crc32": checksum, "sha256": digest.hexdigest(),
                "payload_hex":payload.hex()})
        if len(records) != len(names):
            raise ValueError("missing occurrence")
    finally:
        close_status = free(a)
    if close_status != 0 or failure:
        raise ValueError("decoder cleanup failure")
    return version().decode("ascii"), records


def limit_worker():
    resource.setrlimit(resource.RLIMIT_AS, (AS_LIMIT, AS_LIMIT))
    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (IPC_LIMIT, IPC_LIMIT))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    locale.setlocale(locale.LC_ALL, "C.UTF-8")


def expected_entries(mode):
    if mode=="reconstruction":
        return [(n,b,t,"stream") for n,b,t in zip(RECON_NAMES,RECON_PAYLOADS,TIMES)]
    names = NAMES
    if mode.startswith("external-"):
        names = ("a.txt","b.txt","unicode-\U0001f600.txt")
        if mode in ("external-encoded","external-encoded-wide","external-encoded-multipart"):
            prefix = "common-"*(24 if mode=="external-encoded-wide" else 16)
            names = tuple(prefix+n for n in names)
    entries = [(n,b,t,"stream") for n,b,t in zip(names,PAYLOADS,TIMES)]
    if mode=="external-empty":
        entries = [("empty-dir",b"",1600000004,"directory"),
                   ("empty.txt",b"",1600000003,"empty_file")]+entries
    return entries


def hand_parts(mode):
    if mode=="reconstruction":
        return [fixture(True,names=RECON_NAMES,payloads=RECON_PAYLOADS)]
    raw = fixture(mode!="non-solid",bad_crc=mode=="bad-crc")
    if mode=="bad-packed":
        raw = raw[:32]+b"\x03"+raw[33:]
    if mode=="encoded":
        from test_sevenzip_header import encoded
        raw = encoded(raw)
    return [raw[:9],raw[9:32],raw[32:40],raw[40:]] if mode in ("multipart","disk-multipart") else [raw]


def input_pins(parts):
    manifest = claims(parts,multipart=len(parts)>1)
    return (hashlib.sha256(b"".join(parts)).hexdigest(),
            hashlib.sha256(manifest).hexdigest(),sum(map(len,parts)),len(parts))



def mutate_fixed_encoded(parts, mutation):
    # Trusted parent only; no arbitrary archive or mutation interface.
    if (input_pins(parts)!=("6ccda07eef52b9da7523a44669bebf50f2aec16ac99781988954574dabdf761a",
        "a71216ff3d36975c24af9c4fab1c6df818ba11e1ac67e1631a9f33a0a42fa356",226,1)
            or mutation not in ("appended","truncated")):
        raise ValueError("Fixed synthetic mutation required")
    raw=parts[0]
    offset,size,_=struct.unpack("<QQI",raw[12:32])
    end=32+offset
    h=_Header(raw[end:end+size])
    h.expect(23)
    folders,streams=_streams(h,65536,encoded_header=True)
    h.done()
    if len(folders)!=1 or len(streams)!=1:
        raise ValueError("Fixed encoded stream count")
    f=folders[0]
    start=f["packed_offset"]
    if f["method"]!="lzma1" or start+f["packed_size"]!=end:
        raise ValueError("Fixed encoded extent")
    packed=raw[start:end]
    changed=packed+b"x" if mutation=="appended" else packed[:-1]
    props=bytes([(f["pb"]*5+f["lp"])*9+f["lc"]])+struct.pack("<I",f["dictionary"])
    outer=b"\x17\x06"+number(start-32)+b"\x01\x09"+number(len(changed))
    outer+=b"\x0a\x01"+crc(changed)+b"\x00"
    outer+=b"\x07\x0b\x01\x00\x01\x23\x03\x01\x01\x05"+props
    outer+=b"\x0c"+number(f["unpack_size"])+b"\x0a\x01"
    outer+=struct.pack("<I",streams[0]["crc32"])+b"\x00\x00"
    return [envelope(raw[32:start]+changed,outer)]


def prepare_external(mode):
    # Dedicated trusted fixture generator, no decoder library loading.
    limit_worker()
    from sevenzip_external_fixture import generate
    parts,oracle = generate(mode)
    if [(r["name"],r["payload"],r["time"],r["kind"]) for r in oracle] != expected_entries(mode):
        raise ValueError("Independent oracle occurrence mismatch")
    sys.stdout.buffer.write(pack_parts(parts))


def worker(mode):
    # No user archive path, generator executable or extraction.
    limit_worker()
    if "GEOCITIES_7ZZ" in os.environ:
        raise ValueError("Generator must not enter decoder environment")
    lib = preload_decoder()
    native = preload_lzma1ext(exact_version=True) if mode == "external-encoded" else None
    if mode.startswith("probe-"):
        # Parent owns and removes the scratch root even after a hard exit.
        with open("interruption-marker", "wb") as marker:
            marker.write(b"synthetic")
        install_filter()
        if mode == "probe-denials":
            def denied(operation):
                try:
                    operation()
                except OSError as exc:
                    if exc.errno != errno.EPERM:
                        raise
                    return
                raise ValueError("Forbidden syscall succeeded")
            def fork_probe():
                child = os.fork()
                if child == 0:
                    os._exit(99)
                os.waitpid(child, 0)
            denied(lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM))
            denied(fork_probe)
            denied(lambda: os.open("forbidden", os.O_WRONLY | os.O_CREAT, 0o600))
            denied(os.pipe)
            denied(lambda: os.execve("/nonexistent-synthetic-executable", ["synthetic"], {}))
            print(json.dumps({"network": "denied", "fork": "denied",
                "path_write": "denied", "pipe": "denied", "exec": "denied"}))
            return
        if mode == "probe-memory":
            try:
                bytearray(AS_LIMIT)
            except MemoryError:
                print("MEMORY_LIMIT")
                return
            raise ValueError("Memory limit not enforced")
        if mode == "probe-cpu":
            while True:
                pass
        if mode == "probe-wall":
            time.sleep(60)
            raise ValueError("Wall timeout not enforced")
        if mode == "probe-ipc":
            os.write(1, b"x"*IPC_LIMIT)
            os.write(1, b"x")
            raise ValueError("File limit not enforced")
        if mode == "probe-crash":
            os.write(1, b'{"partial":')
            os._exit(71)
        raise ValueError("Unknown probe")
    parts = read_packet(0)
    raw = b"".join(parts)
    external = mode.startswith("external-")
    entries = expected_entries(mode)
    names,payloads,times,kinds = map(tuple,zip(*entries))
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
            inherited = tuple(map(int,os.environ["GEOCITIES_VOLUME_FDS"].split(",")))
            if len(inherited)!=len(mapping) or len(set(inherited))!=len(inherited):
                raise ValueError("Invalid inherited volume descriptors")
            fds = dict(zip(mapping,inherited))
            for fd,data in zip(inherited,parts):
                stack.callback(os.close,fd)
                if os.pread(fd,len(data)+1,0)!=data:
                    raise ValueError("Inherited volume bytes mismatch")
                scratch_allocated += os.fstat(fd).st_blocks*512
            cursor, report = open_disk_virtual_7z(manifest,fds,**opts)
        else:
            cursor, report = open_virtual_7z(manifest,mapping,**opts)
        # All paths, imports, and verified source descriptors are prepared.
        # From this point, only the allowlisted descriptor/memory syscalls run.
        with cursor:
            # Independent generator does not necessarily warm this codec.
            "fixture".encode("utf-16le").decode("utf-16le")
            install_filter()
            start = time.monotonic()
            exact_header = verify_exact(cursor,report,native) if native is not None else None
            try:
                metadata = read_header_identity(cursor,report)
            except ValueError as exc:
                # Known strict-subset exclusions, not silently accepted data.
                if mode not in ("external-encrypted", "external-unsupported"):
                    raise
                if str(exc) not in ("Unsupported coder", "One coder per folder required",
                                     "Encrypted 7z coder unsupported"):
                    raise
                print(json.dumps({"mode":mode, "compatibility_rejected":str(exc),
                    "header_kind":report["next_header"]["kind_hint"],
                    "archive_sha256":report["logical_sha256"],
                    "manifest_sha256":report["manifest_sha256"],"input_bytes":len(raw),
                    "oracle_payload_sha256":[hashlib.sha256(b).hexdigest() for b in payloads],
                    "volume_count":len(parts), "seccomp_filter_loaded":True}))
                return
            if mode in ("external-encrypted", "external-unsupported"):
                raise ValueError("Unsupported fixture unexpectedly accepted")
            if native is not None and exact_header != metadata["header_sha256"]:
                raise ValueError("Native/Python header identity mismatch")
            version, records = decode(cursor,metadata,lib,names,payloads,times,kinds)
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
        "scratch_allocated_bytes": scratch_allocated, "snapshot_rechecked": snapshot_rechecked,
        "seccomp_filter_loaded": True, "solid": metadata["solid"],
        "header_kind": report["next_header"]["kind_hint"], "volume_count": len(parts),
        "external_oracle_matched": external,
        "encoded_header_method":metadata["encoded_header_method"],
        "encoded_header_eof":metadata["encoded_header_eof"],
        "native_exact_header":native is not None}))


class DecoderTrial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            C.CDLL("libarchive.so.13")
            C.CDLL("libseccomp.so.2")
            if sys.platform != "linux" or os.uname().machine != "x86_64":
                raise OSError("Linux x86-64 worker required")
        except OSError:
            if os.environ.get("GEOCITIES_REQUIRE_LIBARCHIVE") == "1":
                raise
            raise unittest.SkipTest("optional Linux libarchive/seccomp trial unavailable")

    def run_process(self, args, env, root, timeout, stdin=subprocess.DEVNULL, fds=()):
        timed_out = False
        timeout = self.job_budget.remaining(timeout)
        before = child_cpu()
        with tempfile.TemporaryFile(dir=root) as out, tempfile.TemporaryFile(dir=root) as err:
            p = subprocess.Popen([sys.executable, os.path.abspath(__file__), *args],
                env=env,cwd=root,stdin=stdin,stdout=out,stderr=err,pass_fds=fds,
                close_fds=True,start_new_session=True)
            try:
                p.wait(timeout=timeout)
            except BaseException as exc:
                try:
                    os.killpg(p.pid,signal.SIGKILL)
                except ProcessLookupError:
                    pass
                p.wait()
                if not isinstance(exc,subprocess.TimeoutExpired):
                    raise
                timed_out=True
            out.seek(0)
            data=out.read(IPC_LIMIT+1)
            err.seek(0)
            diagnostic=err.read(IPC_LIMIT+1)
            # Include unlinked IPC files explicitly, separately from the
            # named scratch inventory. Account even failed/timed-out stages.
            ipc_allocated=(os.fstat(out.fileno()).st_blocks+
                           os.fstat(err.fileno()).st_blocks)*512
            self.job_budget.charge("prepare" if args[0]=="prepare" else "decode",
                cpu=child_cpu()-before,ipc=len(data)+len(diagnostic),
                ipc_allocated=ipc_allocated,scratch=scratch_usage(root))
        self.assertLessEqual(len(data),IPC_LIMIT)
        self.assertLessEqual(len(diagnostic),IPC_LIMIT)
        return p.returncode,data,diagnostic,timed_out

    def launch_worker(self, mode, timeout=10, budget=None, mutation=None):
        if mutation is not None and (mode!="external-encoded" or mutation not in ("appended","truncated")):
            raise ValueError("Fixed synthetic mutation mode required")
        # Distinct preparation and decoder processes share a single ledger.
        self.job_budget = JobBudget() if budget is None else budget
        env={"PATH":"","PYTHONPATH":os.getcwd(),
             "PYTHONDONTWRITEBYTECODE":"1","LANG":"C.UTF-8"}
        self.prepared_pins=None
        if mode.startswith("external-"):
            with tempfile.TemporaryDirectory() as prep:
                prep_env=env | {"TMPDIR":prep,"GEOCITIES_7ZZ":os.environ["GEOCITIES_7ZZ"]}
                code,data,err,timed_out=self.run_process(["prepare",mode],prep_env,prep,15)
                self.assertFalse(timed_out)
                self.assertEqual(code,0,err)
                self.assertEqual(err,b"")
                parts=unpack_parts(data)
            self.assertFalse(os.path.exists(prep))
            if mutation is not None:
                parts=mutate_fixed_encoded(parts,mutation)
        elif not mode.startswith("probe-"):
            parts=hand_parts(mode)
        with tempfile.TemporaryDirectory() as root, ExitStack() as stack:
            env["TMPDIR"]=root
            stdin=subprocess.DEVNULL
            fds=[]
            if not mode.startswith("probe-"):
                self.prepared_pins=input_pins(parts)
                packet=pack_parts(parts)
                self.job_budget.reserve_packet(len(packet))
                stdin=seal_packet(packet)
                stack.callback(os.close,stdin)
                if mode=="disk-multipart":
                    for i,part in enumerate(parts):
                        path=os.path.join(root,"volume-"+str(i))
                        with open(path,"xb") as stream:
                            stream.write(part)
                        fd=os.open(path,os.O_RDONLY | os.O_NOFOLLOW)
                        stack.callback(os.close,fd)
                        fds.append(fd)
                    env["GEOCITIES_VOLUME_FDS"]=",".join(map(str,fds))
            result=self.run_process([mode],env,root,timeout,stdin=stdin,fds=tuple(fds))
            for fd,part in zip(fds,parts if fds else ()):
                self.assertEqual(os.pread(fd,len(part)+1,0),part)
        self.assertFalse(os.path.exists(root),"Parent-owned scratch leaked")
        if mode in ("solid","disk-multipart","external-encoded","reconstruction"):
            observe_budget(self.job_budget,mode,self.prepared_pins,result)
        return result

    def accept_result(self, mode, code, data, diagnostic, timed_out):
        # Parent derives fixed expectations without trusting worker claims.
        expected = expected_entries(mode)
        pins = self.prepared_pins
        if mode.startswith("external-"):
            # Fixed independently produced positive fixture pins from CI
            # 49001849608; encrypted fixture uses random salt, never accepted.
            positive = {
                "external-solid":("9ab905a0dfced83999ebe2a6f69cd034634c3df77255e032d94558498f87b140","cf255b822ebeabc1ff11fd62b2da8d8d7449e3008c20213fda9f5e6477312436",206,1),
                "external-non-solid":("570fd23ee0b7985adad0c5698a40176aa4027339e54be96af02244d0a181cd3e","f3bb4040f1abd01e8a3a7f5081d857b4316393eb5a3b4c6066ed7574a42de103",244,1),
                "external-multipart":("9ab905a0dfced83999ebe2a6f69cd034634c3df77255e032d94558498f87b140","cf259e692651d3cfeb61b57b47ab35e9e36ff7abe58f13ae28fa571178369ee1",206,4),
                "external-encoded":("6ccda07eef52b9da7523a44669bebf50f2aec16ac99781988954574dabdf761a","a71216ff3d36975c24af9c4fab1c6df818ba11e1ac67e1631a9f33a0a42fa356",226,1),
                "external-empty":("3d2e4fd2fdb6f4b6e03509e55fcf855328938ce156792a5a5b72b545f9e06b4a","497009cc2489c77be5d7e0489e9dad7f8fadb368d7e3f5261ea7923baf237034",286,1)}
            if mode in positive and pins!=positive[mode]:
                raise ValueError("Independent fixture pin changed")
        elif pins!=input_pins(hand_parts(mode)):
            raise ValueError("Hand-authored fixture pin changed")
        result=validate_result(mode,code,data,diagnostic,timed_out,expected,pins)
        self.job_budget.finish(external=mode.startswith("external-"))
        return result

    def run_worker(self, mode, expect=True):
        code, data, diagnostic, timed_out = self.launch_worker(mode)
        self.assertFalse(timed_out)
        if not expect:
            self.assertNotEqual(code, 0)
            self.assertEqual(data, b"")
            self.assertIn(b"ValueError", diagnostic)
            return
        self.assertEqual(code, 0, diagnostic)
        result = self.accept_result(mode,code,data,diagnostic,timed_out)
        self.assertEqual(len(result["records"]), 3)
        self.assertEqual(result["output_payload_bytes"], 131)
        if mode == "disk-multipart":
            self.assertTrue(result["snapshot_rechecked"])
            self.assertGreater(result["cursor"]["physical_block_bytes"],result["input_bytes"])
        print("7Z_JOB "+json.dumps(self.job_budget.report(),sort_keys=True),flush=True)
        print("7Z_TRIAL "+json.dumps(result, sort_keys=True), flush=True)

    def test_syscall_denials(self):
        code, data, diagnostic, timed_out = self.launch_worker("probe-denials")
        self.assertFalse(timed_out)
        self.assertEqual(code, 0, diagnostic)
        self.assertEqual(json.loads(data), dict.fromkeys(
            ("network", "fork", "path_write", "pipe", "exec"), "denied"))

    def test_memory_limit(self):
        code, data, diagnostic, timed_out = self.launch_worker("probe-memory")
        self.assertFalse(timed_out)
        self.assertEqual(code, 0, diagnostic)
        self.assertEqual(data, b"MEMORY_LIMIT\n")

    def test_cpu_limit(self):
        code, data, diagnostic, timed_out = self.launch_worker("probe-cpu")
        self.assertFalse(timed_out)
        self.assertEqual(code, -signal.SIGKILL, diagnostic)
        self.assertEqual(data, b"")

    def test_wall_termination(self):
        code, data, diagnostic, timed_out = self.launch_worker("probe-wall", timeout=3)
        self.assertTrue(timed_out, diagnostic)
        self.assertEqual(code, -signal.SIGKILL)
        self.assertEqual(data, b"")

    def test_ipc_file_limit(self):
        code, data, diagnostic, timed_out = self.launch_worker("probe-ipc")
        self.assertFalse(timed_out)
        self.assertNotEqual(code, 0)
        self.assertEqual(len(data), IPC_LIMIT)
        self.assertTrue(code == -signal.SIGXFSZ or b"File too large" in diagnostic, diagnostic)

    def test_crash_partial_output_discarded_and_recovery(self):
        code, data, diagnostic, timed_out = self.launch_worker("probe-crash")
        self.assertFalse(timed_out)
        self.assertEqual(code, 71, diagnostic)
        self.assertEqual(data, b'{"partial":')
        # A fresh worker, with its own budgets and scratch, must still succeed.
        self.run_worker("solid")

    def run_external(self, mode, *, rejected=False, encoded=False):
        if not os.environ.get("GEOCITIES_7ZZ"):
            if os.environ.get("GEOCITIES_REQUIRE_7ZZ") == "1":
                self.fail("Required independent generator absent")
            self.skipTest("optional pinned 7zz oracle unavailable")
        code, data, diagnostic, timed_out = self.launch_worker(mode, timeout=15)
        self.assertFalse(timed_out)
        self.assertEqual(code, 0, diagnostic)
        result = self.accept_result(mode,code,data,diagnostic,timed_out)
        if encoded:
            self.assertEqual(result["header_kind"], "encoded_header")
        if rejected:
            self.assertIn("compatibility_rejected", result)
            self.assertEqual(len(result["oracle_payload_sha256"]), 3)
        else:
            self.assertTrue(result["external_oracle_matched"])
            self.assertEqual(result["output_payload_bytes"], 131)
            self.assertEqual(result["solid"], mode != "external-non-solid")
            if mode=="external-empty":
                self.assertEqual(sorted(r["kind"] for r in result["records"]),
                                 ["directory","empty_file","stream","stream","stream"])
        if mode == "external-multipart":
            self.assertGreater(result["volume_count"], 1)
        print("7Z_JOB "+json.dumps(self.job_budget.report(),sort_keys=True),flush=True)
        print("7Z_EXTERNAL "+json.dumps(result, sort_keys=True), flush=True)

    def test_parent_accepts_only_bound_complete_results(self):
        code,data,err,timeout=self.launch_worker("solid")
        result=self.accept_result("solid",code,data,err,timeout)
        self.assertEqual(result["records"][0]["sha256"],hashlib.sha256(PAYLOADS[0]).hexdigest())
        for bad_code,bad_err,bad_timeout in ((1,b"",False),(0,b"unexpected",False),(0,b"",True)):
            with self.assertRaises(ValueError):
                self.accept_result("solid",bad_code,data,bad_err,bad_timeout)
        for invalid in (b"",b'{"partial":',b" "*65537,
                        data.replace(b'"mode": "solid"',b'"mode":"solid","mode":"solid"',1),
                        data.replace(b'"mode": "solid"',b'"mode": NaN',1), data+b"{}"):
            with self.assertRaises(ValueError):
                self.accept_result("solid",0,invalid,b"",False)

    def test_parent_rejects_false_identity_and_payload(self):
        code,data,err,timeout=self.launch_worker("solid")
        self.accept_result("solid",code,data,err,timeout)
        for path,value in [
                (("mode",),"non-solid"),(("archive_sha256",),"0"*64),
                (("manifest_sha256",),"0"*64),(("volume_count",),2),
                (("native_exact_header",),True),
                (("output_payload_bytes",),130),(("records",),[]),
                (("records",0,"ordinal"),True),(("records",0,"payload_hex"),"42"*41),
                (("records",0,"sha256"),"0"*64),(("records",0,"crc32"),0),
                (("records",0,"kind"),"directory"),(("records",0,"parsed_raw_utf16le_hex"),"00"),
                (("records",0,"mtime"),0),(("cursor","read_bytes"),262145),
                (("cursor","budget_exhausted"),True),(("seccomp_filter_loaded",),1),
                (("records",0,"size"),41.0),(("input_bytes",),-1)]:
            altered=json.loads(data)
            target=altered
            for part in path[:-1]:
                target=target[part]
            target[path[-1]]=value
            with self.subTest(path=path),self.assertRaises(ValueError):
                self.accept_result("solid",0,json.dumps(altered).encode(),b"",False)
        altered=json.loads(data)
        altered["records"][0],altered["records"][1]=altered["records"][1],altered["records"][0]
        with self.assertRaises(ValueError):
            self.accept_result("solid",0,json.dumps(altered).encode(),b"",False)

    def test_sealed_input_packet_and_mutation_denial(self):
        parts=hand_parts("multipart")
        fd=seal_packet(pack_parts(parts))
        try:
            self.assertEqual(read_packet(fd),parts)
            with self.assertRaises(OSError) as exc:
                os.pwrite(fd,b"x",0)
            self.assertEqual(exc.exception.errno,errno.EPERM)
            with self.assertRaises(OSError):
                os.ftruncate(fd,0)
            self.assertEqual(read_packet(fd),parts)
        finally:
            os.close(fd)

    def test_unsealed_and_invalid_packets_rejected(self):
        fd=os.memfd_create("unsealed-test",os.MFD_CLOEXEC)
        try:
            os.write(fd,pack_parts(hand_parts("solid")))
            with self.assertRaises(ValueError):
                read_packet(fd)
        finally:
            os.close(fd)
        valid=pack_parts(hand_parts("solid"))
        for bad in (b"",valid[:-1],valid+b"x",b"\0"*8,b"x"*65537):
            with self.subTest(size=len(bad)),self.assertRaises(ValueError):
                unpack_parts(bad)

    def test_job_budget_rejection_and_recovery(self):
        # A valid decoder result cannot escape the aggregate parent cap.
        with self.assertRaisesRegex(ValueError,"Job IPC budget"):
            self.launch_worker("solid",budget=JobBudget(max_ipc=1))
        self.run_worker("solid")

    def test_external_fixture_umask_independent(self):
        if not os.environ.get("GEOCITIES_7ZZ"):
            if os.environ.get("GEOCITIES_REQUIRE_7ZZ") == "1":
                self.fail("Required independent generator absent")
            self.skipTest("optional pinned 7zz oracle unavailable")
        cases = {
            "external-encoded": (
                "6ccda07eef52b9da7523a44669bebf50f2aec16ac99781988954574dabdf761a",
                "a71216ff3d36975c24af9c4fab1c6df818ba11e1ac67e1631a9f33a0a42fa356", 226, 1),
            "external-empty": (
                "3d2e4fd2fdb6f4b6e03509e55fcf855328938ce156792a5a5b72b545f9e06b4a",
                "497009cc2489c77be5d7e0489e9dad7f8fadb368d7e3f5261ea7923baf237034", 286, 1),
        }
        for mode, expected in cases.items():
            for mask in (0o077, 0o022):
                with self.subTest(mode=mode, umask=oct(mask)):
                    with tempfile.TemporaryDirectory() as root:
                        self.assertEqual(os.stat(root).st_mode & 0o777, 0o700)
                        env = {"PATH": "", "PYTHONPATH": os.getcwd(),
                               "PYTHONDONTWRITEBYTECODE": "1", "LANG": "C.UTF-8",
                               "TMPDIR": root,
                               "GEOCITIES_7ZZ": os.environ["GEOCITIES_7ZZ"]}
                        p = subprocess.run(
                            [sys.executable, os.path.abspath(__file__), "prepare", mode],
                            cwd=root, env=env, umask=mask, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=15, check=False)
                        self.assertEqual((p.returncode, p.stderr), (0, b""))
                        self.assertLessEqual(len(p.stdout), IPC_LIMIT)
                        self.assertEqual(input_pins(unpack_parts(p.stdout)), expected)
                        self.assertEqual(os.stat(root).st_mode & 0o777, 0o700)
                    self.assertFalse(os.path.exists(root))

    def test_external_solid(self):
        self.run_external("external-solid")

    def test_external_non_solid(self):
        self.run_external("external-non-solid")

    def test_external_multipart(self):
        self.run_external("external-multipart")

    def test_external_encoded_header(self):
        self.run_external("external-encoded", encoded=True)


    def test_external_encoded_repinned_mutations_rejected_and_recovery(self):
        if not os.environ.get("GEOCITIES_7ZZ"):
            if os.environ.get("GEOCITIES_REQUIRE_7ZZ")=="1":
                self.fail("Required independent generator absent")
            self.skipTest("optional pinned 7zz oracle unavailable")
        for mutation in ("appended","truncated"):
            with self.subTest(mutation=mutation):
                code,data,err,timeout=self.launch_worker("external-encoded",
                    timeout=15,mutation=mutation)
                self.assertFalse(timeout)
                self.assertNotEqual(code,0)
                self.assertEqual(data,b"")
                self.assertIn(b"Native exact compressed consumption",err)
                with self.assertRaises(ValueError):
                    self.accept_result("external-encoded",code,data,err,timeout)
                print("GEOCITIES_ISOLATED_MUTATION "+json.dumps({
                    "mutation":mutation,"archive_sha256":self.prepared_pins[0],
                    "manifest_sha256":self.prepared_pins[1],
                    "exit":code,"stdout_bytes":len(data),"rejected":True}),flush=True)
        self.run_external("external-encoded",encoded=True)

    def test_external_empty_entries(self):
        self.run_external("external-empty")

    def test_external_encrypted_rejected(self):
        self.run_external("external-encrypted", rejected=True, encoded=True)

    def test_external_unsupported_codec_rejected(self):
        self.run_external("external-unsupported", rejected=True)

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
    if len(sys.argv)==3 and sys.argv[1]=="prepare" and sys.argv[2] in (
            "external-encoded-wide","external-encoded-multipart","external-solid","external-non-solid","external-multipart","external-encoded",
            "external-encrypted","external-unsupported","external-empty"):
        prepare_external(sys.argv[2])
        raise SystemExit(0)
    if len(sys.argv) != 2 or sys.argv[1] not in ("reconstruction", "solid", "non-solid", "multipart", "disk-multipart", "encoded", "bad-crc", "bad-packed", "read-cap",
            "probe-denials", "probe-memory", "probe-cpu", "probe-wall", "probe-ipc", "probe-crash",
            "external-solid", "external-non-solid", "external-multipart", "external-encoded",
            "external-encrypted", "external-unsupported", "external-empty"):
        raise SystemExit("synthetic mode required")
    worker(sys.argv[1])
