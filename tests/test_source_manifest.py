import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

from geocities_rebuild.source_inventory import discover, raw_key
from geocities_rebuild.source_manifest import parse_manifest, compare_observations, verify_claim


class SourceManifestTests(unittest.TestCase):
    def setUp(self):
        self.payload = b"synthetic\0"
        self.path = b"Raw\xff/Case.7z.001"
        self.manifest = {
            "version": 1, "dataset_role": "original", "collection_id": "fixture",
            "evidence": [{"id": "ref", "kind": "synthetic", "sha256": "a" * 64}],
            "archives": [{"id": "a", "format": "7z-volume", "evidence_id": "ref",
                          "expected_count": 2, "volumes": [
                self.volume(self.path, 1), self.volume(b"Raw\xff/Case.7z.002", 2)]}]
        }

    def volume(self, path, ordinal):
        return {"path_b64": raw_key(path), "ordinal": ordinal, "size": len(self.payload),
                "sha256": hashlib.sha256(self.payload).hexdigest(), "md5": None,
                "evidence_id": "ref"}

    def encode(self, obj=None):
        return json.dumps(self.manifest if obj is None else obj).encode()

    def test_exact_manifest_identity(self):
        raw = self.encode()
        result = parse_manifest(raw)
        self.assertEqual(result["manifest_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(result["claims"], self.manifest)
        self.assertFalse(result["provenance_verified"])

    def test_invalid_claims(self):
        cases = [
            ("expected_count", 3), ("format", "tar-segment"),
            ("evidence_id", "absent"), ("expected_count", True)]
        for key, value in cases:
            obj = copy.deepcopy(self.manifest)
            obj["archives"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                parse_manifest(self.encode(obj))
        for key, value in [("ordinal", 1), ("size", -1), ("sha256", "xyz"),
                           ("path_b64", raw_key(b"../bad.7z.002")),
                           ("path_b64", raw_key(b"raw/Case.7z.002")),
                           ("evidence_id", "missing")]:
            obj = copy.deepcopy(self.manifest)
            obj["archives"][0]["volumes"][1][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                parse_manifest(self.encode(obj))

    def test_duplicate_fields_paths_and_version(self):
        with self.assertRaises(ValueError):
            parse_manifest(b'{"version":1,"version":1}')
        obj = copy.deepcopy(self.manifest)
        obj["archives"].append(copy.deepcopy(obj["archives"][0]))
        obj["archives"][1]["id"] = "b"
        with self.assertRaises(ValueError):
            parse_manifest(self.encode(obj))
        obj = copy.deepcopy(self.manifest)
        obj["version"] = 2
        with self.assertRaises(ValueError):
            parse_manifest(self.encode(obj))

    def test_case_distinct_archives_and_raw_bytes(self):
        obj = copy.deepcopy(self.manifest)
        obj["archives"].append({"id": "b", "format": "7z-volume", "evidence_id": "ref",
                                "expected_count": 1, "volumes": [
                                    self.volume(b"Raw\xff/case.7z.001", 1)]})
        self.assertEqual(len(parse_manifest(self.encode(obj))["claims"]["archives"]), 2)

    def test_metadata_and_fixity_separate(self):
        with tempfile.TemporaryDirectory() as root:
            path = os.fsencode(root) + b"/" + self.path
            os.makedirs(os.path.dirname(path))
            with open(path, "wb") as stream:
                stream.write(self.payload)
            Path(root, "extra.zip").write_bytes(b"extra")
            report = compare_observations(self.encode(), discover(root))
            self.assertEqual(report["present_size_match"], [raw_key(self.path)])
            self.assertEqual(report["missing"], [raw_key(b"Raw\xff/Case.7z.002")])
            self.assertEqual(report["extra_files"], [raw_key(b"extra.zip")])
            self.assertFalse(report["payload_fixity_verified"])
            checked = verify_claim(self.encode(), root, self.path)
            self.assertEqual(checked["status"], "sha256_match")
            self.assertFalse(checked["provenance_verified"])
            with open(path, "wb") as stream:
                stream.write(b"x")
            report = compare_observations(self.encode(), discover(root))
            self.assertEqual(report["wrong_size"], [raw_key(self.path)])
            self.assertEqual(verify_claim(self.encode(), root, self.path)["status"], "mismatch")
            with self.assertRaises(ValueError):
                verify_claim(self.encode(), root, b"extra.zip")

    def test_historical_comparison_role_and_zero_start(self):
        obj = copy.deepcopy(self.manifest)
        obj["dataset_role"] = "historical-comparison"
        obj["archives"][0].update(format="tar-segment", volumes=[
            self.volume(b"fixture.tar.000", 0), self.volume(b"fixture.tar.001", 1)])
        self.assertEqual(parse_manifest(self.encode(obj))["claims"]["dataset_role"],
                         "historical-comparison")
        obj["archives"][0]["volumes"][0] = self.volume(b"fixture.tar.002", 2)
        with self.assertRaises(ValueError):
            parse_manifest(self.encode(obj))

    def test_wrong_type_and_size_only(self):
        with tempfile.TemporaryDirectory() as root:
            path = os.fsencode(root) + b"/" + self.path
            os.makedirs(os.path.dirname(path))
            os.symlink(b"missing", path)
            self.manifest["archives"][0]["volumes"][0]["sha256"] = None
            report = compare_observations(self.encode(), discover(root))
            self.assertEqual(report["wrong_type"], [raw_key(self.path)])
            self.assertEqual(verify_claim(self.encode(), root, self.path)["status"], "unverified")

    def test_same_stem_alternative_number_spelling_rejected(self):
        obj = copy.deepcopy(self.manifest)
        obj["archives"].append({"id": "b", "format": "7z-volume", "evidence_id": "ref",
                                "expected_count": 1, "volumes": [
                                    self.volume(b"Raw\xff/Case.7z.0001", 1)]})
        with self.assertRaises(ValueError):
            parse_manifest(self.encode(obj))
