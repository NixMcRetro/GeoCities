"""Tiny synthetic storage comparison; no production ingest or backend selection."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time
import uuid

CAP = 2*1024*1024
BACKENDS = ("sqlite-shards","packed","warc","filesystem")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":")).encode("ascii")


def fixture():
    names=(b"Case",b"case",b"duplicate",b"duplicate",b"line\nname",b"\xffraw")
    result=[]
    for i in range(96):
        # Some identical payloads, some conflicting duplicate names, empty
        # objects, and variable lengths. Never deduplicate occurrences.
        n=(0,31,511,4096,8192,31)[i%6]
        seed=hashlib.sha256(str(i%12).encode()).digest()
        payload=(seed*((n+31)//32))[:n]
        result.append(({"ordinal":i,"raw_name_hex":names[i%6].hex(),
            "url_identity":"synthetic.invalid/"+names[i%6].hex(),
            "mtime_ns":1600000000000000000+i,
            "size":n,"sha256":sha(payload)},payload))
    assert sum(len(b) for _,b in result)<CAP
    return result


def put(path,data):
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def usage(root):
    # Include directories and every persistent artifact, not only payloads.
    entries=[root,*root.rglob("*")]
    return {"allocated_bytes":sum(p.stat().st_blocks*512 for p in entries),
            "logical_file_bytes":sum(p.stat().st_size for p in entries if p.is_file()),
            "files":sum(p.is_file() for p in entries),"directories":sum(p.is_dir() for p in entries)}


def warc_frame(meta,payload):
    # Synthetic WARC 1.1 resource record, uncompressed, generated URI.
    # Metadata identity remains in the same separate canonical index as packed.
    ident=uuid.uuid5(uuid.NAMESPACE_URL,"geocities-synthetic:"+str(meta["ordinal"]))
    headers=("WARC/1.1\r\nWARC-Type: resource\r\n"
        "WARC-Record-ID: <urn:uuid:"+str(ident)+">\r\n"
        "WARC-Date: 2020-09-13T12:26:40Z\r\n"
        "WARC-Target-URI: https://synthetic.invalid/"+str(meta["ordinal"])+"\r\n"
        "Content-Type: application/octet-stream\r\nContent-Length: "+str(len(payload))+
        "\r\nWARC-Block-Digest: sha256:"+__import__("base64").b32encode(
            hashlib.sha256(payload).digest()).decode("ascii")+"\r\n\r\n").encode("ascii")
    return headers+payload+b"\r\n\r\n",len(headers)


def compare(root,backend,rows,*,interrupt_partial=False):
    if backend not in BACKENDS or root.exists():
        raise ValueError("Fresh synthetic backend required")
    root.mkdir()
    t=time.monotonic_ns()
    index=[]
    if backend=="sqlite-shards":
        for shard in range(2):
            db=root/("shard-%d.sqlite"%shard)
            con=sqlite3.connect(db)
            try:
                con.execute("PRAGMA journal_mode=DELETE")
                con.execute("PRAGMA synchronous=FULL")
                con.execute("CREATE TABLE occurrences (ordinal INTEGER PRIMARY KEY, meta BLOB NOT NULL, payload BLOB NOT NULL)")
                con.executemany("INSERT INTO occurrences VALUES (?,?,?)",
                    [(m["ordinal"],canonical(m),p) for m,p in rows if m["ordinal"]%2==shard])
                con.commit()
            finally:
                con.close()
            if interrupt_partial and shard==0:
                os._exit(71)
    elif backend in ("packed","warc"):
        with (root/"objects").open("xb") as f:
            for m,p in rows:
                start=f.tell()
                frame,header=(p,0) if backend=="packed" else warc_frame(m,p)
                f.write(frame)
                index.append({"meta":m,"offset":start+header,"frame_offset":start,
                              "frame_size":len(frame)})
                if interrupt_partial and m["ordinal"]==1:
                    f.flush()
                    os.fsync(f.fileno())
                    os._exit(71)
            f.flush()
            os.fsync(f.fileno())
        put(root/"index.json",canonical(index))
    else:
        for m,p in rows:
            name="object-%06d"%m["ordinal"]
            put(root/name,p)
            index.append({"meta":m,"name":name})
            if interrupt_partial and m["ordinal"]==1:
                os._exit(71)
        put(root/"index.json",canonical(index))
    sync_dir(root)
    sync_dir(root.parent)
    write_ns=time.monotonic_ns()-t
    t=time.monotonic_ns()
    verify(root,backend,rows)
    read_ns=time.monotonic_ns()-t
    return usage(root)|{"occurrences":len(rows),"payload_bytes":sum(len(p) for _,p in rows),
        "manifest_sha256":sha(canonical([m for m,_ in rows])),
        "write_ns":write_ns,"verify_ns":read_ns,"verified":True}


def verify(root,backend,rows):
    if backend not in BACKENDS or not root.is_dir():
        raise ValueError("Unknown synthetic backend")
    observed=[]
    if backend=="sqlite-shards":
        for shard in range(2):
            con=sqlite3.connect((root/("shard-%d.sqlite"%shard)).as_uri()+"?mode=ro",uri=True)
            try:
                if con.execute("PRAGMA integrity_check").fetchone()!=("ok",):
                    raise ValueError("SQLite integrity check")
                for ordinal,meta,payload in con.execute("SELECT ordinal,meta,payload FROM occurrences ORDER BY ordinal"):
                    m=json.loads(meta)
                    if ordinal!=m["ordinal"] or meta!=canonical(m):
                        raise ValueError("SQLite identity mismatch")
                    observed.append((m,payload))
            finally:
                con.close()
        observed.sort(key=lambda r:r[0]["ordinal"])
    else:
        index=json.loads((root/"index.json").read_bytes())
        if backend in ("packed","warc"):
            with (root/"objects").open("rb") as f:
                end=0
                for item in index:
                    m=item["meta"]
                    if item["frame_offset"]!=end:
                        raise ValueError("Packed gap or overlap")
                    f.seek(end)
                    frame=f.read(item["frame_size"])
                    relative=item["offset"]-end
                    payload=frame[relative:relative+m["size"]]
                    expected,header=(payload,0) if backend=="packed" else warc_frame(m,payload)
                    if relative!=header or frame!=expected or len(frame)!=item["frame_size"]:
                        raise ValueError("Frame mismatch")
                    end+=len(frame)
                    observed.append((m,payload))
                if f.read(1):
                    raise ValueError("Unindexed trailing bytes")
        else:
            expected={"index.json"}
            for item in index:
                m=item["meta"]
                name="object-%06d"%m["ordinal"]
                if item["name"]!=name:
                    raise ValueError("Unexpected generated path")
                expected.add(name)
                observed.append((m,(root/name).read_bytes()))
            if {p.name for p in root.iterdir()}!=expected:
                raise ValueError("Unindexed filesystem object")
    if observed!=rows or any(len(p)!=m["size"] or sha(p)!=m["sha256"] for m,p in observed):
        raise ValueError("Occurrence or fixity mismatch")
    return True
