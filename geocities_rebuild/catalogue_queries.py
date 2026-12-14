"""Read-only query parity experiment for completed v1 SQLite catalogues.

No replay serving, schema writes, payload reads or candidate selection.
Candidate order matches the existing in-memory resolver, including folded
groups ordered by first exact-path occurrence, not global occurrence ID.
"""
import codecs
import json
import re
from urllib.parse import urlsplit

from .international_pilot import (ArchiveDirectory, MAX_TEXT, historical_key, kind,
                                  reference_candidates)
from .catalogue import (pin, natural, open_catalogue, occurrence_identity,
                        parse_occurrence_identity)

MAX_CANDIDATES = 10000
MAX_PAGE = 100
MAX_SCOPE_SCAN = 1000
MAX_REWRITE_LOOKUPS = 10000
MAX_REWRITE_BYTES = 4 * MAX_TEXT
SCOPES = frozenset(("Same historical host", "Other indexed host",
                    "Host outside current reconstruction",
                    "Non-HTTP or unclassified target"))


class CandidateLimit(RuntimeError):
    """An oversized candidate set must not silently become a missing URL."""


# Per-call limits, not physical memory or SQLite page-cache quotas.
MAX_IMPACT_KEYS = 10000
MAX_IMPACT_BYTES = 16 * 1024 * 1024
MAX_REFERENCE_BYTES = 65536


class ProbeIndex:
    """Record every lookup while deliberately returning no candidates."""
    def __init__(self):
        self.keys = set()

    def get(self, key, default=None):
        self.keys.add(key)
        return default


def reference_probes(url, encoding):
    """Conservative exact/folded probe sets from the canonical resolver.

    Unknown encodings and unsupported/malformed inputs are unclassified,
    not evidence of no impact. The empty indexes prevent early tier exits.
    """
    if not isinstance(url, str) or not isinstance(encoding, str):
        return None
    if not encoding or len(encoding) > 128 or len(url) > MAX_REFERENCE_BYTES:
        return None
    try:
        if len(url.encode("utf-8")) > MAX_REFERENCE_BYTES:
            return None
        codecs.lookup(encoding)
        # Reject codecs that cannot encode text (e.g. base64_codec).
        "".encode(encoding)
    except (LookupError, UnicodeError, TypeError, ValueError):
        return None
    exact, folded = ProbeIndex(), ProbeIndex()
    _, reason = reference_candidates(url, encoding, exact, folded)
    if reason != "not-captured":
        return None
    return exact.keys, folded.keys


class AddedReferenceKeys:
    """Bounded caller-supplied exact keys for an additions-only impact trial.

    Duplicate keys still count against the input budget. No payloads,
    source archive reads, or claims that supplied keys are exhaustive.
    """
    def __init__(self, keys):
        exact, folded = set(), set()
        total = 0
        for count, key in enumerate(keys, 1):
            if count > MAX_IMPACT_KEYS:
                raise CandidateLimit("Added-key count budget exceeded")
            if not isinstance(key, tuple) or len(key) != 2:
                raise ValueError("Expected (host, raw path) key")
            host, path = key
            if (not isinstance(host, str) or not host or not host.isascii()
                    or host != host.lower() or not isinstance(path, bytes)
                    or not path.startswith(b"/")):
                raise ValueError("Expected lowercase ASCII host and raw absolute path")
            total += len(host) + len(path)
            if total > MAX_IMPACT_BYTES:
                raise CandidateLimit("Added-key byte budget exceeded")
            exact.add(key)
            if b"?" not in path:
                folded.add((host, path.lower()))
        self.exact, self.folded = frozenset(exact), frozenset(folded)

    def classify(self, url, encoding):
        probes = reference_probes(url, encoding)
        if probes is None:
            return "unclassified"
        exact, folded = probes
        if self.exact.intersection(exact) or self.folded.intersection(folded):
            return "potential-impact"
        return "no-probe-match"


class CandidateIndex:
    def __init__(self, catalogue, folded=False):
        self.catalogue = catalogue
        self.folded = folded

    def get(self, key, default=None):
        host, path = key
        column = "folded" if self.folded else "path"
        # Preserve the historical dict's path-group insertion order. The
        # ordinary exact index is already ordered by occurrence ID.
        order = ("MIN(id) OVER (PARTITION BY path), id"
                 if self.folded else "id")
        rows = self.catalogue.db.execute(
            f"SELECT raw FROM occurrences WHERE host=? AND {column}=? "
            f"ORDER BY {order} LIMIT ?", (host, path, MAX_CANDIDATES + 1)
        ).fetchall()
        if len(rows) > MAX_CANDIDATES:
            raise CandidateLimit("Candidate budget exceeded; no selection made")
        return [json.loads(r[0]) for r in rows] if rows else default


def bounded_page(after, limit):
    if type(after) is not int or not -1 <= after < 2**63:
        raise ValueError("Invalid continuation ID")
    if type(limit) is not int or not 1 <= limit <= MAX_PAGE:
        raise ValueError("Invalid page size")



class PresentationIndex:
    """Request-local lookup for the existing derived-presentation rewriter."""

    def __init__(self, catalogue):
        self.catalogue = catalogue
        self.lookups = 0
        self.cache = {}

    def get(self, path, default=None):
        if path not in self.cache:
            self.lookups += 1
            if self.lookups > MAX_REWRITE_LOOKUPS:
                raise CandidateLimit("Presentation lookup budget exceeded")
            self.cache[path] = self.catalogue.presentation_row(path)
        row = self.cache[path]
        return row if row is not None else default


class PresentationReplay:
    """Use the existing rewriter verbatim, with no filesystem mapping."""

    replay_link = staticmethod(ArchiveDirectory.replay_link)
    missing_link = staticmethod(ArchiveDirectory.missing_link)
    rewrite_presentation = ArchiveDirectory.rewrite_presentation

    def __init__(self, catalogue):
        self.by_presentation = PresentationIndex(catalogue)


class CatalogueQueries:
    def __init__(self, directory, **verification):
        self.db = open_catalogue(directory, **verification)
        try:
            self.index = CandidateIndex(self)
            self.folded = CandidateIndex(self, True)
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    def candidates(self, url, encoding):
        return reference_candidates(url, encoding, self.index, self.folded)

    def occurrence(self, oid):
        bounded_page(oid, 1)
        row = self.db.execute(
            "SELECT raw FROM occurrences WHERE id=? AND host IS NOT NULL", (oid,)
        ).fetchone()
        return json.loads(row[0]) if row else None


    def source_member(self, identity):
        """Return any preserved source member, even without an indexed URL."""
        archive, ordinal = parse_occurrence_identity(identity)
        row = self.db.execute(
            "SELECT raw FROM occurrences WHERE archive=? AND ordinal=?",
            (archive, ordinal)).fetchone()
        if row is None:
            return None
        value = json.loads(row[0])
        if occurrence_identity(value["archive_sha256"],
                               value["member_ordinal"]) != identity:
            raise ValueError("Inconsistent source-member identity")
        return value

    def stable_version_page(self, identity, *, after=None, limit=50):
        """Exact URL versions with source-member cursors independent of local IDs.

        Cursors retain identity across append/reorder, but are not a snapshot
        guarantee: new versions ordered before a cursor require a fresh scan.
        """
        bounded_page(-1, limit)
        source = self.source_member(identity)
        if source is None or source.get("host") is None:
            raise ValueError("Unknown indexed source member")
        key = source["host"], bytes.fromhex(source["path_hex"])
        where, args = "host=? AND path=?", list(key)
        if after is not None:
            anchor = self.source_member(after)
            if (anchor is None or anchor.get("host") != key[0] or
                    bytes.fromhex(anchor["path_hex"]) != key[1]):
                raise ValueError("Continuation belongs to a different exact key")
            where += " AND (archive,ordinal)>(?,?)"
            args.extend(parse_occurrence_identity(after))
        rows = [json.loads(r[0]) for r in self.db.execute(
            "SELECT raw FROM occurrences WHERE " + where +
            " ORDER BY archive,ordinal LIMIT ?", (*args, limit))]
        return rows

    def occurrence_page(self, *, archive=None, host=None, prefix=None,
                        after=-1, limit=50):
        """Exact host and raw directory prefix; no case folding or site inference."""
        bounded_page(after, limit)
        clauses, args = ["host IS NOT NULL", "id>?"], [after]
        if archive is not None:
            clauses.append("archive=?")
            args.append(pin(archive))
        if host is not None:
            if (not isinstance(host, str) or not host or
                    not host.isascii() or host != host.lower()):
                raise ValueError("Expected exact lowercase ASCII host")
            clauses.append("host=?")
            args.append(host)
        if prefix is not None:
            if (host is None or not isinstance(prefix, bytes) or
                    not prefix.startswith(b"/") or not prefix.endswith(b"/") or
                    b"?" in prefix or b"\x00" in prefix):
                raise ValueError("Expected raw directory prefix and exact host")
            # A trailing slash has an exact lexicographic successor in BLOB order.
            clauses.extend(("path>=?", "path<?"))
            args.extend((prefix, prefix[:-1] + b"0"))
        return [json.loads(r[0]) for r in self.db.execute(
            "SELECT raw FROM occurrences WHERE " + " AND ".join(clauses) +
            " ORDER BY id LIMIT ?", (*args, limit))]

    def version_page(self, oid, *, after=None, limit=50):
        """Exact versions in archive digest/member ordinal order, not chronology.

        Continuation is the previous row's occurrence ID, validated against
        the same exact key; it need not be numerically increasing.
        """
        natural(oid)
        bounded_page(-1 if after is None else after, limit)
        source = self.db.execute(
            "SELECT host,path FROM occurrences WHERE id=? AND host IS NOT NULL",
            (oid,)).fetchone()
        if source is None:
            raise ValueError("Unknown indexed occurrence")
        where, args = "host=? AND path=?", list(source)
        if after is not None:
            natural(after)
            anchor = self.db.execute(
                "SELECT host,path,archive,ordinal FROM occurrences WHERE id=?",
                (after,)).fetchone()
            if anchor is None or anchor[:2] != source:
                raise ValueError("Continuation belongs to a different exact key")
            where += " AND (archive,ordinal)>(?,?)"
            args.extend(anchor[2:])
        return [json.loads(r[0]) for r in self.db.execute(
            "SELECT raw FROM occurrences WHERE " + where +
            " ORDER BY archive,ordinal LIMIT ?", (*args, limit))]

    def replay_row(self, request):
        """Resolve only a canonical occurrence replay path, without payload access."""
        if not isinstance(request, str):
            raise ValueError("Expected replay path")
        try:
            u = urlsplit(request)
        except (ValueError, UnicodeError):
            return None
        if u.scheme or u.netloc or u.query or u.fragment or u.path != request:
            return None
        match = re.fullmatch(r"/replay/([0-9a-f]{64})/(0|[1-9][0-9]{0,18})/(.+)",
                             u.path)
        if not match:
            return None
        ordinal = int(match[2])
        if ordinal >= 2**63:
            return None
        value = self.source_member(occurrence_identity(match[1], ordinal))
        if value is None or value.get("host") is None:
            return None
        return value if ArchiveDirectory.replay_link(value) == request else None


    @staticmethod
    def _presentation_identity(row):
        if row is None:
            return None
        path = bytes.fromhex(row["path_hex"])
        host = row["host"]
        if (historical_key(host.encode("ascii") + path) != (host, path) or
                row["presentation"] != f'r/{natural(row["id"])}/{kind(path)}'):
            raise ValueError("Invalid catalogue presentation identity")
        pin(row["archive_sha256"])
        natural(row["member_ordinal"])
        return "/" + row["presentation"]

    def presentation_row(self, path):
        """Accept only the exact derived presentation name for an indexed ID."""
        if not isinstance(path, str):
            raise ValueError("Expected presentation path")
        match = re.fullmatch(r"/r/(0|[1-9][0-9]{0,18})/[^/]+", path)
        if not match:
            return None
        oid = int(match[1])
        if oid >= 2**63:
            return None
        row = self.occurrence(oid)
        return row if self._presentation_identity(row) == path else None

    def rewrite_presentation(self, oid, text):
        """Rewrite caller-supplied derived HTML/CSS only; no reads or serving.

        The shared legacy rewriter preserves the prior occurrence choices
        and local missing-reference routes. The request-local lookup cache
        is bounded by distinct candidate paths. This is not a new resolver,
        sanitizer, or streaming output limit.
        """
        natural(oid)
        if not isinstance(text, str):
            raise ValueError("Expected derived presentation text")
        if len(text) > MAX_REWRITE_BYTES or len(text.encode("utf-8")) > MAX_REWRITE_BYTES:
            raise ValueError("Derived presentation exceeds input budget")
        row = self.occurrence(oid)
        if (self._presentation_identity(row) is None or
                not row["presentation"].endswith(("/page.html", "/style.css"))):
            raise ValueError("Unknown or non-text presentation")
        return PresentationReplay(self).rewrite_presentation(row, text)

    def missing_impact_page(self, added, *, after=0, limit=50):
        """Classify one bounded missing-reference page, not the full graph.

        Return every scanned row, including unclassified rows. A cursor is
        local to this sealed snapshot and the same supplied added-key set.
        No candidate selection, mutation, or actual resolution claim.
        """
        bounded_page(after, limit)
        if after < 0 or not isinstance(added, AddedReferenceKeys):
            raise ValueError("Invalid impact cursor or added-key set")
        rows = []
        for mid, raw, source_raw in self.db.execute(
                "SELECT m.id,m.raw,o.raw FROM missing m "
                "JOIN occurrences o ON o.id=m.source "
                "WHERE m.id>? ORDER BY m.id LIMIT ?", (after, limit)):
            item, source = json.loads(raw), json.loads(source_raw)
            rows.append(dict(id=mid, source_identity=occurrence_identity(
                source["archive_sha256"], source["member_ordinal"]),
                target=item["target"], role=item["role"], reason=item["reason"],
                classification=added.classify(item["target"], source.get("charset"))))
        return dict(rows=rows, scanned=len(rows),
                    next_after=rows[-1]["id"] if len(rows) == limit else None,
                    coverage="missing-only", complete_dependency_graph=False)


    def missing_scope_page(self, scope, *, after=0, limit=50,
                           scan_limit=MAX_SCOPE_SCAN):
        """Bounded v1 scan; continue at scanned ID even for an empty result page.

        Unlike an indexed scope column, this may require several calls to
        fill a sparse result page. None means exhaustion; an exact boundary
        can produce one final empty call. No archive payloads are opened.
        """
        bounded_page(after, limit)
        if after < 0 or not isinstance(scope, str) or scope not in SCOPES:
            raise ValueError("Invalid missing-reference scope or cursor")
        if type(scan_limit) is not int or not 1 <= scan_limit <= MAX_SCOPE_SCAN:
            raise ValueError("Invalid scope scan budget")
        rows, scanned, cursor = [], 0, after
        # Cache only within this bounded batch.
        indexed = {}
        for mid, raw, source_host in self.db.execute(
                "SELECT m.id,m.raw,o.host FROM missing m "
                "JOIN occurrences o ON o.id=m.source "
                "WHERE m.id>? ORDER BY m.id LIMIT ?", (after, scan_limit)):
            scanned += 1
            cursor = mid
            item = json.loads(raw)
            label = "Non-HTTP or unclassified target"
            try:
                u = urlsplit(item["target"])
                if u.scheme.lower() in ("http", "https") and u.hostname:
                    host = u.hostname.lower()
                    if host == source_host:
                        label = "Same historical host"
                    else:
                        if host not in indexed:
                            indexed[host] = host.isascii() and self.db.execute(
                                "SELECT 1 FROM occurrences WHERE host=? LIMIT 1",
                                (host,)).fetchone() is not None
                        label = ("Other indexed host" if indexed[host] else
                                 "Host outside current reconstruction")
            except (ValueError, UnicodeError):
                pass
            if label == scope:
                rows.append(item)
                if len(rows) == limit:
                    break
        return dict(rows=rows, scanned=scanned,
                    next_after=cursor if scanned == scan_limit or
                    len(rows) == limit else None)

    def missing_page(self, field=None, value=None, *, after=0, limit=50):
        bounded_page(after, limit)
        if field is None:
            if value is not None:
                raise ValueError("Filter value requires a field")
            where, args = "id>?", (after,)
        elif field in ("reason", "role", "archive"):
            if not isinstance(value, str):
                raise ValueError("Expected filter value")
            where, args = field + "=? AND id>?", (value, after)
        else:
            raise ValueError("Unsupported filter")
        return [json.loads(r[0]) for r in self.db.execute(
            "SELECT raw FROM missing WHERE " + where + " ORDER BY id LIMIT ?",
            (*args, limit))]

    def year_page(self, year, *, after=-1, limit=50):
        bounded_page(after, limit)
        if year is not None and (type(year) is not int or not 1 <= year <= 9999):
            raise ValueError("Invalid member year")
        return [json.loads(r[0]) for r in self.db.execute(
            "SELECT raw FROM occurrences WHERE host IS NOT NULL "
            "AND year IS ? AND id>? ORDER BY id LIMIT ?", (year, after, limit))]

    def year_counts(self):
        return dict(self.db.execute(
            "SELECT year,COUNT(*) FROM occurrences WHERE host IS NOT NULL GROUP BY year"))

    def case_counts(self):
        rows = self.db.execute("""
            SELECT COUNT(*), COALESCE(SUM(n),0),
                   COALESCE(SUM(CASE WHEN digests=1 THEN 1 ELSE 0 END),0)
            FROM (SELECT COUNT(*) AS n,COUNT(DISTINCT digest) AS digests
                  FROM occurrences WHERE folded IS NOT NULL
                  GROUP BY host,folded HAVING COUNT(DISTINCT path)>1)
            """).fetchone()
        groups, occurrences, equivalent = rows
        return dict(equivalent=equivalent, conflicting=groups-equivalent,
                    occurrences=occurrences)
