import gzip
import hashlib
import io
import unittest
from unittest.mock import patch

from geocities_rebuild.nested_archive import inventory_nested
from geocities_rebuild.source_inventory import raw_key
from test_tar_stream import claim, member, END
from test_compressed_tar import compressed_claim, CODECS
from test_zip_stream import fixture


class NestedTests(unittest.TestCase):
    def scan(self, raw, plan, *, fmt="tar", manifest=None, **opts):
        data=claim(raw,fmt=fmt) if manifest is None else manifest
        return inventory_nested(data,io.BytesIO(raw),selections=plan,
                    manifest_sha256=hashlib.sha256(data).hexdigest(),archive_id="a",**opts)

    def test_three_levels_explicit_lineage_and_duplicate_names(self):
        leaf=member(b"Case/\xff",b"content")+END
        packed=gzip.compress(leaf,mtime=0)
        middle=fixture([("inner",packed),("inner",packed)])
        root=member(b"outer",middle)+member(b"outer",middle)+END
        r=self.scan(root,{(1,):"zip",(1,1):"tar-gz"})
        self.assertEqual([x["ordinal_path"] for x in r["nodes"]],[[],[1],[1,1]])
        node=r["nodes"][2]
        self.assertEqual([e["member_ordinal"] for e in node["lineage"]],[1,1])
        self.assertEqual(node["lineage"][0]["path_b64"],raw_key(b"outer"))
        self.assertEqual(node["lineage"][1]["member_sha256"],hashlib.sha256(packed).hexdigest())
        self.assertEqual(node["inventory"]["members"][0]["path_b64"],raw_key(b"Case/\xff"))
        self.assertEqual(node["inventory"]["fixity_basis"],"parent_member_observation")
        self.assertEqual(r["nodes"][0]["inventory"]["fixity_basis"],"root_expected_manifest")
        self.assertEqual(r["usage"]["input_bytes"],len(root)+len(middle)+len(packed))
        self.assertEqual(r["usage"]["expanded_bytes"],len(root)+2*len(packed)+len(leaf))
        self.assertEqual(r["usage"]["capture_bytes"],len(middle)+len(packed))
        self.assertEqual(r["usage"]["members"],5)

    def test_exact_cumulative_budgets_and_siblings(self):
        leaf=member(b"file",b"x")+END
        root=fixture([("same",leaf),("same",leaf)])
        plan={(0,):"tar",(1,):"tar"}
        r=self.scan(root,plan,fmt="zip")
        self.assertEqual(len(r["nodes"]),3)
        usage=r["usage"]
        self.assertEqual(usage["capture_bytes"],2*len(leaf))
        opts={"max_input_bytes":usage["input_bytes"],"max_expanded_bytes":usage["expanded_bytes"],
              "max_capture_bytes":usage["capture_bytes"],"max_members":usage["members"],
              "max_zip_metadata_bytes":usage["zip_metadata_bytes"],"max_archives":3}
        self.assertEqual(self.scan(root,plan,fmt="zip",**opts)["usage"],usage)
        for key,value in opts.items():
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.scan(root,plan,fmt="zip",**(opts|{key:value-1}))

    def test_no_implicit_recursion(self):
        raw=member(b"nested.zip",fixture([("a",b"b")]))+END
        r=self.scan(raw,{})
        self.assertEqual(len(r["nodes"]),1)
        self.assertEqual(r["usage"]["capture_bytes"],0)

    def test_invalid_plan_and_missing_or_directory_selection(self):
        raw=member(b"dir/",flag=b"5")+END
        for plan in ({(0,0):"tar"},{(True,):"tar"},{():"tar"},{(0,):"7z"},
                     {(0,):"tar"},{(1,):"zip"}):
            with self.subTest(plan=plan),self.assertRaises(ValueError):
                self.scan(raw,plan)
        with self.assertRaises(ValueError):
            self.scan(raw,{(0,):"tar"},max_depth=0)

    def test_parent_verified_before_child(self):
        child=fixture([("a",b"b")])
        raw=member(b"child",child)+END
        with patch("geocities_rebuild.nested_archive._inventory_zip") as parser:
            with self.assertRaises(ValueError):
                self.scan(raw,{(0,):"zip"},manifest=claim(raw,sha="0"*64))
            parser.assert_not_called()

    def test_child_wrong_format_and_truncation_reject_tree(self):
        for data in (b"not an archive",fixture([("a",b"x")])[:-1]):
            raw=member(b"child",data)+END
            with self.assertRaises(ValueError):
                self.scan(raw,{(0,):"zip"})

    def test_historical_role_propagates(self):
        leaf=member(b"a",b"x")+END
        raw=member(b"child",leaf)+END
        r=self.scan(raw,{(0,):"tar"},manifest=claim(raw,role="historical-comparison"))
        self.assertTrue(all(n["inventory"]["dataset_role"]=="historical-comparison" for n in r["nodes"]))
        self.assertFalse(r["provenance_verified"])

    def test_compressed_root_capture_and_explicit_derived_identity(self):
        inner=fixture([("file",b"payload")])
        expanded=member(b"raw",inner)+END
        for fmt,encode in CODECS.items():
            with self.subTest(fmt=fmt):
                root=encode(expanded)
                r=self.scan(root,{(0,):"zip"},manifest=compressed_claim(root,fmt))
                child=r["nodes"][1]["inventory"]
                self.assertNotIn("volume_path_b64",child)
                self.assertNotIn("manifest_sha256",child)
                self.assertEqual(child["derived_parser_archive_id"],"nested")
                self.assertEqual(r["nodes"][1]["lineage"][0]["path_b64"],raw_key(b"raw"))
                self.assertEqual(r["usage"]["expanded_bytes"],len(expanded)+7)
                self.assertEqual(child["members"][0]["sha256"],hashlib.sha256(b"payload").hexdigest())

    def test_root_input_limit_and_plan_preflight_no_read(self):
        class NoRead:
            def read(self,n):
                raise AssertionError("Invalid plan or budget must not read source")
        raw=member(b"a",b"x")+END
        data=claim(raw)
        for plan,opts in (({(0,1):"tar"},{}),({},{"max_input_bytes":len(raw)-1})):
            with self.assertRaises(ValueError):
                inventory_nested(data,NoRead(),selections=plan,
                    manifest_sha256=hashlib.sha256(data).hexdigest(),archive_id="a",**opts)
