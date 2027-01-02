"""Streaming manifest parser and bounded read-only W3 adapter tests."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tempfile
from unittest import mock
import tarfile
import unittest

from geocities_rebuild import w3_evidence, w3_verifier
from geocities_rebuild.international_pilot import build
from geocities_rebuild.w3_adapter import ManifestStream, _ManifestObject, project_baseline

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "schemas" / "w3" / "evidence-record-v1.1.schema.json"


class W3AdapterTests(unittest.TestCase):
    def test_manifest_stream_matches_json_under_tiny_chunks(self):
        document = {
            "payload_layout": "sha256-v1",
            "archive_sha256": "a" * 64,
            "number": 123456789,
            "archives": [
                {"sha256": "b" * 64, "entries": 2, "note": 'comma, bracket ] brace } quote " slash \\'},
            ],
            "records": [
                {"id": 0, "name": "www.example.com/site/index.html", "unicode": "café \u2028",
                 "nested": [1, 2, {"x": "a,b]}"}]},
                {"id": 1, "name": "www.example.com/site/a,b.html"},
            ],
            "resolution_counts": {"exact": 2, "zero": 0},
            "missing": [],
            "source_affine": [],
        }
        encoded = json.dumps(document, ensure_ascii=False).encode("utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest.json"
            path.write_bytes(encoded)
            parsed = {}
            with ManifestStream(path, chunk_size=2) as stream:
                for key in _ManifestObject(stream).fields():
                    if key in {"archives", "records", "missing", "source_affine"}:
                        parsed[key] = list(stream.array_values())
                    else:
                        parsed[key] = stream.decode_value()
                stream.finish()
            self.assertEqual(parsed, document)
            truncated = Path(tmp) / "truncated.json"
            truncated.write_bytes(encoded[:-5])
            with self.assertRaises(w3_evidence.EvidenceError) as caught:
                with ManifestStream(truncated, chunk_size=3) as stream:
                    for key in _ManifestObject(stream).fields():
                        if key in {"archives", "records", "missing", "source_affine"}:
                            list(stream.array_values())
                        else:
                            stream.decode_value()
                    stream.finish()
            self.assertTrue("truncated" in str(caught.exception).lower()
                            or "unexpected-end" in str(caught.exception).lower())

    def _workspace(self, base: Path):
        source_dir = base / "source"
        source_dir.mkdir()
        source = source_dir / "fixture.tar.gz"
        entries = [
            ("www.example.com/site/index.html",
             b'<html><head><link rel="stylesheet" href="style.css"></head>'
             b'<body><img src="missing.gif"><a href="page.html">Page</a>'
             b'<a href="index.html">Self</a></body></html>'),
            ("www.example.com/site/style.css", b"body { color: #123456; }"),
            ("www.example.com/site/page.html", b"<html><body>Hello</body></html>"),
        ]
        with tarfile.open(source, "w:gz") as archive:
            for name, data in entries:
                info = tarfile.TarInfo(name)
                info.size = len(data)
                info.mtime = 1234567890
                info.mode = 0o644
                archive.addfile(info, BytesIO(data))
        output = base / "workspace"
        summary = build(source, output, sha256(source.read_bytes()).hexdigest())
        return source, output, summary

    def test_bounded_read_only_sidecar_projection_and_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source, workspace, summary = self._workspace(base)
            manifest_before = (workspace / "manifest.json").read_bytes()
            summary_before = (workspace / "summary.json").read_bytes()
            manifest_pin = sha256(manifest_before).hexdigest()
            sidecar = base / "sidecar"
            report = project_baseline(workspace, sidecar, chunk_records=2)
            self.assertEqual(report["result"], "PASS")
            self.assertEqual(report["input_manifest_sha256"], manifest_pin)
            self.assertEqual(report["record_types"]["ObservationRecord"], summary["entries"])
            self.assertEqual(report["record_types"]["RelationshipRecord"],
                             summary["missing_references"] + summary["source_affine_references"])
            self.assertFalse((sidecar / ".adapter-work.sqlite").exists())
            verified = w3_verifier.verify_bundle(sidecar, schema_path=SCHEMA)
            self.assertEqual(verified["result"], "PASS")
            self.assertEqual(verified["record_count"], report["record_count"])
            self.assertGreaterEqual(verified["record_types"]["ObservationRecord"], 3)
            self.assertGreaterEqual(verified["record_types"]["RelationshipRecord"], 1)
            self.assertEqual((workspace / "manifest.json").read_bytes(), manifest_before)
            self.assertEqual((workspace / "summary.json").read_bytes(), summary_before)
            self.assertEqual(sha256((workspace / "manifest.json").read_bytes()).hexdigest(), manifest_pin)
            # Private baseline projection never classifies records as public.
            for line in (sidecar / "records.jsonl").read_text().splitlines():
                record = json.loads(line)
                self.assertEqual(record["content"]["privacy"]["classification"], "private")
            # Fail closed on output placement or reuse.
            with self.assertRaises(w3_evidence.EvidenceError):
                project_baseline(workspace, workspace / "inside")
            with self.assertRaises(w3_evidence.EvidenceError):
                project_baseline(workspace, sidecar)

    def test_adapter_accepts_other_manifest_fields_without_private_location(self):
        # The adapter reads only the pinned workspace manifest, not the archive.
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            _, workspace, _ = self._workspace(base)
            report = project_baseline(workspace, base / "sidecar-2", chunk_records=1)
            self.assertEqual(report["result"], "PASS")
            self.assertEqual(report["archives_seen"], 1)
            self.assertIn("input_manifest_bytes", report)
            self.assertNotIn("workspace", report)

    def test_adapter_deduplicates_self_affine_basis_reference(self):
        manifest = {
            "payload_layout": "sha256-v1",
            "archives": [{"sha256": "44" * 32, "entries": 1, "regular_payload_bytes": 3}],
            "records": [{
                "id": 0, "archive_sha256": "44" * 32, "member_ordinal": 0,
                "name": "www.example.com/site/index.html",
                "url": "http://www.example.com/site/index.html",
                "sha256": "aa" * 32, "size": 3, "mtime": 1234567890,
                "host": "www.example.com", "path_hex": b"/site/index.html".hex(),
                "presentation": "r/0/page.html",
            }],
            "missing": [],
            "source_affine": [{
                "source_id": 0, "target_id": 0,
                "target": "http://www.example.com/site/index.html",
                "role": "href", "method": "same-source-exact", "ref": "index.html",
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            workspace.mkdir()
            (workspace / "manifest.json").write_text(json.dumps(manifest))
            sidecar = Path(tmp) / "sidecar"
            report = project_baseline(workspace, sidecar, chunk_records=1)
            self.assertEqual(report["record_count"], 2)
            self.assertEqual(report["record_types"]["RelationshipRecord"], 1)
            verified = w3_verifier.verify_bundle(sidecar, schema_path=SCHEMA)
            self.assertEqual(verified["result"], "PASS")
            relationship = [
                json.loads(line) for line in (sidecar / "records.jsonl").read_text().splitlines()
                if json.loads(line)["record_type"] == "RelationshipRecord"
            ][0]
            self.assertEqual(len(relationship["content"]["basis_record_ids"]), 1)


    def test_manifest_stream_duplicate_key_and_record_size_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            dup = base / "dup.json"
            dup.write_text('{"value":{"a":1,"a":2}}\n')
            with self.assertRaises(w3_evidence.EvidenceError) as caught:
                with ManifestStream(dup, chunk_size=3) as stream:
                    for key in _ManifestObject(stream).fields():
                        stream.decode_value()
            self.assertIn("manifest-duplicate-json-key", str(caught.exception))
            huge = base / "huge.json"
            huge.write_text('{"a":"' + ("x" * 200) + '"}\n')
            with self.assertRaises(w3_evidence.EvidenceError) as caught:
                with ManifestStream(huge, chunk_size=8, max_item_chars=32) as stream:
                    for key in _ManifestObject(stream).fields():
                        stream.decode_value()
            self.assertIn("manifest-record-too-large", str(caught.exception))

    def test_adapter_bounds_fds_manifest_limits_and_cleans_partial_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            _, workspace, _ = self._workspace(base)
            sidecar = base / "sidecar"
            report = project_baseline(
                workspace, sidecar, chunk_records=1, max_open_files=2, max_item_chars=1024 * 1024)
            self.assertEqual(report["result"], "PASS")
            self.assertGreaterEqual(report["merge_passes"], 1)
            self.assertTrue((sidecar / "manifest.json").is_file())
            self.assertFalse((sidecar / ".adapter-work.sqlite").exists())
            # Manifest byte limit fails before creating output.
            limited = base / "limited"
            with self.assertRaises(w3_evidence.EvidenceError) as caught:
                project_baseline(workspace, limited, max_manifest_bytes=10)
            self.assertIn("Manifest exceeds", str(caught.exception))
            self.assertFalse(limited.exists())
            # Malformed/truncated manifest fails closed with no partial output.
            bad = base / "bad-workspace"
            bad.mkdir()
            (bad / "manifest.json").write_bytes(b'{"payload_layout":"sha256-v1"')
            rejected = base / "rejected"
            with self.assertRaises(w3_evidence.EvidenceError):
                project_baseline(bad, rejected)
            self.assertFalse(rejected.exists())
            self.assertFalse(any(path.name.startswith(".rejected.tmp-") for path in base.iterdir()))
            # A simulated write failure removes staging and leaves no final output.
            failed = base / "failed"
            with mock.patch("geocities_rebuild.w3_adapter.ExternalBundleWriter.finish",
                            side_effect=OSError("simulated failure")):
                with self.assertRaises(OSError):
                    project_baseline(workspace, failed)
            self.assertFalse(failed.exists())
            self.assertFalse(any(path.name.startswith(".failed.tmp-") for path in base.iterdir()))

    def test_adapter_rejects_symlink_alias_and_manifest_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            _, workspace, _ = self._workspace(base)
            alias = base / "workspace-alias"
            alias.symlink_to(workspace, target_is_directory=True)
            with self.assertRaises(w3_evidence.EvidenceError):
                project_baseline(workspace, alias / "inside")
            linked_output = base / "linked-output"
            linked_output.symlink_to(workspace)
            with self.assertRaises(w3_evidence.EvidenceError):
                project_baseline(workspace, linked_output)
            bad = base / "symlink-manifest"
            bad.mkdir()
            (bad / "summary.json").write_text("{}")
            (bad / "manifest.json").symlink_to(workspace / "manifest.json")
            with self.assertRaises(w3_evidence.EvidenceError):
                project_baseline(bad, base / "symlink-output")
            self.assertFalse((base / "symlink-output").exists())


if __name__ == "__main__":
    unittest.main()
