"""Invented fixtures only; no historical data or native host access."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from geocities_rebuild import dependency_catalogue_coverage as adapter
from geocities_rebuild.catalogue import build_catalogue, file_digest
from test_catalogue import fixture


class CatalogueCoverageTest(unittest.TestCase):
    def test_pinned_full_snapshot_and_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root, cat = base/'input', base/'catalogue'
            fixture(root, 6, 0)
            manifest = root/'manifest.json'
            obj = json.loads(manifest.read_text())
            for i in (1, 3, 5):
                obj['records'][i]['presentation'] = f'r/{i}/page.html'
            obj['records'][3]['presentation'] = 'r/3/style.css'
            manifest.write_text(json.dumps(obj))
            build_catalogue(root, cat)
            pins = dict(manifest_sha256=file_digest(manifest),
                        catalogue_sha256=file_digest(cat/'catalogue.sqlite3'),
                        shard_sources=2, shard_payload_bytes=8)
            data = adapter.plan_catalogue_coverage(cat, **pins)
            args = dict(pins, expected_plan_sha256=hashlib.sha256(data).hexdigest())
            plan = adapter.verify_catalogue_coverage(data, cat, **args)
            self.assertEqual(plan['scanned_rows'], 6)
            self.assertEqual([[s['id'] for s in sh['sources']] for sh in plan['shards']], [[1,3],[5]])
            self.assertEqual(plan['shards'][0]['sources'][1]['kind'], 'css')
            for key in ('manifest_sha256','catalogue_sha256','expected_plan_sha256'):
                with self.subTest(pin=key), self.assertRaises(ValueError):
                    adapter.verify_catalogue_coverage(data, cat, **dict(args, **{key:'0'*64}))
            changed = json.loads(data)
            changed['shards'].pop()
            bad = adapter.coverage._canonical(changed)
            with self.assertRaises(ValueError):
                adapter.verify_catalogue_coverage(bad, cat, **dict(args,
                    expected_plan_sha256=hashlib.sha256(bad).hexdigest()))
            self.assertEqual(file_digest(cat/'catalogue.sqlite3'), pins['catalogue_sha256'])

    def test_independent_pins_required_before_open(self):
        with patch.object(adapter, 'open_catalogue') as opener:
            for m, c in ((None,'a'*64),('b'*64,None),('bad','a'*64)):
                with self.assertRaises(ValueError):
                    adapter.plan_catalogue_coverage('unused', manifest_sha256=m,
                        catalogue_sha256=c, shard_sources=2, shard_payload_bytes=8)
            opener.assert_not_called()
