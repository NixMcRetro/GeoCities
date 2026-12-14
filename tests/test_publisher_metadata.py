import hashlib
import unittest

from geocities_rebuild.publisher_metadata import read_publisher_xml, read_torrent_v1
from geocities_rebuild.source_inventory import raw_key


def bencode(x):
    if isinstance(x, bytes):
        return str(len(x)).encode()+b":"+x
    if isinstance(x, int):
        return b"i"+str(x).encode()+b"e"
    if isinstance(x, list):
        return b"l"+b"".join(map(bencode, x))+b"e"
    return b"d"+b"".join(bencode(k)+bencode(x[k]) for k in sorted(x))+b"e"


def torrent(files):
    info = {b"name": b"fixture", b"piece length": 4, b"files": files,
            b"pieces": b"x"*20*((sum(f[b"length"] for f in files)+3)//4)}
    return bencode({b"info": info}), info


class MetadataTests(unittest.TestCase):
    def test_xml_claims_not_local_names(self):
        raw = (b'<files><file name="Case/A&amp;B.7z.001"><size>3</size>'
               b'<md5>'+b'A'*32+b'</md5></file><file name="case/A.7z.001"/>'
               b'</files>')
        r = read_publisher_xml(raw)
        self.assertEqual(r["metadata_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(r["entries"][0], {"publisher_path_b64": raw_key(b"Case/A&B.7z.001"),
                                         "size": 3, "md5": "a"*32})
        self.assertFalse(r["provenance_verified"])
        self.assertFalse(r["payload_fixity_verified"])

    def test_xml_rejects_bad_inputs(self):
        for raw in [b'<!DOCTYPE files [<!ENTITY x "y">]><files/>',
                    b'<files><file name="../bad"/></files>',
                    b'<files><file name="a"/><file name="a"/></files>',
                    b'<files><file name="a"><size>-1</size></file></files>',
                    b'<files><file name="a"><md5>x</md5></file></files>',
                    b'<files><file name="a"><size>1</size><size>2</size></file></files>',
                    b'<files><file name="a"><size><x/></size></file></files>',
                    b'<files><file name="a"></files>', b'<files/>']:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                read_publisher_xml(raw)

    def test_torrent_raw_paths_and_info_hash(self):
        raw, info = torrent([{b"path":[b"A", b"x\xff.7z.001"], b"length":3},
                             {b"path":[b"a", b"x.7z.001"], b"length":4}])
        r = read_torrent_v1(raw)
        self.assertEqual(r["entries"][0]["path_b64"], raw_key(b"A/x\xff.7z.001"))
        self.assertEqual(r["entries"][1]["stream_offset"], 3)
        self.assertEqual(r["info_sha1"], hashlib.sha1(bencode(info), usedforsecurity=False).hexdigest())
        self.assertEqual(r["total_bytes"], 7)
        self.assertEqual(len(r["pieces_hex"]), 80)
        self.assertFalse(r["payload_fixity_verified"])

    def test_torrent_invalid_path_and_conflicts(self):
        for paths in [[[b".."]], [[b"a/b"]], [[b"a"],[b"a"]],
                      [[b"a"],[b"a",b"b"]], [[b""]]]:
            raw, _ = torrent([{b"path":p,b"length":1} for p in paths])
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                read_torrent_v1(raw)

    def test_torrent_single_file(self):
        raw = bencode({b"info":{b"name":b"X.zip",b"length":3,
                                b"piece length":4,b"pieces":b"x"*20}})
        r = read_torrent_v1(raw)
        self.assertEqual(r["entries"], [{"path_b64":raw_key(b"X.zip"),"size":3,"stream_offset":0}])
        self.assertFalse(r["multi_file"])

    def test_torrent_malformed_and_unsupported(self):
        raw, info = torrent([{b"path":[b"a"],b"length":1}])
        for bad in [raw+b"x", raw[:-1], b"d4:infoi01ee", b"d1:bi1e1:ai1ee",
                    b"d1:ai1e1:ai2ee", b"l"*40+b"e"*40]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                read_torrent_v1(bad)
        for replacement in [{b"pieces":b""}, {b"meta version":2}, {b"piece length":0},
                            {b"length":1}]:
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                read_torrent_v1(bencode({b"info":dict(info, **{}) | replacement}))

    def test_byte_budget(self):
        for reader in (read_publisher_xml, read_torrent_v1):
            with self.assertRaises(ValueError):
                reader(b"x"*(16*1024*1024+1))
