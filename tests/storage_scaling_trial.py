"""Bounded synthetic size-distribution and indexed retrieval experiment."""
from contextlib import ExitStack
import hashlib
import json
import random
import sqlite3
import time

from storage_comparison_trial import BACKENDS, CAP, canonical, compare, sha, warc_frame

PROFILES={
    "tiny":(0,1,31,127,511,1023),
    "block-boundary":(0,4095,4096,4097,8191,8192),
    "mixed":(0,31,511,4096,8192,16384,32768,1),
}
COUNT=192
REQUESTS=384


def rows_for(profile):
    if profile not in PROFILES:
        raise ValueError("Unknown synthetic profile")
    sizes=PROFILES[profile]
    names=(b"Case",b"case",b"duplicate",b"duplicate",b"line\nname",b"\xffraw")
    rows=[]
    for i in range(COUNT):
        n=sizes[i%len(sizes)]
        seed=hashlib.sha256((profile+":"+str(i%24)).encode("ascii")).digest()
        payload=(seed*((n+31)//32))[:n]
        rows.append((dict(ordinal=i,raw_name_hex=names[i%6].hex(),
            url_identity="synthetic.invalid/"+names[i%6].hex(),
            mtime_ns=1600000000000000000+i,size=n,sha256=sha(payload)),payload))
    if sum(len(p) for _,p in rows)>CAP:
        raise ValueError("Synthetic payload cap")
    return rows


def retrieve(root,backend,rows,order):
    """Compare warm repeated ordinal lookups, not URL resolution or cold IO."""
    if backend not in BACKENDS or len(rows)!=COUNT or len(order)!=REQUESTS:
        raise ValueError("Fixed retrieval trial required")
    if any(type(i) is not int or not 0<=i<COUNT for i in order):
        raise ValueError("Invalid request order")
    with ExitStack() as stack:
        start=time.monotonic_ns()
        if backend=="sqlite-shards":
            connections=[]
            for shard in range(2):
                con=sqlite3.connect((root/("shard-%d.sqlite"%shard)).as_uri()+"?mode=ro",uri=True)
                stack.callback(con.close)
                connections.append(con)
            def read(i):
                row=connections[i%2].execute(
                    "SELECT meta,payload FROM occurrences WHERE ordinal=?",(i,)).fetchone()
                if row is None:
                    raise ValueError("Missing indexed row")
                m,p=row
                return json.loads(m),p
        else:
            index=json.loads((root/"index.json").read_bytes())
            if len(index)!=COUNT or [v["meta"]["ordinal"] for v in index]!=list(range(COUNT)):
                raise ValueError("Invalid index order")
            if backend in ("packed","warc"):
                f=stack.enter_context((root/"objects").open("rb"))
                def read(i):
                    item=index[i]
                    m=item["meta"]
                    f.seek(item["frame_offset"])
                    frame=f.read(item["frame_size"])
                    offset=item["offset"]-item["frame_offset"]
                    payload=frame[offset:offset+m["size"]]
                    expected,header=(payload,0) if backend=="packed" else warc_frame(m,payload)
                    if len(frame)!=item["frame_size"] or offset!=header or frame!=expected:
                        raise ValueError("Frame mismatch")
                    return m,payload
            else:
                def read(i):
                    item=index[i]
                    name="object-%06d"%i
                    if item["name"]!=name:
                        raise ValueError("Unexpected object path")
                    return item["meta"],(root/name).read_bytes()
        setup_ns=time.monotonic_ns()-start
        samples=[]
        total=0
        for i in order:
            start=time.monotonic_ns()
            m,p=read(i)
            if (m,p)!=rows[i] or len(p)!=m["size"] or sha(p)!=m["sha256"]:
                raise ValueError("Indexed retrieval fixity mismatch")
            samples.append(time.monotonic_ns()-start)
            total+=len(p)
        samples.sort()
        return dict(setup_ns=setup_ns,requests=len(samples),retrieved_bytes=total,
            total_lookup_ns=sum(samples),median_ns=samples[len(samples)//2],
            p95_ns=samples[(95*len(samples)+99)//100-1],all_verified=True)


def run_profile(root,profile):
    rows=rows_for(profile)
    # Two shuffled complete passes: all ordinals, including duplicates and empty
    # content, are checked twice. Identical order for every backend.
    order=list(range(COUNT))*2
    random.Random(4605).shuffle(order)
    evidence={}
    for b in BACKENDS:
        p=root/b
        result=compare(p,b,rows)
        evidence[b]=result|retrieve(p,b,rows,order)
    return evidence
