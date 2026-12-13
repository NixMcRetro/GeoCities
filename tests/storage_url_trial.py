"""Exact synthetic historical URL identity index; not an HTTP parser or server."""
import json
import sqlite3
from contextlib import closing
import time

from storage_comparison_trial import BACKENDS, canonical, compare, put, sync_dir, usage
from storage_scaling_trial import COUNT, rows_for, retrieve

# Distinct literal byte identities: no percent decoding, query parsing, or
# lowercasing, even of the authority, in this first exact-key experiment.
KEYS = (
    "http://synthetic.invalid/Area/Case",
    "http://synthetic.invalid/Area/case",
    "http://synthetic.invalid/Area/file%3Fq",
    "http://synthetic.invalid/Area/file?q",
    "http://synthetic.invalid/Area/a%2Fb",
    "http://synthetic.invalid/Area/a/b",
    "http://synthetic.invalid/Area/%FF",
    "http://synthetic.invalid/Area/",
    "http://synthetic.invalid/Area/index.html",
    "http://SYNTHETIC.invalid/Area/Case",
    "http://synthetic.invalid/Area/%ff",
    "http://synthetic.invalid/Area/a%252Fb",
)
MISSING = "http://synthetic.invalid/Area/missing"
MAX_KEY = 512
MAX_REQUESTS = 64


def key_bytes(value):
    if type(value) is not str or not 1 <= len(value) <= MAX_KEY:
        raise ValueError("Bounded synthetic URL key required")
    try:
        raw = value.encode("ascii")
    except UnicodeEncodeError as e:
        raise ValueError("Non-ASCII synthetic key") from e
    if any(c <= 32 or c >= 127 for c in raw):
        raise ValueError("Invalid synthetic URL key byte")
    return raw


def fixture(profile):
    return [(dict(m, url_identity=KEYS[i % len(KEYS)]), p)
            for i, (m, p) in enumerate(rows_for(profile))]


def index_trial(root, kind, rows, queries):
    """Measure a separate common URL index; verify against a linear oracle."""
    if root.exists() or kind not in ("json", "sqlite") or len(rows) != COUNT:
        raise ValueError("Fresh fixed synthetic index required")
    if not 1 <= len(queries) <= MAX_REQUESTS:
        raise ValueError("Bounded query count required")
    pairs = [(key_bytes(m["url_identity"]), m["ordinal"]) for m, _ in rows]
    if [i for _, i in pairs] != list(range(COUNT)):
        raise ValueError("Unexpected ordinal sequence")
    keys = [key_bytes(q) for q in queries]
    root.mkdir()
    t = time.monotonic_ns()
    if kind == "json":
        grouped = {}
        for k, i in pairs:
            grouped.setdefault(k.decode("ascii"), []).append(i)
        put(root / "urls.json", canonical(grouped))
    else:
        with closing(sqlite3.connect(root / "urls.sqlite")) as con, con:
            con.execute("PRAGMA journal_mode=DELETE")
            con.execute("PRAGMA synchronous=FULL")
            con.execute("CREATE TABLE urls (key BLOB NOT NULL, ordinal INTEGER NOT NULL, "
                        "PRIMARY KEY(key, ordinal)) WITHOUT ROWID")
            con.executemany("INSERT INTO urls VALUES (?,?)", pairs)
    sync_dir(root)
    sync_dir(root.parent)
    write_ns = time.monotonic_ns() - t
    t = time.monotonic_ns()
    con = None
    try:
        if kind == "json":
            grouped = json.loads((root / "urls.json").read_bytes())
            observed = sorted((key_bytes(k), i) for k, ids in grouped.items() for i in ids)
            def lookup(k):
                return grouped.get(k.decode("ascii"), [])
        else:
            con = sqlite3.connect((root / "urls.sqlite").as_uri() + "?mode=ro", uri=True)
            if con.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise ValueError("URL index integrity failure")
            observed = con.execute("SELECT key,ordinal FROM urls ORDER BY key,ordinal").fetchall()
            def lookup(k):
                return [i for (i,) in con.execute(
                    "SELECT ordinal FROM urls WHERE key=? ORDER BY ordinal", (k,))]
        if observed != sorted(pairs):
            raise ValueError("URL index occurrence mismatch")
        setup_ns = time.monotonic_ns() - t
        samples, results = [], []
        for q, k in zip(queries, keys):
            t = time.monotonic_ns()
            ids = lookup(k)
            samples.append(time.monotonic_ns() - t)
            # Independent full scan over input metadata; do not infer a winner.
            expected = [m["ordinal"] for m, _ in rows if m["url_identity"] == q]
            if ids != expected:
                raise ValueError("URL result mismatch")
            results.append(ids)
        samples.sort()
        return usage(root) | dict(write_ns=write_ns, setup_verify_ns=setup_ns,
            requests=len(queries), matches=sum(map(len, results)),
            median_ns=samples[len(samples)//2], p95_ns=samples[(95*len(samples)+99)//100-1],
            all_verified=True), results
    finally:
        if con is not None:
            con.close()


def run_profile(root, profile):
    rows = fixture(profile)
    queries = list(KEYS) + [MISSING] + list(reversed(KEYS)) + [MISSING]
    evidence = {}
    result_sets = []
    for kind in ("json", "sqlite"):
        evidence[kind], results = index_trial(root / kind, kind, rows, queries)
        result_sets.append(results)
    if result_sets[0] != result_sets[1]:
        raise ValueError("Index disagreement")
    order = [i for ids in result_sets[0] for i in ids]
    # Exactly two complete passes, so reuse the existing bounded backend reader.
    stores = {}
    for backend in BACKENDS:
        path = root / backend
        stores[backend] = compare(path, backend, rows) | retrieve(path, backend, rows, order)
    return dict(indexes=evidence, stores=stores, misses=sum(not x for x in result_sets[0]),
                distinct_keys=len(KEYS), occurrences=len(rows))
