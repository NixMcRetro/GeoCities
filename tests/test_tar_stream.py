import hashlib
import io
import json
import tarfile
import unittest

from geocities_rebuild.source_inventory import raw_key
from geocities_rebuild.tar_stream import inventory_ustar


def checksum(h):
    h[148:156] = b" "*8
    h[148:156] = ("%06o" % sum(h)).encode()+b"\0 "
    return h


def member(name, payload=b"", *, prefix=b"", flag=b"0", mtime=123456789):
    h=bytearray(512)
    h[:len(name)]=name
    h[100:108]=b"0000644\0"
    h[108:116]=h[116:124]=b"0000000\0"
    h[124:136]=("%011o" % len(payload)).encode()+b"\0"
    h[136:148]=("%011o" % mtime).encode()+b"\0"
    h[156:157]=flag
    h[257:265]=b"ustar\00000"
    h[345:345+len(prefix)]=prefix
    return bytes(checksum(h))+payload+b"\0"*((-len(payload))%512)


END=b"\0"*1024


def claim(raw, *, sha=None, md5=None, fmt="tar", role="original", size=None):
    return json.dumps({"version":1,"dataset_role":role,"collection_id":"fixture",
                       "evidence":[{"id":"e","kind":"synthetic","sha256":"a"*64}],
                       "archives":[{"id":"a","format":fmt,"expected_count":1,
                       "evidence_id":"e","volumes":[{"path_b64":raw_key(("a."+fmt).encode()),
                       "ordinal":0,"size":len(raw) if size is None else size,
                       "sha256":hashlib.sha256(raw).hexdigest() if sha is None else sha,
                       "md5":md5,"evidence_id":"e"}]}]}).encode()


class ShortReader:
    def __init__(self, raw):
        self.stream=io.BytesIO(raw)
        self.max_request=0

    def read(self,n):
        self.max_request=max(self.max_request,n)
        return self.stream.read(min(97,n))


class TarStreamTests(unittest.TestCase):
    def scan(self,raw,*,manifest=None,stream=None,**opts):
        data=claim(raw) if manifest is None else manifest
        return inventory_ustar(data,io.BytesIO(raw) if stream is None else stream,
                               **({"manifest_sha256":hashlib.sha256(data).hexdigest(),
                                   "archive_id":"a"}|opts))

    def test_occurrences_raw_names_offsets_and_metadata(self):
        a=member(b"X\xff\n",b"abc",prefix=b"Case")
        b=member(b"X\xff\n",b"def",prefix=b"Case",mtime=987)
        c=member(b"X\xff\n",b"",prefix=b"case")
        d=member(b"empty/",flag=b"5")
        raw=a+b+c+d+END+b"\0"*512
        r=self.scan(raw)
        self.assertEqual(r["member_count"],4)
        self.assertEqual(r["stream_bytes"],len(raw))
        self.assertEqual(r["payload_bytes"],6)
        rows=r["members"]
        self.assertEqual([x["path_b64"] for x in rows],
                         [raw_key(x) for x in (b"Case/X\xff\n",b"Case/X\xff\n",b"case/X\xff\n",b"empty/")])
        self.assertEqual([x["ordinal"] for x in rows],list(range(4)))
        self.assertEqual([x["header_offset"] for x in rows],[0,len(a),len(a+b),len(a+b+c)])
        self.assertEqual(rows[1]["data_offset"],len(a)+512)
        self.assertEqual(rows[1]["mtime_seconds"],987)
        self.assertEqual(rows[0]["header_b64"],raw_key(a[:512]))
        self.assertEqual(rows[1]["sha256"],hashlib.sha256(b"def").hexdigest())
        self.assertEqual(rows[2]["sha256"],hashlib.sha256(b"").hexdigest())
        self.assertIsNone(rows[3]["sha256"])
        self.assertFalse(r["provenance_verified"])
        self.assertFalse(r["extracted"])

    def test_nonseekable_short_reads_and_large_member(self):
        payload=b"xy"*70000
        raw=member(b"fixture",payload)+END
        stream=ShortReader(raw)
        r=self.scan(raw,stream=stream)
        self.assertEqual(r["members"][0]["sha256"],hashlib.sha256(payload).hexdigest())
        self.assertLessEqual(stream.max_request,65536)

    def test_wrong_pins_and_size(self):
        raw=member(b"a",b"x")+END
        for manifest in (claim(raw,sha="0"*64),claim(raw,md5="0"*32),
                         claim(raw,size=len(raw)+512),claim(raw,size=len(raw)-512),
                         claim(raw,fmt="zip")):
            with self.subTest(manifest=manifest),self.assertRaises(ValueError):
                self.scan(raw,manifest=manifest)
        with self.assertRaises(ValueError):
            self.scan(raw,manifest_sha256="0"*64)
        with self.assertRaises(ValueError):
            self.scan(raw,archive_id="missing")
        r=self.scan(raw,manifest=claim(raw,md5=hashlib.md5(raw,usedforsecurity=False).hexdigest(),
                                       role="historical-comparison"))
        self.assertEqual(r["dataset_role"],"historical-comparison")

    def test_bad_paths_and_member_types(self):
        for name in (b"/abs",b"../escape",b"a/../b",b"a//b",b"./a",b"a/",b""):
            with self.subTest(name=name),self.assertRaises(ValueError):
                self.scan(member(name)+END)
        for flag in (b"1",b"2",b"3",b"4",b"6",b"7",b"x",b"g",b"L",b"K",b"S"):
            with self.subTest(flag=flag),self.assertRaises(ValueError):
                self.scan(member(b"a",flag=flag)+END)
        with self.assertRaises(ValueError):
            self.scan(member(b"a/",b"x",flag=b"5")+END)

    def test_malformed_headers_and_numbers(self):
        h=bytearray(member(b"a"))
        variants=[]
        for start,end,replacement in ((257,265,b"badmagic"),(124,136,b"\x80"+b"\0"*11),
                                      (136,148,b"00000000009\0"),(1,4,b"\0x\0"),
                                      (500,501,b"x"),(157,158,b"x")):
            bad=h.copy()
            bad[start:end]=replacement
            variants.append(bytes(checksum(bad)))
        bad=h.copy()
        bad[0]=ord("b")
        variants.append(bytes(bad))
        for bad in variants:
            with self.subTest(bad=bad[:16]),self.assertRaises(ValueError):
                self.scan(bad+END)

    def test_truncation_padding_and_trailing_data(self):
        one=member(b"a",b"x")
        for raw in (one,one+b"\0"*512,one[:-512]+END,
                    one[:513]+b"x"+one[514:]+END,one+END+b"x"*512,
                    one+END+one+END):
            with self.subTest(length=len(raw)),self.assertRaises(ValueError):
                self.scan(raw)
        raw=one+END
        with self.assertRaises(ValueError):
            self.scan(raw,stream=io.BytesIO(raw+b"x"))

    def test_limits_and_no_partial_return(self):
        raw=member(b"a",b"abc")+member(b"b",b"def")+END
        for opts in ({"max_members":1},{"max_member_bytes":2},
                     {"max_payload_bytes":5},{"max_stream_bytes":len(raw)-1},
                     {"max_members":True}):
            with self.subTest(opts=opts),self.assertRaises(ValueError):
                self.scan(raw,**opts)
        self.assertEqual(self.scan(raw,max_members=2,max_member_bytes=3,
                                   max_payload_bytes=6)["payload_bytes"],6)

    def test_empty_archive(self):
        r=self.scan(END)
        self.assertEqual(r["members"],[])
        self.assertEqual(r["stream_bytes"],1024)

    def test_stdlib_ustar_interoperability(self):
        stream=io.BytesIO()
        name="A"*120+"/"+"Case"+"/"+"B"*80
        with tarfile.open(fileobj=stream,mode="w",format=tarfile.USTAR_FORMAT,
                          encoding="utf-8",errors="surrogateescape") as tar:
            for path,payload in ((name,b"first"),("raw/\udcff\n",b"second"),(name,b"third")):
                info=tarfile.TarInfo(path)
                info.size=len(payload)
                info.mtime=123456789
                tar.addfile(info,io.BytesIO(payload))
            directory=tarfile.TarInfo("empty")
            directory.type=tarfile.DIRTYPE
            tar.addfile(directory)
        raw=stream.getvalue()
        r=self.scan(raw)
        self.assertEqual(r["member_count"],4)
        self.assertEqual([x["path_b64"] for x in r["members"]],
                         [raw_key(name.encode()),raw_key(b"raw/\xff\n"),
                          raw_key(name.encode()),raw_key(b"empty/")])
        self.assertEqual(r["payload_bytes"],16)
        self.assertEqual(r["members"][2]["sha256"],hashlib.sha256(b"third").hexdigest())

    def test_read_budget_rejected_before_reading(self):
        class NoRead:
            def read(self,n):
                raise AssertionError("Invalid claims must not consume source")
        raw=member(b"a",b"x")+END
        for opts in ({"manifest_sha256":"0"*64},{"max_stream_bytes":1024},
                     {"archive_id":"missing"}):
            with self.subTest(opts=opts),self.assertRaises(ValueError):
                self.scan(raw,stream=NoRead(),**opts)
        manifest=json.loads(claim(raw))
        manifest["archives"][0]["volumes"][0]["sha256"]=None
        with self.assertRaises(ValueError):
            self.scan(raw,stream=NoRead(),manifest=json.dumps(manifest).encode())
