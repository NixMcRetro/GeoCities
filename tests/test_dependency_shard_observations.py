"""Disposable scoped observation fixtures; no archive or native access."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from geocities_rebuild import dependency_coverage as coverage
from geocities_rebuild import dependency_catalogue_coverage as adapter
from geocities_rebuild import dependency_shard_observations as scoped
from geocities_rebuild.catalogue import build_catalogue, file_digest
from test_catalogue import fixture


def stream(shard, fragment=False):
    events = []
    refs = 0
    for source in shard['sources']:
        identity = source['identity']
        events.append(dict(event='source-start', source_identity=identity,
                           kind=source['kind'], payload_sha256=source['payload_sha256']))
        skip = source['expected'] == 'skipped-text-limit'
        n = int(fragment and not skip)
        if n:
            events.append(dict(event='reference', source_identity=identity, ordinal=1,
                ref='#test', target='#test', role='href', charset='utf-8', **scoped._LOCAL))
        events.append(dict(event='source-end', source_identity=identity,
                           coverage='skipped-text-limit' if skip else 'parser-complete',
                           charset=None if skip else 'utf-8', references=n))
        refs += n
    events.append(dict(event='shard-end', protocol='dependency-shard-observations-v1',
                       shard=shard['shard'], sources=len(shard['sources']), references=refs))
    return events


class ShardObservationTest(unittest.TestCase):
    def test_scope_empty_and_skipped(self):
        def row(i, size, skipped=None):
            return dict(id=i, archive_sha256='a'*64, member_ordinal=i,
                        sha256='b'*64, size=size, presentation=f'r/{i}/page.html',
                        presentation_skipped=skipped)
        data = coverage.plan_coverage([row(1, 0), row(2, coverage.MAX_TEXT+1, 'text size limit')],
            manifest_sha256='c'*64, catalogue_sha256='d'*64, shard_sources=2,
            shard_payload_bytes=coverage.MAX_TEXT+1)
        shard = json.loads(data)['shards'][0]
        events = stream(shard)
        result = scoped._summarise(events, shard, self.fail)
        self.assertEqual((result['sources'], result['references'], result['skipped_sources']), (2,0,1))
        self.assertEqual(result['observation_sha256'],
            hashlib.sha256(b''.join(coverage._canonical(e) for e in events)).hexdigest())
        self.assertEqual(result['protocol'], 'dependency-shard-observation-summary-v1')
        variants = [events[:-1], events[2:], events[:2]+events[:2]+events[2:],
                    events[2:4]+events[:2]+events[4:], events+events[-1:]]
        for index, key, value in ((0,'kind','css'), (0,'payload_sha256','0'*64),
                (1,'references',False), (1,'coverage','skipped-text-limit'),
                (3,'coverage','parser-complete'), (4,'event','build-end'),
                (4,'shard',2), (4,'sources',1)):
            bad = copy.deepcopy(events)
            bad[index][key] = value
            variants.append(bad)
        for i, bad in enumerate(variants):
            with self.subTest(case=i), self.assertRaises(ValueError):
                scoped._summarise(bad, shard, self.fail)

    def test_reference_resolution_and_refusals(self):
        shard = dict(shard=1, sources=[dict(identity='a'*64+':1', payload_sha256='b'*64,
                    kind='html', expected='parser-required')])
        events = stream(shard, fragment=True)
        self.assertEqual(scoped._summarise(events, shard, self.fail)['references'], 1)
        event = events[1]
        outcome = dict(tier='not-captured', method='not-captured', selected_identity=None,
                       selected_sha256=None, cross_archive_only=False)
        event.update(ref='x', target='http://example.invalid/x', **outcome)
        self.assertEqual(scoped._summarise(events, shard, lambda e: outcome)['missing'], 1)
        for key, value in (('ordinal',2), ('ordinal',True), ('charset','invalid-charset'),
                           ('method','exact'), ('cross_archive_only',0), ('role',''),
                           ('source_identity','wrong')):
            bad = copy.deepcopy(events)
            bad[1][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                scoped._summarise(bad, shard, lambda e: outcome)
        with self.assertRaisesRegex(ValueError, 'Unclassified'):
            def refuse(e):
                raise ValueError('Unclassified reference requires review')
            scoped._summarise(events, shard, refuse)
        def interrupted():
            yield from events[:-1]
            raise RuntimeError('interrupted')
        with self.assertRaisesRegex(RuntimeError, 'interrupted'):
            scoped._summarise(interrupted(), shard, lambda e: outcome)

    def test_independently_pinned_catalogue_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root, cat = base/'input', base/'catalogue'
            fixture(root, 6, 0)
            manifest = root/'manifest.json'
            obj = json.loads(manifest.read_text())
            for i in (1, 3, 5):
                obj['records'][i]['presentation'] = f'r/{i}/page.html'
            manifest.write_text(json.dumps(obj))
            build_catalogue(root, cat)
            pins = dict(manifest_sha256=file_digest(manifest),
                        catalogue_sha256=file_digest(cat/'catalogue.sqlite3'),
                        shard_sources=2, shard_payload_bytes=8)
            data = adapter.plan_catalogue_coverage(cat, **pins)
            args = dict(pins, expected_plan_sha256=hashlib.sha256(data).hexdigest(), shard=1)
            plan = json.loads(data)
            events = stream(plan['shards'][0], fragment=True)
            result = scoped.verify_shard_observations(events, data, cat, **args)
            self.assertEqual((result['sources'],result['references']), (2,2))
            self.assertEqual(result['plan_sha256'], args['expected_plan_sha256'])
            # The selected asset (catalogue row zero) is outside this text shard.
            # A shard-local lookup would incorrectly report it missing.
            resolved = copy.deepcopy(events)
            resolved[1].update(ref='/Logo.gif', target='http://example.com/Logo.gif',
                               tier='exact', method='exact',
                               selected_identity='a'*64+':0', selected_sha256='b'*64)
            result = scoped.verify_shard_observations(resolved, data, cat, **args)
            self.assertEqual(result['outcome_counts'], {'exact': 1})
            bad = copy.deepcopy(resolved)
            bad[1].update(tier='not-captured', method='not-captured',
                          selected_identity=None, selected_sha256=None)
            with self.assertRaises(ValueError):
                scoped.verify_shard_observations(bad, data, cat, **args)
            for key, value in (('shard',2), ('shard',True), ('shard',0),
                               ('expected_plan_sha256','0'*64), ('manifest_sha256','0'*64),
                               ('catalogue_sha256','0'*64)):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    scoped.verify_shard_observations(events, data, cat, **dict(args, **{key:value}))
            self.assertEqual(file_digest(cat/'catalogue.sqlite3'), pins['catalogue_sha256'])
