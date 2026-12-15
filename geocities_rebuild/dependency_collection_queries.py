"""Experimental bounded reference pages over independently pinned collections.

The complete collection is reverified on each call. No publication authority,
payload access, probe union or production integration is provided here.
"""
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from . import catalogue_queries as cq
from . import dependency_collection as collection
from . import dependency_coverage as coverage
from . import dependency_shard_store as stores
from .catalogue import file_digest, unique_pairs


def reference_page(directory, plan_data, catalogue_directory, shards, *,
                   expected_collection_sha256, cursor=None, limit=50, **scope):
    """Return global parser-ordered references, with a seal-bound continuation.

    An independent expected collection pin is mandatory even on continuation.
    A cursor is a position, not authority to select a different collection.
    Reverify all shards before returning any page, including empty pages.
    Retain only a bounded page and open at most one shard at a time.
    """
    pin = coverage._pin(expected_collection_sha256)
    cq.bounded_page(0, limit)
    after = 0
    if cursor is not None:
        if (type(cursor) is not dict or set(cursor) != {'protocol','collection_sha256','after'}
                or cursor['protocol'] != 'dependency-collection-reference-cursor-v1'
                or cursor['collection_sha256'] != pin
                or type(cursor['after']) is not int or cursor['after'] < 1):
            raise ValueError('Invalid collection reference cursor')
        after = cursor['after']
    seal = collection.verify_collection(directory, plan_data, catalogue_directory, shards,
                                        expected_collection_sha256=pin, **scope)
    if after > seal['references']:
        raise ValueError('Collection cursor outside reference range')
    rows = []
    for item, descriptor in zip(shards, seal['shards']):
        offset = descriptor['reference_offset']
        count = descriptor['references']
        if offset + count <= after:
            continue
        database = Path(item['directory']).resolve()/stores.DATABASE
        database_pin = descriptor['database_sha256']
        cq._dependency_sidecars(database)
        if file_digest(database) != database_pin:
            raise ValueError('Shard changed before reference page')
        version = descriptor['storage_version']
        sql = ('SELECT id,source,ordinal,status,raw FROM refs WHERE id>? ORDER BY id LIMIT ?'
               if version == 1 else
               'SELECT r.id,s.identity,r.ordinal,r.status,r.raw FROM refs r '
               'JOIN sources s ON s.id=r.source WHERE r.id>? ORDER BY r.id LIMIT ?')
        local_after = max(0, after-offset)
        remaining = min(limit-len(rows), count-local_after)
        with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as db:
            db.execute('PRAGMA query_only=ON')
            db.execute('PRAGMA trusted_schema=OFF')
            db.execute('BEGIN')
            selected = db.execute(sql, (local_after, remaining)).fetchall()
            if len(selected) != remaining:
                raise ValueError('Incomplete collection reference page')
            for i, (local_id, identity, ordinal, status, raw) in enumerate(selected, 1):
                if local_id != local_after+i:
                    raise ValueError('Collection reference position mismatch')
                rows.append(dict(id=offset+local_id, source_identity=identity,
                                 ordinal=ordinal, status=status,
                                 reference=json.loads(raw, object_pairs_hook=unique_pairs)))
        cq._dependency_sidecars(database)
        if file_digest(database) != database_pin:
            raise ValueError('Shard changed during reference page')
        if len(rows) == limit:
            break
    if len(rows) != min(limit, seal['references']-after):
        raise ValueError('Incomplete collection reference page')
    end = after+len(rows)
    next_cursor = (dict(protocol='dependency-collection-reference-cursor-v1',
                        collection_sha256=pin, after=end)
                   if end < seal['references'] else None)
    return dict(rows=rows, next_cursor=next_cursor)
