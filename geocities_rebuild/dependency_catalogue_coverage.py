"""Experimental coverage adapter for independently pinned catalogue metadata.

This adapter never opens reconstruction payloads or produces a store receipt.
It uses the existing catalogue opener and its trusted, quiescent-input contract.
"""
from contextlib import closing
import json

from . import dependency_coverage as coverage
from .catalogue import open_catalogue, unique_pairs


def _rows(db):
    for oid, archive, ordinal, presentation, raw in db.execute(
            'SELECT id,archive,ordinal,presentation,raw FROM occurrences ORDER BY id'):
        row = json.loads(raw, object_pairs_hook=unique_pairs)
        if (not isinstance(row, dict) or type(row.get('id')) is not int
                or row['id'] != oid or row.get('archive_sha256') != archive
                or type(row.get('member_ordinal')) is not int
                or row['member_ordinal'] != ordinal
                or row.get('presentation') != presentation):
            raise ValueError('Catalogue row projection mismatch')
        yield row


def _open(directory, manifest_sha256, catalogue_sha256, legacy_manifest):
    # Both independent pins are mandatory, even for a sealed catalogue.
    return open_catalogue(directory, legacy_manifest=legacy_manifest,
                          expected_manifest_sha256=coverage._pin(manifest_sha256),
                          expected_database_sha256=coverage._pin(catalogue_sha256))


def plan_catalogue_coverage(directory, *, manifest_sha256, catalogue_sha256,
                            shard_sources, shard_payload_bytes, legacy_manifest=None):
    """Derive the plan from every row of one pinned read-only snapshot."""
    with closing(_open(directory, manifest_sha256, catalogue_sha256, legacy_manifest)) as db:
        return coverage.plan_coverage(_rows(db), manifest_sha256=manifest_sha256,
            catalogue_sha256=catalogue_sha256, shard_sources=shard_sources,
            shard_payload_bytes=shard_payload_bytes)


def verify_catalogue_coverage(data, directory, *, expected_plan_sha256,
                              manifest_sha256, catalogue_sha256, shard_sources,
                              shard_payload_bytes, legacy_manifest=None):
    """Reopen and independently rederive a plan, not a shard or collection seal."""
    with closing(_open(directory, manifest_sha256, catalogue_sha256, legacy_manifest)) as db:
        return coverage.verify_coverage(data, _rows(db), expected_plan_sha256=expected_plan_sha256,
            manifest_sha256=manifest_sha256, catalogue_sha256=catalogue_sha256,
            shard_sources=shard_sources, shard_payload_bytes=shard_payload_bytes)
