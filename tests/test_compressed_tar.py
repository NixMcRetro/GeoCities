import bz2
import gzip
import hashlib
import io
import json
import lzma
import random
import unittest

from geocities_rebuild.compressed_tar import inventory_compressed_ustar
from geocities_rebuild.source_inventory import raw_key
from test_tar_stream import claim, member, END, ShortReader

CODECS = {"tar-gz":lambda b:gzip.compress(b,mtime=0),
          "tar-bz2":bz2.compress, "tar-xz":lzma.compress}
SUFFIXES = {"tar-gz":"tar.gz","tar-bz2":"tar.bz2","tar-xz":"tar.xz"}


def compressed_claim(blob, fmt, **opts):
    m=json.loads(claim(blob,**opts))
    a=m["archives"][0]
    a["format"]=fmt
    a["volumes"][0]["path_b64"]=raw_key(("a."+SUFFIXES[fmt]).encode())
    return json.dumps(m).encode()


class CompressedTarTests(unittest.TestCase):
    def scan(self, blob, fmt, *, manifest=None, stream=None, **opts):
        data=compressed_claim(blob,fmt) if manifest is None else manifest
        return inventory_compressed_ustar(data,io.BytesIO(blob) if stream is None else stream,
                **({"manifest_sha256":hashlib.sha256(data).hexdigest(),"archive_id":"a"}|opts))

    def test_all_codecs_preserve_occurrences_and_offsets(self):
        first=member(b"X\xff\n",b"x"*140000,prefix=b"Case")
        second=member(b"X\xff\n",b"other",prefix=b"Case",mtime=99)
        raw=first+second+member(b"dir/",flag=b"5")+END+b"\0"*512
        for fmt,encode in CODECS.items():
            with self.subTest(fmt=fmt):
                blob=encode(raw)
                stream=ShortReader(blob)
                r=self.scan(blob,fmt,stream=stream,max_expanded_bytes=len(raw))
                self.assertEqual(r["expanded_sha256"],hashlib.sha256(raw).hexdigest())
                self.assertEqual(r["expanded_bytes"],len(raw))
                self.assertEqual(r["compressed_bytes"],len(blob))
                self.assertEqual(r["offset_space"],"expanded")
                self.assertEqual(r["member_count"],3)
                self.assertEqual(r["members"][0]["path_b64"],r["members"][1]["path_b64"])
                self.assertEqual(r["members"][1]["header_offset"],len(first))
                self.assertEqual(r["members"][1]["mtime_seconds"],99)
                self.assertEqual(r["members"][0]["sha256"],hashlib.sha256(b"x"*140000).hexdigest())
                self.assertLessEqual(stream.max_request,65536)
                self.assertFalse(r["extracted"])

    def test_compressed_truncation_corruption_and_trailing(self):
        raw=member(b"a",b"abc")+END
        for fmt,encode in CODECS.items():
            blob=encode(raw)
            corrupt=bytearray(blob)
            corrupt[-5]^=0xff
            for bad in (blob[:-1],bytes(corrupt),blob+b"x",blob+encode(END)):
                with self.subTest(fmt=fmt,bad=len(bad)),self.assertRaises(ValueError):
                    self.scan(bad,fmt)
            with self.assertRaises(ValueError):
                self.scan(blob,fmt,stream=io.BytesIO(blob+b"x"))

    def test_expanded_truncation_alignment_and_trailing(self):
        for fmt,encode in CODECS.items():
            for raw in (member(b"a"),END[:512],END+b"x",END+b"\0",END+member(b"a")+END,
                        member(b"../unsafe")+END):
                with self.subTest(fmt=fmt,raw=len(raw)),self.assertRaises(ValueError):
                    self.scan(encode(raw),fmt)

    def test_independent_caps_including_zero_tail(self):
        raw=member(b"a",b"x"*10000)+END+b"\0"*200000
        # Make a block-aligned valid tail.
        raw+=b"\0"*((-len(raw))%512)
        for fmt,encode in CODECS.items():
            blob=encode(raw)
            for opts in ({"max_expanded_bytes":len(raw)-1},
                         {"max_compressed_bytes":len(blob)-1},
                         {"max_member_bytes":9999},{"max_payload_bytes":9999}):
                with self.subTest(fmt=fmt,opts=opts),self.assertRaises(ValueError):
                    self.scan(blob,fmt,**opts)
            self.assertEqual(self.scan(blob,fmt,max_expanded_bytes=len(raw))["expanded_bytes"],len(raw))

    def test_manifest_and_legacy_digest(self):
        for fmt,encode in CODECS.items():
            blob=encode(END)
            for opts in ({"sha":"0"*64},{"md5":"0"*32},{"size":len(blob)+1}):
                with self.subTest(fmt=fmt,opts=opts),self.assertRaises(ValueError):
                    self.scan(blob,fmt,manifest=compressed_claim(blob,fmt,**opts))
            r=self.scan(blob,fmt,manifest=compressed_claim(blob,fmt,
                  md5=hashlib.md5(blob,usedforsecurity=False).hexdigest(),role="historical-comparison"))
            self.assertEqual(r["dataset_role"],"historical-comparison")
            self.assertEqual(r["members"],[])
            self.assertFalse(r["provenance_verified"])

    def test_invalid_claim_no_read(self):
        class NoRead:
            def read(self,n):
                raise AssertionError("Source must not be read")
        blob=CODECS["tar-gz"](END)
        for opts in ({"manifest_sha256":"0"*64},{"archive_id":"unknown"},
                     {"max_compressed_bytes":len(blob)-1}):
            with self.subTest(opts=opts),self.assertRaises(ValueError):
                self.scan(blob,"tar-gz",stream=NoRead(),**opts)
        data=json.loads(compressed_claim(blob,"tar-gz"))
        data["archives"][0]["volumes"][0]["sha256"]=None
        with self.assertRaises(ValueError):
            self.scan(blob,"tar-gz",stream=NoRead(),manifest=json.dumps(data).encode())

    def test_xz_decoder_memory_limit(self):
        blob=lzma.compress(END,filters=[{"id":lzma.FILTER_LZMA2,"preset":0,
                                         "dict_size":64*1024*1024}])
        with self.assertRaises(ValueError):
            self.scan(blob,"tar-xz")

    def test_multiple_compressed_input_chunks_and_exact_budget(self):
        payload=random.Random(42).randbytes(200000)
        raw=member(b"data",payload)+END
        for fmt,encode in CODECS.items():
            blob=encode(raw)
            self.assertGreater(len(blob),2*65536)
            with self.subTest(fmt=fmt):
                r=self.scan(blob,fmt,max_compressed_bytes=len(blob),
                            max_expanded_bytes=len(raw),max_member_bytes=len(payload),
                            max_payload_bytes=len(payload))
                self.assertEqual(r["members"][0]["sha256"],hashlib.sha256(payload).hexdigest())
                self.assertEqual(r["expanded_bytes"],len(raw))
