"""Synthetic parity against the existing candidate resolver."""
from collections import defaultdict
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

from geocities_rebuild.catalogue import (build_catalogue, occurrence_identity,
                                        parse_occurrence_identity)
from geocities_rebuild.catalogue_queries import (CatalogueQueries, CandidateLimit,
                                                AddedReferenceKeys, reference_probes,
                                                build_dependency_store, DependencyQueries,
                                                SelectivePlan, regenerate_site)
from geocities_rebuild.international_pilot import ArchiveDirectory, kind, reference_candidates
from test_catalogue import fixture


class CatalogueQueriesTest(unittest.TestCase):
    def test_adaptive_probe_online_partition(self):
        import sqlite3
        from contextlib import closing
        from geocities_rebuild import catalogue_queries as cq
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.executescript(cq._dependency_storage_schema(3))
            db.execute("INSERT INTO sources(id,identity,payload,kind) VALUES(1,'s','p','html')")
            db.executemany("INSERT INTO refs VALUES(?,1,?,'indexed','{}')",((i,i) for i in range(1,9)))
            rows=[(0,"a",b"/rare",1),(1,"a",b"/pair",2),(0,"a",b"/many",3),
                  (1,"a",b"/pair",4),(0,"a",b"/many",5),(0,"a",b"/many",6),
                  (0,"a",b"/many",7),(0,"a",b"/rare",8)]
            for row in rows:
                cq._insert_adaptive_probe(db,*row)
                cq._verify_adaptive_partition(db)
            self.assertEqual(db.execute("SELECT * FROM probes ORDER BY mode,host,path,ref_id").fetchall(),sorted(rows))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM direct_probes").fetchone(),(4,))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM probe_keys").fetchone(),(1,))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM shared_probes").fetchone(),(4,))
            # Use the real reader methods against the isolated physical
            # layout. The full sealed reopen is tested separately.
            reader=object.__new__(DependencyQueries)
            reader.db=db
            reader.storage_version=3
            for mode,host,path in ((0,"a",b"/many"),(1,"a",b"/pair"),(0,"a",b"/rare"),(0,"a",b"/absent")):
                expected=[r[3] for r in sorted(rows) if r[:3]==(mode,host,path)]
                self.assertEqual(list(reader.probe_ids(mode,host,path)),[(i,) for i in expected])
                for i in range(1,9):
                    self.assertEqual(reader.has_probe(mode,host,path,i),i in expected)
                table,where,values=reader._probe_location(mode,host,path)
                plan=db.execute(f"EXPLAIN QUERY PLAN SELECT p.ref_id,r.raw FROM {table} p JOIN refs r ON r.id=p.ref_id "
                    f"WHERE {where} AND p.ref_id>? ORDER BY p.ref_id LIMIT ?",(*values,0,1)).fetchall()
                detail=" ".join(row[3] for row in plan).upper()
                self.assertIn("SEARCH P USING PRIMARY KEY",detail)
                self.assertNotIn("TEMP B-TREE",detail)
            self.assertEqual(reader.probe_count(),len(rows))
            db.execute("INSERT INTO direct_probes VALUES(0,'a',?,1)",(b"/many",))
            with self.assertRaisesRegex(ValueError,"partition"):
                cq._verify_adaptive_partition(db)
            db.execute("DELETE FROM direct_probes WHERE path=?",(b"/many",))
            db.execute("DELETE FROM shared_probes WHERE ref_id IN (3,5)")
            with self.assertRaisesRegex(ValueError,"partition"):
                cq._verify_adaptive_partition(db)

    def test_named_synthetic_capacity_scope(self):
        from geocities_rebuild import catalogue_queries as cq
        ordinary = dict(profile="synthetic-default", dependency_sources=10000,
                        dependency_references=100000, presentation_files=10002, publication_entries=22000)
        expanded = dict(profile="synthetic-expanded", dependency_sources=12000,
                        dependency_references=150000, presentation_files=12002, publication_entries=40000)
        dense = dict(profile="synthetic-dense", dependency_sources=14000,
                     dependency_references=225000, presentation_files=14002, publication_entries=50000)
        self.assertEqual(cq.synthetic_capacity_limits(), ordinary)
        with cq.synthetic_capacity_profile("synthetic-dense"):
            self.assertEqual(cq.synthetic_capacity_limits(), dense)
            with cq.synthetic_capacity_profile("synthetic-expanded"):
                self.assertEqual(cq.synthetic_capacity_limits(), expanded)
            self.assertEqual(cq.synthetic_capacity_limits(), dense)
        self.assertEqual(cq.synthetic_capacity_limits(), ordinary)
        with self.assertRaisesRegex(ValueError, "Unknown synthetic capacity"):
            with cq.synthetic_capacity_profile("native"):
                self.fail("Unknown profile must not enter")
        with self.assertRaisesRegex(RuntimeError, "test cleanup"):
            with cq.synthetic_capacity_profile("synthetic-expanded"):
                self.assertEqual(cq.synthetic_capacity_limits(), expanded)
                self.assertEqual(cq.MAX_DEPENDENCY_SOURCES, 10000)
                self.assertEqual(cq.MAX_DEPENDENCY_REFERENCES, 100000)
                self.assertEqual(cq.MAX_PRESENTATION_FILES, 10002)
                self.assertEqual(cq.MAX_PUBLICATION_FILES, 22000)
                with cq.synthetic_capacity_profile("synthetic-default"):
                    self.assertEqual(cq.synthetic_capacity_limits(), ordinary)
                self.assertEqual(cq.synthetic_capacity_limits(), expanded)
                raise RuntimeError("test cleanup")
        self.assertEqual(cq.synthetic_capacity_limits(), ordinary)

    def test_sqlite_page_budget_geometry_and_exact_boundary(self):
        import sqlite3
        from contextlib import closing
        from geocities_rebuild import catalogue_queries as cq

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"budget.sqlite3"
            with closing(sqlite3.connect(path)) as db:
                for invalid in (0, 4095, True, 4096.0):
                    with self.assertRaises(CandidateLimit):
                        cq._configure_database_budget(db, invalid)
                # Non-page-aligned budgets round down, not up.
                cq._configure_database_budget(db, 3*4096+4095)
                self.assertEqual(db.execute("PRAGMA max_page_count").fetchone(), (3,))
                db.execute("CREATE TABLE t(payload BLOB)")
                db.commit()
                with self.assertRaises(sqlite3.OperationalError):
                    db.execute("INSERT INTO t VALUES(zeroblob(65536))")
                db.rollback()
                self.assertEqual(db.execute("SELECT COUNT(*) FROM t").fetchone(), (0,))
                size = path.stat().st_size
                cq._check_database_budget(db, size, size)
                with self.assertRaisesRegex(ValueError,"page or byte budget"):
                    cq._check_database_budget(db, size-1, size)
                with self.assertRaisesRegex(ValueError,"page or byte budget"):
                    cq._check_database_budget(db, size+1, size+1)
            with closing(sqlite3.connect(Path(tmp)/"wrong-page.sqlite3")) as db:
                db.execute("PRAGMA page_size=8192")
                db.execute("CREATE TABLE t(x)")
                db.commit()
                size = (Path(tmp)/"wrong-page.sqlite3").stat().st_size
                with self.assertRaisesRegex(ValueError,"page or byte budget"):
                    cq._check_database_budget(db, size, size)

    def test_folded_candidate_index_selectivity_and_order(self):
        import sqlite3
        from contextlib import closing
        from types import SimpleNamespace
        from geocities_rebuild.catalogue import SCHEMA, INDEXES
        from geocities_rebuild.catalogue_queries import CandidateIndex

        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(SCHEMA + INDEXES)
            db.execute("INSERT INTO archives VALUES (?, ?, ?)", ("a", 0, "{}"))
            paths = [b"/Logo.gif", b"/logo.gif", b"/Logo.gif",
                     b"/q.html?A", b"/raw\xff"]
            paths.extend(f"/unrelated-{i}".encode() for i in range(4096))
            db.executemany(
                "INSERT INTO occurrences(id,archive,ordinal,host,path,folded,raw) "
                "VALUES (?,?,?,?,?,?,?)",
                ((i, "a", i, "example.com", p,
                  None if b"?" in p else p.lower(), json.dumps({"id": i}))
                 for i, p in enumerate(paths)))
            # Same folded key on another host must not contribute.
            db.execute("INSERT INTO occurrences(id,archive,ordinal,host,path,folded,raw) "
                       "VALUES (?,?,?,?,?,?,?)",
                       (len(paths), "a", len(paths), "other.example.com",
                        b"/Logo.gif", b"/logo.gif", '{"id":99999}'))
            adapter = SimpleNamespace(db=db)
            folded, exact = CandidateIndex(adapter, True), CandidateIndex(adapter)
            traced = []
            db.set_trace_callback(traced.append)
            try:
                self.assertEqual(folded.get(("example.com", b"/logo.gif")),
                                 [{"id": 0}, {"id": 2}, {"id": 1}])
                self.assertEqual(folded.get(("example.com", b"/raw\xff")), [{"id": 4}])
                self.assertEqual(folded.get(("example.com", b"/absent"), "missing"), "missing")
                self.assertIsNone(folded.get(("example.com", b"/q.html?a")))
            finally:
                db.set_trace_callback(None)
            # Assert the actual executed SQL uses both equality constraints,
            # not merely the presence of an index or a timing threshold.
            self.assertEqual(len(traced), 4)
            for sql in traced:
                plan = [row[3] for row in db.execute("EXPLAIN QUERY PLAN " + sql)]
                self.assertTrue(any("SEARCH occurrences USING INDEX folded_url" in step
                                    and "host=? AND folded=?" in step for step in plan), plan)
            self.assertEqual(exact.get(("example.com", b"/Logo.gif")), [{"id": 0}, {"id": 2}])
            self.assertEqual(exact.get(("example.com", b"/q.html?A")), [{"id": 3}])
            self.assertIsNone(exact.get(("example.com", b"/q.html?a")))
            with patch("geocities_rebuild.catalogue_queries.MAX_CANDIDATES", 3):
                self.assertEqual(len(folded.get(("example.com", b"/logo.gif"))), 3)
            with patch("geocities_rebuild.catalogue_queries.MAX_CANDIDATES", 2):
                with self.assertRaises(CandidateLimit):
                    folded.get(("example.com", b"/logo.gif"))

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

    def test_derived_presentation_rewrite_parity(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "input"
            fixture(root, 6, 3)
            path = root / "manifest.json"
            m = json.loads(path.read_text())
            m["archives"].append({"sha256": "c"*64})
            keys = [b"/site/index.html", b"/site/logo.gif", b"/site/logo.gif",
                    b"/site/main.css", b"/site/\xff.html?X", b"/site/page.html"]
            for i, row in enumerate(m["records"]):
                row.update(path_hex=keys[i].hex(),
                           presentation=f"r/{i}/{kind(keys[i])}")
                if i == 2:
                    row.update(archive_sha256="c"*64, member_ordinal=1,
                               sha256="d"*64)
            for item in m["missing"]:
                item["source_archive_sha256"] = m["records"][item["source_id"]]["archive_sha256"]
            path.write_text(json.dumps(m))
            summary_path = root / "summary.json"
            summary = json.loads(summary_path.read_text())
            summary["archive_count"] = 2
            summary_path.write_text(json.dumps(summary))
            out = base / "db"
            build_catalogue(root, out)
            directory = ArchiveDirectory(m["records"], m["missing"])
            html = (
                '<html><head><link href="../3/style.css">'
                '<style>p {background:url(../2/asset.gif)}</style></head>'
                '<body><a href="../4/page.html#part">raw query</a>'
                '<img src="../2/asset.gif" onerror="bad()">'
                '<img src="../1/asset.gif"><img src="../2/asset.gif">'
                '<a href="../../missing.html#m1">missing</a>'
                '<a href="../../not-captured">not captured</a>'
                '<a href="#local">local</a>'
                '<a href="https://live.example/">external</a>'
                '<a href="//live.example/">network path</a>'
                '<a href="../1/asset.gif?live=1">query</a>'
                '<a href="../1/wrong.gif">wrong kind</a>'
                '<a href="../01/asset.gif">leading zero</a>'
                '<a href="../999/asset.gif">unknown</a></body></html>'
            )
            css = ('@import "../3/style.css";'
                   'p{background:url(../2/asset.gif)}'
                   'q{background:url(https://live.example/a)}')
            with CatalogueQueries(out) as q:
                for oid, text in ((0, html), (3, css), (5, "")):
                    self.assertEqual(q.rewrite_presentation(oid, text),
                                     directory.rewrite_presentation(m["records"][oid], text))
                rewritten = q.rewrite_presentation(0, html)
                for i in (1, 2, 3, 4):
                    self.assertIn(directory.replay_link(m["records"][i]), rewritten)
                self.assertIn("%FF.html%3FX#part", rewritten)
                self.assertIn('/missing/1#m1', rewritten)
                self.assertIn('href="#local"', rewritten)
                self.assertNotIn("live.example", rewritten)
                self.assertNotIn("onerror=", rewritten)
                self.assertEqual(rewritten.count('href="/not-captured"'), 7)
                for row in m["records"]:
                    self.assertEqual(q.presentation_row("/" + row["presentation"]), row)
                for bad in ("/r/01/asset.gif", "/r/1/wrong.gif",
                            "/r/1/asset.gif?x", "/r/999/asset.gif",
                            "/r/9223372036854775808/asset.gif"):
                    self.assertIsNone(q.presentation_row(bad))
                with self.assertRaises(ValueError):
                    q.rewrite_presentation(1, html)
                with self.assertRaises(ValueError):
                    q.rewrite_presentation(99, html)
                with patch("geocities_rebuild.catalogue_queries.MAX_REWRITE_BYTES", 3):
                    with self.assertRaises(ValueError):
                        q.rewrite_presentation(0, "éé")
                with patch("geocities_rebuild.catalogue_queries.MAX_REWRITE_LOOKUPS", 1):
                    with self.assertRaises(CandidateLimit):
                        q.rewrite_presentation(0, html)
                    self.assertEqual(q.rewrite_presentation(
                        0, '<img src="../2/asset.gif"><img src="../2/asset.gif">'),
                        directory.rewrite_presentation(m["records"][0],
                        '<img src="../2/asset.gif"><img src="../2/asset.gif">'))

    def test_stable_source_member_identity_across_reorder_and_append(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base/"input"
            fixture(root, 5, 5)
            path = root/"manifest.json"
            m = json.loads(path.read_text())
            m["archives"].append({"sha256": "c"*64})
            for i, row in enumerate(m["records"]):
                raw_path = b"/same.gif" if i < 3 else b"/other.gif"
                row.update(path_hex=raw_path.hex(), presentation=f"r/{i}/asset.gif")
                if i == 1:
                    row.update(archive_sha256="c"*64, member_ordinal=0)
                if i == 4:
                    for field in ("host", "path_hex", "presentation", "sha256", "size"):
                        row.pop(field)
            for item in m["missing"]:
                item["source_archive_sha256"] = m["records"][item["source_id"]]["archive_sha256"]
            # The unindexed member cannot be a missing-reference source.
            m["missing"] = m["missing"][:4]
            summary = json.loads((root/"summary.json").read_text())
            summary.update(archive_count=2, missing_references=4)
            path.write_text(json.dumps(m))
            (root/"summary.json").write_text(json.dumps(summary))
            out = base/"first"
            build_catalogue(root, out)
            def identity(row):
                return occurrence_identity(row["archive_sha256"], row["member_ordinal"])
            tokens = [identity(r) for r in m["records"]]
            with CatalogueQueries(out) as q:
                self.assertEqual(q.source_member(tokens[4]), m["records"][4])
                self.assertIsNone(q.occurrence(4))
                self.assertEqual([identity(r) for r in q.stable_version_page(tokens[0])],
                                 [tokens[0], tokens[2], tokens[1]])
                first = q.stable_version_page(tokens[0], limit=1)
                cursor = identity(first[-1])
                replay = ArchiveDirectory.replay_link(first[0])
                for bad in (tokens[3], tokens[4], "f"*64 + ":0"):
                    with self.assertRaises(ValueError):
                        q.stable_version_page(tokens[0], after=bad)
                self.assertIsNone(q.source_member("f"*64 + ":0"))
            # Independent rebuilt synthetic snapshot: reorder all old members,
            # append another same-payload occurrence and remap local references.
            old = m["records"]
            order = [4, 2, 1, 0, 3]
            remap = {old_id: new_id for new_id, old_id in enumerate(order)}
            m["records"] = [dict(old[i], id=j) for j, i in enumerate(order)]
            for row in m["records"]:
                if row.get("host") is not None:
                    row["presentation"] = f'r/{row["id"]}/asset.gif'
            m["archives"].append({"sha256": "d"*64})
            extra = dict(old[0], id=5, archive_sha256="d"*64,
                         member_ordinal=0, presentation="r/5/asset.gif")
            m["records"].append(extra)
            for item in m["missing"]:
                item["source_id"] = remap[item["source_id"]]
            m["archives"].reverse()
            summary.update(archive_count=3, entries=6)
            root2 = base/"input2"
            root2.mkdir()
            (root2/"manifest.json").write_text(json.dumps(m))
            (root2/"summary.json").write_text(json.dumps(summary))
            out2 = base/"second"
            build_catalogue(root2, out2)
            with CatalogueQueries(out2) as q:
                for i, token in enumerate(tokens):
                    self.assertEqual(q.source_member(token)["id"], remap[i])
                self.assertEqual(q.replay_row(replay)["id"], remap[0])
                self.assertEqual([identity(r) for r in q.stable_version_page(
                    tokens[0], after=cursor)], [tokens[2], tokens[1], identity(extra)])
                self.assertEqual(len({r["sha256"] for r in q.stable_version_page(tokens[0])}), 1)
                self.assertEqual(len(q.stable_version_page(tokens[0])), 4)
            self.assertEqual(parse_occurrence_identity("a"*64 + ":9223372036854775807"),
                             ("a"*64, 2**63-1))
            for bad in (None, True, "A"*64 + ":0", "a"*64 + ":00",
                        "a"*64 + ":-1", "a"*64 + ":9223372036854775808",
                        "a"*64 + ":0\n", "a"*64 + ":1.0"):
                with self.assertRaises(ValueError):
                    parse_occurrence_identity(bad)
            with self.assertRaises(ValueError):
                occurrence_identity("a"*64, True)

    def test_conservative_reference_probes(self):
        host = "example.com"
        old = [(b"/logo.gif", "a"), (b"/same.gif", "a"),
               (b"/dir/index.htm", "a"), (b"/q.html?A", "a")]
        additions = [(b"/Logo.gif", "b"), (b"/same.gif", "a"),
                     (b"/dir/index.html", "b"), (b"/caf\xe9.html", "c"),
                     (b"/q.html?a", "b"), (b"/raw\xff", "c"),
                     (b"/conflict.gif", "a"), (b"/conflict.gif", "b")]
        def indexes(entries):
            exact, folded = defaultdict(list), defaultdict(list)
            for i, (path, digest) in enumerate(entries):
                exact[host, path].append(dict(id=i, sha256=digest,
                                             archive_sha256="a" if i < len(old) else "b"))
            for (h, path), rows in exact.items():
                if b"?" not in path:
                    folded[h, path.lower()].extend(rows)
            return exact, folded
        before, after = indexes(old), indexes(old + additions)
        added = AddedReferenceKeys((host, path) for path, _ in additions)
        cases = [
            ("/Logo.gif", "potential-impact"), ("/LOGO.gif", "potential-impact"),
            ("/same.gif", "potential-impact"), ("/dir/", "potential-impact"),
            ("/DIR/", "potential-impact"), ("/caf%C3%A9.html", "potential-impact"),
            ("/q.html?a", "potential-impact"), ("/q.html?A", "no-probe-match"),
            ("/raw%FF", "potential-impact"), ("/conflict.gif", "potential-impact"),
            ("/not-found", "no-probe-match"),
        ]
        for path, expected in cases:
            with self.subTest(path=path):
                url = "https://" + host + path
                a = reference_candidates(url, "latin-1", *before)
                b = reference_candidates(url, "latin-1", *after)
                classification = added.classify(url, "latin-1")
                self.assertEqual(classification, expected)
                if a != b:
                    self.assertEqual(classification, "potential-impact")
        # Existing exact success gains a conflicting candidate; a same-payload
        # duplicate also affects the candidate set, even if selection is unchanged.
        conflict = AddedReferenceKeys([(host, b"/logo.gif")])
        self.assertEqual(conflict.classify("https://" + host + "/logo.gif", "utf-8"),
                         "potential-impact")
        for url, encoding in (("mailto:a@example.com", "utf-8"),
                              ("http://[broken", "utf-8"),
                              ("https://example.com/", None),
                              ("https://example.com/", "not-a-codec"),
                              ("https://example.com/", "base64_codec")):
            self.assertIsNone(reference_probes(url, encoding))
            self.assertEqual(added.classify(url, encoding), "unclassified")
        with patch("geocities_rebuild.catalogue_queries.MAX_IMPACT_KEYS", 1):
            with self.assertRaises(CandidateLimit):
                AddedReferenceKeys([(host, b"/a"), (host, b"/a")])
        with patch("geocities_rebuild.catalogue_queries.MAX_IMPACT_BYTES", 1):
            with self.assertRaises(CandidateLimit):
                AddedReferenceKeys([(host, b"/a")])
        for key in (("EXAMPLE.COM", b"/a"), (host, "/a"), (host, b"a")):
            with self.assertRaises(ValueError):
                AddedReferenceKeys([key])

    def test_missing_impact_pages_keep_unknowns_and_stable_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "input"
            fixture(root, 3, 5)
            path = root / "manifest.json"
            m = json.loads(path.read_text())
            m["records"][0]["charset"] = "latin-1"
            m["records"][1]["charset"] = "utf-8"
            targets = ["/caf%C3%A9.html", "/unrelated", "/unknown",
                       "/q.html?x", "/dir/"]
            for row, target in zip(m["missing"], targets):
                row["target"] = "https://example.com" + target
            path.write_text(json.dumps(m))
            out = base / "db"
            build_catalogue(root, out)
            keys = AddedReferenceKeys([
                ("example.com", b"/caf\xe9.html"),
                ("example.com", b"/q.html?x"),
                ("example.com", b"/dir/index.htm")])
            cursor, rows = 0, []
            with CatalogueQueries(out) as q:
                while cursor is not None:
                    result = q.missing_impact_page(keys, after=cursor, limit=2)
                    self.assertEqual(result["coverage"], "missing-only")
                    self.assertFalse(result["complete_dependency_graph"])
                    self.assertLessEqual(result["scanned"], 2)
                    rows.extend(result["rows"])
                    cursor = result["next_after"]
                with self.assertRaises(ValueError):
                    q.missing_impact_page(keys, limit=101)
                with self.assertRaises(ValueError):
                    q.missing_impact_page(keys, after=-1)
            self.assertEqual([r["id"] for r in rows], list(range(1, 6)))
            self.assertEqual([r["classification"] for r in rows],
                             ["potential-impact", "no-probe-match", "unclassified",
                              "potential-impact", "potential-impact"])
            self.assertEqual([r["source_identity"] for r in rows],
                             ["a"*64 + ":" + str(i % 3) for i in range(5)])

    def test_dependency_store_indexed_impact_and_sealing(self):
        from hashlib import sha256
        from io import BytesIO
        import tarfile
        from geocities_rebuild.international_pilot import build
        from geocities_rebuild.catalogue import file_digest
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source_dir = base/"sources"
            source_dir.mkdir()
            source = source_dir/"sample.tar.gz"
            items = [
                ("example.com/site/index.html",
                 b'<img src="logo.gif"><img src="logo.gif"><img src="missing.gif">'
                 b'<img src="q.gif?A"><a href="#local">local</a>'
                 b'<a href="mailto:x@example.com">mail</a>'),
                ("example.com/site/logo.gif",b"old"),
                ("example.com/site/q.gif?A",b"query"),
                ("example.com/site/empty.css",b""),
                ("example.com/site/large.html",b"x"*1000)]
            with tarfile.open(source,"w:gz") as tar:
                for name,data in items:
                    info=tarfile.TarInfo(name)
                    info.size=len(data)
                    tar.addfile(info,BytesIO(data))
            source_pin=sha256(source.read_bytes()).hexdigest()
            events=[]
            root=base/"build"
            with patch("geocities_rebuild.international_pilot.MAX_TEXT",500):
                build(source,root,source_pin,dependency_sink=events.append)
            cat=base/"catalogue"
            build_catalogue(root,cat)
            manifest_pin=file_digest(root/"manifest.json")
            catalogue_pin=file_digest(cat/"catalogue.sqlite3")
            kwargs=dict(expected_manifest_sha256=manifest_pin,
                        expected_catalogue_sha256=catalogue_pin)
            out=base/"dependencies"
            receipt=build_dependency_store(iter(events),cat,out,**kwargs)
            self.assertEqual(receipt["sources"],3)
            self.assertEqual(receipt["references"],6)
            self.assertEqual(receipt["status_counts"],
                             {"indexed":4,"local-fragment":1,"unclassified":1})
            self.assertEqual(receipt["skipped_sources"],1)
            from geocities_rebuild import catalogue_queries as cq
            import sqlite3
            budget_failed=base/"dependency-byte-budget"
            with patch.object(cq,"MAX_DEPENDENCY_DATABASE",4096):
                with self.assertRaises(sqlite3.OperationalError):
                    build_dependency_store(iter(events),cat,budget_failed,**kwargs)
            self.assertFalse((budget_failed/"complete.json").exists())
            budget_exact=base/"dependency-byte-exact"
            with patch.object(cq,"MAX_DEPENDENCY_DATABASE",receipt["database_bytes"]):
                bounded=build_dependency_store(iter(events),cat,budget_exact,**kwargs)
                self.assertEqual(bounded["database_bytes"],receipt["database_bytes"])
                with DependencyQueries(budget_exact,expected_manifest_sha256=manifest_pin,
                                       expected_database_sha256=bounded["database_sha256"]):
                    pass
            with patch.object(cq,"MAX_DEPENDENCY_DATABASE",receipt["database_bytes"]-1):
                with self.assertRaises(ValueError):
                    DependencyQueries(budget_exact,expected_manifest_sha256=manifest_pin,
                                      expected_database_sha256=bounded["database_sha256"])
            opts=dict(expected_manifest_sha256=manifest_pin,
                      expected_database_sha256=receipt["database_sha256"])
            with DependencyQueries(out,**opts) as query:
                host="example.com"
                first=query.impact_key_page(host,b"/site/logo.gif",limit=1)
                second=query.impact_key_page(host,b"/site/logo.gif",after=first["next_after"],limit=1)
                self.assertEqual([first["rows"][0]["id"],second["rows"][0]["id"]],[1,2])
                self.assertEqual(query.impact_key_page(host,b"/site/LOGO.GIF",folded=True)["rows"],
                                 first["rows"]+second["rows"])
                self.assertEqual(query.impact_key_page(host,b"/site/missing.gif")["rows"][0]["id"],3)
                self.assertEqual(query.impact_key_page(host,b"/site/q.gif?A")["rows"][0]["id"],4)
                self.assertEqual(query.impact_key_page(host,b"/site/q.gif?a")["rows"],[])
                with self.assertRaises(ValueError):
                    query.impact_key_page(host,b"/site/q.gif?A",folded=True)
                self.assertEqual(query.unclassified_page()["rows"][0]["id"],6)
                self.assertEqual(query.skipped_source_page()["rows"],[source_pin+":4"])
                plan=query.db.execute("EXPLAIN QUERY PLAN SELECT p.ref_id,r.raw FROM probes p "
                                      "JOIN refs r ON r.id=p.ref_id WHERE p.mode=? AND p.host=? "
                                      "AND p.path=? AND p.ref_id>? ORDER BY p.ref_id LIMIT ?",
                                      (0,host,b"/site/logo.gif",0,10)).fetchall()
                self.assertTrue(any("SEARCH p USING PRIMARY KEY" in r[3] for r in plan),plan)
                self.assertFalse(any("SCAN p" in r[3] for r in plan),plan)
            variants=[events[:-1],events+[events[-1]],events[1:]]
            broken=[dict(e) for e in events]
            next(e for e in broken if e["event"]=="reference")["selected_sha256"]="f"*64
            variants.append(broken)
            for i,variant in enumerate(variants):
                failed=base/("failed"+str(i))
                with self.assertRaises(ValueError):
                    build_dependency_store(iter(variant),cat,failed,**kwargs)
                self.assertFalse((failed/"complete.json").exists())
                with self.assertRaises(ValueError):
                    DependencyQueries(failed,**opts)
            with self.assertRaises(FileExistsError):
                build_dependency_store(events,cat,out,**kwargs)
            with self.assertRaises(ValueError):
                DependencyQueries(out,**dict(opts,expected_manifest_sha256="f"*64))
            with self.assertRaises(ValueError):
                build_dependency_store(events,cat,base/"wrong",**dict(kwargs,expected_catalogue_sha256="f"*64))
            database=out/"dependencies.sqlite3"
            database.chmod(0o600)
            with database.open("r+b") as f:
                f.seek(-1,2)
                b=f.read(1)
                f.seek(-1,2)
                f.write(bytes([b[0]^1]))
            with self.assertRaises(ValueError):
                DependencyQueries(out,**opts)
            self.assertEqual(file_digest(root/"manifest.json"),manifest_pin)
            self.assertEqual(file_digest(cat/"catalogue.sqlite3"),catalogue_pin)

    def test_verified_append_selective_outcomes_match_clean_build(self):
        from hashlib import sha256
        from io import BytesIO
        import tarfile
        from geocities_rebuild.international_pilot import build
        from geocities_rebuild.catalogue import file_digest
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            src=base/"sources"
            src.mkdir()
            a,b=src/"a.tar.gz",src/"b.tar.gz"
            entries=[
                [("example.com/site/index.html",
                  b'<img src="logo.gif"><img src="MIXED.gif"><img src="missing.gif">'
                  b'<img src="same.gif"><img src="q.gif?A"><img src="logo.gif">'
                  b'<a href="dir/">dir</a><a href="mailto:x@example.com">mail</a>'
                  b'<a href="#local">local</a>'),
                 ("example.com/site/logo.gif",b"old"),
                 ("example.com/site/mixed.gif",b"old mixed"),
                 ("example.com/site/same.gif",b"identical"),
                 ("example.com/site/q.gif?A",b"query"),
                 ("example.com/site/dir/index.htm",b"<p>old</p>")],
                [("example.com/site/logo.gif",b"new conflict"),
                 ("example.com/site/MIXED.gif",b"new A"),
                 ("example.com/site/MIXED.gif",b"new B"),
                 ("example.com/site/missing.gif",b"recovered"),
                 ("example.com/site/same.gif",b"identical"),
                 ("example.com/site/q.gif?a",b"other query"),
                 ("example.com/site/dir/index.html",b"<p>new</p>"),
                 ("example.com/site/added.html",b'<img src="logo.gif">')]]
            for path,items in zip((a,b),entries):
                with tarfile.open(path,"w:gz") as tar:
                    for name,data in items:
                        info=tarfile.TarInfo(name)
                        info.size=len(data)
                        tar.addfile(info,BytesIO(data))
            pins=[sha256(p.read_bytes()).hexdigest() for p in (a,b)]
            old,new=[],[]
            build(a,base/"old",pins[0],dependency_sink=old.append)
            build(a,base/"expanded",pins[0],additional=b,
                  additional_expected=pins[1],dependency_sink=new.append)
            cat1,cat2=base/"cat1",base/"cat2"
            build_catalogue(base/"old",cat1)
            build_catalogue(base/"expanded",cat2)
            manifest1=file_digest(base/"old"/"manifest.json")
            manifest2=file_digest(base/"expanded"/"manifest.json")
            db1=file_digest(cat1/"catalogue.sqlite3")
            db2=file_digest(cat2/"catalogue.sqlite3")
            dep=base/"deps"
            receipt=build_dependency_store(old,cat1,dep,
                    expected_manifest_sha256=manifest1,expected_catalogue_sha256=db1)
            options=dict(old_manifest_sha256=manifest1,old_catalogue_sha256=db1,
                         expanded_manifest_sha256=manifest2,expanded_catalogue_sha256=db2,
                         dependency_sha256=receipt["database_sha256"])
            def refs(events):
                return {(e["source_identity"],e["ordinal"]):e for e in events
                        if e["event"]=="reference"}
            old_refs,new_refs=refs(old),refs(new)
            fields=("tier","method","selected_identity","selected_sha256","cross_archive_only")
            outcome=lambda e:{k:e[k] for k in fields}
            expected={key for key,e in old_refs.items()
                      if outcome(e)!=outcome(new_refs[key])}
            rows=[]
            with SelectivePlan(cat1,cat2,dep,**options) as plan:
                self.assertEqual(plan.inventory["retained_members"],6)
                self.assertEqual(plan.inventory["added_members"],8)
                self.assertEqual(plan.inventory["added_archives"],1)
                cursor=0
                while cursor is not None:
                    page=plan.impact_page(after=cursor,limit=2)
                    self.assertFalse(page["complete_dependency_graph"])
                    self.assertLessEqual(len(page["rows"]),2)
                    rows.extend(page["rows"])
                    cursor=page["next_after"]
                self.assertEqual(len(plan.dependencies.unclassified_page()["rows"]),1)
            self.assertEqual(len({r["id"] for r in rows}),len(rows))
            self.assertEqual([r["id"] for r in rows],sorted(r["id"] for r in rows))
            actual=set()
            for r in rows:
                key=r["source_identity"],r["ordinal"]
                self.assertEqual(r["before"],outcome(old_refs[key]))
                self.assertEqual(r["after"],outcome(new_refs[key]))
                if r["changed"]:
                    actual.add(key)
            self.assertEqual(actual,expected)
            self.assertEqual(len(expected),5)
            self.assertTrue(any(r["after"]["method"]=="conflicting-candidates" for r in rows))
            self.assertTrue(any(r["after"]["method"]=="same-source-exact" for r in rows))
            self.assertTrue(any(not r["changed"] for r in rows))  # identical payload duplicate
            self.assertNotIn(5,[r["ordinal"] for r in rows])  # query case excluded
            with patch("geocities_rebuild.catalogue_queries.MAX_PLAN_PROBES",1):
                with self.assertRaises(CandidateLimit):
                    SelectivePlan(cat1,cat2,dep,**options)
            with self.assertRaises(ValueError):
                SelectivePlan(cat1,cat1,dep,**dict(options,
                    expanded_manifest_sha256=manifest1,expanded_catalogue_sha256=db1))
            # A separately sealed but changed retained row must not qualify.
            manifest=json.loads((base/"expanded"/"manifest.json").read_text())
            manifest["records"][1]["mtime"]=123
            altered=base/"altered"
            altered.mkdir()
            (altered/"manifest.json").write_text(json.dumps(manifest))
            (altered/"summary.json").write_bytes((base/"expanded"/"summary.json").read_bytes())
            cat3=base/"cat3"
            build_catalogue(altered,cat3)
            with self.assertRaisesRegex(ValueError,"Retained occurrence"):
                SelectivePlan(cat1,cat3,dep,**dict(options,
                    expanded_manifest_sha256=file_digest(altered/"manifest.json"),
                    expanded_catalogue_sha256=file_digest(cat3/"catalogue.sqlite3")))
            self.assertEqual(file_digest(cat1/"catalogue.sqlite3"),db1)
            self.assertEqual(file_digest(cat2/"catalogue.sqlite3"),db2)


    def test_retained_projection_tracks_missing_href_renumbering(self):
        from hashlib import sha256
        from io import BytesIO
        import tarfile
        from geocities_rebuild.international_pilot import build
        from geocities_rebuild.catalogue import file_digest
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            src=base/"sources"
            src.mkdir()
            a,b=src/"a.tar.gz",src/"b.tar.gz"
            entries=[
                [("example.com/first.html",b'<a href="recover.html">recover</a>'),
                 ("example.com/later.html",b'<a href="still.html">still</a><img src="absent.gif">'),
                 ("example.com/asset-only.html",b'<img src="other.gif">'),
                 ("example.com/unchanged.html",b'<a href="#local">local</a>')],
                [("example.com/recover.html",b'<a href="new-missing.html">new</a>')]]
            for path,items in zip((a,b),entries):
                with tarfile.open(path,"w:gz") as tar:
                    for name,data in items:
                        info=tarfile.TarInfo(name)
                        info.size=len(data)
                        tar.addfile(info,BytesIO(data))
            pins=[sha256(p.read_bytes()).hexdigest() for p in (a,b)]
            old,new=[],[]
            build(a,base/"old",pins[0],dependency_sink=old.append)
            build(a,base/"expanded",pins[0],additional=b,
                  additional_expected=pins[1],dependency_sink=new.append)
            cat1,cat2=base/"cat1",base/"cat2"
            build_catalogue(base/"old",cat1)
            build_catalogue(base/"expanded",cat2)
            manifest1=file_digest(base/"old"/"manifest.json")
            manifest2=file_digest(base/"expanded"/"manifest.json")
            db1=file_digest(cat1/"catalogue.sqlite3")
            db2=file_digest(cat2/"catalogue.sqlite3")
            dep=base/"deps"
            receipt=build_dependency_store(old,cat1,dep,
                    expected_manifest_sha256=manifest1,expected_catalogue_sha256=db1)
            options=dict(old_manifest_sha256=manifest1,old_catalogue_sha256=db1,
                         expanded_manifest_sha256=manifest2,expanded_catalogue_sha256=db2,
                         dependency_sha256=receipt["database_sha256"])
            with SelectivePlan(cat1,cat2,dep,**options) as plan:
                projected=list(plan.retained_projection())
            self.assertEqual(len(projected),5)
            self.assertEqual([r["old_missing_id"] for r in projected],[1,2,3,4,None])
            self.assertEqual([r["new_missing_id"] for r in projected],[None,1,2,3,None])
            self.assertEqual([r["impacted"] for r in projected],[True,False,False,False,False])
            self.assertEqual([r["requires_render"] for r in projected],[True,True,False,False,False])
            self.assertTrue(projected[1]["missing_link_shift"])
            self.assertFalse(projected[2]["missing_link_shift"])
            clean=json.loads((base/"expanded"/"manifest.json").read_text())
            expected=[(r["id"],r["target"],r["role"],r["reason"]) for r in clean["missing"]
                      if r["source_archive_sha256"]==pins[0]]
            actual=[(r["new_missing_id"],r["target"],r["role"],r["after"]["method"])
                    for r in projected if r["new_missing_id"] is not None]
            self.assertEqual(actual,expected)
            dirty={int(r["source_identity"].split(":")[1]) for r in projected
                   if r["requires_render"]}
            self.assertEqual(dirty,{0,1})
            retained_pins={pins[0]+":"+str(i):file_digest(base/"old"/"site"/"r"/str(i)/"page.html")
                           for i in range(4)}
            generated={}
            reads=[]
            def payload(row):
                reads.append(row["id"])
                return (base/("old" if row["id"]<4 else "expanded")/row["payload"]).read_bytes()
            def retained(row):
                return (base/"old"/"site"/row["presentation"]).read_bytes()
            def emit(name,data):
                self.assertNotIn(name,generated)
                generated[name]=data
            with SelectivePlan(cat1,cat2,dep,**options) as plan:
                result=regenerate_site(plan,payload,retained,emit,retained_text_pins=retained_pins)
            self.assertEqual(reads,[0,1,4])
            self.assertEqual(result["operations"],{"regenerated_text":2,"copied_text":2,"new_text":1})
            oracle=base/"expanded"/"site"
            self.assertEqual(generated,{p.relative_to(oracle).as_posix():p.read_bytes()
                                        for p in oracle.rglob("*") if p.is_file()})
            for field in ("missing","source_affine","resolution_counts"):
                self.assertEqual(result[field],clean[field])
            with SelectivePlan(cat1,cat2,dep,**options) as plan:
                with self.assertRaisesRegex(ValueError,"payload fixity"):
                    regenerate_site(plan,lambda row:b"wrong",retained,lambda n,d:None,retained_text_pins=retained_pins)
            with SelectivePlan(cat1,cat2,dep,**options) as plan:
                with patch("geocities_rebuild.catalogue_queries.MAX_REGEN_BYTES",1):
                    with self.assertRaises(CandidateLimit):
                        regenerate_site(plan,payload,retained,lambda n,d:None,retained_text_pins=retained_pins)
            with SelectivePlan(cat1,cat2,dep,**options) as plan:
                with self.assertRaisesRegex(ValueError,"Retained presentation fixity"):
                    regenerate_site(plan,payload,lambda row:retained(row)+b"x",lambda n,d:None,
                                    retained_text_pins=retained_pins)
            with SelectivePlan(cat1,cat2,dep,**options) as plan:
                with self.assertRaisesRegex(ValueError,"inventory membership"):
                    regenerate_site(plan,payload,retained,lambda n,d:None,retained_text_pins={})
            for i in range(4):
                rel=Path("site")/"r"/str(i)/"page.html"
                self.assertEqual((base/"old"/rel).read_bytes()!=(base/"expanded"/rel).read_bytes(),
                                 i in dirty)
            self.assertEqual(file_digest(cat1/"catalogue.sqlite3"),db1)
            self.assertEqual(file_digest(cat2/"catalogue.sqlite3"),db2)


    def _extended_regeneration_fixture(self, base, entries, *, text_limit=None, expanded_events=None):
        from hashlib import sha256
        from io import BytesIO
        import tarfile
        from contextlib import nullcontext
        from geocities_rebuild.international_pilot import build
        from geocities_rebuild.catalogue import file_digest

        src = base / "sources"
        src.mkdir()
        archives = [src / "a.tar.gz", src / "b.tar.gz"]
        for archive, items in zip(archives, entries):
            with tarfile.open(archive, "w:gz") as tar:
                for name, data in items:
                    info = tarfile.TarInfo("example.com/site/" + name)
                    info.size = len(data)
                    tar.addfile(info, BytesIO(data))
        pins = [sha256(p.read_bytes()).hexdigest() for p in archives]
        events = []
        with (patch("geocities_rebuild.international_pilot.MAX_TEXT", text_limit)
              if text_limit is not None else nullcontext()):
            build(archives[0], base / "old", pins[0], dependency_sink=events.append)
            build(archives[0], base / "expanded", pins[0], additional=archives[1],
                  additional_expected=pins[1], dependency_sink=(
                      expanded_events.append if expanded_events is not None else None))
        cat1, cat2, dep = (base / name for name in ("cat1", "cat2", "deps"))
        build_catalogue(base / "old", cat1)
        build_catalogue(base / "expanded", cat2)
        m1, m2 = (file_digest(base / name / "manifest.json")
                  for name in ("old", "expanded"))
        d1, d2 = (file_digest(cat / "catalogue.sqlite3") for cat in (cat1, cat2))
        receipt = build_dependency_store(events, cat1, dep,
                    expected_manifest_sha256=m1, expected_catalogue_sha256=d1)
        options = dict(old_manifest_sha256=m1, old_catalogue_sha256=d1,
                       expanded_manifest_sha256=m2, expanded_catalogue_sha256=d2,
                       dependency_sha256=receipt["database_sha256"])
        retained_manifest = json.loads((base / "old" / "manifest.json").read_text())
        retained_pins = {
            occurrence_identity(row["archive_sha256"], row["member_ordinal"]):
                file_digest(base / "old" / "site" / row["presentation"])
            for row in retained_manifest["records"]
            if row.get("presentation", "").endswith(("/page.html", "/style.css"))
        }
        reads = []
        retained_reads = []
        def payload(row):
            reads.append(row["id"])
            root = base / ("old" if row["archive_sha256"] == pins[0] else "expanded")
            return (root / row["payload"]).read_bytes()
        def retained(row):
            retained_reads.append(row["id"])
            return (base / "old" / "site" / row["presentation"]).read_bytes()
        return (cat1, cat2, dep, options, retained_pins, payload, retained,
                reads, retained_reads)

    def test_extended_css_asset_directory_query_and_conflict_parity(self):
        from geocities_rebuild.catalogue import file_digest

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            entries = [
                [("index.html", b'<head><link href="main.css" rel="stylesheet">'
                  b'<style>p {background:url(recover.gif)}</style></head>'
                  b'<a href="dir/">dir</a><img src="logo.gif">'
                  b'<img src="MIXED.gif"><img src="q.gif?A">'
                  b'<a href="missing.html">missing</a>'
                  b'<p style="background:url(still.gif)">text</p>'),
                 ("main.css", b'@charset "UTF-8"; @import "extra.css";'
                  b'p {background:url(logo.gif)} q {background:url(recover.gif)}'),
                 ("unchanged.css", b'p {background:url(still.gif)}'),
                 ("logo.gif", b"old-logo"), ("mixed.gif", b"old-mixed"),
                 ("q.gif?A", b"upper-query"), ("dir/index.htm", b"<p>old dir</p>"),
                 ("stable.html", b'<a href="#local">local</a>')],
                [("logo.gif", b"conflicting-logo"),
                 ("MIXED.gif", b"conflict-a"), ("MIXED.gif", b"conflict-b"),
                 ("recover.gif", b"recovered-asset"), ("q.gif?a", b"lower-query"),
                 ("dir/index.html", b"<p>new dir</p>"),
                 ("extra.css", b'p {background:url(logo.gif)}'),
                 ("added.html", b'<img src="logo.gif"><img src="q.gif?A">'
                  b'<a href="dir/">dir</a><a href="new-missing.html">missing</a>')]]
            (cat1, cat2, dep, opts, pins, payload, retained,
             reads, retained_reads) = self._extended_regeneration_fixture(base, entries)
            generated = {}
            def emit(name, data):
                self.assertNotIn(name, generated)
                generated[name] = data
            with SelectivePlan(cat1, cat2, dep, **opts) as plan:
                result = regenerate_site(plan, payload, retained, emit,
                                         retained_text_pins=pins)
            oracle = base / "expanded" / "site"
            self.assertEqual(generated, {p.relative_to(oracle).as_posix(): p.read_bytes()
                                        for p in oracle.rglob("*") if p.is_file()})
            clean = json.loads((base / "expanded" / "manifest.json").read_text())
            for field in ("missing", "source_affine", "resolution_counts"):
                self.assertEqual(result[field], clean[field], field)
            self.assertTrue(result["source_affine"])
            self.assertGreater(result["resolution_counts"]["conflicting-candidates"], 0)
            self.assertGreater(result["resolution_counts"]["cross-archive-only"], 0)
            self.assertEqual(result["operations"],
                             {"regenerated_text": 2, "copied_text": 3,
                              "copied_assets": 3, "new_assets": 5, "new_text": 3})
            self.assertEqual(set(reads), {0, 1, *range(8, 16)})
            self.assertEqual(set(retained_reads), set(range(2, 8)))
            self.assertEqual(len(reads), len(set(reads)))
            self.assertEqual(len(retained_reads), len(set(retained_reads)))
            self.assertEqual(generated["r/5/asset.gif"], b"upper-query")
            self.assertEqual(generated["r/12/asset.gif"], b"lower-query")
            with SelectivePlan(cat1, cat2, dep, **opts) as plan:
                with self.assertRaisesRegex(ValueError, "Asset fixity"):
                    regenerate_site(plan, payload,
                                    lambda row: b"tampered" if row["id"] == 3 else retained(row),
                                    lambda n, d: None, retained_text_pins=pins)
            for cat, key in ((cat1, "old_catalogue_sha256"),
                             (cat2, "expanded_catalogue_sha256")):
                self.assertEqual(file_digest(cat / "catalogue.sqlite3"), opts[key])

    def test_regeneration_terminal_unavailable_and_skipped_documents(self):
        from contextlib import nullcontext
        from geocities_rebuild.catalogue_queries import (
            seal_presentation_inventory, renew_dependency_store, verify_retained_reparse)
        cases = [
            ("retained-terminal", b'<a href="mailto:x@example.com">mail</a>', b"<p>new</p>", None),
            ("appended-terminal", b"<p>old</p>", b'<a href="mailto:x@example.com">mail</a>', None),
            ("retained-skipped", b"x" * 500, b"<p>new</p>", 100),
            ("appended-skipped", b"<p>old</p>", b"x" * 500, 100),
        ]
        for name,old,new,text_limit in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                base=Path(tmp)
                (cat1,cat2,dep,opts,pins,payload,retained,reads,retained_reads)=(
                    self._extended_regeneration_fixture(base,[[("old.html",old)],[("new.html",new)]],
                        text_limit=text_limit))
                emitted={}
                with (patch("geocities_rebuild.catalogue_queries.MAX_TEXT",text_limit)
                      if text_limit is not None else nullcontext()):
                    with SelectivePlan(cat1,cat2,dep,**opts) as plan:
                        result=regenerate_site(plan,payload,retained,
                            lambda n,d:emitted.update({n:d}),retained_text_pins=pins)
                    expected={p.relative_to(base/"expanded"/"site").as_posix():p.read_bytes()
                        for p in (base/"expanded"/"site").rglob("*") if p.is_file()}
                    self.assertEqual(emitted,expected)
                    manifest=json.loads((base/"expanded"/"manifest.json").read_text())
                    for key in ("missing","source_affine","resolution_counts"):
                        self.assertEqual(result[key],manifest[key])
                    binding=dict(expected_manifest_sha256=opts["expanded_manifest_sha256"],
                                 expected_catalogue_sha256=opts["expanded_catalogue_sha256"])
                    inventory=base/"inventory"
                    inv=seal_presentation_inventory(base/"expanded",cat2,inventory,**binding)
                    binding["expected_inventory_sha256"]=inv["inventory_sha256"]
                    renewed=renew_dependency_store(base/"expanded",cat2,inventory,base/"renewed",**binding)
                    self.assertEqual(renewed["skipped_sources"],int(text_limit is not None))
                    self.assertEqual(renewed["status_counts"].get("unclassified",0),
                                     int(text_limit is None))
                    self.assertEqual(verify_retained_reparse(base/"expanded",cat2,base/"renewed",
                        inventory,**binding,expected_dependency_sha256=renewed["database_sha256"]),
                        renewed["verification"])
        # Truly malformed references remain fail closed, not guessed.
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            cat1,cat2,dep,opts,pins,payload,retained,_,_=self._extended_regeneration_fixture(
                base,[[("old.html",b'<a href="http://[broken">bad</a>')],[("new.html",b"new")]])
            emitted=[]
            with SelectivePlan(cat1,cat2,dep,**opts) as plan:
                with self.assertRaisesRegex(ValueError,"coverage requires review"):
                    regenerate_site(plan,payload,retained,lambda n,d:emitted.append(n),
                                    retained_text_pins=pins)
            self.assertEqual(emitted,[])


    def test_independent_presentation_inventory_seal_and_reopen(self):
        from hashlib import sha256
        from geocities_rebuild.catalogue import file_digest, packed
        from geocities_rebuild.catalogue_queries import (
            seal_presentation_inventory, verify_presentation_inventory)

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            entries = [[("index.html", b'<link href="main.css" rel="stylesheet">'),
                        ("main.css", b'p {background:url(logo.gif)}'),
                        ("logo.gif", b"asset"),
                        ("clean.html", b"<p>clean</p>")],
                       [("new.html", b"<p>new</p>")]]
            (cat1, cat2, dep, opts, pins, payload, retained,
             reads, retained_reads) = self._extended_regeneration_fixture(base, entries)
            root = base / "old"
            out = base / "inventory"
            verification = dict(expected_manifest_sha256=opts["old_manifest_sha256"],
                                expected_catalogue_sha256=opts["old_catalogue_sha256"])
            receipt = seal_presentation_inventory(root, cat1, out, **verification)
            self.assertEqual(receipt["files"], 6)
            self.assertEqual(receipt["total_bytes"], sum(
                p.stat().st_size for p in (root / "site").rglob("*") if p.is_file()))
            args = dict(verification, expected_inventory_sha256=receipt["inventory_sha256"])
            self.assertEqual(verify_presentation_inventory(root, cat1, out, **args), pins)
            # Two independent captures are deterministic; no dependency events
            # or caller pins are needed to build the inventory.
            self.assertEqual(seal_presentation_inventory(root, cat1, base / "again",
                                                         **verification), receipt)
            with SelectivePlan(cat1, cat2, dep, **opts) as plan:
                generated = {}
                regenerate_site(plan, payload, retained, generated.__setitem__,
                    retained_text_pins=verify_presentation_inventory(root, cat1, out, **args))
            oracle = base / "expanded" / "site"
            self.assertEqual(generated, {p.relative_to(oracle).as_posix(): p.read_bytes()
                                        for p in oracle.rglob("*") if p.is_file()})
            with self.assertRaises(FileExistsError):
                seal_presentation_inventory(root, cat1, out, **verification)
            with self.assertRaises(ValueError):
                seal_presentation_inventory(root, cat1, root / "inside", **verification)
            for key in args:
                with self.subTest(pin=key), self.assertRaises(ValueError):
                    verify_presentation_inventory(root, cat1, out, **dict(args, **{key: "f"*64}))
            for rel in ("r/0/page.html", "r/1/style.css", "r/2/asset.gif", "missing.html", "index.html"):
                target = root / "site" / rel
                original = target.read_bytes()
                target.write_bytes(original + b"x")
                with self.subTest(tamper=rel), self.assertRaises(ValueError):
                    verify_presentation_inventory(root, cat1, out, **args)
                target.write_bytes(original)
            target = root / "site" / "r/3/page.html"
            original = target.read_bytes()
            target.unlink()
            with self.assertRaisesRegex(ValueError, "membership"):
                verify_presentation_inventory(root, cat1, out, **args)
            target.symlink_to(root / "site" / "index.html")
            with self.assertRaisesRegex(ValueError, "Symlink"):
                verify_presentation_inventory(root, cat1, out, **args)
            target.unlink()
            target.write_bytes(original)
            extra = root / "site" / "extra"
            extra.mkdir()
            with self.assertRaisesRegex(ValueError, "Unexpected"):
                verify_presentation_inventory(root, cat1, out, **args)
            extra.rmdir()
            inv = out / "inventory.json"
            saved = inv.read_bytes()
            inv.chmod(0o600)
            inv.write_bytes(saved + b" ")
            with self.assertRaisesRegex(ValueError, "seal mismatch"):
                verify_presentation_inventory(root, cat1, out, **args)
            # Even an independently repinned malformed inventory cannot pass
            # exact canonical reconstruction comparison.
            changed = json.loads(saved)
            changed["files"].pop()
            forged = (packed(changed) + "\n").encode("ascii")
            inv.write_bytes(forged)
            with self.assertRaisesRegex(ValueError, "content mismatch"):
                verify_presentation_inventory(root, cat1, out, **dict(args,
                    expected_inventory_sha256=sha256(forged).hexdigest()))
            inv.write_bytes(saved)
            for constant in ("MAX_PRESENTATION_FILES", "MAX_PRESENTATION_INVENTORY",
                             "MAX_REGEN_DOCUMENT", "MAX_REGEN_BYTES"):
                failed = base / constant
                with patch("geocities_rebuild.catalogue_queries." + constant, 1):
                    with self.assertRaises(CandidateLimit):
                        seal_presentation_inventory(root, cat1, failed, **verification)
                self.assertFalse(failed.exists())
            self.assertEqual(verify_presentation_inventory(root, cat1, out, **args), pins)
            self.assertEqual(file_digest(root / "manifest.json"), opts["old_manifest_sha256"])
            self.assertEqual(file_digest(cat1 / "catalogue.sqlite3"), opts["old_catalogue_sha256"])


    def test_independent_reparse_rejects_resealed_false_observations(self):
        import shutil
        import sqlite3
        from contextlib import closing
        from geocities_rebuild.catalogue import file_digest, packed
        from geocities_rebuild.catalogue_queries import (
            seal_presentation_inventory, verify_retained_reparse)
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            entries = [[("index.html", b'<head><base href="/site/"><link href="main.css"></head>'
                         b'<a href="missing.html">missing</a><a href="#local">local</a>'
                         b'<img src="logo.gif"><img src="logo.gif">'),
                        ("main.css", b'@import "extra.css"; p {background:url(logo.gif)}'),
                        ("logo.gif", b"logo"), ("extra.css", b"p {color:red}"),
                        ("empty.html", b"<p>no refs</p>")],
                       [("new.html", b"<p>new</p>")]]
            (cat1, cat2, dep, opts, pins, payload, retained,
             reads, retained_reads) = self._extended_regeneration_fixture(base, entries)
            root = base / "old"
            inv = base / "inv"
            args = dict(expected_manifest_sha256=opts["old_manifest_sha256"],
                        expected_catalogue_sha256=opts["old_catalogue_sha256"])
            receipt = seal_presentation_inventory(root, cat1, inv, **args)
            verification = dict(args, expected_inventory_sha256=receipt["inventory_sha256"],
                                expected_dependency_sha256=opts["dependency_sha256"])
            def verify(dependencies=dep, inventory=inv, **override):
                return verify_retained_reparse(root, cat1, dependencies, inventory,
                                               **dict(verification, **override))
            # Each non-fragment URL gets one freshly computed conservative
            # probe classification in this independent pass; posting checks
            # and the false-observation/false-probe cases below still run.
            from geocities_rebuild import catalogue_queries as cq
            with patch.object(cq,"reference_probes",wraps=cq.reference_probes) as probes:
                result = verify()
            self.assertEqual(probes.call_count, 6)
            self.assertEqual(result["sources"], 4)
            self.assertEqual(result["references"], 7)
            self.assertEqual(result["missing"], 1)
            self.assertGreater(result["probes"], 0)
            self.assertEqual(result["resolution_counts"],
                             json.loads((root / "manifest.json").read_text())["resolution_counts"])

            # Explicit v2 renewal uses the same canonical event protocol and
            # independently reparses the original payloads. v1 stays default.
            from geocities_rebuild.catalogue_queries import DependencyQueries, renew_dependency_store
            v2 = base / "interned"
            v2_receipt = renew_dependency_store(root,cat1,inv,v2,**args,
                expected_inventory_sha256=receipt["inventory_sha256"],storage_version=2)
            self.assertEqual(v2_receipt["protocol"],1)
            self.assertEqual(v2_receipt["storage_version"],2)
            self.assertEqual(v2_receipt["verification"],result)
            def open_dep(directory, digest):
                return DependencyQueries(directory, **args, expected_database_sha256=digest)
            with open_dep(dep,opts["dependency_sha256"]) as old, open_dep(v2,v2_receipt["database_sha256"]) as new:
                self.assertEqual((old.storage_version,new.storage_version),(1,2))
                self.assertEqual(list(old.reference_rows()),list(new.reference_rows()))
                self.assertEqual(list(old.db.execute("SELECT * FROM probes ORDER BY mode,host,path,ref_id")),
                                 list(new.db.execute("SELECT * FROM probes ORDER BY mode,host,path,ref_id")))
                self.assertEqual(old.impact_key_page("example.com",b"/site/logo.gif"),
                                 new.impact_key_page("example.com",b"/site/logo.gif"))
                self.assertEqual(old.unclassified_page(),new.unclassified_page())
                self.assertEqual(old.skipped_source_page(),new.skipped_source_page())
            self.assertEqual(verify(v2,expected_dependency_sha256=v2_receipt["database_sha256"]),result)
            # Refuse insufficient adaptive scratch before creating a store;
            # the renewal wrapper must also remove its temporary directory.
            from types import SimpleNamespace
            refused = base / "adaptive-insufficient-scratch"
            before = set(base.iterdir())
            with patch.object(shutil, "disk_usage", return_value=SimpleNamespace(
                    free=2*cq.MAX_DEPENDENCY_DATABASE-1)):
                with self.assertRaisesRegex(CandidateLimit,"Insufficient adaptive dependency scratch"):
                    renew_dependency_store(root,cat1,inv,refused,**args,
                        expected_inventory_sha256=receipt["inventory_sha256"],storage_version=3)
            self.assertFalse(refused.exists())
            self.assertEqual(set(base.iterdir()),before)
            self.assertEqual(file_digest(dep/"dependencies.sqlite3"),opts["dependency_sha256"])
            self.assertEqual(file_digest(v2/"dependencies.sqlite3"),v2_receipt["database_sha256"])
            v3 = base / "adaptive"
            v3_receipt = renew_dependency_store(root,cat1,inv,v3,**args,
                expected_inventory_sha256=receipt["inventory_sha256"],storage_version=3)
            self.assertEqual(v3_receipt["protocol"],1)
            self.assertEqual(v3_receipt["storage_version"],3)
            self.assertEqual(v3_receipt["verification"],result)
            with open_dep(dep,opts["dependency_sha256"]) as old, open_dep(v3,v3_receipt["database_sha256"]) as new:
                # Ensure altered-key cases below cannot silently mutate zero rows.
                for table in ("direct_probes","probe_keys","shared_probes"):
                    self.assertGreater(new.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0],0)
                self.assertEqual(list(old.reference_rows()),list(new.reference_rows()))
                self.assertEqual(list(old.db.execute("SELECT * FROM probes ORDER BY mode,host,path,ref_id")),
                                 list(new.db.execute("SELECT * FROM probes ORDER BY mode,host,path,ref_id")))
                for path in (b"/site/logo.gif",b"/site/main.css",b"/absent"):
                    for after in (0,1,3,999):
                        for limit in (1,7):
                            self.assertEqual(old.impact_key_page("example.com",path,after=after,limit=limit),
                                             new.impact_key_page("example.com",path,after=after,limit=limit))
                self.assertEqual(old.unclassified_page(),new.unclassified_page())
                self.assertEqual(old.skipped_source_page(),new.skipped_source_page())
            self.assertEqual(verify(v3,expected_dependency_sha256=v3_receipt["database_sha256"]),result)
            for name, sql, error in (
                ("adaptive-empty-key","INSERT INTO probe_keys(mode,host,path) VALUES(0,'invented.example',X'2F')","partition"),
                ("adaptive-extra-probe","INSERT INTO direct_probes VALUES(0,'invented.example',X'2F',1)","membership"),
                ("adaptive-orphan","INSERT INTO shared_probes VALUES(999999,1)","foreign key"),
                ("adaptive-wrong-source","UPDATE refs SET source=(SELECT id FROM sources WHERE references_count=0 LIMIT 1) WHERE id=1","reference observation"),
                ("adaptive-altered-key","UPDATE direct_probes SET path=X'2F666F72676564' WHERE (mode,host,path,ref_id)=(SELECT mode,host,path,ref_id FROM direct_probes LIMIT 1)","reference probe"),
                ("adaptive-altered-shared-key","UPDATE probe_keys SET path=X'2F666F726765642D736861726564' WHERE id=(SELECT MIN(id) FROM probe_keys)","reference probe"),
                ("adaptive-overfull-direct","INSERT INTO direct_probes VALUES(0,'invented.example',X'2F',1),(0,'invented.example',X'2F',2),(0,'invented.example',X'2F',3)","partition"),
                ("adaptive-wrong-header","PRAGMA user_version=2","header mismatch"),
            ):
                forged=base/name
                shutil.copytree(v3,forged)
                database=forged/"dependencies.sqlite3"
                database.chmod(0o600)
                with closing(sqlite3.connect(database)) as conn, conn:
                    conn.execute(sql)
                marker=forged/"complete.json"
                record=json.loads(marker.read_text())
                record.update(database_sha256=file_digest(database),database_bytes=database.stat().st_size)
                marker.write_text(packed(record)+"\n")
                with self.assertRaisesRegex(ValueError,error):
                    verify(forged,expected_dependency_sha256=record["database_sha256"])
            for name, sql, error in (
                ("wrong-mapping","UPDATE refs SET source=(SELECT id FROM sources WHERE references_count=0 LIMIT 1) WHERE id=1","reference observation"),
                ("orphan","UPDATE refs SET source=999999 WHERE id=1","foreign key mismatch"),
                ("wrong-header","PRAGMA user_version=1","header mismatch"),
                ("wrong-schema","CREATE INDEX extra_source_index ON sources(kind)","schema mismatch"),
            ):
                forged = base / name
                shutil.copytree(v2,forged)
                database = forged / "dependencies.sqlite3"
                database.chmod(0o600)
                with closing(sqlite3.connect(database)) as conn, conn:
                    conn.execute(sql)
                marker = forged / "complete.json"
                record = json.loads(marker.read_text())
                record.update(database_sha256=file_digest(database),database_bytes=database.stat().st_size)
                marker.write_text(packed(record)+"\n")
                with self.assertRaisesRegex(ValueError,error):
                    verify(forged,expected_dependency_sha256=record["database_sha256"])
            for version in (0,1,4,True,2.0,"2",None):
                with self.subTest(storage_version=version):
                    marker=v2/"complete.json"
                    original=marker.read_bytes()
                    try:
                        record=json.loads(original)
                        record["storage_version"]=version
                        marker.write_text(packed(record)+"\n")
                        with self.assertRaisesRegex(ValueError,"storage version"):
                            verify(v2,expected_dependency_sha256=v2_receipt["database_sha256"])
                    finally:
                        marker.write_bytes(original)
            marker=v2/"complete.json"
            original=marker.read_bytes()
            try:
                record=json.loads(original)
                del record["storage_version"]
                marker.write_text(packed(record)+"\n")
                with self.assertRaisesRegex(ValueError,"header mismatch"):
                    verify(v2,expected_dependency_sha256=v2_receipt["database_sha256"])
            finally:
                marker.write_bytes(original)
            for i, version in enumerate((0,4,True,2.0,"2",None)):
                invalid=base/("invalid-storage-"+str(i))
                with self.assertRaisesRegex(ValueError,"storage version"):
                    renew_dependency_store(root,cat1,inv,invalid,**args,
                        expected_inventory_sha256=receipt["inventory_sha256"],storage_version=version)
                self.assertFalse(invalid.exists())
            self.assertEqual(file_digest(v3/"dependencies.sqlite3"),v3_receipt["database_sha256"])
            self.assertEqual(file_digest(v2/"dependencies.sqlite3"),v2_receipt["database_sha256"])
            self.assertEqual(file_digest(dep/"dependencies.sqlite3"),opts["dependency_sha256"])

            # An internally re-sealed dependency DB can lie about individual
            # observations even with correct totals and catalogue binding.
            def alter(name, change, error, *, repin_counts=False):
                directory = base / name
                shutil.copytree(dep, directory)
                db = directory / "dependencies.sqlite3"
                db.chmod(0o600)
                with closing(sqlite3.connect(db)) as conn, conn:
                    change(conn)
                    counts = dict(sources=conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0],
                                  references=conn.execute("SELECT COUNT(*) FROM refs").fetchone()[0])
                marker = directory / "complete.json"
                record = json.loads(marker.read_text())
                record.update(database_sha256=file_digest(db), database_bytes=db.stat().st_size)
                if repin_counts:
                    record.update(counts)
                marker.write_text(packed(record) + "\n")
                with self.assertRaisesRegex(ValueError, error):
                    verify(directory, expected_dependency_sha256=record["database_sha256"])
            def falsify(conn):
                raw = json.loads(conn.execute("SELECT raw FROM refs WHERE id=4").fetchone()[0])
                raw["selected_identity"] = next(k for k in pins if k.endswith(":0"))
                conn.execute("UPDATE refs SET raw=? WHERE id=4", (packed(raw),))
            alter("false-selection", falsify, "reference observation")
            alter("missing-fragment-count", lambda c: c.execute("DELETE FROM refs WHERE id=3"),
                  "count or capacity profile mismatch")
            alter("missing-fragment", lambda c: c.execute("DELETE FROM refs WHERE id=3"),
                  "reference observation", repin_counts=True)
            alter("missing-probe", lambda c: c.execute("DELETE FROM probes WHERE ref_id=1"),
                  "reference probe")
            alter("extra-probe", lambda c: c.execute("INSERT INTO probes VALUES(0,'example.com',?,1)",
                                                    (b"/invented",)), "membership")
            alter("wrong-source", lambda c: c.execute("UPDATE sources SET references_count=99 "
                                                       "WHERE kind='html'"), "source observation")

            # A presentation modified BEFORE sealing can have valid fixity
            # yet fail semantic reparse. Include both global pages.
            for i, rel in enumerate(("r/0/page.html", "r/1/style.css", "index.html", "missing.html")):
                target = root / "site" / rel
                saved = target.read_bytes()
                target.write_bytes(saved + b"tampered before capture")
                bad = base / ("bad-inv-" + str(i))
                seal = seal_presentation_inventory(root, cat1, bad, **args)
                with self.assertRaisesRegex(ValueError, "presentation mismatch"):
                    verify(inventory=bad, expected_inventory_sha256=seal["inventory_sha256"])
                target.write_bytes(saved)
            manifest = json.loads((root / "manifest.json").read_text())
            obj = root / manifest["records"][0]["payload"]
            saved = obj.read_bytes()
            obj.write_bytes(saved + b"x")
            with self.assertRaisesRegex(ValueError, "payload fixity"):
                verify()
            obj.write_bytes(saved)
            self.assertEqual(verify(), result)
            self.assertEqual(file_digest(dep / "dependencies.sqlite3"), opts["dependency_sha256"])
            self.assertEqual(file_digest(cat1 / "catalogue.sqlite3"), opts["old_catalogue_sha256"])


    def test_independent_appended_tar_extraction_matches_clean_metadata(self):
        import bz2
        import gzip
        import lzma
        import tarfile
        from hashlib import sha256
        from io import BytesIO
        from geocities_rebuild.catalogue import file_digest
        from geocities_rebuild.catalogue_queries import extract_appended_tar_batch

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            entries = [[("old.html", b'<a href="new.html">new</a>')],
                       [("new.html", b'<meta charset="utf-8"><img src="x.gif">'),
                        ("x.gif", b"identical"), ("duplicate.gif", b"identical"),
                        ("q.gif?A", b"query"), ("style.css", b'@charset "UTF-8"; p{}')]]
            (cat1, cat2, dep, opts, pins, payload, retained,
             reads, retained_reads) = self._extended_regeneration_fixture(base, entries)
            source = base / "sources" / "b.tar.gz"
            old_manifest = json.loads((base / "old" / "manifest.json").read_text())
            clean = json.loads((base / "expanded" / "manifest.json").read_text())
            args = dict(expected_manifest_sha256=opts["old_manifest_sha256"],
                        expected_catalogue_sha256=opts["old_catalogue_sha256"])
            source_pin = file_digest(source)
            # Delete the clean fixture before extraction: it is an oracle,
            # never an input. Preserve the expected bytes in memory only.
            expected = clean["records"][len(old_manifest["records"]):]
            expected_payloads = {r["payload"]: (base / "expanded" / r["payload"]).read_bytes()
                                 for r in expected}
            import shutil
            shutil.rmtree(base / "expanded")
            output = base / "append"
            receipt = extract_appended_tar_batch([(source, source_pin)], cat1, output, **args)
            packet = json.loads((output / "append.json").read_text())
            self.assertEqual(receipt["packet_sha256"], file_digest(output / "append.json"))
            self.assertEqual(packet["archives"], clean["archives"][1:])
            self.assertEqual(packet["records"], expected)
            self.assertEqual(packet["retained_members"], 1)
            self.assertEqual(receipt["members"], 5)
            self.assertEqual(receipt["distinct_payloads"], 4)
            self.assertEqual({p.relative_to(output).as_posix(): p.read_bytes()
                              for p in (output / "payloads").rglob("*") if p.is_file()},
                             expected_payloads)
            self.assertFalse((output / "site").exists())
            self.assertEqual(file_digest(source), source_pin)
            self.assertEqual(file_digest(cat1 / "catalogue.sqlite3"), opts["old_catalogue_sha256"])

            # Generalised compressed TAR inputs preserve exact member order,
            # identity provenance, nonregular metadata and unindexed payloads.
            raw = BytesIO()
            with tarfile.open(fileobj=raw, mode="w") as tar:
                for name, data in (("example.com/extra/a.html", b"<p>a</p>"),
                                   ("unindexed", b"private fixture"),
                                   ("example.com/extra/../unsafe", b"inert fixture")):
                    info = tarfile.TarInfo(name); info.size = len(data)
                    tar.addfile(info, BytesIO(data))
                link = tarfile.TarInfo("example.com/extra/link")
                link.type = tarfile.SYMTYPE; link.linkname = "../../outside"
                tar.addfile(link)
            batch = [(source, source_pin)]
            for suffix, compress in (("bz2", bz2.compress), ("xz", lzma.compress)):
                item = base / "sources" / ("extra.tar." + suffix)
                item.write_bytes(compress(raw.getvalue()))
                batch.append((item, file_digest(item)))
            multi = base / "multi"
            result = extract_appended_tar_batch(batch, cat1, multi, **args)
            m = json.loads((multi / "append.json").read_text())
            self.assertEqual(result["archives"], 3)
            self.assertEqual(result["members"], 13)
            self.assertEqual([r["id"] for r in m["records"]], list(range(1,14)))
            for start, (_, digest) in zip((0,5,9), batch):
                self.assertEqual(m["records"][start]["archive_sha256"], digest)
                self.assertEqual(m["records"][start]["member_ordinal"], 0)
            for start in (5,9):
                self.assertNotIn("host", m["records"][start+1])
                self.assertNotIn("host", m["records"][start+2])
                self.assertNotIn("sha256", m["records"][start+3])
                self.assertEqual(m["records"][start+3]["linkname"], "../../outside")
            self.assertEqual(m["archives"][1]["bzip2_stream_bytes"], len(raw.getvalue()))
            self.assertEqual(m["archives"][2]["xz_stream_bytes"], len(raw.getvalue()))
            self.assertFalse((base / "outside").exists())
            retained_source = base / "sources" / "a.tar.gz"
            for i, items in enumerate(([], [(source, "f"*64)], [batch[0], batch[0]],
                                       [(retained_source, file_digest(retained_source))])):
                failed = base / ("reject-" + str(i))
                with self.assertRaises(ValueError):
                    extract_appended_tar_batch(items, cat1, failed, **args)
                self.assertFalse(failed.exists())
            with self.assertRaises(FileExistsError):
                extract_appended_tar_batch(batch, cat1, output, **args)
            for constant in ("MAX_APPEND_ARCHIVE_BYTES", "MAX_APPEND_ARCHIVES",
                             "MAX_APPEND_MEMBERS", "MAX_APPEND_PAYLOAD_BYTES",
                             "MAX_APPEND_PACKET_BYTES", "MAX_APPEND_STREAM_BYTES"):
                failed = base / constant
                with patch("geocities_rebuild.catalogue_queries." + constant, 1):
                    with self.assertRaises((CandidateLimit, ValueError)):
                        extract_appended_tar_batch(batch, cat1, failed, **args)
                self.assertFalse((failed / "append.json").exists())


    def test_verified_append_packet_and_candidate_catalogue(self):
        import shutil
        from hashlib import sha256
        from geocities_rebuild.catalogue import file_digest, packed
        from geocities_rebuild.catalogue_queries import (
            extract_appended_tar_batch, verify_append_packet, build_append_candidate,
            AppendCandidateQueries, verified_append_keys)
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            entries=[[("old.html",b'<a href="new.html">new</a>'),("logo.gif",b"old")],
                     [("new.html",b'<img src="logo.gif">'),("logo.gif",b"new"),
                      ("q.gif?A",b"query"),("dir/index.htm",b"<p>dir</p>"),
                      ("duplicate.gif",b"new")]]
            cat1,cat2,dep,opts,pins,payload,retained,reads,retained_reads = (
                self._extended_regeneration_fixture(base,entries))
            source=base/"sources"/"b.tar.gz"
            args=dict(expected_manifest_sha256=opts["old_manifest_sha256"],
                      expected_catalogue_sha256=opts["old_catalogue_sha256"])
            urls=["http://example.com/site/new.html","http://example.com/site/logo.gif",
                  "http://example.com/site/LOGO.gif","http://example.com/site/q.gif?A",
                  "http://example.com/site/q.gif?a","http://example.com/site/dir/",
                  "http://example.com/site/missing.html"]
            with CatalogueQueries(cat2) as clean:
                expected_rows=clean.db.execute("SELECT * FROM occurrences ORDER BY id").fetchall()
                expected_archives=clean.db.execute("SELECT * FROM archives ORDER BY seq").fetchall()
                expected=[clean.candidates(url,"utf-8") for url in urls]
            shutil.rmtree(cat2)
            shutil.rmtree(base/"expanded")
            packet=base/"packet"
            receipt=extract_appended_tar_batch([(source,file_digest(source))],cat1,packet,**args)
            args.update(expected_packet_sha256=receipt["packet_sha256"])
            verified=verify_append_packet(packet,cat1,**args)
            self.assertEqual(len(verified["records"]),5)
            candidate=base/"candidate"
            result=build_append_candidate(cat1,packet,candidate,**args)
            reopen=dict(args,expected_candidate_sha256=result["database_sha256"])
            with AppendCandidateQueries(candidate,**reopen) as q, CatalogueQueries(cat1) as old:
                self.assertEqual(q.db.execute("SELECT * FROM occurrences ORDER BY id").fetchall(),expected_rows)
                self.assertEqual(q.db.execute("SELECT * FROM archives ORDER BY seq").fetchall(),expected_archives)
                self.assertEqual([q.candidates(url,"utf-8") for url in urls],expected)
                keys,inventory=verified_append_keys(old,q)
                self.assertEqual(inventory["retained_members"],2)
                self.assertEqual(inventory["added_members"],5)
                self.assertEqual(inventory["added_archives"],1)
                self.assertEqual(q.db.execute("SELECT COUNT(*) FROM missing").fetchone(),(0,))
                self.assertEqual(q.db.execute("SELECT COUNT(*) FROM affine").fetchone(),(0,))
                self.assertFalse(hasattr(q,"missing_page"))
            with self.assertRaises(ValueError):
                CatalogueQueries(candidate)
            for key in reopen:
                with self.subTest(pin=key), self.assertRaises(ValueError):
                    AppendCandidateQueries(candidate,**dict(reopen,**{key:"f"*64}))
            marker=packet/"append.json"
            saved=marker.read_bytes()
            marker.chmod(0o600)
            for name,modify,error in (
                    ("identity",lambda p:p["records"][0].update(member_ordinal=9),"identity"),
                    ("projection",lambda p:p["records"][0].update(charset="ascii"),"derived metadata"),
                    ("totals",lambda p:p.update(stored_payload_bytes=0),"totals"),
                    ("binding",lambda p:p.update(retained_members=99),"binding"),
                    ("path",lambda p:p["records"][0].update(payload="../outside"),"path")):
                forged=json.loads(saved)
                modify(forged)
                data=(packed(forged)+"\n").encode("ascii")
                marker.write_bytes(data)
                with self.subTest(tamper=name), self.assertRaisesRegex(ValueError,error):
                    verify_append_packet(packet,cat1,**dict(args,expected_packet_sha256=sha256(data).hexdigest()))
            marker.write_bytes(saved)
            obj=packet/verified["records"][0]["payload"]
            obj.chmod(0o600)
            original=obj.read_bytes()
            obj.write_bytes(b"x"+original[1:])
            with self.assertRaisesRegex(ValueError,"payload fixity"):
                verify_append_packet(packet,cat1,**args)
            obj.write_bytes(original)
            extra=packet/"extra";extra.write_bytes(b"x")
            with self.assertRaisesRegex(ValueError,"Unexpected"):
                verify_append_packet(packet,cat1,**args)
            extra.unlink()
            obj.unlink();obj.symlink_to(source)
            with self.assertRaisesRegex(ValueError,"payload fixity"):
                verify_append_packet(packet,cat1,**args)
            obj.unlink();obj.write_bytes(original)
            self.assertEqual(verify_append_packet(packet,cat1,**args),verified)
            db=candidate/"candidate.sqlite3"
            db.chmod(0o600)
            original_db=db.read_bytes()
            db.write_bytes(original_db+b"x")
            with self.assertRaises(ValueError):
                AppendCandidateQueries(candidate,**reopen)
            db.write_bytes(original_db)
            with self.assertRaises(FileExistsError):
                build_append_candidate(cat1,packet,candidate,**args)
            self.assertEqual(file_digest(cat1/"catalogue.sqlite3"),opts["old_catalogue_sha256"])
            self.assertEqual(file_digest(marker),args["expected_packet_sha256"])


    def test_independent_candidate_reconstruction_full_parity(self):
        import shutil
        from geocities_rebuild.catalogue import file_digest
        from geocities_rebuild.catalogue_queries import (
            extract_appended_tar_batch, build_append_candidate,
            seal_presentation_inventory, reconstruct_append_candidate, renew_dependency_store,
            verify_retained_reparse)
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            entries=[
                [("index.html",b'<head><link href="main.css" rel="stylesheet">'
                  b'<style>p {background:url(recover.gif)}</style></head>'
                  b'<a href="dir/">dir</a><img src="logo.gif">'
                  b'<img src="MIXED.gif"><img src="q.gif?A">'
                  b'<a href="missing.html">missing</a>'),
                 ("main.css",b'@charset "UTF-8"; @import "extra.css";'
                  b'p {background:url(logo.gif)} q {background:url(recover.gif)}'),
                 ("unchanged.css",b'p {background:url(still.gif)}'),
                 ("logo.gif",b"old-logo"),("mixed.gif",b"old-mixed"),
                 ("q.gif?A",b"upper-query"),("dir/index.htm",b"<p>old dir</p>"),
                 ("stable.html",b'<a href="#local">local</a>')],
                [("logo.gif",b"conflicting-logo"),("MIXED.gif",b"conflict-a"),
                 ("MIXED.gif",b"conflict-b"),("recover.gif",b"recovered-asset"),
                 ("q.gif?a",b"lower-query"),("dir/index.html",b"<p>new dir</p>"),
                 ("extra.css",b'p {background:url(logo.gif)}'),
                 ("added.html",b'<img src="logo.gif"><img src="q.gif?A">'
                  b'<a href="dir/">dir</a><a href="new-missing.html">missing</a>'),
                 ("copy.gif",b"old-logo")]]
            expanded_events=[]
            cat1,cat2,dep,opts,_,_,_,_,_ = self._extended_regeneration_fixture(
                base,entries,expanded_events=expanded_events)
            old=base/"old"
            clean=base/"expanded"
            def tree(root):
                return {p.relative_to(root).as_posix():p.read_bytes()
                        for p in root.rglob("*") if p.is_file()}
            expected_site=tree(clean/"site")
            expected_objects=tree(clean/"payloads")
            expected_manifest=json.loads((clean/"manifest.json").read_text())
            expected_summary=json.loads((clean/"summary.json").read_text())
            with CatalogueQueries(cat2) as q:
                expected_rows={table:q.db.execute(f"SELECT * FROM {table} ORDER BY {order}").fetchall()
                    for table,order in (("archives","seq"),("occurrences","id"),("missing","id"),("affine","seq"))}
            shutil.rmtree(clean)
            shutil.rmtree(cat2)
            retained_before=tree(old)
            binding=dict(expected_manifest_sha256=opts["old_manifest_sha256"],
                         expected_catalogue_sha256=opts["old_catalogue_sha256"])
            inv=base/"inventory"
            receipt=seal_presentation_inventory(old,cat1,inv,**binding)
            source=base/"sources"/"b.tar.gz"
            packet=base/"append"
            append=extract_appended_tar_batch([(source,file_digest(source))],cat1,packet,**binding)
            binding.update(expected_packet_sha256=append["packet_sha256"])
            candidate=base/"candidate"
            cand=build_append_candidate(cat1,packet,candidate,**binding)
            binding.update(expected_candidate_sha256=cand["database_sha256"],
                           expected_inventory_sha256=receipt["inventory_sha256"],
                           expected_dependency_sha256=opts["dependency_sha256"])
            output=base/"independent"
            result=reconstruct_append_candidate(old,cat1,dep,inv,packet,candidate,output,**binding)
            self.assertEqual(tree(output/"site"),expected_site)
            self.assertEqual(tree(output/"payloads"),expected_objects)
            self.assertEqual(json.loads((output/"manifest.json").read_text()),expected_manifest)
            self.assertEqual(json.loads((output/"summary.json").read_text()),expected_summary)
            self.assertEqual(result["members"],17)
            self.assertEqual(result["distinct_payloads"],len(expected_objects))
            self.assertEqual(result["operations"],dict(regenerated_text=2,copied_text=3,
                                copied_assets=3,new_assets=6,new_text=3))
            self.assertEqual(result["manifest_sha256"],file_digest(output/"manifest.json"))
            self.assertEqual(result["summary_sha256"],file_digest(output/"summary.json"))
            final=base/"final-catalogue"
            published=build_catalogue(output,final)
            with CatalogueQueries(final,expected_manifest_sha256=result["manifest_sha256"],
                                  expected_database_sha256=published["database_sha256"]) as q:
                for table,order in (("archives","seq"),("occurrences","id"),("missing","id"),("affine","seq")):
                    self.assertEqual(q.db.execute(f"SELECT * FROM {table} ORDER BY {order}").fetchall(),
                                     expected_rows[table])
            renewal_binding=dict(expected_manifest_sha256=result["manifest_sha256"],
                                 expected_catalogue_sha256=published["database_sha256"])
            new_inventory=base/"expanded-inventory"
            inv_receipt=seal_presentation_inventory(output,final,new_inventory,**renewal_binding)
            renewal_binding["expected_inventory_sha256"]=inv_receipt["inventory_sha256"]
            renewed=base/"renewed"
            before=tree(output)
            renewed_receipt=renew_dependency_store(output,final,new_inventory,renewed,**renewal_binding)
            expected_refs=[e for e in expanded_events if e["event"]=="reference"]
            with DependencyQueries(renewed,expected_manifest_sha256=result["manifest_sha256"],
                    expected_catalogue_sha256=published["database_sha256"],
                    expected_database_sha256=renewed_receipt["database_sha256"]) as q:
                self.assertEqual([json.loads(raw) for (raw,) in q.db.execute(
                    "SELECT raw FROM refs ORDER BY id")],expected_refs)
            self.assertEqual(renewed_receipt["sources"],expanded_events[-1]["sources"])
            self.assertEqual(renewed_receipt["references"],len(expected_refs))
            self.assertEqual(verify_retained_reparse(output,final,renewed,new_inventory,
                **renewal_binding,expected_dependency_sha256=renewed_receipt["database_sha256"]),
                renewed_receipt["verification"])
            with self.assertRaises(FileExistsError):
                renew_dependency_store(output,final,new_inventory,renewed,**renewal_binding)
            with self.assertRaises(ValueError):
                renew_dependency_store(output,final,new_inventory,output/"inside",**renewal_binding)
            with self.assertRaises(ValueError):
                renew_dependency_store(output,final,new_inventory,base/"bad-renewal",
                    **dict(renewal_binding,expected_inventory_sha256="f"*64))
            self.assertFalse((base/"bad-renewal").exists())
            # A newly sealed but false derived page must fail semantic validation.
            page_path=output/"site"/expected_manifest["records"][0]["presentation"]
            data=page_path.read_bytes()
            page_path.write_bytes(data+b"tampered")
            false_inventory=base/"false-inventory"
            false_receipt=seal_presentation_inventory(output,final,false_inventory,
                expected_manifest_sha256=result["manifest_sha256"],
                expected_catalogue_sha256=published["database_sha256"])
            with self.assertRaisesRegex(ValueError,"derived presentation mismatch"):
                renew_dependency_store(output,final,false_inventory,base/"false-renewal",
                    **dict(renewal_binding,expected_inventory_sha256=false_receipt["inventory_sha256"]))
            self.assertFalse((base/"false-renewal").exists())
            page_path.write_bytes(data)
            self.assertEqual(tree(output),before)
            self.assertEqual(file_digest(final/"catalogue.sqlite3"),published["database_sha256"])
            self.assertEqual(tree(old),retained_before)
            self.assertEqual(file_digest(cat1/"catalogue.sqlite3"),opts["old_catalogue_sha256"])
            self.assertEqual(file_digest(candidate/"candidate.sqlite3"),cand["database_sha256"])
            self.assertEqual(file_digest(dep/"dependencies.sqlite3"),opts["dependency_sha256"])
            self.assertEqual(file_digest(packet/"append.json"),append["packet_sha256"])
            with self.assertRaises(FileExistsError):
                reconstruct_append_candidate(old,cat1,dep,inv,packet,candidate,output,**binding)
            with self.assertRaises(ValueError):
                reconstruct_append_candidate(old,cat1,dep,inv,packet,candidate,old/"inside",**binding)
            bad=base/"bad-pin"
            with self.assertRaises(ValueError):
                reconstruct_append_candidate(old,cat1,dep,inv,packet,candidate,bad,
                    **dict(binding,expected_candidate_sha256="f"*64))
            self.assertFalse(bad.exists())
            # Static source-object tamper is not hidden by intact presentation.
            original=old/expected_manifest["records"][3]["payload"]
            data=original.read_bytes()
            original.chmod(0o600);original.write_bytes(b"x"+data[1:])
            failed=base/"failed"
            with self.assertRaisesRegex(ValueError,"payload fixity"):
                reconstruct_append_candidate(old,cat1,dep,inv,packet,candidate,failed,**binding)
            self.assertFalse((failed/"summary.json").exists())
            original.write_bytes(data);original.chmod(0o400)
            self.assertEqual(tree(old),retained_before)


    def test_synthetic_publication_interruption_and_recovery(self):
        import shutil
        from geocities_rebuild.catalogue import file_digest
        from geocities_rebuild.catalogue_queries import (
            seal_presentation_inventory, seal_publication_stage,
            verify_publication_stage, publish_sealed_stage)
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            entries=[[("index.html",b'<img src="logo.gif">'),("logo.gif",b"logo")],
                     [("new.html",b"<p>new</p>")]]
            cat1,cat2,dep,opts,_,_,_,_,_=self._extended_regeneration_fixture(base,entries)
            stage=base/"stage"
            stage.mkdir()
            shutil.copytree(base/"expanded",stage/"reconstruction")
            shutil.copytree(cat2,stage/"catalogue")
            rec=stage/"reconstruction"
            binding=dict(expected_manifest_sha256=opts["expanded_manifest_sha256"],
                         expected_catalogue_sha256=opts["expanded_catalogue_sha256"])
            inv=seal_presentation_inventory(rec,stage/"catalogue",stage/"inventory",**binding)
            pins=dict(binding,expected_summary_sha256=file_digest(rec/"summary.json"),
                      expected_inventory_sha256=inv["inventory_sha256"])
            dest=base/"published"
            with self.assertRaisesRegex(ValueError,"Incomplete"):
                publish_sealed_stage(stage,dest,expected_publication_sha256="f"*64,**pins)
            self.assertFalse(dest.exists())
            receipt=seal_publication_stage(stage,**pins)
            args=dict(pins,expected_publication_sha256=receipt["publication_sha256"])
            self.assertEqual(verify_publication_stage(stage,**args),receipt)
            # Mutations before publication fail closed, including originals.
            for rel in ("reconstruction/summary.json","reconstruction/site/index.html",
                        "catalogue/catalogue.sqlite3","inventory/inventory.json"):
                target=stage/rel
                data=target.read_bytes()
                target.chmod(0o600);target.write_bytes(data+b"x")
                with self.assertRaises(ValueError):
                    publish_sealed_stage(stage,dest,**args)
                target.write_bytes(data)
                self.assertFalse(dest.exists())
            obj=next(p for p in (rec/"payloads").rglob("*") if p.is_file())
            data=obj.read_bytes();obj.chmod(0o600);obj.write_bytes(b"x"+data[1:])
            with self.assertRaises(ValueError):
                publish_sealed_stage(stage,dest,**args)
            obj.write_bytes(data)
            dest.mkdir()
            with self.assertRaisesRegex(ValueError,"Ambiguous"):
                publish_sealed_stage(stage,dest,**args)
            dest.rmdir()
            # Simulate failure before rename; stage remains recoverable.
            with patch("os.rename",side_effect=OSError("before rename")):
                with self.assertRaisesRegex(OSError,"before rename"):
                    publish_sealed_stage(stage,dest,**args)
            self.assertTrue(stage.exists())
            self.assertFalse(dest.exists())
            # Simulate interruption after rename, before parent fsync.
            with patch("geocities_rebuild.catalogue_queries._sync_directory",
                       side_effect=OSError("after rename")):
                with self.assertRaisesRegex(OSError,"after rename"):
                    publish_sealed_stage(stage,dest,**args)
            self.assertFalse(stage.exists())
            self.assertTrue(dest.exists())
            self.assertEqual(publish_sealed_stage(stage,dest,**args),dict(receipt,recovered=True))
            self.assertEqual(verify_publication_stage(dest,**args),receipt)
            self.assertEqual(publish_sealed_stage(stage,dest,**args),dict(receipt,recovered=True))
            self.assertEqual(file_digest(cat2/"catalogue.sqlite3"),opts["expanded_catalogue_sha256"])
            self.assertEqual(file_digest(base/"expanded"/"manifest.json"),opts["expanded_manifest_sha256"])


    def test_publication_receipt_recovery_fault_boundaries(self):
        import os
        import shutil
        from geocities_rebuild.catalogue import file_digest
        from geocities_rebuild.catalogue_queries import (
            seal_presentation_inventory, seal_publication_stage,
            recover_publication_seal, verify_publication_stage, publish_sealed_stage)
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            cat1,cat2,dep,opts,_,_,_,_,_=self._extended_regeneration_fixture(base,[
                [("index.html",b'<a href="new.html">new</a>')],
                [("new.html",b"<p>new</p>")]])
            stage=base/"stage";stage.mkdir()
            shutil.copytree(base/"expanded",stage/"reconstruction")
            shutil.copytree(cat2,stage/"catalogue")
            rec=stage/"reconstruction"
            binding=dict(expected_manifest_sha256=opts["expanded_manifest_sha256"],
                         expected_catalogue_sha256=opts["expanded_catalogue_sha256"])
            inv=seal_presentation_inventory(rec,stage/"catalogue",stage/"inventory",**binding)
            pins=dict(binding,expected_summary_sha256=file_digest(rec/"summary.json"),
                      expected_inventory_sha256=inv["inventory_sha256"])
            marker=stage/"publication.json"
            incoming=stage/".publication.incoming"
            # A process terminated before rename may leave a complete or
            # partial incoming receipt. It is not an acceptance marker.
            with patch("os.rename",side_effect=OSError("receipt rename interrupted")):
                with self.assertRaises(OSError):
                    seal_publication_stage(stage,**pins)
            self.assertTrue(incoming.is_file())
            self.assertFalse(marker.exists())
            incoming.write_bytes(b'{"partial":')
            with self.assertRaisesRegex(ValueError,"Incomplete"):
                verify_publication_stage(stage,expected_publication_sha256="f"*64,**pins)
            with self.assertRaisesRegex(ValueError,"seal mismatch"):
                recover_publication_seal(stage,expected_publication_sha256="f"*64,**pins)
            self.assertEqual(incoming.read_bytes(),b'{"partial":')
            # Recovery validates before removing anything.
            summary=rec/"summary.json"
            original=summary.read_bytes();summary.write_bytes(original+b"x")
            with self.assertRaisesRegex(ValueError,"summary pin"):
                recover_publication_seal(stage,**pins)
            self.assertTrue(incoming.exists())
            summary.write_bytes(original)
            extra=rec/"unexpected";extra.write_bytes(b"x")
            with self.assertRaisesRegex(ValueError,"component membership"):
                recover_publication_seal(stage,**pins)
            extra.unlink()
            receipt=recover_publication_seal(stage,**pins)
            args=dict(pins,expected_publication_sha256=receipt["publication_sha256"])
            self.assertFalse(incoming.exists())
            self.assertEqual(verify_publication_stage(stage,**args),receipt)
            self.assertEqual(recover_publication_seal(stage,**args),receipt)
            saved=marker.read_bytes()
            marker.write_bytes(saved+b"x")
            with self.assertRaisesRegex(ValueError,"Existing publication receipt mismatch"):
                recover_publication_seal(stage,**pins)
            self.assertEqual(marker.read_bytes(),saved+b"x")
            marker.write_bytes(saved)
            incoming.write_bytes(b"partial")
            with self.assertRaisesRegex(ValueError,"Ambiguous"):
                recover_publication_seal(stage,**pins)
            incoming.unlink()
            marker.unlink()
            incoming.symlink_to(summary)
            with self.assertRaisesRegex(ValueError,"Invalid publication receipt recovery"):
                recover_publication_seal(stage,**pins)
            incoming.unlink()
            os.link(summary,incoming)
            with self.assertRaisesRegex(ValueError,"Invalid publication receipt recovery"):
                recover_publication_seal(stage,**pins)
            incoming.unlink()
            # Crash after receipt rename but before the final directory
            # synchronisation. Use the actual rename and fail only afterwards.
            from geocities_rebuild import catalogue_queries as module
            sync=module._sync_directory
            def interrupted_sync(path):
                if marker.exists():
                    raise OSError("receipt directory sync interrupted")
                sync(path)
            with patch.object(module,"_sync_directory",side_effect=interrupted_sync):
                with self.assertRaisesRegex(OSError,"receipt directory sync"):
                    seal_publication_stage(stage,**pins)
            self.assertTrue(marker.exists())
            self.assertFalse(incoming.exists())
            self.assertEqual(recover_publication_seal(stage,**args),receipt)
            dest=base/"published"
            self.assertEqual(publish_sealed_stage(stage,dest,**args),dict(receipt,recovered=False))
            self.assertEqual(verify_publication_stage(dest,**args),receipt)

    def test_two_generation_dependency_bound_publication(self):
        self._two_generation_dependency_bound_publication(1,1)

    def test_mixed_storage_two_generation_dependency_bound_publication(self):
        # Existing v1 inputs -> v2 publication -> v1 publication, and
        # v2 inputs -> v2 publication. Never rewrite a retained store.
        for versions in ((2,1),(2,2),(3,1),(3,2),(2,3),(3,3)):
            with self.subTest(versions=versions):
                self._two_generation_dependency_bound_publication(*versions)

    def _two_generation_dependency_bound_publication(self, first_version, second_version):
        import shutil
        import tarfile
        from io import BytesIO
        from geocities_rebuild.catalogue import file_digest
        from geocities_rebuild.international_pilot import build
        from geocities_rebuild.catalogue_queries import (
            extract_appended_tar_batch, build_append_candidate, reconstruct_append_candidate,
            seal_presentation_inventory, renew_dependency_store, seal_publication_stage,
            verify_publication_stage, recover_publication_seal, publish_sealed_stage)
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            entries=[
                [("index.html",b'<a href="later.html">later</a><a href="new.html">new</a>'
                  b'<img src="logo.gif"><a href="absent.html">absent</a>'),
                 ("style.css",b'p {background:url(third.gif)}'),
                 ("logo.gif",b"old-logo"),("stable.html",b'<a href="#x">local</a>')],
                [("new.html",b'<a href="later.html">later</a><img src="logo.gif">'
                  b'<a href="other-missing.html">other</a>'),
                 ("logo.gif",b"second-logo"),("copy.gif",b"old-logo")]]
            cat1,cat2,dep,opts,_,_,_,_,_=self._extended_regeneration_fixture(base,entries)
            old=base/"old"
            third=base/"sources"/"c.tar.bz2"
            with tarfile.open(third,"w:bz2") as tar:
                for name,data in [
                    ("later.html",b'<img src="logo.gif"><a href="new.html">new</a>'),
                    ("third.gif",b"third"),("logo.gif",b"third-logo"),
                    ("duplicate.gif",b"old-logo")]:
                    info=tarfile.TarInfo("example.com/site/"+name)
                    info.size=len(data)
                    tar.addfile(info,BytesIO(data))
            # Independent existing full-render baseline: clean two-source
            # build, then legacy BZIP2 extension, which rerenders every page.
            # Its base-reuse metrics are not corpus-level summary fields.
            clean=base/"clean-three"
            build(third,clean,file_digest(third),base=base/"expanded")
            clean_cat=base/"clean-three-catalogue"
            build_catalogue(clean,clean_cat)
            def tree(root):
                return {p.relative_to(root).as_posix():p.read_bytes()
                        for p in root.rglob("*") if p.is_file()}
            def audits(directory):
                with CatalogueQueries(directory) as q:
                    return {table:q.db.execute(f"SELECT * FROM {table} ORDER BY {order}").fetchall()
                            for table,order in (("archives","seq"),("occurrences","id"),
                                                ("missing","id"),("affine","seq"))}
            expected_site=tree(clean/"site")
            expected_payloads=tree(clean/"payloads")
            expected_manifest=json.loads((clean/"manifest.json").read_text())
            expected_summary=json.loads((clean/"summary.json").read_text())
            for key in ("reused_base_objects","reused_base_bytes","new_objects",
                        "new_object_bytes","base_reference_resolution_counts"):
                del expected_summary[key]
            expected_audits=audits(clean_cat)
            for path in (clean,clean_cat,base/"expanded",cat2):
                shutil.rmtree(path)
            old_before=tree(old)
            old_binding=dict(expected_manifest_sha256=opts["old_manifest_sha256"],
                             expected_catalogue_sha256=opts["old_catalogue_sha256"])
            initial_inventory=base/"initial-inventory"
            inv=seal_presentation_inventory(old,cat1,initial_inventory,**old_binding)
            old_pins=dict(old_binding,expected_inventory_sha256=inv["inventory_sha256"],
                          expected_dependency_sha256=opts["dependency_sha256"])

            def generation(rec,cat,deps,inventory,pins,archive,label,storage_version):
                stage=base/(label+"-stage")
                stage.mkdir()
                packet=base/(label+"-packet")
                candidate=base/(label+"-candidate")
                binding={k:pins[k] for k in ("expected_manifest_sha256","expected_catalogue_sha256")}
                append=extract_appended_tar_batch([(archive,file_digest(archive))],cat,packet,**binding)
                append_pins=dict(binding,expected_packet_sha256=append["packet_sha256"])
                cand=build_append_candidate(cat,packet,candidate,**append_pins)
                result=reconstruct_append_candidate(rec,cat,deps,inventory,packet,candidate,
                    stage/"reconstruction",**dict(pins,expected_packet_sha256=append["packet_sha256"],
                        expected_candidate_sha256=cand["database_sha256"]))
                final=build_catalogue(stage/"reconstruction",stage/"catalogue")
                renewed_binding=dict(expected_manifest_sha256=result["manifest_sha256"],
                    expected_catalogue_sha256=final["database_sha256"])
                seal=seal_presentation_inventory(stage/"reconstruction",stage/"catalogue",
                    stage/"inventory",**renewed_binding)
                renewed_binding["expected_inventory_sha256"]=seal["inventory_sha256"]
                renewal=renew_dependency_store(stage/"reconstruction",stage/"catalogue",
                    stage/"inventory",stage/"dependencies",storage_version=storage_version,**renewed_binding)
                self.assertEqual(renewal.get("storage_version",1),storage_version)
                self.assertEqual(renewal["protocol"],1)
                renewed_binding["expected_dependency_sha256"]=renewal["database_sha256"]
                publication_pins=dict(renewed_binding,expected_summary_sha256=result["summary_sha256"])
                # Dependency-bearing stages cannot be accepted as legacy
                # protocol 1 or with a pin from a different generation.
                no_dependency=dict(publication_pins)
                del no_dependency["expected_dependency_sha256"]
                with self.assertRaises(ValueError):
                    seal_publication_stage(stage,**no_dependency)
                with self.assertRaises(ValueError):
                    seal_publication_stage(stage,**dict(publication_pins,
                        expected_dependency_sha256=pins["expected_dependency_sha256"]))
                self.assertFalse((stage/"publication.json").exists())
                # Exercise receipt recovery with the newly bound component.
                with patch("os.rename",side_effect=OSError("receipt interrupted")):
                    with self.assertRaises(OSError):
                        seal_publication_stage(stage,**publication_pins)
                receipt=recover_publication_seal(stage,**publication_pins)
                self.assertEqual(json.loads((stage/"publication.json").read_text())["protocol"],2)
                args=dict(publication_pins,expected_publication_sha256=receipt["publication_sha256"])
                dest=base/(label+"-published")
                database=stage/"dependencies"/"dependencies.sqlite3"
                saved=database.read_bytes()
                database.chmod(0o600);database.write_bytes(saved+b"x")
                with self.assertRaises(ValueError):
                    publish_sealed_stage(stage,dest,**args)
                database.write_bytes(saved);database.chmod(0o400)
                self.assertFalse(dest.exists())
                self.assertEqual(verify_publication_stage(stage,**args),receipt)
                self.assertEqual(publish_sealed_stage(stage,dest,**args),dict(receipt,recovered=False))
                self.assertEqual(publish_sealed_stage(stage,dest,**args),dict(receipt,recovered=True))
                self.assertEqual(verify_publication_stage(dest,**args),receipt)
                from geocities_rebuild.catalogue_queries import DependencyQueries
                with DependencyQueries(dest/"dependencies",
                        expected_manifest_sha256=renewed_binding["expected_manifest_sha256"],
                        expected_catalogue_sha256=renewed_binding["expected_catalogue_sha256"],
                        expected_database_sha256=renewal["database_sha256"]) as reader:
                    self.assertEqual(reader.storage_version,storage_version)
                return dest,renewed_binding,result

            first,first_pins,first_result=generation(old,cat1,dep,initial_inventory,old_pins,
                base/"sources"/"b.tar.gz","first",first_version)
            first_before=tree(first)
            first_rows=json.loads((first/"reconstruction"/"manifest.json").read_text())["records"]
            second,second_pins,second_result=generation(first/"reconstruction",first/"catalogue",
                first/"dependencies",first/"inventory",first_pins,third,"second",second_version)
            reconstructed=second/"reconstruction"
            self.assertEqual(tree(reconstructed/"site"),expected_site)
            self.assertEqual(tree(reconstructed/"payloads"),expected_payloads)
            self.assertEqual(json.loads((reconstructed/"manifest.json").read_text()),expected_manifest)
            self.assertEqual(json.loads((reconstructed/"summary.json").read_text()),expected_summary)
            self.assertEqual(audits(second/"catalogue"),expected_audits)
            self.assertEqual(expected_manifest["records"][:len(first_rows)],first_rows)
            self.assertEqual(first_result["members"],7)
            self.assertEqual(second_result["members"],11)
            self.assertNotEqual(first_pins["expected_dependency_sha256"],
                                second_pins["expected_dependency_sha256"])
            self.assertEqual(tree(first),first_before)
            self.assertEqual(tree(old),old_before)
            self.assertEqual(file_digest(cat1/"catalogue.sqlite3"),opts["old_catalogue_sha256"])
            self.assertEqual(file_digest(dep/"dependencies.sqlite3"),opts["dependency_sha256"])

    def test_dependency_bound_publication_sigkill_recovery(self):
        """Actual process death at four deterministic rename boundaries."""
        import shutil
        import signal
        import subprocess
        import sys
        from geocities_rebuild.catalogue import file_digest
        from geocities_rebuild.catalogue_queries import (
            seal_presentation_inventory, renew_dependency_store,
            seal_publication_stage, verify_publication_stage)

        # The child alone is killed, after reaching the exact intercepted
        # boundary. The real rename is executed for after-rename trials.
        # Recovery runs in a separate interpreter without interception.
        child = r"""
import json
import os
from pathlib import Path
import signal
import sys
from geocities_rebuild import catalogue_queries as q

operation, boundary, stage, destination, options = sys.argv[1:]
stage, destination = Path(stage), Path(destination)
pins = json.loads(options)
if boundary != "none":
    original_rename = os.rename
    expected_source = stage / ".publication.incoming" if operation == "seal" else stage
    expected_target = stage / "publication.json" if operation == "seal" else destination
    def interrupted_rename(source, target, *args, **kwargs):
        if (Path(source), Path(target)) != (expected_source, expected_target):
            raise AssertionError("unexpected rename in interrupted operation")
        if boundary == "after":
            original_rename(source, target, *args, **kwargs)
        elif boundary != "before":
            raise AssertionError("unknown boundary")
        print("REACHED:" + operation + ":" + boundary, flush=True)
        os.kill(os.getpid(), signal.SIGKILL)
        raise AssertionError("SIGKILL returned")
    os.rename = interrupted_rename
if operation == "seal":
    result = q.seal_publication_stage(stage, **pins)
elif operation == "recover":
    result = q.recover_publication_seal(stage, **pins)
elif operation == "publish":
    result = q.publish_sealed_stage(stage, destination, **pins)
elif operation == "verify":
    result = q.verify_publication_stage(destination, **pins)
else:
    raise AssertionError("unknown operation")
print(json.dumps(result, sort_keys=True), flush=True)
"""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cat1, cat2, dep, opts, _, _, _, _, _ = self._extended_regeneration_fixture(
                base, [[("index.html", b'<a href="new.html">new</a>')],
                       [("new.html", b'<img src="missing.gif">')]])
            template = base / "template"
            template.mkdir()
            shutil.copytree(base / "expanded", template / "reconstruction")
            shutil.copytree(cat2, template / "catalogue")
            binding = dict(expected_manifest_sha256=opts["expanded_manifest_sha256"],
                           expected_catalogue_sha256=opts["expanded_catalogue_sha256"])
            inv = seal_presentation_inventory(template / "reconstruction",
                template / "catalogue", template / "inventory", **binding)
            binding["expected_inventory_sha256"] = inv["inventory_sha256"]
            renewal = renew_dependency_store(template / "reconstruction",
                template / "catalogue", template / "inventory",
                template / "dependencies", **binding)
            pins = dict(binding, expected_dependency_sha256=renewal["database_sha256"],
                        expected_summary_sha256=file_digest(template / "reconstruction" / "summary.json"))
            # Capture an independent expected receipt from an uninterrupted
            # copy. Receipt paths are relative and file bytes are identical.
            reference = base / "reference"
            shutil.copytree(template, reference)
            receipt = seal_publication_stage(reference, **pins)
            expected = dict(pins, expected_publication_sha256=receipt["publication_sha256"])

            def tree(root):
                return {p.relative_to(root).as_posix(): file_digest(p)
                        for p in root.rglob("*") if p.is_file()}

            original = tree(template)
            baseline = tree(reference)
            repo = Path(__file__).resolve().parents[1]

            def run(operation, boundary, stage, destination, options):
                process = subprocess.run(
                    [sys.executable, "-c", child, operation, boundary, str(stage),
                     str(destination), json.dumps(options, sort_keys=True)],
                    cwd=repo, capture_output=True, text=True, timeout=20)
                if boundary != "none":
                    self.assertEqual(process.returncode, -signal.SIGKILL,
                                     (process.stdout, process.stderr))
                    self.assertEqual(process.stdout.strip(),
                                     "REACHED:" + operation + ":" + boundary)
                    self.assertEqual(process.stderr, "")
                    return
                self.assertEqual(process.returncode, 0, (process.stdout, process.stderr))
                self.assertEqual(process.stderr, "")
                return json.loads(process.stdout)

            for operation in ("seal", "publish"):
                for boundary in ("before", "after"):
                    with self.subTest(operation=operation, boundary=boundary):
                        stage = base / (operation + "-" + boundary + "-stage")
                        dest = base / (operation + "-" + boundary + "-published")
                        shutil.copytree(template if operation == "seal" else reference, stage)
                        run(operation, boundary, stage, dest,
                            pins if operation == "seal" else expected)
                        if operation == "seal":
                            self.assertTrue(stage.exists())
                            self.assertFalse(dest.exists())
                            self.assertEqual((stage / ".publication.incoming").exists(),
                                             boundary == "before")
                            self.assertEqual((stage / "publication.json").exists(),
                                             boundary == "after")
                            # Incoming receipt never constitutes acceptance.
                            if boundary == "before":
                                with self.assertRaises(ValueError):
                                    verify_publication_stage(stage, **expected)
                            self.assertEqual(run("recover", "none", stage, dest, expected), receipt)
                            self.assertEqual(tree(stage), baseline)
                            recovered = False
                        else:
                            self.assertEqual(stage.exists(), boundary == "before")
                            self.assertEqual(dest.exists(), boundary == "after")
                            recovered = boundary == "after"
                        self.assertEqual(run("publish", "none", stage, dest, expected),
                                         dict(receipt, recovered=recovered))
                        self.assertFalse(stage.exists())
                        self.assertEqual(tree(dest), baseline)
                        self.assertEqual(run("verify", "none", stage, dest, expected), receipt)
                        self.assertEqual(run("publish", "none", stage, dest, expected),
                                         dict(receipt, recovered=True))
            self.assertEqual(tree(template), original)
            self.assertEqual(tree(reference), baseline)
            self.assertEqual(file_digest(cat2 / "catalogue.sqlite3"),
                             opts["expanded_catalogue_sha256"])
            self.assertEqual(file_digest(base / "expanded" / "manifest.json"),
                             opts["expanded_manifest_sha256"])

    def test_independent_zip_append_packet_and_reconstruction(self):
        import shutil
        import zipfile
        import warnings
        from geocities_rebuild.catalogue import file_digest, packed
        from geocities_rebuild.catalogue_queries import (
            extract_appended_archive_batch, verify_append_packet, build_append_candidate,
            reconstruct_append_candidate, seal_presentation_inventory, renew_dependency_store)
        from test_zip_stream import fixture as zip_fixture
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            cat1,cat2,dep,opts,_,_,_,_,_=self._extended_regeneration_fixture(base,[
                [("index.html",b'<img src="new.gif"><a href="new.html">new</a>')],
                [("new.gif",b"GIF fixture"),("new.html",b'<p>new</p>')]])
            expected_site={p.relative_to(base/"expanded"/"site").as_posix():p.read_bytes()
                           for p in (base/"expanded"/"site").rglob("*") if p.is_file()}
            shutil.rmtree(base/"expanded");shutil.rmtree(cat2)
            source=base/"sources"/"new.zip"
            source.write_bytes(zip_fixture([
                ("example.com/site/new.gif",b"GIF fixture"),
                ("example.com/site/new.html",b'<p>new</p>'),
                ("example.com/site/empty/",b""),
                ("unindexed",b"raw bytes"),
                ("example.com/site/rawX.gif",b"duplicate"),
                ("example.com/site/rawX.gif",b"duplicate")],
                comment=b"archive comment").replace(b"rawX",b"raw\xff"))
            source_pin=file_digest(source)
            binding=dict(expected_manifest_sha256=opts["old_manifest_sha256"],
                         expected_catalogue_sha256=opts["old_catalogue_sha256"])
            packet=base/"zip-packet"
            receipt=extract_appended_archive_batch([(source,source_pin)],cat1,packet,**binding)
            packet_pins=dict(binding,expected_packet_sha256=receipt["packet_sha256"])
            verified=verify_append_packet(packet,cat1,**packet_pins)
            rows=verified["records"]
            self.assertEqual(receipt["members"],6)
            self.assertEqual(receipt["distinct_payloads"],4)
            self.assertEqual([r["member_ordinal"] for r in rows],list(range(6)))
            self.assertEqual(bytes.fromhex(rows[4]["name_hex"]),b"example.com/site/raw\xff.gif")
            self.assertEqual(rows[4]["sha256"],rows[5]["sha256"])
            self.assertNotIn("sha256",rows[2])
            self.assertNotIn("host",rows[3])
            self.assertIsNone(rows[0]["mtime"])
            self.assertEqual(verified["archives"][0]["zip_stream_bytes"],source.stat().st_size)
            # Reopening rejects repinned false ZIP metadata.
            bad=base/"bad-packet"
            shutil.copytree(packet,bad)
            bad_data=json.loads((bad/"append.json").read_text())
            bad_data["records"][0]["zip_member"]["crc32"]="00000000"
            (bad/"append.json").chmod(0o600)
            (bad/"append.json").write_text(packed(bad_data)+"\n")
            with self.assertRaisesRegex(ValueError,"ZIP header evidence"):
                verify_append_packet(bad,cat1,**dict(packet_pins,
                    expected_packet_sha256=file_digest(bad/"append.json")))
            candidate=base/"candidate"
            cand=build_append_candidate(cat1,packet,candidate,**packet_pins)
            inv=base/"inventory"
            initial=seal_presentation_inventory(base/"old",cat1,inv,**binding)
            output=base/"zip-reconstruction"
            result=reconstruct_append_candidate(base/"old",cat1,dep,inv,packet,candidate,output,
                **dict(packet_pins,expected_candidate_sha256=cand["database_sha256"],
                    expected_inventory_sha256=initial["inventory_sha256"],
                    expected_dependency_sha256=opts["dependency_sha256"]))
            self.assertEqual(result["members"],7)
            # The initial three rendered occurrence paths match the clean
            # TAR fixture. Global index includes the extra ZIP occurrences.
            for name,data in expected_site.items():
                if name!="index.html":
                    self.assertEqual((output/"site"/name).read_bytes(),data)
            for row in rows:
                if "sha256" in row:
                    self.assertEqual(file_digest(output/row["payload"]),row["sha256"])
            final=base/"final"
            db=build_catalogue(output,final)
            renewed_binding=dict(expected_manifest_sha256=result["manifest_sha256"],
                                 expected_catalogue_sha256=db["database_sha256"])
            expanded_inv=seal_presentation_inventory(output,final,base/"expanded-inventory",**renewed_binding)
            renew_dependency_store(output,final,base/"expanded-inventory",base/"renewed",
                **dict(renewed_binding,expected_inventory_sha256=expanded_inv["inventory_sha256"]))
            # Invalid ZIP features/path/CRC fail before a completion marker.
            for i,raw in enumerate((zip_fixture([("../escape",b"x")]),
                    zip_fixture([("example.com/site/x",b"payload")],compression=zipfile.ZIP_STORED)
                    .replace(b"payload",b"PAYLOAD"))):
                invalid=base/"sources"/("invalid-"+str(i)+".zip")
                invalid.write_bytes(raw)
                target=base/("invalid-"+str(i))
                with self.assertRaises(ValueError):
                    extract_appended_archive_batch([(invalid,file_digest(invalid))],cat1,target,**binding)
                self.assertFalse((target/"append.json").exists())
            self.assertEqual(file_digest(source),source_pin)
            self.assertEqual(file_digest(cat1/"catalogue.sqlite3"),opts["old_catalogue_sha256"])

    def test_synthetic_7z_mixed_append_and_renewal(self):
        import lzma
        import struct
        import zlib
        import shutil
        from geocities_rebuild.catalogue import file_digest, packed
        from geocities_rebuild.catalogue_queries import (
            extract_appended_archive_batch, verify_append_packet, build_append_candidate,
            reconstruct_append_candidate, seal_presentation_inventory, renew_dependency_store,
            seal_publication_stage, publish_sealed_stage)
        from test_zip_stream import fixture as zip_fixture
        # Independent fixture construction. Plain 7z headers, solid and
        # non-solid LZMA2, Copy, exact per-stream CRC and original UTF-16.
        def sevenzip(names,payloads,*,solid,copy=False,bad_crc=False):
            def number(x):
                if x<128:
                    return bytes([x])
                raise AssertionError("fixture number too large")
            groups=[b"".join(payloads)] if solid else payloads
            compressed=groups if copy else [lzma.compress(g,format=lzma.FORMAT_RAW,
                filters=[dict(id=lzma.FILTER_LZMA2,dict_size=4096)]) for g in groups]
            h=b"\x01\x04\x06\x00"+number(len(groups))+b"\x09"
            h+=b"".join(number(len(g)) for g in compressed)
            h+=b"\x00\x07\x0b"+number(len(groups))+b"\x00"
            h+=(b"\x01\x01\x00" if copy else b"\x01\x21\x21\x01\x00")*len(groups)
            h+=b"\x0c"+b"".join(number(len(g)) for g in groups)+b"\x00\x08"
            if solid:
                h+=b"\x0d"+number(len(payloads))+b"\x09"
                h+=b"".join(number(len(g)) for g in payloads[:-1])
            h+=b"\x0a\x01"+b"".join(struct.pack("<I",zlib.crc32(g)^(1 if bad_crc else 0))
                                      for g in payloads)+b"\x00\x00\x05"+number(len(names))
            raw=b"\x00"+b"".join(n.encode("utf-16le")+b"\0\0" for n in names)
            h+=b"\x11"+number(len(raw))+raw+b"\x00\x00"
            body=b"".join(compressed)
            tail=struct.pack("<QQI",len(body),len(h),zlib.crc32(h))
            return b"7z\xbc\xaf\x27\x1c\x00\x04"+struct.pack("<I",zlib.crc32(tail))+tail+body+h
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            cat1,cat2,dep,opts,_,_,_,_,_=self._extended_regeneration_fixture(base,[
                [("index.html",b'<img src="a.gif"><img src="b.gif"><img src="c.gif">')],
                [("a.gif",b"tar")]])
            shutil.rmtree(base/"expanded");shutil.rmtree(cat2)
            src=base/"sources"
            zip_path=src/"append.zip"
            zip_path.write_bytes(zip_fixture([("example.com/site/b.gif",b"zip")]))
            for label,solid,copy in (("solid",True,False),("non-solid",False,False),("copy",True,True)):
                with self.subTest(label=label):
                    seven=src/(label+".7z")
                    names=["example.com/site/c.gif","example.com/site/é.gif"]
                    payloads=[b"seven",b"tar"]
                    seven.write_bytes(sevenzip(names,payloads,solid=solid,copy=copy))
                    binding=dict(expected_manifest_sha256=opts["old_manifest_sha256"],
                                 expected_catalogue_sha256=opts["old_catalogue_sha256"])
                    batch=[(p,file_digest(p)) for p in (src/"b.tar.gz",zip_path,seven)]
                    refused=base/(label+"-refused")
                    with self.assertRaisesRegex(ValueError,"Unsupported appended archive"):
                        extract_appended_archive_batch(batch,cat1,refused,**binding)
                    self.assertFalse(refused.exists())
                    packet=base/(label+"-packet")
                    receipt=extract_appended_archive_batch(batch,cat1,packet,
                        **binding,allow_synthetic_7z=True)
                    pp=dict(binding,expected_packet_sha256=receipt["packet_sha256"])
                    obj=verify_append_packet(packet,cat1,**pp)
                    self.assertEqual(receipt["members"],4)
                    self.assertEqual(receipt["distinct_payloads"],3)
                    self.assertEqual([r["member_ordinal"] for r in obj["records"]],[0,0,0,1])
                    for row,name,payload in zip(obj["records"][2:],names,payloads):
                        self.assertEqual(row["sevenzip_member"]["raw_utf16le_hex"],name.encode("utf-16le").hex())
                        self.assertEqual((packet/row["payload"]).read_bytes(),payload)
                        self.assertIsNone(row["mtime"])
                    # Repinning cannot hide a changed header projection or payload CRC.
                    bad=base/(label+"-bad")
                    shutil.copytree(packet,bad)
                    bad_data=json.loads((bad/"append.json").read_text())
                    bad_data["records"][-1]["sevenzip_member"]["crc32"]^=1
                    (bad/"append.json").chmod(0o600)
                    (bad/"append.json").write_text(packed(bad_data)+"\n")
                    with self.assertRaisesRegex(ValueError,"7z occurrence projection"):
                        verify_append_packet(bad,cat1,**dict(pp,
                            expected_packet_sha256=file_digest(bad/"append.json")))
                    if label!="solid":
                        continue
                    candidate=base/"candidate"
                    cand=build_append_candidate(cat1,packet,candidate,**pp)
                    initial=seal_presentation_inventory(base/"old",cat1,base/"inventory",**binding)
                    stage=base/"stage";stage.mkdir()
                    result=reconstruct_append_candidate(base/"old",cat1,dep,base/"inventory",
                        packet,candidate,stage/"reconstruction",**dict(pp,
                            expected_candidate_sha256=cand["database_sha256"],
                            expected_inventory_sha256=initial["inventory_sha256"],
                            expected_dependency_sha256=opts["dependency_sha256"]))
                    self.assertEqual(result["members"],5)
                    self.assertEqual(result["missing"],[])
                    html=(stage/"reconstruction"/"site"/"r/0/page.html").read_text()
                    for oid in (1,2,3):
                        self.assertIn("../"+str(oid)+"/asset.gif",html)
                    final=build_catalogue(stage/"reconstruction",stage/"catalogue")
                    pins=dict(expected_manifest_sha256=result["manifest_sha256"],
                              expected_catalogue_sha256=final["database_sha256"])
                    inv=seal_presentation_inventory(stage/"reconstruction",stage/"catalogue",
                                                    stage/"inventory",**pins)
                    pins["expected_inventory_sha256"]=inv["inventory_sha256"]
                    renewed=renew_dependency_store(stage/"reconstruction",stage/"catalogue",
                        stage/"inventory",stage/"dependencies",**pins)
                    pins.update(expected_dependency_sha256=renewed["database_sha256"],
                                expected_summary_sha256=result["summary_sha256"])
                    pub=seal_publication_stage(stage,**pins)
                    publish_sealed_stage(stage,base/"published",
                        **dict(pins,expected_publication_sha256=pub["publication_sha256"]))
                    self.assertEqual(file_digest(cat1/"catalogue.sqlite3"),opts["old_catalogue_sha256"])
            bad_source=src/"crc.7z"
            bad_source.write_bytes(sevenzip(["example.com/site/x"],[b"x"],solid=False,bad_crc=True))
            with self.assertRaisesRegex(ValueError,"7z member CRC"):
                extract_appended_archive_batch([(bad_source,file_digest(bad_source))],cat1,
                    base/"crc-failed",**binding,allow_synthetic_7z=True)
            self.assertFalse((base/"crc-failed"/"append.json").exists())

    def test_single_inventory_scan_per_integration_and_publication_gate(self):
        from geocities_rebuild import catalogue_queries as cq
        from geocities_rebuild.catalogue import file_digest
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            cat1,cat2,dep,opts,_,_,_,_,_=self._extended_regeneration_fixture(base,[
                [("index.html",b'<img src="new.gif">'),("stable.html",b"stable")],
                [("new.gif",b"new asset")]])
            binding=dict(expected_manifest_sha256=opts["old_manifest_sha256"],
                         expected_catalogue_sha256=opts["old_catalogue_sha256"])
            initial=cq.seal_presentation_inventory(base/"old",cat1,base/"old-inventory",**binding)
            packet,candidate=base/"packet",base/"candidate"
            source=base/"sources"/"b.tar.gz"
            append=cq.extract_appended_archive_batch([(source,file_digest(source))],cat1,packet,**binding)
            packet_pins=dict(binding,expected_packet_sha256=append["packet_sha256"])
            cand=cq.build_append_candidate(cat1,packet,candidate,**packet_pins)
            stage=base/"stage";stage.mkdir()
            args=dict(packet_pins,expected_candidate_sha256=cand["database_sha256"],
                      expected_dependency_sha256=opts["dependency_sha256"],
                      expected_inventory_sha256=initial["inventory_sha256"])
            def integrate(output,**options):
                return cq.reconstruct_append_candidate(base/"old",cat1,dep,base/"old-inventory",
                    packet,candidate,output,**args,**options)
            with patch.object(cq,"_presentation_snapshot",wraps=cq._presentation_snapshot) as scan:
                result=integrate(stage/"reconstruction")
                self.assertEqual(scan.call_count,1)
            self.assertEqual(result["missing"],[])
            original=base/"old"/"site"/"r/0/page.html"
            good=original.read_bytes()
            original.write_bytes(good+b"tampered")
            with self.assertRaisesRegex(ValueError,"Presentation inventory"):
                integrate(base/"rejected")
            self.assertFalse((base/"rejected").exists())
            original.write_bytes(good)
            final=build_catalogue(stage/"reconstruction",stage/"catalogue")
            pins=dict(expected_manifest_sha256=result["manifest_sha256"],
                      expected_catalogue_sha256=final["database_sha256"])
            inv=cq.seal_presentation_inventory(stage/"reconstruction",stage/"catalogue",
                                               stage/"inventory",**pins)
            pins["expected_inventory_sha256"]=inv["inventory_sha256"]
            with patch.object(cq,"_presentation_snapshot",wraps=cq._presentation_snapshot) as scan:
                renewal=cq.renew_dependency_store(stage/"reconstruction",stage/"catalogue",
                    stage/"inventory",stage/"dependencies",**pins)
                self.assertEqual(scan.call_count,1)
            original=stage/"reconstruction"/"site"/"r/0/page.html"
            good=original.read_bytes()
            original.write_bytes(good+b"tampered before renewal")
            with self.assertRaisesRegex(ValueError,"Presentation inventory"):
                cq.renew_dependency_store(stage/"reconstruction",stage/"catalogue",
                    stage/"inventory",base/"bad-renewal",**pins)
            self.assertFalse((base/"bad-renewal").exists())
            self.assertEqual(list(base.glob(".dependency-renewal-*")),[])
            original.write_bytes(good)
            pins.update(expected_dependency_sha256=renewal["database_sha256"],
                        expected_summary_sha256=result["summary_sha256"])
            with patch.object(cq,"_presentation_snapshot",wraps=cq._presentation_snapshot) as scan:
                receipt=cq.seal_publication_stage(stage,**pins)
                self.assertEqual(scan.call_count,1)
            publication=dict(pins,expected_publication_sha256=receipt["publication_sha256"])
            with patch.object(cq,"_presentation_snapshot",wraps=cq._presentation_snapshot) as scan:
                cq.verify_publication_stage(stage,**publication)
                self.assertEqual(scan.call_count,1)
            # A new operation must perform a fresh inventory scan; no trust
            # in process-local cached observations or in the old receipt.
            original=stage/"reconstruction"/"site"/"r/0/page.html"
            good=original.read_bytes()
            original.write_bytes(good+b"tampered after sealing")
            with self.assertRaises(ValueError):
                cq.publish_sealed_stage(stage,base/"published",**publication)
            self.assertFalse((base/"published").exists())
            original.write_bytes(good)
            with patch.object(cq,"_presentation_snapshot",wraps=cq._presentation_snapshot) as scan:
                cq.publish_sealed_stage(stage,base/"published",**publication)
                self.assertEqual(scan.call_count,1)
                cq.publish_sealed_stage(stage,base/"published",**publication)
                self.assertEqual(scan.call_count,2)

    def test_large_probe_union_bounded_work_and_global_pagination(self):
        from geocities_rebuild import catalogue_queries as cq
        from geocities_rebuild.catalogue import file_digest
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            # 160 exact plus folded probes exceed the previous 256 cap.
            # Repeated targets and mixed case exercise duplicate postings.
            names=[f"image-{i:03d}.gif" for i in range(160)]
            old=[("index.html",("".join(f'<img src="{n}"><img src="{n.upper()}">' for n in names)
                +'<img src="still-missing.gif"><a href="#local">local</a>').encode())]
            new=[(n, f"fixture {i}".encode()) for i,n in enumerate(names)]
            cat1,cat2,dep,opts,_,_,_,_,_=self._extended_regeneration_fixture(base,[old,new])
            with cq.SelectivePlan(cat1,cat2,dep,**opts) as plan:
                self.assertEqual(len(plan.probes),320)
                calls=[]
                plan.dependencies.db.set_trace_callback(
                    lambda sql: calls.append(sql) if "SELECT ref_id FROM probes" in sql else None)
                ids=[];cursor=0
                while cursor is not None:
                    page=plan.impact_page(after=cursor,limit=7)
                    ids.extend(row["id"] for row in page["rows"])
                    self.assertTrue(all(row["changed"] for row in page["rows"]))
                    cursor=page["next_after"]
                self.assertEqual(ids,list(range(1,321)))
                self.assertEqual(len(calls),320)
                self.assertEqual(plan.impact_page(after=999,limit=1)["rows"],[])
                self.assertEqual(len(calls),320)
                projected=list(plan.retained_projection())
                self.assertEqual(sum(row["impacted"] for row in projected),320)
                self.assertEqual(len(calls),320)
            with patch.object(cq,"MAX_PLAN_POSTINGS",1):
                with cq.SelectivePlan(cat1,cat2,dep,**opts) as plan:
                    with self.assertRaisesRegex(cq.CandidateLimit,"posting work"):
                        plan.impact_page(limit=1)
                    self.assertIsNone(plan._impact_ids)
            # Candidate-only adapter uses the same plan-local union.
            binding=dict(expected_manifest_sha256=opts["old_manifest_sha256"],
                         expected_catalogue_sha256=opts["old_catalogue_sha256"])
            source=base/"sources"/"b.tar.gz"
            packet=base/"packet"; candidate=base/"candidate"
            receipt=cq.extract_appended_archive_batch([(source,file_digest(source))],cat1,packet,**binding)
            pp=dict(binding,expected_packet_sha256=receipt["packet_sha256"])
            cand=cq.build_append_candidate(cat1,packet,candidate,**pp)
            with cq.CandidateSelectivePlan(cat1,candidate,dep,
                old_manifest_sha256=opts["old_manifest_sha256"],
                old_catalogue_sha256=opts["old_catalogue_sha256"],
                packet_sha256=receipt["packet_sha256"],
                candidate_sha256=cand["database_sha256"],
                dependency_sha256=opts["dependency_sha256"]) as plan:
                self.assertEqual([row["id"] for row in plan.impact_page(after=310,limit=20)["rows"]],
                                 list(range(311,321)))
                self.assertIsNone(plan.impact_page(after=310,limit=20)["next_after"])
            self.assertEqual(file_digest(cat1/"catalogue.sqlite3"),opts["old_catalogue_sha256"])
            self.assertEqual(file_digest(dep/"dependencies.sqlite3"),opts["dependency_sha256"])

    def test_streamed_integration_manifest_exact_bytes_and_budget_cleanup(self):
        from geocities_rebuild import catalogue_queries as cq
        from geocities_rebuild.catalogue import file_digest
        from hashlib import sha256
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            archives=[dict(sha256="a"*64,entries=3)]
            rows=[dict(id=i,name="é-"+str(i),raw="\\udcff") for i in range(3)]
            missing=[dict(id=1,source="example",target="a")]
            affine=[dict(source_id=0,target_id=1)]
            counts={"exact":1,"missing":1}
            expected=dict(payload_layout="sha256-v1",archives=archives,
                regular_payload_bytes=42,stored_payload_bytes=21,records=rows,
                missing=missing,source_affine=affine,resolution_counts=counts)
            data=(json.dumps(expected,ensure_ascii=True,separators=(",",":"),
                             allow_nan=False)+"\n").encode("ascii")
            def write():
                return cq._write_integration_manifest(base,archives=iter(archives),
                    records=(row for row in rows),payload_bytes=42,stored_bytes=21,
                    missing=iter(missing),affine=iter(affine),resolution_counts=counts)
            with patch.object(cq,"MAX_INTEGRATION_MANIFEST_BYTES",len(data)-1):
                with self.assertRaisesRegex(cq.CandidateLimit,"manifest byte budget"):
                    write()
            self.assertEqual(list(base.iterdir()),[])
            with patch.object(cq,"MAX_INTEGRATION_MANIFEST_BYTES",len(data)):
                digest=write()
            self.assertEqual((base/"manifest.json").read_bytes(),data)
            self.assertEqual(digest,sha256(data).hexdigest())
            self.assertEqual(digest,file_digest(base/"manifest.json"))
            with self.assertRaises(FileExistsError):
                write()
            self.assertEqual(list(base.iterdir()),[base/"manifest.json"])
            self.assertEqual((base/"manifest.json").read_bytes(),data)

    def test_disk_audit_spool_streamed_report_and_count_only_integration(self):
        from geocities_rebuild import catalogue_queries as cq
        from geocities_rebuild.catalogue import file_digest
        from tempfile import TemporaryFile
        from geocities_rebuild.international_pilot import page
        from html import escape
        with TemporaryFile(mode="w+b") as f:
            used=0
            def charge(n):
                nonlocal used
                used+=n
                if used>4096:
                    raise cq.CandidateLimit("test audit cap")
            rows=cq._AuditSpool(f,charge)
            row=dict(id=1,source="http://example.com/é",target="a<&",role="href")
            rows.append(row)
            self.assertEqual(list(rows),[row])
            self.assertEqual(list(rows),[row])
            expected=page("Missing resources",
                '<h1>Missing or unavailable references</h1><p><a href="index.html">Directory</a>. No live fallback.</p><ol>'+
                '<li id="m1">%s - %s (href)</li>'%(escape(row["source"]),escape(row["target"]))+
                '</ol>').encode("utf-8")
            self.assertEqual(b"".join(cq._missing_report_chunks(rows)),expected)
            with self.assertRaisesRegex(cq.CandidateLimit,"test audit cap"):
                rows.append(dict(id=2,target="x"*4096))
            self.assertEqual(len(rows),1)
            self.assertEqual(list(rows),[row])
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            cat1,cat2,dep,opts,_,_,_,_,_=self._extended_regeneration_fixture(base,[
                [("index.html",b'<a href="absent.html">missing</a><img src="old.gif"><img src="new.gif">'),
                 ("old.gif",b"old")],
                [("new.gif",b"new"),("added.html",b'<a href="another.html">missing</a>')]])
            binding=dict(expected_manifest_sha256=opts["old_manifest_sha256"],
                         expected_catalogue_sha256=opts["old_catalogue_sha256"])
            inv=cq.seal_presentation_inventory(base/"old",cat1,base/"inventory",**binding)
            source=base/"sources"/"b.tar.gz"
            packet,candidate=base/"packet",base/"candidate"
            receipt=cq.extract_appended_archive_batch([(source,file_digest(source))],cat1,packet,**binding)
            pp=dict(binding,expected_packet_sha256=receipt["packet_sha256"])
            cand=cq.build_append_candidate(cat1,packet,candidate,**pp)
            args=dict(pp,expected_candidate_sha256=cand["database_sha256"],
                      expected_dependency_sha256=opts["dependency_sha256"],
                      expected_inventory_sha256=inv["inventory_sha256"])
            def build(output,**options):
                return cq.reconstruct_append_candidate(base/"old",cat1,dep,base/"inventory",
                    packet,candidate,output,**args,**options)
            legacy=build(base/"legacy")
            streamed=build(base/"streamed",return_audit_rows=False)
            self.assertEqual(streamed["missing_count"],len(legacy["missing"]))
            self.assertEqual(streamed["source_affine_count"],len(legacy["source_affine"]))
            self.assertEqual(streamed["missing_count"],2)
            self.assertNotIn("missing",streamed)
            self.assertNotIn("source_affine",streamed)
            def tree(root):
                return {p.relative_to(root).as_posix():file_digest(p)
                        for p in root.rglob("*") if p.is_file()}
            self.assertEqual(tree(base/"legacy"),tree(base/"streamed"))
            self.assertEqual(tree(base/"streamed"/"site"),tree(base/"expanded"/"site"))
            expected=json.loads((base/"expanded"/"manifest.json").read_text())
            actual=json.loads((base/"streamed"/"manifest.json").read_text())
            self.assertEqual(actual,expected)
            self.assertEqual(set(p.name for p in (base/"streamed").iterdir()),
                             {"site","payloads","manifest.json","summary.json"})
            final=build_catalogue(base/"streamed",base/"final")
            pins=dict(expected_manifest_sha256=streamed["manifest_sha256"],
                      expected_catalogue_sha256=final["database_sha256"])
            sealed=cq.seal_presentation_inventory(base/"streamed",base/"final",base/"new-inv",**pins)
            cq.renew_dependency_store(base/"streamed",base/"final",base/"new-inv",base/"renewed",
                **dict(pins,expected_inventory_sha256=sealed["inventory_sha256"]))

    def test_streamed_directory_report_order_and_membership(self):
        from geocities_rebuild import catalogue_queries as cq
        from geocities_rebuild.international_pilot import page
        from contextlib import closing
        from collections import defaultdict
        from html import escape
        import re
        import sqlite3
        # Raw non-UTF8 site bytes, index preference, duplicate URL identity
        # ties, Unicode ordering and skipped sources.
        fixtures=[
            ("b.example",b"/site/z.html","http://b.example/site/z.html",False,"page.html"),
            ("a.example",b"/\xff/z.html","http://a.example/%FF/z.html",False,"page.html"),
            ("a.example",b"/a/z.html","http://a.example/a/z.html",False,"page.html"),
            ("a.example",b"/a/index.html","http://a.example/a/index.html",False,"page.html"),
            ("a.example",b"/a/INDEX.HTM","http://a.example/a/INDEX.HTM?x",False,"page.html"),
            ("a.example",b"/a/index.html","http://a.example/a/index.html",False,"page.html"),
            ("a.example",b"/a/skip.html","http://a.example/a/skip.html",True,"page.html"),
            ("a.example",b"/a/a.css","http://a.example/a/a.css",False,"style.css"),
            ("a.example",b"/a/extra.html","http://a.example/a/é<&.html",False,"page.html"),
            ("a.example",b"/alone.html","http://a.example/alone.html",False,"page.html"),
        ]
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE TABLE occurrences(id INTEGER PRIMARY KEY,host TEXT,path BLOB,presentation TEXT,raw TEXT)")
            groups=defaultdict(list)
            for oid,(host,path,url,skipped,name) in enumerate(fixtures):
                presentation=f"r/{oid}/{name}"
                row=dict(id=oid,url=url,host=host,path_hex=path.hex(),presentation=presentation)
                if skipped:
                    row["presentation_skipped"]="text size limit"
                db.execute("INSERT INTO occurrences VALUES (?,?,?,?,?)",
                           (oid,host,path,presentation,json.dumps(row)))
                if not skipped and name=="page.html":
                    groups[host,path.split(b"/")[1]].append(row)
            count=sum(map(len,groups.values()))
            body='<h1>GeoCities - Private Archive Pilot</h1><p>Original bytes retained by SHA-256 with separate occurrence records. Capture dates unknown.</p><p><a href="missing.html">Missing resources</a></p>'
            for (host,key),rows in sorted(groups.items()):
                body+="<h2>"+escape(host+"/"+key.decode("utf-8","replace"))+"</h2><ul>"
                for row in sorted(rows,key=lambda r:(not bool(re.search(r"/index\.html?(?:\?|$)",r["url"],re.I)),r["url"],r["id"])):
                    body+='<li><a href="'+row["presentation"]+'">'+escape(row["url"])+"</a></li>"
                body+="</ul>"
            chunks=list(cq._directory_report_chunks(db,count))
            self.assertEqual(b"".join(chunks),page("GeoCities private directory",body).encode("utf-8"))
            self.assertGreater(len(chunks),count)
            for wrong in (count-1,count+1):
                with self.assertRaisesRegex(ValueError,"Directory page membership"):
                    list(cq._directory_report_chunks(db,wrong))
            db.execute("DELETE FROM occurrences")
            self.assertEqual(b"".join(cq._directory_report_chunks(db,0)),
                page("GeoCities private directory",body.split("<h2>")[0]).encode("utf-8"))

    def test_bounded_source_spool_reset_and_renewal_refusal(self):
        from geocities_rebuild import catalogue_queries as cq
        from geocities_rebuild.catalogue import file_digest
        from tempfile import TemporaryFile
        with TemporaryFile(mode="w+b") as f:
            spool=cq._SourceSpool(f)
            first=dict(ordinal=1,target="example",requires_render=False)
            second=dict(ordinal=2,target="elsewhere",requires_render=True)
            spool.append(first)
            limit=spool.bytes
            with patch.object(cq,"MAX_SOURCE_SPOOL_BYTES",limit):
                with self.assertRaisesRegex(cq.CandidateLimit,"Per-source scratch"):
                    spool.append(second)
                self.assertEqual(spool.bytes,limit)
                self.assertEqual(list(spool),[first])
            spool.reset()
            self.assertEqual(spool.bytes,0)
            self.assertEqual(len(spool),0)
            self.assertEqual(list(spool),[])
            spool.append(second)
            self.assertEqual(list(spool),[second])
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            cat1,cat2,dep,opts,_,_,_,_,_=self._extended_regeneration_fixture(base,[
                [("index.html",b'<a href="absent.html">missing</a><img src="new.gif">'*20),
                 ("stable.html",b'<a href="#local">local</a>')],
                [("new.gif",b"new")]])
            binding=dict(expected_manifest_sha256=opts["old_manifest_sha256"],
                         expected_catalogue_sha256=opts["old_catalogue_sha256"])
            inv=cq.seal_presentation_inventory(base/"old",cat1,base/"inventory",**binding)
            source=base/"sources"/"b.tar.gz"
            packet,candidate=base/"packet",base/"candidate"
            receipt=cq.extract_appended_archive_batch([(source,file_digest(source))],cat1,packet,**binding)
            pp=dict(binding,expected_packet_sha256=receipt["packet_sha256"])
            cand=cq.build_append_candidate(cat1,packet,candidate,**pp)
            args=dict(pp,expected_candidate_sha256=cand["database_sha256"],
                      expected_dependency_sha256=opts["dependency_sha256"],
                      expected_inventory_sha256=inv["inventory_sha256"])
            def integrate(output):
                return cq.reconstruct_append_candidate(base/"old",cat1,dep,base/"inventory",
                    packet,candidate,output,**args,return_audit_rows=False)
            with patch.object(cq,"MAX_SOURCE_SPOOL_BYTES",1):
                with self.assertRaisesRegex(cq.CandidateLimit,"Per-source scratch"):
                    integrate(base/"limited")
            self.assertFalse((base/"limited"/"summary.json").exists())
            result=integrate(base/"streamed")
            self.assertEqual(result["missing_count"],20)
            self.assertEqual(result["operations"]["regenerated_text"],1)
            self.assertEqual(result["operations"]["copied_text"],1)
            expected=json.loads((base/"expanded"/"manifest.json").read_text())
            actual=json.loads((base/"streamed"/"manifest.json").read_text())
            self.assertEqual(actual,expected)
            final=build_catalogue(base/"streamed",base/"final")
            pins=dict(expected_manifest_sha256=result["manifest_sha256"],
                      expected_catalogue_sha256=final["database_sha256"])
            sealed=cq.seal_presentation_inventory(base/"streamed",base/"final",base/"new-inv",**pins)
            pins["expected_inventory_sha256"]=sealed["inventory_sha256"]
            with patch.object(cq,"MAX_SOURCE_SPOOL_BYTES",1):
                with self.assertRaisesRegex(cq.CandidateLimit,"Per-source scratch"):
                    cq.renew_dependency_store(base/"streamed",base/"final",base/"new-inv",
                        base/"limited-renewal",**pins)
            self.assertFalse((base/"limited-renewal").exists())
            renewed=cq.renew_dependency_store(base/"streamed",base/"final",base/"new-inv",
                base/"renewed",**pins)
            self.assertEqual(renewed["references"],41)

    def test_streamed_inventory_legacy_bytes_topology_and_chunk_budget(self):
        from geocities_rebuild import catalogue_queries as cq
        from geocities_rebuild.catalogue import packed, file_digest
        from hashlib import sha256
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            cat1,cat2,dep,opts,pins,_,_,_,_=self._extended_regeneration_fixture(base,[
                [("index.html",b'<img src="large.gif">'),
                 ("large.gif",b"GIF89a"+b"x"*(2*1024**2)),
                 ("another.html",b"<p>another</p>")],
                [("new.html",b"<p>new</p>")]])
            root=base/"old"
            binding=dict(expected_manifest_sha256=opts["old_manifest_sha256"],
                         expected_catalogue_sha256=opts["old_catalogue_sha256"])
            manifest=json.loads((root/"manifest.json").read_text())
            identities={row["presentation"]:cq.occurrence_identity(row["archive_sha256"],
                row["member_ordinal"]) for row in manifest["records"] if "presentation" in row}
            rows=[]
            for p in sorted((root/"site").rglob("*")):
                if p.is_file():
                    name=p.relative_to(root/"site").as_posix()
                    rows.append(dict(path=name,identity=identities.get(name),
                        bytes=p.stat().st_size,sha256=file_digest(p)))
            expected=dict(protocol=1,manifest_sha256=binding["expected_manifest_sha256"],
                catalogue_sha256=binding["expected_catalogue_sha256"],
                files=rows,total_bytes=sum(row["bytes"] for row in rows))
            data=(packed(expected)+"\n").encode("ascii")
            receipt=cq.seal_presentation_inventory(root,cat1,base/"inventory",**binding)
            self.assertEqual((base/"inventory"/"inventory.json").read_bytes(),data)
            self.assertEqual(receipt["inventory_sha256"],sha256(data).hexdigest())
            options=dict(binding,expected_inventory_sha256=receipt["inventory_sha256"])
            self.assertEqual(cq.verify_presentation_inventory(root,cat1,base/"inventory",**options),pins)
            large=root/"site"/"r/1/asset.gif"
            n,digest=cq._bounded_file_digest(large,large.stat().st_size,"limit")
            self.assertEqual((n,digest),(large.stat().st_size,file_digest(large)))
            with self.assertRaisesRegex(cq.CandidateLimit,"limit"):
                cq._bounded_file_digest(large,n-1,"limit")
            for extra in (root/"site"/"r"/"extra",root/"site"/"r"/"1"/"extra"):
                if extra.parent.name=="r":
                    extra.mkdir()
                    (extra/"asset.gif").write_bytes(b"extra")
                else:
                    extra.write_bytes(b"extra")
                with self.assertRaisesRegex(ValueError,"Unexpected"):
                    cq.verify_presentation_inventory(root,cat1,base/"inventory",**options)
                if extra.is_dir():
                    (extra/"asset.gif").unlink()
                    extra.rmdir()
                else:
                    extra.unlink()
            with patch.object(cq,"MAX_PRESENTATION_INVENTORY",len(data)-1):
                with self.assertRaises(cq.CandidateLimit):
                    cq.seal_presentation_inventory(root,cat1,base/"refused",**binding)
            self.assertFalse((base/"refused").exists())
            self.assertFalse(list(base.glob(".inventory-*")))

    def test_streamed_publication_receipt_legacy_order_and_budget(self):
        import os
        import shutil
        from hashlib import sha256
        from geocities_rebuild import catalogue_queries as cq
        from geocities_rebuild.catalogue import packed,file_digest
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            ordered=base/"ordering";ordered.mkdir()
            (ordered/"a").mkdir()
            (ordered/"a"/"child").write_bytes(b"x")
            (ordered/"a!").write_bytes(b"y")
            (ordered/"a0").mkdir()
            (ordered/"a0"/"child").write_bytes(b"z")
            (ordered/"publication.json").write_bytes(b"ignored")
            expected_paths=["a","a!","a/child","a0","a0/child"]
            self.assertEqual([r["path"] for r in cq._publication_snapshot(ordered)],expected_paths)
            with patch.object(cq,"MAX_PUBLICATION_FILES",4):
                with self.assertRaises(cq.CandidateLimit):
                    list(cq._publication_snapshot(ordered))
            os.link(ordered/"a!",ordered/"link")
            with self.assertRaisesRegex(ValueError,"hardlink"):
                list(cq._publication_snapshot(ordered))
            (ordered/"link").unlink()
            (ordered/"link").symlink_to(ordered/"a!")
            with self.assertRaisesRegex(ValueError,"symlink"):
                list(cq._publication_snapshot(ordered))

            cat1,cat2,dep,opts,_,_,_,_,_=self._extended_regeneration_fixture(base,[
                [("index.html",b'<img src="new.gif">')],[("new.gif",b"new")]])
            stage=base/"stage";stage.mkdir()
            shutil.copytree(base/"expanded",stage/"reconstruction")
            shutil.copytree(cat2,stage/"catalogue")
            rec=stage/"reconstruction"
            binding=dict(expected_manifest_sha256=opts["expanded_manifest_sha256"],
                         expected_catalogue_sha256=opts["expanded_catalogue_sha256"])
            inventory=cq.seal_presentation_inventory(rec,stage/"catalogue",stage/"inventory",**binding)
            binding["expected_inventory_sha256"]=inventory["inventory_sha256"]
            pins=dict(binding,expected_summary_sha256=file_digest(rec/"summary.json"))
            for protocol in (1,2):
                if protocol==2:
                    renewal=cq.renew_dependency_store(rec,stage/"catalogue",stage/"inventory",
                        stage/"dependencies",**binding)
                    pins["expected_dependency_sha256"]=renewal["database_sha256"]
                rows=[]
                for path in sorted(stage.rglob("*"),key=lambda p:p.relative_to(stage).as_posix()):
                    rel=path.relative_to(stage).as_posix()
                    row=dict(path=rel,kind="directory" if path.is_dir() else "file")
                    if path.is_file():
                        row.update(bytes=path.stat().st_size,sha256=file_digest(path))
                    rows.append(row)
                expected=(packed(dict(protocol=protocol,kind="synthetic-publication",
                    binding={k.removeprefix("expected_"):v for k,v in pins.items()},
                    entries=rows))+"\n").encode("ascii")
                with patch.object(cq,"MAX_PUBLICATION_SEAL",len(expected)-1):
                    with self.assertRaises(cq.CandidateLimit):
                        cq.seal_publication_stage(stage,**pins)
                self.assertFalse((stage/"publication.json").exists())
                self.assertFalse((stage/".publication.incoming").exists())
                with patch.object(cq,"MAX_PUBLICATION_SEAL",len(expected)):
                    receipt=cq.seal_publication_stage(stage,**pins)
                marker=stage/"publication.json"
                self.assertEqual(marker.read_bytes(),expected)
                self.assertEqual(receipt["publication_sha256"],sha256(expected).hexdigest())
                self.assertEqual(receipt["entries"],len(rows))
                args=dict(pins,expected_publication_sha256=receipt["publication_sha256"])
                self.assertEqual(cq.verify_publication_stage(stage,**args),receipt)
                self.assertEqual(cq.recover_publication_seal(stage,**args),receipt)
                marker.unlink()

    def test_independent_global_report_budget_and_exact_boundaries(self):
        from geocities_rebuild import catalogue_queries as cq
        from geocities_rebuild.catalogue import file_digest
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            cat1,cat2,dep,opts,text_pins,payload,retained,_,_=self._extended_regeneration_fixture(base,[
                [("index.html",b'<img src="absent.gif">'*32+b'<img src="new.gif">'),
                 ("stable.html",b"<p>stable</p>")],
                [("new.gif",b"new"),("another.html",b"<p>another</p>")]])
            old,clean=base/"old",base/"expanded"
            max_document=max(p.stat().st_size for root in (old,clean)
                for folder in ("site/r","payloads") for p in (root/folder).rglob("*")
                if p.is_file())
            max_report=max((root/"site"/name).stat().st_size for root in (old,clean)
                for name in ("index.html","missing.html"))
            self.assertGreater(max_report,max_document)
            binding=dict(expected_manifest_sha256=opts["old_manifest_sha256"],
                         expected_catalogue_sha256=opts["old_catalogue_sha256"])
            with patch.object(cq,"MAX_REGEN_DOCUMENT",max_document), \
                 patch.object(cq,"MAX_GLOBAL_REPORT_BYTES",max_report):
                inventory=cq.seal_presentation_inventory(old,cat1,base/"inventory",**binding)
                retained_pins=dict(binding,expected_inventory_sha256=inventory["inventory_sha256"],
                    expected_dependency_sha256=opts["dependency_sha256"])
                cq.verify_retained_reparse(old,cat1,dep,base/"inventory",**retained_pins)
                source=base/"sources"/"b.tar.gz"
                packet,candidate=base/"packet",base/"candidate"
                receipt=cq.extract_appended_archive_batch([(source,file_digest(source))],cat1,packet,**binding)
                pp=dict(binding,expected_packet_sha256=receipt["packet_sha256"])
                cand=cq.build_append_candidate(cat1,packet,candidate,**pp)
                args=dict(pp,expected_candidate_sha256=cand["database_sha256"],
                    expected_dependency_sha256=opts["dependency_sha256"],
                    expected_inventory_sha256=inventory["inventory_sha256"])
                result=cq.reconstruct_append_candidate(old,cat1,dep,base/"inventory",
                    packet,candidate,base/"result",**args,return_audit_rows=False)
                self.assertEqual(result["missing_count"],32)
                for name in ("index.html","missing.html"):
                    self.assertEqual((base/"result"/"site"/name).read_bytes(),
                                     (clean/"site"/name).read_bytes())
                cat=build_catalogue(base/"result",base/"final")
                final_pins=dict(expected_manifest_sha256=result["manifest_sha256"],
                    expected_catalogue_sha256=cat["database_sha256"])
                sealed=cq.seal_presentation_inventory(base/"result",base/"final",
                    base/"final-inventory",**final_pins)
                final_pins["expected_inventory_sha256"]=sealed["inventory_sha256"]
                renewal=cq.renew_dependency_store(base/"result",base/"final",base/"final-inventory",
                    base/"renewed",**final_pins)
                cq.verify_retained_reparse(base/"result",base/"final",base/"renewed",
                    base/"final-inventory",**dict(final_pins,
                    expected_dependency_sha256=renewal["database_sha256"]))
            old_report=max((old/"site"/name).stat().st_size for name in ("index.html","missing.html"))
            with patch.object(cq,"MAX_GLOBAL_REPORT_BYTES",old_report-1):
                with self.assertRaisesRegex(cq.CandidateLimit,"Presentation byte budget"):
                    cq.seal_presentation_inventory(old,cat1,base/"refused",**binding)
                with self.assertRaises(cq.CandidateLimit):
                    cq.verify_retained_reparse(old,cat1,dep,base/"inventory",**retained_pins)
            self.assertFalse((base/"refused").exists())
            with patch.object(cq,"MAX_REGEN_DOCUMENT",1):
                with self.assertRaises(cq.CandidateLimit):
                    cq.seal_presentation_inventory(old,cat1,base/"refused-document",**binding)
            self.assertFalse((base/"refused-document").exists())
            # Direct renderer has no inventory gate; isolate report enforcement.
            with cq.SelectivePlan(cat1,cat2,dep,**opts) as plan:
                with patch.object(cq,"MAX_GLOBAL_REPORT_BYTES",1):
                    with self.assertRaisesRegex(cq.CandidateLimit,"Global report byte budget"):
                        cq.regenerate_site(plan,payload,retained,lambda n,d:None,
                            retained_text_pins=text_pins)

    def test_independent_metadata_budgets_and_scratch_sum(self):
        from geocities_rebuild import catalogue_queries as cq
        from geocities_rebuild.catalogue import file_digest
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            cat1,cat2,dep,opts,_,_,_,_,_=self._extended_regeneration_fixture(base,[
                [("index.html",b'<img src="absent.gif"><img src="new.gif">')],
                [("new.gif",b"new")]])
            old=base/"old"
            binding=dict(expected_manifest_sha256=opts["old_manifest_sha256"],
                         expected_catalogue_sha256=opts["old_catalogue_sha256"])
            inventory=cq.seal_presentation_inventory(old,cat1,base/"inventory",**binding)
            source=base/"sources"/"b.tar.gz"
            packet=base/"packet"
            receipt=cq.extract_appended_archive_batch([(source,file_digest(source))],
                cat1,packet,**binding)
            pp=dict(binding,expected_packet_sha256=receipt["packet_sha256"])
            # Candidate metadata is independent of the append comparison cap.
            with patch.object(cq,"MAX_CANDIDATE_RAW_BYTES",1):
                with self.assertRaisesRegex(cq.CandidateLimit,"Candidate metadata"):
                    cq.build_append_candidate(cat1,packet,base/"small-candidate",**pp)
            candidate=base/"candidate"
            with patch.object(cq,"MAX_APPEND_RAW_BYTES",1):
                cand=cq.build_append_candidate(cat1,packet,candidate,**pp)
            import sqlite3
            with patch.object(cq,"MAX_CANDIDATE_DATABASE",4096):
                with self.assertRaises(sqlite3.OperationalError):
                    cq.build_append_candidate(cat1,packet,base/"candidate-byte-budget",**pp)
            self.assertFalse((base/"candidate-byte-budget"/"candidate.json").exists())
            with patch.object(cq,"MAX_CANDIDATE_DATABASE",cand["database_bytes"]):
                bounded=cq.build_append_candidate(cat1,packet,base/"candidate-byte-exact",**pp)
                self.assertEqual(bounded["database_bytes"],cand["database_bytes"])
                with cq.AppendCandidateQueries(base/"candidate-byte-exact",
                        **dict(pp,expected_candidate_sha256=bounded["database_sha256"])):
                    pass
            with patch.object(cq,"MAX_CANDIDATE_DATABASE",cand["database_bytes"]-1):
                with self.assertRaises(ValueError):
                    cq.AppendCandidateQueries(base/"candidate-byte-exact",
                        **dict(pp,expected_candidate_sha256=bounded["database_sha256"]))
            args=dict(pp,expected_candidate_sha256=cand["database_sha256"],
                expected_dependency_sha256=opts["dependency_sha256"],
                expected_inventory_sha256=inventory["inventory_sha256"])
            def integrate(name):
                return cq.reconstruct_append_candidate(old,cat1,dep,base/"inventory",
                    packet,candidate,base/name,**args,return_audit_rows=False)
            with patch.object(cq,"MAX_APPEND_RAW_BYTES",1):
                with self.assertRaisesRegex(cq.CandidateLimit,"Append comparison"):
                    integrate("small-comparison")
            with patch.object(cq,"MAX_INTEGRATION_AUDIT_BYTES",1):
                with self.assertRaisesRegex(cq.CandidateLimit,"Scratch audit"):
                    integrate("small-audit")
            with patch.object(cq,"MAX_INTEGRATION_MANIFEST_BYTES",1):
                with self.assertRaisesRegex(cq.CandidateLimit,"Integration manifest"):
                    integrate("small-manifest")
            self.assertFalse((base/"small-manifest"/"manifest.json").exists())
            result=integrate("accepted")
            self.assertEqual(result["missing_count"],1)
            self.assertEqual(json.loads((base/"accepted"/"manifest.json").read_text()),
                json.loads((base/"expanded"/"manifest.json").read_text()))
            before=cq.integration_scratch_bytes()
            with patch.object(cq,"MAX_INTEGRATION_MANIFEST_BYTES",cq.MAX_INTEGRATION_MANIFEST_BYTES+17), \
                 patch.object(cq,"MAX_INTEGRATION_AUDIT_BYTES",cq.MAX_INTEGRATION_AUDIT_BYTES+23):
                self.assertEqual(cq.integration_scratch_bytes(),before+40)
            with patch.object(cq,"MAX_APPEND_RAW_BYTES",1), \
                 patch.object(cq,"MAX_CANDIDATE_RAW_BYTES",1):
                self.assertEqual(cq.integration_scratch_bytes(),before)

