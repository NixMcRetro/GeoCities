"""Fixed independent encoded-header compatibility matrix (preparer only)."""
import hashlib
import json
import lzma
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zlib

from geocities_rebuild.sevenzip_header import _Header, _streams, read_header_identity
from geocities_rebuild.sevenzip_virtual import open_virtual_7z
from sevenzip_input_packet import unpack_parts
from sevenzip_lzma1ext_trial import verify_exact, preload, decode
from test_sevenzip_decoder_trial import expected_entries
from test_sevenzip_preflight import claims, envelope


class EncodedMatrixTests(unittest.TestCase):
    def test_fixed_independent_wide_and_multipart(self):
        if not os.environ.get("GEOCITIES_7ZZ"):
            if os.environ.get("GEOCITIES_REQUIRE_7ZZ")=="1":
                self.fail("Required independent generator absent")
            self.skipTest("optional pinned 7zz oracle unavailable")
        script=Path(__file__).with_name("test_sevenzip_decoder_trial.py").resolve()
        # Two bounded, independent preparer invocations per mode establish
        # reproducibility. These are observed pins, not pre-established pins.
        env={"PATH":"","PYTHONPATH":str(script.parent.parent),"LANG":"C.UTF-8",
             "PYTHONDONTWRITEBYTECODE":"1","GEOCITIES_7ZZ":os.environ["GEOCITIES_7ZZ"]}
        library=preload(exact_version=True)
        evidence={}
        for mode in ("external-encoded-wide","external-encoded-multipart"):
            with self.subTest(mode=mode):
                outputs=[]
                for _ in range(2):
                    with tempfile.TemporaryDirectory() as root:
                        p=subprocess.run([sys.executable,str(script),"prepare",mode],
                            cwd=root,env=env|{"TMPDIR":root},stdin=subprocess.DEVNULL,
                            capture_output=True,timeout=15,check=False)
                        self.assertEqual(p.returncode,0,p.stderr)
                        self.assertEqual(p.stderr,b"")
                        outputs.append(unpack_parts(p.stdout))
                parts=outputs[0]
                self.assertEqual(parts,outputs[1])
                self.assertEqual(len(parts)>1,mode.endswith("multipart"))
                raw=b"".join(parts)
                m=claims(parts,multipart=len(parts)>1)
                keys=[v["path_b64"] for v in json.loads(m)["archives"][0]["volumes"]]
                cursor,report=open_virtual_7z(m,dict(zip(keys,parts)),
                    manifest_sha256=hashlib.sha256(m).hexdigest(),archive_id="a",
                    max_input_bytes=65536,max_read_bytes=262144,max_operations=256)
                with cursor:
                    native=verify_exact(cursor,report,library)
                    offset=report["next_header"]["offset"]
                    h=_Header(raw[offset:])
                    h.expect(23)
                    folders,streams=_streams(h,65536,encoded_header=True)
                    h.done()
                    f=folders[0]
                    self.assertEqual(f["method"],"lzma1")
                    packed=raw[f["packed_offset"]:offset]
                    options={k:f[k] for k in ("lc","lp","pb")}
                    result=decode(packed,dictionary=f["dictionary"],size=f["unpack_size"],
                        allow_eos=True,_library=library,**options)
                    self.assertTrue(result["exact"])
                    plain=result["plain"]
                    self.assertEqual(zlib.crc32(plain),streams[0]["crc32"])
                    self.assertEqual(hashlib.sha256(plain).hexdigest(),native)
                    d=lzma.LZMADecompressor(format=lzma.FORMAT_RAW,filters=[
                        dict(id=lzma.FILTER_LZMA1,dict_size=f["dictionary"],**options)])
                    python_plain=d.decompress(packed,max_length=f["unpack_size"]+1)
                    python_state=dict(eof=d.eof,needs_input=d.needs_input,
                        unused_bytes=len(d.unused_data),produced=len(python_plain),
                        output_matches=python_plain==plain)
                    if mode=="external-encoded-wide":
                        # Known fail-closed dialect disagreement: never count
                        # this original archive as accepted by the Python gate.
                        with self.assertRaisesRegex(ValueError,"Incomplete or trailing encoded header"):
                            read_header_identity(cursor,report)
                        # Diagnostic only: construct a NEW plain-header archive
                        # to independently validate native decoded metadata.
                        rebuilt=envelope(raw[32:f["packed_offset"]],plain)
                        rm=claims([rebuilt],multipart=False)
                        rk=json.loads(rm)["archives"][0]["volumes"][0]["path_b64"]
                        rc,rr=open_virtual_7z(rm,{rk:rebuilt},
                            manifest_sha256=hashlib.sha256(rm).hexdigest(),archive_id="a")
                        with rc:
                            meta=read_header_identity(rc,rr)
                        self.assertFalse(meta["encoded"])
                        python_gate="rejected"
                    else:
                        meta=read_header_identity(cursor,report)
                        self.assertEqual(meta["encoded_header_method"],"lzma1")
                        self.assertFalse(meta["encoded_header_eof"])
                        python_gate="accepted"
                    self.assertEqual(meta["header_sha256"],native)
                    self.assertEqual(meta["solid"],mode.endswith("multipart"))
                    self.assertEqual(len(meta["members"]),3)
                    for i,(member,(name,payload,timestamp,kind)) in enumerate(
                            zip(meta["members"],expected_entries(mode))):
                        self.assertEqual(member["ordinal"],i)
                        self.assertEqual(member["raw_utf16le_hex"],name.encode("utf-16le").hex())
                        self.assertEqual(member["kind"],kind)
                        self.assertEqual(member["size"],len(payload))
                        self.assertEqual(member["crc32"],zlib.crc32(payload))
                        self.assertEqual(member["mtime_filetime"],(timestamp+11644473600)*10000000)
                    evidence[mode]=dict(archive_sha256=report["logical_sha256"],
                        manifest_sha256=report["manifest_sha256"],header_sha256=native,
                        archive_bytes=len(raw),volumes=len(parts),packed=f["packed_size"],
                        expanded=f["unpack_size"],dictionary=f["dictionary"],
                        lc=f["lc"],lp=f["lp"],pb=f["pb"],solid=meta["solid"],
                        reproducible=True,python_gate=python_gate,python_state=python_state,
                        native_exact=True,cursor=cursor.usage())
        print("GEOCITIES_ENCODED_MATRIX "+json.dumps(evidence,sort_keys=True),flush=True)
