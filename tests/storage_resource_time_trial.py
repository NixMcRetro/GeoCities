"""Synthetic historical resource decisions; never fetch or execute a URL."""
from dataclasses import dataclass
from datetime import timedelta
from storage_capture_time_trial import CaptureIndex, instant
from storage_url_resolution_trial import lookup_key

REDIRECTS = {301, 302, 303, 307, 308}
MAX_HOPS = 8
MAX_AGE_SECONDS = 366 * 86400


@dataclass(frozen=True)
class Response:
    ordinal: int
    status: int | None
    location: str | None = None  # literal captured Location, not a fetch request


@dataclass(frozen=True)
class Decision:
    state: str
    anchor: str
    selected_at: str | None
    ordinals: tuple
    future: tuple
    uncertain: tuple
    response: tuple | None = None
    age_seconds: int | None = None


def stamp(d):
    return d.isoformat(timespec="seconds").replace("+00:00", "Z")


class ResourceTrial:
    def __init__(self, rows, responses):
        self.index = CaptureIndex(rows)
        self.responses = {}
        if len(responses) != len(rows):
            raise ValueError("Complete response evidence set required")
        for r in responses:
            if (type(r.ordinal) is not int or r.ordinal not in self.index.rows
                    or r.ordinal in self.responses):
                raise ValueError("Invalid response occurrence")
            if r.status is not None and (type(r.status) is not int or not 100 <= r.status <= 599):
                raise ValueError("Invalid captured status")
            if r.location is not None and (type(r.location) is not str
                    or not 1 <= len(r.location) <= 512
                    or any(ord(c) <= 32 or ord(c) >= 127 for c in r.location)):
                raise ValueError("Invalid captured location")
            self.responses[r.ordinal] = r

    def page_anchor(self, ordinal):
        row = self.index.rows[ordinal]
        state, bounds = row.chronology()
        if state != "instant":
            raise ValueError("A precisely dated selected page is required")
        return stamp(bounds[0])

    def select(self, url, at, *, max_age_seconds=0):
        """Default exact-time only. Explicit bounded earlier mode, never future."""
        if type(max_age_seconds) is not int or not 0 <= max_age_seconds <= MAX_AGE_SECONDS:
            raise ValueError("Invalid earlier window")
        anchor = instant(at)
        timeline = self.index.timeline(url)
        future = tuple(i for g in timeline.exact if g.at > anchor for i in g.ordinals)
        uncertain = tuple(sorted((*timeline.unknown, *timeline.disputed,
                                  *(i for _, _, i in timeline.intervals))))
        group = next((g for g in reversed(timeline.exact) if g.at <= anchor), None)
        if group is None:
            state = "future-only" if future and not uncertain else (
                "uncertain" if uncertain else "missing")
            return Decision(state, at, None, (), future, uncertain)
        age = (anchor - group.at) // timedelta(seconds=1)
        if age > max_age_seconds:
            return Decision("earlier-outside-window", at, None, (), future, uncertain,
                            age_seconds=age)
        responses = {(self.responses[i].status, self.responses[i].location) for i in group.ordinals}
        # Payload equality alone does not imply equivalent HTTP observations.
        if group.payload_conflict or len(responses) != 1:
            return Decision("ambiguous", at, stamp(group.at), group.ordinals, future,
                            uncertain, age_seconds=age)
        response = next(iter(responses))
        if response[0] is None:
            state = "unknown-status"
        elif response[0] in REDIRECTS:
            state = "redirect" if response[1] else "missing-location"
        else:
            state = "exact" if age == 0 else "earlier"
        return Decision(state, at, stamp(group.at), group.ordinals, future,
                        uncertain, response, age)

    def trace(self, url, at, *, max_age_seconds=0, max_hops=MAX_HOPS):
        """Trace recorded redirects only, with no external or relative URL resolution.

        A hop may not move forward in time or exceed the original earlier window.
        Every decision is retained; no response body is interpreted.
        """
        if type(max_hops) is not int or not 1 <= max_hops <= MAX_HOPS:
            raise ValueError("Invalid redirect bound")
        original = instant(at)
        current = at
        seen = set()
        decisions = []
        for hop in range(max_hops + 1):
            key = lookup_key(url)
            if key in seen:
                return "loop", tuple(decisions)
            seen.add(key)
            elapsed = (original - instant(current)) // timedelta(seconds=1)
            decision = self.select(url, current, max_age_seconds=max_age_seconds-elapsed)
            decisions.append((url, decision))
            if decision.state != "redirect":
                return decision.state, tuple(decisions)
            location = decision.response[1]
            try:
                lookup_key(location)
            except ValueError:
                return "unsupported-location", tuple(decisions)
            if hop == max_hops:
                return "hop-limit", tuple(decisions)
            url, current = location, decision.selected_at
        raise AssertionError("Unreachable")
