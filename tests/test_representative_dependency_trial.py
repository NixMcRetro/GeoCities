"""Representative subset parity on a disposable synthetic reconstruction."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from geocities_rebuild.catalogue import build_catalogue, file_digest, occurrence_identity
from geocities_rebuild.catalogue_queries import CatalogueQueries, CandidateLimit
from geocities_rebuild.international_pilot import build
from representative_dependency_trial import plan_sample, observe_sample
from unittest.mock import patch


class RepresentativeDependencyTest(unittest.TestCase):
    def test_full_lookup_context_and_fresh_reparse(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            sources = base / "sources"
            sources.mkdir()
            archive = sources / "fixture.tar.gz"
            items = [
                ("example.com/site/a.html",
                 b'<meta charset="windows-1252"><base href="/site/">'
                 b'<a href="b.html">caf\xe9</a><a href="b.html">repeat</a>'
                 b'<img src="conflict.gif"><img src="missing.gif"><img src="remote.gif">'
                 b'<a href="#local">fragment</a><a href="mailto:x@example.com">mail</a>'),
                ("example.com/site/b.html", b"<p>outside sample</p>"),
                ("example.com/site/main.css", b'@import "other.css";p{background:url(logo.gif)}'),
                ("example.com/site/other.css", b""),
                ("example.com/site/logo.gif", b"asset"),
                ("example.com/site/conflict.gif", b"first"),
                ("example.com/site/conflict.gif", b"second"),
            ]
            with tarfile.open(archive, "w:gz") as tar:
                for name, data in items:
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    tar.addfile(info, BytesIO(data))
            second_archive = sources / "second.tar.gz"
            with tarfile.open(second_archive, "w:gz") as tar:
                for name, data in (("example.com/site/remote.gif", b"remote asset"),
                                   ("example.com/site/logo.gif", b"alternate asset")):
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    tar.addfile(info, BytesIO(data))
            root = base / "reconstruction"
            original = []
            build(archive, root, sha256(archive.read_bytes()).hexdigest(),
                  additional=second_archive,
                  additional_expected=sha256(second_archive.read_bytes()).hexdigest(),
                  dependency_sink=original.append)
            cat = base / "catalogue"
            build_catalogue(root, cat)
            args = dict(expected_manifest_sha256=file_digest(root/"manifest.json"),
                        expected_database_sha256=file_digest(cat/"catalogue.sqlite3"))
            original_db = args["expected_database_sha256"]

            def read(row, limit):
                with (root / row["payload"]).open("rb") as stream:
                    return stream.read(limit)

            with CatalogueQueries(cat, **args) as q:
                plan = plan_sample(q, representative=2, challenge=1)
                self.assertEqual(plan["population"], 4)
                self.assertEqual(plan["excluded"], 1)
                self.assertEqual(len(set(plan["representative"] + plan["challenge"])), 3)
                planned_reads = []
                def tracked_read(row, limit):
                    planned_reads.append(occurrence_identity(row["archive_sha256"], row["member_ordinal"]))
                    return read(row, limit)
                planned_stream = []
                planned_receipt = observe_sample(q, plan, tracked_read, planned_stream.append)
                self.assertEqual(planned_reads, plan["representative"] + plan["challenge"])
                self.assertEqual(planned_receipt["totals"]["sources"], 3)
                self.assertEqual(json.loads(planned_stream[-1])["event"], "sample-end")
                # Explicit selected sources test: a.html and main.css; b.html
                # and other.css are absent as sources but present as targets.
                selected = {}
                for (raw,) in q.db.execute("SELECT raw FROM occurrences WHERE presentation IS NOT NULL"):
                    row = json.loads(raw)
                    selected[row["url"]] = occurrence_identity(row["archive_sha256"], row["member_ordinal"])
                ids = [selected["http://example.com/site/a.html"],
                       selected["http://example.com/site/main.css"]]
                subset = dict(protocol=1, seed="fixture-explicit", population=4,
                              strata=4, representative=ids[:1], challenge=ids[1:], excluded=2)
                first = []
                receipt = observe_sample(q, subset, read, first.append)
                expected = [e for e in original if e.get("event") == "reference"
                            and e["source_identity"] in ids]
                actual = [json.loads(line) for line in first if json.loads(line)["event"] == "reference"]
                self.assertEqual([{k:v for k,v in e.items() if k not in ("status","probes")}
                                  for e in actual], expected)
                self.assertEqual(receipt["totals"]["references"], 9)
                self.assertEqual(sum(e["cross_archive_only"] for e in actual), 1)
                self.assertEqual(receipt["outcomes"]["same-source-exact"], 1)
                self.assertEqual(receipt["outcomes"]["conflicting-candidates"], 1)
                self.assertEqual(receipt["outcomes"]["not-captured"], 1)
                self.assertEqual(receipt["totals"]["local-fragment"], 1)
                self.assertEqual(receipt["totals"]["unclassified"], 1)
                self.assertEqual([e["selected_identity"] for e in actual[:2]],
                                 [selected["http://example.com/site/b.html"]]*2)
                self.assertEqual(actual[0]["charset"], "cp1252")
                self.assertTrue(actual[0]["probes"])
                self.assertTrue(all(e["source_identity"] in ids for e in actual))
                self.assertEqual(json.loads(first[-1])["event"], "sample-end")
                bad_plan = dict(subset, challenge=ids[:1])
                with self.assertRaisesRegex(ValueError, "membership"):
                    observe_sample(q, bad_plan, read, lambda _: None)
                with patch("representative_dependency_trial.MAX_PAYLOAD", 1):
                    with self.assertRaises(CandidateLimit):
                        observe_sample(q, subset, lambda *_: self.fail("payload read after budget refusal"), lambda _: None)
                with patch("representative_dependency_trial.MAX_EVENTS", 1):
                    with self.assertRaises(CandidateLimit):
                        observe_sample(q, subset, lambda *_: self.fail("payload read after budget refusal"), lambda _: None)
                with patch("representative_dependency_trial.MAX_REFS", 1):
                    with self.assertRaises(CandidateLimit):
                        observe_sample(q, subset, read, lambda _: None)
                with self.assertRaisesRegex(ValueError, "payload fixity"):
                    observe_sample(q, subset, lambda row, limit: b"bad", lambda _: None)

            with CatalogueQueries(cat, **args) as q:
                self.assertEqual(plan_sample(q, representative=2, challenge=1), plan)
                again = []
                self.assertEqual(observe_sample(q, plan, read, again.append), planned_receipt)
                self.assertEqual(again, planned_stream)
                second = []
                self.assertEqual(observe_sample(q, subset, read, second.append), receipt)
                self.assertEqual(second, first)
            self.assertEqual(file_digest(root/"manifest.json"), args["expected_manifest_sha256"])
            self.assertEqual(file_digest(cat/"catalogue.sqlite3"), original_db)
