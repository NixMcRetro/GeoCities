import hashlib
import io
import json
import struct
import unittest
import zlib

from geocities_rebuild.sevenzip_preflight import preflight_7z, MAGIC
from geocities_rebuild.source_inventory import raw_key
from test_tar_stream import ShortReader


def envelope(packed=b"", header=b"\x01\x00", *, offset=None, crc=None, version=b"\0\x04"):
    tail=struct.pack("<QQI",len(packed) if offset is None else offset,len(header),
                     zlib.crc32(header) if crc is None else crc)
    return MAGIC+version+struct.pack("<I",zlib.crc32(tail))+tail+packed+header


def claims(parts, *, multipart=True, role="original"):
    vols=[]
    for i,b in enumerate(parts):
        name=("a.7z.%03d"%(i+1)) if multipart else "a.7z"
        vols.append({"path_b64":raw_key(name.encode()),"ordinal":i+1 if multipart else 0,
                     "size":len(b),"sha256":hashlib.sha256(b).hexdigest(),
                     "md5":hashlib.md5(b,usedforsecurity=False).hexdigest(),"evidence_id":"e"})
    return json.dumps({"version":1,"dataset_role":role,"collection_id":"fixture",
          "evidence":[{"id":"e","kind":"synthetic","sha256":"a"*64}],
          "archives":[{"id":"a","format":"7z-volume" if multipart else "7z",
                       "expected_count":len(vols),"volumes":vols,"evidence_id":"e"}]}).encode()


class SevenZipTests(unittest.TestCase):
    def scan(self,parts,*,manifest=None,streams=None,**opts):
        data=claims(parts) if manifest is None else manifest
        if streams is None:
            vols=sorted(json.loads(data)["archives"][0]["volumes"],key=lambda v:v["ordinal"])
            streams={v["path_b64"]:ShortReader(b) for v,b in zip(vols,parts)}
        return preflight_7z(data,streams,**({"manifest_sha256":hashlib.sha256(data).hexdigest(),
                                           "archive_id":"a"}|opts))

    def test_cross_volume_headers_and_large_packed_stream(self):
        raw=envelope(b"x"*140000,b"\x17"+b"y"*100000)
        parts=[raw[:9],raw[9:25],raw[25:140033],raw[140033:150000],raw[150000:]]
        manifest=json.loads(claims(parts))
        manifest["archives"][0]["volumes"].reverse()
        data=json.dumps(manifest).encode()
        vols=sorted(manifest["archives"][0]["volumes"],key=lambda v:v["ordinal"])
        streams={v["path_b64"]:ShortReader(b) for v,b in reversed(list(zip(vols,parts)))}
        r=self.scan(parts,manifest=data,streams=streams)
        self.assertEqual(r["logical_sha256"],hashlib.sha256(raw).hexdigest())
        self.assertEqual(r["next_header"]["offset"],140032)
        self.assertEqual(r["next_header"]["kind_hint"],"encoded_header")
        self.assertEqual([v["logical_offset"] for v in r["volumes"]],
                         [0,9,25,140033,150000])
        self.assertTrue(all(s.max_request<=65536 for s in streams.values()))
        self.assertFalse(r["member_inventory_verified"])
        self.assertEqual(r["solid_status"],"unknown")

    def test_single_and_empty_envelopes(self):
        for raw,kind in ((envelope(), "plain_header"),(envelope(header=b""),"empty")):
            r=self.scan([raw],manifest=claims([raw],multipart=False,role="historical-comparison"))
            self.assertEqual(r["next_header"]["kind_hint"],kind)
            self.assertEqual(r["dataset_role"],"historical-comparison")
            self.assertFalse(r["provenance_verified"])

    def test_bad_signature_version_and_header_crc(self):
        raw=envelope(b"packed")
        broken=bytearray(raw)
        broken[8]^=1
        for bad in (b"x"+raw[1:],envelope(version=b"\0\x05"),bytes(broken),
                    envelope(b"packed",crc=0),envelope(header=b"\x02\x00")):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                self.scan([bad])

    def test_header_extents_and_trailing_data(self):
        raw=envelope(b"packed")
        for bad in (raw[:-1],raw+b"x",envelope(b"packed",offset=2**64-1),
                    envelope(b"packed",header=b"")):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                self.scan([bad])

    def test_volume_fixity_and_exact_eof(self):
        raw=envelope(b"abcdefgh")
        parts=[raw[:35],raw[35:]]
        manifest=claims(parts)
        for wrong in ([parts[0],parts[1]+b"x"],[parts[0],parts[1][:-1]],
                      [parts[0],b"x"+parts[1][1:]]):
            with self.subTest(wrong=wrong),self.assertRaises(ValueError):
                self.scan(wrong,manifest=manifest)
        for field,value in (("sha256","0"*64),("md5","0"*32)):
            m=json.loads(manifest)
            m["archives"][0]["volumes"][1][field]=value
            with self.assertRaises(ValueError):
                self.scan(parts,manifest=json.dumps(m).encode())

    def test_preflight_rejects_before_reads(self):
        class NoRead:
            def read(self,n):
                raise AssertionError("Invalid preflight must not read")
        raw=envelope()
        parts=[raw[:10],raw[10:]]
        data=claims(parts)
        vols=json.loads(data)["archives"][0]["volumes"]
        streams={v["path_b64"]:NoRead() for v in vols}
        for opts in ({"max_input_bytes":len(raw)-1},{"max_volumes":1},
                     {"archive_id":"missing"},{"manifest_sha256":"0"*64}):
            with self.subTest(opts=opts),self.assertRaises(ValueError):
                self.scan(parts,manifest=data,streams=streams,**opts)
        for bad in ({vols[0]["path_b64"]:NoRead()},dict.fromkeys(streams,NoRead()),
                    streams|{"extra":NoRead()}):
            with self.assertRaises(ValueError):
                self.scan(parts,manifest=data,streams=bad)
        m=json.loads(data)
        m["archives"][0]["volumes"][1]["sha256"]=None
        with self.assertRaises(ValueError):
            self.scan(parts,manifest=json.dumps(m).encode(),streams=streams)

    def test_exact_budgets_and_header_cap(self):
        raw=envelope(b"packed",b"\x01"+b"x"*100)
        self.assertEqual(self.scan([raw],max_input_bytes=len(raw),
                          max_volumes=1,max_next_header_bytes=101)["logical_bytes"],len(raw))
        with self.assertRaises(ValueError):
            self.scan([raw],max_next_header_bytes=100)
        with self.assertRaises(ValueError):
            self.scan([raw,b""])

    def test_non_synthetic_claim_rejected_before_read(self):
        class NoRead:
            def read(self, n):
                raise AssertionError("Non-synthetic claim must not read")
        raw = envelope()
        obj = json.loads(claims([raw]))
        obj["evidence"][0]["kind"] = "publisher-metadata"
        manifest = json.dumps(obj).encode()
        key = obj["archives"][0]["volumes"][0]["path_b64"]
        with self.assertRaisesRegex(ValueError, "synthetic"):
            self.scan([raw], manifest=manifest, streams={key: NoRead()})
