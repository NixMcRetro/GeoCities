import json
import sqlite3
from pathlib import Path
import tempfile
import unittest

from storage_scaling_trial import PROFILES, COUNT, REQUESTS, run_profile, rows_for
from storage_comparison_trial import compare, verify, usage


class StorageScalingTests(unittest.TestCase):
    def test_profiles_and_indexed_random_access(self):
        results={}
        with tempfile.TemporaryDirectory() as tmp:
            for profile in PROFILES:
                with self.subTest(profile=profile):
                    root=Path(tmp)/profile
                    root.mkdir()
                    results[profile]=run_profile(root,profile)
                    values=list(results[profile].values())
                    self.assertEqual(len({v["manifest_sha256"] for v in values}),1)
                    self.assertEqual(len({v["payload_bytes"] for v in values}),1)
                    for v in values:
                        self.assertEqual(v["occurrences"],COUNT)
                        self.assertEqual(v["requests"],REQUESTS)
                        self.assertEqual(v["retrieved_bytes"],2*v["payload_bytes"])
                        self.assertTrue(v["verified"] and v["all_verified"])
        print("GEOCITIES_STORAGE_SCALING "+json.dumps(results,sort_keys=True),flush=True)

    def test_sqlite_rollback_journal_observation(self):
        rows=rows_for("mixed")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"sqlite"
            compare(root,"sqlite-shards",rows)
            before=usage(root)
            journal=root/"shard-1.sqlite-journal"
            con=sqlite3.connect(root/"shard-1.sqlite")
            try:
                self.assertEqual(con.execute("PRAGMA journal_mode=DELETE").fetchone(),("delete",))
                con.execute("PRAGMA synchronous=FULL")
                con.execute("BEGIN IMMEDIATE")
                # Same-length synthetic changes to a subset of existing rows.
                for m,p in rows:
                    if m["ordinal"]%2==1 and p:
                        con.execute("UPDATE occurrences SET payload=? WHERE ordinal=?",
                            (bytes([p[0]^1])+p[1:],m["ordinal"]))
                during=usage(root)
                st=journal.stat()
                self.assertGreater(st.st_size,0)
                self.assertGreater(during["logical_file_bytes"],before["logical_file_bytes"])
                observed={"before":before,"during":during,"journal_logical":st.st_size,
                    "journal_allocated":st.st_blocks*512}
                con.rollback()
            finally:
                con.close()
            self.assertFalse(journal.exists())
            self.assertTrue(verify(root,"sqlite-shards",rows))
            observed["after"]=usage(root)
            observed["rollback_fixity"]=True
            print("GEOCITIES_SQLITE_JOURNAL "+json.dumps(observed,sort_keys=True),flush=True)
