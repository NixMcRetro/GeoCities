"""Synthetic-only storage comparison. Each backend runs in a fresh process."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import resource
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time

from .synthetic import corpus, manifest_digest, PROFILES

BACKENDS = ("loose", "blob", "packed")


class Store:
    def __init__(self, root, backend):
        if backend not in BACKENDS:
            raise ValueError("Unknown backend")
        self.root, self.backend = Path(root), backend
        self.root.mkdir(exist_ok=True)
        self.db = sqlite3.connect(self.root / "catalogue.sqlite")
        self.pack_path = self.root / "objects.pack"
        self.sampled_db_journal_bytes = 0
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA journal_mode=DELETE")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS object (
          sha TEXT PRIMARY KEY, size INTEGER NOT NULL, payload BLOB, pack_offset INTEGER);
        CREATE TABLE IF NOT EXISTS occurrence (
          id INTEGER PRIMARY KEY, collection TEXT NOT NULL, member INTEGER NOT NULL,
          host TEXT NOT NULL, path BLOB NOT NULL, query BLOB, mtime_ns INTEGER NOT NULL,
          sha TEXT NOT NULL REFERENCES object(sha), archive_id TEXT NOT NULL,
          member_path BLOB NOT NULL, original_host TEXT NOT NULL,
          UNIQUE(collection, archive_id, member));
        CREATE INDEX IF NOT EXISTS exact_key ON occurrence(host,path,query);
        """)

    def path(self, digest):
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("Invalid digest")
        return self.root / "objects" / digest[:2] / digest

    @staticmethod
    def sync_dir(path):
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def write_loose(self, digest, data):
        p = self.path(digest)
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists():
            if p.read_bytes() != data:
                raise ValueError("Existing loose object corrupt")
            return
        # Owned disposable single-writer store. An interrupted temporary is
        # retained, not mistaken for a published object.
        with tempfile.NamedTemporaryFile(dir=p.parent, prefix=".partial-", delete=False) as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.link(f.name, p)
        self.sync_dir(p.parent)
        os.unlink(f.name)
        self.sync_dir(p.parent)
        self.sync_dir(p.parent.parent)
        self.sync_dir(self.root)

    def append_packed(self, data):
        # Append-only single-writer synthetic pack. Uncommitted tails remain
        # unreferenced, never silently truncated. Sync before publishing offset.
        with self.pack_path.open("ab") as stream:
            offset = stream.tell()
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        self.sync_dir(self.root)
        return offset

    def sample_db_journal(self):
        # Lower bound, sampled immediately before commit; not a true high-water.
        size = sum(p.stat().st_blocks * 512 for p in self.root.glob("catalogue.sqlite*"))
        self.sampled_db_journal_bytes = max(self.sampled_db_journal_bytes, size)

    def ingest(self, rows, objects, crash_after=None):
        for start in range(0, len(rows), 250):
            with self.db:
                for r in rows[start:start + 250]:
                    data = objects[r.sha256]
                    if hashlib.sha256(data).hexdigest() != r.sha256:
                        raise ValueError("Input fixity failure")
                    existing = self.db.execute("SELECT size FROM object WHERE sha=?", (r.sha256,)).fetchone()
                    if existing is None:
                        if self.backend == "loose":
                            self.write_loose(r.sha256, data)
                        offset = self.append_packed(data) if self.backend == "packed" else None
                        self.db.execute("INSERT INTO object VALUES (?,?,?,?)",
                                        (r.sha256, r.size, data if self.backend == "blob" else None, offset))
                    elif existing != (r.size,) or self.read(r.sha256) != data:
                        raise ValueError("Object mismatch")
                    record = (r.id, r.collection, r.member, r.host.lower(), r.path, r.query, r.mtime_ns, r.sha256, r.archive_id, r.member_path, r.host)
                    previous = self.db.execute("SELECT * FROM occurrence WHERE id=?", (r.id,)).fetchone()
                    if previous is None:
                        self.db.execute("INSERT INTO occurrence VALUES (?,?,?,?,?,?,?,?,?,?,?)", record)
                    elif previous != record:
                        raise ValueError("Occurrence identity conflict")
                    if crash_after == r.id:
                        os._exit(73)  # synthetic worker only; uncommitted batch
                self.sample_db_journal()
        return len(rows)

    def read(self, digest):
        if self.backend == "loose":
            return self.path(digest).read_bytes()
        row = self.db.execute("SELECT payload,pack_offset,size FROM object WHERE sha=?", (digest,)).fetchone()
        if row is None:
            raise ValueError("Missing object")
        if self.backend == "packed":
            _, offset, size = row
            if offset is None or offset < 0 or size < 0:
                raise ValueError("Invalid pack extent")
            with self.pack_path.open("rb") as stream:
                stream.seek(offset)
                data = stream.read(size)
            if len(data) != size:
                raise ValueError("Truncated pack extent")
            return data
        return row[0]

    def lookup(self, r):
        return self.db.execute(
            "SELECT id,sha FROM occurrence WHERE host=? AND path=? AND query IS ? ORDER BY id",
            (r.host.lower(), r.path, r.query)).fetchall()

    def verify(self, rows, objects):
        expected = [(r.id,r.collection,r.member,r.host.lower(),r.path,r.query,r.mtime_ns,r.sha256,r.archive_id,r.member_path,r.host)
                    for r in rows]
        if self.db.execute("SELECT * FROM occurrence ORDER BY id").fetchall() != expected:
            raise ValueError("Occurrence mismatch")
        if self.db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or self.db.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("Database integrity failure")
        actual = dict(self.db.execute("SELECT sha,size FROM object"))
        if actual != {k:len(v) for k,v in objects.items()}:
            raise ValueError("Object catalogue mismatch")
        for digest, expected_data in objects.items():
            if self.read(digest) != expected_data:
                raise ValueError("Stored fixity failure")

    def close(self):
        self.db.close()


def footprint(root):
    entries = [root, *root.rglob("*")]
    stats = [p.stat() for p in entries]
    return {"logical_bytes": sum(s.st_size for s,p in zip(stats, entries) if p.is_file()),
            "allocated_bytes": sum(s.st_blocks * 512 for s in stats),
            "inodes": len({(s.st_dev,s.st_ino) for s in stats})}


def percentiles(samples):
    s = sorted(samples)
    return {"p50_us": statistics.median(s)/1000,
            "p95_us": s[(95*len(s)+99)//100-1]/1000}


def worker(root, backend, count, seed, crash=False, resume=False, profile='collision-heavy'):
    rows, objects = corpus(count, seed, profile=profile)
    store = Store(root, backend)
    if resume:
        # The synthetic crash occurs before its batch commits; validate the
        # entire committed prefix before attempting to resume. Loose objects
        # from the rolled-back batch may exist but must not be published rows.
        prefix_count = (min(count-1, 260) // 250) * 250
        prefix = rows[:prefix_count]
        prefix_objects = {r.sha256: objects[r.sha256] for r in prefix}
        store.verify(prefix, prefix_objects)
    start = time.perf_counter()
    store.ingest(rows, objects, min(count-1, 260) if crash else None)
    elapsed = time.perf_counter() - start
    store.verify(rows, objects)
    if resume:
        store.close()
        return {"recovery": "pass", "verified_committed_prefix": prefix_count,
                "recovered_pack_unreferenced_bytes": (
                    store.pack_path.stat().st_size - sum(map(len, objects.values()))
                    if backend == "packed" else None)}
    rng = random.Random(seed)
    samples, reads = [], []
    for r in rng.sample(rows, min(1000, count)):
        start = time.perf_counter_ns()
        hits = store.lookup(r)
        samples.append(time.perf_counter_ns() - start)
        if (r.id, r.sha256) not in hits:
            raise ValueError("Exact lookup lost occurrence")
        start = time.perf_counter_ns()
        data = store.read(r.sha256)
        reads.append(time.perf_counter_ns()-start)
        if hashlib.sha256(data).hexdigest() != r.sha256:
            raise ValueError("Read fixity failure")
    start = time.perf_counter()
    for r in rows:
        store.read(r.sha256)
    sequential = time.perf_counter()-start
    store.close()
    return dict(footprint(Path(root)), backend=backend, profile=profile, occurrences=count,
                sampled_db_journal_allocated_bytes=store.sampled_db_journal_bytes,
                unique_objects=len(objects), unique_payload_bytes=sum(map(len,objects.values())),
                occurrence_payload_bytes=sum(r.size for r in rows),
                manifest_sha256=manifest_digest(rows), ingestion_seconds=elapsed,
                occurrences_per_second=count/elapsed, exact_lookup=percentiles(samples),
                random_payload_read=percentiles(reads), sequential_seconds=sequential,
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                integrity="pass", sqlite_version=sqlite3.sqlite_version,
                python_version=platform.python_version(), platform=platform.platform())


def run(count=10_000, seed=42, profile='collision-heavy'):
    # All writes occur only in an owned temporary directory.
    with tempfile.TemporaryDirectory(prefix="geocities-synthetic-") as temp:
        results = []
        for backend in BACKENDS:
            cmd = [sys.executable, "-m", __name__ if __name__ != "__main__" else "geocities_rebuild.storage_benchmark"]
            def invoke(root, mode):
                return subprocess.run(cmd + ["--worker", str(root), "--backend", backend,
                                             "--count", str(count), "--seed", str(seed), "--profile", profile, mode],
                                      capture_output=True, text=True, timeout=180)
            fresh = invoke(Path(temp)/backend, "--fresh")
            fresh.check_returncode()
            result = json.loads(fresh.stdout)
            interrupted = invoke(Path(temp)/(backend+"-recovery"), "--crash")
            if interrupted.returncode != 73:
                raise RuntimeError(f"Expected interruption: {interrupted.stderr}")
            recovered = invoke(Path(temp)/(backend+"-recovery"), "--resume")
            recovered.check_returncode()
            result.update(json.loads(recovered.stdout))
            results.append(result)
        if len({r["manifest_sha256"] for r in results}) != 1:
            raise ValueError("Backend inputs differ")
        return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--profile", choices=PROFILES, default="collision-heavy")
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--backend", choices=BACKENDS)
    modes = parser.add_mutually_exclusive_group()
    for mode in ("fresh", "crash", "resume"):
        modes.add_argument("--"+mode, action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker is not None:
        # Internal subprocess interface: only accept our own fresh temp parent.
        if not args.worker.parent.name.startswith("geocities-synthetic-") or args.worker.is_symlink():
            parser.error("Worker requires a disposable synthetic workspace")
        if args.worker.exists() and not args.resume:
            parser.error("Worker refuses existing store")
        print(json.dumps(worker(args.worker, args.backend, args.count, args.seed, args.crash, args.resume, args.profile)))
    else:
        print(json.dumps(run(args.count, args.seed, args.profile), indent=2))


if __name__ == "__main__":
    main()
