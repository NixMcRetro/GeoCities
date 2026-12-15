import hashlib
import json
import unittest
from unittest.mock import patch

from geocities_rebuild import dependency_coverage as coverage


class CoverageTest(unittest.TestCase):
    def row(self, i, size=4, name='r/page.html', **changes):
        return dict(id=i, archive_sha256='a'*64, member_ordinal=i,
                    sha256='b'*64, size=size, presentation=name, **changes)

    def args(self, **changes):
        return dict(dict(manifest_sha256='c'*64, catalogue_sha256='d'*64,
                         shard_sources=2, shard_payload_bytes=8), **changes)

    def verify(self, data, rows, **changes):
        return coverage.verify_coverage(data, iter(rows),
            expected_plan_sha256=hashlib.sha256(data).hexdigest(), **self.args(**changes))

    def test_order_membership_and_boundaries(self):
        rows = [self.row(0, name=None), self.row(1), self.row(3, name='r/asset.gif'),
                self.row(4, size=0, name='r/style.css'), self.row(9, size=8), self.row(10)]
        data = coverage.plan_coverage(iter(rows), **self.args())
        self.assertEqual(data, coverage.plan_coverage(iter(rows), **self.args()))
        p = self.verify(data, rows)
        self.assertEqual((p['scanned_rows'],p['text_sources'],p['payload_bytes']), (6,4,16))
        self.assertEqual([[s['id'] for s in x['sources']] for x in p['shards']], [[1,4],[9],[10]])
        self.assertEqual(p['shards'][0]['sources'][1]['expected'], 'parser-required')
        self.assertEqual(p['shards'][0]['sources'][1]['kind'], 'css')
        self.assertEqual(len({s['identity'] for x in p['shards'] for s in x['sources']}),4)

    def test_empty_and_skipped(self):
        self.assertEqual(self.verify(coverage.plan_coverage([],**self.args()),[])['shards'],[])
        rows=[self.row(1,size=coverage.MAX_TEXT+1,presentation_skipped='text size limit')]
        opts=self.args(shard_payload_bytes=coverage.MAX_TEXT+1)
        p=self.verify(coverage.plan_coverage(rows,**opts),rows,shard_payload_bytes=coverage.MAX_TEXT+1)
        self.assertEqual(p['skipped_sources'],1)
        self.assertEqual(p['shards'][0]['sources'][0]['expected'],'skipped-text-limit')

    def test_refuse_invalid_metadata_and_limits(self):
        bad=[[self.row(1),self.row(1)], [self.row(2),self.row(1)],
             [self.row(1),dict(self.row(2),member_ordinal=1)],
             [self.row(1,size=9)], [self.row(1,size=-1)], [self.row(1,size=True)],
             [dict(self.row(1),sha256='wrong')], [dict(self.row(1),id=True)],
             [self.row(1,presentation_skipped='text size limit')],
             [self.row(1,size=coverage.MAX_TEXT+1)]]
        for rows in bad:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                coverage.plan_coverage(rows,**self.args())
        for opts in [dict(shard_sources=0),dict(shard_sources=True),dict(shard_payload_bytes=0),
                     dict(shard_payload_bytes=coverage.MAX_SHARD_PAYLOAD_BYTES+1),dict(manifest_sha256='bad')]:
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                coverage.plan_coverage([],**self.args(**opts))
        rows=[self.row(1),self.row(2)]
        for name,limit,opts in [('MAX_ROWS',1,{}),('MAX_SOURCES',1,{}),
                ('MAX_PAYLOAD_BYTES',7,{}),('MAX_SHARDS',1,dict(shard_sources=1)),('MAX_PLAN_BYTES',10,{})]:
            with self.subTest(name=name), patch.object(coverage,name,limit), self.assertRaises(ValueError):
                coverage.plan_coverage(rows,**self.args(**opts))

    def test_repinned_tamper_and_wrong_authority(self):
        rows=[self.row(1),self.row(2),self.row(3)]
        data=coverage.plan_coverage(rows,**self.args())
        for change in ['missing','duplicate','reorder','range','pin','skip','extra']:
            p=json.loads(data)
            if change=='missing': p['shards'].pop()
            if change=='duplicate': p['shards'][0]['sources'].append(p['shards'][0]['sources'][0])
            if change=='reorder': p['shards'].reverse()
            if change=='range': p['shards'][0]['last_id']=999
            if change=='pin': p['catalogue_sha256']='e'*64
            if change=='skip': p['shards'][0]['sources'][0]['expected']='skipped-text-limit'
            if change=='extra': p['complete']=True
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.verify(coverage._canonical(p),rows)
        for altered in [data+b' ',data[:-1],b'{"protocol":1,"protocol":2}\n']:
            with self.assertRaises(ValueError): self.verify(altered,rows)
        with self.assertRaises(ValueError): self.verify(data,rows[:-1])
        with self.assertRaises(ValueError): self.verify(data,rows,shard_sources=1)
        with self.assertRaises(ValueError):
            coverage.verify_coverage(data,rows,expected_plan_sha256='0'*64,**self.args())


if __name__=='__main__':
    unittest.main()
