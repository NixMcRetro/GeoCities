"""Bounded deterministic synthetic occurrences, not an archive importer."""
from dataclasses import dataclass, asdict
import hashlib
import json

MAX_OCCURRENCES = 10_000
MAX_BYTES = 64 * 1024 * 1024
PROFILES = ('collision-heavy', 'mostly-unique', 'tiny', 'mixed-media')


@dataclass(frozen=True)
class Occurrence:
    id: int
    collection: str
    member: int
    host: str
    path: bytes
    query: bytes | None
    mtime_ns: int
    sha256: str
    size: int
    archive_id: str
    member_path: bytes


def payload(seed, object_id, profile):
    if profile == "tiny":
        size = (64, 128, 256, 512, 1024)[object_id % 5]
    elif profile == "mixed-media":
        size = 262144 if object_id % 100 == 0 else (128, 512, 2048, 4096, 8192)[object_id % 5]
    else:
        size = (128, 512, 2048, 8192, 16384)[object_id % 5]
    domain = "synthetic-v1" if profile == "collision-heavy" else "synthetic-v2:" + profile
    return hashlib.shake_256(f"{domain}:{seed}:{object_id}".encode()).digest(size)


def corpus(count=MAX_OCCURRENCES, seed=42, budget=MAX_BYTES, profile='collision-heavy'):
    if profile not in PROFILES:
        raise ValueError('Unknown profile')
    if type(count) is not int or not 1 <= count <= MAX_OCCURRENCES:
        raise ValueError("Occurrence limit")
    if type(budget) is not int or not 1 <= budget <= MAX_BYTES:
        raise ValueError("Payload limit")
    rows, objects = [], {}
    total = 0
    paths = (b"/Athens/Olympus/Photo.gif", b"/Athens/Olympus/PHOTO.GIF",
             b"/athens/olympus/photo.gif", b"/YahooID/MixedUser/index.html",
             b"/YahooID/mixeduser/index.html", b"/Eureka/Mine/2901/\xe1.htm",
             b"/cafe\xe9.html", b"/cafe\xc3\xa9.html", b"/a/index.html?N=D",
             b"/a/index.html%3FN=D", b"/a/index.html", b"/a/",
             b"/a/links/links/links/index.htm", b"/odd\nname|'.htm")
    unique = max(1, count // 3 if profile == "collision-heavy" else
                 count * 9 // 10 if profile == "mostly-unique" else
                 count // 2 if profile == "tiny" else count * 3 // 4)
    for i in range(count):
        oid = i % unique
        data = payload(seed, oid, profile)
        total += len(data)
        if total > budget:
            raise ValueError("Generated occurrence payload limit")
        digest = hashlib.sha256(data).hexdigest()
        objects.setdefault(digest, data)
        key_id = i-1 if profile != "collision-heavy" and i % 20 == 19 else i
        path = paths[key_id % len(paths)]
        if profile != "collision-heavy":
            path = f"/site-{key_id//50:04d}/d{key_id%7}/entry-{key_id:05d}".encode() + path
        host = ("www.geocities.com", "au.geocities.com", "geocities.com")[key_id % 3]
        if profile != "collision-heavy" and i % 11 == 0:
            host = host.upper()
        collection = ("main", "supplement")[i % 2]
        archive = f"{collection}-synthetic-{i//1000:02d}"
        query = b"N=D" if key_id % len(paths) == 10 else None
        member_path = b"capture/" + host.encode("ascii") + path
        if query is not None:
            member_path += b"%3F" + query
        rows.append(Occurrence(i, collection, i, host, path, query,
                               946684800000000000 + i, digest, len(data),
                               archive, member_path))
    validate(rows, objects, budget)
    return rows, objects


def validate(rows, objects, budget=MAX_BYTES):
    if not 1 <= len(rows) <= MAX_OCCURRENCES or not 1 <= budget <= MAX_BYTES:
        raise ValueError("Manifest limits")
    if sum(r.size for r in rows) > budget:
        raise ValueError("Payload budget")
    if len({r.id for r in rows}) != len(rows) or len({(r.collection, r.archive_id, r.member) for r in rows}) != len(rows):
        raise ValueError("Duplicate occurrence identity")
    if set(objects) != {r.sha256 for r in rows}:
        raise ValueError("Object coverage mismatch")
    for digest, data in objects.items():
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Object fixity mismatch")
    for r in rows:
        if (not isinstance(r.path, bytes) or not r.path.startswith(b"/") or
                b"\x00" in r.path or (r.query is not None and not isinstance(r.query, bytes)) or
                not isinstance(r.member_path, bytes) or not r.member_path or
                b"\x00" in r.member_path or not isinstance(r.archive_id, str) or not r.archive_id or
                not isinstance(r.host, str) or not r.host or not r.host.isascii() or
                type(r.mtime_ns) is not int or r.size != len(objects[r.sha256])):
            raise ValueError("Invalid occurrence")


def manifest_digest(rows):
    records = [dict(asdict(r), path=r.path.hex(), member_path=r.member_path.hex(),
                    query=None if r.query is None else r.query.hex()) for r in rows]
    return hashlib.sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
