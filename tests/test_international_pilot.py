"""Ordinary synthetic regression for the Geo22 international pilot."""
from hashlib import sha256
from io import BytesIO
import json
import shutil
import subprocess
import sys
from pathlib import Path
import tarfile
import tempfile
import unittest

from geocities_rebuild.international_pilot import (build, historical_key, decode_text, equal_files,
                                                  ArchiveDirectory, BrowseHandler, kind, verify_browse,
                                                  verify_workspace, reference_audit,
                                                  redirect_audit, parse_meta_refresh,
                                                  missing_audit)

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
            self.assertIn("ref", manifest["source_affine"][0])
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
            directory = ArchiveDirectory(manifest["records"], manifest["missing"])
            report = directory.route("/missing.html")
            self.assertEqual(report[0], 200)
            self.assertIn('id="m1"', report[1])
            self.assertIn("reference occurrences, not unique resources", report[1])
            self.assertIn("Multiple distinct payloads in source archive", report[1])
            rows, reason = directory.conflict_details(manifest["missing"][0])
            self.assertEqual({r["id"] for r in rows}, {2, 3, 7})
            self.assertIn("exact", reason)
            for i in (0, 2, 3, 7):
                self.assertIn(directory.replay_link(manifest["records"][i]), report[1])
            extras = []
            for i, target, reason in (
                    (2, "http://outside.example/missing.gif", "not-captured"),
                    (3, "mailto:user@example.com", "unsupported-url"),
                    (4, "http://[broken", "malformed-url"),
                    (5, "http://ar.example.com/site/absent.gif?<script>", "not-captured")):
                extras.append(dict(manifest["missing"][0], id=i, target=target, reason=reason))
            expanded = ArchiveDirectory(manifest["records"], manifest["missing"] + extras)
            full = expanded.route("/missing.html")[1]
            conflicts = expanded.route("/missing/conflicts")[1]
            for label in ("Not found in this reconstruction", "Unsupported URL",
                          "Malformed URL", "Host outside current reconstruction"):
                self.assertIn(label, full)
            self.assertIn("&lt;script&gt;", full)
            self.assertNotIn('href="http://outside.example', full)
            self.assertIn('id="m1"', conflicts)
            self.assertNotIn('id="m2"', conflicts)
            self.assertIn('id="m5"', full)

            # More than two pages, mixed filters, sparse IDs and direct links.
            many = [dict(extras[0], id=i, role="href" if i % 2 else "src")
                    for i in range(10, 135)]
            paged = ArchiveDirectory(manifest["records"], manifest["missing"] + many)
            first_report = paged.route("/missing.html")[1]
            second_report = paged.route("/missing.html?page=2")[1]
            last_report = paged.route("/missing.html?page=3")[1]
            self.assertEqual(first_report.count('<li id="m'), 50)
            self.assertEqual(second_report.count('<li id="m'), 50)
            self.assertEqual(last_report.count('<li id="m'), 26)
            self.assertIn('id="m59"', second_report)
            self.assertNotIn('id="m59"', first_report)
            self.assertIn('id="m134"', last_report)
            self.assertIn('/missing/134#m134', last_report)
            self.assertEqual(paged.route("/missing/134")[0], 200)
            self.assertIn('id="m134"', paged.route("/missing/134")[1])
            self.assertEqual(paged.route("/missing/9")[0], 404)
            filtered = paged.route("/missing.html?role=href")[1]
            self.assertIn("of 62 matching occurrences", filtered)
            self.assertNotIn('id="m10"', filtered)
            self.assertIn('id="m11"', filtered)
            self.assertIn("of 125 matching occurrences",
                          paged.route("/missing.html?reason=not-captured")[1])
            self.assertIn("of 125 matching occurrences",
                          paged.route("/missing.html?scope=Host+outside+current+reconstruction")[1])
            self.assertIn("of 126 matching occurrences",
                          paged.route("/missing.html?archive=" + many[0]["source_archive_sha256"])[1])
            for invalid in ("/missing.html?page=0", "/missing.html?page=9999999999",
                            "/missing.html?page=4", "/missing.html?page=1&page=2",
                            "/missing.html?unknown=x", "/missing.html?reason=x&role=y",
                            "/missing/abc"):
                self.assertEqual(paged.route(invalid)[0], 400)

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

    def test_historical_directory_and_entry_aliases(self):
        from functools import partial
        from http.server import ThreadingHTTPServer
        from threading import Thread
        from http.client import HTTPConnection
        def occurrence(i, host, path, source, digest):
            return dict(id=i, host=host, path_hex=path.hex(), archive_sha256=source*64,
                        member_ordinal=i, sha256=digest*64,
                        presentation=f"r/{i}/{kind(path)}",
                        url="http://" + host + path.decode("ascii"))
        host = "ar.example.com"
        rows = [occurrence(0, host, b"/Site/index.htm", "a", "1"),
                occurrence(1, host, b"/Site/index.htm", "b", "2"),
                occurrence(2, host, b"/Site/page.html?x=A", "a", "3"),
                occurrence(3, host, b"/Site/page.html?x=a", "a", "4"),
                occurrence(4, "br.example.com", b"/Site/index.htm", "b", "5"),
                occurrence(5, host, b"/Site/literal%3F.html", "a", "6")]
        rows.extend([occurrence(6, host, b"/Site/logo.gif", "a", "7"),
                     occurrence(7, host, b"/Site/style.css", "a", "8"),
                     occurrence(8, host, b"/Site/unknown.exe", "a", "9")])
        directory = ArchiveDirectory(rows)
        self.assertEqual(directory.replay_link(dict(rows[2], id=99, presentation="r/99/page.html")),
                         directory.replay_link(rows[2]))
        self.assertIsNone(directory.replay_row(directory.replay_link(rows[2]) + "?extra=1"))
        with self.assertRaises(ValueError):
            ArchiveDirectory([rows[0], rows[0]])
        self.assertEqual(directory.route("/history/ar.example.com/Site/page.html?x=A"),
                         (302, directory.replay_link(rows[2])))
        self.assertEqual(directory.route("/history/ar.example.com/Site/page.html%3Fx%3Da"),
                         (302, directory.replay_link(rows[3])))
        self.assertEqual(directory.route("/history/ar.example.com/Site/literal%253F.html"),
                         (302, directory.replay_link(rows[5])))
        self.assertEqual(directory.route("/history/br.example.com/Site/"),
                         (302, directory.replay_link(rows[4])))
        status, case_body = directory.route("/history/ar.example.com/site/index.htm")
        self.assertEqual(status, 200)
        self.assertIn("case-related candidates", case_body)
        self.assertIn(directory.replay_link(rows[0]), case_body)
        self.assertIn(directory.replay_link(rows[1]), case_body)
        self.assertEqual(directory.route("/history/ar.example.com/Site/page.html?x=B")[0], 404)
        self.assertEqual(directory.route("/history/ar.example.com/../outside")[0], 404)
        self.assertEqual(directory.route("https://example.com/")[0], 400)
        status, body = directory.route("/history/ar.example.com/Site/index.htm")
        self.assertEqual(status, 200)
        self.assertIn(directory.replay_link(rows[0]), body)
        self.assertIn(directory.replay_link(rows[1]), body)
        self.assertIn("aaaaaaaaaaaa", body)
        self.assertIn("bbbbbbbbbbbb", body)
        self.assertIn("ar.example.com", directory.route("/")[1])
        self.assertIn("br.example.com", directory.route("/")[1])
        self.assertIn("/browse/ar.example.com/Site", directory.route("/browse/ar.example.com")[1])
        self.assertIn("/history/ar.example.com/Site/page.html%3Fx%3DA",
                      directory.route("/browse/ar.example.com/Site")[1])
        self.assertIsNone(directory.route("/r/0/page.html"))
        with self.assertRaises(ValueError):
            ArchiveDirectory([dict(rows[0], presentation="../../manifest.json")])
        # Real HTTP GET/HEAD and redirects use the existing static handler and
        # the same security headers; no archive or raw store is exposed.
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "site"
            (site / "r/2").mkdir(parents=True)
            (site / "r/2/page.html").write_text(
                '<p>fixture</p><img src="../6/asset.gif"><link href="../7/style.css">'
                '<a href="../3/page.html#part">Next</a><a href="../../missing.html#m1">Missing</a>'
                '<a href="../1/page.html">Other source</a><a href="#local">Local</a>'
                '<a href="https://example.com/">External</a>')
            for i, filename, payload in ((6, "asset.gif", b"GIF89a"),
                                         (7, "style.css", b'body{background:url("../6/asset.gif")}'),
                                         (8, "asset.download", b"opaque")):
                (site / f"r/{i}").mkdir()
                (site / f"r/{i}/{filename}").write_bytes(payload)
            handler = partial(BrowseHandler, directory=str(site), archive_directory=directory)
            with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    try:
                        conn.request("GET", "/history/ar.example.com/Site/page.html?x=A")
                        response = conn.getresponse()
                        self.assertEqual(response.status, 302)
                        self.assertEqual(response.getheader("Location"), directory.replay_link(rows[2]))
                        self.assertIn("script-src 'none'", response.getheader("Content-Security-Policy"))
                        self.assertEqual(response.read(), b"")
                        conn.request("GET", directory.replay_link(rows[2]))
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        self.assertIn("text/html", response.getheader("Content-Type"))
                        body = response.read().decode()
                        for i in (1, 3, 6, 7):
                            self.assertIn(directory.replay_link(rows[i]), body)
                        self.assertIn(directory.replay_link(rows[3]) + "#part", body)
                        self.assertIn('/missing/1#m1', body)
                        self.assertIn('href="#local"', body)
                        self.assertIn('href="/not-captured"', body)
                        self.assertNotIn("https://example.com", body)
                        conn.request("GET", directory.replay_link(rows[6]))
                        response = conn.getresponse()
                        self.assertEqual(response.getheader("Content-Type"), "image/gif")
                        self.assertEqual(response.read(), b"GIF89a")
                        conn.request("GET", directory.replay_link(rows[7]))
                        response = conn.getresponse()
                        self.assertIn(directory.replay_link(rows[6]), response.read().decode())
                        conn.request("GET", directory.replay_link(rows[8]))
                        response = conn.getresponse()
                        self.assertEqual(response.getheader("Content-Disposition"), "attachment")
                        self.assertEqual(response.read(), b"opaque")
                        conn.request("HEAD", directory.replay_link(rows[2]))
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        self.assertEqual(response.read(), b"")
                        conn.request("GET", directory.replay_link(rows[2]) + "/bad")
                        response = conn.getresponse()
                        self.assertEqual(response.status, 404)
                        response.read()
                        conn.request("GET", "/r/2/page.html")
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        self.assertIn(b"../6/asset.gif", response.read())
                        conn.request("HEAD", "/browse/")
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        self.assertEqual(response.read(), b"")
                    finally:
                        conn.close()
                finally:
                    server.shutdown()
                    thread.join()

    def test_candidate_site_grouping(self):
        host = "www.example.com"
        paths = [b"/Area/1234/index.html", b"/Area/1234/sub/page.html",
                 b"/Area/1235/index.html", b"/Area/Sub/4321/index.html",
                 b"/area/1234/index.html", b"/Account/index.html",
                 b"/Account/sub/page.html", b"/index.html", b"/home.htm",
                 b"/Area/Sub/4321/page.html?q=A", b"/Account/123/index.html"]
        def row(i, h, p):
            return dict(id=i, host=h, path_hex=p.hex(), archive_sha256="a"*64,
                        member_ordinal=i, sha256="b"*64, presentation=f"r/{i}/{kind(p)}",
                        url="http://" + h + p.decode("ascii"))
        rows = [row(i, host, p) for i, p in enumerate(paths)]
        rows += [row(len(rows), "ar.example.com", paths[0])]
        rows += [row(len(rows), host, paths[0])]
        directory = ArchiveDirectory(rows)
        groups = directory.site_groups[host]
        self.assertEqual(set().union(*groups.values()), set(paths))
        self.assertEqual(sum(map(len, groups.values())), len(paths))
        self.assertEqual(groups["neighbourhood", b"Area/1234"], set(paths[:2]))
        self.assertEqual(groups["neighbourhood", b"Area/Sub/4321"], {paths[3], paths[9]})
        self.assertEqual(groups["host-root", b""], {paths[7], paths[8]})
        self.assertEqual(groups["directory", b"Account"], {paths[5], paths[6], paths[10]})
        self.assertIn(("neighbourhood", b"area/1234"), groups)
        self.assertEqual(len(directory.site_groups["ar.example.com"]), 1)
        link = directory.site_link(host, "neighbourhood", b"Area/1234")
        self.assertIn(link, directory.route("/browse/" + host)[1])
        status, body = directory.route(link)
        self.assertEqual(status, 200)
        self.assertIn("2 occurrences", body)
        self.assertIn(directory.history_link(host, paths[1]), body)
        self.assertNotIn(directory.history_link(host, paths[2]), body)
        self.assertEqual(directory.route(link + "/extra")[0], 404)
        self.assertEqual(directory.route("/sites/" + host + "/directory/unknown")[0], 404)
        self.assertEqual(directory.route("/sites/" + host + "/host-root/")[0], 200)
        self.assertEqual(directory.route("/browse/" + host + "/Area")[0], 200)

    def test_incremental_bzip2_reuses_objects_and_preserves_original_base(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources = root / "sources"; sources.mkdir()
            first, second, third = (sources / name for name in
                                    ("first.tar.gz", "second.tar.gz", "third.tar.bz2"))
            fixtures = (
                (first, "w:gz", [("www.example.com/site/index.html",
                                  b'<img src="missing.gif"><a href="absent.html">Missing</a>')]),
                (second, "w:gz", [("ar.example.com/site/existing.gif", b"GIF89a")]),
                (third, "w:bz2", [("./www.example.com/site/missing.gif", b"GIF89a"),
                                 ("./www.example.com/site/absent.html", b"<p>found</p>"),
                                 ("./outside.example/index.html", b"<p>external capture</p>"),
                                 ("./root-file.tar.bz2", b"opaque"),
                                 ("./www.example.com/../bad", b"unsafe path")]),
            )
            for source, mode, items in fixtures:
                with tarfile.open(source, mode) as tar:
                    for name, data in items:
                        info = tarfile.TarInfo(name); info.size = len(data)
                        tar.addfile(info, BytesIO(data))
            original = root / "original"
            build(first, original, additional=second)
            before = (original / "manifest.json").read_bytes()
            before_page = (original / "site/r/0/page.html").read_bytes()
            manifest = json.loads(before)
            original_object = original / manifest["records"][1]["payload"]
            # No old source files needed for extension.
            first.unlink(); second.unlink()
            expanded = root / "expanded"
            pin = sha256(third.read_bytes()).hexdigest()
            # Unit tests should not depend on host free disk capacity.
            with patch("geocities_rebuild.international_pilot.shutil.disk_usage",
                       return_value=type("Usage", (), {"free": 10 * 1024**3})()):
                result = build(third, expanded, pin, base=original)
            after = json.loads((expanded / "manifest.json").read_text())
            self.assertEqual(result["archive_count"], 3)
            self.assertEqual(result["entries"], 7)
            self.assertEqual(result["reused_base_objects"], 2)
            self.assertEqual(result["new_objects"], 4)
            self.assertEqual(result["missing_references"], 0)
            self.assertEqual(result["base_reference_resolution_counts"], {"exact": 2})
            self.assertEqual(after["records"][2]["name"], "./www.example.com/site/missing.gif")
            self.assertEqual(after["records"][2]["name_hex"],
                             b"./www.example.com/site/missing.gif".hex())
            self.assertEqual(after["records"][2]["payload"], manifest["records"][1]["payload"])
            self.assertTrue(original_object.samefile(expanded / after["records"][2]["payload"]))
            self.assertEqual(after["records"][4]["host"], "outside.example")
            self.assertNotIn("presentation", after["records"][5])
            self.assertNotIn("presentation", after["records"][6])
            self.assertEqual((original / "manifest.json").read_bytes(), before)
            self.assertEqual((original / "site/r/0/page.html").read_bytes(), before_page)
            self.assertIn(b"../2/asset.gif", (expanded / "site/r/0/page.html").read_bytes())
            self.assertIn(b"../3/page.html", (expanded / "site/r/0/page.html").read_bytes())
            directory = ArchiveDirectory(after["records"], after["missing"])
            self.assertEqual(directory.route("/history/www.example.com/site/absent.html")[0], 302)

    def test_case_and_mtime_evidence_are_advisory(self):
        host = "www.example.com"
        def row(i, path, digest, mtime):
            return dict(id=i, host=host, path_hex=path.hex(), archive_sha256="a"*64,
                        member_ordinal=i, sha256=digest*64, presentation=f"r/{i}/{kind(path)}",
                        url="http://" + host + path.decode("ascii"), mtime=mtime)
        rows = [row(0, b"/Site/Index.html", "1", 946684800),
                row(1, b"/Site/index.html", "2", 978307200),
                row(2, b"/Site/index.html", "3", 978307200),
                row(3, b"/Site/Logo.gif", "4", None),
                row(4, b"/Site/logo.gif", "4", 0),
                row(5, b"/Site/q.html?A", "5", 1),
                row(6, b"/Site/q.html?a", "6", 2)]
        directory = ArchiveDirectory(rows)
        audit = directory.evidence_audit()
        self.assertEqual(audit["case_collision_groups"],
                         {"different payloads": 1, "identical payloads": 1})
        self.assertEqual(audit["case_collision_occurrences"], 5)
        self.assertEqual(audit["exact_url_conflicts_by_mtime"], {"same mtime": 1})
        self.assertEqual(audit["indexed_occurrence_mtime_years_by_archive"]["a"*64],
                         {"2000": 1, "2001": 2, "1970": 3, "unavailable": 1})
        status, body = directory.route("/history/www.example.com/SITE/INDEX.HTML")
        self.assertEqual(status, 200)
        self.assertIn("2000-01-01T00:00:00Z", body)
        self.assertIn("2001-01-01T00:00:00Z", body)
        self.assertIn("not a verified capture date", body)
        for row in rows[:3]:
            self.assertIn(directory.replay_link(row), body)
        self.assertEqual(directory.route("/history/www.example.com/Site/Index.html"),
                         (302, directory.replay_link(rows[0])))
        self.assertEqual(directory.route("/history/www.example.com/site/q.html?A")[0], 404)
        status, body = directory.route("/history/www.example.com/SITE/LOGO.GIF")
        self.assertEqual(status, 200)
        self.assertIn("mtime unavailable", body)
        self.assertIn("1970-01-01T00:00:00Z", body)
        self.assertIn("Equivalent payloads", body)
        self.assertIn("Conflicting payloads", directory.route("/history/www.example.com/SITE/INDEX.HTML")[1])
        self.assertIn("1 equivalent-payload groups; 1 conflicting-payload groups", directory.route("/cases")[1])
        for mode, ids in (("equivalent", {3, 4}), ("conflicting", {0, 1, 2})):
            import re
            report = directory.route("/cases?kind=" + mode)[1]
            group = re.search(r'href="(/cases/[0-9]+)"', report).group(1)
            status, detail = directory.route(group)
            self.assertEqual(status, 200)
            self.assertEqual({int(v) for v in re.findall(r'id="o([0-9]+)"', detail)}, ids)
            self.assertIn("No automatic selection", detail)
        self.assertEqual(directory.route("/cases/3")[0], 404)
        self.assertEqual(directory.route("/cases?kind=other")[0], 400)

    def test_index_conflict_evidence_and_case_pagination(self):
        host = "www.example.com"
        def row(i, path, digest=None):
            path = path.encode("ascii")
            return dict(id=i, host=host, path_hex=path.hex(), archive_sha256="a"*64,
                        member_ordinal=i, sha256=digest or ("%064x" % (i+1)), charset="utf-8",
                        presentation=f"r/{i}/{kind(path)}", url="http://" + host + path.decode())
        records = [row(0, "/source.html"), row(1, "/Site/index.html"),
                   row(2, "/Site/Index.html"), row(3, "/site/INDEX.HTM"),
                   row(4, "/site/index.htm")]
        for i in range(55):
            records.extend([row(5+i*2, "/X%d/Logo.gif" % i, "f"*64),
                            row(6+i*2, "/X%d/logo.gif" % i, "f"*64)])
        missing = [dict(id=i, source_id=0, source_archive_sha256="a"*64,
                        source=records[0]["url"], target="http://" + host + target,
                        reason="conflicting-candidates", role="href")
                   for i, target in enumerate(("/Site/", "/SITE/", "/Site/"), 1)]
        directory = ArchiveDirectory(records, missing)
        audit = directory.index_conflict_audit()
        self.assertEqual(audit["conflict_reference_tiers"],
                         {"directory-index": 2, "unique-case-index": 1})
        self.assertEqual(audit["index_conflict_shapes"],
                         {"filename spelling only": 2, "filename spelling and directory case": 1})
        self.assertEqual(audit["reproduced_distinct_source_target_pairs"], 2)
        self.assertEqual(directory.route("/cases?kind=equivalent")[1].count('<li id="c'), 50)
        self.assertEqual(directory.route("/cases?kind=equivalent&page=2")[1].count('<li id="c'), 5)
        self.assertEqual(directory.route("/history/www.example.com/Site/index.html")[0], 302)
        self.assertEqual(directory.route("/history/www.example.com/Site/")[0], 200)

    def test_date_claims_and_exact_versions(self):
        from geocities_rebuild.international_pilot import inspect_date_claims
        data = (b'<meta name="dc.date" content="2003-04-05">'
                b'<meta http-equiv="last-modified" content="2010-01-02">'
                b'<script>Last updated: 2011-01-01</script>'
                b'<p>Last updated: 2009-02-03</p><p>Last updated: 2009-02-30</p>')
        digest = sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            relative = Path("payloads") / "sha256" / digest[:2] / digest
            obj = root / relative
            obj.parent.mkdir(parents=True)
            obj.write_bytes(data)
            obj.chmod(0o400)
            def row(i, path, mtime):
                return dict(id=i, host="www.example.com", path_hex=path.hex(),
                            archive_sha256="a"*64, member_ordinal=i, sha256=digest,
                            presentation=f"r/{i}/{kind(path)}",
                            url="http://www.example.com" + path.decode(),
                            payload=relative.as_posix(), size=len(data), mtime=mtime)
            rows = [row(0, b"/page.html?x=A", 1262304000),
                    row(1, b"/page.html?x=A", 1293840000),
                    row(2, b"/page.html?x=a", None)]
            directory = ArchiveDirectory(rows, root=root)
            evidence = inspect_date_claims(root, rows[0])
            self.assertEqual(evidence["status"], "digest-verified HTML inspected")
            self.assertEqual({c["date"] for c in evidence["claims"]},
                             {"2003-04-05", "2010-01-02", "2009-02-03"})
            self.assertIsNone(evidence["verified_capture_date"])
            self.assertIsNone(evidence["recorded_http_last_modified"])
            detail = directory.route("/dates/0")[1]
            self.assertIn("HTML http-equiv claim", detail)
            self.assertIn("Verified capture date: unknown", detail)
            version = directory.route("/versions/0")[1]
            self.assertIn('id="d0"', version)
            self.assertIn('id="d1"', version)
            self.assertNotIn('id="d2"', version)
            self.assertIn("No automatic selection", version)
            self.assertIn('id="d1"', directory.route("/dates?year=2011")[1])
            self.assertEqual(directory.route("/dates?year=2011&page=2")[0], 400)
            self.assertEqual(directory.route("/dates/99")[0], 404)
            self.assertEqual(directory.late_mtime_audit()["indexed_post_2009_occurrences"], 2)
            obj.chmod(0o600)
            self.assertEqual(inspect_date_claims(root, rows[0])["status"],
                             "object or HTML verification failed")

    def test_large_missing_report_http_acceptance(self):
        # Linux ru_maxrss can carry the parent's resident high-water into an
        # exec'd child. Keep this intentionally large fixture out of the
        # full-suite process before resource-bounded decoder tests run.
        worker = Path(__file__).with_name("pilot_scale_worker.py").resolve()
        subprocess.run([sys.executable, str(worker)], check=True, timeout=180,
                       cwd=worker.parent.parent)

    def _large_missing_report_http_acceptance(self):
        # Synthetic metadata only: comparable scale, no archive payloads or
        # real URLs. Test the same CLI helper used on an operator's manifest.
        import math
        host = "www.example.com"
        n_records = 80000
        n_missing = 600007
        archives = ["a"*64, "b"*64, "c"*64]
        records = []
        for i in range(n_records):
            path = (b"/conflict.gif" if i < 60 else
                    ("/site/page%d.html" % i).encode("ascii"))
            records.append(dict(id=i, host=host, path_hex=path.hex(),
                                archive_sha256=archives[i % 3], member_ordinal=i,
                                sha256=("%064x" % (i+1)), charset="utf-8",
                                presentation=f"r/{i}/{kind(path)}",
                                url="http://" + host + path.decode("ascii")))
        missing = []
        # A conflict has 60 candidates, including multiple distinct same-source
        # payloads. Include varied roles, sources, reasons and scopes.
        for i in range(1, n_missing + 1):
            source = records[60 + i % (n_records - 60)]
            if i % 1000 == 0:
                reason, target = "conflicting-candidates", "http://" + host + "/conflict.gif"
            elif i % 17 == 0:
                reason, target = "unsupported-url", "mailto:fixture@example.com"
            elif i % 97 == 0:
                reason, target = "malformed-url", "http://[broken"
            else:
                reason, target = "not-captured", "http://outside.example/missing-%d.gif" % i
            missing.append(dict(id=i, source_id=source["id"], source=source["url"],
                                source_archive_sha256=source["archive_sha256"],
                                target=target, role="src" if i % 2 else "href", reason=reason))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "site").mkdir()
            (root / "site/index.html").write_text("synthetic")
            (root / "summary.json").write_text("{}")
            with (root / "manifest.json").open("w") as stream:
                json.dump(dict(records=records, missing=missing), stream)
            # Verify actual candidate pagination, including invalid page.
            directory = ArchiveDirectory(records, missing)
            detail = directory.route("/missing/1000")
            self.assertEqual(detail[0], 200)
            self.assertEqual(detail[1].count("SHA-256 "), 50)
            self.assertIn("Next candidates", detail[1])
            second = directory.route("/missing/1000?page=2")
            self.assertEqual(second[0], 200)
            self.assertEqual(second[1].count("SHA-256 "), 10)
            self.assertEqual(directory.route("/missing/1000?page=3")[0], 400)
            del directory, records, missing, source
            result = verify_browse(root)
            self.assertEqual(result["result"], "PASS")
            self.assertEqual(result["records"], n_records)
            self.assertEqual(result["missing_references"], n_missing)
            self.assertEqual(result["reason_counts"]["conflicting-candidates"], 600)
            self.assertIn("all_" + str(math.ceil(n_missing / 50)), result["checks"])
            self.assertLess(max(c["bytes"] for c in result["checks"].values()), 1024**2)
            print("SYNTHETIC_BROWSE_SCALE " + json.dumps(result, sort_keys=True), flush=True)

    def test_name_and_charset(self):
        self.assertEqual(historical_key(b"AR.example.com/A/%FF"), ("ar.example.com", b"/A/%FF"))
        self.assertIsNone(historical_key(b"ar.example.com/../bad"))
        self.assertIsNone(historical_key(b"/ar.example.com/A"))
        self.assertEqual(historical_key(b"./AR.example.com/A"), ("ar.example.com", b"/A"))
        self.assertIsNone(historical_key(b"././ar.example.com/A"))
        self.assertIsNone(historical_key(b"./ar.example.com/../bad"))
        self.assertEqual(decode_text(b"<p>caf\xe9</p>", "ar.example.com")[0], "<p>café</p>")
        self.assertEqual(decode_text(b"<p>caf\xe9</p>", "ar.example.com")[2], "heuristic; review required")


    def test_workspace_integrity_verification_and_tamper_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sources = base / "sources"; sources.mkdir()
            first, second = sources / "first.tar.gz", sources / "second.tar.gz"
            entries = [
                [("ar.example.com/site/index.html", b'<img src="asset.gif"><a href="page.html">Page</a>'),
                 ("ar.example.com/site/asset.gif", b"GIF89a-asset"),
                 ("ar.example.com/site/page.html", b"<p>Page</p>")],
                [("br.example.com/site/index.html", b'<a href="missing.html">Missing</a>'),
                 ("ar.example.com/site/logo.gif", b"GIF89a-logo")],
            ]
            for path, items in zip((first, second), entries):
                with tarfile.open(path, "w:gz") as tar:
                    for name, data in items:
                        info = tarfile.TarInfo(name); info.size = len(data)
                        tar.addfile(info, BytesIO(data))
            pins = [sha256(p.read_bytes()).hexdigest() for p in (first, second)]
            output = base / "combined"
            build(first, output, pins[0], additional=second, additional_expected=pins[1])
            report = verify_workspace(output)
            self.assertEqual(report["result"], "PASS")
            self.assertEqual(report["records"], 5)
            self.assertEqual(report["distinct_payloads"], 5)
            self.assertEqual(report["payload_objects_verified"], 5)
            self.assertEqual(report["presentation_files_verified"], 5)
            self.assertEqual(report["missing_references"], 1)

            def fresh():
                target = base / ("case" + str(len(list(base.iterdir()))))
                shutil.copytree(output, target)
                return target

            self.assertEqual(verify_workspace(fresh())["result"], "PASS")

            broken = fresh()
            payloads = sorted((broken / "payloads/sha256").glob("*/*"))
            payloads[0].chmod(0o600)
            payloads[0].write_bytes(payloads[0].read_bytes() + b"tamper")
            with self.assertRaises(ValueError):
                verify_workspace(broken)

            broken = fresh()
            (broken / "payloads/sha256/zz").mkdir()
            (broken / "payloads/sha256/zz/unexpected").write_bytes(b"extra")
            with self.assertRaises(ValueError):
                verify_workspace(broken)

            broken = fresh()
            next((broken / "site/r").glob("*/page.html")).unlink()
            with self.assertRaises(ValueError):
                verify_workspace(broken)

            broken = fresh()
            manifest_path = broken / "manifest.json"
            manifest = json.loads(manifest_path.read_text())
            manifest["records"][0]["archive_sha256"] = "0" * 64
            manifest_path.write_text(json.dumps(manifest))
            with self.assertRaises(ValueError):
                verify_workspace(broken)

            broken = fresh()
            summary_path = broken / "summary.json"
            summary = json.loads(summary_path.read_text())
            summary["payload_bytes"] += 1
            summary_path.write_text(json.dumps(summary))
            with self.assertRaises(ValueError):
                verify_workspace(broken)

            broken = fresh()
            (broken / "site/r/0/extra.html").write_text("unexpected")
            with self.assertRaises(ValueError):
                verify_workspace(broken)

    def test_temporal_versions_remain_distinct_and_dependencies_are_not_mixed(self):
        """Same-path captures with changed payloads must not silently flatten or mix."""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sources = base / "sources"
            sources.mkdir()
            source = sources / "temporal.tar.gz"
            entries = [
                ("example.com/site/index.html", b'<link rel="stylesheet" href="style.css"><img src="banner.gif"><p>2004 page</p>', 1073000000),
                ("example.com/site/style.css", b"body { color: black; }", 1073000001),
                ("example.com/site/banner.gif", b"GIF89a-2004", 1073000002),
                ("example.com/site/index.html", b'<link rel="stylesheet" href="style.css"><img src="banner.gif"><p>2007 page</p>', 1173000000),
                ("example.com/site/style.css", b"body { color: blue; }", 1173000001),
                ("example.com/site/banner.gif", b"GIF89a-2007", 1173000002),
            ]
            with tarfile.open(source, "w:gz") as tar:
                for name, data, mtime in entries:
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    info.mtime = mtime
                    tar.addfile(info, BytesIO(data))
            pin = sha256(source.read_bytes()).hexdigest()
            output = base / "out"
            summary = build(source, output, pin)
            self.assertEqual(summary["entries"], 6)
            self.assertEqual(summary["distinct_payloads"], 6)
            self.assertEqual(summary["conflicting_keys"], 3)
            manifest = json.loads((output / "manifest.json").read_text())
            pages = [r for r in manifest["records"]
                     if r.get("path_hex") == b"/site/index.html".hex()]
            self.assertEqual(len(pages), 2)
            self.assertEqual({r["sha256"] for r in pages}, {sha256(entries[0][1]).hexdigest(),
                                                            sha256(entries[3][1]).hexdigest()})
            self.assertEqual({r["mtime"] for r in pages}, {1073000000, 1173000000})
            self.assertEqual(len(manifest["missing"]), 4)
            self.assertTrue(all(m["reason"] == "conflicting-candidates" for m in manifest["missing"]))
            self.assertEqual({m["role"] for m in manifest["missing"]}, {"href", "src"})
            first = (output / "site/r/0/page.html").read_text()
            second = (output / "site/r/3/page.html").read_text()
            self.assertIn("2004 page", first)
            self.assertIn("2007 page", second)
            self.assertNotIn("2007 page", first)
            self.assertNotIn("2004 page", second)
            self.assertNotIn("style.css", first)
            self.assertNotIn("style.css", second)

    def test_url_resolution_matrix_preserves_identity_forms_and_evidence(self):
        """Representative URL quirks from the test collection remain evidence-bearing."""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sources = base / "sources"; sources.mkdir()
            source = sources / "urls.tar.gz"
            page = (
                b'<base href="/base/">'
                b'<link rel="stylesheet" href="dir/style.css">'
                b'<a href="relative.html">rel</a>'
                b'<a href="/root.html">root</a>'
                b'<a href="//www.example.com/proto.html">proto</a>'
                b'<a href="http://www.example.com/http.html">http</a>'
                b'<a href="https://www.example.com/https.html">https</a>'
                b'<a href="http://example.com/site/dir/page.html">bare</a>'
                b'<a href="#fragment">local</a>'
                b'<a href="#fragment">#fragment</a>'
                b'<a href="query.html?x=1&amp;y=2">query</a>'
                b'<img src="images/space%20name.gif">'
                b'<img src="AMBIGUOUS.GIF">'
                b'<img src="uniquecase.gif">'
                b'<img src="//other.example/missing.gif">'
                b'<script src="scripts/app.js"></script>'
                b'<iframe src="frame.html"></iframe>'
                b'<style>body{background:url(cssblock.gif)}</style>'
                b'<div style="background:url(\'cssattr.gif\')"></div>'
                b'<img src="Logo.gif">'
            )
            entries = [
                ("www.example.com/site/dir/page.html", page),
                ("www.example.com/base/relative.html", b"<p>rel</p>"),
                ("www.example.com/root.html", b"<p>root</p>"),
                ("www.example.com/proto.html", b"<p>proto</p>"),
                ("www.example.com/http.html", b"<p>http</p>"),
                ("www.example.com/https.html", b"<p>https</p>"),
                ("www.example.com/base/dir/style.css",
                 b'@import "theme.css";body{background:url(../img/bg.gif)}'),
                ("www.example.com/base/dir/theme.css", b"p{color:black}"),
                ("www.example.com/base/img/bg.gif", b"GIF89a-bg"),
                ("www.example.com/base/query.html?x=1&y=2", b"<p>query</p>"),
                ("www.example.com/base/images/space name.gif", b"GIF89a-space"),
                ("www.example.com/base/Ambiguous.gif", b"GIF89a-upper"),
                ("www.example.com/base/ambiguous.gif", b"GIF89a-lower"),
                ("www.example.com/base/UniqueCase.GIF", b"GIF89a-unique"),
                ("www.example.com/base/scripts/app.js", b"var x = 1;"),
                ("www.example.com/base/frame.html", b"<html>frame</html>"),
                ("www.example.com/base/cssblock.gif", b"GIF89a-block"),
                ("www.example.com/base/cssattr.gif", b"GIF89a-attr"),
                ("www.example.com/base/logo.gif", b"GIF89a-logo"),
                ("www.example.com/assets/shared.gif", b"GIF89a-shared"),
                ("pic.example.com/assets/shared.gif", b"GIF89a-shared"),
            ]
            with tarfile.open(source, "w:gz") as tar:
                for name, data in entries:
                    info = tarfile.TarInfo(name); info.size = len(data)
                    tar.addfile(info, BytesIO(data))
            pin = sha256(source.read_bytes()).hexdigest()
            output = base / "out"
            summary = build(source, output, pin)
            manifest = json.loads((output / "manifest.json").read_text())
            # Original raw payloads retain every reference spelling exactly.
            raw = (output / manifest["records"][0]["payload"]).read_bytes()
            for fragment in (b'href="relative.html"', b'href="/root.html"',
                             b'href="//www.example.com/proto.html"',
                             b'href="https://www.example.com/https.html"',
                             b'src="images/space%20name.gif"', b'src="AMBIGUOUS.GIF"',
                             b'src="//other.example/missing.gif"', b'href="#fragment"'):
                self.assertIn(fragment, raw)
            # Relative, root, protocol-relative, http/https, base-relative, query,
            # CSS, script and frame references resolved; bare host was not aliased.
            self.assertEqual(summary["missing_references"], 3)
            missing = {m["ref"]: m for m in manifest["missing"]}
            self.assertEqual(set(missing),
                             {"AMBIGUOUS.GIF", "http://example.com/site/dir/page.html",
                              "//other.example/missing.gif"})
            self.assertEqual(missing["AMBIGUOUS.GIF"]["reason"],
                             "conflicting-candidates")
            self.assertEqual(missing["http://example.com/site/dir/page.html"]["reason"],
                             "not-captured")
            self.assertEqual(missing["//other.example/missing.gif"]["target"],
                             "http://other.example/missing.gif")
            self.assertEqual(missing["AMBIGUOUS.GIF"]["source_id"], 0)
            self.assertEqual(summary["resolution_counts"].get("unique-case"), 2)
            self.assertGreaterEqual(summary["resolution_counts"].get("directory-index", 0), 0)
            # Exact content is shared in the content-addressed store, but host/path
            # identities remain distinct and a missing host is not auto-substituted.
            rows = {r["name"]: r for r in manifest["records"] if "sha256" in r}
            self.assertEqual(rows["www.example.com/assets/shared.gif"]["payload"],
                             rows["pic.example.com/assets/shared.gif"]["payload"])
            self.assertNotEqual(rows["www.example.com/assets/shared.gif"]["host"],
                                rows["pic.example.com/assets/shared.gif"]["host"])
            # Protocol-relative missing target retains the resolved http target and
            # the raw protocol-relative spelling.
            self.assertIn(b"//other.example/missing.gif", raw)
            directory = ArchiveDirectory(manifest["records"], manifest["missing"], root=output)
            protocol_item = missing["//other.example/missing.gif"]
            status, detail = directory.route("/missing/" + str(protocol_item["id"]))
            self.assertEqual(status, 200)
            self.assertIn("Original reference:", detail)
            self.assertIn("//other.example/missing.gif", detail)
            self.assertEqual(verify_workspace(output)["result"], "PASS")

    def test_username_homestead_regional_identities_are_not_automatically_merged(self):
        """Neighbourhood, username and regional URLs remain distinct evidence."""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sources = base / "sources"; sources.mkdir()
            source = sources / "identities.tar.gz"
            shared_page = b'<img src="logo.gif"><p>Shared homestead page</p>'
            redirect_page = (b'<meta http-equiv="refresh" content="0; url=/Neighborhood/1234/">'
                             b'<a href="/alice/">Alias link</a><p>Redirect page</p>')
            entries = [
                ("www.example.com/Neighborhood/1234/index.html", shared_page),
                ("www.example.com/Neighborhood/1234/logo.gif", b"GIF89a-neighborhood"),
                ("www.example.com/alice/index.html", shared_page),
                ("www.example.com/alice/logo.gif", b"GIF89a-alice"),
                ("uk.example.com/alice/index.html", b"<p>Regional alice</p>"),
                ("www.example.com/carol/index.html", redirect_page),
            ]
            with tarfile.open(source, "w:gz") as tar:
                for name, data in entries:
                    info = tarfile.TarInfo(name); info.size = len(data)
                    tar.addfile(info, BytesIO(data))
            pin = sha256(source.read_bytes()).hexdigest()
            output = base / "out"
            summary = build(source, output, pin)
            manifest = json.loads((output / "manifest.json").read_text())
            rows = {r["name"]: r for r in manifest["records"] if "sha256" in r}
            # Identical page bytes share one content object, but URL/site identities
            # remain separate and each relative asset resolves only in its own path.
            self.assertEqual(rows["www.example.com/Neighborhood/1234/index.html"]["payload"],
                             rows["www.example.com/alice/index.html"]["payload"])
            self.assertNotEqual(rows["www.example.com/Neighborhood/1234/index.html"]["url"],
                                rows["www.example.com/alice/index.html"]["url"])
            self.assertEqual(rows["www.example.com/Neighborhood/1234/index.html"]["host"],
                             "www.example.com")
            self.assertEqual(rows["uk.example.com/alice/index.html"]["host"],
                             "uk.example.com")
            self.assertNotEqual(rows["www.example.com/Neighborhood/1234/logo.gif"]["sha256"],
                                rows["www.example.com/alice/logo.gif"]["sha256"])
            # Directory-index resolution is recorded in counts, but meta refresh is
            # preserved only in raw evidence and never executed or followed.
            self.assertEqual(summary["resolution_counts"].get("directory-index"), 1)
            self.assertEqual(summary["missing_references"], 0)
            raw_redirect = (output / rows["www.example.com/carol/index.html"]["payload"]).read_bytes()
            self.assertIn(b'http-equiv="refresh"', raw_redirect)
            self.assertIn(b"url=/Neighborhood/1234/", raw_redirect)
            rendered = (output / "site" / rows["www.example.com/carol/index.html"]["presentation"]).read_text()
            self.assertNotIn("http-equiv", rendered)
            self.assertNotIn("Neighborhood/1234", rendered)
            self.assertIn("Alias link", rendered)
            self.assertEqual(verify_workspace(output)["result"], "PASS")

    def test_reference_audit_emits_only_aggregate_census(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sources = base / "sources"; sources.mkdir()
            source = sources / "audit.tar.gz"
            page = (
                b'<base href="/base/">'
                b'<a href="rel.html">r</a><a href="/root.html">r</a>'
                b'<a href="//www.example.com/proto.html">p</a>'
                b'<a href="http://www.example.com/absent.html">h</a>'
                b'<a href="https://www.example.com/https.html">s</a>'
                b'<img src="//other.example/missing.gif">'
                b'<a href="mailto:x@example.com">m</a><a href="#frag">f</a>'
                b'<a href="missing.html">m</a><img src="/images/census.gif">'
                b'<img src="img\\file.gif">'
                b'<div style="background:url(css.gif)"></div>'
                b'<script src="app.js"></script><iframe src="frame.html"></iframe>'
                b'<meta http-equiv="refresh" content="0; url=/base/moved.html">'
            )
            entries = [
                ("www.example.com/site/page.html", page),
                ("www.example.com/base/rel.html", b"<p>rel</p>"),
                ("www.example.com/root.html", b"<p>root</p>"),
                ("www.example.com/proto.html", b"<p>proto</p>"),
                ("www.example.com/https.html", b"<p>https</p>"),
                ("www.example.com/base/css.gif", b"GIF89a-css"),
                ("www.example.com/base/app.js", b"var x = 1;"),
                ("www.example.com/base/frame.html", b"<p>frame</p>"),
                ("www.example.com/Neighborhood/1234/index.html", b"<p>same</p>"),
                ("www.example.com/alice/index.html", b"<p>same</p>"),
                ("www.example.com/assets/shared.gif", b"GIF89a-shared"),
                ("pic.example.com/assets/shared.gif", b"GIF89a-shared"),
            ]
            with tarfile.open(source, "w:gz") as tar:
                for name, data in entries:
                    info = tarfile.TarInfo(name); info.size = len(data)
                    tar.addfile(info, BytesIO(data))
            pin = sha256(source.read_bytes()).hexdigest()
            output = base / "out"
            build(source, output, pin)
            report = reference_audit(output)
            self.assertEqual(report["result"], "PASS")
            self.assertEqual(report["scope"], "aggregate-reference-and-identity-census")
            self.assertGreaterEqual(report["reference_forms"]["relative"], 1)
            self.assertGreaterEqual(report["reference_forms"]["root_relative"], 1)
            self.assertGreaterEqual(report["reference_forms"]["protocol_relative"], 2)
            self.assertGreaterEqual(report["reference_forms"]["absolute_http"], 1)
            self.assertEqual(report["reference_forms"]["absolute_https"], 1)
            self.assertEqual(report["reference_forms"]["backslash_path"], 1)
            self.assertEqual(report["reference_forms"]["fragment"], 1)
            self.assertGreaterEqual(report["reference_forms"]["other_scheme"], 1)
            self.assertEqual(report["structure"]["base_elements"], 1)
            self.assertEqual(report["structure"]["meta_refresh_targets"], 1)
            self.assertEqual(report["structure"]["style_attributes"], 1)
            self.assertEqual(report["structure"]["script_elements"], 1)
            self.assertGreaterEqual(report["missing"]["reasons"]["not-captured"], 1)
            self.assertGreaterEqual(report["missing"]["reasons"]["unsupported-url"], 1)
            self.assertGreaterEqual(report["missing"]["schemes"]["http"], 1)
            self.assertGreaterEqual(report["missing"]["shared_path_prefixes"]["images"], 1)
            self.assertEqual(report["content"]["identical_page_digests_across_sites"], 1)
            self.assertEqual(
                report["content"]["same_digest_basename_across_neighbourhood_and_username"], 1)
            self.assertGreaterEqual(report["content"]["multi_host_payload_digests"], 1)
            self.assertEqual(report["redirects"]["meta_refresh_targets"], 1)
            self.assertEqual(report["redirects"]["meta_refresh_elements"], 1)
            self.assertEqual(report["redirects"]["pages_with_meta_refresh"], 1)
            text = json.dumps(report)
            self.assertNotIn("www.example.com", text)
            self.assertNotIn("missing.gif", text)
            self.assertEqual(verify_workspace(output)["result"], "PASS")

    def test_redirect_audit_classifies_meta_refresh_without_following(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sources = base / "sources"; sources.mkdir()
            source = sources / "redirects.tar.gz"
            page = (
                b'<html><head><base href="/site/">'
                b'<meta http-equiv="Refresh" content="0; URL=neighbourhood/1234/">'
                b'<meta http-equiv="refresh" content="5;url=\'alice/moved.html\'">'
                b'<meta http-equiv="REFRESH" content="15 URL=http://other.example/missing.html">'
                b'<meta http-equiv="refresh" content="1800, URL=/site/alice/page.html?x=1">'
                b'<meta http-equiv="refresh" content=".5; url=alice/plain.html">'
                b'<meta http-equiv="refresh" content="180">'
                b'<meta http-equiv="refresh" content="0;">'
                b'<meta http-equiv="refresh" content="0;url=javascript:alert(1)">'
                b'<meta http-equiv="refresh" content="0;url=http://[broken">'
                b'<meta http-equiv="refresh" content="">'
                b'<meta http-equiv="refresh" content="0;url=#frag">'
                b'<meta http-equiv="refresh" content="0;url=Ambiguous.gif">'
                b'</head><body>refresh evidence</body></html>'
            )
            entries = [
                ("www.example.com/site/page.html", page),
                ("www.example.com/site/neighbourhood/1234/index.html", b"<p>neighbour</p>"),
                ("www.example.com/site/alice/moved.html", b"<p>moved</p>"),
                ("www.example.com/site/alice/page.html?x=1", b"<p>query</p>"),
                ("www.example.com/site/alice/plain.html", b"<p>plain</p>"),
                ("www.example.com/site/ambiguous.gif", b"one"),
                ("www.example.com/site/AMBIGUOUS.GIF", b"two"),
                ("www.example.com/site/plain.html", b"<p>no refresh</p>"),
            ]
            with tarfile.open(source, "w:gz") as tar:
                for name, data in entries:
                    info = tarfile.TarInfo(name); info.size = len(data)
                    info.mtime = 123456789
                    tar.addfile(info, BytesIO(data))
            pin = sha256(source.read_bytes()).hexdigest()
            output = base / "out"
            build(source, output, pin)
            evidence = base / "evidence.jsonl"
            report = redirect_audit(output, evidence)
            self.assertEqual(report["result"], "PASS")
            self.assertEqual(report["pages_scanned"], 6)
            self.assertEqual(report["pages_with_refresh"], 1)
            self.assertEqual(report["meta_refresh_elements"], 12)
            self.assertEqual(report["target_elements"], 9)
            self.assertEqual(report["no_target_elements"], 3)
            self.assertEqual(report["statuses"]["directory-index"], 1)
            self.assertEqual(report["statuses"]["exact"], 3)
            self.assertEqual(report["statuses"]["conflicting-candidates"], 1)
            self.assertEqual(report["statuses"]["not-captured"], 1)
            self.assertEqual(report["statuses"]["unsupported-url"], 1)
            self.assertEqual(report["statuses"]["malformed-url"], 1)
            self.assertEqual(report["statuses"]["local-fragment"], 1)
            self.assertEqual(report["target_forms"]["relative"], 4)
            self.assertEqual(report["target_forms"]["root_relative"], 1)
            self.assertEqual(report["target_forms"]["absolute_http"], 2)
            self.assertEqual(report["target_forms"]["other_scheme"], 1)
            self.assertEqual(report["target_forms"]["fragment"], 1)
            self.assertEqual(report["syntax"]["unquoted"], 5)
            self.assertEqual(report["syntax"]["quoted"], 1)
            self.assertEqual(report["syntax"]["delay-only"], 1)
            self.assertEqual(report["syntax"]["delay-only-no-separator"], 1)
            self.assertEqual(report["syntax"]["empty-content"], 1)
            self.assertEqual(report["syntax"]["nonstandard-separator-missing-unquoted"], 1)
            self.assertEqual(report["syntax"]["nonstandard-separator-,-unquoted"], 1)
            self.assertEqual(report["syntax"]["nonstandard-leading-dot-delay-unquoted"], 1)
            self.assertIn("username_or_directory->neighbourhood_three_part",
                          report["identity_transitions"])
            self.assertEqual(report["evidence_records"], 12)
            lines = evidence.read_text().splitlines()
            self.assertEqual(len(lines), 12)
            records = [json.loads(line) for line in lines]
            self.assertTrue(all(r["followed"] is False for r in records))
            self.assertTrue(all(r["decision_effect"] == "observation-only" for r in records))
            first = records[0]
            self.assertEqual(first["raw_content"], "0; URL=neighbourhood/1234/")
            self.assertEqual(first["target_ref"], "neighbourhood/1234/")
            self.assertEqual(first["status"], "directory-index")
            self.assertEqual(first["source_url"], "http://www.example.com/site/page.html")
            self.assertEqual(first["resolved_url"],
                             "http://www.example.com/site/neighbourhood/1234/")
            self.assertEqual(first["host_relation"], "same_host")
            self.assertEqual(first["source_mtime"], 123456789)
            self.assertEqual(first["evidence_time_basis"],
                             "unknown-capture-time; archive mtime is metadata only")
            self.assertIsNotNone(first["selected_sha256"])
            quoted = records[1]
            self.assertEqual(quoted["target_ref"], "alice/moved.html")
            missing = records[2]
            self.assertEqual(missing["resolved_url"], "http://other.example/missing.html")
            self.assertEqual(missing["host_relation"], "external_other")
            self.assertEqual(missing["status"], "not-captured")
            self.assertEqual(records[4]["syntax"], "nonstandard-leading-dot-delay-unquoted")
            self.assertEqual(records[5]["status"], "no-target")
            self.assertEqual(records[6]["status"], "no-target")
            self.assertEqual(records[10]["status"], "local-fragment")
            ambiguous = records[11]
            self.assertEqual(ambiguous["status"], "conflicting-candidates")
            self.assertIsNone(ambiguous["selected_id"])
            self.assertEqual(ambiguous["candidate_count"], 2)
            text = json.dumps(report)
            for private in ("www.example.com", "other.example", "alice",
                            "moved.html", "page.html", "Ambiguous.gif", "1234"):
                self.assertNotIn(private, text)
            # Presentation still strips meta refresh and raw payloads retain it.
            presentation = (output / "site/r/0/page.html").read_text()
            self.assertNotIn("http-equiv", presentation)
            raw = json.loads((output / "manifest.json").read_text())
            self.assertIn(b"http-equiv", (output / raw["records"][0]["payload"]).read_bytes())
            self.assertEqual(verify_workspace(output)["result"], "PASS")
            with self.assertRaises(FileExistsError):
                redirect_audit(output, evidence)
            with self.assertRaises(ValueError):
                redirect_audit(output, output / "inside.jsonl")
            self.assertFalse((output / "inside.jsonl").exists())
            self.assertEqual(parse_meta_refresh("0;url='a b.html'")["target"], "a b.html")
            self.assertIsNone(parse_meta_refresh("not a refresh")["target"])
            with tempfile.TemporaryDirectory() as tmp2:
                bad = Path(tmp2) / "bad.jsonl"
                from unittest.mock import patch
                with patch("geocities_rebuild.international_pilot.REDIRECT_EVIDENCE_LIMIT", 3):
                    with self.assertRaisesRegex(ValueError, "record limit"):
                        redirect_audit(output, bad)
                self.assertFalse(bad.exists())

    def test_missing_audit_profiles_unique_targets_and_shared_spread(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sources = base / "sources"; sources.mkdir()
            source = sources / "missing.tar.gz"
            entries = [
                ("www.geocities.com/site1/page.html",
                 b'<a href="missing.html">1</a><img src="/pictures/gc_icon.gif">'
                 b'<img src="http://visit.geocities.yahoo.com/counter.gif">'
                 b'<a href="mailto:a@example.com">mail</a>'),
                ("www.geocities.com/site2/page.html",
                 b'<a href="/site1/missing.html">1</a><img src="/pictures/gc_icon.gif">'
                 b'<img src="http://visit.geocities.yahoo.com/counter.gif">'
                 b'<img src="/other/missing.gif">'),
            ]
            with tarfile.open(source, "w:gz") as tar:
                for name, data in entries:
                    info = tarfile.TarInfo(name); info.size = len(data)
                    tar.addfile(info, BytesIO(data))
            pin = sha256(source.read_bytes()).hexdigest()
            output = base / "out"
            summary = build(source, output, pin)
            self.assertEqual(summary["missing_references"], 8)
            report = missing_audit(output)
            self.assertEqual(report["result"], "PASS")
            self.assertEqual(report["scope"], "aggregate-missing-reference-population")
            self.assertEqual(report["missing_references"], 8)
            self.assertEqual(report["unique_targets"], 5)
            self.assertEqual(report["repeated_targets"], 3)
            self.assertEqual(report["references_to_repeated_targets"], 6)
            self.assertEqual(report["max_references_for_one_target"], 2)
            self.assertEqual(report["targets_by_reference_count"], {"1": 2, "2-4": 3})
            self.assertEqual(report["references_by_reference_count"], {"1": 2, "2-4": 6})
            self.assertEqual(report["targets_by_source_site_count"], {"1": 2, "2-4": 3})
            self.assertEqual(report["references_by_source_site_count"], {"1": 2, "2-4": 6})
            self.assertEqual(report["max_distinct_source_sites"], 2)
            self.assertEqual(report["unique_targets_by_reason"],
                             {"not-captured": 4, "unsupported-url": 1})
            self.assertEqual(report["references_by_reason"],
                             {"not-captured": 7, "unsupported-url": 1})
            self.assertEqual(report["unique_targets_by_scheme"], {"http": 4, "mailto": 1})
            self.assertEqual(report["unique_targets_by_host_category"],
                             {"invalid": 1, "visit_geocities": 1, "www_geocities": 3})
            self.assertEqual(report["references_by_host_category"],
                             {"invalid": 1, "visit_geocities": 2, "www_geocities": 5})
            self.assertEqual(report["unique_targets_by_path_prefix"],
                             {"none": 4, "pictures": 1})
            self.assertEqual(report["references_by_path_prefix"],
                             {"none": 6, "pictures": 2})
            self.assertEqual(report["unique_targets_by_target_path_shape"],
                             {"host_root": 1, "invalid": 1, "username_or_directory": 3})
            self.assertEqual(report["unique_targets_referenced_from_multiple_archives"], 0)
            self.assertEqual(report["unique_targets_referenced_from_multiple_source_hosts"], 0)
            self.assertEqual(report["unique_targets_referenced_from_multiple_source_sites"], 3)
            self.assertEqual(report["references_to_multiple_source_site_targets"], 6)
            text = json.dumps(report)
            for private in ("www.geocities.com", "visit.geocities.yahoo.com",
                            "missing.html", "gc_icon", "counter.gif",
                            "mailto:a@example.com", "example.com"):
                self.assertNotIn(private, text)
            self.assertEqual(verify_workspace(output)["result"], "PASS")

    def test_dependency_observation_covers_resolved_and_unresolved(self):
        from geocities_rebuild.catalogue_queries import AddedReferenceKeys
        from collections import Counter
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources = root / "sources"
            sources.mkdir()
            a, b = sources / "a.tar.gz", sources / "b.tar.gz"
            html = (b'<base href="/site/"><img src="logo.gif"><img src="LOGO.gif">'
                    b'<img src="logo.gif"><img src="missing.gif"><a href="#local">local</a>'
                    b'<a href="mailto:test@example.com">mail</a>'
                    b'<a href="http://[broken">malformed</a>'
                    b'<link href="style.css"><div style="background:url(logo.gif)"></div>'
                    b'<img srcset="not-observed.gif 1x" onerror="ignored()">')
            entries = [
                [("example.com/index.html", html),
                 ("example.com/site/logo.gif", b"old"),
                 ("example.com/site/style.css", b'@import "empty.css"; p{background:url(logo.gif)}'),
                 ("example.com/site/empty.css", b""),
                 ("example.com/site/large.html", b"x" * 1200)],
                [("example.com/site/logo.gif", b"conflict"),
                 ("example.com/site/LOGO.gif", b"exact"),
                 ("example.com/site/missing.gif", b"recovered")],
            ]
            for path, items in zip((a, b), entries):
                with tarfile.open(path, "w:gz") as tar:
                    for name, data in items:
                        info = tarfile.TarInfo(name)
                        info.size = len(data)
                        tar.addfile(info, BytesIO(data))
            pins = [sha256(path.read_bytes()).hexdigest() for path in (a, b)]
            old, new = [], []
            from unittest.mock import patch
            with patch("geocities_rebuild.international_pilot.MAX_TEXT", 1000):
                build(a, root / "old", pins[0], dependency_sink=old.append)
                build(a, root / "new", pins[0], additional=b,
                      additional_expected=pins[1], dependency_sink=new.append)
                build(a, root / "plain", pins[0], additional=b, additional_expected=pins[1])
            for path in (root / "new").rglob("*"):
                if path.is_file():
                    self.assertEqual(path.read_bytes(),
                                     (root / "plain" / path.relative_to(root / "new")).read_bytes())
            def refs(events):
                return {(e["source_identity"], e["ordinal"]): e
                        for e in events if e["event"] == "reference"}
            before, after = refs(old), refs(new)
            self.assertEqual(before.keys(), after.keys())
            self.assertEqual(new[-1], dict(event="build-end", protocol=1, sources=4,
                                          references=len(after)))
            ends = {e["source_identity"]: e for e in new if e["event"] == "source-end"}
            self.assertEqual(ends[pins[0]+":3"]["references"], 0)
            self.assertEqual(ends[pins[0]+":4"]["coverage"], "skipped-text-limit")
            self.assertEqual(sum(e["references"] for e in ends.values()), len(after))
            self.assertTrue(any(e["method"] == "local-fragment" for e in after.values()))
            self.assertTrue(any(e["method"] == "unsupported-url" for e in after.values()))
            self.assertTrue(any(e["method"] == "malformed-url" for e in after.values()))
            self.assertTrue(any(e["role"] == "css-import" for e in after.values()))
            self.assertTrue(any(e["role"] == "css-url" for e in after.values()))
            self.assertFalse(any(e["ref"] == "not-observed.gif 1x" for e in after.values()))
            added = AddedReferenceKeys(("example.com", b"/site/" + name)
                                       for name in (b"logo.gif", b"LOGO.gif", b"missing.gif"))
            changes = 0
            for key, current in after.items():
                previous = before[key]
                if current != previous:
                    changes += 1
                    self.assertEqual(added.classify(previous["target"], previous["charset"]),
                                     "potential-impact")
            self.assertGreater(changes, 0)
            first = after[pins[0]+":0", 1]
            self.assertEqual(first["method"], "same-source-exact")
            self.assertEqual(first["selected_identity"], pins[0]+":1")
            self.assertEqual(after[pins[0]+":0", 2]["selected_identity"], pins[1]+":1")
            self.assertEqual(after[pins[0]+":0", 4]["selected_identity"], pins[1]+":2")
            self.assertTrue(after[pins[0]+":0", 4]["cross_archive_only"])
            manifest = json.loads((root / "new" / "manifest.json").read_text())
            counts = Counter(e["method"] for e in after.values()
                             if e["method"] != "local-fragment")
            cross = sum(e["cross_archive_only"] for e in after.values())
            if cross:
                counts["cross-archive-only"] = cross
            self.assertEqual(dict(counts), manifest["resolution_counts"])
            self.assertEqual(sum(e["selected_identity"] is None and e["method"] != "local-fragment"
                                 for e in after.values()), len(manifest["missing"]))
            self.assertEqual(sum(e["method"].startswith("same-source-") for e in after.values()),
                             len(manifest["source_affine"]))
            self.assertEqual([sha256(path.read_bytes()).hexdigest() for path in (a,b)], pins)
            failed = []
            def stop(event):
                failed.append(event)
                if event["event"] == "reference":
                    raise RuntimeError("synthetic sink failure")
            with self.assertRaisesRegex(RuntimeError, "synthetic sink failure"):
                build(a, root / "failed", pins[0], dependency_sink=stop)
            self.assertFalse(any(e["event"] == "build-end" for e in failed))
            self.assertFalse((root / "failed" / "summary.json").exists())

if __name__ == "__main__":
    unittest.main()
