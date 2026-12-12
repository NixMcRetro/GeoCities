import hashlib
import json
import lzma
import struct
import unittest
import zlib

from geocities_rebuild.sevenzip_header import read_header_identity
from geocities_rebuild.sevenzip_virtual import open_virtual_7z
from test_sevenzip_preflight import claims,envelope
from test_sevenzip_decoder_trial import fixture,number,NAMES,PAYLOADS,TIMES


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

    def test_reject_unsupported_codec_and_anti(self):
        p,h=split(fixture(True))
        with self.assertRaises(ValueError):
            inspect(envelope(p,h.replace(b"\x21\x21\x01\x00",b"\x21\x22\x01\x00")))
        with self.assertRaises(ValueError):
            inspect(envelope(header=b"\x01\x05\x01\x10\x01\x80\x00\x00"))
