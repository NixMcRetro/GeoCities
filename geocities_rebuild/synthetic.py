"""Bounded deterministic synthetic occurrences, not an archive importer."""
from dataclasses import dataclass, asdict
import hashlib
import json

MAX_OCCURRENCES = 10_000
MAX_BYTES = 64 * 1024 * 1024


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


def payload(seed, object_id):
    size = (128, 512, 2048, 8192, 16384)[object_id % 5]
    return hashlib.shake_256(f"synthetic-v1:{seed}:{object_id}".encode()).digest(size)


def corpus(count=MAX_OCCURRENCES, seed=42, budget=MAX_BYTES):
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
    for i in range(count):
        # Deliberate repeated payloads and same-path different captures.
        oid = i % max(1, count // 3)
        data = payload(seed, oid)
        total += len(data)
        if total > budget:
            raise ValueError("Generated occurrence payload limit")
        digest = hashlib.sha256(data).hexdigest()
        objects.setdefault(digest, data)
        rows.append(Occurrence(i, ("main", "supplement")[i % 2], i,
                               ("www.geocities.com", "au.geocities.com", "geocities.com")[i % 3],
                               paths[i % len(paths)],
                               b"N=D" if i % len(paths) == 10 else None,
                               946684800000000000 + i, digest, len(data)))
    validate(rows, objects, budget)
    return rows, objects


def validate(rows, objects, budget=MAX_BYTES):
    if not 1 <= len(rows) <= MAX_OCCURRENCES or not 1 <= budget <= MAX_BYTES:
        raise ValueError("Manifest limits")
    if sum(r.size for r in rows) > budget:
        raise ValueError("Payload budget")
    if len({r.id for r in rows}) != len(rows) or len({(r.collection, r.member) for r in rows}) != len(rows):
        raise ValueError("Duplicate occurrence identity")
    if set(objects) != {r.sha256 for r in rows}:
        raise ValueError("Object coverage mismatch")
    for digest, data in objects.items():
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Object fixity mismatch")
    for r in rows:
        if (not isinstance(r.path, bytes) or not r.path.startswith(b"/") or
                b"\x00" in r.path or (r.query is not None and not isinstance(r.query, bytes)) or
                type(r.mtime_ns) is not int or r.size != len(objects[r.sha256])):
            raise ValueError("Invalid occurrence")


def manifest_digest(rows):
    records = [dict(asdict(r), path=r.path.hex(),
                    query=None if r.query is None else r.query.hex()) for r in rows]
    return hashlib.sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
