"""Combined synthetic publication/storage cost, not native N100 benchmarking."""
from pathlib import Path
import random
import time

from storage_capture_time_trial import Evidence, Observation
from storage_capture_index_trial import verified_open
from storage_comparison_trial import BACKENDS, sha, usage
from storage_manifest_trial import CohortClaim, Provenance, ManifestTrial
from storage_resource_time_trial import Response
from storage_scaling_trial import rows_for, retrieve, COUNT
from storage_temporal_publication_trial import publish, inspect

PROFILES = {"tiny":(1,1,1), "block-boundary":(12,8,4), "mixed":(192,16,32)}
URL = "http://synthetic.invalid/Area/"


def fixture(profile):
    nurl, ntimes, ncohorts = PROFILES[profile]
    rows, responses, sources = [], [], []
    for m, payload in rows_for(profile):
        i=m["ordinal"]
        slot=i%ntimes
        date="200%d-01-%02dT12:00:00Z"%(1+slot%9,1+slot//9)
        url=URL+str(i%nurl)
        evidence=Evidence("capture",date,"synthetic:clock","record:"+str(i),"second")
        rows.append(Observation(i,url,m["raw_name_hex"],m["mtime_ns"],payload,
                                m["sha256"],(evidence,)))
        responses.append(Response(i,200))
        cohort=CohortClaim("synthetic:issuer","crawl:"+str((i//ntimes+i)%ncohorts),
                           "cohort:"+str(i),"synthetic explicit cohort evidence")
        # Member ordinal and archive fixity are independent from crawl IDs.
        sources.append(Provenance(i,"synthetic:collection","synthetic:archive",
                                  "a"*64,i,"member:"+str(i),(cohort,)))
    # Require the intended profile's real distinct cardinalities; the cohort
    # pattern must not silently collapse into a smaller number of groups.
    assert len({r.url for r in rows})==nurl
    assert len({r.evidence[0].raw for r in rows})==ntimes
    assert len({p.cohorts[0].crawl_id for p in sources})==ncohorts
    return ManifestTrial(rows,responses,sources)


def unique_usage(root):
    # The prepared and visible marker names share an inode. Count allocation
    # once, not once per directory entry. Includes generated directories.
    seen=set()
    allocated=logical=files=0
    for p in [root,*root.rglob("*")]:
        st=p.stat()
        key=(st.st_dev,st.st_ino)
        if key in seen:
            continue
        seen.add(key)
        allocated+=st.st_blocks*512
        if p.is_file():
            logical+=st.st_size
            files+=1
    return dict(allocated_bytes=allocated,logical_unique_file_bytes=logical,
                unique_files=files)


def temporal_queries(root, trial, order):
    rows=list(trial.index.rows.values())
    samples=[]
    start=time.monotonic_ns()
    with verified_open(root,rows) as reader:
        setup=time.monotonic_ns()-start
        for i in order:
            r=trial.index.rows[i]
            at=r.evidence[0].raw
            expected=trial.index.as_of(r.url,at)
            start=time.monotonic_ns()
            actual=reader.as_of(r.url,at)
            samples.append(time.monotonic_ns()-start)
            if actual!=expected:
                raise ValueError("Temporal query disagreement")
    samples.sort()
    return dict(requests=len(samples),setup_verify_ns=setup,
                median_ns=samples[len(samples)//2],p95_ns=samples[(95*len(samples)+99)//100-1])


def run(root,profile):
    trial=fixture(profile)
    rows=trial.payload_rows()
    pin=sha(trial.manifest())
    order=list(range(COUNT))*2
    random.Random(4605).shuffle(order)
    result={}
    for backend in BACKENDS:
        job=root/backend
        job.mkdir()
        start=time.monotonic_ns()
        if not publish(job,backend,"stage-a",trial,pin):
            raise ValueError("Unexpected competing publisher")
        publish_ns=time.monotonic_ns()-start
        start=time.monotonic_ns()
        marker=inspect(job,backend,trial,pin)
        verify_ns=time.monotonic_ns()-start
        if marker is None or marker["manifest_sha256"]!=pin:
            raise ValueError("Missing verified marker")
        stage=job/"stage-a"
        result[backend]=dict(
            published=unique_usage(job), stage=usage(stage),
            payload=usage(stage/"payload"), temporal=usage(stage/"temporal"),
            manifest_logical_bytes=(stage/"manifest.json").stat().st_size,
            manifest_allocated_bytes=(stage/"manifest.json").stat().st_blocks*512,
            marker_unique_allocated_bytes=(job/"commit.json").stat().st_blocks*512,
            publish_ns=publish_ns, verify_ns=verify_ns,
            temporal_queries=temporal_queries(stage/"temporal",trial,order),
            ordinal_queries=retrieve(stage/"payload",backend,rows,order),
            payload_bytes=sum(len(p) for _,p in rows),manifest_sha256=pin)
    return result
