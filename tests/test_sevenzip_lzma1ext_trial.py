"""Independent pinned 7zz encoded-header exact-consumption experiment."""
import hashlib
import json
import lzma
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

from geocities_rebuild.sevenzip_header import _Header, _streams
from sevenzip_input_packet import unpack_parts
from sevenzip_lzma1ext_trial import decode
from test_sevenzip_preflight import claims
from geocities_rebuild.sevenzip_virtual import open_virtual_7z
from geocities_rebuild.sevenzip_header import read_header_identity

PIN="6ccda07eef52b9da7523a44669bebf50f2aec16ac99781988954574dabdf761a"
MANIFEST="a71216ff3d36975c24af9c4fab1c6df818ba11e1ac67e1631a9f33a0a42fa356"


class Lzma1ExtTrialTests(unittest.TestCase):
    def test_native_eos_and_appended_byte(self):
        plain=b"synthetic fixed native probe"*10
        options=dict(dictionary=4096,lc=3,lp=0,pb=2,size=len(plain))
        packed=lzma.compress(plain,format=lzma.FORMAT_RAW,filters=[
            dict(id=lzma.FILTER_LZMA1,dict_size=4096,lc=3,lp=0,pb=2)])
        positive=decode(packed,allow_eos=True,**options)
        self.assertTrue(positive["exact"])
        self.assertEqual(positive["plain"],plain)
        self.assertFalse(decode(packed+b"x",allow_eos=True,**options)["exact"])
        self.assertFalse(decode(packed,allow_eos=False,**options)["exact"])

    def test_independent_encoded_header_consumption(self):
        if not os.environ.get("GEOCITIES_7ZZ"):
            if os.environ.get("GEOCITIES_REQUIRE_7ZZ")=="1":
                self.fail("Required independent generator absent")
            self.skipTest("optional pinned 7zz oracle unavailable")
        script=Path(__file__).with_name("test_sevenzip_decoder_trial.py").resolve()
        env=os.environ.copy()
        env["PYTHONPATH"]=str(script.parent.parent)
        with tempfile.TemporaryDirectory() as tmp:
            p=subprocess.run([sys.executable,str(script),"prepare","external-encoded"],
                cwd=tmp,env=env,stdin=subprocess.DEVNULL,capture_output=True,
                timeout=15,check=False)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(p.stderr,b"")
        parts=unpack_parts(p.stdout)
        self.assertEqual(len(parts),1)
        raw=parts[0]
        self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),(226,PIN))
        manifest=claims(parts,multipart=False)
        self.assertEqual(hashlib.sha256(manifest).hexdigest(),MANIFEST)
        key=json.loads(manifest)["archives"][0]["volumes"][0]["path_b64"]
        cursor,report=open_virtual_7z(manifest,{key:raw},
            manifest_sha256=MANIFEST,archive_id="a")
        metadata=read_header_identity(cursor,report)
        self.assertEqual(metadata["encoded_header_method"],"lzma1")
        self.assertFalse(metadata["encoded_header_eof"])
        offset=report["next_header"]["offset"]
        h=_Header(raw[offset:])
        h.expect(23)
        folders,streams=_streams(h,65536,encoded_header=True)
        h.done()
        self.assertEqual(len(folders),1)
        f=folders[0]
        self.assertEqual(f["method"],"lzma1")
        start=f["packed_offset"]
        end=start+f["packed_size"]
        self.assertEqual(end,offset)
        packed=raw[start:end]
        opts=dict(dictionary=f["dictionary"],lc=f["lc"],lp=f["lp"],
                  pb=f["pb"],size=f["unpack_size"])
        expected_crc=streams[0]["crc32"]
        def check(data, options):
            result=decode(data,**options)
            plain=result.pop("plain")
            result["crc_match"]=zlib.crc32(plain)==expected_crc
            result["sha_match"]=hashlib.sha256(plain).hexdigest()==metadata["header_sha256"]
            result["accepted"]=result["exact"] and result["crc_match"] and result["sha_match"]
            return result
        cases={"independent":check(packed,opts),
               "appended":check(packed+b"x",opts),
               "truncated":check(packed[:-1],opts),
               "wrong_size":check(packed,opts|{"size":opts["size"]-1})}
        print("GEOCITIES_LZMA1EXT "+json.dumps(cases,sort_keys=True),flush=True)
        self.assertTrue(cases["independent"]["accepted"],cases)
        for name in ("appended","truncated","wrong_size"):
            self.assertFalse(cases[name]["accepted"],cases)
