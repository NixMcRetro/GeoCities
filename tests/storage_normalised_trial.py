"""Lossless dictionary-normalised synthetic provenance; no production format."""
import json
import stat
import os
import storage_cohort_index_trial as cohort_index
from storage_capture_time_trial import MAX_ROWS, MAX_EVIDENCE
from storage_comparison_trial import BACKENDS, canonical, sha, put, sync_dir, compare, verify
from storage_capture_index_trial import create, verified_open
from storage_manifest_trial import MANIFEST_CAP

SCHEMA = "synthetic-normalised-provenance-v1"
ORIGINAL = "synthetic-temporal-provenance-v1"
TABLES = ("urls","names","sources","time_claims","cohort_claims",
          "responses","time_states","cohort_states","digests")
MAX_TABLE = MAX_ROWS * MAX_EVIDENCE


def encode(trial):
    tables = {k:[] for k in TABLES}
    keys = {k:{} for k in TABLES}
    def intern(k,value):
        b=canonical(value)
        if b not in keys[k]:
            keys[k][b]=len(tables[k])
            tables[k].append(value)
        return keys[k][b]
    rows=[]
    # First-use order is deterministic because occurrence order and evidence
    # order are canonical. Do not sort or deduplicate ordered claim lists.
    for m in trial.records():
        p=m["provenance"]
        response=m["response"]
        rows.append([
            m["ordinal"],intern("urls",m["url"]),intern("names",m["raw_name_hex"]),
            m["member_mtime_ns"],m["size"],intern("digests",m["sha256"]),
            [[intern("time_claims",[e["meaning"],e["raw"],e["source"],e["precision"]]),
              e["locator"]] for e in m["time_evidence"]],
            intern("time_states",[m["time_state"],m["time_bounds"]]),
            intern("responses",[response["status"],response["location"]]),
            intern("sources",[p["collection"],p["archive"],p["source_sha256"]]),
            p["member_ordinal"],p["locator"],
            [[intern("cohort_claims",[c["issuer"],c["crawl_id"],c["raw"]]),
              c["locator"]] for c in p["cohorts"]],
            intern("cohort_states",[m["cohort_state"],m["cohort_key"]])])
    data=canonical(dict(schema=SCHEMA,tables=tables,rows=rows))
    if len(data)>MANIFEST_CAP:
        raise ValueError("Normalised byte cap")
    return data


def expand(data):
    """Reconstruct canonical v1 bytes from stored data alone, not expected rows."""
    if type(data) is not bytes or not 0<len(data)<=MANIFEST_CAP:
        raise ValueError("Normalised byte cap")
    try:
        obj=json.loads(data)
        if (type(obj) is not dict or set(obj)!={"schema","tables","rows"}
                or obj["schema"]!=SCHEMA or canonical(obj)!=data):
            raise ValueError("Invalid canonical normalised envelope")
        tables=obj["tables"]
        rows=obj["rows"]
        if (type(tables) is not dict or set(tables)!=set(TABLES)
                or type(rows) is not list or not 1<=len(rows)<=MAX_ROWS):
            raise ValueError("Invalid normalised cardinality")
        for table in tables.values():
            if type(table) is not list or len(table)>MAX_TABLE:
                raise ValueError("Dictionary cap")
        used={k:set() for k in TABLES}
        def get(k,i):
            if type(i) is not int or not 0<=i<len(tables[k]):
                raise ValueError("Invalid dictionary reference")
            if i not in used[k] and i!=len(used[k]):
                raise ValueError("Noncanonical dictionary order")
            used[k].add(i)
            return tables[k][i]
        result=[]
        total=0
        last=-1
        for item in rows:
            if type(item) is not list or len(item)!=14:
                raise ValueError("Invalid normalised occurrence")
            i,url,name,mtime,size,digest,times,tstate,response,source,member,locator,cohorts,cstate=item
            if type(i) is not int or i<=last:
                raise ValueError("Noncanonical occurrence order")
            last=i
            if any(type(x) is not list or len(x)>MAX_EVIDENCE for x in (times,cohorts)):
                raise ValueError("Evidence count cap")
            def claims(items,table,fields):
                out=[]
                for pair in items:
                    if type(pair) is not list or len(pair)!=2:
                        raise ValueError("Invalid evidence reference")
                    ref,loc=pair
                    values=get(table,ref)
                    if type(values) is not list or len(values)!=len(fields):
                        raise ValueError("Invalid dictionary claim")
                    out.append(dict(zip(fields,values))|{"locator":loc})
                return out
            collection,archive,source_digest=get("sources",source)
            ts,bounds=get("time_states",tstate)
            status,location=get("responses",response)
            cs,key=get("cohort_states",cstate)
            m=dict(ordinal=i,url=get("urls",url),raw_name_hex=get("names",name),
                member_mtime_ns=mtime,size=size,sha256=get("digests",digest),
                time_evidence=claims(times,"time_claims",("meaning","raw","source","precision")),
                time_state=ts,time_bounds=bounds,
                response=dict(ordinal=i,status=status,location=location),
                provenance=dict(ordinal=i,collection=collection,archive=archive,
                    source_sha256=source_digest,member_ordinal=member,locator=locator,
                    cohorts=claims(cohorts,"cohort_claims",("issuer","crawl_id","raw"))),
                cohort_state=cs,cohort_key=key)
            total+=len(canonical(m))+1
            if total>MANIFEST_CAP-128:
                raise ValueError("Expanded byte cap")
            result.append(m)
        for k in TABLES:
            if len(used[k])!=len(tables[k]) or len({canonical(x) for x in tables[k]})!=len(tables[k]):
                raise ValueError("Unused or duplicate dictionary entry")
        return canonical(dict(schema=ORIGINAL,records=result))
    except (KeyError,TypeError,UnicodeError,RecursionError,OverflowError) as exc:
        raise ValueError("Invalid normalised manifest") from exc


def verified_expand(data,trial,pin):
    raw=expand(data)
    trial.verify(raw,pin)
    if data!=encode(trial):
        raise ValueError("Normalised representation differs from canonical encoding")
    return raw


def compact_rows(trial):
    # Keep every occurrence. Bind each payload record to its entire original
    # canonical metadata record, rather than duplicating that metadata.
    return [(dict(ordinal=m["ordinal"],size=m["size"],sha256=m["sha256"],
                  record_sha256=sha(canonical(m))),trial.index.rows[m["ordinal"]].payload)
            for m in trial.records()]


def stage(root,backend,trial,pin,*,compact_index=False,stop=None):
    if stop not in (None,'partial','payload'):
        raise ValueError('Unknown synthetic interruption')
    data=encode(trial)
    verified_expand(data,trial,pin)
    if backend not in BACKENDS or root.exists():
        raise ValueError("Fresh synthetic normalised stage required")
    root.mkdir()
    compare(root/"payload",backend,compact_rows(trial),interrupt_partial=stop=="partial")
    if stop=="payload":
        os._exit(71)
    if compact_index:
        cohort_index.create(root/"temporal",trial,pin)
    else:
        create(root/"temporal",list(trial.index.rows.values()))
    put(root/"normalised.json",data)
    sync_dir(root)
    sync_dir(root.parent)
    verify_stage(root,backend,trial,pin,compact_index=compact_index)


def verify_stage(root,backend,trial,pin,*,compact_index=False):
    if {p.name for p in root.iterdir()}!={"payload","temporal","normalised.json"}:
        raise ValueError("Unexpected normalised artifacts")
    p=root/"normalised.json"
    st=p.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or not 0<st.st_size<=MANIFEST_CAP:
        raise ValueError("Invalid normalised manifest file")
    verified_expand(p.read_bytes(),trial,pin)
    verify(root/"payload",backend,compact_rows(trial))
    opener=(cohort_index.verified_open(root/"temporal",trial,pin) if compact_index else
            verified_open(root/"temporal",list(trial.index.rows.values())))
    with opener as reader:
        for r in trial.index.rows.values():
            if reader.timeline(r.url)!=trial.index.timeline(r.url):
                raise ValueError("Temporal query disagreement")
            if compact_index:
                response=trial.resource.responses[r.ordinal]
                if reader.response(r.ordinal)!=(response.status,response.location):
                    raise ValueError("Captured response disagreement")
                if r.chronology()[0]=="instant":
                    if reader.cohort(r.ordinal,r.url).ordinals!=trial.cohort_candidates(r.ordinal,r.url):
                        raise ValueError("Cohort candidate disagreement")
    return True
