"""Synthetic parity against the existing candidate resolver."""
from collections import defaultdict
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

from geocities_rebuild.catalogue import build_catalogue
from geocities_rebuild.catalogue_queries import CatalogueQueries, CandidateLimit
from geocities_rebuild.international_pilot import ArchiveDirectory, kind, reference_candidates
from test_catalogue import fixture


class CatalogueQueriesTest(unittest.TestCase):
    def test_candidate_tiers_and_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "input"
            fixture(root, 10, 11)
            manifest_path = root / "manifest.json"
            manifest = json.loads(manifest_path.read_text())
            paths = [b"/Logo.gif", b"/logo.gif", b"/Logo.gif",
                     b"/q.html?A", b"/q.html?a", b"/dir/index.htm",
                     b"/dir/index.html", b"/caf\xe9.html",
                     b"/DIR/INDEX.HTM", b"/raw\xff"]
            index, folded = defaultdict(list), defaultdict(list)
            for i, row in enumerate(manifest["records"]):
                row["path_hex"] = paths[i].hex()
                row["sha256"] = f"{i+1:064x}" if i in (1, 6) else "b"*64
                if i == 9:
                    row["mtime"] = None
                index[row["host"], paths[i]].append(row)
            for (host, path), rows in index.items():
                if b"?" not in path:
                    folded[host, path.lower()].extend(rows)
            manifest_path.write_text(json.dumps(manifest))
            out = base / "db"
            build_catalogue(root, out)
            with CatalogueQueries(out) as q:
                for url in (
                    "http://example.com/Logo.gif", "http://example.com/LOGO.gif",
                    "http://example.com/q.html?A", "http://example.com/q.html?a",
                    "http://example.com/q.html?b", "http://example.com/dir/",
                    "http://example.com/Dir/", "http://example.com/caf%C3%A9.html",
                    "http://example.com/raw%FF", "http://example.com/absent",
                    "http://example.com:1234/", "mailto:a@example.com", "http://[broken"
                ):
                    with self.subTest(url=url):
                        self.assertEqual(q.candidates(url, "latin-1"),
                                         reference_candidates(url, "latin-1", index, folded))
                self.assertEqual([r["id"] for r in q.candidates(
                    "http://example.com/LOGO.gif", "utf-8")[0]], [0, 2, 1])
                self.assertEqual(q.occurrence(3), manifest["records"][3])
                self.assertIsNone(q.occurrence(999))
                self.assertEqual(q.missing_page(limit=3), manifest["missing"][:3])
                self.assertEqual(q.missing_page("reason", "not-captured", after=3, limit=3),
                                 manifest["missing"][3:6])
                self.assertEqual(q.missing_page("role", "href", after=10), manifest["missing"][10:])
                self.assertEqual(q.year_counts(), {2000: 9, None: 1})
                self.assertEqual(q.year_page(2000, after=6), manifest["records"][7:9])
                self.assertEqual(q.year_page(None), manifest["records"][9:])
                self.assertEqual(q.case_counts(), dict(equivalent=1, conflicting=1, occurrences=5))
                with patch("geocities_rebuild.catalogue_queries.MAX_CANDIDATES", 1):
                    with self.assertRaises(CandidateLimit):
                        q.candidates("http://example.com/LOGO.gif", "utf-8")
                with self.assertRaises(ValueError):
                    q.missing_page("bad", "x")
                with self.assertRaises(ValueError):
                    q.missing_page(limit=101)

    def test_scoped_pages_versions_and_replay_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "input"
            fixture(root, 8, 11)
            path = root / "manifest.json"
            m = json.loads(path.read_text())
            m["archives"].append({"sha256": "c"*64})
            keys = [b"/site/a.html", b"/site/a.html", b"/site/a.html",
                    b"/site/a.html?X", b"/site/\xff", b"/site2/a.html",
                    b"/Site/a.html", b"/site/a.html"]
            for i, row in enumerate(m["records"]):
                row.update(path_hex=keys[i].hex(),
                           presentation=f"r/{i}/{kind(keys[i])}")
                if i in (0, 2, 4):
                    row.update(archive_sha256="c"*64,
                               member_ordinal={0: 8, 2: 1, 4: 4}[i])
                if i == 7:
                    row["host"] = "other.example.com"
            targets = ["https://example.com/missing", "https://outside.example.net/",
                       "mailto:a@example.com", "https://other.example.com/",
                       "http://[broken", "https://example.com/",
                       "https://example.com:1234/", "https://outside.example.net/",
                       "https://other.example.com/", "https://é.example/",
                       "https://\udcff.example/"]
            for item, target in zip(m["missing"], targets):
                item["target"] = target
                item["source_archive_sha256"] = m["records"][item["source_id"]]["archive_sha256"]
            path.write_text(json.dumps(m))
            summary_path = root / "summary.json"
            summary = json.loads(summary_path.read_text())
            summary["archive_count"] = 2
            summary_path.write_text(json.dumps(summary))
            out = base / "db"
            build_catalogue(root, out)
            directory = ArchiveDirectory(m["records"], m["missing"])
            with CatalogueQueries(out) as q:
                def ids(rows):
                    return [r["id"] for r in rows]
                self.assertEqual(ids(q.occurrence_page(
                    host="example.com", prefix=b"/site/")), [0,1,2,3,4])
                self.assertEqual(ids(q.occurrence_page(
                    archive="c"*64, host="example.com", prefix=b"/site/",
                    after=0, limit=2)), [2,4])
                self.assertEqual(ids(q.occurrence_page(
                    host="other.example.com")), [7])
                self.assertEqual(ids(q.version_page(0, limit=1)), [1])
                self.assertEqual(ids(q.version_page(0, after=1, limit=1)), [2])
                self.assertEqual(ids(q.version_page(0, after=2)), [0])
                self.assertEqual(q.version_page(0, after=0), [])
                self.assertEqual(ids(q.version_page(3)), [3])
                for invalid in (3, 7, 999, -1):
                    with self.assertRaises(ValueError):
                        q.version_page(0, after=invalid)
                with self.assertRaises(ValueError):
                    q.version_page(999)
                with self.assertRaises(ValueError):
                    q.occurrence_page(prefix=b"/site/")
                with self.assertRaises(ValueError):
                    q.occurrence_page(host="example.com", prefix=b"/site")
                for row in m["records"]:
                    replay = directory.replay_link(row)
                    self.assertEqual(q.replay_row(replay), directory.replay_row(replay))
                    self.assertIsNone(q.replay_row(replay + "?live=1"))
                    self.assertIsNone(q.replay_row(replay + "/wrong"))
                    self.assertIsNone(q.replay_row(replay.replace("/replay/", "/replay/0", 1)))
                replay = directory.replay_link(m["records"][4])
                self.assertIn("%FF", replay)
                self.assertIsNone(q.replay_row(replay.replace("%FF", "%ff")))
                self.assertIsNone(q.replay_row("https://example.com" + replay))
                for scope, expected in directory.missing_filters["scope"].items():
                    cursor = 0
                    actual = []
                    for _ in range(12):
                        page = q.missing_scope_page(scope, after=cursor,
                                                   limit=1, scan_limit=2)
                        self.assertLessEqual(page["scanned"], 2)
                        actual.extend(page["rows"])
                        cursor = page["next_after"]
                        if cursor is None:
                            break
                    else:
                        self.fail("Scope pagination did not terminate")
                    self.assertEqual(actual, expected)
                with self.assertRaises(ValueError):
                    q.missing_scope_page("unknown")
                with self.assertRaises(ValueError):
                    q.missing_scope_page([])
                with self.assertRaises(ValueError):
                    q.missing_scope_page("Same historical host", scan_limit=1001)
