"""Persistent, manifest-bound synthetic cohort and response lookup."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
import sqlite3
from storage_capture_time_trial import MAX_ROWS
from storage_capture_index_trial import Reader, stamp
from storage_resource_time_trial import REDIRECTS
from storage_comparison_trial import canonical, sha, put, sync_dir
from storage_url_resolution_trial import lookup_key

COLUMNS="ordinal,host,target,state,start,end,digest,cohort_state,issuer,crawl_id,status,location,record_sha256"


def records(trial):
    result=[]
    for m in trial.records():
        i=m["ordinal"]
        r=trial.index.rows[i]
        host,target=lookup_key(r.url)
        state,bounds=r.chronology()
        start,end=bounds or (None,None)
        issuer,crawl_id=m["cohort_key"] or (None,None)
        result.append((i,host,target,state,stamp(start),stamp(end),r.digest,
            m["cohort_state"],issuer,crawl_id,m["response"]["status"],
            m["response"]["location"],sha(canonical(m))))
    return result


def create(root,trial,pin):
    trial.verify(trial.manifest(),pin)
    if root.exists():
        raise ValueError("Fresh synthetic cohort index required")
    root.mkdir()
    with closing(sqlite3.connect(root/"captures.sqlite")) as con:
        con.execute("PRAGMA journal_mode=DELETE")
        con.execute("PRAGMA synchronous=FULL")
        con.execute("CREATE TABLE captures (ordinal INTEGER PRIMARY KEY,"
                    "host TEXT NOT NULL,target TEXT NOT NULL,state TEXT NOT NULL,"
                    "start TEXT NOT NULL,end TEXT NOT NULL,digest TEXT NOT NULL,"
                    "cohort_state TEXT NOT NULL,issuer TEXT,crawl_id TEXT,status INTEGER,"
                    "location TEXT,record_sha256 TEXT NOT NULL)")
        con.execute("CREATE INDEX timeline ON captures(host,target,state,start,ordinal)")
        con.execute("CREATE INDEX cohort ON captures(host,target,state,start,cohort_state,issuer,crawl_id,ordinal)")
        con.executemany("INSERT INTO captures VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",records(trial))
        con.commit()
    put(root/"manifest.sha256",pin.encode("ascii"))
    sync_dir(root)
    sync_dir(root.parent)


@contextmanager
def verified_open(root,trial,pin):
    trial.verify(trial.manifest(),pin)
    if {p.name for p in root.iterdir()}!={"captures.sqlite","manifest.sha256"}:
        raise ValueError("Unexpected cohort index artifacts")
    if (root/"manifest.sha256").read_bytes()!=pin.encode("ascii"):
        raise ValueError("Cohort index pin mismatch")
    with closing(sqlite3.connect((root/"captures.sqlite").as_uri()+"?mode=ro",uri=True)) as con:
        if con.execute("PRAGMA integrity_check").fetchone()!=("ok",):
            raise ValueError("Cohort index integrity failure")
        observed=con.execute("SELECT "+COLUMNS+" FROM captures ORDER BY ordinal LIMIT ?",
                             (MAX_ROWS+1,)).fetchall()
        if observed!=records(trial):
            raise ValueError("Cohort index semantic mismatch")
        yield CohortReader(con)


@dataclass(frozen=True)
class CohortDecision:
    state: str
    anchor: str
    ordinals: tuple
    other_exact: tuple
    earlier: tuple
    future: tuple
    uncertain: tuple
    response: tuple | None


def decision(anchor,anchor_state,selected,other,earlier,future,uncertain,variants):
    response=None
    if anchor_state!="claimed":
        state="anchor-"+anchor_state
    elif not selected:
        state="no-cohort-match"
    elif len(variants)!=1:
        state="ambiguous"
    else:
        _,status,location=next(iter(variants))
        response=(status,location)
        if status is None:
            state="unknown-status"
        elif status in REDIRECTS:
            state="redirect" if location else "missing-location"
        else:
            state="exact"
    return CohortDecision(state,anchor,tuple(selected),tuple(other),tuple(earlier),
                          tuple(future),tuple(uncertain),response)


class CohortReader(Reader):
    def response(self,ordinal):
        r=self.con.execute("SELECT status,location FROM captures WHERE ordinal=?",(ordinal,)).fetchone()
        if r is None:
            raise ValueError("Unknown occurrence")
        return r

    def cohort(self,anchor_ordinal,url):
        if type(anchor_ordinal) is not int:
            raise ValueError("Invalid anchor")
        anchor=self.con.execute("SELECT state,start,cohort_state,issuer,crawl_id FROM captures "
                                "WHERE ordinal=?",(anchor_ordinal,)).fetchone()
        if anchor is None or anchor[0]!="instant":
            raise ValueError("Precisely dated anchor required")
        _,at,anchor_state,issuer,crawl=anchor
        key=lookup_key(url)
        selected=[]
        variants=set()
        if anchor_state=="claimed":
            for i,d,s,l in self.con.execute("SELECT ordinal,digest,status,location FROM captures "
                    "WHERE host=? AND target=? AND state='instant' AND start=? "
                    "AND cohort_state='claimed' AND issuer=? AND crawl_id=? ORDER BY ordinal",
                    (*key,at,issuer,crawl)):
                selected.append(i)
                variants.add((d,s,l))
        exact=[];earlier=[];future=[];uncertain=[]
        selected_set=set(selected)
        for i,state,start in self.con.execute("SELECT ordinal,state,start FROM captures "
                "WHERE host=? AND target=? ORDER BY ordinal",key):
            if state!="instant":
                uncertain.append(i)
            elif start<at:
                earlier.append(i)
            elif start>at:
                future.append(i)
            elif i not in selected_set:
                exact.append(i)
        return decision(at,anchor_state,selected,exact,earlier,future,uncertain,variants)
