"""Invented shard stores; no historical archives or payload reads."""
import copy
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from geocities_rebuild import catalogue_queries as cq
from geocities_rebuild import dependency_coverage as coverage
from geocities_rebuild import dependency_catalogue_coverage as adapter
from geocities_rebuild import dependency_shard_store as stores
from geocities_rebuild.catalogue import build_catalogue, file_digest
from test_catalogue import fixture
from test_dependency_shard_observations import stream


class ShardStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        root, self.cat = self.base/'input', self.base/'catalogue'
        fixture(root, 6, 0)
        manifest = root/'manifest.json'
        obj = json.loads(manifest.read_text())
        for i in (1, 3, 5):
            obj['records'][i]['presentation'] = f'r/{i}/page.html'
        obj['records'][3]['presentation'] = 'r/3/style.css'
        manifest.write_text(json.dumps(obj))
        build_catalogue(root, self.cat)
        pins = dict(manifest_sha256=file_digest(manifest),
                    catalogue_sha256=file_digest(self.cat/'catalogue.sqlite3'),
                    shard_sources=2, shard_payload_bytes=8)
        self.plan = adapter.plan_catalogue_coverage(self.cat, **pins)
        self.scope = dict(pins, expected_plan_sha256=hashlib.sha256(self.plan).hexdigest(), shard=1)
        self.events = stream(json.loads(self.plan)['shards'][0], fragment=True)
        # Three repeated references to a global asset outside this shard.
        e = dict(self.events[1], ref='/Logo.gif', target='http://example.com/Logo.gif',
                 tier='exact', method='exact', selected_identity='a'*64+':0',
                 selected_sha256='b'*64)
        self.events[1:2] = [dict(e, ordinal=i) for i in (1,2,3)]
        self.events[4]['references'] = 3
        self.events[-1]['references'] = 4

    def build(self, name, version=1, events=None):
        out = self.base/name
        receipt = stores.build_shard_store(self.events if events is None else events,
            self.plan, self.cat, out, storage_version=version, **self.scope)
        pins = dict(expected_database_sha256=file_digest(out/stores.DATABASE),
                    expected_receipt_sha256=file_digest(out/stores.RECEIPT))
        return out, receipt, pins

    def verify(self, out, pins, scope=None):
        return stores.verify_shard_store(out, self.plan, self.cat,
                    **pins, **(self.scope if scope is None else scope))

    def test_layout_parity_and_distinct_receipt(self):
        summaries = []
        for version in (1,2,3):
            with self.subTest(version=version):
                out, receipt, pins = self.build(f'v{version}', version)
                self.assertEqual(receipt, self.verify(out, pins))
                summaries.append(receipt['observation'])
                self.assertEqual(receipt['observation']['references'], 4)
                self.assertEqual(receipt['observation']['outcome_counts'], {'exact':3})
                self.assertFalse((out/'complete.json').exists())
                self.assertFalse((out/'dependencies.sqlite3').exists())
                with self.assertRaises(ValueError):
                    cq.DependencyQueries(out, expected_manifest_sha256=self.scope['manifest_sha256'],
                        expected_database_sha256=pins['expected_database_sha256'])
                with sqlite3.connect((out/stores.DATABASE).as_uri()+'?mode=ro', uri=True) as db:
                    self.assertEqual(db.execute('PRAGMA application_id').fetchone(),
                                     (stores.SHARD_APPLICATION,))
                    if version == 3:
                        self.assertGreater(db.execute('SELECT COUNT(*) FROM probe_keys').fetchone()[0], 0)
                        self.assertEqual(db.execute('SELECT COUNT(*) FROM direct_probes').fetchone(), (0,))
        self.assertEqual(summaries[0], summaries[1])
        self.assertEqual(summaries[1], summaries[2])
        self.assertEqual(file_digest(self.cat/'catalogue.sqlite3'), self.scope['catalogue_sha256'])

    def test_independent_pins_and_repinned_receipt(self):
        out, receipt, pins = self.build('pin')
        for key in pins:
            with self.subTest(pin=key), self.assertRaises(ValueError):
                self.verify(out, dict(pins, **{key:'0'*64}))
        for key in ('manifest_sha256','catalogue_sha256','expected_plan_sha256','shard'):
            value = 2 if key == 'shard' else '0'*64
            with self.subTest(scope=key), self.assertRaises(ValueError):
                self.verify(out, pins, dict(self.scope, **{key:value}))
        changed = copy.deepcopy(receipt)
        changed['observation']['references'] += 1
        (out/stores.RECEIPT).write_bytes(coverage._canonical(changed))
        with self.assertRaises(ValueError):
            self.verify(out, dict(pins, expected_receipt_sha256=file_digest(out/stores.RECEIPT)))

    def test_interruption_and_repinned_database(self):
        for name, events in (('truncated',self.events[:-1]), ('duplicate',self.events+self.events[-1:])):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.build(name, events=events)
            self.assertFalse((self.base/name/stores.RECEIPT).exists())
        out, receipt, pins = self.build('tampered', 3)
        db_path = out/stores.DATABASE
        db_path.chmod(0o600)
        with sqlite3.connect(db_path) as db:
            db.execute("UPDATE refs SET status='unclassified' WHERE id=1")
        receipt['database_sha256'] = file_digest(db_path)
        receipt['database_bytes'] = db_path.stat().st_size
        (out/stores.RECEIPT).write_bytes(coverage._canonical(receipt))
        with self.assertRaisesRegex(ValueError, 'status mismatch'):
            self.verify(out, dict(expected_database_sha256=file_digest(db_path),
                                  expected_receipt_sha256=file_digest(out/stores.RECEIPT)))
