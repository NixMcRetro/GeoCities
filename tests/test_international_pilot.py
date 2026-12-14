"""Ordinary synthetic regression for the Geo22 international pilot."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from geocities_rebuild.international_pilot import build, historical_key, decode_text, equal_files

class InternationalPilotTest(unittest.TestCase):
    def test_regional_replay_and_payload_preservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source_dir = base/"source"; source_dir.mkdir()
            source = source_dir/"fixture.tar.gz"
            entries = [
                ("ar.example.com/site/index.htm", b'<html><head><meta charset="windows-1252"><link rel="stylesheet" href="style.css"></head><body>Espa\xf1ol<img src="Logo.gif"><img src="logo.gif"><a href="page.html?x=1">Query</a><a href="http://jp.example.com/site/">Other region</a><a href="missing.htm">Missing</a></body></html>'),
                ("ar.example.com/site/style.css", b'body {background:url(Logo.gif)}'),
                ("ar.example.com/site/Logo.gif", b"GIF89a-upper"),
                ("ar.example.com/site/logo.gif", b"GIF89a-lower"),
                ("ar.example.com/site/page.html?x=1", b"<p>Query result</p>"),
                ("jp.example.com/site/index.html", '<meta charset="Shift_JIS"><p>日本語</p>'.encode("cp932")),
                ("ar.example.com/site/Logo.gif", b"GIF89a-upper"),
                ("../outside", b"kept only as inert payload"),
            ]
            with tarfile.open(source, "w:gz") as tar:
                for name, data in entries:
                    info = tarfile.TarInfo(name)
                    info.size = len(data); info.mtime = 123456789
                    tar.addfile(info, BytesIO(data))
                link = tarfile.TarInfo("ar.example.com/site/link")
                link.type = tarfile.SYMTYPE; link.linkname = "../../outside"
                tar.addfile(link)
            pin = sha256(source.read_bytes()).hexdigest()
            output = base/"output"
            summary = build(source, output, pin)
            self.assertEqual(summary["entries"], 9)
            self.assertEqual(summary["distinct_payloads"], 7)
            self.assertEqual(summary["sites"], 2)
            self.assertEqual(summary["missing_references"], 1)
            self.assertEqual(summary["conflicting_keys"], 0)
            manifest = json.loads((output/"manifest.json").read_text())
            self.assertEqual(manifest["payload_layout"], "sha256-v1")
            for i, (_, data) in enumerate(entries):
                digest = sha256(data).hexdigest()
                row = manifest["records"][i]
                self.assertEqual(row["payload"], f"payloads/sha256/{digest[:2]}/{digest}")
                self.assertEqual((output / row["payload"]).read_bytes(), data)
            self.assertEqual(manifest["records"][2]["payload"], manifest["records"][6]["payload"])
            self.assertNotIn("payload", manifest["records"][8])
            self.assertEqual(summary["stored_payload_bytes"], sum(map(len, {d for _, d in entries})))
            self.assertEqual(summary["deduplicated_payload_bytes"], len(entries[2][1]))
            self.assertEqual(len(list((output / "payloads/sha256").glob("*/*"))), 7)
            self.assertFalse((output / "payloads/.incoming").exists())
            self.assertFalse((base/"outside").exists())
            self.assertEqual(sha256(source.read_bytes()).hexdigest(), pin)
            self.assertEqual(manifest["records"][4]["name"], entries[4][0])
            self.assertEqual(manifest["records"][0]["mtime"], 123456789)
            self.assertNotIn("presentation", manifest["records"][7])
            html = (output/"site/r/0/page.html").read_text()
            self.assertIn("Español", html)
            for ref in ("../1/style.css", "../2/asset.gif", "../3/asset.gif",
                        "../4/page.html", "../5/page.html", "../../missing.html#m1"):
                self.assertIn(ref, html)
            self.assertIn("日本語", (output/"site/r/5/page.html").read_text())
            self.assertIn("../2/asset.gif", (output/"site/r/1/style.css").read_text())
            with self.assertRaises(ValueError):
                build(source, output, pin)
            with self.assertRaises(ValueError):
                build(source, base/"wrong-pin", "0"*64)
            self.assertFalse((base/"wrong-pin").exists())

    def test_combined_archives_preserve_occurrences_and_resolve_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sources = base / "sources"; sources.mkdir()
            first, second = sources / "first.tar.gz", sources / "second.tar.gz"
            entries = [
                [("ar.example.com/site/index.html", b'<img src="asset.gif"><img src="CaSe.gif"><img src="conflict.gif"><a href="page.html?x=A">Query</a><a href="other/">Directory</a><img src="missing.gif"><img src="logo.gif?x=1">'),
                 ("ar.example.com/site/conflict.gif", b"first"),
                 ("ar.example.com/site/logo.gif", b"logo")],
                [("ar.example.com/site/asset.gif", b"asset"),
                 ("ar.example.com/site/case.gif", b"case"),
                 ("ar.example.com/site/conflict.gif", b"second"),
                 ("ar.example.com/site/page.html?x=A", b"<p>query</p>"),
                 ("ar.example.com/site/other/Index.HTML", b"<p>directory</p>"),
                 ("br.example.com/site/missing.gif", b"other region"),
                 ("ar.example.com/site/logo.gif", b"logo"),
                 ("ar.example.com/site/page.html?x=a", b"<p>different query</p>")],
            ]
            for path, items in zip((first, second), entries):
                with tarfile.open(path, "w:gz") as tar:
                    for name, data in items:
                        info = tarfile.TarInfo(name); info.size = len(data)
                        tar.addfile(info, BytesIO(data))
            pins = [sha256(p.read_bytes()).hexdigest() for p in (first, second)]
            output = base / "combined"
            result = build(first, output, pins[0], additional=second, additional_expected=pins[1])
            self.assertEqual(result["archive_count"], 2)
            self.assertEqual(result["entries"], 11)
            self.assertEqual(result["distinct_payloads"], 10)
            self.assertEqual(result["conflicting_keys"], 1)
            self.assertEqual(result["missing_references"], 2)
            self.assertEqual(result["source_affine_references"], 1)
            self.assertEqual(result["resolution_counts"]["same-source-exact"], 1)
            self.assertEqual(result["resolution_counts"]["cross-archive-only"], 4)
            self.assertEqual(result["resolution_counts"]["unique-case"], 1)
            self.assertEqual(result["resolution_counts"]["unique-case-index"], 1)
            manifest = json.loads((output / "manifest.json").read_text())
            self.assertEqual([a["sha256"] for a in manifest["archives"]], pins)
            self.assertEqual(manifest["records"][3]["member_ordinal"], 0)
            self.assertEqual(manifest["records"][3]["archive_sha256"], pins[1])
            self.assertEqual(manifest["source_affine"][0]["source_id"], 0)
            self.assertEqual(manifest["source_affine"][0]["target_id"], 1)
            self.assertEqual(manifest["source_affine"][0]["method"], "same-source-exact")
            self.assertEqual((output / manifest["records"][1]["payload"]).read_bytes(), b"first")
            self.assertEqual((output / manifest["records"][5]["payload"]).read_bytes(), b"second")
            self.assertNotEqual(manifest["records"][1]["payload"], manifest["records"][5]["payload"])
            self.assertEqual(manifest["records"][2]["payload"], manifest["records"][9]["payload"])
            self.assertEqual(result["deduplicated_payload_bytes"], len(b"logo"))
            self.assertEqual(len(list((output / "payloads/sha256").glob("*/*"))), 10)
            # Presentation copies must not be hard links to preserved bytes.
            self.assertNotEqual((output / "site/r/1/asset.gif").stat().st_ino,
                                (output / manifest["records"][1]["payload"]).stat().st_ino)
            html = (output / "site/r/0/page.html").read_text()
            for ref in ("../1/asset.gif", "../3/asset.gif", "../4/asset.gif", "../6/page.html", "../7/page.html"):
                self.assertIn(ref, html)
            self.assertNotIn("../5/asset.gif", html)
            self.assertNotIn("../8/asset.gif", html)
            self.assertNotIn("../10/page.html", html)
            self.assertEqual([sha256(p.read_bytes()).hexdigest() for p in (first, second)], pins)
            with self.assertRaises(ValueError):
                build(first, base / "duplicate", additional=first)
            with self.assertRaises(ValueError):
                build(first, base / "bad-pin", additional=second, additional_expected="0"*64)
            self.assertFalse((base / "duplicate").exists())
            self.assertFalse((base / "bad-pin").exists())

    def test_source_affinity_preserves_ambiguity_and_local_identical_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sources = base / "sources"; sources.mkdir()
            first, second = sources / "first.tar.gz", sources / "second.tar.gz"
            page = b'<img src="conflict.gif"><a href="same.html">Same</a><a href="case/">Case</a>'
            entries = [
                [("ar.example.com/site/index.html", page),
                 ("ar.example.com/site/same.html", b"<p>same</p>"),
                 ("ar.example.com/site/conflict.gif", b"first A"),
                 ("ar.example.com/site/conflict.gif", b"first B"),
                 ("ar.example.com/site/case/Index.HTML", b"<p>first index</p>")],
                [("ar.example.com/site/index.html", page),
                 ("ar.example.com/site/same.html", b"<p>same</p>"),
                 ("ar.example.com/site/conflict.gif", b"second"),
                 ("ar.example.com/site/case/Index.HTML", b"<p>second index</p>")],
            ]
            for path, items in zip((first, second), entries):
                with tarfile.open(path, "w:gz") as tar:
                    for name, data in items:
                        info = tarfile.TarInfo(name); info.size = len(data)
                        tar.addfile(info, BytesIO(data))
            output = base / "out"
            result = build(first, output, additional=second)
            self.assertEqual(result["conflicting_keys"], 2)
            self.assertEqual(result["missing_references"], 1)
            self.assertEqual(result["source_affine_references"], 3)
            self.assertEqual(result["resolution_counts"]["same-source-unique-case-index"], 2)
            manifest = json.loads((output / "manifest.json").read_text())
            self.assertEqual(manifest["missing"][0]["source_id"], 0)
            self.assertEqual(manifest["missing"][0]["reason"], "conflicting-candidates")
            first_page = (output / "site/r/0/page.html").read_text()
            second_page = (output / "site/r/5/page.html").read_text()
            self.assertIn("../../not-captured", first_page)
            self.assertIn("../1/page.html", first_page)
            self.assertIn("../4/page.html", first_page)
            self.assertIn("../7/asset.gif", second_page)
            self.assertIn("../6/page.html", second_page)
            self.assertIn("../8/page.html", second_page)
            for i, data in ((2, b"first A"), (3, b"first B"), (7, b"second")):
                self.assertEqual((output / manifest["records"][i]["payload"]).read_bytes(), data)

    def test_empty_payload_and_duplicate_byte_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sources = base / "sources"; sources.mkdir()
            source = sources / "empty.tar.gz"
            with tarfile.open(source, "w:gz") as tar:
                for name in ("ar.example.com/site/empty.txt", "ar.example.com/site/other.txt"):
                    tar.addfile(tarfile.TarInfo(name), BytesIO(b""))
            output = base / "out"
            result = build(source, output)
            manifest = json.loads((output / "manifest.json").read_text())
            self.assertEqual(result["regular_files"], 2)
            self.assertEqual(result["distinct_payloads"], 1)
            self.assertEqual(result["stored_payload_bytes"], 0)
            a, b = manifest["records"]
            self.assertEqual(a["payload"], b["payload"])
            self.assertEqual((output / a["payload"]).read_bytes(), b"")
            left, right = base / "left", base / "right"
            left.write_bytes(b"a" * (1024 * 1024) + b"x")
            right.write_bytes(b"a" * (1024 * 1024) + b"y")
            self.assertFalse(equal_files(left, right))
            self.assertTrue(equal_files(left, left))

    def test_name_and_charset(self):
        self.assertEqual(historical_key(b"AR.example.com/A/%FF"), ("ar.example.com", b"/A/%FF"))
        self.assertIsNone(historical_key(b"ar.example.com/../bad"))
        self.assertIsNone(historical_key(b"/ar.example.com/A"))
        self.assertEqual(decode_text(b"<p>caf\xe9</p>", "ar.example.com")[0], "<p>café</p>")
        self.assertEqual(decode_text(b"<p>caf\xe9</p>", "ar.example.com")[2], "heuristic; review required")

if __name__ == "__main__":
    unittest.main()
