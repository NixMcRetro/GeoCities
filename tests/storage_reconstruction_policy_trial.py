"""Explicit synthetic policy comparison. No production validity or replay claim."""
from dataclasses import asdict, dataclass
from datetime import timedelta
from storage_manifest_trial import ManifestTrial, bounded
from storage_capture_time_trial import instant
from storage_historical_coherence_trial import BrowsingTarget, CrawlWindow, asset, relationship
from storage_candidate_registry_trial import Registry

VERSION="synthetic-reconstruction-policy-v2"

@dataclass(frozen=True)
class PayloadProof:
    ordinal: int
    sha256: str
    locator: str

@dataclass(frozen=True)
class Recovery:
    ordinal: int
    page_ordinal: int
    target_url: str
    payload_sha256: str
    locator: str

@dataclass(frozen=True)
class Restoration:
    ordinal: int
    locator: str


def decide(registry,registry_pin,target,page_ordinal,url,kind,policy,*,proofs=(),
           window=None,tolerance=0,recoveries=(),restoration=None,quarantine=None):
    if type(registry) is not Registry or type(target) is not BrowsingTarget:
        raise ValueError("Explicit synthetic registry and target required")
    if policy not in ("strict","historical","restored"):
        raise ValueError("Explicit policy required")
    if type(proofs) is not tuple or len(proofs)>192 or type(recoveries) is not tuple or len(recoveries)>192:
        raise ValueError("Evidence cap")
    if policy!="historical" and (window is not None or tolerance!=0 or recoveries):
        raise ValueError("Historical evidence only under historical policy")
    if policy=="historical" and (type(window) is not CrawlWindow or type(tolerance) is not int
                                 or not 1<=tolerance<=3600):
        raise ValueError("Explicit bounded historical window required")
    if (policy!="restored" and restoration is not None
            or restoration is not None and type(restoration) is not Restoration):
        raise ValueError("Explicit restored policy required")
    q=registry.discover(registry_pin,url,kind,quarantine=quarantine)
    t=registry.trial
    ids={c["ordinal"]:c for c in q["candidates"]}
    original_ids={i for i,s in t.sources.items() if registry.collections[s.collection].role=="original"}
    if type(page_ordinal) is not int or page_ordinal not in original_ids:
        raise ValueError("Original page anchor required")
    original=ManifestTrial([t.index.rows[i] for i in sorted(original_ids)],
                           [t.resource.responses[i] for i in sorted(original_ids)],
                           [t.sources[i] for i in sorted(original_ids)])
    verified={}
    for p in proofs:
        if (type(p) is not PayloadProof or type(p.ordinal) is not int or p.ordinal not in ids
                or p.ordinal in verified or p.sha256!=ids[p.ordinal]["payload_sha256"]):
            raise ValueError("Wrong or duplicate synthetic payload proof")
        bounded(p.locator,"synthetic:payload-oracle:")
        verified[p.ordinal]=p
    reasons={}
    for i,c in ids.items():
        a=c["assessment"]
        why=list(a["reasons"])
        if a["response_state"]!="captured-success":
            why.append(a["response_state"])
        if t.resource.responses[i].location is not None:
            why.append("captured-location")
        if (a["structure"]!="framing-pass" and not (
                kind in ("html","css") and a["observed_kind"]==kind
                and a["structure"]=="static-text-subset")):
            why.append(a["structure"])
        if a["soft_404_suspected"]:
            why.append("suspected-soft-404")
        if i not in verified:
            why.append("independent-payload-proof-missing")
        reasons[i]=why
    states={i:("valid" if not reasons[i] else "unverified") for i in ids if i in original_ids}
    scopes=[c for c in q["coverage"] if registry.collections[c["collection"]].role=="original"]
    covered=all(c["coverage"] is not None and c["coverage"]["state"]=="indexed-scope" for c in scopes)
    baseline=asset(original,target,page_ordinal,url,indexed=covered,payload_states=states,
                   policy="historical" if policy=="historical" else "strict",
                   window=window,tolerance=tolerance)
    selected=baseline.selected
    state=baseline.state
    page_at=instant(baseline.page_capture)
    requested=instant(target.requested)
    recovery_byid={}
    for r in recoveries:
        if (type(r) is not Recovery or type(r.ordinal) is not int or r.ordinal not in ids
                or r.ordinal in original_ids or r.ordinal in recovery_byid
                or r.page_ordinal!=page_ordinal or r.target_url!=url
                or r.payload_sha256!=ids[r.ordinal]["payload_sha256"]):
            raise ValueError("Recovery evidence does not bind page, target and payload")
        bounded(r.locator,"synthetic:recovery:")
        recovery_byid[r.ordinal]=r
    if restoration is not None:
        if type(restoration.ordinal) is not int or restoration.ordinal not in ids:
            raise ValueError("Unknown explicit restoration")
        bounded(restoration.locator,"synthetic:restoration:")
    candidates=[]
    recovery_eligible=[]
    by_original={c.ordinal:c for c in baseline.candidates}
    for i,c in ids.items():
        row=t.index.rows[i]
        ts,bounds=row.chronology()
        at=bounds[0] if ts=="instant" else None
        rel=relationship(t.sources[page_ordinal],t.sources[i])
        temporal=[]
        if i in by_original:
            temporal.extend(by_original[i].reasons)
        else:
            temporal.append("non-original-source")
            if policy=="historical":
                lo,hi=window.validate()
                if i not in recovery_byid:
                    temporal.append("recovery-evidence-missing")
                if rel!="same-cohort":
                    temporal.append(rel)
                if at is None or not lo<=at<=hi or abs(at-page_at)>timedelta(seconds=tolerance):
                    temporal.append("temporal-incompatibility")
                if len(temporal)==1:
                    recovery_eligible.append(i)
        candidates.append(dict(candidate=c,relationship=rel,after_page=at is not None and at>page_at,
            after_request=at is not None and at>requested,payload_reasons=tuple(reasons[i]),
            historical_reasons=tuple(temporal),disposition="not-selected"))
    # Do not override an eligible but unusable/conflicting original by mirror substitution.
    if not selected and policy=="historical" and state in ("no-known-capture","not-yet-indexed","temporal-incompatibility"):
        if recovery_eligible:
            variants={(ids[i]["payload_sha256"],t.resource.responses[i].status,
                       t.resource.responses[i].location) for i in recovery_eligible}
            if len(variants)>1:
                state="conflicting-recovery"
            elif any(reasons[i] for i in recovery_eligible):
                state="unusable-recovery"
            else:
                selected=tuple(sorted(recovery_eligible))
                state="evidence-backed-recovery"
    # Restored mode is opt-in by occurrence, never closest/latest/discovery-order fallback.
    if restoration is not None:
        if selected:
            raise ValueError("Restoration cannot override accepted strict original")
        if reasons[restoration.ordinal]:
            state="unusable-restoration"
        else:
            selected=(restoration.ordinal,)
            state="explicit-restoration"
    for record in candidates:
        i=record["candidate"]["ordinal"]
        if i in selected:
            record["disposition"]="restored" if state=="explicit-restoration" else "selected"
        elif not record["payload_reasons"] and not record["historical_reasons"]:
            record["disposition"]="eligible-not-selected"
        elif i in recovery_eligible and not record["payload_reasons"]:
            record["disposition"]="recovery-not-selected"
        else:
            record["disposition"]="excluded"
    return dict(schema=VERSION,policy=policy,requested=target.requested,page_ordinal=page_ordinal,
        page_capture=baseline.page_capture,page_sha256=t.index.rows[page_ordinal].digest,
        parent_sha256=registry.parent_pin,registry_sha256=registry_pin,target_url=url,expected_kind=kind,
        state=state,selected=selected,baseline=asdict(baseline),candidates=candidates,
        coverage=q["coverage"],discovery_order=q["discovery_order"],
        proofs=[asdict(verified[i]) for i in sorted(verified)],
        recoveries=[asdict(recovery_byid[i]) for i in sorted(recovery_byid)],
        restoration=asdict(restoration) if restoration else None,
        window=asdict(window) if window else None,tolerance=tolerance,
        disclosure=("explicit out-of-period or non-original substitution; historical authenticity not established"
                    if state=="explicit-restoration" else "synthetic evidence only"))
