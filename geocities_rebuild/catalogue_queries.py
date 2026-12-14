"""Read-only query parity experiment for completed v1 SQLite catalogues.

No replay serving, schema writes, payload reads or candidate selection.
Candidate order matches the existing in-memory resolver, including folded
groups ordered by first exact-path occurrence, not global occurrence ID.
"""
import json
from pathlib import Path
import sqlite3

from .international_pilot import reference_candidates

MAX_CANDIDATES = 10000
MAX_PAGE = 100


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
