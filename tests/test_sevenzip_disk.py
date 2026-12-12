import hashlib
import json
import os
import tempfile
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from geocities_rebuild.sevenzip_disk import open_disk_virtual_7z
from test_sevenzip_preflight import claims, envelope


class DiskVirtualTests(unittest.TestCase):
    def prepare(self,stack,parts,*,multipart=True,mode=os.O_RDONLY):
        root=stack.enter_context(tempfile.TemporaryDirectory())
        manifest=claims(parts,multipart=multipart)
        volumes=json.loads(manifest)["archives"][0]["volumes"]
        fds={}
        paths=[]
        for i,(v,b) in enumerate(zip(volumes,parts)):
            path=os.path.join(root,str(i))
            with open(path,"wb") as f:
                f.write(b)
            fd=os.open(path,mode)
            stack.callback(os.close,fd)
            paths.append(path)
            fds[v["path_b64"]]=fd
        return manifest,fds,paths

    def open(self,manifest,fds,**opts):
        return open_disk_virtual_7z(manifest,fds,manifest_sha256=hashlib.sha256(manifest).hexdigest(),
                                    archive_id="a",**opts)

    def test_cross_chunk_volume_reads_and_final_recheck(self):
        raw=envelope(b"x"*150000)
        parts=[raw[:3],raw[3:70000],raw[70000:]]
        with ExitStack() as s:
            manifest,fds,_=self.prepare(s,parts)
            cursor,report=self.open(manifest,fds)
            with cursor:
                self.assertEqual(cursor.read(32),raw[:32])
                cursor.seek(65530)
                self.assertEqual(cursor.read(6000),raw[65530:71530])
                cursor.seek(-5,2)
                self.assertEqual(cursor.read(64),raw[-5:])
                key=json.dumps(report["snapshot_key"],sort_keys=True,separators=(",",":")).encode()
                self.assertEqual(report["snapshot_identity"],hashlib.sha256(key).hexdigest())
                self.assertEqual(cursor.verify_snapshot(),report["snapshot_identity"])
                self.assertGreater(cursor.usage()["physical_block_bytes"],len(raw))
                self.assertFalse(report["filesystem_snapshot_verified"])
            self.assertTrue(cursor.closed)
            for fd in fds.values():
                os.fstat(fd)

    def test_snapshot_mutation_is_terminal(self):
        raw=envelope(b"x"*70000)
        with ExitStack() as s:
            manifest,fds,paths=self.prepare(s,[raw],multipart=False)
            cursor,_=self.open(manifest,fds)
            with cursor:
                with open(paths[0],"r+b") as f:
                    f.seek(40)
                    f.write(b"y")
                with self.assertRaises(ValueError):
                    cursor.read(64)
                self.assertTrue(cursor.usage()["budget_exhausted"])
                with self.assertRaises(ValueError):
                    cursor.verify_snapshot()

    def test_block_digest_independent_of_stat(self):
        raw=envelope(b"x"*100)
        with ExitStack() as s:
            manifest,fds,_=self.prepare(s,[raw],multipart=False)
            cursor,_=self.open(manifest,fds)
            with cursor:
                pread=os.pread
                def changed(fd,n,off):
                    b=pread(fd,n,off)
                    return b[:-1]+bytes([b[-1]^1]) if b else b
                with patch("geocities_rebuild.sevenzip_disk.os.pread",side_effect=changed):
                    with self.assertRaisesRegex(ValueError,"block digest"):
                        cursor.read(1)
                with self.assertRaises(ValueError):
                    cursor.read(1)

    def test_physical_work_cap_and_final_recheck(self):
        raw=envelope(b"x"*70000)
        with ExitStack() as s:
            manifest,fds,_=self.prepare(s,[raw],multipart=False)
            cursor,_=self.open(manifest,fds,max_physical_bytes=65536)
            with cursor:
                self.assertEqual(cursor.read(1),raw[:1])
                self.assertEqual(cursor.usage()["physical_block_bytes"],65536)
                with self.assertRaises(ValueError):
                    cursor.verify_snapshot()

    def test_invalid_descriptors_and_expected_fixity(self):
        raw=envelope(b"abc")
        with ExitStack() as s:
            manifest,fds,_=self.prepare(s,[raw],multipart=False,mode=os.O_RDWR)
            with self.assertRaises(ValueError):
                self.open(manifest,fds)
            manifest,fds,paths=self.prepare(s,[raw],multipart=False)
            with open(paths[0],"r+b") as f:
                f.seek(32)
                f.write(b"Z")
            with self.assertRaises(ValueError):
                self.open(manifest,fds)
            manifest,fds,_=self.prepare(s,[raw[:4],raw[4:8],raw[8:]])
            keys=list(fds)
            fds[keys[1]]=fds[keys[0]]
            with self.assertRaises(ValueError):
                self.open(manifest,fds)

    def test_reject_non_synthetic_claim(self):
        raw=envelope()
        with ExitStack() as s:
            manifest,fds,_=self.prepare(s,[raw],multipart=False)
            obj=json.loads(manifest)
            obj["evidence"][0]["kind"]="publisher-metadata"
            with self.assertRaises(ValueError):
                self.open(json.dumps(obj).encode(),fds)
