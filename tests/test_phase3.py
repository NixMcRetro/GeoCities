import dataclasses
import json
from pathlib import Path
import tempfile
import unittest

from geocities_rebuild.policy import validate_catalogue, request_key, exact_candidates
from geocities_rebuild.synthetic import corpus, validate, manifest_digest, Occurrence, PROFILES
from geocities_rebuild.storage_benchmark import run, Store, BACKENDS


class PolicyTests(unittest.TestCase):
    def test_catalogue(self):
        self.assertEqual(validate_catalogue(), 5)

    def test_encoding(self):
        self.assertEqual(request_key("EXAMPLE", b"/caf%E9")[1], b"/caf\xe9")
        self.assertNotEqual(request_key("example", b"/caf%E9"), request_key("example", b"/caf%C3%A9"))
        self.assertEqual(b"\xe1".decode("koi8-r").encode("koi8-r"), b"\xe1")

    def test_query_index(self):
        self.assertNotEqual(request_key("example", b"/index.html%3FN=D"),
                            request_key("example", b"/index.html?N=D"))
        self.assertNotEqual(request_key("example", b"/index.html?"),
                            request_key("example", b"/index.html"))
        self.assertNotEqual(request_key("example", b"/a/"), request_key("example", b"/a/index.htm"))
        self.assertEqual(request_key("example", b"/a%252Fb")[1], b"/a%2Fb")
        for target in (b"/a%2Fb", b"/%2e%2e/x", b"/a%00", b"/a%GG", b"/a%5cb"):
            with self.assertRaises(ValueError):
                request_key("example", target)

    def test_hosts(self):
        self.assertEqual(request_key("WWW.GEOCITIES.COM", b"/User"), request_key("www.geocities.com", b"/User"))
        self.assertNotEqual(request_key("au.geocities.com", b"/User"), request_key("www.geocities.com", b"/User"))
        self.assertNotEqual(request_key("example", b"/YahooID/User"), request_key("example", b"/YahooID/user"))

    def test_subtree(self):
        self.assertNotEqual(request_key("example", b"/links/links/a"), request_key("example", b"/links/a"))
        rows, objects = corpus(100)
        self.assertEqual(len({r.id for r in rows}), 100)
        self.assertTrue(any(b"links/links" in r.path for r in rows))

    def test_case_variants(self):
        rows, objects = corpus(100)
        r = rows[0]
        self.assertEqual(exact_candidates(rows, r.host, r.path),
                         tuple(x for x in rows if x.host == r.host and x.path == r.path and x.query is None))
        self.assertFalse(exact_candidates(rows, r.host, b"/Athens/Olympus/photo.GIF"))
        self.assertNotEqual(request_key(r.host, b"/Photo.gif"), request_key(r.host, b"/PHOTO.GIF"))


class SyntheticTests(unittest.TestCase):
    def test_determinism(self):
        rows, objects = corpus(100)
        self.assertEqual((rows, objects), corpus(100))
        self.assertEqual(manifest_digest(rows), manifest_digest(corpus(100)[0]))
        self.assertNotEqual(manifest_digest(rows), manifest_digest(corpus(100, 43)[0]))
        self.assertLess(len(objects), len(rows))
        with self.assertRaises(ValueError):
            validate(rows + [rows[0]], objects)
        with self.assertRaises(ValueError):
            corpus(10001)
        with self.assertRaises(ValueError):
            corpus(100, budget=5)
        corrupt = dict(objects)
        corrupt[next(iter(corrupt))] = b"corrupt"
        with self.assertRaises(ValueError):
            validate(rows, corrupt)

    def test_corruption_detected(self):
        rows, objects = corpus(30)
        for backend in BACKENDS:
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as tmp:
                store = Store(Path(tmp)/"store", backend)
                try:
                    store.ingest(rows, objects)
                    store.ingest(rows, objects)
                    store.verify(rows, objects)
                    digest = rows[0].sha256
                    if backend == "loose":
                        store.path(digest).write_bytes(b"bad")
                    elif backend == "packed":
                        with store.pack_path.open("r+b") as stream:
                            stream.seek(store.db.execute("SELECT pack_offset FROM object WHERE sha=?", (digest,)).fetchone()[0])
                            stream.write(b"bad")
                    else:
                        with store.db:
                            store.db.execute("UPDATE object SET payload=? WHERE sha=?", (b"bad",digest))
                    with self.assertRaises(ValueError):
                        store.verify(rows, objects)
                finally:
                    store.close()

    def test_bounded_benchmark(self):
        # CI records diagnostic timings, never uses them as pass/fail thresholds.
        for profile in PROFILES:
            results = run(profile=profile)
            self.assertEqual(len(results), len(BACKENDS))
            for result in results:
                self.assertEqual(result["occurrences"], 10000)
                self.assertEqual(result["integrity"], "pass")
                self.assertEqual(result["recovery"], "pass")
                self.assertEqual(result["verified_committed_prefix"], 250)
                print("PHASE3_BENCHMARK " + json.dumps(result, sort_keys=True), flush=True)

    def test_explicit_acceptance_matrix(self):
        # Explicit same-host variants avoid relying on the benchmark's
        # intentionally repetitive path distribution.
        import hashlib
        from geocities_rebuild.policy import exact_candidates
        base = "www.geocities.com"
        specs = [
            (base, b"/Athens/Olympus/Photo.gif", None, b"A"),
            (base, b"/Athens/Olympus/PHOTO.GIF", None, b"B"),
            (base, b"/Athens/Olympus/Photo.gif", None, b"C"),
            ("au.geocities.com", b"/Athens/Olympus/Photo.gif", None, b"D"),
            ("geocities.com", b"/Athens/Olympus/Photo.gif", None, b"E"),
            (base, b"/YAHOOIDS/a/b/MixedUser/index.html", None, b"A"),
            (base, b"/MixedUser/index.html", None, b"B"),
            (base, b"/mixeduser/index.html", None, b"C"),
            (base, b"/a/index.html?N=D", None, b"D"),
            (base, b"/a/index.html", b"N=D", b"E"),
            (base, b"/a/index.html%3FN=D", None, b"F"),
            (base, b"/a/index.html", None, b"G"),
            (base, b"/a/index.html", b"", b"H"),
            (base, b"/a/", None, b"I"),
            (base, b"/a/index.htm", None, b"J"),
            (base, b"/a/links/links/index.html", None, b"K"),
            (base, b"/a/links/index.html", None, b"L"),
            (base, b"/Eureka/Mine/2901/\xe1.htm", None, b"M"),
            (base, b"/cafe\xe9.html", None, b"N"),
            (base, b"/cafe\xc3\xa9.html", None, b"O"),
            (base, b"/cafe\xcc\x81.html", None, b"P"),
            (base, b"/line\nbreak|'.html", None, b"A"),
        ]
        rows, objects = [], {}
        for i, (host, path, query, data) in enumerate(specs):
            digest = hashlib.sha256(data).hexdigest()
            objects[digest] = data
            rows.append(Occurrence(i, ("main", "supplement")[i%2], i,
                                   host, path, query, 946684800000000000+i,
                                   digest, len(data), 'fixture-archive', b'raw/' + path))
        validate(rows, objects)
        requests = [
            (base, b"/Athens/Olympus/Photo.gif", (0, 2)),
            (base, b"/Athens/Olympus/PHOTO.GIF", (1,)),
            (base, b"/Athens/Olympus/photo.gif", ()),
            ("au.geocities.com", b"/Athens/Olympus/Photo.gif", (3,)),
            ("geocities.com", b"/Athens/Olympus/Photo.gif", (4,)),
            (base, b"/YAHOOIDS/a/b/MixedUser/index.html", (5,)),
            (base, b"/MixedUser/index.html", (6,)),
            (base, b"/mixeduser/index.html", (7,)),
            (base, b"/a/index.html%3FN=D", (8,)),
            (base, b"/a/index.html?N=D", (9,)),
            (base, b"/a/index.html%253FN=D", (10,)),
            (base, b"/a/index.html", (11,)),
            (base, b"/a/index.html?", (12,)),
            (base, b"/a/", (13,)),
            (base, b"/a/index.htm", (14,)),
            (base, b"/a/links/links/index.html", (15,)),
            (base, b"/a/links/index.html", (16,)),
            (base, b"/Eureka/Mine/2901/%E1.htm", (17,)),
            (base, b"/cafe%E9.html", (18,)),
            (base, b"/cafe%C3%A9.html", (19,)),
            (base, b"/cafe%CC%81.html", (20,)),
            (base, b"/line%0Abreak%7C%27.html", (21,)),
        ]
        for host, target, expected in requests:
            self.assertEqual(tuple(r.id for r in exact_candidates(rows, host, target)), expected)
        for backend in BACKENDS:
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as temp:
                store = Store(Path(temp)/"store", backend)
                try:
                    store.ingest(rows, objects)
                    store.verify(rows, objects)
                    for host, target, expected in requests:
                        normal_host, path, query = request_key(host, target)
                        probe = dataclasses.replace(rows[0], host=normal_host, path=path, query=query)
                        self.assertEqual(tuple(i for i, _ in store.lookup(probe)), expected)
                    # Shared payload does not erase different occurrence/timestamp.
                    self.assertEqual(rows[0].sha256, rows[21].sha256)
                    self.assertNotEqual(rows[0].mtime_ns, rows[21].mtime_ns)
                finally:
                    store.close()

    def test_provenance_and_profiles(self):
        for profile in PROFILES:
            rows, objects = corpus(100, profile=profile)
            self.assertEqual((rows, objects), corpus(100, profile=profile))
            self.assertTrue(all(r.member_path != r.path for r in rows))
            self.assertEqual(len(objects), {"collision-heavy": 33, "mostly-unique": 90,
                                          "tiny": 50, "mixed-media": 75}[profile])
            if profile != "collision-heavy":
                self.assertTrue(any(r.host != r.host.lower() for r in rows))
                self.assertEqual((rows[18].host.lower(), rows[18].path, rows[18].query),
                                 (rows[19].host.lower(), rows[19].path, rows[19].query))
                self.assertNotEqual(rows[18].sha256, rows[19].sha256)
        rows, objects = corpus(30, profile="tiny")
        changed = [dataclasses.replace(rows[0], member_path=b"other/\xff")] + rows[1:]
        self.assertNotEqual(manifest_digest(rows), manifest_digest(changed))
        for backend in BACKENDS:
            with tempfile.TemporaryDirectory() as temp:
                store = Store(Path(temp)/"store", backend)
                try:
                    store.ingest(changed, objects)
                    store.verify(changed, objects)
                    with self.assertRaises(ValueError):
                        store.verify(rows, objects)
                    self.assertEqual(store.db.execute("SELECT original_host, member_path, archive_id FROM occurrence WHERE id=0").fetchone(),
                                     (changed[0].host, changed[0].member_path, changed[0].archive_id))
                finally:
                    store.close()
