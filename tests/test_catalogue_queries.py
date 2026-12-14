"""Synthetic parity against the existing candidate resolver."""
from collections import defaultdict
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

from geocities_rebuild.catalogue import build_catalogue
from geocities_rebuild.catalogue_queries import CatalogueQueries, CandidateLimit
from geocities_rebuild.international_pilot import reference_candidates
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
