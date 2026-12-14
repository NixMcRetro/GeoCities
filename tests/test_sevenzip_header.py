import copy
import hashlib
import os
from contextlib import ExitStack
import json
import lzma
import struct
import unittest
import zlib

from geocities_rebuild.sevenzip_header import read_header_identity
from geocities_rebuild.sevenzip_virtual import open_virtual_7z
from test_sevenzip_preflight import claims,envelope
from test_sevenzip_decoder_trial import fixture,number,NAMES,PAYLOADS,TIMES
from geocities_rebuild.sevenzip_disk import open_disk_virtual_7z
import tempfile


def split(raw):
    offset,size,_=struct.unpack("<QQI",raw[12:32])
    return raw[32:32+offset],raw[32+offset:32+offset+size]


def encoded(raw, *, bad_crc=False, dictionary_prop=0):
    data,header=split(raw)
    packed=lzma.compress(header,format=lzma.FORMAT_RAW,
        filters=[{"id":lzma.FILTER_LZMA2,"dict_size":4096}])
    outer=b"\x17\x06"+number(len(data))+b"\x01\x09"+number(len(packed))+b"\x00"
    outer+=b"\x07\x0b\x01\x00\x01\x21\x21\x01"+bytes([dictionary_prop])+b"\x0c"+number(len(header))
    outer+=b"\x0a\x01"+struct.pack("<I",zlib.crc32(header)^int(bad_crc))+b"\x00\x00"
    return envelope(data+packed,outer)


def inspect(raw, **opts):
    parts=[raw[:9],raw[9:32],raw[32:]]
    m=claims(parts)
    vols=json.loads(m)["archives"][0]["volumes"]
    cursor,report=open_virtual_7z(m,{v["path_b64"]:b for v,b in zip(vols,parts)},
        manifest_sha256=hashlib.sha256(m).hexdigest(),archive_id="a")
    with cursor:
        result=read_header_identity(cursor,report,**opts)
        if cursor.tell()!=0:
            raise AssertionError("Cursor not rewound")
        return result


class HeaderTests(unittest.TestCase):
    def test_plain_solid_and_non_solid(self):
        for solid in (True,False):
            r=inspect(fixture(solid))
            self.assertEqual(r["solid"],solid)
            self.assertEqual([m["raw_utf16le_hex"] for m in r["members"]],
                             [s.encode("utf-16le").hex() for s in NAMES])
            self.assertEqual([m["size"] for m in r["members"]],list(map(len,PAYLOADS)))
            self.assertEqual([m["crc32"] for m in r["members"]],list(map(zlib.crc32,PAYLOADS)))
            self.assertEqual([m["mtime_filetime"] for m in r["members"]],
                             [(t+11644473600)*10000000 for t in TIMES])
            self.assertFalse(r["member_payload_verified"])

    def test_encoded_header(self):
        for solid in (True,False):
            r=inspect(encoded(fixture(solid)))
            plain=inspect(fixture(solid))
            self.assertTrue(r["encoded"])
            self.assertEqual(r["members"],plain["members"])
            self.assertEqual(r["header_sha256"],plain["header_sha256"])

    def test_lzma1_encoded_header_only_and_bounds(self):
        data,header=split(fixture(True))
        filters=[{"id":lzma.FILTER_LZMA1,"dict_size":4096,"lc":3,"lp":0,"pb":2}]
        packed=lzma.compress(header,format=lzma.FORMAT_RAW,filters=filters)
        def make(props, payload=packed):
            outer=b"\x17\x06"+number(len(data))+b"\x01\x09"+number(len(payload))+b"\x00"
            outer+=b"\x07\x0b\x01\x00\x01\x23\x03\x01\x01\x05"+props
            outer+=b"\x0c"+number(len(header))+b"\x0a\x01"+struct.pack("<I",zlib.crc32(header))+b"\x00\x00"
            return envelope(data+payload,outer)
        props=b"\x5d"+struct.pack("<I",4096)
        result=inspect(make(props))
        self.assertEqual(result["encoded_header_method"],"lzma1")
        self.assertTrue(result["encoded_header_eof"])
        self.assertEqual(result["members"],inspect(fixture(True))["members"])
        for raw in (make(b"\xff"+props[1:]),make(b"\x5d"+struct.pack("<I",1<<30)),
                    make(props,packed+b"junk"),make(props,b"\xff"*len(packed))):
            with self.assertRaises(ValueError):
                inspect(raw)

    def test_explicit_aes_coder_rejection(self):
        data,header=split(fixture(True))
        altered=header.replace(b"\x21\x21\x01\x00",b"\x24\x06\xf1\x07\x01\x01\x00",1)
        with self.assertRaisesRegex(ValueError,"Encrypted 7z coder"):
            inspect(envelope(data,altered))

    def test_invalid_utf16_retained(self):
        p,h=split(fixture(True))
        h=h.replace(NAMES[2].encode("utf-16le"),b"A\0\x00\xd8B\0")
        r=inspect(envelope(p,h))
        self.assertFalse(r["members"][2]["valid_utf16"])
        self.assertEqual(r["members"][2]["raw_utf16le_hex"],"410000d84200")

    def test_empty_entries_and_attributes(self):
        names=b"\0"+b"d\0\0\0e\0\0\0"
        h=b"\x01\x05\x02\x0e\x01\xc0\x0f\x01\x40"
        h+=b"\x11"+number(len(names))+names
        attrs=b"\x01\x00"+struct.pack("<II",16,32)
        h+=b"\x15"+number(len(attrs))+attrs+b"\0\0"
        r=inspect(envelope(header=h))
        self.assertEqual([x["kind"] for x in r["members"]],["directory","empty_file"])
        self.assertEqual([x["attributes"] for x in r["members"]],[16,32])

    def test_reject_bad_encoded_crc_dictionary_and_limits(self):
        for raw in (encoded(fixture(True),bad_crc=True),encoded(fixture(True),dictionary_prop=40)):
            with self.assertRaises(ValueError):
                inspect(raw)
        with self.assertRaises(ValueError):
            inspect(encoded(fixture(True)),max_header_bytes=32)
        with self.assertRaises(ValueError):
            inspect(fixture(True),max_payload_bytes=40)

    def test_reject_truncation_external_and_duplicate_property(self):
        p,h=split(fixture(True))
        for broken in (h[:-1],h+b"\0",h.replace(b"\x11\x1f\0",b"\x11\x1f\x01"),h[:-2]+b"\x11\x01\0\0\0"):
            if broken!=h:
                with self.assertRaises(ValueError):
                    inspect(envelope(p,broken))
        names=b"\x01\x00"
        with self.assertRaises(ValueError):
            inspect(envelope(header=b"\x01\x05\x01\x11\x02"+names+b"\0\0"))

    def test_repeated_zero_alignment_properties(self):
        packed,header=split(fixture(True))
        padded=header[:-2]+b"\x19\x02\0\0\x19\x01\0"+header[-2:]
        self.assertEqual(inspect(envelope(packed,padded))["members"],
                         inspect(envelope(packed,header))["members"])
        with self.assertRaisesRegex(ValueError,"Nonzero dummy property"):
            inspect(envelope(packed,padded.replace(b"\x19\x01\0",b"\x19\x01\x01")))

    def test_reject_unsupported_codec_and_anti(self):
        p,h=split(fixture(True))
        with self.assertRaises(ValueError):
            inspect(envelope(p,h.replace(b"\x21\x21\x01\x00",b"\x21\x22\x01\x00")))
        with self.assertRaises(ValueError):
            inspect(envelope(header=b"\x01\x05\x01\x10\x01\x80\x00\x00"))

class ReportBindingTests(unittest.TestCase):
    def open(self, raw, manifest=None, **opts):
        manifest = claims([raw], multipart=False) if manifest is None else manifest
        key = json.loads(manifest)["archives"][0]["volumes"][0]["path_b64"]
        return open_virtual_7z(manifest, {key: raw},
            manifest_sha256=hashlib.sha256(manifest).hexdigest(), archive_id="a", **opts)

    def test_swapped_report_same_header_different_packed_bytes(self):
        raw = fixture(True)
        packed, header = split(raw)
        changed = envelope(bytes([packed[0]^1])+packed[1:], header)
        a, ra = self.open(raw)
        b, rb = self.open(changed)
        with a, b:
            self.assertEqual(ra["next_header"], rb["next_header"])
            self.assertNotEqual(ra["logical_sha256"], rb["logical_sha256"])
            before = a.usage()
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                read_header_identity(a, rb)
            self.assertEqual(a.usage(), before)
            self.assertEqual(read_header_identity(a, ra)["archive_sha256"], ra["logical_sha256"])

    def test_same_bytes_different_manifest_rejected(self):
        raw = fixture(True)
        obj = json.loads(claims([raw], multipart=False))
        obj["collection_id"] = "another"
        a, ra = self.open(raw)
        b, rb = self.open(raw, json.dumps(obj).encode())
        with a, b:
            self.assertEqual(ra["logical_sha256"], rb["logical_sha256"])
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                read_header_identity(a, rb)
            self.assertEqual(a.usage()["operations"], 0)

    def test_nested_report_mutations_and_cumulative_work(self):
        cursor, report = self.open(fixture(True))
        with cursor:
            clean = copy.deepcopy(report)
            report["volumes"][0]["sha256"] = "0"*64
            for bad in (report, clean | {"logical_sha256": "0"*64},
                        clean | {"archive_id": "other"}, clean | {"extra": True},
                        clean | {"next_header": {}}, None):
                with self.assertRaises(ValueError):
                    read_header_identity(cursor, bad)
                self.assertEqual(cursor.usage()["operations"], 0)
            result = read_header_identity(cursor, clean)
            first = cursor.usage()
            self.assertEqual(result["preflight_report_sha256"], cursor.report_sha256)
            self.assertEqual(result["dataset_role"], "original")
            self.assertEqual(read_header_identity(cursor, clean), result)
            self.assertEqual(cursor.usage()["read_bytes"], 2*first["read_bytes"])
            self.assertEqual(cursor.usage()["operations"], 2*first["operations"])

    def test_disk_snapshot_report_binding(self):
        raw = fixture(True)
        manifest = claims([raw], multipart=False)
        key = json.loads(manifest)["archives"][0]["volumes"][0]["path_b64"]
        opts = dict(manifest_sha256=hashlib.sha256(manifest).hexdigest(), archive_id="a")
        with tempfile.TemporaryDirectory() as root, ExitStack() as stack:
            pairs = []
            for i in range(2):
                path = os.path.join(root, str(i))
                with open(path, "wb") as stream:
                    stream.write(raw)
                fd = os.open(path, os.O_RDONLY)
                stack.callback(os.close, fd)
                cursor, report = open_disk_virtual_7z(manifest, {key: fd}, **opts)
                stack.enter_context(cursor)
                pairs.append((cursor, report))
            a, ra = pairs[0]
            _, rb = pairs[1]
            self.assertNotEqual(ra["snapshot_identity"], rb["snapshot_identity"])
            clean = copy.deepcopy(ra)
            ra["snapshot_key"]["volumes"][0]["block_sha256"][0] = "0"*64
            before = a.usage()
            for bad in (ra, rb):
                with self.assertRaisesRegex(ValueError, "identity mismatch"):
                    read_header_identity(a, bad)
                self.assertEqual(a.usage(), before)
            result = read_header_identity(a, clean)
            self.assertEqual(result["snapshot_identity"], clean["snapshot_identity"])
            self.assertEqual(a.verify_snapshot(), clean["snapshot_identity"])
