"""Persistent synthetic temporal metadata index, separate from payload storage."""
from contextlib import contextmanager, closing
from dataclasses import asdict
import sqlite3
import time

from storage_capture_time_trial import CaptureIndex, Group, Timeline, AsOf, instant, MAX_ROWS
from storage_comparison_trial import canonical, sha, put, sync_dir, usage
from storage_url_resolution_trial import lookup_key

# SQLite TEXT binary ordering is chronological for this fixed UTC dialect.
def stamp(d):
    return d.isoformat(timespec="seconds").replace("+00:00","Z") if d else ""


def records(rows):
    ref = CaptureIndex(rows)
    result = []
    for i, r in sorted(ref.rows.items()):
        host, target = lookup_key(r.url)
        state, bounds = r.chronology()
        start, end = bounds or (None, None)
        meta = dict(ordinal=i, url=r.url, raw_name_hex=r.raw_name_hex,
                    member_mtime_ns=r.member_mtime_ns, size=len(r.payload),
                    digest=r.digest, evidence=[asdict(e) for e in r.evidence])
        result.append((i, host, target, state, stamp(start), stamp(end), r.digest,
                       canonical(meta)))
    return result


COLUMNS = "ordinal,host,target,state,start,end,digest,meta"


def create(root, rows):
    expected = records(rows)
    if root.exists():
        raise ValueError("Fresh synthetic stage required")
    root.mkdir()
    with closing(sqlite3.connect(root/"captures.sqlite")) as con:
        con.execute("PRAGMA journal_mode=DELETE")
        con.execute("PRAGMA synchronous=FULL")
        con.execute("CREATE TABLE captures (ordinal INTEGER PRIMARY KEY, "
                    "host TEXT NOT NULL, target TEXT NOT NULL, state TEXT NOT NULL, "
                    "start TEXT NOT NULL, end TEXT NOT NULL, digest TEXT NOT NULL, "
                    "meta BLOB NOT NULL)")
        con.execute("CREATE INDEX timeline ON captures(host,target,state,start,ordinal)")
        con.executemany("INSERT INTO captures VALUES (?,?,?,?,?,?,?,?)", expected)
        con.commit()
    # Separate parent-known pin for the synthetic index; not an authenticity proof.
    put(root/"manifest.sha256", manifest(expected).encode("ascii"))
    sync_dir(root)
    sync_dir(root.parent)


def manifest(entries):
    return sha(canonical([list(r[:-1])+[r[-1].hex()] for r in entries]))


@contextmanager
def verified_open(root, rows):
    expected = records(rows)
    if {p.name for p in root.iterdir()} != {"captures.sqlite","manifest.sha256"}:
        raise ValueError("Unexpected index artifacts")
    if (root/"manifest.sha256").read_bytes() != manifest(expected).encode("ascii"):
        raise ValueError("Temporal manifest mismatch")
    with closing(sqlite3.connect((root/"captures.sqlite").as_uri()+"?mode=ro",uri=True)) as con:
        if con.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("Temporal SQLite integrity failure")
        observed = con.execute("SELECT "+COLUMNS+" FROM captures ORDER BY ordinal LIMIT ?",
                               (MAX_ROWS+1,)).fetchall()
        if observed != expected:
            raise ValueError("Temporal record mismatch")
        yield Reader(con)


class Reader:
    """Trusted synthetic namespace only; verification is at open, not immutability."""
    def __init__(self, con):
        self.con = con

    def _groups(self, url, clause="", args=()):
        key = lookup_key(url)
        rows = self.con.execute(
            "SELECT start,ordinal,digest FROM captures "
            "WHERE host=? AND target=? AND state='instant' "+clause+
            " ORDER BY start,ordinal", (*key,*args))
        grouped = {}
        for date, i, digest in rows:
            grouped.setdefault(date, []).append((i,digest))
        return tuple(Group(instant(date),tuple(i for i,_ in items),
                           len({d for _,d in items})>1)
                     for date,items in grouped.items())

    def _other(self, url, clause="", args=()):
        key = lookup_key(url)
        intervals = tuple((instant(a),instant(b),i) for a,b,i in self.con.execute(
            "SELECT start,end,ordinal FROM captures "
            "WHERE host=? AND target=? AND state='interval' "+clause+
            " ORDER BY start,end,ordinal",(*key,*args)))
        def ids(state):
            return tuple(i for (i,) in self.con.execute(
                "SELECT ordinal FROM captures WHERE host=? AND target=? AND state=? "
                "ORDER BY ordinal",(*key,state)))
        return intervals,ids("unknown"),ids("disputed")

    def timeline(self,url):
        return Timeline(self._groups(url),*self._other(url))

    def as_of(self,url,at):
        requested = instant(at)
        latest = self.con.execute(
            "SELECT start FROM captures WHERE host=? AND target=? AND state='instant' "
            "AND start<=? ORDER BY start DESC LIMIT 1",(*lookup_key(url),stamp(requested))).fetchone()
        groups = self._groups(url,"AND start=?",(latest[0],)) if latest else ()
        return AsOf(requested,groups[0] if groups else None,*self._other(url))

    def range(self,url,start,end):
        lo,hi=instant(start),instant(end)
        if lo>=hi:
            raise ValueError("Non-empty half-open range required")
        return Timeline(self._groups(url,"AND start>=? AND start<?",(stamp(lo),stamp(hi))),
                        *self._other(url,"AND start<? AND end>?",(stamp(hi),stamp(lo))))


def compare_queries(root, rows, queries):
    oracle = CaptureIndex(rows)
    t=time.monotonic_ns()
    create(root,rows)
    write=time.monotonic_ns()-t
    t=time.monotonic_ns()
    with verified_open(root,rows) as reader:
        setup=time.monotonic_ns()-t
        samples=[]
        for method,args in queries:
            expected=getattr(oracle,method)(*args)
            t=time.monotonic_ns()
            observed=getattr(reader,method)(*args)
            samples.append(time.monotonic_ns()-t)
            if observed!=expected:
                raise ValueError("Temporal lookup disagreement")
    samples.sort()
    return usage(root)|dict(write_ns=write,setup_verify_ns=setup,
        requests=len(samples),median_ns=samples[len(samples)//2],
        p95_ns=samples[(95*len(samples)+99)//100-1],verified=True,
        manifest_sha256=manifest(records(rows)))
