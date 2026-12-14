import hashlib
import io
import json
import random
import stat
import struct
import unittest
import warnings
import zipfile

from geocities_rebuild.source_inventory import raw_key
from geocities_rebuild.zip_stream import inventory_zip, CENTRAL, END
from test_tar_stream import claim, ShortReader


def fixture(entries=(), *, compression=zipfile.ZIP_DEFLATED, comment=b""):
    stream=io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore",UserWarning)
        with zipfile.ZipFile(stream,"w",compression=compression) as z:
            z.comment=comment
            for name,payload in entries:
                info=zipfile.ZipInfo(name,date_time=(2000,1,2,3,4,6))
                info.create_system=3
                info.compress_type=compression
                info.external_attr=((stat.S_IFDIR|0o755)<<16)|16 if name.endswith("/") else (stat.S_IFREG|0o644)<<16
                info.comment=b"member comment"
                z.writestr(info,payload)
    return stream.getvalue()


class ZipTests(unittest.TestCase):
    def scan(self,raw,*,manifest=None,stream=None,**opts):
        data=claim(raw,fmt="zip") if manifest is None else manifest
        return inventory_zip(data,io.BytesIO(raw) if stream is None else stream,
                **({"manifest_sha256":hashlib.sha256(data).hexdigest(),"archive_id":"a"}|opts))

    def test_stored_and_deflated_duplicate_raw_names(self):
        for method in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):
            raw=fixture([("Case/rawX",b"first"),("Case/rawX",b"second"),
                         ("case/rawX",b""),("empty/",b""),("UTF-8-\u00e9",b"x")],
                         compression=method,comment=b"archive comment")
            raw=raw.replace(b"rawX",b"raw\xff")
            stream=ShortReader(raw)
            r=self.scan(raw,stream=stream)
            rows=r["members"]
            self.assertEqual([x["path_b64"] for x in rows[:4]],
                             [raw_key(x) for x in (b"Case/raw\xff",b"Case/raw\xff",b"case/raw\xff",b"empty/")])
            self.assertEqual([x["ordinal"] for x in rows],list(range(5)))
            self.assertEqual(rows[1]["sha256"],hashlib.sha256(b"second").hexdigest())
            self.assertIsNone(rows[3]["sha256"])
            self.assertEqual(rows[4]["flags"],0x800)
            self.assertEqual(r["archive_comment_b64"],raw_key(b"archive comment"))
            self.assertEqual(r["payload_bytes"],12)
            self.assertLessEqual(stream.max_request,65536)
            self.assertFalse(r["provenance_verified"])

    def test_empty_archive(self):
        self.assertEqual(self.scan(fixture())["members"],[])

    def test_large_chunks_and_exact_budgets(self):
        for payload in (b"x"*200000,random.Random(42).randbytes(200000)):
            raw=fixture([("a",payload)])
            r=self.scan(raw,max_archive_bytes=len(raw),max_member_bytes=len(payload),
                        max_payload_bytes=len(payload),max_members=1)
            self.assertEqual(r["members"][0]["sha256"],hashlib.sha256(payload).hexdigest())
            for opts in ({"max_archive_bytes":len(raw)-1},{"max_member_bytes":len(payload)-1},
                         {"max_payload_bytes":len(payload)-1},{"max_metadata_bytes":22}):
                with self.subTest(opts=opts),self.assertRaises(ValueError):
                    self.scan(raw,**opts)

    def test_local_central_and_end_disagreement(self):
        raw=fixture([("abc",b"payload")])
        central=raw.index(CENTRAL)
        end=raw.index(END,central)
        for pos in (central+46,central+16,central+42,end+12,end+16,end+10):
            bad=bytearray(raw)
            bad[pos]^=1
            with self.subTest(pos=pos),self.assertRaises(ValueError):
                self.scan(bytes(bad))

    def test_bad_paths_and_attributes(self):
        for name in ("../a","/a","a//b","C:/a","a\\b","./a"):
            with self.subTest(name=name),self.assertRaises(ValueError):
                self.scan(fixture([(name,b"")]))
        raw=fixture([("abc",b"payload")])
        central=raw.index(CENTRAL)
        for mode in (stat.S_IFLNK,stat.S_IFIFO,stat.S_IFDIR):
            bad=bytearray(raw)
            struct.pack_into("<I",bad,central+38,mode<<16)
            with self.assertRaises(ValueError):
                self.scan(bytes(bad))

    def test_unsupported_flags_and_extra_fields(self):
        raw=fixture([("abc",b"payload")])
        for pos,fmt,value in ((6,"<H",1),(6,"<H",8),(8,"<H",99),(28,"<H",1),(4,"<H",45)):
            bad=bytearray(raw)
            struct.pack_into(fmt,bad,pos,value)
            with self.subTest(pos=pos,value=value),self.assertRaises(ValueError):
                self.scan(bytes(bad))
        raw=fixture([("\u00e9",b"payload")]).replace(b"\xc3\xa9",b"\xff\xff")
        with self.assertRaises(ValueError):
            self.scan(raw)

    def test_crc_and_stream_integrity(self):
        raw=fixture([("abc",b"payload")],compression=zipfile.ZIP_STORED)
        bad=raw.replace(b"payload",b"PAYLOAD")
        for blob in (bad,raw[:-1],raw+b"x",b"x"+raw):
            with self.assertRaises(ValueError):
                self.scan(blob)
        for opts in ({"sha":"0"*64},{"md5":"0"*32},{"size":len(raw)+1}):
            with self.assertRaises(ValueError):
                self.scan(raw,manifest=claim(raw,fmt="zip",**opts))
        with self.assertRaises(ValueError):
            self.scan(raw,stream=io.BytesIO(raw+b"x"))
        r=self.scan(raw,manifest=claim(raw,fmt="zip",md5=hashlib.md5(raw,usedforsecurity=False).hexdigest(),
                                       role="historical-comparison"))
        self.assertEqual(r["dataset_role"],"historical-comparison")

    def test_deflate_declared_size_and_trailing_extent(self):
        raw=fixture([("a",b"x"*100000)])
        central=raw.index(CENTRAL)
        for pos,value in ((22,99999),(22,100001),(18,1),
                          (18,struct.unpack_from("<I",raw,18)[0]+1)):
            bad=bytearray(raw)
            struct.pack_into("<I",bad,pos,value)
            struct.pack_into("<I",bad,central+(24 if pos==22 else 20),value)
            with self.subTest(pos=pos,value=value),self.assertRaises(ValueError):
                self.scan(bytes(bad))

    def test_preflight_and_member_limit(self):
        raw=fixture([("a",b"x"),("b",b"y")])
        with self.assertRaises(ValueError):
            self.scan(raw,max_members=1)
        class NoRead:
            def read(self,n):
                raise AssertionError("Invalid claims must not consume input")
        for opts in ({"archive_id":"unknown"},{"manifest_sha256":"0"*64},
                     {"max_archive_bytes":len(raw)-1}):
            with self.assertRaises(ValueError):
                self.scan(raw,stream=NoRead(),**opts)
        m=json.loads(claim(raw,fmt="zip"))
        m["archives"][0]["volumes"][0]["sha256"]=None
        with self.assertRaises(ValueError):
            self.scan(raw,stream=NoRead(),manifest=json.dumps(m).encode())

    def test_reordered_central_records_and_duplicate_offsets(self):
        raw=fixture([("a",b"first"),("b",b"second")])
        start=raw.index(CENTRAL)
        second=raw.index(CENTRAL,start+4)
        end=raw.index(END,second)
        reordered=raw[:start]+raw[second:end]+raw[start:second]+raw[end:]
        r=self.scan(reordered)
        self.assertEqual([x["path_b64"] for x in r["members"]],[raw_key(b"a"),raw_key(b"b")])
        self.assertEqual([x["central_ordinal"] for x in r["members"]],[1,0])
        bad=bytearray(raw)
        struct.pack_into("<I",bad,second+42,0)
        with self.assertRaises(ValueError):
            self.scan(bytes(bad))
