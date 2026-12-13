"""Synthetic dependency graph from explicit bindings, not an asset selector."""
from dataclasses import dataclass
from storage_manifest_trial import ManifestTrial
from storage_static_dependency_trial import scan, VERSION
from storage_url_resolution_trial import lookup_key

MAX_NODES=32
MAX_EDGES=1024
MAX_DEPTH=8
TRAVERSABLE={"frame","stylesheet","link"}
NON_RESOURCE={"navigation","base"}
VERSION_GRAPH="synthetic-dependency-graph-v1"


@dataclass(frozen=True)
class GraphEdge:
    referrer: int
    edge: object
    candidates: tuple
    bound_ordinal: int | None
    state: str


@dataclass(frozen=True)
class Graph:
    version: str
    parser: str
    parent_sha256: str
    root: int
    reports: tuple
    edges: tuple
    complete: bool


def discover(trial, parent_pin, root, kinds, bindings):
    """Only follow explicitly supplied occurrence bindings; never select a winner.

    Key bindings by (referring ordinal, original start byte, end byte).
    Candidate discovery uses the existing exact target/normalised host index.
    An explicit binding here is not a historical eligibility decision.
    """
    if type(trial) is not ManifestTrial or type(root) is not int:
        raise ValueError("Synthetic pinned graph required")
    trial.verify(trial.manifest(),parent_pin)
    if (type(kinds) is not dict or len(kinds)>MAX_NODES
            or root not in kinds or any(type(i) is not int
            or i not in trial.index.rows or k not in ("html","css") for i,k in kinds.items())):
        raise ValueError("Invalid explicit document kinds")
    if type(bindings) is not dict or len(bindings)>MAX_EDGES:
        raise ValueError("Bounded explicit bindings required")
    for key,i in bindings.items():
        if (type(key) is not tuple or len(key)!=3 or any(type(v) is not int for v in key)
                or type(i) is not int or i not in trial.index.rows):
            raise ValueError("Invalid binding identity")
    reports={}
    edges=[]
    used=set()
    def visit(i,active):
        if len(active)>=MAX_DEPTH or len(reports)>=MAX_NODES:
            raise ValueError("Graph depth or node cap")
        report=scan(trial,parent_pin,i,kinds[i])
        reports[i]=report
        active=(*active,i)
        for e in report.edges:
            if len(edges)>=MAX_EDGES:
                raise ValueError("Graph edge cap")
            r=e.reference
            key=(i,r.start,r.end)
            chosen=bindings.get(key)
            candidates=()
            state=e.state
            recurse=False
            if e.state=="resolved":
                if r.role in NON_RESOURCE:
                    state="not-embedded"
                else:
                    candidates=tuple(sorted(trial.index.keys.get(lookup_key(e.literal_url),())))
                    if chosen is None:
                        state="unbound-candidates" if candidates else "no-indexed-candidate"
                    elif chosen not in candidates:
                        raise ValueError("Binding not a candidate for reference")
                    else:
                        used.add(key)
                        if r.role in TRAVERSABLE and chosen in kinds:
                            if chosen in active:
                                state="cycle"
                            elif chosen in reports:
                                state="already-visited"
                            else:
                                state="bound-document"
                                recurse=True
                        elif r.role in ("frame","stylesheet"):
                            state="document-kind-unprovided"
                        else:
                            state="bound-resource"
            if chosen is not None and key not in used:
                raise ValueError("Binding to unsupported or non-resource edge")
            edges.append(GraphEdge(i,e,candidates,chosen,state))
            if recurse:
                visit(chosen,active)
    visit(root,())
    if set(bindings)!=used:
        raise ValueError("Unused explicit binding")
    # A graph is complete only for the declared subset, never browser completeness.
    good={"not-embedded","bound-resource","bound-document","cycle","already-visited","fragment-only"}
    complete=all(r.complete for r in reports.values()) and all(e.state in good for e in edges)
    return Graph(VERSION_GRAPH,VERSION,parent_pin,root,
                 tuple(reports[i] for i in sorted(reports)),tuple(edges),complete)
