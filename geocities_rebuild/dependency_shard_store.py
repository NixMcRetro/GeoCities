"""Experimental synthetic shard storage, separate from complete stores.

No payload reads or publication authority. An individual shard cannot attest
collection coverage, aggregate budgets, global audit parity or parser completeness.
Inputs and scratch must be trusted and quiescent, as for the existing store.
"""
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3

from . import catalogue_queries as cq
from . import dependency_coverage as coverage
from .catalogue import file_digest, packed, unique_pairs
from .dependency_shard_observations import verify_shard_observations

SHARD_APPLICATION = 0x47435331  # GCS1, not GCD1
DATABASE = 'shard.sqlite3'
RECEIPT = 'shard-receipt.json'
MAX_RECEIPT = 65536


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _status_probes(event):
    if event['ref'].startswith('#'):
        return 'local-fragment', None
    probes = cq.reference_probes(event['target'], event['charset'])
    return ('indexed' if probes is not None else 'unclassified'), probes


def _store_events(events, db, version):
    """Only insert an event after the scope validator has consumed it."""
    source_id = ref_id = 0
    identity = None
    for event in events:
        # Detach the JSON value from caller-owned mutable containers.
        event = json.loads(coverage._canonical(event), object_pairs_hook=unique_pairs)
        yield event
        typ = event['event']
        if typ == 'source-start':
            source_id += 1
            identity = event['source_identity']
            values = (identity, event['payload_sha256'], event['kind'])
            if version == 1:
                db.execute('INSERT INTO sources(identity,payload,kind) VALUES(?,?,?)', values)
            else:
                db.execute('INSERT INTO sources(id,identity,payload,kind) VALUES(?,?,?,?)',
                           (source_id, *values))
        elif typ == 'reference':
            ref_id += 1
            status, probes = _status_probes(event)
            db.execute('INSERT INTO refs VALUES(?,?,?,?,?)',
                       (ref_id, identity if version == 1 else source_id,
                        event['ordinal'], status, packed(event)))
            if probes is not None:
                for mode, keys in enumerate(probes):
                    for host, path in sorted(keys):
                        if version == 3:
                            cq._insert_adaptive_probe(db, mode, host, path, ref_id)
                        else:
                            db.execute('INSERT INTO probes VALUES(?,?,?,?)',
                                       (mode, host, path, ref_id))
        elif typ == 'source-end':
            db.execute('UPDATE sources SET coverage=?,charset=?,references_count=? WHERE identity=?',
                       (event['coverage'], event['charset'], event['references'], identity))


def _schema(db):
    return db.execute('SELECT type,name,tbl_name,sql FROM sqlite_schema '
                      'ORDER BY type,name').fetchall()


def _read_events(db, plan_data, shard, version):
    # This generator is only consumed after independent plan verification.
    scope = json.loads(plan_data)['shards'][shard-1]
    expected = scope['sources']
    count = db.execute('SELECT COUNT(*) FROM sources').fetchone()[0]
    refs = db.execute('SELECT COUNT(*) FROM refs').fetchone()[0]
    _require(count == len(expected) and count <= cq.MAX_DEPENDENCY_SOURCES
             and refs <= cq.MAX_DEPENDENCY_REFERENCES, 'Shard count mismatch')
    sql = ('SELECT id,source,ordinal,status,raw FROM refs ORDER BY id' if version == 1 else
           'SELECT r.id,s.identity,r.ordinal,r.status,r.raw FROM refs r '
           'JOIN sources s ON s.id=r.source ORDER BY r.id')
    rows = iter(db.execute(sql))
    next_row = next(rows, None)
    total_refs = total_probes = 0
    for i, source in enumerate(expected, 1):
        identity = source['identity']
        row = db.execute('SELECT payload,kind,coverage,charset,references_count '
                         'FROM sources WHERE identity=?', (identity,)).fetchone()
        _require(row is not None, 'Shard source missing')
        if version != 1:
            _require(db.execute('SELECT id FROM sources WHERE identity=?',
                                (identity,)).fetchone() == (i,), 'Shard source order mismatch')
        payload, kind, state, charset, n = row
        _require(type(n) is int and 0 <= n <= refs-total_refs, 'Shard source reference count')
        yield dict(event='source-start', source_identity=identity, payload_sha256=payload, kind=kind)
        for ordinal in range(1, n+1):
            total_refs += 1
            _require(next_row is not None and next_row[:3] == (total_refs, identity, ordinal),
                     'Shard reference ordering mismatch')
            _, _, _, status, raw = next_row
            _require(isinstance(raw, str) and len(raw) <= cq.MAX_DEPENDENCY_EVENT,
                     'Shard raw event budget')
            event = json.loads(raw, object_pairs_hook=unique_pairs)
            _require(packed(event) == raw, 'Noncanonical shard reference')
            yield event
            actual_status, probes = _status_probes(event)
            _require(status == actual_status, 'Shard reference status mismatch')
            if probes is not None:
                for mode, keys in enumerate(probes):
                    for host, path in keys:
                        total_probes += 1
                        _require(db.execute('SELECT 1 FROM probes WHERE mode=? AND host=? '
                                            'AND path=? AND ref_id=?',
                                            (mode, host, path, total_refs)).fetchone() == (1,),
                                 'Shard probe missing')
            next_row = next(rows, None)
        yield dict(event='source-end', source_identity=identity, coverage=state,
                   charset=charset, references=n)
    _require(next_row is None and total_refs == refs, 'Extra shard references')
    _require(db.execute('SELECT COUNT(*) FROM probes').fetchone() == (total_probes,),
             'Extra shard probes')
    yield dict(event='shard-end', protocol='dependency-shard-observations-v1',
               shard=shard, sources=count, references=total_refs)


def _inspect(database, plan_data, catalogue_directory, version, expected_database_sha256, scope):
    schema = cq._dependency_storage_schema(version)
    pin = coverage._pin(expected_database_sha256)
    _require(database.is_file() and not database.is_symlink(), 'Invalid shard database')
    size = database.stat().st_size
    _require(0 < size <= cq.MAX_DEPENDENCY_DATABASE, 'Shard database budget')
    cq._dependency_sidecars(database)
    _require(file_digest(database) == pin, 'Shard database fixity mismatch')
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('BEGIN')
        cq._check_database_budget(db, cq.MAX_DEPENDENCY_DATABASE, size)
        header = tuple(db.execute('PRAGMA '+key).fetchone()[0]
                       for key in ('application_id','user_version'))
        _require(header == (SHARD_APPLICATION, version), 'Shard database header mismatch')
        with closing(sqlite3.connect(':memory:')) as trusted:
            trusted.executescript(schema)
            _require(_schema(db) == _schema(trusted), 'Shard database schema mismatch')
        _require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
                 and db.execute('PRAGMA foreign_key_check').fetchone() is None,
                 'Shard database integrity mismatch')
        if version == 3:
            cq._verify_adaptive_partition(db)
        summary = verify_shard_observations(
            _read_events(db, plan_data, scope['shard'], version), plan_data,
            catalogue_directory, **scope)
    cq._dependency_sidecars(database)
    _require(file_digest(database) == pin, 'Shard database changed during verification')
    shard = json.loads(plan_data)['shards'][scope['shard']-1]
    return dict(protocol='dependency-shard-receipt-v1', storage_version=version,
                database_sha256=pin, database_bytes=size, first_id=shard['first_id'],
                last_id=shard['last_id'], observation=summary)


def build_shard_store(events, plan_data, catalogue_directory, output, *,
                      storage_version=1, **scope):
    """Write a fresh bounded shard, independently recheck it, and seal last.

    The caller must still enforce collection-wide aggregate ceilings before
    combining shards. No existing complete.json marker is emitted.
    """
    schema = cq._dependency_storage_schema(storage_version)
    catalogue_directory, output = Path(catalogue_directory).resolve(), Path(output).resolve()
    _require(output != catalogue_directory and output not in catalogue_directory.parents
             and catalogue_directory not in output.parents, 'Shard output must be separate')
    if storage_version == 3 and shutil.disk_usage(output.parent).free < 2*cq.MAX_DEPENDENCY_DATABASE:
        raise cq.CandidateLimit('Insufficient adaptive dependency scratch capacity')
    output.mkdir(mode=0o700)
    database = output/DATABASE
    with closing(sqlite3.connect(database)) as db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA journal_mode=DELETE')
        cq._configure_database_budget(db, cq.MAX_DEPENDENCY_DATABASE)
        db.executescript(schema)
        db.execute(f'PRAGMA application_id={SHARD_APPLICATION}')
        db.execute(f'PRAGMA user_version={storage_version}')
        with db:
            summary = verify_shard_observations(_store_events(events, db, storage_version),
                                                plan_data, catalogue_directory, **scope)
    cq._dependency_sidecars(database)
    receipt = _inspect(database, plan_data, catalogue_directory, storage_version,
                       file_digest(database), scope)
    _require(receipt['observation'] == summary, 'Shard write/read observation mismatch')
    raw = coverage._canonical(receipt)
    _require(len(raw) <= MAX_RECEIPT, 'Shard receipt budget')
    database.chmod(0o400)
    # Publish exclusively, only after independent readback. Interrupted or
    # malformed marker bytes are rejected by the reader; no durability claim.
    with (output/RECEIPT).open('xb') as stream:
        stream.write(raw)
    return receipt


def verify_shard_store(directory, plan_data, catalogue_directory, *,
                       expected_database_sha256, expected_receipt_sha256, **scope):
    """Authenticate a scoped receipt and rederive its complete projection.

    Both pins are external authority, not values learned from the receipt.
    The returned receipt does not grant full-store or collection acceptance.
    """
    database_pin = coverage._pin(expected_database_sha256)
    receipt_pin = coverage._pin(expected_receipt_sha256)
    directory = Path(directory).resolve()
    marker = directory/RECEIPT
    _require(marker.is_file() and not marker.is_symlink()
             and 0 < marker.stat().st_size <= MAX_RECEIPT, 'Invalid shard receipt')
    _require(not (directory/'complete.json').exists()
             and not (directory/'complete.json').is_symlink(), 'Unexpected complete-store marker')
    with marker.open('rb') as stream:
        raw = stream.read(MAX_RECEIPT+1)
    _require(len(raw) <= MAX_RECEIPT and coverage._digest(raw) == receipt_pin,
             'Shard receipt fixity mismatch')
    claimed = json.loads(raw, object_pairs_hook=unique_pairs)
    _require(isinstance(claimed, dict), 'Invalid shard receipt object')
    actual = _inspect(directory/DATABASE, plan_data, catalogue_directory,
                      claimed.get('storage_version'), database_pin, scope)
    _require(raw == coverage._canonical(actual), 'Shard receipt projection mismatch')
    return actual
