import hashlib
import json
import random
import unittest

from geocities_rebuild.sevenzip_virtual import open_virtual_7z
from test_sevenzip_preflight import claims,envelope


class VirtualTests(unittest.TestCase):
    def setup_fixture(self,parts,**opts):
        data=claims(parts)
        volumes=json.loads(data)["archives"][0]["volumes"]
        mapping={v["path_b64"]:b for v,b in zip(volumes,parts)}
        return data,mapping,{"manifest_sha256":hashlib.sha256(data).hexdigest(),
                             "archive_id":"a"}|opts

    def open(self,parts,**opts):
        data,mapping,kwargs=self.setup_fixture(parts,**opts)
        return open_virtual_7z(data,mapping,**kwargs)

    def test_cross_boundary_and_random_seek(self):
        raw=envelope(random.Random(42).randbytes(200000))
        parts=[raw[:3],raw[3:32],raw[32:50000],raw[50000:]]
        cursor,report=self.open(parts)
        self.assertEqual(report["logical_sha256"],hashlib.sha256(raw).hexdigest())
        with cursor:
            self.assertEqual(cursor.read(32),raw[:32])
            self.assertEqual(cursor.seek(-4,2),len(raw)-4)
            self.assertEqual(cursor.read(64),raw[-4:])
            self.assertEqual(cursor.read(1),b"")
            rng=random.Random(7)
            for _ in range(40):
                p=rng.randrange(len(raw))
                n=rng.randrange(65537)
                cursor.seek(p)
                self.assertEqual(cursor.read(n),raw[p:p+n])
            cursor.seek(32)
            self.assertEqual(cursor.seek(-2,1),30)
            self.assertEqual(cursor.read(8),raw[30:38])
        self.assertTrue(cursor.closed)
        with self.assertRaises(ValueError):
            cursor.read(1)

    def test_mapping_replacement_cannot_change_verified_bytes(self):
        raw=envelope(b"abcdef")
        parts=[raw[:30],raw[30:]]
        data,mapping,opts=self.setup_fixture(parts)
        cursor,_=open_virtual_7z(data,mapping,**opts)
        mapping.clear()
        self.assertEqual(cursor.read(len(raw)),raw)

    def test_replay_charged_and_latched(self):
        cursor,_=self.open([envelope(b"abcdef")],max_read_bytes=8)
        cursor.read(4)
        cursor.seek(0)
        cursor.read(4)
        self.assertEqual(cursor.usage()["read_bytes"],8)
        self.assertEqual(cursor.usage()["operations"],3)
        with self.assertRaises(ValueError):
            cursor.read(1)
        self.assertTrue(cursor.usage()["budget_exhausted"])
        self.assertEqual(cursor.usage()["read_bytes"],8)
        with self.assertRaises(ValueError):
            cursor.seek(0)

    def test_operation_cap_includes_eof_and_zero_reads(self):
        raw=envelope()
        cursor,_=self.open([raw],max_operations=3,max_read_bytes=0)
        cursor.seek(0,2)
        self.assertEqual(cursor.read(1),b"")
        self.assertEqual(cursor.read(0),b"")
        self.assertEqual(cursor.usage()["operations"],3)
        with self.assertRaises(ValueError):
            cursor.read(0)

    def test_invalid_requests(self):
        raw=envelope()
        cursor,_=self.open([raw])
        for n in (-1,65537,True,1.0):
            with self.assertRaises(ValueError):
                cursor.read(n)
        for off,whence in ((-1,0),(len(raw)+1,0),(0,3),(True,0),(0,True)):
            with self.assertRaises(ValueError):
                cursor.seek(off,whence)
        self.assertEqual(cursor.tell(),0)
        self.assertEqual(cursor.usage()["operations"],0)

    def test_invalid_inputs_rejected(self):
        raw=envelope(b"abc")
        data,mapping,opts=self.setup_fixture([raw])
        k=next(iter(mapping))
        for bad in ({k:bytearray(raw)},{k:memoryview(raw)},{k:raw[:-1]},
                    {k:b"x"+raw[1:]},{},mapping|{"extra":b"x"}):
            with self.subTest(kind=type(bad.get(k))),self.assertRaises(ValueError):
                open_virtual_7z(data,bad,**opts)
        for bad_opts in ({"manifest_sha256":"0"*64},{"max_input_bytes":len(raw)-1},
                         {"max_operations":0},{"max_read_bytes":-1}):
            with self.assertRaises(ValueError):
                open_virtual_7z(data,mapping,**(opts|bad_opts))

    def test_same_bytes_at_distinct_occurrences(self):
        raw=envelope(b"abcabc")
        block=raw[32:35]
        parts=[raw[:32],block,block,raw[38:]]
        cursor,report=self.open(parts)
        self.assertEqual(cursor.read(len(raw)),raw)
        self.assertEqual(report["volumes"][1]["sha256"],report["volumes"][2]["sha256"])
        self.assertNotEqual(report["volumes"][1]["ordinal"],report["volumes"][2]["ordinal"])
