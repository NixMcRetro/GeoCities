"""Phase 1 synthetic-only recovery-study trial.

No real historical URLs, payloads, captures or labels are used. Candidate
methods receive a projected view that excludes truth, withheld occurrences and
their secondary indexes. The aggregate report contains counts only.
"""
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, replace
from datetime import date
from hashlib import sha256
import inspect
import json
import os
import resource
import shutil
import signal
import subprocess
import sys
import time
from types import MappingProxyType
from urllib.parse import urlsplit

from geocities_rebuild.international_pilot import reference_candidates, choose_reference

METHOD_VERSION = "recovery-methods-v2"
SCHEMA_VERSION = "recovery-study-schema-v2"
BASELINE_ADAPTER_VERSION = "international-pilot-baseline-adapter-v1"
DEFAULT_MAX_CANDIDATES = 5
DEFAULT_GLOBAL_ROW_LIMIT = 2000
METHOD_NAMES = ("M0-baseline", "M1-exact-url", "M2-dated-alias", "M3-payload",
                "M4-contextual")


@dataclass(frozen=True)
class TemporalPolicy:
    policy_version: str = "explicit-bounded-temporal-v2"
    alias_observation_max_days: int = 1
    destination_capture_max_days: int = 1
    require_identity_evidence: bool = True
    require_destination_capture_date: bool = True
    rationale: str = (
        "Explicit bounded policy matching the project synthetic CrawlWindow maximum "
        "of one day; alias observation and destination capture dates are assessed "
        "independently and missing dates never confirm temporal compatibility."
    )


TEMPORAL_POLICY = TemporalPolicy()
TEMPORAL_POLICY_FINGERPRINT = sha256(
    json.dumps(asdict(TEMPORAL_POLICY), sort_keys=True).encode("utf-8")).hexdigest()

CONFIRMED_CLASSES = ("confirmed-url-capture", "confirmed-dated-alias")
INFERRED_CLASSES = ("inferred-payload-substitution", "inferred-contextual-substitution")
AMBIGUOUS_CLASSES = ("ambiguous", "ambiguous-truncated")
CLASSES = CONFIRMED_CLASSES + INFERRED_CLASSES + AMBIGUOUS_CLASSES + (
    "unresolved", "not-evaluated-truncated")
TEMPORAL_STATES = ("dated-compatible", "dated-conflicting", "undated-unknown",
                   "mtime-only-not-capture")


@dataclass(frozen=True)
class SyntheticCapture:
    url: str
    payload_sha256: str
    payload_size: int
    source_locator: str
    captured_at: str | None = None
    soft404: bool = False
    quarantined: bool = False
    archive_id: str = "synthetic-baseline-archive"


@dataclass(frozen=True)
class SyntheticAlias:
    from_url: str
    to_url: str
    evidence_kind: str
    evidence_locator: str
    observed_date: str | None = None
    page_date: str | None = None
    identity_established: bool = False
    identity_evidence_locator: str | None = None


@dataclass(frozen=True)
class SyntheticPayloadHint:
    payload_sha256: str
    provenance_locator: str
    independently_established: bool = False


@dataclass(frozen=True)
class MissingView:
    case_id: str
    page_id: str
    original_ref: str
    target_url: str
    role: str
    page_date: str | None = None
    payload_hint: SyntheticPayloadHint | None = None
    source_archive_sha256: str = "synthetic-source-archive"
    source_encoding: str = "utf-8"


@dataclass(frozen=True)
class Truth:
    identity_class: str
    temporal_state: str
    negative_control: bool
    withheld_captures: tuple[SyntheticCapture, ...] = ()
    withheld_aliases: tuple[SyntheticAlias, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class SyntheticCase:
    missing: MissingView
    captures: tuple[SyntheticCapture, ...]
    aliases: tuple[SyntheticAlias, ...]
    truth: Truth
    scenario_family: str
    expected_method: str
    baseline_captures: tuple[SyntheticCapture, ...] = ()


class CandidateView:
    """Candidate-visible projection; contains no truth or withheld records."""

    __slots__ = ("missing", "captures", "aliases", "baseline_captures", "exact",
                 "by_payload", "by_host_basename", "by_host_basename_fold",
                 "aliases_by_from")

    def __init__(self, missing, captures, aliases, baseline_captures=()):
        self.missing = missing
        self.captures = tuple(sorted(captures, key=_capture_sort_key))
        self.aliases = tuple(sorted(aliases, key=_alias_sort_key))
        self.baseline_captures = tuple(sorted(baseline_captures, key=_capture_sort_key))
        exact = defaultdict(list)
        by_payload = defaultdict(list)
        by_basename = defaultdict(list)
        by_fold = defaultdict(list)
        for capture in self.captures:
            exact[capture.url].append(capture)
            by_payload[capture.payload_sha256].append(capture)
            parsed = _parse_url(capture.url)
            if parsed is not None:
                host = parsed.hostname or ""
                basename = parsed.path.rsplit("/", 1)[-1]
                by_basename[(host, parsed.scheme, parsed.query, basename)].append(capture)
                by_fold[(host, parsed.scheme, parsed.query, basename.lower())].append(capture)
        alias_map = defaultdict(list)
        for alias in self.aliases:
            alias_map[alias.from_url].append(alias)
        self.exact = MappingProxyType({k: tuple(v) for k, v in exact.items()})
        self.by_payload = MappingProxyType({k: tuple(v) for k, v in by_payload.items()})
        self.by_host_basename = MappingProxyType({k: tuple(v) for k, v in by_basename.items()})
        self.by_host_basename_fold = MappingProxyType({k: tuple(v) for k, v in by_fold.items()})
        self.aliases_by_from = MappingProxyType({k: tuple(v) for k, v in alias_map.items()})


@dataclass(frozen=True)
class Proposal:
    proposed_class: str
    candidate_url: str
    payload_sha256: str | None
    source_locators: tuple[str, ...]
    temporal: str
    reason: str = ""
    observation_only: bool = False


@dataclass(frozen=True)
class Outcome:
    target_ordinal: int
    method: str
    classification: str
    temporal: str = "undated-unknown"
    conflict: bool = False
    overflow: bool = False
    truncated: bool = False
    not_evaluated: bool = False
    observation_only: bool = False
    proposal_count: int = 0
    retained_count: int = 0
    dropped_count: int = 0
    reason: str = ""


def _capture_sort_key(capture):
    return (capture.url, capture.payload_sha256, capture.source_locator,
            capture.payload_size, capture.captured_at or "", capture.soft404,
            capture.quarantined, capture.archive_id)


def _alias_sort_key(alias):
    return (alias.from_url, alias.to_url, alias.evidence_kind,
            alias.evidence_locator, alias.observed_date or "", alias.page_date or "",
            alias.identity_established, alias.identity_evidence_locator or "")


def _proposal_sort_key(proposal):
    return (proposal.candidate_url, proposal.payload_sha256 or "",
            proposal.proposed_class, proposal.temporal, proposal.reason,
            proposal.observation_only)


def _parse_url(url):
    try:
        parsed = urlsplit(url)
    except (ValueError, UnicodeError, TypeError):
        return None
    return parsed


def _usable_capture(capture):
    return (capture.payload_size > 0 and not capture.soft404
            and not capture.quarantined)


def _parse_iso_date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _within_policy_window(left_date, right_date, max_days):
    return abs((right_date - left_date).days) <= max_days


def _capture_temporal(page_date, captures, policy=TEMPORAL_POLICY):
    page = _parse_iso_date(page_date)
    if page is None:
        return "undated-unknown"
    dates = [_parse_iso_date(capture.captured_at) for capture in captures]
    if not dates or any(value is None for value in dates):
        return "undated-unknown"
    compatible = [
        _within_policy_window(page, observed, policy.destination_capture_max_days)
        for observed in dates
    ]
    return "dated-compatible" if all(compatible) else "dated-conflicting"


def assess_alias_temporal(page_date, alias, destination_captures,
                          policy=TEMPORAL_POLICY):
    """Explicit, independently assessed alias observation and destination dates."""
    page = _parse_iso_date(page_date)
    observed = _parse_iso_date(alias.observed_date)
    if page is None or observed is None:
        return "undated-unknown", "alias-observation-date-unknown"
    if not _within_policy_window(page, observed, policy.alias_observation_max_days):
        return "dated-conflicting", "alias-observation-window-exceeded"
    capture_dates = [_parse_iso_date(capture.captured_at)
                     for capture in destination_captures]
    if policy.require_destination_capture_date and (
            not capture_dates or any(value is None for value in capture_dates)):
        return "undated-unknown", "destination-capture-date-unknown"
    if any(not _within_policy_window(page, value, policy.destination_capture_max_days)
           for value in capture_dates if value is not None):
        return "dated-conflicting", "destination-capture-date-conflict"
    return "dated-compatible", ""


def _valid_payload_hint(hint):
    return (isinstance(hint, SyntheticPayloadHint)
            and isinstance(hint.payload_sha256, str)
            and len(hint.payload_sha256) == 64
            and all(ch in "0123456789abcdef" for ch in hint.payload_sha256)
            and isinstance(hint.provenance_locator, str)
            and hint.provenance_locator.startswith("synthetic:independent:")
            and hint.independently_established is True)


def project_candidate_view(missing, captures, aliases, withheld_locators=(),
                           withheld_captures=(), withheld_aliases=(),
                           baseline_captures=()):
    """Build candidate view after removing withheld evidence and rebuilding indexes."""
    withheld = set(withheld_locators)
    withheld_urls = set()
    withheld_digests = set()
    for capture in withheld_captures:
        withheld.add(capture.source_locator)
        withheld_urls.add(capture.url)
        withheld_digests.add(capture.payload_sha256)
    for alias in withheld_aliases:
        withheld.add(alias.evidence_locator)
        if alias.identity_evidence_locator:
            withheld.add(alias.identity_evidence_locator)
        withheld_urls.add(alias.to_url)

    def capture_allowed(capture):
        return (capture.source_locator not in withheld
                and capture.url not in withheld_urls
                and capture.payload_sha256 not in withheld_digests)

    def alias_allowed(alias):
        if alias.evidence_locator in withheld:
            return False
        if alias.identity_evidence_locator and alias.identity_evidence_locator in withheld:
            return False
        if alias.to_url in withheld_urls:
            return False
        return True

    visible_captures = tuple(c for c in captures if capture_allowed(c))
    visible_baseline = tuple(c for c in baseline_captures if capture_allowed(c))
    visible_aliases = tuple(a for a in aliases if alias_allowed(a))
    hint = missing.payload_hint
    if (hint is not None
            and (not _valid_payload_hint(hint)
                 or hint.provenance_locator in withheld
                 or hint.payload_sha256 in withheld_digests)):
        missing = replace(missing, payload_hint=None)
    return CandidateView(missing, visible_captures, visible_aliases,
                         baseline_captures=visible_baseline)


def isolate_candidate_view(case):
    return project_candidate_view(
        case.missing, case.captures, case.aliases,
        withheld_captures=case.truth.withheld_captures,
        withheld_aliases=case.truth.withheld_aliases,
        baseline_captures=case.baseline_captures)


def serialize_candidate_view(view):
    """Deterministic, JSON-safe representation used only for isolation checks."""
    return {
        "missing": asdict(view.missing),
        "captures": [asdict(c) for c in view.captures],
        "aliases": [asdict(a) for a in view.aliases],
        "baseline_captures": [asdict(c) for c in view.baseline_captures],
        "exact_keys": sorted(view.exact),
        "payload_keys": sorted(view.by_payload),
        "basename_keys": sorted("/".join(k) for k in view.by_host_basename),
        "basename_fold_keys": sorted("/".join(k) for k in view.by_host_basename_fold),
        "alias_keys": sorted(view.aliases_by_from),
    }


def _merge_proposals(proposals):
    groups = {}
    for proposal in proposals:
        key = (proposal.proposed_class, proposal.candidate_url,
               proposal.payload_sha256, proposal.temporal, proposal.reason,
               proposal.observation_only)
        groups.setdefault(key, set()).update(proposal.source_locators)
    merged = [
        Proposal(key[0], key[1], key[2], tuple(sorted(locators)), key[3], key[4], key[5])
        for key, locators in groups.items()
    ]
    return tuple(sorted(merged, key=_proposal_sort_key))


class ReconstructionBaselineAdapter:
    """Adapter from existing reconstruction baseline resolver to the trial view."""

    version = BASELINE_ADAPTER_VERSION

    def __init__(self, view):
        self.view = view
        self.rows = []
        self.index = defaultdict(list)
        self.folded = defaultdict(list)
        self.by_locator = {}
        for ordinal, capture in enumerate(view.baseline_captures):
            parsed = _parse_url(capture.url)
            if parsed is None or parsed.scheme not in ("http", "https"):
                continue
            host = (parsed.hostname or "").lower()
            path = (parsed.path or "/").encode("utf-8")
            if parsed.query:
                path += b"?" + parsed.query.encode("utf-8")
            row = {
                "id": ordinal,
                "archive_sha256": capture.archive_id,
                "member_ordinal": ordinal,
                "sha256": capture.payload_sha256,
                "size": capture.payload_size,
                "host": host,
                "path_hex": path.hex(),
                "url": capture.url,
                "source_locator": capture.source_locator,
            }
            self.rows.append(row)
            self.index[(host, path)].append(row)
            if b"?" not in path:
                self.folded[(host, path.lower())].append(row)
            self.by_locator[capture.source_locator] = capture

    def _temporal(self, source_locators):
        captures = [self.by_locator[locator] for locator in source_locators
                    if locator in self.by_locator]
        return _capture_temporal(self.view.missing.page_date, captures)

    def resolve_proposals(self, view=None):
        view = view or self.view
        if not self.rows:
            return ()
        matches, method = reference_candidates(
            view.missing.target_url, view.missing.source_encoding,
            self.index, self.folded)
        target, method = choose_reference(
            matches, method, view.missing.source_archive_sha256)
        if target is not None:
            locator = target["source_locator"]
            return (Proposal(
                "confirmed-url-capture", target["url"], target["sha256"],
                (locator,), self._temporal((locator,)), "baseline:" + method),)
        if matches and method == "conflicting-candidates":
            return tuple(Proposal(
                "ambiguous", row["url"], row["sha256"], (row["source_locator"],),
                self._temporal((row["source_locator"],)),
                "baseline:conflicting-candidates") for row in matches)
        return ()


def _method_baseline(view):
    return ReconstructionBaselineAdapter(view).resolve_proposals(view)


def _method_exact(view):
    captures = view.exact.get(view.missing.target_url, ())
    if not captures:
        return ()
    payloads = defaultdict(list)
    for capture in captures:
        payloads[capture.payload_sha256].append(capture.source_locator)
    if len(payloads) > 1:
        return tuple(
            Proposal("ambiguous", view.missing.target_url, digest,
                     tuple(sorted(locators)), _capture_temporal(view.missing.page_date, captures),
                     "same-url-payload-conflict")
            for digest, locators in sorted(payloads.items()))
    usable = [capture for capture in captures if _usable_capture(capture)]
    if not usable:
        return ()
    digest, locators = next(iter(payloads.items()))
    return (Proposal("confirmed-url-capture", view.missing.target_url, digest,
                     tuple(sorted(locators)),
                     _capture_temporal(view.missing.page_date, captures)),)


def _method_alias(view):
    aliases = view.aliases_by_from.get(view.missing.target_url, ())
    proposals = []
    for alias in aliases:
        if alias.evidence_kind == "meta-refresh":
            proposals.append(Proposal("unresolved", alias.to_url, None,
                                      (alias.evidence_locator,), "undated-unknown",
                                      "meta-refresh-observation-only", True))
            continue
        if alias.evidence_kind not in ("dated-link", "dated-directory", "dated-profile"):
            continue
        if not (alias.identity_established and alias.identity_evidence_locator):
            proposals.append(Proposal("unresolved", alias.to_url, None,
                                      (alias.evidence_locator,), "undated-unknown",
                                      "alias-identity-evidence-missing", True))
            continue
        captures = view.exact.get(alias.to_url, ())
        if not captures:
            continue
        payloads = sorted({capture.payload_sha256 for capture in captures})
        if len(payloads) > 1:
            proposals.append(Proposal("ambiguous", alias.to_url, None,
                                      tuple(sorted(c.source_locator for c in captures)),
                                      "dated-conflicting", "alias-target-conflict", False))
            continue
        usable = [capture for capture in captures if _usable_capture(capture)]
        if not usable:
            continue
        temporal, reason = assess_alias_temporal(
            view.missing.page_date or alias.page_date, alias, captures)
        locators = tuple(sorted(c.source_locator for c in captures))
        if temporal == "dated-compatible":
            proposals.append(Proposal("confirmed-dated-alias", alias.to_url,
                                      payloads[0], locators, temporal))
        elif temporal == "dated-conflicting":
            proposals.append(Proposal("ambiguous", alias.to_url, payloads[0],
                                      locators, temporal, reason, False))
        else:
            proposals.append(Proposal("unresolved", alias.to_url, payloads[0],
                                      locators, temporal, reason, False))
    return tuple(proposals)


def _method_payload(view):
    hint = view.missing.payload_hint
    if not _valid_payload_hint(hint):
        return ()
    matches = [capture for capture in view.by_payload.get(hint.payload_sha256, ())
               if capture.url != view.missing.target_url and _usable_capture(capture)]
    if not matches:
        return ()
    return tuple(
        Proposal("inferred-payload-substitution", capture.url, capture.payload_sha256,
                 (capture.source_locator,), "undated-unknown")
        for capture in matches)


def _method_contextual(view):
    parsed_target = _parse_url(view.missing.target_url)
    if parsed_target is None or parsed_target.scheme not in ("http", "https"):
        return ()
    host = parsed_target.hostname or ""
    basename = parsed_target.path.rsplit("/", 1)[-1]
    if not basename:
        return ()
    query = parsed_target.query
    exact_key = (host, parsed_target.scheme, query, basename)
    candidates = list(view.by_host_basename.get(exact_key, ()))
    if not candidates:
        fold_key = (host, parsed_target.scheme, query, basename.lower())
        candidates = list(view.by_host_basename_fold.get(fold_key, ()))
    filtered = [capture for capture in candidates
                if capture.url != view.missing.target_url and _usable_capture(capture)]
    return tuple(
        Proposal("inferred-contextual-substitution", capture.url,
                 capture.payload_sha256, (capture.source_locator,), "undated-unknown")
        for capture in filtered)


_METHOD_FUNCS = MappingProxyType({
    "M0-baseline": _method_baseline,
    "M1-exact-url": _method_exact,
    "M2-dated-alias": _method_alias,
    "M3-payload": _method_payload,
    "M4-contextual": _method_contextual,
})
assert tuple(_METHOD_FUNCS) == METHOD_NAMES


@dataclass(frozen=True)
class RunBudget:
    wall_seconds: float = 120.0
    max_rss_kib: int = 256 * 1024
    max_analysis_payload_bytes: int = 64 * 1024 * 1024
    max_scratch_bytes: int = 64 * 1024 * 1024


class RecoveryBudgetError(RuntimeError):
    def __init__(self, receipt):
        super().__init__(receipt["reason"])
        self.receipt = receipt


def _default_rss_kib():
    try:
        with open("/proc/self/status", encoding="utf-8") as stream:
            for line in stream:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1])
    except (OSError, ValueError):
        pass
    try:
        return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except Exception:
        return 0


class ResourceGuard:
    """Bounded-run accounting and fail-closed receipt generation."""

    def __init__(self, budget=None, *, clock=None, rss_kib=None):
        self.budget = budget or RunBudget()
        self._clock = clock or time.monotonic
        self._rss = rss_kib or _default_rss_kib
        self.start = self._clock()
        self.phase = "init"
        self.completed_units = 0
        self.candidate_payload_bytes_read = 0
        self.integrity_verification_bytes_read = 0
        self.scratch_bytes = 0
        self.peak_rss_kib = self._rss()

    def _receipt(self, reason, limit, observed):
        return {
            "result": "BUDGET_EXCEEDED",
            "reason": reason,
            "limit": limit,
            "observed": observed,
            "phase": self.phase,
            "elapsed_seconds": round(self._clock() - self.start, 6),
            "peak_rss_kib": self.peak_rss_kib,
            "candidate_payload_bytes_read": self.candidate_payload_bytes_read,
            "integrity_verification_bytes_read": self.integrity_verification_bytes_read,
            "scratch_bytes": self.scratch_bytes,
            "completed_units": self.completed_units,
            "mainframe_untouched": True,
        }

    def _fail(self, reason, limit, observed):
        raise RecoveryBudgetError(self._receipt(reason, limit, observed))

    def check(self, phase=None):
        if phase is not None:
            self.phase = phase
        elapsed = self._clock() - self.start
        rss = int(self._rss())
        if rss > self.peak_rss_kib:
            self.peak_rss_kib = rss
        if elapsed > self.budget.wall_seconds:
            self._fail("wall-time", self.budget.wall_seconds, round(elapsed, 6))
        if rss > self.budget.max_rss_kib:
            self._fail("aggregate-memory", self.budget.max_rss_kib, rss)

    def record_integrity_read(self, byte_count):
        if byte_count < 0:
            raise ValueError("Negative integrity byte count")
        self.integrity_verification_bytes_read += byte_count
        self.check()

    def charge_payload_read(self, byte_count, phase=None):
        if byte_count < 0:
            raise ValueError("Negative payload byte count")
        self.check(phase=phase)
        observed = self.candidate_payload_bytes_read + byte_count
        if observed > self.budget.max_analysis_payload_bytes:
            self._fail("candidate-payload-read", self.budget.max_analysis_payload_bytes,
                       observed)
        self.candidate_payload_bytes_read = observed

    def charge_scratch(self, byte_count, phase=None):
        if byte_count < 0:
            raise ValueError("Negative scratch byte count")
        self.check(phase=phase)
        observed = self.scratch_bytes + byte_count
        if observed > self.budget.max_scratch_bytes:
            self._fail("scratch-storage", self.budget.max_scratch_bytes, observed)
        self.scratch_bytes = observed

    def cost(self):
        self.check()
        return {
            "wall_seconds": round(self._clock() - self.start, 6),
            "peak_rss_kib": self.peak_rss_kib,
            "candidate_payload_bytes_read": self.candidate_payload_bytes_read,
            "integrity_verification_bytes_read": self.integrity_verification_bytes_read,
            "scratch_bytes": self.scratch_bytes,
            "completed_units": self.completed_units,
        }


def host_capacity_preflight(target_path, *, budget=None,
                            host_memory_reserve_bytes=2 * 1024**3,
                            host_disk_reserve_bytes=1 * 1024**3,
                            ledger_reserve_bytes=20 * 1024**2,
                            meminfo_path="/proc/meminfo", disk_usage=shutil.disk_usage):
    """Read-only host reserve check before starting a bounded run."""
    budget = budget or RunBudget()
    mem_required = budget.max_rss_kib * 1024 + host_memory_reserve_bytes
    disk_required = (budget.max_scratch_bytes + ledger_reserve_bytes
                     + host_disk_reserve_bytes)
    reasons = []
    mem_available = None
    try:
        with open(meminfo_path, encoding="utf-8") as stream:
            for line in stream:
                if line.startswith("MemAvailable:"):
                    mem_available = int(line.split()[1]) * 1024
                    break
    except (OSError, ValueError):
        mem_available = None
    if mem_available is None:
        reasons.append("mem-available-unreadable")
    elif mem_available < mem_required:
        reasons.append("insufficient-available-memory")
    try:
        disk_free = disk_usage(target_path).free
    except OSError:
        disk_free = None
        reasons.append("disk-usage-unreadable")
    if disk_free is not None and disk_free < disk_required:
        reasons.append("insufficient-free-disk")
    return {
        "result": "PASS" if not reasons else "FAIL",
        "scope": "host-capacity-preflight",
        "mem_available_bytes": mem_available,
        "mem_required_bytes": mem_required,
        "disk_free_bytes": disk_free,
        "disk_required_bytes": disk_required,
        "reasons": reasons,
        "mainframe_untouched": True,
    }


class GuardedReader:
    """Payload reader charging candidate-analysis bytes to the guard."""

    def __init__(self, guard, *, phase="candidate-read"):
        self.guard = guard
        self.phase = phase

    def read_file(self, path, *, chunk_size=1024 * 1024):
        digest = sha256()
        total = 0
        with open(path, "rb") as stream:
            while True:
                remaining = (self.guard.budget.max_analysis_payload_bytes
                             - self.guard.candidate_payload_bytes_read)
                if remaining <= 0:
                    probe = stream.read(1)
                    if not probe:
                        break
                    self.guard.charge_payload_read(1, phase=self.phase)
                data = stream.read(min(chunk_size, remaining + 1))
                if not data:
                    break
                self.guard.charge_payload_read(len(data), phase=self.phase)
                digest.update(data)
                total += len(data)
        return total, digest.hexdigest()


class GuardedScratch:
    """Private scratch writer enforcing scratch budget before creating files."""

    def __init__(self, guard, root, *, phase="scratch-write"):
        self.guard = guard
        self.root = os.path.abspath(os.fspath(root))
        self.phase = phase

    def write(self, relative, data, *, mode=0o600):
        if not isinstance(data, (bytes, bytearray)):
            raise TypeError("Scratch data must be bytes")
        candidate = os.path.abspath(os.path.join(self.root, relative))
        if os.path.commonpath([candidate, self.root]) != self.root or candidate == self.root:
            raise ValueError("Scratch path escapes private root")
        if os.path.lexists(candidate):
            raise FileExistsError(candidate)
        parent = os.path.dirname(candidate)
        real_parent = os.path.realpath(parent)
        real_root = os.path.realpath(self.root)
        if (not os.path.isdir(parent)
                or not (real_parent == real_root
                        or real_parent.startswith(real_root + os.sep))):
            raise ValueError("Scratch parent is outside private root")
        self.guard.charge_scratch(len(data), phase=self.phase)
        fd = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     mode)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        except Exception:
            try:
                os.unlink(candidate)
            except OSError:
                pass
            raise
        return candidate


def write_failure_receipt(receipt_path, receipt):
    """Atomically publish exclusive 0600 diagnostic receipt; preserve old receipts."""
    path = os.path.abspath(os.fspath(receipt_path))
    directory = os.path.dirname(path)
    if os.path.lexists(path):
        raise FileExistsError(path)
    payload = json.dumps(receipt, sort_keys=True, indent=2).encode("utf-8") + b"\n"
    temporary = os.path.join(
        directory, f".{os.path.basename(path)}.tmp.{os.getpid()}.{time.time_ns()}")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        if os.path.lexists(path):
            raise FileExistsError(path)
        os.replace(temporary, path)
        dir_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
    return path


def _process_tree_pids(root_pid):
    seen = set()
    stack = [root_pid]
    while stack:
        pid = stack.pop()
        if pid in seen:
            continue
        seen.add(pid)
        task_dir = f"/proc/{pid}/task"
        try:
            tids = os.listdir(task_dir)
        except OSError:
            continue
        for tid in tids:
            try:
                with open(f"{task_dir}/{tid}/children", encoding="utf-8") as stream:
                    stack.extend(int(value) for value in stream.read().split())
            except (OSError, ValueError):
                continue
    return seen


def _process_tree_rss_bytes(root_pid):
    total = 0
    for pid in _process_tree_pids(root_pid):
        try:
            with open(f"/proc/{pid}/status", encoding="utf-8") as stream:
                for line in stream:
                    if line.startswith("VmRSS:"):
                        total += int(line.split()[1]) * 1024
                        break
        except (OSError, ValueError):
            continue
    return total


def run_with_watchdog(argv, *, timeout_seconds, max_memory_bytes, receipt_path,
                      cwd=None, env=None, poll_interval=0.05,
                      terminate_grace=0.5):
    """External minimal watchdog with actual timeout/memory/signal enforcement."""
    receipt_path = os.path.abspath(os.fspath(receipt_path))
    if os.path.lexists(receipt_path):
        raise FileExistsError(receipt_path)
    if timeout_seconds <= 0 or max_memory_bytes <= 0:
        raise ValueError("Watchdog limits must be positive")
    start = time.monotonic()
    process = subprocess.Popen(
        list(argv), cwd=cwd, env=env, stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True)
    pending_signal = [None]
    previous_handlers = {}
    try:
        for signum in (signal.SIGINT, signal.SIGTERM):
            try:
                previous_handlers[signum] = signal.getsignal(signum)
                signal.signal(signum, lambda number, frame: pending_signal.__setitem__(0, number))
            except (ValueError, OSError):
                pass
        reason = None
        peak_rss = 0
        try:
            while True:
                if process.poll() is not None:
                    break
                if pending_signal[0] is not None:
                    reason = "interrupted"
                    break
                elapsed = time.monotonic() - start
                rss = _process_tree_rss_bytes(process.pid)
                if rss > peak_rss:
                    peak_rss = rss
                if elapsed > timeout_seconds:
                    reason = "timeout"
                    break
                if rss > max_memory_bytes:
                    reason = "memory-limit"
                    break
                time.sleep(min(poll_interval,
                               max(0.001, timeout_seconds - elapsed)))
        finally:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                deadline = time.monotonic() + terminate_grace
                while process.poll() is None and time.monotonic() < deadline:
                    time.sleep(min(0.02, terminate_grace))
                if process.poll() is None:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                try:
                    process.wait(timeout=terminate_grace)
                except subprocess.TimeoutExpired:
                    pass
            else:
                process.wait()
        elapsed = time.monotonic() - start
        exit_code = process.returncode
        if reason is None and exit_code != 0:
            reason = "nonzero-exit"
        if reason is None:
            return {
                "result": "PASS",
                "reason": "",
                "exit_code": 0,
                "child_pid": process.pid,
                "elapsed_seconds": round(elapsed, 6),
                "peak_rss_bytes": peak_rss,
                "receipt_path": None,
            }
        result = "INTERRUPTED" if reason == "interrupted" else (
            "BUDGET_EXCEEDED" if reason in ("timeout", "memory-limit")
            else "WATCHDOG_FAILURE")
        receipt = {
            "result": result,
            "reason": reason,
            "signal": pending_signal[0],
            "child_pid": process.pid,
            "exit_code": exit_code,
            "elapsed_seconds": round(elapsed, 6),
            "peak_rss_bytes": peak_rss,
            "limits": {
                "timeout_seconds": timeout_seconds,
                "max_memory_bytes": max_memory_bytes,
            },
            "mainframe_untouched": True,
        }
        write_failure_receipt(receipt_path, receipt)
        return {
            "result": result,
            "reason": reason,
            "signal": pending_signal[0],
            "exit_code": exit_code,
            "child_pid": process.pid,
            "elapsed_seconds": round(elapsed, 6),
            "peak_rss_bytes": peak_rss,
            "receipt_path": receipt_path,
        }
    finally:
        for signum, handler in previous_handlers.items():
            try:
                signal.signal(signum, handler)
            except (ValueError, OSError):
                pass


def _classify(proposals, *, overflow, dropped, conflict):
    proposal_count = len(proposals) + dropped
    retained_count = len(proposals)
    temporal = ("dated-conflicting" if any(p.temporal == "dated-conflicting" for p in proposals)
                else (proposals[0].temporal if proposals else "undated-unknown"))
    if overflow:
        return Outcome(-1, "", "ambiguous-truncated", temporal, conflict=True,
                       overflow=True, truncated=True, proposal_count=proposal_count,
                       retained_count=retained_count, dropped_count=dropped,
                       reason="candidate-overflow")
    if not proposals:
        return Outcome(-1, "", "unresolved", "undated-unknown", proposal_count=0,
                       retained_count=0, reason="no-candidate")
    if len(proposals) == 1:
        proposal = proposals[0]
        if proposal.proposed_class == "unresolved":
            return Outcome(-1, "", "unresolved", proposal.temporal,
                           observation_only=proposal.observation_only,
                           proposal_count=1, retained_count=1,
                           reason=proposal.reason)
        if proposal.proposed_class == "ambiguous":
            return Outcome(-1, "", "ambiguous", proposal.temporal, conflict=True,
                           proposal_count=1, retained_count=1, reason=proposal.reason)
        return Outcome(-1, "", proposal.proposed_class, proposal.temporal,
                       conflict=conflict, proposal_count=1, retained_count=1,
                       reason=proposal.reason)
    return Outcome(-1, "", "ambiguous", temporal, conflict=conflict,
                   proposal_count=len(proposals), retained_count=len(proposals),
                   reason="multiple-candidates")


def _aggregate(outcomes, rows, guard, *, global_truncated, cutoff, max_candidates,
               global_limit, result, method_fingerprint):
    by_method = {}
    for method in METHOD_NAMES:
        method_outcomes = [o for o in outcomes if o.method == method]
        class_counts = Counter(o.classification for o in method_outcomes)
        temporal_counts = Counter(o.temporal for o in method_outcomes)
        by_method[method] = {
            "pairs": len(method_outcomes),
            "classes": {name: class_counts.get(name, 0) for name in CLASSES},
            "temporal": {name: temporal_counts.get(name, 0) for name in TEMPORAL_STATES},
            "confirmed_url_availability": sum(
                class_counts.get(name, 0) for name in CONFIRMED_CLASSES),
            "confirmed_temporally_compatible": sum(
                1 for o in method_outcomes
                if o.classification in CONFIRMED_CLASSES and o.temporal == "dated-compatible"),
            "inferred_substitution": sum(
                class_counts.get(name, 0) for name in INFERRED_CLASSES),
            "ambiguous": class_counts.get("ambiguous", 0) + class_counts.get("ambiguous-truncated", 0),
            "unresolved": class_counts.get("unresolved", 0),
            "overflow_pairs": sum(1 for o in method_outcomes if o.overflow),
            "truncated_pairs": sum(1 for o in method_outcomes if o.truncated),
            "not_evaluated_pairs": sum(1 for o in method_outcomes if o.not_evaluated),
            "dropped_rows_by_overflow": sum(o.dropped_count for o in method_outcomes if o.overflow),
            "policy_tier_violations": sum(
                1 for o in method_outcomes
                if (o.truncated or o.overflow) and o.classification in CONFIRMED_CLASSES + INFERRED_CLASSES),
        }
    total_by_class = Counter(o.classification for o in outcomes)
    total_by_temporal = Counter(o.temporal for o in outcomes)
    aggregate = {
        "result": result,
        "public_scope": "aggregate-only-synthetic",
        "method_version": METHOD_VERSION,
        "method_fingerprint": method_fingerprint,
        "schema_version": SCHEMA_VERSION,
        "temporal_policy": {
            "version": TEMPORAL_POLICY.policy_version,
            "fingerprint": TEMPORAL_POLICY_FINGERPRINT,
            "alias_observation_max_days": TEMPORAL_POLICY.alias_observation_max_days,
            "destination_capture_max_days": TEMPORAL_POLICY.destination_capture_max_days,
            "require_identity_evidence": TEMPORAL_POLICY.require_identity_evidence,
            "require_destination_capture_date": TEMPORAL_POLICY.require_destination_capture_date,
        },
        "baseline_adapter": {
            "method": "M0-baseline",
            "adapter_version": BASELINE_ADAPTER_VERSION,
            "implementation": "geocities_rebuild.international_pilot.reference_candidates+choose_reference",
            "synthetic_placeholder": False,
        },
        "methods": list(METHOD_NAMES),
        "case_count": len({o.target_ordinal for o in outcomes}),
        "pairs_evaluated": len(outcomes),
        "total_class_counts": {name: total_by_class.get(name, 0) for name in CLASSES},
        "total_temporal_counts": {name: total_by_temporal.get(name, 0) for name in TEMPORAL_STATES},
        "confirmed_url_availability_total": sum(
            1 for o in outcomes if o.classification in CONFIRMED_CLASSES),
        "confirmed_temporally_compatible_total": sum(
            1 for o in outcomes
            if o.classification in CONFIRMED_CLASSES and o.temporal == "dated-compatible"),
        "inferred_substitution_total": sum(
            1 for o in outcomes if o.classification in INFERRED_CLASSES),
        "ambiguous_total": total_by_class.get("ambiguous", 0) + total_by_class.get(
            "ambiguous-truncated", 0),
        "overflow_pairs_total": sum(1 for o in outcomes if o.overflow),
        "truncated_pairs_total": sum(1 for o in outcomes if o.truncated),
        "not_evaluated_pairs_total": sum(1 for o in outcomes if o.not_evaluated),
        "dropped_rows_by_overflow_total": sum(o.dropped_count for o in outcomes if o.overflow),
        "global_row_limit": global_limit,
        "per_method_target_retention_limit": max_candidates,
        "global_truncated": global_truncated,
        "cutoff_target_ordinal": cutoff[0] if cutoff else None,
        "cutoff_method": cutoff[1] if cutoff else None,
        "cutoff_row_index": cutoff[2] if cutoff else None,
        "retained_candidate_rows": len(rows),
        "cost": guard.cost(),
        "visual_fidelity_claimed": False,
        "by_method": by_method,
    }
    return aggregate


def _false_confirmed_negative_controls(cases, outcomes_by_key):
    controls = 0
    false_confirmed = 0
    for ordinal, case in enumerate(cases):
        if not case.truth.negative_control:
            continue
        controls += 1
        for method in METHOD_NAMES:
            outcome = outcomes_by_key.get((ordinal, method))
            if outcome and outcome.classification in CONFIRMED_CLASSES:
                false_confirmed += 1
    return controls, false_confirmed


def score_synthetic(cases, result):
    outcomes_by_key = {(o.target_ordinal, o.method): o for o in result["outcomes"]}
    matched = mismatched = policy_violations = 0
    for ordinal, case in enumerate(cases):
        outcome = outcomes_by_key[(ordinal, case.expected_method)]
        if (outcome.classification == case.truth.identity_class
                and outcome.temporal == case.truth.temporal_state):
            matched += 1
        else:
            mismatched += 1
        if ((outcome.overflow or outcome.truncated)
                and outcome.classification in CONFIRMED_CLASSES + INFERRED_CLASSES):
            policy_violations += 1
        if outcome.classification in CONFIRMED_CLASSES and outcome.temporal not in (
                "dated-compatible", "undated-unknown", "dated-conflicting"):
            policy_violations += 1
    controls, false_confirmed = _false_confirmed_negative_controls(cases, outcomes_by_key)
    return {
        "labelled_cases": len(cases),
        "matched_expected": matched,
        "mismatched": mismatched,
        "negative_controls": controls,
        "negative_control_false_confirmed": false_confirmed,
        "policy_tier_violations": policy_violations + false_confirmed,
        "public_scope": "aggregate-only-synthetic",
    }


def run_synthetic_study(cases, *, budget=None, max_candidates=DEFAULT_MAX_CANDIDATES,
                        global_limit=DEFAULT_GLOBAL_ROW_LIMIT, guard=None, clock=None,
                        rss_kib=None, receipt_path=None):
    guard = guard or ResourceGuard(budget or RunBudget(), clock=clock, rss_kib=rss_kib)
    method_fingerprint = study_fingerprint(max_candidates=max_candidates,
                                           global_limit=global_limit)
    outcomes = []
    rows = []
    global_truncated = False
    cutoff = None
    stop = False
    total_pairs = len(cases) * len(METHOD_NAMES)
    ledger_rows = []
    try:
        for ordinal, case in enumerate(cases):
            if stop:
                for method in METHOD_NAMES:
                    outcomes.append(Outcome(ordinal, method, "not-evaluated-truncated",
                                            truncated=True, not_evaluated=True,
                                            reason="global-row-limit"))
                continue
            view = isolate_candidate_view(case)
            for method in METHOD_NAMES:
                guard.check(phase=f"case-{ordinal}:{method}")
                if stop:
                    outcomes.append(Outcome(ordinal, method, "not-evaluated-truncated",
                                            truncated=True, not_evaluated=True,
                                            reason="global-row-limit"))
                    continue
                proposals = _merge_proposals(_METHOD_FUNCS[method](view) or ())
                total_proposals = len(proposals)
                overflow = total_proposals > max_candidates
                retained = proposals[:max_candidates]
                dropped = total_proposals - len(retained)
                conflict = False
                per_url = defaultdict(set)
                for proposal in proposals:
                    per_url[proposal.candidate_url].add(proposal.payload_sha256)
                conflict = any(len(values) > 1 for values in per_url.values())
                pair_rows = []
                hit_limit = False
                for proposal in retained:
                    if len(rows) >= global_limit:
                        global_truncated = True
                        cutoff = (ordinal, method, len(rows), _proposal_sort_key(proposal))
                        stop = True
                        hit_limit = True
                        break
                    row = {
                        "target_ordinal": ordinal,
                        "method": method,
                        "proposed_class": proposal.proposed_class,
                        "candidate_url": proposal.candidate_url,
                        "payload_sha256": proposal.payload_sha256,
                        "source_locators": list(proposal.source_locators),
                        "temporal": proposal.temporal,
                        "reason": proposal.reason,
                        "observation_only": proposal.observation_only,
                    }
                    rows.append(row)
                    pair_rows.append(row)
                if hit_limit:
                    outcomes.append(Outcome(ordinal, method, "not-evaluated-truncated",
                                            temporal="undated-unknown",
                                            overflow=overflow, truncated=True,
                                            not_evaluated=True, proposal_count=total_proposals,
                                            retained_count=len(pair_rows), dropped_count=dropped,
                                            reason="global-row-limit"))
                    ledger_rows.extend(pair_rows)
                    guard.completed_units += 1
                    continue
                outcome = _classify(retained, overflow=overflow, dropped=dropped, conflict=conflict)
                outcome = Outcome(
                    ordinal, method, outcome.classification, outcome.temporal,
                    outcome.conflict, outcome.overflow, outcome.truncated,
                    outcome.not_evaluated, outcome.observation_only,
                    outcome.proposal_count, outcome.retained_count,
                    outcome.dropped_count, outcome.reason)
                outcomes.append(outcome)
                ledger_rows.extend(pair_rows)
                guard.completed_units += 1
        if global_truncated:
            result = "TRUNCATED"
        else:
            result = "PASS"
        aggregate = _aggregate(outcomes, rows, guard, global_truncated=global_truncated,
                               cutoff=cutoff, max_candidates=max_candidates,
                               global_limit=global_limit, result=result,
                               method_fingerprint=method_fingerprint)
        return {
            "result": result,
            "aggregate": aggregate,
            "outcomes": outcomes,
            "ledger": ledger_rows,
            "cutoff_marker": cutoff,
            "global_truncated": global_truncated,
            "budget_receipt": None,
        }
    except RecoveryBudgetError as error:
        partial_digest = sha256(json.dumps(
            {"outcomes": [asdict(o) for o in outcomes],
             "ledger": ledger_rows},
            sort_keys=True).encode("utf-8")).hexdigest()
        receipt = dict(error.receipt, partial_ledger_sha256=partial_digest,
                       total_pairs=total_pairs)
        if receipt_path is not None:
            receipt["receipt_path"] = write_failure_receipt(receipt_path, receipt)
        return {
            "result": "BUDGET_EXCEEDED",
            "aggregate": None,
            "outcomes": outcomes,
            "ledger": ledger_rows,
            "budget_receipt": receipt,
            "global_truncated": False,
            "cutoff_marker": None,
        }


def page_impact_metrics(pages, outcomes_by_ref):
    """Page completeness uses ALL originally missing refs as the denominator."""
    page_reports = []
    totals = Counter()
    for page_id in sorted(pages):
        refs = tuple(pages[page_id])
        if not refs:
            continue
        original = len(refs)
        sampled = [ref for ref in refs if ref in outcomes_by_ref]
        unsampled = original - len(sampled)
        confirmed_url = confirmed_temporal = inferred = ambiguous = unresolved = 0
        for ref in sampled:
            outcome = outcomes_by_ref[ref]
            if outcome.classification in CONFIRMED_CLASSES:
                confirmed_url += 1
                if outcome.temporal == "dated-compatible":
                    confirmed_temporal += 1
            elif outcome.classification in INFERRED_CLASSES:
                inferred += 1
            elif outcome.classification in AMBIGUOUS_CLASSES:
                ambiguous += 1
            else:
                unresolved += 1
        page_reports.append({
            "page_id": page_id,
            "original_missing_count": original,
            "sampled_missing_count": len(sampled),
            "sampled_fraction": len(sampled) / original,
            "unsampled_missing_count": unsampled,
            "confirmed_url_availability_count": confirmed_url,
            "confirmed_url_availability_fraction": confirmed_url / original,
            "confirmed_temporally_compatible_count": confirmed_temporal,
            "confirmed_temporally_compatible_fraction": confirmed_temporal / original,
            "inferred_candidate_count": inferred,
            "ambiguous_count": ambiguous,
            "unresolved_sampled_count": unresolved,
            "confirmed_url_complete": original > 0 and confirmed_url == original,
            "temporally_compatible_complete": original > 0 and confirmed_temporal == original,
        })
        totals["original_missing_references"] += original
        totals["sampled_missing_references"] += len(sampled)
        totals["unsampled_missing_references"] += unsampled
        totals["confirmed_url_availability_references"] += confirmed_url
        totals["confirmed_temporally_compatible_references"] += confirmed_temporal
        totals["inferred_candidate_references"] += inferred
        totals["ambiguous_references"] += ambiguous
        totals["unresolved_sampled_references"] += unresolved
        totals["affected_pages"] += 1
        totals["fully_sampled_pages"] += int(len(sampled) == original)
        totals["confirmed_url_complete_pages"] += int(confirmed_url == original)
        totals["temporally_compatible_complete_pages"] += int(confirmed_temporal == original)
    total_original = totals["original_missing_references"]
    aggregate = {
        "affected_pages": totals["affected_pages"],
        "original_missing_references": total_original,
        "sampled_missing_references": totals["sampled_missing_references"],
        "unsampled_missing_references": totals["unsampled_missing_references"],
        "sampled_coverage_fraction": (totals["sampled_missing_references"] / total_original
                                      if total_original else 0.0),
        "fully_sampled_pages": totals["fully_sampled_pages"],
        "confirmed_url_availability_references": totals["confirmed_url_availability_references"],
        "confirmed_url_availability_fraction": (
            totals["confirmed_url_availability_references"] / total_original
            if total_original else 0.0),
        "confirmed_temporally_compatible_references": totals[
            "confirmed_temporally_compatible_references"],
        "confirmed_temporally_compatible_fraction": (
            totals["confirmed_temporally_compatible_references"] / total_original
            if total_original else 0.0),
        "confirmed_url_complete_pages": totals["confirmed_url_complete_pages"],
        "temporally_compatible_complete_pages": totals["temporally_compatible_complete_pages"],
        "inferred_candidate_references": totals["inferred_candidate_references"],
        "ambiguous_references": totals["ambiguous_references"],
        "unresolved_sampled_references": totals["unresolved_sampled_references"],
        "visual_fidelity_claimed": False,
        "sampled_coverage_reported_separately": True,
        "original_missing_denominator_used": True,
    }
    return aggregate, page_reports


def _digest(tag):
    return sha256(tag.encode("utf-8")).hexdigest()


def _capture(url, tag, *, captured_at=None, soft404=False, quarantined=False,
             locator=None, zero=False):
    data = b"" if zero else ("synthetic-payload:" + tag).encode("utf-8")
    return SyntheticCapture(
        url=url,
        payload_sha256=sha256(data).hexdigest(),
        payload_size=len(data),
        source_locator=locator or ("synthetic:archive:" + tag),
        captured_at=captured_at,
        soft404=soft404,
        quarantined=quarantined,
    )


def _missing(family, index):
    host = f"syn-f{family:02d}-{index}.invalid"
    page_id = f"page-f{family:02d}-{index}"
    directory = f"/site/f{family:02d}/case-{index}"
    target_url = f"http://{host}{directory}/item-{index}.gif"
    return host, page_id, directory, target_url


def build_synthetic_cases():
    """Return 18 families × 6 = 108 deterministic synthetic labelled cases."""
    cases = []
    for family in range(1, 22):
        for index in range(6):
            host, page_id, directory, target_url = _missing(family, index)
            captures = []
            aliases = []
            payload_hint = None
            page_date = None
            expected_method = "M1-exact-url"
            identity = "unresolved"
            temporal = "undated-unknown"
            negative = True

            if family == 1:
                captures.append(_capture(target_url, f"f1-{index}"))
                identity, temporal, negative = "confirmed-url-capture", "undated-unknown", False
            elif family == 2:
                page_date = f"2001-05-0{(index % 5) + 1}"
                captures.append(_capture(target_url, f"f2-{index}", captured_at=page_date))
                identity, temporal, negative = "confirmed-url-capture", "dated-compatible", False
            elif family == 3:
                captures.extend([_capture(target_url, f"f3a-{index}"),
                                 _capture(target_url, f"f3b-{index}")])
                identity, temporal = "ambiguous", "undated-unknown"
            elif family == 4:
                captures.extend([
                    _capture(target_url, f"f4-{index}", locator=f"synthetic:archive:f4-{index}:a"),
                    _capture(target_url, f"f4-{index}", locator=f"synthetic:archive:f4-{index}:b"),
                ])
                identity, temporal, negative = "confirmed-url-capture", "undated-unknown", False
            elif family in (5, 6):
                payload_hint = SyntheticPayloadHint(
                    _digest("synthetic-payload:" + f"f{family}-{index}"),
                    f"synthetic:independent:hint:f{family}-{index}", True)
                payload_host = host if family == 5 else f"cdn-f{family}-{index}.invalid"
                capture_url = f"http://{payload_host}/shared/f{family}/{index}/asset.gif"
                captures.append(_capture(capture_url, f"f{family}-{index}"))
                expected_method = "M3-payload"
                identity, temporal = "inferred-payload-substitution", "undated-unknown"
            elif family == 7:
                payload_hint = SyntheticPayloadHint(
                    _digest("synthetic-payload:" + f"f7-{index}"),
                    f"synthetic:independent:hint:f7-{index}", True)
                captures.extend([
                    _capture(f"http://{host}/shared/a/{index}.gif", f"f7-{index}"),
                    _capture(f"http://{host}/shared/b/{index}.gif", f"f7-{index}"),
                ])
                expected_method = "M3-payload"
                identity, temporal = "ambiguous", "undated-unknown"
            elif family == 8:
                captures.append(_capture(f"http://{host}/other/f8/{index}/item-{index}.gif",
                                         f"f8-{index}"))
                expected_method = "M4-contextual"
                identity, temporal = "inferred-contextual-substitution", "undated-unknown"
            elif family == 9:
                captures.extend([
                    _capture(f"http://{host}/other/a/{index}/item-{index}.gif", f"f9a-{index}"),
                    _capture(f"http://{host}/other/b/{index}/item-{index}.gif", f"f9b-{index}"),
                ])
                expected_method = "M4-contextual"
                identity, temporal = "ambiguous", "undated-unknown"
            elif family == 10:
                # Target filename differs only by case from one captured file.
                target_url = f"http://{host}{directory}/Item-{index}.GIF"
                captures.append(_capture(f"http://{host}{directory}/item-{index}.gif",
                                         f"f10-{index}"))
                expected_method = "M4-contextual"
                identity, temporal = "inferred-contextual-substitution", "undated-unknown"
            elif family == 11:
                target_url = f"http://{host}{directory}/Item-{index}.GIF"
                captures.extend([
                    _capture(f"http://{host}{directory}/item-{index}.gif", f"f11a-{index}"),
                    _capture(f"http://{host}{directory}/ITEM-{index}.GIF", f"f11b-{index}"),
                ])
                expected_method = "M4-contextual"
                identity, temporal = "ambiguous", "undated-unknown"
            elif family == 12:
                _, _, _, target_url = _missing(family, index)
                if index % 2 == 0:
                    capture_url = target_url.replace("http://", "https://", 1)
                else:
                    capture_url = target_url.replace("http://", "http://www.", 1)
                captures.append(_capture(capture_url, f"f12-{index}"))
                identity, temporal = "unresolved", "undated-unknown"
            elif family == 13:
                _, _, _, target_url = _missing(family, index)
                variants = [
                    f"http://{host}{directory}/dir\\item-{index}.gif",
                    f"http://{host}{directory}/dir%2Fitem-{index}.gif",
                    f"http://{host}/encoded/item%20{index}.gif",
                    f"http://{host}/encoded/item-{index}.gif?x=2",
                    f"http://{host}/encoded/item%5C{index}.gif",
                    f"http://{host}/encoded/item%2E{index}.gif",
                ]
                if index == 2:
                    target_url = f"http://{host}/encoded/item {index}.gif"
                elif index == 3:
                    target_url = f"http://{host}/encoded/item-{index}.gif?x=1"
                elif index == 5:
                    target_url = f"http://{host}/encoded/item.{index}.gif"
                captures.append(_capture(variants[index], f"f13-{index}"))
                identity, temporal = "unresolved", "undated-unknown"
            elif family == 14:
                targets = [
                    f"mailto:user{index}@syn.invalid",
                    f"javascript:alert({index})",
                    f"ftp://{host}/file-{index}.gif",
                    f"http://[broken-{index}",
                    f"data:image/gif;base64,AAAA{index}",
                    f"tel:+1000000{index}",
                ]
                target_url = targets[index]
                identity, temporal = "unresolved", "undated-unknown"
            elif family == 15:
                if index % 3 == 0:
                    captures.append(_capture(target_url, f"f15-{index}", zero=True))
                elif index % 3 == 1:
                    captures.append(_capture(target_url, f"f15-{index}", soft404=True))
                else:
                    captures.append(_capture(target_url, f"f15-{index}", quarantined=True))
                identity, temporal = "unresolved", "undated-unknown"
            elif family == 16:
                alias_url = f"http://{host}/alias/f16/{index}/landing.html"
                captures.append(_capture(alias_url, f"f16-{index}"))
                aliases.append(SyntheticAlias(
                    target_url, alias_url, "meta-refresh",
                    f"synthetic:alias:f16-{index}", observed_date=None, page_date=None))
                expected_method = "M2-dated-alias"
                identity, temporal = "unresolved", "undated-unknown"
            elif family == 17:
                alias_url = f"http://{host}/alias/f17/{index}/landing.html"
                page_date = f"2001-06-0{(index % 5) + 1}"
                captures.append(_capture(alias_url, f"f17-{index}", captured_at=page_date))
                aliases.append(SyntheticAlias(
                    target_url, alias_url, "dated-directory",
                    f"synthetic:alias:f17-{index}", observed_date=page_date,
                    page_date=page_date, identity_established=True,
                    identity_evidence_locator=f"synthetic:identity:f17-{index}"))
                expected_method = "M2-dated-alias"
                identity, temporal, negative = "confirmed-dated-alias", "dated-compatible", False
            elif family == 18:
                alias_url = f"http://{host}/alias/f18/{index}/landing.html"
                page_date = "2001-07-01"
                captures.append(_capture(alias_url, f"f18-{index}", captured_at="2003-07-01"))
                aliases.append(SyntheticAlias(
                    target_url, alias_url, "dated-link",
                    f"synthetic:alias:f18-{index}", observed_date="2003-07-01",
                    page_date=page_date, identity_established=True,
                    identity_evidence_locator=f"synthetic:identity:f18-{index}"))
                expected_method = "M2-dated-alias"
                identity, temporal = "ambiguous", "dated-conflicting"
            elif family == 19:
                alias_url = f"http://{host}/alias/f19/{index}/landing.html"
                page_date = "2001-08-01"
                captures.append(_capture(alias_url, f"f19-{index}", captured_at=None))
                aliases.append(SyntheticAlias(
                    target_url, alias_url, "dated-link",
                    f"synthetic:alias:f19-{index}", observed_date=page_date,
                    page_date=page_date, identity_established=True,
                    identity_evidence_locator=f"synthetic:identity:f19-{index}"))
                expected_method = "M2-dated-alias"
                identity, temporal = "unresolved", "undated-unknown"
            elif family == 20:
                alias_url = f"http://{host}/alias/f20/{index}/landing.html"
                page_date = "2001-09-01"
                captures.append(_capture(alias_url, f"f20-{index}", captured_at="2003-09-01"))
                aliases.append(SyntheticAlias(
                    target_url, alias_url, "dated-profile",
                    f"synthetic:alias:f20-{index}", observed_date=page_date,
                    page_date=page_date, identity_established=True,
                    identity_evidence_locator=f"synthetic:identity:f20-{index}"))
                expected_method = "M2-dated-alias"
                identity, temporal = "ambiguous", "dated-conflicting"
            elif family == 21:
                alias_url = f"http://{host}/alias/f21/{index}/landing.html"
                page_date = "2001-10-01"
                captures.append(_capture(alias_url, f"f21-{index}", captured_at=page_date))
                aliases.append(SyntheticAlias(
                    target_url, alias_url,
                    ("dated-link", "dated-directory", "dated-profile")[index % 3],
                    f"synthetic:alias:f21-{index}", observed_date=page_date,
                    page_date=page_date, identity_established=False,
                    identity_evidence_locator=None))
                expected_method = "M2-dated-alias"
                identity, temporal = "unresolved", "undated-unknown"

            missing = MissingView(
                case_id=f"S{family:02d}-{index}",
                page_id=page_id,
                original_ref=f"item-{index}.gif",
                target_url=target_url,
                role="src" if index % 2 else "href",
                page_date=page_date,
                payload_hint=payload_hint,
            )
            withheld = (_capture(f"http://{host}/withheld/f{family:02d}/{index}/truth.gif",
                                 f"withheld-f{family}-{index}",
                                 locator=f"synthetic:withheld:{family}-{index}:secret"),
                        ) if family == 1 and index == 0 else ()
            withheld_aliases = (SyntheticAlias(
                target_url, f"http://{host}/withheld-alias/{index}/secret.html",
                "dated-link", f"synthetic:withheld-alias:{index}:secret",
                observed_date="2001-01-01", page_date="2001-01-01",
                identity_established=True,
                identity_evidence_locator=f"synthetic:withheld-identity:{index}:secret",
            ),) if family == 1 and index == 0 else ()
            cases.append(SyntheticCase(
                missing=missing,
                captures=tuple(captures),
                aliases=tuple(aliases),
                truth=Truth(identity, temporal, negative, withheld_captures=withheld,
                            withheld_aliases=withheld_aliases),
                scenario_family=f"family-{family:02d}",
                expected_method=expected_method,
            ))
    return tuple(cases)


FINGERPRINTED_HELPERS = (
    "TemporalPolicy", "SyntheticAlias", "MissingView", "SyntheticPayloadHint",
    "ReconstructionBaselineAdapter", "_capture_temporal", "assess_alias_temporal",
    "_valid_payload_hint", "project_candidate_view", "_merge_proposals", "_classify",
)


def study_fingerprint(*, temporal_policy=TEMPORAL_POLICY, method_order=METHOD_NAMES,
                      max_candidates=DEFAULT_MAX_CANDIDATES,
                      global_limit=DEFAULT_GLOBAL_ROW_LIMIT,
                      schema_version=SCHEMA_VERSION, method_version=METHOD_VERSION,
                      baseline_adapter_version=BASELINE_ADAPTER_VERSION,
                      methods=None, method_sources=None, helper_sources=None):
    methods = methods or _METHOD_FUNCS
    if method_sources is None:
        method_sources = {name: inspect.getsource(func)
                          for name, func in methods.items()}
    if helper_sources is None:
        helper_sources = {name: inspect.getsource(globals()[name])
                          for name in FINGERPRINTED_HELPERS}
    material = {
        "method_version": method_version,
        "schema_version": schema_version,
        "baseline_adapter_version": baseline_adapter_version,
        "temporal_policy": asdict(temporal_policy),
        "temporal_policy_fingerprint": sha256(
            json.dumps(asdict(temporal_policy), sort_keys=True).encode("utf-8")).hexdigest(),
        "method_order": list(method_order),
        "candidate_limits": {
            "per_method_target_rows": max_candidates,
            "global_rows": global_limit,
        },
        "method_sources": dict(sorted(method_sources.items())),
        "helper_sources": dict(sorted(helper_sources.items())),
    }
    encoded = json.dumps(material, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256(encoded).hexdigest()


METHOD_FINGERPRINT = study_fingerprint()
