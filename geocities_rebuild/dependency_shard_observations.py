"""Experimental scoped observation validation, not a store or receipt.

A shard is never complete catalogue coverage. Only independently pinned full
catalogue metadata may determine its source membership and resolution outcomes.
The observation producer remains trusted for parser completeness.
"""
import codecs
from collections import Counter
from hashlib import sha256

from . import dependency_coverage as coverage
from .dependency_catalogue_coverage import _rows
from .catalogue_queries import (
    CatalogueQueries, MAX_DEPENDENCY_EVENT, MAX_DEPENDENCY_INPUT,
    MAX_DEPENDENCY_REFERENCES, observed_resolution,
)

_REFERENCE_FIELDS = frozenset((
    'event', 'source_identity', 'ordinal', 'ref', 'target', 'role', 'charset',
    'tier', 'method', 'selected_identity', 'selected_sha256', 'cross_archive_only',
))
_LOCAL = dict(tier='local-fragment', method='local-fragment',
              selected_identity=None, selected_sha256=None, cross_archive_only=False)


def _charset(value):
    if not isinstance(value, str) or not 0 < len(value) <= 128:
        raise ValueError('Invalid observation charset')
    try:
        codecs.lookup(value)
        ''.encode(value)
    except (LookupError, UnicodeError, TypeError, ValueError) as exc:
        raise ValueError('Invalid observation charset') from exc
    return value


def _same(event, expected):
    # Exact canonical equality also rejects bool/int substitution and extra keys.
    if coverage._canonical(event) != coverage._canonical(expected):
        raise ValueError('Scoped observation mismatch')


def _summarise(events, shard, resolve):
    """Validate one ordered stream against already verified membership.

    No result is returned until the distinct shard terminator and EOF have
    both been seen. No file, complete-store marker or publication is created.
    """
    sources = shard['sources']
    digest = sha256()
    pos = refs = source_refs = event_bytes = skipped = missing = affine = 0
    counts = Counter()
    current = charset = None
    ended = False
    for event in events:
        if ended or type(event) is not dict:
            raise ValueError('Invalid observation or event after shard end')
        raw = coverage._canonical(event)
        event_bytes += len(raw)
        if len(raw) > MAX_DEPENDENCY_EVENT or event_bytes > MAX_DEPENDENCY_INPUT:
            raise ValueError('Shard observation byte budget exceeded')
        digest.update(raw)
        typ = event.get('event')
        if typ == 'source-start':
            if current is not None or pos >= len(sources):
                raise ValueError('Unexpected shard source')
            current = sources[pos]
            _same(event, dict(event=typ, source_identity=current['identity'],
                             payload_sha256=current['payload_sha256'], kind=current['kind']))
            source_refs, charset = 0, None
        elif typ == 'reference':
            if (current is None or current['expected'] != 'parser-required'
                    or set(event) != _REFERENCE_FIELDS
                    or event['source_identity'] != current['identity']
                    or type(event['ordinal']) is not int
                    or event['ordinal'] != source_refs + 1
                    or not isinstance(event['ref'], str)
                    or not isinstance(event['target'], str)
                    or not isinstance(event['role'], str) or not event['role']
                    or type(event['cross_archive_only']) is not bool):
                raise ValueError('Unexpected scoped reference')
            encoding = _charset(event['charset'])
            if charset is not None and charset != encoding:
                raise ValueError('Reference charset mismatch')
            charset = encoding
            if refs >= MAX_DEPENDENCY_REFERENCES:
                raise ValueError('Shard reference budget exceeded')
            if event['ref'].startswith('#'):
                if event['target'] != event['ref']:
                    raise ValueError('Invalid local fragment')
                expected = _LOCAL
            else:
                expected = resolve(event)
            actual = {key: event[key] for key in _LOCAL}
            _same(actual, expected)
            refs += 1
            source_refs += 1
            method = expected['method']
            if method != 'local-fragment':
                counts[method] += 1
                if expected['cross_archive_only']:
                    counts['cross-archive-only'] += 1
                missing += int(expected['selected_identity'] is None)
                affine += int(method.startswith('same-source-'))
        elif typ == 'source-end':
            if current is None:
                raise ValueError('Unexpected source end')
            is_skipped = current['expected'] == 'skipped-text-limit'
            encoding = None if is_skipped else _charset(event.get('charset'))
            if (is_skipped and source_refs != 0) or (charset is not None and charset != encoding):
                raise ValueError('Scoped source charset or coverage mismatch')
            _same(event, dict(event=typ, source_identity=current['identity'],
                             coverage='skipped-text-limit' if is_skipped else 'parser-complete',
                             references=source_refs, charset=encoding))
            skipped += int(is_skipped)
            pos += 1
            current = None
        elif typ == 'shard-end':
            if current is not None or pos != len(sources):
                raise ValueError('Incomplete shard membership')
            _same(event, dict(event=typ, protocol='dependency-shard-observations-v1',
                             shard=shard['shard'], sources=pos, references=refs))
            ended = True
        else:
            raise ValueError('Unknown scoped event')
    if not ended:
        raise ValueError('Incomplete scoped observation stream')
    return dict(protocol='dependency-shard-observation-summary-v1',
                shard=shard['shard'], sources=pos, references=refs,
                skipped_sources=skipped, event_bytes=event_bytes,
                observation_sha256=digest.hexdigest(), outcome_counts=dict(counts),
                missing=missing, affine=affine)


def verify_shard_observations(events, plan_data, catalogue_directory, *,
                              expected_plan_sha256, manifest_sha256, catalogue_sha256,
                              shard_sources, shard_payload_bytes, shard):
    """Re-derive the plan and check outcomes using the same full pinned lookup.

    The returned summary is deliberately not a database receipt or collection
    seal. It says nothing about other shards or independent payload reparse.
    """
    manifest_sha256 = coverage._pin(manifest_sha256)
    catalogue_sha256 = coverage._pin(catalogue_sha256)
    expected_plan_sha256 = coverage._pin(expected_plan_sha256)
    with CatalogueQueries(catalogue_directory,
                          expected_manifest_sha256=manifest_sha256,
                          expected_database_sha256=catalogue_sha256) as catalogue:
        plan = coverage.verify_coverage(plan_data, _rows(catalogue.db),
            expected_plan_sha256=expected_plan_sha256, manifest_sha256=manifest_sha256,
            catalogue_sha256=catalogue_sha256, shard_sources=shard_sources,
            shard_payload_bytes=shard_payload_bytes)
        if type(shard) is not int or not 1 <= shard <= len(plan['shards']):
            raise ValueError('Unknown shard ordinal')
        summary = _summarise(events, plan['shards'][shard-1],
                             lambda event: observed_resolution(catalogue, event))
        return dict(summary, plan_sha256=expected_plan_sha256,
                    manifest_sha256=manifest_sha256, catalogue_sha256=catalogue_sha256)
