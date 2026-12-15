"""Bounded metadata-only dependency coverage planning (experimental).

Callers supply the ordered rows of an independently authenticated catalogue.
This module does not open a catalogue, read payloads, or seal a dependency store.
"""
import hashlib
import json
import re

MAX_SOURCES = 10_000
MAX_ROWS = 500_000
MAX_PAYLOAD_BYTES = 128 * 1024**2
MAX_SHARD_PAYLOAD_BYTES = 32 * 1024**2
MAX_SHARDS = 256
MAX_PLAN_BYTES = 8 * 1024**2
MAX_TEXT = 8 * 1024**2


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _integer(value):
    _require(type(value) is int and 0 <= value < 2**63, 'Invalid catalogue integer')
    return value


def _pin(value):
    _require(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value), 'Invalid digest')
    return value


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(',', ':'), allow_nan=False).encode('ascii') + b'\n'


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def plan_coverage(rows, *, manifest_sha256, catalogue_sha256,
                  shard_sources, shard_payload_bytes):
    """Return canonical plan bytes, never a coverage or publication receipt.

    Rows must be the full trusted occurrence stream in ascending catalogue ID
    order (including non-text rows). Payload sizes bound planning work only;
    complete reference, event and database budgets remain writer obligations.
    """
    manifest_sha256, catalogue_sha256 = _pin(manifest_sha256), _pin(catalogue_sha256)
    _require(type(shard_sources) is int and 1 <= shard_sources <= MAX_SOURCES,
             'Invalid shard source target')
    _require(type(shard_payload_bytes) is int and 1 <= shard_payload_bytes <= MAX_SHARD_PAYLOAD_BYTES,
             'Invalid shard payload target')
    shards, current, seen = [], [], set()
    previous = -1
    count = total = current_bytes = skipped = scanned = 0

    def finish():
        nonlocal current, current_bytes
        if current:
            _require(len(shards) < MAX_SHARDS, 'Shard count budget exceeded')
            shards.append(dict(shard=len(shards)+1, first_id=current[0]['id'],
                               last_id=current[-1]['id'], sources=current,
                               payload_bytes=current_bytes))
            current, current_bytes = [], 0

    for row in rows:
        scanned += 1
        _require(scanned <= MAX_ROWS and isinstance(row, dict), 'Catalogue scan budget or row')
        oid = _integer(row.get('id'))
        _require(oid > previous, 'Catalogue order or duplicate row')
        previous = oid
        name = row.get('presentation')
        _require(name is None or isinstance(name, str), 'Invalid presentation')
        if not name or not name.endswith(('/page.html', '/style.css')):
            continue
        identity = _pin(row.get('archive_sha256')) + ':' + str(_integer(row.get('member_ordinal')))
        _require(identity not in seen, 'Duplicate text occurrence')
        seen.add(identity)
        size = _integer(row.get('size'))
        digest = _pin(row.get('sha256'))
        reason = row.get('presentation_skipped')
        _require((size > MAX_TEXT and reason == 'text size limit') or
                 (size <= MAX_TEXT and reason is None), 'Invalid skipped text metadata')
        _require(size <= shard_payload_bytes, 'Single source exceeds shard payload target')
        count += 1
        total += size
        _require(count <= MAX_SOURCES and total <= MAX_PAYLOAD_BYTES,
                 'Aggregate planning budget exceeded')
        if len(current) == shard_sources or current_bytes + size > shard_payload_bytes:
            finish()
        current.append(dict(id=oid, identity=identity, payload_sha256=digest, size=size,
                            kind='html' if name.endswith('/page.html') else 'css',
                            expected='skipped-text-limit' if reason else 'parser-required'))
        current_bytes += size
        skipped += int(reason is not None)
    finish()
    plan = dict(protocol='dependency-coverage-plan-v1', manifest_sha256=manifest_sha256,
                catalogue_sha256=catalogue_sha256, shard_sources=shard_sources,
                shard_payload_bytes=shard_payload_bytes, scanned_rows=scanned,
                text_sources=count, skipped_sources=skipped, payload_bytes=total,
                shards=shards)
    data = _canonical(plan)
    _require(len(data) <= MAX_PLAN_BYTES, 'Plan byte budget exceeded')
    return data


def verify_coverage(data, rows, *, expected_plan_sha256, manifest_sha256,
                    catalogue_sha256, shard_sources, shard_payload_bytes):
    """Compare exact canonical bytes against independently supplied full rows.

    The caller must independently pin the plan and authenticate the catalogue.
    No plan-supplied limits, membership or input pins are trusted.
    """
    _require(type(data) is bytes and 0 < len(data) <= MAX_PLAN_BYTES, 'Invalid plan bytes')
    _require(_digest(data) == _pin(expected_plan_sha256), 'Plan fixity mismatch')
    expected = plan_coverage(rows, manifest_sha256=manifest_sha256,
                             catalogue_sha256=catalogue_sha256,
                             shard_sources=shard_sources, shard_payload_bytes=shard_payload_bytes)
    _require(data == expected, 'Coverage plan mismatch')
    return json.loads(expected)
