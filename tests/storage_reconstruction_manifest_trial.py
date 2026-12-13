"""Canonical single-page reconstruction plan, not publication or browser replay."""
from dataclasses import asdict, dataclass
from storage_comparison_trial import canonical, sha
from storage_static_dependency_trial import scan, VERSION as PARSER
from storage_reconstruction_policy_trial import decide, VERSION as POLICY
from storage_candidate_registry_trial import Registry
from storage_historical_coherence_trial import BrowsingTarget

VERSION="synthetic-reconstruction-manifest-v1"
MAX_MANIFEST=4*1024*1024

@dataclass(frozen=True)
class Request:
    start: int
    end: int
    kind: str
    proofs: tuple=()
    recoveries: tuple=()
    restoration: object=None
    quarantine: tuple=()


def build(registry,registry_pin,target,page_ordinal,policy,requests,*,window=None,tolerance=0,
          previous_pin=None):
    if type(registry) is not Registry or type(target) is not BrowsingTarget:
        raise ValueError("Pinned registry and explicit target required")
    registry.verify(registry.manifest(),registry_pin)
    if policy not in ("strict","historical","restored") or type(requests) is not tuple or len(requests)>256:
        raise ValueError("Explicit bounded reconstruction required")
    if previous_pin is not None and (type(previous_pin) is not str or len(previous_pin)!=64
                                     or any(c not in "0123456789abcdef" for c in previous_pin)):
        raise ValueError("Invalid prior manifest pin")
    # Validate original page anchor even when there are no embedded references.
    # The existing original-only decision validates requested date and ambiguity;
    # using the page URL is solely an anchor check, not a resource selection.
    decide(registry,registry_pin,target,page_ordinal,registry.trial.index.rows[page_ordinal].url,
           "unknown",policy,window=window,tolerance=tolerance)
    report=scan(registry.trial,registry.parent_pin,page_ordinal,"html")
    req={}
    for r in requests:
        if type(r) is not Request or type(r.start) is not int or type(r.end) is not int or (r.start,r.end) in req:
            raise ValueError("Invalid reference request")
        if type(r.quarantine) is not tuple or any(type(q) is not tuple or len(q)!=2 for q in r.quarantine):
            raise ValueError("Invalid quarantine entries")
        if len(dict(r.quarantine))!=len(r.quarantine):
            raise ValueError("Duplicate quarantine entry")
        req[r.start,r.end]=r
    edges=[]
    for edge in report.edges:
        r=edge.reference
        key=(r.start,r.end)
        request=req.pop(key,None)
        result=None
        if edge.state=="resolved" and r.role not in ("base","navigation"):
            if request is None:
                state="unassessed-resource"
            else:
                result=decide(registry,registry_pin,target,page_ordinal,edge.literal_url,request.kind,policy,
                    proofs=request.proofs,window=window,tolerance=tolerance,recoveries=request.recoveries,
                    restoration=request.restoration,quarantine=dict(request.quarantine))
                state=result["state"]
        else:
            if request is not None:
                raise ValueError("Request does not bind a supported embedded reference")
            state="not-embedded" if r.role in ("base","navigation") else edge.state
        edges.append(dict(edge=asdict(edge),state=state,decision=result))
    if req:
        raise ValueError("Unused reference request")
    data=canonical(dict(schema=VERSION,parser=PARSER,policy_version=POLICY,
        scope="single-page-static-plan-not-recursive-graph",requested=target.requested,policy=policy,
        parent_sha256=registry.parent_pin,registry_sha256=registry_pin,
        previous_manifest_sha256=previous_pin,page=asdict(report),edges=edges,
        window=asdict(window) if window else None,tolerance=tolerance))
    if len(data)>MAX_MANIFEST:
        raise ValueError("Reconstruction manifest cap")
    return data


def verify(data,expected_pin,*args,**kwargs):
    if (type(data) is not bytes or len(data)>MAX_MANIFEST or sha(data)!=expected_pin
            or data!=build(*args,**kwargs)):
        raise ValueError("Reconstruction manifest identity mismatch")
    return True
