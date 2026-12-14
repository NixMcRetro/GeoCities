"""Bounded synthetic provenance and parent-pinned manifest trial.

No real archive ingestion, authentication, immutable storage or HTTP replay.
"""
from dataclasses import asdict, dataclass
import re
import os

from storage_capture_time_trial import CaptureIndex, MAX_EVIDENCE
from storage_resource_time_trial import ResourceTrial
from storage_comparison_trial import canonical, sha, BACKENDS, compare, verify, put, sync_dir
from storage_capture_index_trial import create, verified_open

MANIFEST_CAP = 4 * 1024 * 1024


def bounded(value, prefix=""):
    if (type(value) is not str or not 1 <= len(value) <= 512
            or not value.startswith(prefix)):
        raise ValueError("Invalid synthetic provenance field")


@dataclass(frozen=True)
class CohortClaim:
    issuer: str
    crawl_id: str | None
    locator: str
    raw: str

    def validate(self):
        bounded(self.issuer, "synthetic:")
        bounded(self.locator)
        bounded(self.raw)
        if self.crawl_id is not None:
            bounded(self.crawl_id)


@dataclass(frozen=True)
class Provenance:
    ordinal: int
    collection: str
    archive: str
    source_sha256: str
    member_ordinal: int
    locator: str
    cohorts: tuple

    def validate(self):
        bounded(self.collection, "synthetic:")
        bounded(self.archive, "synthetic:")
        bounded(self.locator)
        if (type(self.source_sha256) is not str
                or not re.fullmatch("[0-9a-f]{64}", self.source_sha256)
                or type(self.member_ordinal) is not int
                or not 0 <= self.member_ordinal < 2**63
                or type(self.cohorts) is not tuple
                or len(self.cohorts) > MAX_EVIDENCE):
            raise ValueError("Invalid source provenance")
        for claim in self.cohorts:
            if type(claim) is not CohortClaim:
                raise ValueError("Invalid cohort claim")
            claim.validate()

    def cohort(self):
        self.validate()
        claims = {(c.issuer, c.crawl_id) for c in self.cohorts if c.crawl_id is not None}
        opaque = any(c.crawl_id is None for c in self.cohorts)
        if len(claims) > 1 or (claims and opaque):
            return "disputed", None
        if not claims:
            return "unknown", None
        return "claimed", next(iter(claims))


class ManifestTrial:
    def __init__(self, rows, responses, sources):
        self.resource = ResourceTrial(rows, responses)
        self.index = self.resource.index
        if len(sources) != len(rows):
            raise ValueError("Complete source provenance required")
        self.sources = {}
        members = set()
        for p in sources:
            if (type(p) is not Provenance or type(p.ordinal) is not int
                    or p.ordinal not in self.index.rows or p.ordinal in self.sources):
                raise ValueError("Invalid provenance occurrence")
            p.validate()
            # Source identity is independent of capture time and payload equality.
            key = (p.collection, p.archive, p.source_sha256, p.member_ordinal)
            if key in members:
                raise ValueError("Duplicate source member identity")
            members.add(key)
            self.sources[p.ordinal] = p

    def records(self):
        result = []
        for i, row in sorted(self.index.rows.items()):
            source = self.sources[i]
            state, cohort = source.cohort()
            time_state, bounds = row.chronology()
            result.append(dict(ordinal=i, url=row.url, raw_name_hex=row.raw_name_hex,
                member_mtime_ns=row.member_mtime_ns, size=len(row.payload),
                sha256=row.digest, time_evidence=[asdict(e) for e in row.evidence],
                time_state=time_state, time_bounds=[v.isoformat() if v else None for v in bounds] if bounds else None,
                response=asdict(self.resource.responses[i]),
                provenance=dict(asdict(source), cohorts=[asdict(c) for c in source.cohorts]),
                cohort_state=state, cohort_key=list(cohort) if cohort else None))
        return result

    def manifest(self):
        data = canonical({"schema":"synthetic-temporal-provenance-v1", "records":self.records()})
        if len(data) > MANIFEST_CAP:
            raise ValueError("Manifest cap")
        return data

    def verify(self, data, expected_sha256):
        # The expected pin is supplied by the trusted parent, never read from
        # the staged data. Compare exact canonical bytes, not only payload hashes.
        if (type(data) is not bytes or len(data) > MANIFEST_CAP
                or type(expected_sha256) is not str
                or sha(data) != expected_sha256 or data != self.manifest()):
            raise ValueError("Canonical manifest identity mismatch")
        return True

    def cohort_candidates(self, anchor_ordinal, url):
        """Return only explicitly same-cohort exact-time occurrences; no winner."""
        state, key = self.sources[anchor_ordinal].cohort()
        at = self.resource.page_anchor(anchor_ordinal)
        if state != "claimed":
            return ()
        group = self.index.as_of(url, at).selected
        if group is None or group.at != self.index.rows[anchor_ordinal].chronology()[1][0]:
            return ()
        return tuple(i for i in group.ordinals
                     if self.sources[i].cohort() == ("claimed", key))

    def payload_rows(self):
        # Full provenance duplicated in backend metadata intentionally for
        # this trial; measure its cost before considering a normalised schema.
        return [(dict(ordinal=m["ordinal"], size=m["size"], sha256=m["sha256"],
                      temporal=m), self.index.rows[m["ordinal"]].payload)
                for m in self.records()]


def stage(root, backend, trial, expected_sha256, *, stop=None):
    """Parent-known synthetic rows only, fresh namespace, no commit marker."""
    if stop not in (None, 'partial', 'payload'):
        raise ValueError('Unknown synthetic interruption')
    data = trial.manifest()
    trial.verify(data, expected_sha256)
    if backend not in BACKENDS or root.exists():
        raise ValueError("Fresh synthetic stage required")
    root.mkdir()
    compare(root/"payload", backend, trial.payload_rows(), interrupt_partial=stop=="partial")
    if stop=="payload":
        os._exit(71)
    create(root/"temporal", list(trial.index.rows.values()))
    put(root/"manifest.json", data)
    sync_dir(root)
    sync_dir(root.parent)
    verify_stage(root, backend, trial, expected_sha256)


def verify_stage(root, backend, trial, expected_sha256):
    if {p.name for p in root.iterdir()} != {"payload","temporal","manifest.json"}:
        raise ValueError("Unexpected stage artifacts")
    p = root/"manifest.json"
    if p.stat().st_size > MANIFEST_CAP:
        raise ValueError("Manifest cap")
    trial.verify(p.read_bytes(), expected_sha256)
    verify(root/"payload", backend, trial.payload_rows())
    with verified_open(root/"temporal", list(trial.index.rows.values())) as reader:
        for row in trial.index.rows.values():
            if reader.timeline(row.url) != trial.index.timeline(row.url):
                raise ValueError("Temporal query mismatch")
    return True
