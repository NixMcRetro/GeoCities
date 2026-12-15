"""Bounded synthetic collection acceptance, separate from publication.

Authenticate every expected shard and compare exact global audit streams.
No payload access, cursor API, regeneration or operational authority.
"""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from . import catalogue_queries as cq
from . import dependency_coverage as coverage
from . import dependency_catalogue_coverage as adapter
from . import dependency_shard_store as stores
from .catalogue import file_digest, unique_pairs

MARKER = 'collection-seal.json'
MAX_SEAL_BYTES = 1024**2


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _separate(a, b):
    return a != b and a not in b.parents and b not in a.parents


def _audit(rows, event, digest):
    row = next(rows, None)
    raw = coverage._canonical(event)
    _require(row is not None and coverage._canonical(
        json.loads(row[0], object_pairs_hook=unique_pairs)) == raw,
        'Collection audit stream mismatch')
    digest.update(raw)


def _verify(plan_data, catalogue_directory, shards, scope):
    catalogue_directory = Path(catalogue_directory).resolve()
    # The plan, including its expected shard count, is independently rederived.
    plan = adapter.verify_catalogue_coverage(plan_data, catalogue_directory, **scope)
    _require(type(shards) in (list, tuple) and len(shards) == len(plan['shards']),
             'Collection shard count mismatch')
    entries, directories = [], []
    main_bytes = 0
    for index, item in enumerate(shards, 1):
        _require(type(item) is dict and set(item) == {
            'shard','directory','expected_database_sha256','expected_receipt_sha256'}
            and type(item['shard']) is int and item['shard'] == index,
            'Collection shard order or descriptor mismatch')
        directory = Path(item['directory']).resolve()
        _require(_separate(directory, catalogue_directory)
                 and all(_separate(directory, other) for other in directories),
                 'Overlapping collection shard directories')
        database = directory/stores.DATABASE
        _require(database.is_file() and not database.is_symlink(), 'Missing shard database')
        size = database.stat().st_size
        main_bytes += size
        _require(0 < size and main_bytes <= cq.MAX_DEPENDENCY_DATABASE,
                 'Aggregate database budget exceeded')
        pins = {k: coverage._pin(item[k]) for k in (
            'expected_database_sha256','expected_receipt_sha256')}
        entries.append((index, directory, size, pins))
        directories.append(directory)

    sources = references = skipped = event_bytes = missing = affine = 0
    counts = Counter()
    missing_hash, affine_hash, reference_hash = sha256(), sha256(), sha256()
    descriptors = []
    with cq.CatalogueQueries(catalogue_directory,
            expected_manifest_sha256=scope['manifest_sha256'],
            expected_database_sha256=scope['catalogue_sha256']) as catalogue:
        missing_rows = iter(catalogue.db.execute('SELECT raw FROM missing ORDER BY id'))
        affine_rows = iter(catalogue.db.execute('SELECT raw FROM affine ORDER BY seq'))
        expected_counts = catalogue.db.execute(
            "SELECT raw FROM metadata WHERE key='resolution_counts'").fetchone()
        _require(expected_counts is not None, 'Missing catalogue outcome counts')
        for index, directory, size, pins in entries:
            receipt = stores.verify_shard_store(directory, plan_data, catalogue_directory,
                                                **pins, **scope, shard=index)
            obs = receipt['observation']
            _require(receipt['database_bytes'] == size, 'Shard size changed')
            offset = references
            sources += obs['sources']
            references += obs['references']
            skipped += obs['skipped_sources']
            event_bytes += obs['event_bytes']
            counts.update(obs['outcome_counts'])
            _require(sources <= cq.MAX_DEPENDENCY_SOURCES
                     and references <= cq.MAX_DEPENDENCY_REFERENCES
                     and event_bytes <= cq.MAX_DEPENDENCY_INPUT,
                     'Aggregate observation budget exceeded')
            # Reopen only one verified shard at a time. Under the trusted
            # quiescent-input contract, verify its pin before and after use.
            database = directory/stores.DATABASE
            cq._dependency_sidecars(database)
            _require(file_digest(database) == pins['expected_database_sha256'],
                     'Shard changed before audit')
            local_missing = local_affine = local_refs = 0
            current = None
            with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as db:
                db.execute('PRAGMA query_only=ON')
                db.execute('PRAGMA trusted_schema=OFF')
                db.execute('BEGIN')
                for event in stores._read_events(db, plan_data, index, receipt['storage_version']):
                    typ = event['event']
                    if typ == 'source-start':
                        current = catalogue.source_member(event['source_identity'])
                        _require(current is not None, 'Unknown audit source')
                    elif typ == 'reference':
                        local_refs += 1
                        reference_hash.update(coverage._canonical(dict(
                            source_id=current['id'], reference=event)))
                        if event['method'] == 'local-fragment':
                            continue
                        selected = event['selected_identity']
                        if selected is None:
                            missing += 1
                            local_missing += 1
                            _audit(missing_rows, dict(id=missing, source=current['url'],
                                source_id=current['id'], source_archive_sha256=current['archive_sha256'],
                                target=event['target'], role=event['role'], reason=event['method']),
                                missing_hash)
                        elif event['method'].startswith('same-source-'):
                            target = catalogue.source_member(selected)
                            _require(target is not None, 'Unknown affinity target')
                            affine += 1
                            local_affine += 1
                            _audit(affine_rows, dict(source_id=current['id'], target_id=target['id'],
                                target=event['target'], role=event['role'], method=event['method']),
                                affine_hash)
            cq._dependency_sidecars(database)
            _require(file_digest(database) == pins['expected_database_sha256'],
                     'Shard changed during audit')
            _require((local_refs, local_missing, local_affine) ==
                     (obs['references'], obs['missing'], obs['affine']), 'Shard audit count mismatch')
            descriptors.append(dict(shard=index, first_id=receipt['first_id'],
                last_id=receipt['last_id'], storage_version=receipt['storage_version'],
                database_sha256=pins['expected_database_sha256'],
                receipt_sha256=pins['expected_receipt_sha256'], database_bytes=size,
                reference_offset=offset, references=obs['references'],
                observation_sha256=obs['observation_sha256']))
        _require(next(missing_rows, None) is None and next(affine_rows, None) is None,
                 'Trailing collection audit rows')
        _require(coverage._canonical(json.loads(expected_counts[0], object_pairs_hook=unique_pairs))
                 == coverage._canonical(dict(counts)), 'Collection outcome counts mismatch')
    _require((sources, skipped) == (plan['text_sources'], plan['skipped_sources']),
             'Collection source coverage mismatch')
    seal = dict(protocol='dependency-collection-seal-v1',
                plan_sha256=scope['expected_plan_sha256'],
                manifest_sha256=scope['manifest_sha256'], catalogue_sha256=scope['catalogue_sha256'],
                sources=sources, skipped_sources=skipped, references=references,
                event_bytes=event_bytes, database_bytes=main_bytes, missing=missing, affine=affine,
                outcome_counts=dict(counts), missing_sha256=missing_hash.hexdigest(),
                affine_sha256=affine_hash.hexdigest(), references_sha256=reference_hash.hexdigest(),
                shards=descriptors)
    _require(len(coverage._canonical(seal)) <= MAX_SEAL_BYTES, 'Collection seal byte budget')
    return seal


def seal_collection(plan_data, catalogue_directory, shards, output, **scope):
    """Create a distinct marker exclusively after all verification succeeds."""
    output = Path(output).resolve()
    seal = _verify(plan_data, catalogue_directory, shards, scope)
    _require(_separate(output, Path(catalogue_directory).resolve())
             and all(_separate(output, Path(item['directory']).resolve()) for item in shards),
             'Collection output must be separate')
    output.mkdir(mode=0o700)
    with (output/MARKER).open('xb') as stream:
        stream.write(coverage._canonical(seal))
    return seal


def verify_collection(directory, plan_data, catalogue_directory, shards, *,
                      expected_collection_sha256, **scope):
    """Reauthenticate the complete ordered projection from external pins."""
    pin = coverage._pin(expected_collection_sha256)
    directory = Path(directory).resolve()
    marker = directory/MARKER
    _require(marker.is_file() and not marker.is_symlink()
             and 0 < marker.stat().st_size <= MAX_SEAL_BYTES, 'Invalid collection marker')
    _require(not (directory/'complete.json').exists()
             and not (directory/'complete.json').is_symlink(), 'Unexpected complete-store marker')
    with marker.open('rb') as stream:
        raw = stream.read(MAX_SEAL_BYTES+1)
    _require(len(raw) <= MAX_SEAL_BYTES and coverage._digest(raw) == pin,
             'Collection marker fixity mismatch')
    actual = _verify(plan_data, catalogue_directory, shards, scope)
    _require(raw == coverage._canonical(actual), 'Collection seal projection mismatch')
    return actual
