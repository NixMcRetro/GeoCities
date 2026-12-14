"""Bounded synthetic capture chronology, not an importer or replay service."""
from dataclasses import dataclass
from datetime import datetime, timezone
import re

from storage_comparison_trial import CAP, sha
from storage_url_resolution_trial import lookup_key

MAX_ROWS = 192
MAX_EVIDENCE = 8
MEANINGS = {"capture", "http-last-modified", "member-mtime", "packaging", "ingest"}


def instant(raw):
    # A deliberately small canonical UTC seconds dialect; no inferred zone.
    if type(raw) is not str or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", raw):
        raise ValueError("Canonical UTC instant required")
    return datetime.strptime(raw, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


@dataclass(frozen=True)
class Evidence:
    meaning: str
    raw: str
    source: str
    locator: str
    precision: str  # second, year-utc, or opaque

    def bounds(self):
        for s in (self.raw, self.source, self.locator):
            if type(s) is not str or not 1 <= len(s) <= 512:
                raise ValueError("Bounded evidence required")
        if self.meaning not in MEANINGS or not self.source.startswith("synthetic:"):
            raise ValueError("Unsupported synthetic evidence")
        if self.precision == "second":
            return instant(self.raw), None
        if self.precision == "year-utc":
            if not re.fullmatch(r"[0-9]{4}", self.raw) or not 1 <= int(self.raw) < 9999:
                raise ValueError("Invalid UTC year")
            y = int(self.raw)
            return (datetime(y, 1, 1, tzinfo=timezone.utc),
                    datetime(y+1, 1, 1, tzinfo=timezone.utc))
        if self.precision == "opaque":
            return None
        raise ValueError("Unknown precision")


@dataclass(frozen=True)
class Observation:
    ordinal: int
    url: str
    raw_name_hex: str
    member_mtime_ns: int
    payload: bytes
    digest: str
    evidence: tuple

    def chronology(self):
        if type(self.evidence) is not tuple or len(self.evidence) > MAX_EVIDENCE:
            raise ValueError("Bounded evidence set required")
        claims = []
        opaque = False
        for e in self.evidence:
            b = e.bounds()
            if e.meaning == "capture":
                if b is None:
                    opaque = True
                else:
                    claims.append(b)
        # Conservative: distinct precise/interval claims are not reconciled,
        # even if they overlap. Opaque evidence remains visible on the record.
        distinct = set(claims)
        if len(distinct) > 1 or (distinct and opaque):
            return "disputed", None
        if not distinct:
            return "unknown", None
        b = distinct.pop()
        return ("instant" if b[1] is None else "interval"), b


@dataclass(frozen=True)
class Group:
    at: datetime
    ordinals: tuple
    payload_conflict: bool


@dataclass(frozen=True)
class Timeline:
    exact: tuple
    intervals: tuple
    unknown: tuple
    disputed: tuple


@dataclass(frozen=True)
class AsOf:
    requested: datetime
    selected: Group | None
    excluded_intervals: tuple
    excluded_unknown: tuple
    excluded_disputed: tuple


class CaptureIndex:
    def __init__(self, rows):
        if not 1 <= len(rows) <= MAX_ROWS:
            raise ValueError("Bounded synthetic capture set required")
        self.rows = {}
        self.keys = {}
        total = 0
        for row in rows:
            if type(row.ordinal) is not int or row.ordinal < 0 or row.ordinal in self.rows:
                raise ValueError("Invalid occurrence identity")
            if type(row.payload) is not bytes or type(row.member_mtime_ns) is not int:
                raise ValueError("Invalid occurrence metadata")
            total += len(row.payload)
            if total > CAP or sha(row.payload) != row.digest:
                raise ValueError("Payload cap or fixity mismatch")
            if not re.fullmatch(r"(?:[0-9a-f]{2}){1,512}", row.raw_name_hex):
                raise ValueError("Invalid raw name")
            key = lookup_key(row.url)
            row.chronology()
            self.rows[row.ordinal] = row
            self.keys.setdefault(key, []).append(row.ordinal)

    def timeline(self, url):
        groups = {}
        intervals, unknown, disputed = [], [], []
        for i in sorted(self.keys.get(lookup_key(url), [])):
            state, b = self.rows[i].chronology()
            if state == "instant":
                groups.setdefault(b[0], []).append(i)
            elif state == "interval":
                intervals.append((b[0], b[1], i))
            elif state == "unknown":
                unknown.append(i)
            else:
                disputed.append(i)
        exact = tuple(Group(at, tuple(ids),
                            len({self.rows[i].digest for i in ids}) > 1)
                      for at, ids in sorted(groups.items()))
        return Timeline(exact, tuple(sorted(intervals)), tuple(unknown), tuple(disputed))

    def as_of(self, url, at):
        requested = instant(at)
        t = self.timeline(url)
        selected = next((g for g in reversed(t.exact) if g.at <= requested), None)
        # Intervals may contain a closer observation; never silently convert to
        # an instant or pretend the selected group is a proven site-wide state.
        return AsOf(requested, selected, t.intervals, t.unknown, t.disputed)

    def range(self, url, start, end):
        lo, hi = instant(start), instant(end)
        if lo >= hi:
            raise ValueError("Non-empty half-open time range required")
        t = self.timeline(url)
        return Timeline(tuple(g for g in t.exact if lo <= g.at < hi),
                        tuple(b for b in t.intervals if b[0] < hi and lo < b[1]),
                        t.unknown, t.disputed)
