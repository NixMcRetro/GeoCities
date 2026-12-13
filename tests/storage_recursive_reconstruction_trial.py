"""Bounded recursive synthetic plan, not replay or production publication."""
from dataclasses import asdict, dataclass
from storage_comparison_trial import canonical, sha
from storage_static_dependency_trial import scan, VERSION as PARSER
from storage_reconstruction_policy_trial import decide, VERSION as POLICY
from storage_reconstruction_manifest_trial import Request, MAX_MANIFEST
from storage_candidate_registry_trial import Registry
from storage_historical_coherence_trial import BrowsingTarget

VERSION="synthetic-recursive-reconstruction-v1"
MAX_NODES=32
MAX_EDGES=1024
MAX_DEPTH=8
TRAVERSE={"frame":"html","stylesheet":"css","link":"css"}

@dataclass(frozen=True)
class BoundRequest:
    referrer: int
    request: Request


def build(registry,pin,target,root,policy,requests,*,window=None,tolerance=0,previous_pin=None):
    if type(registry) is not Registry or type(target) is not BrowsingTarget:
        raise ValueError("Pinned registry and explicit target required")
    registry.verify(registry.manifest(),pin)
    if type(root) is not int or root not in registry.trial.index.rows:
        raise ValueError("Unknown root")
    if type(requests) is not tuple or len(requests)>MAX_EDGES:
        raise ValueError("Request cap")
    if previous_pin is not None and (type(previous_pin) is not str or len(previous_pin)!=64
                                     or any(c not in "0123456789abcdef" for c in previous_pin)):
        raise ValueError("Invalid predecessor pin")
    decide(registry,pin,target,root,registry.trial.index.rows[root].url,"unknown",policy,
           window=window,tolerance=tolerance)
    remaining={}
    for item in requests:
        if type(item) is not BoundRequest or type(item.referrer) is not int or type(item.request) is not Request:
            raise ValueError("Invalid bound request")
        r=item.request
        key=(item.referrer,r.start,r.end)
        if any(type(v) is not int for v in key) or key in remaining:
            raise ValueError("Duplicate or invalid byte-span request")
        if type(r.quarantine) is not tuple or any(type(q) is not tuple or len(q)!=2 for q in r.quarantine):
            raise ValueError("Invalid quarantine entries")
        if len(dict(r.quarantine))!=len(r.quarantine):
            raise ValueError("Duplicate quarantine entry")
        remaining[key]=r
    reports={}
    edges=[]
    def visit(i,kind,active):
        if len(active)>=MAX_DEPTH or len(reports)>=MAX_NODES:
            raise ValueError("Recursive depth or node cap")
        report=scan(registry.trial,registry.parent_pin,i,kind)
        reports[i]=report
        active=(*active,i)
        for e in report.edges:
            if len(edges)>=MAX_EDGES:
                raise ValueError("Recursive edge cap")
            r=e.reference
            req=remaining.pop((i,r.start,r.end),None)
            result=None
            children=[]
            todo=[]
            if e.state=="resolved" and r.role not in ("base","navigation"):
                if req is None:
                    state="unassessed-resource"
                else:
                    child_kind=TRAVERSE.get(r.role)
                    if r.role in ("frame","stylesheet") and req.kind!=child_kind:
                        raise ValueError("Incorrect document format request")
                    result=decide(registry,pin,target,root,e.literal_url,req.kind,policy,
                        proofs=req.proofs,window=window,tolerance=tolerance,recoveries=req.recoveries,
                        restoration=req.restoration,quarantine=dict(req.quarantine))
                    state=result["state"]
                    for selected in result["selected"]:
                        if child_kind!=req.kind:
                            substate="resource"
                        elif registry.trial.index.rows[selected].url!=e.literal_url:
                            # A mapped mirror document has ambiguous relative URL base.
                            substate="mapped-document-base-unresolved"
                        elif selected in active:
                            if reports[selected].kind!=child_kind:
                                raise ValueError("Conflicting document kind")
                            substate="cycle"
                        elif selected in reports:
                            if reports[selected].kind!=child_kind:
                                raise ValueError("Conflicting document kind")
                            substate="already-visited"
                        else:
                            substate="traverse"
                            todo.append((selected,child_kind))
                        children.append(dict(ordinal=selected,state=substate))
            else:
                if req is not None:
                    raise ValueError("Request for unsupported or non-resource reference")
                state="not-embedded" if r.role in ("base","navigation") else e.state
            edges.append(dict(referrer=i,edge=asdict(e),state=state,decision=result,children=children))
            for child,child_kind in todo:
                if child not in reports:
                    visit(child,child_kind,active)
                elif reports[child].kind!=child_kind:
                    raise ValueError("Conflicting document kind")
    visit(root,"html",())
    if remaining:
        raise ValueError("Unused reference request")
    data=canonical(dict(schema=VERSION,parser=PARSER,policy_version=POLICY,
        parent_sha256=registry.parent_pin,registry_sha256=pin,requested=target.requested,
        root=root,policy=policy,anchor_scope="root-page-for-all-dependencies",
        previous_manifest_sha256=previous_pin,window=asdict(window) if window else None,
        tolerance=tolerance,reports=[asdict(reports[i]) for i in sorted(reports)],edges=edges))
    if len(data)>MAX_MANIFEST:
        raise ValueError("Recursive manifest cap")
    return data


def verify(data,expected_pin,*args,**kwargs):
    if type(data) is not bytes or len(data)>MAX_MANIFEST or sha(data)!=expected_pin or data!=build(*args,**kwargs):
        raise ValueError("Recursive manifest identity mismatch")
    return True
