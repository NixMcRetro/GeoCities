"""Optional target C ABI gate: use only an already installed toolchain."""
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest
import zlib

from geocities_rebuild.sevenzip_header import _Header, _streams, read_header_identity
from geocities_rebuild.sevenzip_virtual import open_virtual_7z
from sevenzip_input_packet import unpack_parts
from test_sevenzip_preflight import claims
from test_sevenzip_lzma1ext_trial import PIN, MANIFEST


class ScalarAbiGate(unittest.TestCase):
    def test_existing_toolchain_independent_fixture(self):
        cc=shutil.which("cc")
        header=Path("/usr/include/lzma.h").is_file()
        print("GEOCITIES_SCALAR_ABI_CAPABILITY "+json.dumps(dict(
            system=platform.system(),machine=platform.machine(),cc=bool(cc),
            conventional_header=header),sort_keys=True),flush=True)
        if platform.system()!="Linux" or platform.machine()!="x86_64":
            self.skipTest("scalar ABI target Linux x86-64 unavailable")
        if not cc or not header:
            self.skipTest("existing C compiler or liblzma development header unavailable; no install")
        if not os.environ.get("GEOCITIES_7ZZ"):
            if os.environ.get("GEOCITIES_REQUIRE_7ZZ")=="1":
                self.fail("Required pinned independent generator absent")
            self.skipTest("optional pinned 7zz oracle unavailable")
        tests=Path(__file__).resolve().parent
        env=os.environ.copy()
        env["PYTHONPATH"]=str(tests.parent)
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/"shim.so"
            p=subprocess.run([cc,"-std=c11","-Wall","-Wextra","-Werror","-O2",
                "-shared","-fPIC",str(tests/"lzma1ext_shim.c"),"-llzma","-o",str(target)],
                cwd=tmp,stdin=subprocess.DEVNULL,capture_output=True,timeout=30,check=False)
            self.assertEqual(p.returncode,0,p.stderr)
            lib=C.CDLL(str(target))
            for name in ("gc_lzma1ext_abi","gc_lzma1ext_runtime","gc_lzma1ext_headers"):
                fn=getattr(lib,name)
                fn.argtypes=[]
                fn.restype=C.c_uint32
            self.assertEqual(lib.gc_lzma1ext_abi(),1)
            runtime=lib.gc_lzma1ext_runtime()
            self.assertEqual(runtime,lib.gc_lzma1ext_headers())
            if os.environ.get("GEOCITIES_REQUIRE_LIBARCHIVE")=="1":
                self.assertEqual(runtime,50080032)
            fn=lib.gc_lzma1ext_decode
            fn.argtypes=[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t,
                         *([C.c_uint32]*6),C.POINTER(C.c_size_t),
                         C.POINTER(C.c_size_t),C.POINTER(C.c_uint32)]
            fn.restype=C.c_int
            p=subprocess.run([sys.executable,str(tests/"test_sevenzip_decoder_trial.py"),
                "prepare","external-encoded"],cwd=tmp,env=env,stdin=subprocess.DEVNULL,
                capture_output=True,timeout=15,check=False)
            self.assertEqual((p.returncode,p.stderr),(0,b""))
            parts=unpack_parts(p.stdout)
            self.assertEqual(len(parts),1)
            raw=parts[0]
            self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),(226,PIN))
            manifest=claims(parts,multipart=False)
            self.assertEqual(hashlib.sha256(manifest).hexdigest(),MANIFEST)
            key=json.loads(manifest)["archives"][0]["volumes"][0]["path_b64"]
            cursor,report=open_virtual_7z(manifest,{key:raw},
                manifest_sha256=MANIFEST,archive_id="a")
            with cursor:
                meta=read_header_identity(cursor,report)
                self.assertFalse(meta["encoded_header_eof"])
                offset=report["next_header"]["offset"]
                h=_Header(raw[offset:])
                h.expect(23)
                folders,streams=_streams(h,65536,encoded_header=True)
                h.done()
                self.assertEqual((len(folders),len(streams)),(1,1))
                f=folders[0]
                self.assertEqual(f["method"],"lzma1")
                start=f["packed_offset"]
                self.assertEqual(start+f["packed_size"],offset)
                packed=raw[start:offset]
                size=f["unpack_size"]
                cases={}
                for name,data,expected in (("independent",packed,size),
                        ("appended",packed+b"x",size),("truncated",packed[:-1],size),
                        ("wrong_size",packed,size-1)):
                    src=C.create_string_buffer(data)
                    dst=C.create_string_buffer(b"\xff"*(expected+1),expected+1)
                    ip,op,native=C.c_size_t(),C.c_size_t(),C.c_uint32()
                    rc=fn(src,len(data),dst,len(dst),f["dictionary"],f["lc"],f["lp"],
                        f["pb"],expected,0,C.byref(ip),C.byref(op),C.byref(native))
                    if name=="independent":
                        self.assertEqual((rc,ip.value,op.value),(0,len(data),expected))
                        plain=dst.raw[:op.value]
                        self.assertEqual(zlib.crc32(plain),streams[0]["crc32"])
                        self.assertEqual(hashlib.sha256(plain).hexdigest(),meta["header_sha256"])
                    else:
                        self.assertNotEqual(rc,0)
                        self.assertEqual(dst.raw,b"\0"*len(dst))
                    cases[name]=dict(shim_return=rc,native_return=native.value,
                        consumed=ip.value,available=len(data),produced=op.value)
                print("GEOCITIES_SCALAR_ABI "+json.dumps(dict(runtime=runtime,cases=cases),
                    sort_keys=True),flush=True)
