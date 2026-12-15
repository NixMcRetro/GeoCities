"""Invented complete-store and mixed-layout collection query parity."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from geocities_rebuild import catalogue_queries as cq
from geocities_rebuild import dependency_catalogue_coverage as adapter
from geocities_rebuild import dependency_collection as collection
from geocities_rebuild import dependency_collection_queries as queries
from geocities_rebuild import dependency_coverage as coverage
from geocities_rebuild import dependency_shard_store as stores
from geocities_rebuild.catalogue import build_catalogue, file_digest
from test_catalogue import fixture
from test_dependency_shard_observations import stream


class CollectionQueryTest(unittest.TestCase):
    def build(self, base, wrong_audit=False):
        root, cat = base/'input', base/'catalogue'
        fixture(root, 6, 0)
        manifest = root/'manifest.json'
        obj = json.loads(manifest.read_text())
        # One conflicting asset in a different archive, selected by source
        # affinity for every reference from the three original text sources.
        obj['archives'].append(dict(sha256='c'*64))
        obj['records'][2].update(archive_sha256='c'*64, sha256='d'*64,
                                 path_hex=b'/Logo.gif'.hex(), name_hex=b'/Logo.gif'.hex())
        ids = (1,3,5)
        for i in ids:
            obj['records'][i].update(presentation=f'r/{i}/page.html',
                                     url=f'http://example.com/source{i}')
        missing = [dict(id=n, source=obj['records'][i]['url'], source_id=i,
                        source_archive_sha256='a'*64, target=f'http://example.com/missing{i}',
                        role='href', reason='not-captured') for n,i in enumerate(ids,1)]
        affine = [dict(source_id=i,target_id=0,target='http://example.com/Logo.gif',
                       role='href',method='same-source-exact') for i in ids]
        if wrong_audit:
            affine[0] = dict(affine[0], target='http://example.com/wrong')
        obj.update(missing=missing,source_affine=affine,
                   resolution_counts={'not-captured':3,'same-source-exact':3})
        manifest.write_text(json.dumps(obj))
        summary = root/'summary.json'
        value = json.loads(summary.read_text())
        value.update(archive_count=2,missing_references=3,source_affine_references=3)
        summary.write_text(json.dumps(value))
        build_catalogue(root,cat)
        pins = dict(manifest_sha256=file_digest(manifest),
                    catalogue_sha256=file_digest(cat/'catalogue.sqlite3'),
                    shard_sources=1,shard_payload_bytes=8)
        plan = adapter.plan_catalogue_coverage(cat, **pins)
        scope = dict(pins,expected_plan_sha256=hashlib.sha256(plan).hexdigest())
        shards, complete = [], []
        for sh,version in zip(json.loads(plan)['shards'],(1,2,3)):
            events = stream(sh,fragment=True)
            i = sh['first_id']
            selected = dict(events[1],ref='/Logo.gif',target='http://example.com/Logo.gif',
                            tier='exact',method='same-source-exact',
                            selected_identity='a'*64+':0',selected_sha256='b'*64)
            absent = dict(events[1],ordinal=2,ref=f'/missing{i}',
                          target=f'http://example.com/missing{i}',
                          tier='not-captured',method='not-captured')
            fragment = dict(events[1],ordinal=3)
            events = [events[0],selected,absent,fragment,
                      dict(events[-2],references=3),dict(events[-1],references=3)]
            directory = base/f'shard{version}'
            stores.build_shard_store(events,plan,cat,directory,storage_version=version,
                                     shard=sh['shard'],**scope)
            shards.append(dict(shard=sh['shard'],directory=directory,
                               expected_database_sha256=file_digest(directory/stores.DATABASE),
                               expected_receipt_sha256=file_digest(directory/stores.RECEIPT)))
            complete.extend(events[:-1])
        complete.append(dict(event='build-end',protocol=cq.DEPENDENCY_VERSION,
                             sources=3,references=9))
        baseline = base/'complete'
        receipt = cq.build_dependency_store(complete,cat,baseline,
                    expected_manifest_sha256=pins['manifest_sha256'],
                    expected_catalogue_sha256=pins['catalogue_sha256'])
        return cat,plan,scope,shards,baseline,receipt,missing,affine

    def test_global_pages_match_complete_store_and_nonempty_audits(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cat,plan,scope,shards,baseline,receipt,missing,affine = self.build(base)
            directory = base/'collection'
            seal = collection.seal_collection(plan,cat,shards,directory,**scope)
            pin = file_digest(directory/collection.MARKER)
            self.assertEqual((seal['references'],seal['missing'],seal['affine']),(9,3,3))
            for key,values in (('missing',missing),('affine',affine)):
                self.assertEqual(seal[key+'_sha256'],
                    hashlib.sha256(b''.join(coverage._canonical(v) for v in values)).hexdigest())
            with cq.DependencyQueries(baseline,
                    expected_manifest_sha256=scope['manifest_sha256'],
                    expected_database_sha256=receipt['database_sha256'],
                    expected_catalogue_sha256=scope['catalogue_sha256']) as q:
                expected = [dict(id=i,source_identity=identity,ordinal=ordinal,status=status,
                                 reference=json.loads(raw))
                            for i,identity,ordinal,status,raw in q.reference_rows()]
            def page(**kwargs):
                return queries.reference_page(directory,plan,cat,shards,
                        expected_collection_sha256=pin,**scope,**kwargs)
            for size in (1,2,4,9,100):
                cursor = None
                actual = []
                while True:
                    result = page(cursor=cursor,limit=size)
                    actual.extend(result['rows'])
                    cursor = result['next_cursor']
                    if cursor is None:
                        break
                self.assertEqual(actual,expected)
            first = page(limit=4)
            cursor = first['next_cursor']
            self.assertEqual(cursor['after'],4)
            for bad in (dict(cursor,collection_sha256='0'*64),dict(cursor,after=True),
                        dict(cursor,after=10),dict(cursor,protocol='wrong'),dict(cursor,extra=1)):
                with self.assertRaises(ValueError):
                    page(cursor=bad)
            with self.assertRaises(ValueError):
                queries.reference_page(directory,plan,cat,shards,
                    expected_collection_sha256='0'*64,cursor=cursor,**scope)
            with self.assertRaises(ValueError):
                queries.reference_page(directory,plan,cat,shards[:-1],
                    expected_collection_sha256=pin,cursor=cursor,**scope)

    def test_equal_count_wrong_nonempty_affinity_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cat,plan,scope,shards,*_ = self.build(base,wrong_audit=True)
            with self.assertRaisesRegex(ValueError,'audit stream mismatch'):
                collection.seal_collection(plan,cat,shards,base/'bad',**scope)
            self.assertFalse((base/'bad').exists())
