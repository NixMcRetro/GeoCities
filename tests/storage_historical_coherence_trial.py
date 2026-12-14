"""Synthetic-only historical selection; no replay, network or execution."""
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlsplit
from storage_capture_time_trial import instant
from storage_resource_time_trial import stamp
from storage_url_resolution_trial import lookup_key
from storage_manifest_trial import ManifestTrial, bounded

PAYLOAD_STATES = {"valid", "suspected-soft-404", "invalid-payload",
                  "unsupported-format", "quarantined", "unverified", "replay-failure"}

@dataclass(frozen=True)
class BrowsingTarget:
    requested: str
    def __post_init__(self):
        instant(self.requested)
    def navigate(self, trial, url):
        return trial.index.as_of(url, self.requested)
    def change_date(self, requested):
        return BrowsingTarget(requested)

@dataclass(frozen=True)
class CrawlWindow:
    issuer: str
    crawl_id: str
    start: str
    end: str
    evidence_locator: str
    def validate(self):
        bounded(self.issuer, "synthetic:")
        bounded(self.crawl_id)
        bounded(self.evidence_locator, "synthetic:window:")
        lo, hi = instant(self.start), instant(self.end)
        if not lo <= hi or hi-lo > timedelta(days=1):
            raise ValueError("Invalid bounded crawl window")
        return lo, hi

@dataclass(frozen=True)
class Candidate:
    ordinal: int
    captured: str | None
    relationship: str
    reasons: tuple
    after_page: bool
    after_request: bool

@dataclass(frozen=True)
class AssetDecision:
    requested: str
    page_ordinal: int
    page_capture: str
    state: str
    selected: tuple
    candidates: tuple
    policy: str
    window: CrawlWindow | None

def relationship(anchor, other):
    a, ak = anchor.cohort()
    b, bk = other.cohort()
    if "disputed" in (a,b):
        return "disputed"
    if a != "claimed" or b != "claimed":
        return "unknown"
    return "same-cohort" if ak == bk else "cross-cohort"

def asset(trial, target, page_ordinal, url, *, indexed, payload_states,
          policy, window=None, tolerance=0):
    """Explicit strict or evidence-backed policy; preserve candidate exclusions."""
    if type(trial) is not ManifestTrial or type(target) is not BrowsingTarget:
        raise ValueError("Synthetic manifest and target required")
    if type(indexed) is not bool or type(page_ordinal) is not int:
        raise ValueError("Explicit coverage and page required")
    if policy not in ("strict", "historical"):
        raise ValueError("Explicit supported policy required")
    if type(tolerance) is not int or not 0 <= tolerance <= 3600:
        raise ValueError("Invalid tolerance")
    if (policy == "strict" and (window is not None or tolerance != 0)
            or policy == "historical" and (type(window) is not CrawlWindow or tolerance == 0)):
        raise ValueError("Explicit independent window required")
    if page_ordinal not in trial.index.rows:
        raise ValueError("Unknown page")
    page = trial.index.rows[page_ordinal]
    page_at = trial.resource.page_anchor(page_ordinal)
    anchor, requested = instant(page_at), instant(target.requested)
    group = target.navigate(trial, page.url).selected
    if group is None or page_ordinal not in group.ordinals:
        raise ValueError("Page is not a candidate for sticky target")
    if (group.payload_conflict or len({
            (trial.resource.responses[i].status, trial.resource.responses[i].location)
            for i in group.ordinals}) != 1):
        raise ValueError("Ambiguous page requires adjudication")
    response = trial.resource.responses[page_ordinal]
    if response.status != 200 or response.location is not None:
        raise ValueError("Page response not a captured success")
    if window is not None:
        lo, hi = window.validate()
        if (trial.sources[page_ordinal].cohort() !=
                ("claimed", (window.issuer, window.crawl_id))
                or not lo <= anchor <= hi):
            raise ValueError("Window does not bind page cohort and instant")
    if type(payload_states) is not dict or any(
            type(i) is not int or i not in trial.index.rows
            or type(v) is not str or v not in PAYLOAD_STATES
            for i,v in payload_states.items()):
        raise ValueError("Invalid payload assessment")
    def result(state, selected=(), candidates=()):
        return AssetDecision(target.requested, page_ordinal, page_at, state,
                             tuple(selected), tuple(candidates), policy, window)
    if type(url) is not str or len(url)>2048:
        return result("url-resolution-failure")
    try:
        key = lookup_key(url)
    except ValueError:
        try:
            p = urlsplit(url)
            external = p.scheme in ("http","https") and p.hostname and not p.hostname.endswith(".invalid")
        except ValueError:
            external = False
        return result("external-dependency" if external else "url-resolution-failure")
    ids = sorted(trial.index.keys.get(key, ()))
    if not ids:
        return result("no-known-capture" if indexed else "not-yet-indexed")
    candidates, temporal = [], []
    for i in ids:
        row = trial.index.rows[i]
        rel = relationship(trial.sources[page_ordinal], trial.sources[i])
        state, bounds = row.chronology()
        at = bounds[0] if state == "instant" else None
        reasons = []
        if rel != "same-cohort":
            reasons.append(rel)
        if at is None:
            reasons.append("time-"+state)
        elif policy == "strict" and at != anchor:
            reasons.append("temporal-incompatibility")
        elif policy == "historical" and (
                not lo <= at <= hi or abs(at-anchor) > timedelta(seconds=tolerance)):
            reasons.append("temporal-incompatibility")
        if not reasons:
            temporal.append(i)
        response = trial.resource.responses[i]
        if response.status is None:
            reasons.append("unknown-http-status")
        elif response.status >= 400:
            reasons.append("captured-http-error")
        elif response.status != 200:
            reasons.append("unsupported-http-response")
        if response.location is not None:
            reasons.append("captured-location")
        assessment = payload_states.get(i, "unverified")
        if assessment != "valid":
            reasons.append(assessment)
        candidates.append(Candidate(i,stamp(at) if at is not None else None,
            rel,tuple(reasons),at is not None and at>anchor,
            at is not None and at>requested))
    exact = [i for i in temporal if trial.resource.page_anchor(i)==page_at]
    eligible = exact or temporal
    variants = {(trial.index.rows[i].digest, trial.resource.responses[i].status,
                 trial.resource.responses[i].location) for i in eligible}
    if len(variants)>1:
        return result("conflicting-occurrences", candidates=candidates)
    if not eligible:
        return result("temporal-incompatibility", candidates=candidates)
    valid = tuple(c.ordinal for c in candidates if c.ordinal in eligible and not c.reasons)
    if len(valid)!=len(eligible):
        return result("unusable-capture", candidates=candidates)
    return result("exact" if exact else "evidence-backed-window", valid, candidates)
