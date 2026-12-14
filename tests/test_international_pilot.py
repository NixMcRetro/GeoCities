"""Ordinary synthetic regression for the Geo22 international pilot."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from geocities_rebuild.international_pilot import build, historical_key, decode_text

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
            for i, (_, data) in enumerate(entries):
                self.assertEqual((output/"payloads"/str(i)).read_bytes(), data)
            self.assertFalse((base/"outside").exists())
            self.assertFalse((output/"payloads"/"8").exists())
            self.assertEqual(sha256(source.read_bytes()).hexdigest(), pin)
            manifest = json.loads((output/"manifest.json").read_text())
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

    def test_name_and_charset(self):
        self.assertEqual(historical_key(b"AR.example.com/A/%FF"), ("ar.example.com", b"/A/%FF"))
        self.assertIsNone(historical_key(b"ar.example.com/../bad"))
        self.assertIsNone(historical_key(b"/ar.example.com/A"))
        self.assertEqual(decode_text(b"<p>caf\xe9</p>", "ar.example.com")[0], "<p>café</p>")
        self.assertEqual(decode_text(b"<p>caf\xe9</p>", "ar.example.com")[2], "heuristic; review required")

if __name__ == "__main__":
    unittest.main()
