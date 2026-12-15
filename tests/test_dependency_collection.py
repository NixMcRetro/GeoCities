"""Disposable mixed-layout collection fixtures; no historical data."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from geocities_rebuild import catalogue_queries as cq
from geocities_rebuild import dependency_coverage as coverage
from geocities_rebuild import dependency_catalogue_coverage as adapter
from geocities_rebuild import dependency_shard_store as stores
from geocities_rebuild import dependency_collection as collection
from geocities_rebuild.catalogue import build_catalogue, file_digest
from test_catalogue import fixture
from test_dependency_shard_observations import stream


class CollectionSealTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        root, self.cat = self.base/'input', self.base/'catalogue'
        fixture(root, 6, 0)
        manifest = root/'manifest.json'
        obj = json.loads(manifest.read_text())
        for i in (1,3,5):
            row = obj['records'][i]
            row['presentation'] = f'r/{i}/page.html'
            row['url'] = f'http://example.com/source{i}'
        obj['missing'] = [dict(id=n, source=obj['records'][i]['url'], source_id=i,
            source_archive_sha256='a'*64, target=f'http://example.com/missing{i}',
            role='href', reason='not-captured') for n,i in enumerate((1,3,5),1)]
        obj['resolution_counts'] = {'not-captured':3}
        manifest.write_text(json.dumps(obj))
        summary = root/'summary.json'
        obj_summary = json.loads(summary.read_text())
        obj_summary['missing_references'] = 3
        summary.write_text(json.dumps(obj_summary))
        build_catalogue(root,self.cat)
        pins = dict(manifest_sha256=file_digest(manifest),
                    catalogue_sha256=file_digest(self.cat/'catalogue.sqlite3'),
                    shard_sources=1, shard_payload_bytes=8)
        self.plan = adapter.plan_catalogue_coverage(self.cat, **pins)
        self.scope = dict(pins, expected_plan_sha256=hashlib.sha256(self.plan).hexdigest())
        self.shards = []
        self.events = []
        for sh, version in zip(json.loads(self.plan)['shards'], (1,2,3)):
            events = stream(sh, fragment=True)
            i = sh['first_id']
            events[1].update(ref=f'/missing{i}', target=f'http://example.com/missing{i}',
                             tier='not-captured', method='not-captured')
            self.events.append(events)
            self.shards.append(self.build(sh['shard'], events, version, f'shard{version}'))

    def build(self, index, events, version, name):
        directory = self.base/name
        stores.build_shard_store(events,self.plan,self.cat,directory,
                                 storage_version=version,shard=index,**self.scope)
        return dict(shard=index,directory=directory,
                    expected_database_sha256=file_digest(directory/stores.DATABASE),
                    expected_receipt_sha256=file_digest(directory/stores.RECEIPT))

    def seal(self, name, shards=None):
        return collection.seal_collection(self.plan,self.cat,
            self.shards if shards is None else shards,self.base/name,**self.scope)

    def verify(self, name, pin, shards=None):
        return collection.verify_collection(self.base/name,self.plan,self.cat,
            self.shards if shards is None else shards,expected_collection_sha256=pin,**self.scope)

    def test_mixed_layout_order_and_pins(self):
        seal = self.seal('collection')
        marker = self.base/'collection'/collection.MARKER
        pin = file_digest(marker)
        self.assertEqual(seal,self.verify('collection',pin))
        self.assertEqual((seal['sources'],seal['references'],seal['missing'],seal['affine']),
                         (3,3,3,0))
        self.assertEqual([s['storage_version'] for s in seal['shards']],[1,2,3])
        self.assertEqual([s['reference_offset'] for s in seal['shards']],[0,1,2])
        self.assertFalse((marker.parent/'complete.json').exists())
        with self.assertRaises(ValueError):
            self.verify('collection','0'*64)
        changed = copy.deepcopy(seal)
        changed['missing'] += 1
        marker.write_bytes(coverage._canonical(changed))
        with self.assertRaises(ValueError):
            self.verify('collection',file_digest(marker))

    def test_missing_swapped_and_aggregate_refusal(self):
        variants = [self.shards[:-1],list(reversed(self.shards)),
                    [self.shards[0],self.shards[0],self.shards[2]],
                    [dict(self.shards[1],shard=1),dict(self.shards[0],shard=2),self.shards[2]],
                    [dict(self.shards[0],expected_receipt_sha256='0'*64),*self.shards[1:]]]
        for i, shards in enumerate(variants):
            name = f'bad{i}'
            with self.subTest(case=i), self.assertRaises(ValueError):
                self.seal(name,shards)
            self.assertFalse((self.base/name).exists())
        total = sum((s['directory']/stores.DATABASE).stat().st_size for s in self.shards)
        with patch.object(cq,'MAX_DEPENDENCY_DATABASE',total-1):
            with self.assertRaisesRegex(ValueError,'Aggregate database'):
                self.seal('over-db')
        with patch.object(cq,'MAX_DEPENDENCY_REFERENCES',2):
            with self.assertRaisesRegex(ValueError,'Aggregate observation'):
                self.seal('over-refs')
        self.assertFalse((self.base/'over-db').exists())
        self.assertFalse((self.base/'over-refs').exists())

    def test_equal_counts_wrong_audit_refused(self):
        # This shard is individually valid with the same outcome counts, but
        # its different target cannot pass the catalogue-wide audit stream.
        events = copy.deepcopy(self.events[1])
        events[1].update(ref='/wrong',target='http://example.com/wrong')
        altered = self.build(2,events,2,'altered')
        with self.assertRaisesRegex(ValueError,'audit stream mismatch'):
            self.seal('wrong-audit',[self.shards[0],altered,self.shards[2]])
        self.assertFalse((self.base/'wrong-audit').exists())
