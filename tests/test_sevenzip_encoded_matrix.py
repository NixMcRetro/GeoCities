"""Fixed independent encoded-header compatibility matrix (preparer only)."""
import hashlib
import json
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
from sevenzip_lzma1ext_trial import verify_exact, preload
from test_sevenzip_decoder_trial import expected_entries
from test_sevenzip_preflight import claims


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
                    meta=read_header_identity(cursor,report)
                    self.assertEqual(meta["encoded_header_method"],"lzma1")
                    self.assertFalse(meta["encoded_header_eof"])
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
                    offset=report["next_header"]["offset"]
                    h=_Header(raw[offset:])
                    h.expect(23)
                    folders,_=_streams(h,65536,encoded_header=True)
                    h.done()
                    f=folders[0]
                    evidence[mode]=dict(archive_sha256=report["logical_sha256"],
                        manifest_sha256=report["manifest_sha256"],header_sha256=native,
                        archive_bytes=len(raw),volumes=len(parts),packed=f["packed_size"],
                        expanded=f["unpack_size"],dictionary=f["dictionary"],
                        lc=f["lc"],lp=f["lp"],pb=f["pb"],solid=meta["solid"],
                        reproducible=True,cursor=cursor.usage())
        print("GEOCITIES_ENCODED_MATRIX "+json.dumps(evidence,sort_keys=True),flush=True)
