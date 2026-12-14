"""Read-only query parity experiment for completed v1 SQLite catalogues.

No replay serving, schema writes, payload reads or candidate selection.
Candidate order matches the existing in-memory resolver, including folded
groups ordered by first exact-path occurrence, not global occurrence ID.
"""
import json
from pathlib import Path
import sqlite3
import re
from urllib.parse import urlsplit

from .international_pilot import ArchiveDirectory, reference_candidates
from .catalogue import pin, natural

MAX_CANDIDATES = 10000
MAX_PAGE = 100
MAX_SCOPE_SCAN = 1000
SCOPES = frozenset(("Same historical host", "Other indexed host",
                    "Host outside current reconstruction",
                    "Non-HTTP or unclassified target"))


class CandidateLimit(RuntimeError):
    """An oversized candidate set must not silently become a missing URL."""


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


class CatalogueQueries:
    def __init__(self, directory):
        directory = Path(directory).resolve()
        marker = json.loads((directory / "complete.json").read_text())
        if (marker.get("result") != "PASS" or
                marker.get("row_roundtrip_verified") is not True or
                marker.get("sqlite_integrity_verified") is not True or
                (directory / "catalogue.sqlite3").stat().st_size != marker.get("database_bytes")):
            raise ValueError("Invalid catalogue completion marker")
        self.db = sqlite3.connect(
            (directory / "catalogue.sqlite3").as_uri() + "?mode=ro", uri=True)
        try:
            self.db.execute("PRAGMA query_only=ON")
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
        row = self.db.execute(
            "SELECT raw FROM occurrences WHERE archive=? AND ordinal=? "
            "AND host IS NOT NULL", (match[1], ordinal)).fetchone()
        if row is None:
            return None
        value = json.loads(row[0])
        return value if ArchiveDirectory.replay_link(value) == request else None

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
