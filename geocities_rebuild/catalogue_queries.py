"""Query parity and isolated dependency-store experiments for v1 catalogues.

No replay serving, existing catalogue writes, or payload reads.
Candidate order matches the existing in-memory resolver, including folded
groups ordered by first exact-path occurrence, not global occurrence ID.
"""
import codecs
from collections import Counter, defaultdict
from contextlib import closing, contextmanager, ExitStack
from contextvars import ContextVar
from types import MappingProxyType
from hashlib import sha256
from html import escape
from itertools import groupby
import posixpath
from pathlib import Path
import sqlite3
import json
import re
from urllib.parse import urlsplit, urljoin

from .international_pilot import (ArchiveDirectory, MAX_TEXT, historical_key, kind,
                                  reference_candidates, choose_reference, decode_text,
                                  BaseFinder, Presentation, rewrite_css, page)
from .catalogue import (pin, natural, open_catalogue, occurrence_identity,
                        parse_occurrence_identity, file_digest, packed, unique_pairs)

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

# Named synthetic capacity profiles only. No environment override, arbitrary
# caller-supplied ceilings, global mutation or native-ingestion authorisation.
_CAPACITY_PROFILES = MappingProxyType({
    "synthetic-default": MappingProxyType({}),
    "synthetic-expanded": MappingProxyType({
        "MAX_DEPENDENCY_SOURCES": 12000,
        "MAX_DEPENDENCY_REFERENCES": 150000,
        "MAX_PRESENTATION_FILES": 12002,
        "MAX_PUBLICATION_FILES": 40000,
    }),
    "synthetic-dense": MappingProxyType({
        "MAX_DEPENDENCY_SOURCES": 14000,
        "MAX_DEPENDENCY_REFERENCES": 225000,
        "MAX_PRESENTATION_FILES": 14002,
        "MAX_PUBLICATION_FILES": 50000,
    }),
})
_ACTIVE_CAPACITY = ContextVar("catalogue_capacity_profile", default="synthetic-default")


def _capacity_limit(name, default):
    return _CAPACITY_PROFILES[_ACTIVE_CAPACITY.get()].get(name, default)


@contextmanager
def synthetic_capacity_profile(name):
    """Explicit scope for a complete disposable synthetic workflow.

    Use the same profile for building, verifying and publishing. It is not
    permission to ingest native data, nor a whole-process memory/disk quota.
    """
    if not isinstance(name, str) or name not in _CAPACITY_PROFILES:
        raise ValueError("Unknown synthetic capacity profile")
    token = _ACTIVE_CAPACITY.set(name)
    try:
        yield
    finally:
        _ACTIVE_CAPACITY.reset(token)


def synthetic_capacity_limits():
    """Effective profile name and the four count limits varied by this trial."""
    return dict(profile=_ACTIVE_CAPACITY.get(),
                dependency_sources=_capacity_limit("MAX_DEPENDENCY_SOURCES", MAX_DEPENDENCY_SOURCES),
                dependency_references=_capacity_limit("MAX_DEPENDENCY_REFERENCES", MAX_DEPENDENCY_REFERENCES),
                presentation_files=_capacity_limit("MAX_PRESENTATION_FILES", MAX_PRESENTATION_FILES),
                publication_entries=_capacity_limit("MAX_PUBLICATION_FILES", MAX_PUBLICATION_FILES))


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
        # The folded window order can otherwise make SQLite choose
        # exact_url(host=?) and scan every occurrence on the host.
        # Both sealed catalogue and append candidate share this index.
        source = "occurrences INDEXED BY folded_url" if self.folded else "occurrences"
        rows = self.catalogue.db.execute(
            f"SELECT raw FROM {source} WHERE host=? AND {column}=? "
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


# Separate disposable dependency schema, never a migration of the catalogue.
DEPENDENCY_APPLICATION = 0x47434431  # GCD1
DEPENDENCY_VERSION = 1
MAX_DEPENDENCY_SOURCES = 10000
MAX_DEPENDENCY_REFERENCES = 100000
MAX_DEPENDENCY_EVENT = 256 * 1024
MAX_DEPENDENCY_INPUT = 128 * 1024**2
MAX_DEPENDENCY_DATABASE = 256 * 1024**2
DEPENDENCY_SCHEMA = """
CREATE TABLE sources(
 identity TEXT PRIMARY KEY, payload TEXT NOT NULL, kind TEXT NOT NULL,
 coverage TEXT, charset TEXT, references_count INTEGER);
CREATE TABLE refs(
 id INTEGER PRIMARY KEY, source TEXT NOT NULL REFERENCES sources(identity),
 ordinal INTEGER NOT NULL, status TEXT NOT NULL, raw TEXT NOT NULL,
 UNIQUE(source,ordinal));
CREATE INDEX reference_status ON refs(status,id);
CREATE TABLE probes(
 mode INTEGER NOT NULL, host TEXT NOT NULL, path BLOB NOT NULL,
 ref_id INTEGER NOT NULL REFERENCES refs(id),
 PRIMARY KEY(mode,host,path,ref_id)) WITHOUT ROWID;
"""


# Physical layout version is independent of the canonical event protocol.
# The existing v1 receipt and schema remain byte-for-byte compatible.
DEPENDENCY_STORAGE_SCHEMAS = {
    1: DEPENDENCY_SCHEMA,
    2: DEPENDENCY_SCHEMA.replace(
        "identity TEXT PRIMARY KEY, payload TEXT NOT NULL",
        "id INTEGER PRIMARY KEY, identity TEXT NOT NULL UNIQUE, payload TEXT NOT NULL"
    ).replace(
        "source TEXT NOT NULL REFERENCES sources(identity)",
        "source INTEGER NOT NULL REFERENCES sources(id)"
    ),
}

# Experimental v3: online promotion on the third posting; no second DB.
ADAPTIVE_PROBE_THRESHOLD = 3
_ADAPTIVE_PROBE_SCHEMA = """
CREATE TABLE direct_probes(
 mode INTEGER NOT NULL, host TEXT NOT NULL, path BLOB NOT NULL,
 ref_id INTEGER NOT NULL REFERENCES refs(id),
 PRIMARY KEY(mode,host,path,ref_id)) WITHOUT ROWID;
CREATE TABLE probe_keys(
 id INTEGER PRIMARY KEY, mode INTEGER NOT NULL, host TEXT NOT NULL,
 path BLOB NOT NULL, UNIQUE(mode,host,path));
CREATE TABLE shared_probes(
 key_id INTEGER NOT NULL REFERENCES probe_keys(id),
 ref_id INTEGER NOT NULL REFERENCES refs(id),
 PRIMARY KEY(key_id,ref_id)) WITHOUT ROWID;
CREATE VIEW probes AS
 SELECT mode,host,path,ref_id FROM direct_probes
 UNION ALL
 SELECT k.mode,k.host,k.path,p.ref_id FROM probe_keys k
 JOIN shared_probes p ON p.key_id=k.id;
"""
DEPENDENCY_STORAGE_SCHEMAS[3] = DEPENDENCY_STORAGE_SCHEMAS[2].split(
    "CREATE TABLE probes(", 1)[0] + _ADAPTIVE_PROBE_SCHEMA


def _insert_adaptive_probe(db, mode, host, path, ref_id):
    key = (mode,host,path)
    shared = db.execute("SELECT id FROM probe_keys WHERE mode=? AND host=? AND path=?",key).fetchone()
    if shared is not None:
        db.execute("INSERT INTO shared_probes VALUES(?,?)",(shared[0],ref_id))
        return
    # Buffer at most three IDs, including the corruption check.
    existing = db.execute("SELECT ref_id FROM direct_probes WHERE mode=? AND host=? AND path=? "
                          "ORDER BY ref_id LIMIT ?",(*key,ADAPTIVE_PROBE_THRESHOLD)).fetchall()
    if len(existing) >= ADAPTIVE_PROBE_THRESHOLD:
        raise ValueError("Adaptive direct probe threshold exceeded")
    if len(existing) < ADAPTIVE_PROBE_THRESHOLD - 1:
        db.execute("INSERT INTO direct_probes VALUES(?,?,?,?)",(*key,ref_id))
        return
    key_id = db.execute("INSERT INTO probe_keys(mode,host,path) VALUES(?,?,?)",key).lastrowid
    db.executemany("INSERT INTO shared_probes VALUES(?,?)",
                   ((key_id,r[0]) for r in existing))
    db.execute("INSERT INTO shared_probes VALUES(?,?)",(key_id,ref_id))
    db.execute("DELETE FROM direct_probes WHERE mode=? AND host=? AND path=?",key)


def _verify_adaptive_partition(db):
    if (db.execute("SELECT 1 FROM direct_probes GROUP BY mode,host,path "
                   "HAVING COUNT(*)>=? LIMIT 1",(ADAPTIVE_PROBE_THRESHOLD,)).fetchone() is not None
            or db.execute("SELECT 1 FROM probe_keys k WHERE "
                          "(SELECT COUNT(*) FROM (SELECT 1 FROM shared_probes p "
                          "WHERE p.key_id=k.id LIMIT ?))<? LIMIT 1",
                          (ADAPTIVE_PROBE_THRESHOLD,ADAPTIVE_PROBE_THRESHOLD)).fetchone() is not None
            or db.execute("SELECT 1 FROM direct_probes d JOIN probe_keys k "
                          "ON (d.mode,d.host,d.path)=(k.mode,k.host,k.path) LIMIT 1").fetchone() is not None):
        raise ValueError("Adaptive probe partition mismatch")


def _dependency_storage_schema(version):
    if type(version) is not int or version not in DEPENDENCY_STORAGE_SCHEMAS:
        raise ValueError("Unsupported dependency storage version")
    return DEPENDENCY_STORAGE_SCHEMAS[version]


DATABASE_PAGE_BYTES = 4096


def _configure_database_budget(db, byte_limit):
    """Enforce the configured whole-page main database ceiling at creation.

    SQLite may clamp max_page_count. Verify the accepted limit explicitly;
    this is not a bound on journals, temporary sort files or total scratch.
    """
    if type(byte_limit) is not int or byte_limit < DATABASE_PAGE_BYTES:
        raise CandidateLimit("SQLite database byte budget below one page")
    pages = byte_limit // DATABASE_PAGE_BYTES
    db.execute(f"PRAGMA page_size={DATABASE_PAGE_BYTES}")
    if db.execute("PRAGMA page_size").fetchone() != (DATABASE_PAGE_BYTES,):
        raise ValueError("SQLite database page size mismatch")
    if db.execute(f"PRAGMA max_page_count={pages}").fetchone() != (pages,):
        raise CandidateLimit("SQLite database page budget not accepted")


def _check_database_budget(db, byte_limit, file_bytes):
    """Check actual main-file geometry, not the connection-local max limit."""
    page_size = db.execute("PRAGMA page_size").fetchone()[0]
    pages = db.execute("PRAGMA page_count").fetchone()[0]
    if (page_size != DATABASE_PAGE_BYTES or pages <= 0
            or not 0 < file_bytes <= byte_limit
            or pages * page_size != file_bytes):
        raise ValueError("SQLite database page or byte budget mismatch")


def _dependency_sidecars(database):
    for suffix in ("-journal", "-wal", "-shm"):
        path = database.with_name(database.name + suffix)
        if path.exists() or path.is_symlink():
            raise ValueError("Unexpected dependency database sidecar")


def _dependency_member(catalogue, identity):
    archive, ordinal = parse_occurrence_identity(identity)
    row = catalogue.execute("SELECT digest,presentation FROM occurrences "
                            "WHERE archive=? AND ordinal=?", (archive, ordinal)).fetchone()
    if row is None:
        raise ValueError("Unknown dependency member")
    return row


def build_dependency_store(events, catalogue_directory, output, *,
                           expected_manifest_sha256, expected_catalogue_sha256,
                           storage_version=1):
    """Validate an observation stream into a new sealed, synthetic-only store.

    Independently pinned catalogue supplies source membership and outcome
    totals; it cannot prove that each individual reference was captured.
    The event producer is trusted. No archive or payload access occurs.
    """
    storage_schema = _dependency_storage_schema(storage_version)
    manifest_pin = pin(expected_manifest_sha256)
    catalogue_pin = pin(expected_catalogue_sha256)
    catalogue_directory, output = Path(catalogue_directory).resolve(), Path(output).resolve()
    if (catalogue_directory == output or catalogue_directory in output.parents
            or output in catalogue_directory.parents):
        raise ValueError("Dependency output must be separate from catalogue")
    with closing(open_catalogue(catalogue_directory,
                               expected_manifest_sha256=manifest_pin,
                               expected_database_sha256=catalogue_pin)) as catalogue:
        expected_sources = catalogue.execute(
            "SELECT COUNT(*) FROM occurrences WHERE presentation LIKE '%/page.html' "
            "OR presentation LIKE '%/style.css'").fetchone()[0]
        expected_counts = catalogue.execute(
            "SELECT raw FROM metadata WHERE key='resolution_counts'").fetchone()
        if expected_counts is None or expected_sources > _capacity_limit("MAX_DEPENDENCY_SOURCES", MAX_DEPENDENCY_SOURCES):
            raise ValueError("Missing outcome totals or source budget exceeded")
        expected_counts = json.loads(expected_counts[0])
        if storage_version == 3:
            import shutil
            # Main file plus journal allowance; not a total scratch quota.
            if shutil.disk_usage(output.parent).free < 2 * MAX_DEPENDENCY_DATABASE:
                raise CandidateLimit("Insufficient adaptive dependency scratch capacity")
        output.mkdir(mode=0o700)
        database = output / "dependencies.sqlite3"
        current = None
        source_count = reference_count = source_refs = total_bytes = 0
        source_charset = None
        completed = False
        counts = Counter()
        with closing(sqlite3.connect(database)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA journal_mode=DELETE")
            _configure_database_budget(db, MAX_DEPENDENCY_DATABASE)
            db.executescript(storage_schema)
            db.execute(f"PRAGMA application_id={DEPENDENCY_APPLICATION}")
            db.execute(f"PRAGMA user_version={storage_version}")
            with db:
                for event in events:
                    if completed or not isinstance(event, dict):
                        raise ValueError("Unexpected event after completion or invalid event")
                    raw = packed(event)
                    total_bytes += len(raw)
                    if len(raw) > MAX_DEPENDENCY_EVENT or total_bytes > MAX_DEPENDENCY_INPUT:
                        raise CandidateLimit("Dependency event byte budget exceeded")
                    typ = event.get("event")
                    identity = event.get("source_identity")
                    if typ == "source-start":
                        if current is not None or source_count >= _capacity_limit("MAX_DEPENDENCY_SOURCES", MAX_DEPENDENCY_SOURCES):
                            raise ValueError("Nested source or source budget exceeded")
                        digest, presentation = _dependency_member(catalogue, identity)
                        suffix = {"html": "/page.html", "css": "/style.css"}.get(event.get("kind"))
                        if (suffix is None or not presentation or not presentation.endswith(suffix)
                                or digest != pin(event.get("payload_sha256"))):
                            raise ValueError("Source kind or payload mismatch")
                        if storage_version in (2,3):
                            db.execute("INSERT INTO sources(id,identity,payload,kind) VALUES(?,?,?,?)",
                                       (source_count+1, identity, digest, event["kind"]))
                        else:
                            db.execute("INSERT INTO sources(identity,payload,kind) VALUES(?,?,?)",
                                       (identity, digest, event["kind"]))
                        current, source_refs, source_charset = identity, 0, None
                        source_count += 1
                    elif typ == "reference":
                        if current is None or current != identity or natural(event.get("ordinal")) != source_refs + 1:
                            raise ValueError("Unexpected reference source or ordinal")
                        if reference_count >= _capacity_limit("MAX_DEPENDENCY_REFERENCES", MAX_DEPENDENCY_REFERENCES):
                            raise CandidateLimit("Dependency reference budget exceeded")
                        charset, target = event.get("charset"), event.get("target")
                        role, method, tier = event.get("role"), event.get("method"), event.get("tier")
                        if (not all(isinstance(v,str) and v for v in (charset,role,method,tier))
                                or not isinstance(target,str) or not isinstance(event.get("ref"),str)
                                or type(event.get("cross_archive_only")) is not bool
                                or (source_charset is not None and source_charset != charset)):
                            raise ValueError("Invalid reference fields or source charset")
                        source_charset = charset
                        selected = event.get("selected_identity")
                        digest = event.get("selected_sha256")
                        if selected is not None:
                            actual, presentation = _dependency_member(catalogue, selected)
                            if actual != pin(digest) or not presentation:
                                raise ValueError("Selected member digest mismatch")
                        elif digest is not None or event["cross_archive_only"]:
                            raise ValueError("Invalid unselected reference")
                        if method == "local-fragment":
                            if tier != method or selected is not None or not target.startswith("#") or event["ref"] != target:
                                raise ValueError("Invalid local fragment")
                            status, probes = "local-fragment", None
                        else:
                            counts[method] += 1
                            if event["cross_archive_only"]:
                                counts["cross-archive-only"] += 1
                            probes = reference_probes(target, charset)
                            status = "indexed" if probes is not None else "unclassified"
                        reference_count += 1
                        source_refs += 1
                        db.execute("INSERT INTO refs VALUES(?,?,?,?,?)",
                                   (reference_count, source_count if storage_version in (2,3) else identity,
                                    source_refs, status, raw))
                        if probes is not None:
                            for mode, keys in enumerate(probes):
                                if storage_version == 3:
                                    for host, path in sorted(keys):
                                        _insert_adaptive_probe(db,mode,host,path,reference_count)
                                else:
                                    db.executemany("INSERT INTO probes VALUES(?,?,?,?)",
                                                   ((mode, host, path, reference_count)
                                                    for host, path in sorted(keys)))
                    elif typ == "source-end":
                        coverage = event.get("coverage")
                        charset = event.get("charset")
                        if (current is None or current != identity
                                or natural(event.get("references")) != source_refs
                                or coverage not in ("parser-complete", "skipped-text-limit")
                                or (coverage == "skipped-text-limit" and
                                    (source_refs != 0 or charset is not None))
                                or (coverage == "parser-complete" and
                                    (not isinstance(charset,str) or not charset
                                     or (source_charset is not None and charset != source_charset)))):
                            raise ValueError("Invalid source completion")
                        db.execute("UPDATE sources SET coverage=?,charset=?,references_count=? WHERE identity=?",
                                   (coverage, charset, source_refs, identity))
                        current = None
                    elif typ == "build-end":
                        if (current is not None or type(event.get("protocol")) is not int
                                or event["protocol"] != DEPENDENCY_VERSION
                                or natural(event.get("sources")) != source_count
                                or natural(event.get("references")) != reference_count
                                or source_count != expected_sources
                                or dict(counts) != expected_counts):
                            raise ValueError("Observation totals or coverage mismatch")
                        completed = True
                    else:
                        raise ValueError("Unknown dependency event")
                if not completed:
                    raise ValueError("Incomplete observation stream")
                if (db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
                        or db.execute("PRAGMA foreign_key_check").fetchone() is not None):
                    raise ValueError("Dependency integrity check failed")
                if storage_version == 3:
                    _verify_adaptive_partition(db)
                totals = dict(db.execute("SELECT status,COUNT(*) FROM refs GROUP BY status"))
                skipped = db.execute("SELECT COUNT(*) FROM sources WHERE coverage='skipped-text-limit'").fetchone()[0]
        _dependency_sidecars(database)
        size = database.stat().st_size
        if not 0 < size <= MAX_DEPENDENCY_DATABASE:
            raise CandidateLimit("Dependency database size budget exceeded")
        receipt = dict(protocol=DEPENDENCY_VERSION, manifest_sha256=manifest_pin,
                       catalogue_sha256=catalogue_pin, database_sha256=file_digest(database),
                       database_bytes=size, sources=source_count, references=reference_count,
                       status_counts=totals, skipped_sources=skipped)
        if storage_version in (2,3):
            receipt["storage_version"] = storage_version
        # Exclusive publication last. Trusted quiescent scratch, not a
        # power-loss durability or hostile-filesystem guarantee.
        database.chmod(0o400)
        with (output / "complete.json").open("x", encoding="utf-8") as f:
            f.write(packed(receipt) + "\n")
        return receipt


class DependencyQueries:
    """Sealed, independently pinned read-only indexed dependency pages."""
    def __init__(self, directory, *, expected_manifest_sha256, expected_database_sha256,
                 expected_catalogue_sha256=None):
        directory = Path(directory).resolve()
        database, marker = directory / "dependencies.sqlite3", directory / "complete.json"
        if (database.is_symlink() or marker.is_symlink() or not database.is_file()
                or not marker.is_file() or marker.stat().st_size > 65536):
            raise ValueError("Invalid dependency publication")
        receipt = json.loads(marker.read_text(encoding="utf-8"), object_pairs_hook=unique_pairs)
        if (not isinstance(receipt,dict) or type(receipt.get("protocol")) is not int
                or receipt["protocol"] != DEPENDENCY_VERSION
                or receipt.get("manifest_sha256") != pin(expected_manifest_sha256)
                or receipt.get("database_sha256") != pin(expected_database_sha256)
                or (expected_catalogue_sha256 is not None and
                    receipt.get("catalogue_sha256") != pin(expected_catalogue_sha256))
                or not 0 < natural(receipt.get("database_bytes")) <= MAX_DEPENDENCY_DATABASE
                or database.stat().st_size != receipt["database_bytes"]):
            raise ValueError("Dependency receipt mismatch")
        storage_version = receipt.get("storage_version",1)
        storage_schema = _dependency_storage_schema(storage_version)
        if "storage_version" in receipt and storage_version not in (2,3):
            raise ValueError("Noncanonical dependency storage version")
        self.storage_version = storage_version
        _dependency_sidecars(database)
        self.db = sqlite3.connect(database.as_uri()+"?mode=ro", uri=True)
        try:
            self.db.execute("PRAGMA query_only=ON")
            self.db.execute("PRAGMA trusted_schema=OFF")
            self.db.execute("BEGIN")
            _check_database_budget(self.db, MAX_DEPENDENCY_DATABASE, receipt["database_bytes"])
            header = tuple(self.db.execute("PRAGMA "+p).fetchone()[0]
                           for p in ("application_id","user_version"))
            if header != (DEPENDENCY_APPLICATION, storage_version):
                raise ValueError("Dependency header mismatch")
            def schema(db):
                return db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name").fetchall()
            with closing(sqlite3.connect(":memory:")) as trusted:
                trusted.executescript(storage_schema)
                if schema(self.db) != schema(trusted):
                    raise ValueError("Dependency schema mismatch")
            if file_digest(database) != expected_database_sha256:
                raise ValueError("Dependency database fixity mismatch")
            for table, field, limit in (
                    ("sources", "sources", _capacity_limit("MAX_DEPENDENCY_SOURCES", MAX_DEPENDENCY_SOURCES)),
                    ("refs", "references", _capacity_limit("MAX_DEPENDENCY_REFERENCES", MAX_DEPENDENCY_REFERENCES))):
                count = self.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                if count != natural(receipt.get(field)) or count > limit:
                    raise ValueError("Dependency count or capacity profile mismatch")
            if storage_version in (2,3) and self.db.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise ValueError("Dependency foreign key mismatch")
            if storage_version == 3:
                _verify_adaptive_partition(self.db)
            _dependency_sidecars(database)
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self,*exc):
        self.db.close()

    def reference_rows(self):
        """Canonical reference projection, including the original source identity."""
        if self.storage_version in (2,3):
            return self.db.execute("SELECT r.id,s.identity,r.ordinal,r.status,r.raw "
                                   "FROM refs r JOIN sources s ON s.id=r.source ORDER BY r.id")
        return self.db.execute("SELECT id,source,ordinal,status,raw FROM refs ORDER BY id")

    def _probe_location(self, mode, host, path):
        """Resolve one key to exactly one indexed physical posting list.

        The sealed v3 partition is checked on open. No union/sort of both
        representations on hot key lookups, and no unbounded key cache.
        SQL fragments below are fixed internal constants, not user input.
        """
        key = (mode,host,path)
        if self.storage_version == 3:
            shared = self.db.execute("SELECT id FROM probe_keys WHERE mode=? AND host=? AND path=?",key).fetchone()
            if shared is not None:
                return "shared_probes", "key_id=?", shared
            return "direct_probes", "mode=? AND host=? AND path=?", key
        return "probes", "mode=? AND host=? AND path=?", key

    def probe_ids(self, mode, host, path):
        table, where, values = self._probe_location(mode,host,path)
        return self.db.execute(f"SELECT ref_id FROM {table} WHERE {where} ORDER BY ref_id",values)

    def has_probe(self, mode, host, path, ref_id):
        table, where, values = self._probe_location(mode,host,path)
        return self.db.execute(f"SELECT 1 FROM {table} WHERE {where} AND ref_id=?",
                               (*values,ref_id)).fetchone() is not None

    def probe_count(self):
        if self.storage_version == 3:
            return sum(self.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                       for table in ("direct_probes","shared_probes"))
        return self.db.execute("SELECT COUNT(*) FROM probes").fetchone()[0]

    def impact_key_page(self, host, path, *, folded=False, after=0, limit=50):
        """One indexed probe posting list; union/deduplicate IDs across keys.

        A separate page for each key prevents an unbounded OR/IN query.
        No candidate selection, and no claim of complete coverage.
        """
        bounded_page(after,limit)
        if after < 0 or type(folded) is not bool:
            raise ValueError("Invalid impact cursor or mode")
        keys = AddedReferenceKeys([(host,path)])
        if folded and not keys.folded:
            raise ValueError("Query or question-mark paths cannot be folded")
        key = next(iter(keys.folded if folded else keys.exact))
        table, where, values = self._probe_location(int(folded),*key)
        # Qualify ref_id; mode/host/path and key_id belong only to postings.
        rows = self.db.execute(
            f"SELECT p.ref_id,r.raw FROM {table} p JOIN refs r ON r.id=p.ref_id "
            f"WHERE {where} AND p.ref_id>? ORDER BY p.ref_id LIMIT ?",
            (*values,after,limit)).fetchall()
        return dict(rows=[dict(id=i, reference=json.loads(raw)) for i,raw in rows],
                    next_after=rows[-1][0] if len(rows)==limit else None)

    def unclassified_page(self, *, after=0, limit=50):
        bounded_page(after,limit)
        if after < 0:
            raise ValueError("Invalid impact cursor")
        rows = self.db.execute("SELECT id,raw FROM refs WHERE status='unclassified' "
                               "AND id>? ORDER BY id LIMIT ?", (after,limit)).fetchall()
        return dict(rows=[dict(id=i, reference=json.loads(raw)) for i,raw in rows],
                    next_after=rows[-1][0] if len(rows)==limit else None)

    def skipped_source_page(self, *, after="", limit=50):
        bounded_page(0,limit)
        if after:
            parse_occurrence_identity(after)
        elif after != "":
            raise ValueError("Invalid source cursor")
        rows = self.db.execute("SELECT identity FROM sources WHERE coverage='skipped-text-limit' "
                               "AND identity>? ORDER BY identity LIMIT ?", (after,limit)).fetchall()
        return dict(rows=[r[0] for r in rows],
                    next_after=rows[-1][0] if len(rows)==limit else None)


MAX_APPEND_MEMBERS = 100000
MAX_APPEND_RAW_BYTES = 128 * 1024**2  # append comparison
MAX_CANDIDATE_RAW_BYTES = 128 * 1024**2
MAX_INTEGRATION_MANIFEST_BYTES = 128 * 1024**2
MAX_INTEGRATION_AUDIT_BYTES = 128 * 1024**2
MAX_PLAN_PROBES = 2 * MAX_IMPACT_KEYS
MAX_PLAN_POSTINGS = 2_000_000


def verified_append_keys(old, expanded):
    """Compare pinned snapshots in exact manifest order; reject non-append changes.

    Full raw retained rows, including presentation and member metadata,
    must remain identical. This proves a metadata prefix, not archive fixity
    or independent source extraction. New archive members may be unindexed.
    """
    a = old.db.execute("SELECT pin,raw FROM archives ORDER BY seq").fetchall()
    b = expanded.db.execute("SELECT pin,raw FROM archives ORDER BY seq").fetchall()
    if len(b) <= len(a) or b[:len(a)] != a:
        raise ValueError("Expanded archive list is not an append-only prefix")
    new_pins = {r[0] for r in b[len(a):]}
    old_rows = old.db.execute("SELECT id,archive,host,path,raw FROM occurrences ORDER BY id")
    new_rows = expanded.db.execute("SELECT id,archive,host,path,raw FROM occurrences ORDER BY id")
    count = raw_bytes = 0
    def charge(row):
        nonlocal count, raw_bytes
        count += 1
        raw_bytes += len(row[-1])
        if count > MAX_APPEND_MEMBERS or raw_bytes > MAX_APPEND_RAW_BYTES:
            raise CandidateLimit("Append comparison budget exceeded")
    for row in old_rows:
        other = new_rows.fetchone()
        if row != other:
            raise ValueError("Retained occurrence changed, removed, or reordered")
        charge(row)
    retained = count
    def new_keys():
        for row in new_rows:
            charge(row)
            if row[1] not in new_pins:
                raise ValueError("New member belongs to retained archive")
            if row[2] is not None:
                yield row[2],row[3]
    keys = AddedReferenceKeys(new_keys())
    return keys, dict(retained_members=retained, added_members=count-retained,
                      added_archives=len(new_pins), exact_keys=len(keys.exact),
                      folded_keys=len(keys.folded))


def terminal_unavailable(url, encoding):
    """Only canonical unsupported URLs are invariant under archive addition.

    Preserve the old unclassified DB status and missing audit, rather than
    assert indexed coverage. Invalid encodings, oversized and malformed
    inputs still require review.
    """
    if not isinstance(url, str) or not isinstance(encoding, str) or not encoding or len(encoding)>128:
        return None
    try:
        if len(url.encode("utf-8"))>MAX_REFERENCE_BYTES:
            return None
        "".encode(encoding)
    except (LookupError, UnicodeError, TypeError, ValueError):
        return None
    _, reason = reference_candidates(url, encoding, {}, {})
    if reason != "unsupported-url":
        return None
    return dict(tier=reason,method=reason,selected_identity=None,
                selected_sha256=None,cross_archive_only=False)


def observed_resolution(catalogue, reference):
    """Recompute indexed outcomes or prove a terminal unavailable outcome."""
    probes = reference_probes(reference["target"], reference["charset"])
    return _observed_resolution_with_probes(catalogue, reference, probes)


def _observed_resolution_with_probes(catalogue, reference, probes):
    """Use the probe classification computed in this independent pass.

    Private helper: no externally supplied classification or cross-pass cache.
    The reparse caller still checks every individual posting in the sealed DB.
    """
    url, charset = reference["target"], reference["charset"]
    if probes is None:
        terminal = terminal_unavailable(url,charset)
        if terminal is None:
            raise ValueError("Unclassified reference requires review")
        return terminal
    source_sha, _ = parse_occurrence_identity(reference["source_identity"])
    matches, tier = catalogue.candidates(url,charset)
    selected, method = choose_reference(matches,tier,source_sha)
    cross = False
    if selected is not None:
        cross = catalogue.db.execute(
            "SELECT 1 FROM occurrences WHERE host=? AND path=? AND archive=? LIMIT 1",
            (selected["host"],bytes.fromhex(selected["path_hex"]),source_sha)).fetchone() is None
    return dict(tier=tier,method=method,
                selected_identity=occurrence_identity(selected["archive_sha256"],
                                                      selected["member_ordinal"]) if selected else None,
                selected_sha256=selected["sha256"] if selected else None,
                cross_archive_only=cross)


class SelectivePlan:
    """One pinned, bounded append-only comparison; no writes or archive reads.

    Cursors are local to this instance's three snapshots. Oversized additions
    fail explicitly. Unclassified references and skipped sources remain review
    queues; this plan is not a global reconstruction or completeness proof.
    """
    def __init__(self, old_directory, expanded_directory, dependency_directory, *,
                 old_manifest_sha256, old_catalogue_sha256,
                 expanded_manifest_sha256, expanded_catalogue_sha256,
                 dependency_sha256):
        self.stack = ExitStack()
        try:
            self.old = self.stack.enter_context(CatalogueQueries(
                old_directory,expected_manifest_sha256=old_manifest_sha256,
                expected_database_sha256=old_catalogue_sha256))
            self.expanded = self.stack.enter_context(CatalogueQueries(
                expanded_directory,expected_manifest_sha256=expanded_manifest_sha256,
                expected_database_sha256=expanded_catalogue_sha256))
            self.dependencies = self.stack.enter_context(DependencyQueries(
                dependency_directory,expected_manifest_sha256=old_manifest_sha256,
                expected_database_sha256=dependency_sha256,
                expected_catalogue_sha256=old_catalogue_sha256))
            keys,self.inventory = verified_append_keys(self.old,self.expanded)
            self.probes = tuple((mode,host,path) for mode, group in enumerate(
                (sorted(keys.exact),sorted(keys.folded))) for host,path in group)
            if len(self.probes) > MAX_PLAN_PROBES:
                raise CandidateLimit("Multi-key plan probe budget exceeded")
            self._impact_ids = None
        except BaseException:
            self.stack.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self,*exc):
        self.stack.close()

    def _prepare_impact_ids(self):
        """Scan each posting once, using a bounded bitmap of reference IDs.

        The complete union belongs only to this pinned plan. No disk writes,
        unbounded posting lists, per-page rescans or reusable external cache.
        An exhausted work budget never exposes a partial union.
        """
        from array import array
        seen = bytearray(_capacity_limit("MAX_DEPENDENCY_REFERENCES", MAX_DEPENDENCY_REFERENCES) + 1)
        postings = 0
        for mode,host,path in self.probes:
            for (ref_id,) in self.dependencies.probe_ids(mode,host,path):
                postings += 1
                if postings > MAX_PLAN_POSTINGS:
                    raise CandidateLimit("Multi-key plan posting work budget exceeded")
                if type(ref_id) is not int or not 1 <= ref_id <= _capacity_limit("MAX_DEPENDENCY_REFERENCES", MAX_DEPENDENCY_REFERENCES):
                    raise ValueError("Reference ID outside bounded dependency index")
                seen[ref_id] = 1
        self._impact_ids = array("I",(i for i, present in enumerate(seen) if present))

    def impact_page(self, *, after=0, limit=50):
        """Page globally ordered unique IDs from a bounded, plan-local union.

        First access scans all matching postings subject to the total work
        budget. Subsequent pages only seek the compact ID array and recompute
        the outcomes for the requested page.
        """
        from bisect import bisect_right
        bounded_page(after,limit)
        if after < 0:
            raise ValueError("Invalid impact cursor")
        if self._impact_ids is None:
            self._prepare_impact_ids()
        start = bisect_right(self._impact_ids,after)
        ordered = self._impact_ids[start:start+limit+1]
        rows = []
        for ref_id in ordered[:limit]:
            raw = self.dependencies.db.execute("SELECT raw FROM refs WHERE id=?",(ref_id,)).fetchone()
            if raw is None:
                raise ValueError("Missing dependency posting target")
            reference = json.loads(raw[0])
            before = observed_resolution(self.old,reference)
            if any(reference[k] != v for k,v in before.items()):
                raise ValueError("Stored reference outcome disagrees with old snapshot")
            after_outcome = observed_resolution(self.expanded,reference)
            rows.append(dict(id=ref_id,source_identity=reference["source_identity"],
                             ordinal=reference["ordinal"],before=before,
                             after=after_outcome,changed=before!=after_outcome))
        return dict(rows=rows,next_after=ordered[limit-1] if len(ordered)>limit else None,
                    coverage="indexed-observed-references-only",
                    complete_dependency_graph=False)


    def retained_projection(self):
        """Stream retained reference outcomes and missing-ID shifts in parser order.

        Only indexed affected references are recomputed. Unclassified outcomes
        are carried provisionally and marked for review; skipped sources remain
        separate. New documents, physical rendering and publication are outside
        this experiment. Consume the whole iterator before accepting results.
        """
        def impacts():
            cursor = 0
            while cursor is not None:
                page = self.impact_page(after=cursor,limit=MAX_PAGE)
                yield from page["rows"]
                cursor = page["next_after"]
        changes = iter(impacts())
        change = next(changes,None)
        old_missing = self.old.db.execute("SELECT raw FROM missing ORDER BY id")
        old_id = new_id = 0
        previous_source = -1
        previous_ordinal = 0
        for ref_id,status,raw in self.dependencies.db.execute(
                "SELECT id,status,raw FROM refs ORDER BY id"):
            ref = json.loads(raw)
            source = self.old.source_member(ref["source_identity"])
            if source is None:
                raise ValueError("Unknown retained source")
            if source["id"] < previous_source or (
                    source["id"] == previous_source and ref["ordinal"] != previous_ordinal+1
                    ) or (source["id"] != previous_source and ref["ordinal"] != 1):
                raise ValueError("Dependency order differs from manifest order")
            previous_source,previous_ordinal = source["id"],ref["ordinal"]
            before = {k:ref[k] for k in ("tier","method","selected_identity",
                                        "selected_sha256","cross_archive_only")}
            after = before
            review = status=="unclassified"
            if review:
                terminal = terminal_unavailable(ref["target"],ref["charset"])
                if terminal is not None:
                    if before != terminal:
                        raise ValueError("Terminal unavailable observation mismatch")
                    review = False
            impacted = change is not None and change["id"] == ref_id
            if impacted:
                after = change["after"]
                change = next(changes,None)
            old_mid = new_mid = None
            if before["selected_identity"] is None and before["method"] != "local-fragment":
                old_id += 1
                record = old_missing.fetchone()
                expected = dict(id=old_id,source=source["url"],source_id=source["id"],
                                source_archive_sha256=source["archive_sha256"],
                                target=ref["target"],role=ref["role"],reason=before["method"],
                                ref=ref["ref"])
                if record is None or json.loads(record[0]) != expected:
                    raise ValueError("Stored missing report differs from observation")
                old_mid = old_id
            if after["selected_identity"] is None and after["method"] != "local-fragment":
                new_id += 1
                new_mid = new_id
            # A changed missing number affects href output, but not the
            # constant unavailable-resource path used by other roles.
            link_shift = ref["role"] == "href" and old_mid != new_mid
            yield dict(id=ref_id,source_identity=ref["source_identity"],ordinal=ref["ordinal"],
                       target=ref["target"],role=ref["role"],ref=ref["ref"],charset=ref["charset"],
                       before=before,after=after,
                       old_missing_id=old_mid,new_missing_id=new_mid,
                       impacted=impacted,missing_link_shift=link_shift,
                       requires_review=review,
                       requires_render=before!=after or link_shift or review)
        if change is not None or old_missing.fetchone() is not None:
            raise ValueError("Incomplete retained projection")


MAX_REGEN_BYTES = 128 * 1024**2
MAX_REGEN_DOCUMENT = 16 * 1024**2
# Global reports stream independently of individual archived documents.
# Keep the legacy default until a larger capacity profile is validated.
MAX_GLOBAL_REPORT_BYTES = 16 * 1024**2


class _AuditSpool:
    """Private rewindable audit rows, ordered as emitted, shared byte budget."""
    def __init__(self, stream, charge):
        self.stream, self.charge = stream, charge
        self.count=0
    def append(self,row):
        from .catalogue import MAX_VALUE
        data=(json.dumps(row,ensure_ascii=True,separators=(",",":"),
                         allow_nan=False)+"\n").encode("ascii")
        if len(data)-1>MAX_VALUE:
            raise CandidateLimit("Audit row value budget exceeded")
        self.charge(len(data))
        self.stream.seek(0,2)
        self.stream.write(data)
        self.count+=1
    def __len__(self):
        return self.count
    def __iter__(self):
        self.stream.seek(0)
        for _ in range(self.count):
            line=self.stream.readline()
            if not line.endswith(b"\n"):
                raise ValueError("Incomplete scratch audit row")
            yield json.loads(line)
        if self.stream.read(1):
            raise ValueError("Unexpected scratch audit row")


MAX_SOURCE_SPOOL_BYTES = 128 * 1024**2


class _SourceSpool(_AuditSpool):
    """Reusable private scratch for one source, with bounded encoded bytes."""
    def __init__(self, stream):
        super().__init__(stream,self._charge)
        self.bytes=0

    def _charge(self,size):
        if self.bytes+size>MAX_SOURCE_SPOOL_BYTES:
            raise CandidateLimit("Per-source scratch byte budget exceeded")
        self.bytes+=size

    def reset(self):
        self.stream.seek(0)
        self.stream.truncate()
        self.count=0
        self.bytes=0


def _missing_report_chunks(missing):
    """Exact legacy report bytes, without concatenating the whole document."""
    yield (page("Missing resources","")[:-len("</body></html>")] +
        '<h1>Missing or unavailable references</h1><p><a href="index.html">Directory</a>. No live fallback.</p><ol>').encode("utf-8")
    for m in missing:
        yield ('<li id="m%d">%s - %s (%s)</li>' %
               (m["id"],escape(m["source"]),escape(m["target"]),escape(m["role"]))).encode("utf-8","replace")
    yield b"</ol></body></html>"


def _directory_report_chunks(db, expected_pages):
    """Stream ordered directory entries from pinned occurrence metadata.

    SQLite sorts compact projected keys, not full occurrence objects.
    Raw site bytes and UTF-8 URL bytes preserve Python's legacy ordering;
    the index-page priority uses exactly the legacy Unicode regex.
    SQLite's internal sorting scratch is not a hard process-memory bound.
    """
    def site(path):
        return path.split(b"/",2)[1]
    def url(raw):
        row=json.loads(raw)
        return None if row.get("presentation_skipped") else row["url"].encode("utf-8","surrogatepass")
    def priority(value):
        if value is None:
            return 1
        return int(not bool(re.search(r"/index\.html?(?:\?|$)",value.decode("utf-8","surrogatepass"),re.I)))
    db.create_function("_directory_site",1,site,deterministic=True)
    db.create_function("_directory_url",1,url,deterministic=True)
    db.create_function("_directory_priority",1,priority,deterministic=True)
    yield (page("GeoCities private directory","")[:-len("</body></html>")] +
        '<h1>GeoCities - Private Archive Pilot</h1><p>Original bytes retained by SHA-256 with separate occurrence records. Capture dates unknown.</p><p><a href="missing.html">Missing resources</a></p>').encode("utf-8")
    count=0
    previous=None
    with closing(db.execute(
            "SELECT host,_directory_site(path) AS site,_directory_url(raw) AS url,id,presentation "
            "FROM occurrences WHERE substr(presentation,-10)='/page.html' AND _directory_url(raw) IS NOT NULL "
            "ORDER BY host,site,_directory_priority(_directory_url(raw)),url,id")) as rows:
        for host,key,url_bytes,oid,presentation in rows:
            count+=1
            if count>expected_pages or count>_capacity_limit("MAX_DEPENDENCY_SOURCES", MAX_DEPENDENCY_SOURCES):
                raise ValueError("Directory page membership mismatch")
            group=(host,key)
            if group!=previous:
                if previous is not None:
                    yield b"</ul>"
                yield ("<h2>"+escape(host+"/"+key.decode("utf-8","replace"))+"</h2><ul>").encode("utf-8")
                previous=group
            if presentation!=f"r/{oid}/page.html":
                raise ValueError("Noncanonical directory presentation")
            yield ('<li><a href="'+presentation+'">'+escape(url_bytes.decode("utf-8","surrogatepass"))+"</a></li>").encode("utf-8")
    if count!=expected_pages:
        raise ValueError("Directory page membership mismatch")
    if previous is not None:
        yield b"</ul>"
    yield b"</body></html>"


def regenerate_site(plan, read_payload, read_retained, emit, *, retained_text_pins=None,
                    _audit_rows=None, _emit_chunks=None, _scratch_dir=None):
    """Render using private bounded per-source scratch; no persistent spool."""
    from tempfile import TemporaryFile
    with TemporaryFile(mode="w+b",dir=_scratch_dir) as scratch:
        return _regenerate_site(plan,read_payload,read_retained,emit,
            retained_text_pins=retained_text_pins,_audit_rows=_audit_rows,
            _emit_chunks=_emit_chunks,projection=_SourceSpool(scratch))


def _regenerate_site(plan, read_payload, read_retained, emit, *,
                     retained_text_pins, _audit_rows, _emit_chunks, projection):
    """Synthetic-only selective renderer, using callbacks rather than paths.

    The expanded catalogue is metadata input, not a source of rendered pages,
    missing rows, or affinity reports. Retained derived bytes require caller-pinned SHA-256 values;
    provenance and independent sealing of that pin inventory remain separate.
    Refuse skipped/unclassified retained sources rather than publish a
    provisional result. An interrupted or failed sink is not a complete site.
    No archive reads, CLI, native publication or ingestion.
    """
    # Review unknown inputs before emitting anything. Known terminal
    # unsupported URLs retain their unavailable audit and never go live.
    for (raw,) in plan.dependencies.db.execute("SELECT raw FROM refs WHERE status='unclassified'"):
        ref = json.loads(raw)
        terminal = terminal_unavailable(ref["target"],ref["charset"])
        if terminal is None or any(ref[k]!=v for k,v in terminal.items()):
            raise ValueError("Retained dependency coverage requires review")
    if not isinstance(retained_text_pins, dict) or len(retained_text_pins)>_capacity_limit("MAX_DEPENDENCY_SOURCES", MAX_DEPENDENCY_SOURCES):
        raise ValueError("Independent retained text digest inventory required")
    for identity,digest in retained_text_pins.items():
        parse_occurrence_identity(identity)
        pin(digest)
    retained = plan.inventory["retained_members"]
    expected_pins = {identity for (identity,) in plan.dependencies.db.execute("SELECT identity FROM sources")}
    if set(retained_text_pins)!=expected_pins:
        raise ValueError("Retained text digest inventory membership mismatch")
    pending = iter(groupby(plan.retained_projection(),key=lambda r:r["source_identity"]))
    current = next(pending,None)
    missing, affine = ([],[]) if _audit_rows is None else _audit_rows
    directory_pages=0
    counts, operations = Counter(), Counter()
    total_input = total_output = reference_count = 0

    def charge(data):
        nonlocal total_input
        if not isinstance(data,bytes) or len(data)>MAX_REGEN_DOCUMENT:
            raise CandidateLimit("Regeneration input document budget exceeded")
        total_input += len(data)
        if total_input>MAX_REGEN_BYTES:
            raise CandidateLimit("Regeneration aggregate input budget exceeded")
        return data

    def write(name,data):
        nonlocal total_output
        total_output += len(data)
        if len(data)>MAX_REGEN_DOCUMENT or total_output>MAX_REGEN_BYTES:
            raise CandidateLimit("Regeneration output budget exceeded")
        emit(name,data)

    def payload(row):
        data=charge(read_payload(row))
        if len(data)!=row["size"] or sha256(data).hexdigest()!=row["sha256"]:
            raise ValueError("Regeneration payload fixity mismatch")
        return data

    def audit(row, ref, role, outcome, original_ref):
        nonlocal reference_count
        reference_count += 1
        if reference_count>_capacity_limit("MAX_DEPENDENCY_REFERENCES", MAX_DEPENDENCY_REFERENCES):
            raise CandidateLimit("Regeneration reference budget exceeded")
        method=outcome["method"]
        if method=="local-fragment":
            return ref
        counts[method]+=1
        if outcome["cross_archive_only"]:
            counts["cross-archive-only"]+=1
        selected=outcome["selected_identity"]
        if selected is not None:
            target=plan.expanded.source_member(selected)
            if target is None or target["sha256"]!=outcome["selected_sha256"] or not target.get("presentation"):
                raise ValueError("Regeneration selected member mismatch")
            if method.startswith("same-source-"):
                affine.append(dict(source_id=row["id"],target_id=target["id"],
                                   target=ref,role=role,method=method,ref=original_ref))
            fragment=urlsplit(ref).fragment
            return posixpath.relpath(target["presentation"],posixpath.dirname(row["presentation"]))+(
                "#"+fragment if fragment else "")
        missing.append(dict(id=len(missing)+1,source=row["url"],source_id=row["id"],
                            source_archive_sha256=row["archive_sha256"],target=ref,
                            role=role,reason=method,ref=original_ref))
        return "../../missing.html#m"+str(len(missing)) if role=="href" else "../../not-captured"

    for (raw,) in plan.expanded.db.execute("SELECT raw FROM occurrences ORDER BY id"):
        row=json.loads(raw)
        if "presentation" not in row:
            continue
        name=row["presentation"]
        if name!=f'r/{row["id"]}/{kind(bytes.fromhex(row["path_hex"]))}':
            raise ValueError("Noncanonical presentation path")
        old=row["id"]<retained
        is_text=name.endswith(("/page.html","/style.css"))
        if not is_text:
            data=charge(read_retained(row)) if old else payload(row)
            if len(data)!=row["size"] or sha256(data).hexdigest()!=row["sha256"]:
                raise ValueError("Asset fixity mismatch")
            write(name,data)
            operations["copied_assets" if old else "new_assets"]+=1
            continue
        identity=occurrence_identity(row["archive_sha256"],row["member_ordinal"])
        projection.reset()
        dirty=not old
        if old:
            coverage=plan.dependencies.db.execute(
                "SELECT coverage,references_count FROM sources WHERE identity=?",(identity,)).fetchone()
            if coverage is None or coverage[0] not in ("parser-complete","skipped-text-limit"):
                raise ValueError("Missing retained source coverage")
            if current is not None and current[0]==identity:
                for item in current[1]:
                    projection.append(item)
                    dirty=dirty or item["requires_render"]
                current=next(pending,None)
            if len(projection)!=coverage[1]:
                raise ValueError("Retained source projection count mismatch")
        css=name.endswith("/style.css")
        if row.get("presentation_skipped") or row["size"]>MAX_TEXT:
            if (row.get("presentation_skipped")!="text size limit" or row["size"]<=MAX_TEXT
                    or (old and (coverage!=("skipped-text-limit",0) or len(projection)))):
                raise ValueError("Skipped text metadata requires review")
            placeholder=page("Preserved, not rendered",
                "<p>Text exceeds pilot rendering limit.</p>").encode("utf-8")
            if old:
                actual=charge(read_retained(row))
                if actual!=placeholder or sha256(actual).hexdigest()!=retained_text_pins[identity]:
                    raise ValueError("Skipped presentation fixity mismatch")
            write(name,placeholder)
            operations["copied_text" if old else "new_text"]+=1
            continue
        if old and coverage[0]!="parser-complete":
            raise ValueError("Unexpected skipped source coverage")
        if not css:
            directory_pages+=1
        if not dirty:
            for item in projection:
                audit(row,item["target"],item["role"],item["after"],item["ref"])
                if item["new_missing_id"] is not None and len(missing)!=item["new_missing_id"]:
                    raise ValueError("Retained missing numbering mismatch")
            data=charge(read_retained(row))
            if sha256(data).hexdigest()!=retained_text_pins[identity]:
                raise ValueError("Retained presentation fixity mismatch")
            write(name,data)
            operations["copied_text"]+=1
            continue
        text,encoding,confidence,declared=decode_text(payload(row),row["host"],css)
        if (encoding,confidence,declared)!=(row.get("charset"),row.get("charset_confidence"),row.get("declared_charset")):
            raise ValueError("Decoded source metadata mismatch")
        base=row["url"]
        if not css:
            finder=BaseFinder(); finder.feed(text); finder.close()
            if finder.base:
                try:
                    base=urljoin(base,finder.base)
                except ValueError:
                    pass
        pos=0
        projected=iter(projection)
        def rewrite(ref,role):
            nonlocal pos
            ref=ref.strip()
            original_ref=ref
            if ref.startswith("#"):
                url=ref
                outcome=dict(tier="local-fragment",method="local-fragment",
                             selected_identity=None,selected_sha256=None,cross_archive_only=False)
            else:
                try:
                    url=urljoin(base,ref)
                    urlsplit(url)
                except (ValueError,UnicodeError):
                    raise ValueError("Unclassified malformed reference requires review")
                else:
                    # Newly appended unclassified inputs also require review.
                    outcome=observed_resolution(plan.expanded,dict(target=url,charset=encoding,
                                                           source_identity=identity))
            if old:
                item=next(projected,None)
                if item is None:
                    raise ValueError("Additional retained parser reference")
                if (item["ref"],item["role"],item["target"],item["charset"],item["after"])!=(
                        ref,role,url,encoding,outcome):
                    raise ValueError("Retained parser projection mismatch")
            pos+=1
            result=audit(row,url,role,outcome,original_ref)
            if old and item["new_missing_id"] is not None and len(missing)!=item["new_missing_id"]:
                raise ValueError("Regenerated missing numbering mismatch")
            return result
        if css:
            text=re.sub(r'^\s*@charset\s+["\'][^"\']+["\']\s*;', "",text,flags=re.I)
            result='@charset "UTF-8";\n'+rewrite_css(text,rewrite)
        else:
            parser=Presentation(rewrite); parser.feed(text); parser.close()
            result=re.sub(r"(<head\b[^>]*>)",r'\1<meta charset="utf-8">',
                          "".join(parser.out),count=1,flags=re.I)
        if old and (pos!=len(projection) or next(projected,None) is not None):
            raise ValueError("Missing retained parser references")
        write(name,result.encode("utf-8","replace"))
        operations["regenerated_text" if old else "new_text"]+=1
    if current is not None:
        raise ValueError("Unconsumed retained projection")
    def report_chunks(chunks):
        nonlocal total_output
        report_bytes=0
        for chunk in chunks:
            report_bytes+=len(chunk)
            total_output+=len(chunk)
            if report_bytes>MAX_GLOBAL_REPORT_BYTES:
                raise CandidateLimit("Global report byte budget exceeded")
            if total_output>MAX_REGEN_BYTES:
                raise CandidateLimit("Regeneration output budget exceeded")
            yield chunk
    for name,chunks in (("index.html",_directory_report_chunks(plan.expanded.db,directory_pages)),
                        ("missing.html",_missing_report_chunks(missing))):
        bounded=report_chunks(chunks)
        if _emit_chunks is None:
            emit(name,b"".join(bounded))
        else:
            _emit_chunks(name,bounded)
    return dict(operations=dict(operations),missing=missing,source_affine=affine,
                resolution_counts=dict(counts),input_bytes=total_input,output_bytes=total_output)


# Separate, bounded fixity inventory of a trusted, completed presentation.
MAX_PRESENTATION_FILES = 10002
MAX_PRESENTATION_INVENTORY = 4 * 1024**2
MAX_PRESENTATION_MANIFEST = 128 * 1024**2


def _bounded_file_digest(path, limit, message):
    """Hash regular file bytes in bounded chunks; caller verifies topology."""
    digest=sha256()
    size=0
    with path.open("rb") as stream:
        while chunk := stream.read(min(1024**2,limit-size+1)):
            size+=len(chunk)
            if size>limit:
                raise CandidateLimit(message)
            digest.update(chunk)
    return size,digest.hexdigest()


def _presentation_snapshot(reconstruction, catalogue_directory, *,
                           expected_manifest_sha256, expected_catalogue_sha256,
                           emit=None):
    """Stream canonical v1 inventory bytes and collect only text pins.

    Trusted quiescent directories only. Verify every expected path and count
    actual entries in the fixed-depth topology, so no full directory sets or
    inventory row list are needed. SQLite may use internal sorting scratch.
    """
    from os import scandir
    manifest_pin=pin(expected_manifest_sha256)
    catalogue_pin=pin(expected_catalogue_sha256)
    root=Path(reconstruction).resolve()
    manifest=root/"manifest.json"
    site=root/"site"
    if (manifest.is_symlink() or not manifest.is_file()
            or manifest.stat().st_size>MAX_PRESENTATION_MANIFEST
            or file_digest(manifest)!=manifest_pin):
        raise ValueError("Presentation manifest fixity or budget mismatch")
    if site.is_symlink() or not site.is_dir():
        raise ValueError("Invalid presentation site directory")
    inventory_hash=sha256()
    inventory_bytes=total=count=0
    text_pins={}
    def write(data):
        nonlocal inventory_bytes
        inventory_bytes+=len(data)
        if inventory_bytes>MAX_PRESENTATION_INVENTORY:
            raise CandidateLimit("Presentation inventory byte budget exceeded")
        inventory_hash.update(data)
        if emit is not None:
            emit(data)
    def check_path(path,directory=False):
        if path.is_symlink():
            raise ValueError("Symlink in presentation site")
        if not (path.is_dir() if directory else path.is_file()):
            raise ValueError("Presentation site membership mismatch")
    def entry(name,identity,digest,size,is_text=False):
        nonlocal count,total
        if count>=_capacity_limit("MAX_PRESENTATION_FILES", MAX_PRESENTATION_FILES):
            raise CandidateLimit("Presentation file count budget exceeded")
        path=site/name
        for parent in path.parents:
            if parent==site:
                break
            check_path(parent,True)
        check_path(path)
        per_file_limit=(MAX_GLOBAL_REPORT_BYTES if name in ("index.html","missing.html")
                        else MAX_REGEN_DOCUMENT)
        length,actual=_bounded_file_digest(path,min(per_file_limit,MAX_REGEN_BYTES-total),
                                           "Presentation byte budget exceeded")
        total+=length
        if digest is not None and (actual!=digest or length!=size):
            raise ValueError("Presentation asset fixity mismatch")
        if is_text:
            if identity in text_pins:
                raise ValueError("Duplicate presentation text identity")
            if len(text_pins)>=_capacity_limit("MAX_DEPENDENCY_SOURCES", MAX_DEPENDENCY_SOURCES):
                raise CandidateLimit("Presentation text source budget exceeded")
            text_pins[identity]=actual
        if count:
            write(b",")
        write(packed(dict(path=name,identity=identity,bytes=length,sha256=actual)).encode("ascii"))
        count+=1
    # packed() sorts object keys; preserve the v1 bytes exactly.
    write(b'{"catalogue_sha256":'+packed(catalogue_pin).encode("ascii")+b',"files":[')
    entry("index.html",None,None,None)
    entry("missing.html",None,None,None)
    with CatalogueQueries(catalogue_directory,
                          expected_manifest_sha256=manifest_pin,
                          expected_database_sha256=catalogue_pin) as catalogue:
        for oid,name,raw in catalogue.db.execute(
                "SELECT id,presentation,raw FROM occurrences WHERE presentation IS NOT NULL "
                "ORDER BY presentation COLLATE BINARY"):
            row=json.loads(raw)
            if (oid!=row["id"] or name!=row["presentation"]
                    or name!=f'r/{oid}/{kind(bytes.fromhex(row["path_hex"]))}'):
                raise ValueError("Noncanonical presentation path")
            identity=occurrence_identity(row["archive_sha256"],row["member_ordinal"])
            is_text=name.endswith(("/page.html","/style.css"))
            entry(name,identity,None if is_text else pin(row["sha256"]),
                  None if is_text else natural(row["size"]),is_text)
    # Each expected path was checked above; exact counts and the fixed shape
    # therefore exclude all additional files or directories without sets.
    actual_files=actual_dirs=0
    with scandir(site) as entries:
        for item in entries:
            if item.is_symlink():
                raise ValueError("Symlink in presentation site")
            if item.name in ("index.html","missing.html") and item.is_file(follow_symlinks=False):
                actual_files+=1
            elif item.name=="r" and item.is_dir(follow_symlinks=False) and count>2:
                with scandir(item.path) as groups:
                    for group in groups:
                        if group.is_symlink():
                            raise ValueError("Symlink in presentation site")
                        if not group.is_dir(follow_symlinks=False):
                            raise ValueError("Unexpected presentation site entry")
                        actual_dirs+=1
                        if actual_dirs>count-2:
                            raise ValueError("Unexpected presentation site entry")
                        with scandir(group.path) as members:
                            children=0
                            for member in members:
                                if member.is_symlink():
                                    raise ValueError("Symlink in presentation site")
                                if not member.is_file(follow_symlinks=False):
                                    raise ValueError("Unexpected presentation site entry")
                                children+=1
                                actual_files+=1
                                if children>1 or actual_files>count:
                                    raise ValueError("Unexpected presentation site entry")
                            if children!=1:
                                raise ValueError("Unexpected presentation site entry")
            else:
                raise ValueError("Unexpected presentation site entry")
    if actual_files!=count or actual_dirs!=count-2:
        raise ValueError("Presentation site membership mismatch")
    if file_digest(manifest)!=manifest_pin:
        raise ValueError("Presentation manifest changed during capture")
    write(b'],"manifest_sha256":'+packed(manifest_pin).encode("ascii")+
          b',"protocol":1,"total_bytes":'+str(total).encode("ascii")+b'}\n')
    return dict(inventory_sha256=inventory_hash.hexdigest(),files=count,total_bytes=total,
                inventory_bytes=inventory_bytes,text_pins=text_pins)


def seal_presentation_inventory(reconstruction, catalogue_directory, output, *,
                                expected_manifest_sha256, expected_catalogue_sha256):
    """Create a new inventory only; retain its returned SHA-256 independently."""
    from tempfile import TemporaryDirectory
    root,catalogue,output=(Path(p).resolve() for p in
                           (reconstruction,catalogue_directory,output))
    if any(output==p or output in p.parents or p in output.parents
           for p in (root,catalogue)):
        raise ValueError("Presentation inventory output must be separate")
    if output.exists():
        raise FileExistsError(output)
    with TemporaryDirectory(prefix=".inventory-",dir=output.parent) as tmp:
        stage=Path(tmp)/"inventory"
        stage.mkdir(mode=0o700)
        inventory=stage/"inventory.json"
        with inventory.open("xb") as stream:
            snapshot=_presentation_snapshot(root,catalogue,
                expected_manifest_sha256=expected_manifest_sha256,
                expected_catalogue_sha256=expected_catalogue_sha256,emit=stream.write)
        inventory.chmod(0o400)
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
    return {key:snapshot[key] for key in ("inventory_sha256","files","total_bytes")}


def _read_pinned_inventory(inventory_directory, expected_inventory_sha256):
    """Verify inventory digest and length without retaining the encoded bytes."""
    expected=pin(expected_inventory_sha256)
    directory=Path(inventory_directory)
    inventory=directory/"inventory.json"
    if directory.is_symlink() or inventory.is_symlink() or not inventory.is_file():
        raise ValueError("Invalid presentation inventory")
    try:
        size,actual=_bounded_file_digest(inventory,MAX_PRESENTATION_INVENTORY,
                                         "Presentation inventory byte budget exceeded")
    except CandidateLimit as exc:
        raise ValueError("Presentation inventory seal mismatch") from exc
    if actual!=expected:
        raise ValueError("Presentation inventory seal mismatch")
    return size


def verify_presentation_inventory(reconstruction, catalogue_directory, inventory_directory, *,
                                  expected_manifest_sha256, expected_catalogue_sha256,
                                  expected_inventory_sha256):
    """Verify independent seal AND current site; return renderer text pins.

    Canonical v1 serialization is hashed incrementally and compared against
    the independently pinned inventory digest and length. No caller bypass.
    """
    size=_read_pinned_inventory(inventory_directory,expected_inventory_sha256)
    snapshot=_presentation_snapshot(reconstruction,catalogue_directory,
        expected_manifest_sha256=expected_manifest_sha256,
        expected_catalogue_sha256=expected_catalogue_sha256)
    if (snapshot["inventory_sha256"]!=expected_inventory_sha256
            or snapshot["inventory_bytes"]!=size):
        raise ValueError("Presentation inventory content mismatch")
    return snapshot["text_pins"]


def verify_retained_reparse(reconstruction, catalogue_directory, dependency_directory,
                            inventory_directory, *, expected_manifest_sha256,
                            expected_catalogue_sha256, expected_dependency_sha256,
                            expected_inventory_sha256):
    """Reparse every retained text payload against independently pinned inputs.

    Independent of stored observations and selective dirty-page decisions,
    but deliberately shares the canonical parser/resolver implementation.
    Completeness is relative to that parser, not arbitrary browser behaviour.
    Synthetic limits and trusted quiescent filesystem assumptions apply.
    """
    report, _ = _verified_retained_reparse(reconstruction, catalogue_directory,
        dependency_directory, inventory_directory,
        expected_manifest_sha256=expected_manifest_sha256,
        expected_catalogue_sha256=expected_catalogue_sha256,
        expected_dependency_sha256=expected_dependency_sha256,
        expected_inventory_sha256=expected_inventory_sha256)
    return report


def _verified_retained_reparse(reconstruction, catalogue_directory, dependency_directory,
                               inventory_directory, *, expected_manifest_sha256,
                               expected_catalogue_sha256, expected_dependency_sha256,
                               expected_inventory_sha256):
    """Return report AND freshly verified text pins for the same operation.

    No caller-supplied pins or reusable verification cache. Each invocation
    independently verifies the inventory and reparses the original payloads.
    The private caller may consume the pins under the existing trusted,
    quiescent single-writer assumption; never carry them across operations.
    """
    root = Path(reconstruction).resolve()
    verification = dict(expected_manifest_sha256=expected_manifest_sha256,
                        expected_catalogue_sha256=expected_catalogue_sha256)
    pins = verify_presentation_inventory(root, catalogue_directory, inventory_directory,
                        **verification, expected_inventory_sha256=expected_inventory_sha256)
    sources = references = probes_count = input_bytes = output_bytes = 0
    missing_count = affine_count = 0
    counts = Counter()
    directory_pages=0
    # Accumulate only the expected digest/length of the global missing report.
    # Independently reconstruct each entry in parser order below.
    missing_hash=sha256()
    missing_bytes=0
    def missing_chunk(data):
        nonlocal missing_bytes
        missing_bytes+=len(data)
        if missing_bytes>MAX_GLOBAL_REPORT_BYTES:
            raise CandidateLimit("Reparse missing report byte budget exceeded")
        missing_hash.update(data)
    missing_chunk((page("Missing resources","")[:-len("</body></html>")] +
        '<h1>Missing or unavailable references</h1><p><a href="index.html">Directory</a>. No live fallback.</p><ol>').encode("utf-8"))
    with CatalogueQueries(catalogue_directory,
                          expected_manifest_sha256=expected_manifest_sha256,
                          expected_database_sha256=expected_catalogue_sha256) as catalogue, \
         DependencyQueries(dependency_directory, **verification,
                           expected_database_sha256=expected_dependency_sha256) as deps:
        ref_rows = iter(deps.reference_rows())
        missing_rows = iter(catalogue.db.execute("SELECT raw FROM missing ORDER BY id"))
        affine_rows = iter(catalogue.db.execute("SELECT raw FROM affine ORDER BY seq"))
        def compare_audit(rows, expected, label):
            actual = next(rows, None)
            if actual is None or json.loads(actual[0]) != expected:
                raise ValueError("Retained " + label + " audit mismatch")

        def verify_bytes(name, data, digest=None):
            nonlocal output_bytes
            output_bytes += len(data)
            if len(data) > MAX_REGEN_DOCUMENT or output_bytes > MAX_REGEN_BYTES:
                raise CandidateLimit("Reparse output byte budget exceeded")
            if digest is None:
                # Reports have already been checked against the independent seal.
                with (root / "site" / name).open("rb") as stream:
                    actual = stream.read(len(data) + 1)
                if actual != data:
                    raise ValueError("Retained global presentation mismatch")
            elif sha256(data).hexdigest() != digest:
                raise ValueError("Retained derived presentation mismatch")

        for (raw,) in catalogue.db.execute(
                "SELECT raw FROM occurrences WHERE presentation IS NOT NULL ORDER BY id"):
            row = json.loads(raw)
            name = row["presentation"]
            if not name.endswith(("/page.html", "/style.css")):
                continue  # Static presentation bytes were verified by the inventory.
            sources += 1
            if sources > _capacity_limit("MAX_DEPENDENCY_SOURCES", MAX_DEPENDENCY_SOURCES):
                raise CandidateLimit("Reparse source budget exceeded")
            identity = occurrence_identity(row["archive_sha256"], row["member_ordinal"])
            css = name.endswith("/style.css")
            digest, size = pin(row["sha256"]), natural(row["size"])
            skipped = bool(row.get("presentation_skipped") or size > MAX_TEXT)
            if skipped and (row.get("presentation_skipped")!="text size limit" or size<=MAX_TEXT):
                raise ValueError("Retained skipped text metadata mismatch")
            rel = Path("payloads") / "sha256" / digest[:2] / digest
            if row["payload"] != rel.as_posix():
                raise ValueError("Noncanonical retained payload path")
            obj = root / rel
            if any((root / p).is_symlink() for p in (rel, *rel.parents) if p != Path(".")) or not obj.is_file():
                raise ValueError("Invalid retained payload file")
            if input_bytes + size > MAX_REGEN_BYTES or (not skipped and size > MAX_REGEN_DOCUMENT):
                raise CandidateLimit("Reparse input byte budget exceeded")
            if skipped:
                if obj.stat().st_size!=size or file_digest(obj)!=digest:
                    raise ValueError("Retained skipped payload fixity mismatch")
                input_bytes += size
                coverage = deps.db.execute("SELECT payload,kind,coverage,charset,references_count "
                    "FROM sources WHERE identity=?", (identity,)).fetchone()
                if coverage != (digest, "css" if css else "html", "skipped-text-limit", None, 0):
                    raise ValueError("Retained skipped source observation mismatch")
                verify_bytes(name,page("Preserved, not rendered",
                    "<p>Text exceeds pilot rendering limit.</p>").encode("utf-8"),pins[identity])
                continue
            with obj.open("rb") as stream:
                data = stream.read(size + 1)
            if len(data) != size or sha256(data).hexdigest() != digest:
                raise ValueError("Retained payload fixity mismatch")
            input_bytes += size
            text, encoding, confidence, declared = decode_text(data, row["host"], css)
            if (encoding, confidence, declared) != (row.get("charset"), row.get("charset_confidence"),
                                                     row.get("declared_charset")):
                raise ValueError("Retained decoded source metadata mismatch")
            base = row["url"]
            if not css:
                finder = BaseFinder(); finder.feed(text); finder.close()
                if finder.base:
                    try:
                        base = urljoin(base, finder.base)
                    except ValueError:
                        pass
                directory_pages+=1
            ordinal = 0
            def rewrite(ref, role):
                nonlocal ordinal, references, probes_count, missing_count, affine_count
                ref = ref.strip()
                ordinal += 1
                references += 1
                if references > _capacity_limit("MAX_DEPENDENCY_REFERENCES", MAX_DEPENDENCY_REFERENCES):
                    raise CandidateLimit("Reparse reference budget exceeded")
                if ref.startswith("#"):
                    url, status, probes = ref, "local-fragment", None
                    outcome = dict(tier=status, method=status, selected_identity=None,
                                   selected_sha256=None, cross_archive_only=False)
                else:
                    try:
                        url = urljoin(base, ref)
                    except (ValueError, UnicodeError) as exc:
                        raise ValueError("Unclassified reference requires review") from exc
                    probes = reference_probes(url, encoding)
                    status = "indexed" if probes is not None else "unclassified"
                    outcome = _observed_resolution_with_probes(catalogue,
                        dict(target=url, charset=encoding, source_identity=identity), probes)
                event = dict(event="reference", source_identity=identity, ordinal=ordinal,
                             ref=ref, target=url, role=role, charset=encoding, **outcome)
                actual = next(ref_rows, None)
                if actual is None or actual[:4] != (references, identity, ordinal, status) or json.loads(actual[4]) != event:
                    raise ValueError("Retained reference observation mismatch")
                if probes is not None:
                    for mode, keys in enumerate(probes):
                        for host, path in keys:
                            probes_count += 1
                            if not deps.has_probe(mode,host,path,references):
                                raise ValueError("Retained reference probe mismatch")
                if status == "local-fragment":
                    return ref
                method = outcome["method"]
                counts[method] += 1
                if outcome["cross_archive_only"]:
                    counts["cross-archive-only"] += 1
                if outcome["selected_identity"] is not None:
                    target = catalogue.source_member(outcome["selected_identity"])
                    if target is None or target["sha256"] != outcome["selected_sha256"]:
                        raise ValueError("Retained selected member mismatch")
                    if method.startswith("same-source-"):
                        affine_count += 1
                        compare_audit(affine_rows, dict(source_id=row["id"], target_id=target["id"],
                            target=url, role=role, method=method, ref=ref), "affinity")
                    fragment = urlsplit(url).fragment
                    return posixpath.relpath(target["presentation"], posixpath.dirname(name)) + (
                        "#" + fragment if fragment else "")
                missing_count += 1
                compare_audit(missing_rows, dict(id=missing_count, source=row["url"], source_id=row["id"],
                    source_archive_sha256=row["archive_sha256"], target=url, role=role, reason=method,
                    ref=ref), "missing")
                missing_chunk(('<li id="m%d">%s - %s (%s)</li>' %
                               (missing_count, escape(row["url"]), escape(url), escape(role))).encode("utf-8","replace"))
                return "../../missing.html#m" + str(missing_count) if role == "href" else "../../not-captured"

            if css:
                text = re.sub(r'^\s*@charset\s+["\'][^"\']+["\']\s*;', "", text, flags=re.I)
                result = '@charset "UTF-8";\n' + rewrite_css(text, rewrite)
            else:
                parser = Presentation(rewrite); parser.feed(text); parser.close()
                result = re.sub(r"(<head\b[^>]*>)", r'\1<meta charset="utf-8">',
                                "".join(parser.out), count=1, flags=re.I)
            coverage = deps.db.execute("SELECT payload,kind,coverage,charset,references_count "
                                       "FROM sources WHERE identity=?", (identity,)).fetchone()
            if coverage != (digest, "css" if css else "html", "parser-complete", encoding, ordinal):
                raise ValueError("Retained source observation mismatch")
            verify_bytes(name, result.encode("utf-8", "replace"), pins[identity])
        if any(next(rows, None) is not None for rows in (ref_rows, missing_rows, affine_rows)):
            raise ValueError("Unexpected trailing retained observation or audit rows")
        if (deps.db.execute("SELECT COUNT(*) FROM sources").fetchone()[0] != sources
                or deps.probe_count() != probes_count
                or sources != len(pins)):
            raise ValueError("Retained observation membership mismatch")
        raw_counts = catalogue.db.execute("SELECT raw FROM metadata WHERE key='resolution_counts'").fetchone()
        if raw_counts is None or json.loads(raw_counts[0]) != dict(counts):
            raise ValueError("Retained resolution counts mismatch")
        # Derive the expected directory from pinned rows after independently
        # checking the original text payloads and observed source coverage.
        directory_hash=sha256()
        directory_bytes=0
        for chunk in _directory_report_chunks(catalogue.db,directory_pages):
            directory_bytes+=len(chunk)
            if directory_bytes>MAX_GLOBAL_REPORT_BYTES:
                raise CandidateLimit("Reparse directory report byte budget exceeded")
            directory_hash.update(chunk)
        output_bytes+=directory_bytes
        if output_bytes>MAX_REGEN_BYTES:
            raise CandidateLimit("Reparse output byte budget exceeded")
        directory=root/"site"/"index.html"
        if directory.stat().st_size!=directory_bytes or file_digest(directory)!=directory_hash.hexdigest():
            raise ValueError("Retained global presentation mismatch")
        missing_chunk(b"</ol></body></html>")
        output_bytes+=missing_bytes
        if output_bytes>MAX_REGEN_BYTES:
            raise CandidateLimit("Reparse output byte budget exceeded")
        report=root/"site"/"missing.html"
        if report.stat().st_size!=missing_bytes or file_digest(report)!=missing_hash.hexdigest():
            raise ValueError("Retained global presentation mismatch")
    return (dict(sources=sources, references=references, probes=probes_count,
                 missing=missing_count, source_affine=affine_count, resolution_counts=dict(counts),
                 text_payload_bytes=input_bytes, derived_bytes=output_bytes), pins)


def renew_dependency_store(reconstruction, catalogue_directory, inventory_directory,
                           output, *, expected_manifest_sha256, expected_catalogue_sha256,
                           expected_inventory_sha256, storage_version=1):
    """Generate a fresh dependency store from the expanded original payloads.

    Does not consume retained observations, selective projections or clean
    reconstruction inputs. Reopen with the independent semantic verifier
    before returning the new pin. Synthetic, trusted single-writer scratch;
    publication durability is a separate gate.
    """
    _dependency_storage_schema(storage_version)
    from tempfile import TemporaryDirectory
    root, catalogue, inventory, output = (Path(p).resolve() for p in
        (reconstruction, catalogue_directory, inventory_directory, output))
    if any(output == p or output in p.parents or p in output.parents
           for p in (root, catalogue, inventory)):
        raise ValueError("Dependency renewal output must be separate")
    if output.exists():
        raise FileExistsError(output)
    binding = dict(expected_manifest_sha256=expected_manifest_sha256,
                   expected_catalogue_sha256=expected_catalogue_sha256)
    # Cheap early seal check. The fresh, complete site inventory scan and
    # independent reparse still occur after candidate construction, before
    # the temporary directory can be renamed into the accepted output.
    # Invalid current site bytes may cost scratch work, never acceptance.
    _read_pinned_inventory(inventory, expected_inventory_sha256)

    def observations(events):
        sources = references = payload_bytes = event_bytes = 0
        with CatalogueQueries(catalogue, expected_manifest_sha256=expected_manifest_sha256,
                              expected_database_sha256=expected_catalogue_sha256) as q:
            for (raw,) in q.db.execute(
                    "SELECT raw FROM occurrences WHERE presentation IS NOT NULL ORDER BY id"):
                row = json.loads(raw)
                name = row["presentation"]
                if not name.endswith(("/page.html", "/style.css")):
                    continue
                sources += 1
                if sources > _capacity_limit("MAX_DEPENDENCY_SOURCES", MAX_DEPENDENCY_SOURCES):
                    raise CandidateLimit("Renewal source budget exceeded")
                css = name.endswith("/style.css")
                identity = occurrence_identity(row["archive_sha256"], row["member_ordinal"])
                digest, size = pin(row["sha256"]), natural(row["size"])
                skipped = bool(row.get("presentation_skipped") or size > MAX_TEXT)
                if skipped and (row.get("presentation_skipped")!="text size limit" or size<=MAX_TEXT):
                    raise ValueError("Renewal skipped text metadata mismatch")
                payload_bytes += size
                if (not skipped and size > MAX_REGEN_DOCUMENT) or payload_bytes > MAX_REGEN_BYTES:
                    raise CandidateLimit("Renewal payload budget exceeded")
                rel = Path("payloads") / "sha256" / digest[:2] / digest
                obj = root / rel
                if (row["payload"] != rel.as_posix()
                        or any((root / p).is_symlink() for p in (rel, *rel.parents)
                               if p != Path(".")) or not obj.is_file()):
                    raise ValueError("Invalid renewal payload path")
                if skipped:
                    if obj.stat().st_size!=size or file_digest(obj)!=digest:
                        raise ValueError("Renewal skipped payload fixity mismatch")
                    yield dict(event="source-start",source_identity=identity,
                               payload_sha256=digest,kind="css" if css else "html")
                    yield dict(event="source-end",source_identity=identity,
                               coverage="skipped-text-limit",references=0,charset=None)
                    continue
                with obj.open("rb") as stream:
                    data = stream.read(size + 1)
                if len(data) != size or sha256(data).hexdigest() != digest:
                    raise ValueError("Renewal payload fixity mismatch")
                text, encoding, confidence, declared = decode_text(data, row["host"], css)
                if (encoding, confidence, declared) != (row.get("charset"),
                        row.get("charset_confidence"), row.get("declared_charset")):
                    raise ValueError("Renewal decoded source metadata mismatch")
                base = row["url"]
                if not css:
                    finder = BaseFinder(); finder.feed(text); finder.close()
                    if finder.base:
                        try:
                            base = urljoin(base, finder.base)
                        except ValueError:
                            pass
                yield dict(event="source-start", source_identity=identity,
                           payload_sha256=digest, kind="css" if css else "html")
                # Parser callbacks cannot yield; spool one source on disk
                # and enforce existing event and aggregate limits as well.
                events.reset()
                def observe(ref, role):
                    nonlocal references, event_bytes
                    ref = ref.strip()
                    if ref.startswith("#"):
                        url = ref
                        outcome = dict(tier="local-fragment", method="local-fragment",
                                       selected_identity=None, selected_sha256=None,
                                       cross_archive_only=False)
                    else:
                        try:
                            url = urljoin(base, ref)
                        except (ValueError, UnicodeError) as exc:
                            raise ValueError("Unclassified renewal reference requires review") from exc
                        outcome = observed_resolution(q, dict(target=url, charset=encoding,
                                                              source_identity=identity))
                    references += 1
                    if references > _capacity_limit("MAX_DEPENDENCY_REFERENCES", MAX_DEPENDENCY_REFERENCES):
                        raise CandidateLimit("Renewal reference budget exceeded")
                    event = dict(event="reference", source_identity=identity,
                                 ordinal=len(events)+1, ref=ref, target=url, role=role,
                                 charset=encoding, **outcome)
                    length = len(packed(event))
                    event_bytes += length
                    if length > MAX_DEPENDENCY_EVENT or event_bytes > MAX_DEPENDENCY_INPUT:
                        raise CandidateLimit("Renewal observation byte budget exceeded")
                    events.append(event)
                    return ref  # No derived bytes are published by this pass.
                if css:
                    text = re.sub(r'^\s*@charset\s+["\'][^"\']+["\']\s*;', "", text, flags=re.I)
                    rewrite_css(text, observe)
                else:
                    parser = Presentation(observe); parser.feed(text); parser.close()
                yield from events
                yield dict(event="source-end", source_identity=identity,
                           coverage="parser-complete", references=len(events), charset=encoding)
        yield dict(event="build-end", protocol=DEPENDENCY_VERSION,
                   sources=sources, references=references)

    # Keep the candidate private to this operation until the semantic check
    # passes. An exception must not leave a completed store at output.
    with TemporaryDirectory(prefix=".dependency-renewal-", dir=output.parent) as tmp:
        staged = Path(tmp) / "dependencies"
        from tempfile import TemporaryFile
        with TemporaryFile(mode="w+b",dir=tmp) as spool, closing(
                observations(_SourceSpool(spool))) as events:
            receipt = build_dependency_store(events, catalogue, staged, storage_version=storage_version, **binding)
        verification = verify_retained_reparse(root, catalogue, staged, inventory, **binding,
            expected_inventory_sha256=expected_inventory_sha256,
            expected_dependency_sha256=receipt["database_sha256"])
        if output.exists():
            raise FileExistsError(output)
        staged.rename(output)
    return dict(receipt, verification=verification)


# Synthetic-only independent TAR append extraction. No expanded clean build,
# retained payload copying, catalogue mutation, or site publication.
MAX_APPEND_ARCHIVES = 8
MAX_APPEND_ARCHIVE_BYTES = 128 * 1024**2
MAX_APPEND_PAYLOAD_BYTES = 128 * 1024**2
MAX_APPEND_STREAM_BYTES = 256 * 1024**2
MAX_APPEND_PACKET_BYTES = 16 * 1024**2


def _zip_append_projection(member, archive_pin, oid, ordinal):
    """Validate preserved ZIP header evidence and project common occurrence fields.

    ZIP timestamps are DOS local fields, not a fabricated Unix mtime. The
    regular/directory type byte is a common catalogue projection, not a TAR
    header claim. Keep the exact ZIP headers and raw names separately.
    """
    import base64
    import struct
    import stat
    from .zip_stream import _name, LOCAL, CENTRAL, MAX_NAME
    from .source_inventory import raw_key
    def decode(value):
        data=base64.b64decode(value,validate=True)
        if raw_key(data)!=value:
            raise ValueError("Noncanonical ZIP header evidence")
        return data
    if set(member)!={"ordinal","header_offset","data_offset","path_b64","local_header_b64",
            "type","size","compressed_size","flags","method","dos_time","dos_date","crc32",
            "sha256","central_ordinal","central_header_b64","creator_version",
            "external_attributes","internal_attributes","comment_b64"}:
        raise ValueError("Unexpected ZIP member evidence")
    raw=decode(member["path_b64"])
    local=decode(member["local_header_b64"])
    central=decode(member["central_header_b64"])
    comment=decode(member["comment_b64"])
    if len(local)<30 or len(central)<46:
        raise ValueError("Truncated ZIP header evidence")
    sig,need,flags,method,tm,date,crc,cs,us,nl,el=struct.unpack("<4s5H3I2H",local[:30])
    c=struct.unpack("<4s6H3I5H2I",central[:46])
    _,made,cneed,cflags,cmethod,ctm,cdate,ccrc,ccs,cus,cnl,cel,cl,disk,internal,external,offset=c
    directory=_name(raw,flags)
    host=made>>8
    file_kind=stat.S_IFMT(external>>16) if host==3 else 0
    if (sig!=LOCAL or c[0]!=CENTRAL or el or cel or disk or need not in (10,20)
            or method not in (0,8) or flags & ~(0x800 | (6 if method==8 else 0))
            or (method==8 and need<20) or (method==0 and cs!=us)
            or not 1<=nl<=MAX_NAME or nl!=len(raw) or cnl!=nl
            or cl!=len(comment) or local[30:]!=raw or central[46:]!=raw+comment
            or (need,flags,method,tm,date,crc,cs,us)!=(cneed,cflags,cmethod,ctm,cdate,ccrc,ccs,cus)
            or host not in (0,3) or file_kind not in (0,stat.S_IFDIR if directory else stat.S_IFREG)
            or external & 8 or (external & 16 and not directory) or (directory and us)
            or natural(member["ordinal"])!=ordinal or natural(member["header_offset"])!=offset
            or natural(member["data_offset"])!=offset+len(local)
            or natural(member["compressed_size"])!=cs or natural(member["size"])!=us
            or member["flags"]!=flags or member["method"]!=method
            or member["dos_time"]!=tm or member["dos_date"]!=date or member["crc32"]!=f"{crc:08x}"
            or member["creator_version"]!=made or member["external_attributes"]!=external
            or member["internal_attributes"]!=internal
            or member["type"]!=("directory" if directory else "file")):
        raise ValueError("ZIP header evidence mismatch")
    if directory:
        if member["sha256"] is not None:
            raise ValueError("ZIP directory has payload digest")
    else:
        pin(member["sha256"])
    natural(member["central_ordinal"])
    return dict(id=oid,archive_sha256=archive_pin,member_ordinal=ordinal,
                name=raw.decode("utf-8","surrogateescape"),name_hex=raw.hex(),
                type_hex="35" if directory else "30",size=us,mtime=None,
                offset=offset,offset_data=offset+len(local),zip_member=member)


def _verify_zip_layout(archive, members):
    """Check the complete local/central/EOCD metadata layout without source reads."""
    import base64
    import struct
    from .source_inventory import raw_key
    from .zip_stream import END
    offset=0
    for member in members:
        if member["header_offset"]!=offset:
            raise ValueError("ZIP local extent mismatch")
        offset=member["data_offset"]+member["compressed_size"]
    central_start=offset
    ordered=sorted(members,key=lambda m:m["central_ordinal"])
    if [m["central_ordinal"] for m in ordered]!=list(range(len(members))):
        raise ValueError("ZIP central order mismatch")
    for member in ordered:
        offset+=len(base64.b64decode(member["central_header_b64"],validate=True))
    central_size=offset-central_start
    encoded=archive["zip_end_header_b64"]
    end=base64.b64decode(encoded,validate=True)
    if raw_key(end)!=encoded or len(end)<22:
        raise ValueError("Invalid ZIP end evidence")
    sig,disk,cd_disk,disk_count,count,cd_size,cd_offset,cl=struct.unpack("<4s4H2IH",end[:22])
    if (sig!=END or disk or cd_disk or count!=disk_count or count!=len(members)
            or cd_size!=central_size or cd_offset!=central_start or len(end)!=22+cl
            or offset+len(end)!=archive["archive_bytes"]
            or archive["zip_stream_bytes"]!=archive["archive_bytes"]):
        raise ValueError("ZIP end directory evidence mismatch")


# Deliberately narrower than the historical 7z decoder trials. The existing
# preflight accepts synthetic evidence only. Do not use this for real archives.
def _sevenzip_plain_evidence(archive):
    """Reparse retained plain-header bytes and check their exact extent/CRCs."""
    import base64
    import struct
    import zlib
    from .source_inventory import raw_key
    from .sevenzip_preflight import MAGIC, MAX_HEADER
    from .sevenzip_header import _Header, _streams, _files, MAX_PAYLOAD
    def decode(key):
        value=archive[key]
        raw=base64.b64decode(value,validate=True)
        if raw_key(raw)!=value:
            raise ValueError("Noncanonical 7z header evidence")
        return raw
    signature=decode("sevenzip_signature_b64")
    header=decode("sevenzip_plain_header_b64")
    if len(signature)!=32 or signature[:8]!=MAGIC+b"\x00\x04" or not 0<len(header)<=MAX_HEADER:
        raise ValueError("Invalid 7z header evidence")
    start_crc,offset,size,crc=struct.unpack("<IQQI",signature[8:])
    if (zlib.crc32(signature[12:])!=start_crc or len(header)!=size
            or zlib.crc32(header)!=crc or 32+offset+size!=archive["archive_bytes"]
            or archive["sevenzip_stream_bytes"]!=archive["archive_bytes"]):
        raise ValueError("7z header extent or CRC mismatch")
    h=_Header(header)
    h.expect(1)
    tag=h.byte()
    folders,streams=[],[]
    if tag==4:
        folders,streams=_streams(h,MAX_PAYLOAD)
        tag=h.byte()
    if tag!=5:
        raise ValueError("Expected plain 7z FilesInfo")
    members=_files(h,streams)
    h.expect(0);h.done()
    end=32
    for folder in folders:
        if folder["packed_offset"]!=end:
            raise ValueError("7z packed extent mismatch")
        end+=folder["packed_size"]
    if end!=32+offset or len(members)!=archive["entries"]:
        raise ValueError("7z archive layout mismatch")
    for member in members:
        if member["kind"]=="stream" and member["crc32"] is None:
            raise ValueError("7z member CRC required")
    return folders,members


def _sevenzip_append_projection(member, archive_pin, oid, ordinal):
    """Preserve raw UTF-16 and filetimes; project only safe, valid UTF-8 names."""
    import stat
    from .source_inventory import components
    raw=bytes.fromhex(member["raw_utf16le_hex"])
    if not member["valid_utf16"]:
        raise ValueError("Invalid 7z UTF-16 name requires review")
    name=raw.decode("utf-16le","strict")
    encoded=name.encode("utf-8")
    if b"\\" in encoded or encoded.startswith(b"/") or re.match(rb"[A-Za-z]:",encoded):
        raise ValueError("Unsafe 7z member name")
    components(encoded)
    directory=member["kind"]=="directory"
    if member["kind"] not in ("stream","empty_file","directory"):
        raise ValueError("Unsupported 7z member kind")
    attributes=member["attributes"]
    if attributes is not None:
        # Reject reparse points and nonregular Unix modes. Preserve exact
        # attributes, not an inferred filesystem link or special file.
        mode=stat.S_IFMT(attributes>>16)
        if (attributes & 0x400 or mode not in (0,stat.S_IFDIR if directory else stat.S_IFREG)
                or (attributes & 16 and not directory)):
            raise ValueError("Unsupported 7z member attributes")
    if natural(member["ordinal"])!=ordinal or (directory and member["size"]!=0):
        raise ValueError("Invalid 7z member ordinal or size")
    return dict(id=oid,archive_sha256=archive_pin,member_ordinal=ordinal,
                name=name,name_hex=encoded.hex(),type_hex="35" if directory else "30",
                size=natural(member["size"]),mtime=None,sevenzip_member=member)


def _sevenzip_synthetic_append(source, expected, size, member_limit, payload_limit):
    """Pinned single-volume, plain-header Copy/LZMA2 synthetic decoder.

    Bounded immutable input, exact EOS and size, packed/folder CRC when
    supplied, mandatory per-stream CRC. No native decoder or real-data gate.
    """
    import lzma
    import zlib
    from .source_inventory import raw_key
    from .sevenzip_virtual import open_virtual_7z
    from .sevenzip_header import read_header_identity, _read, MAX_PAYLOAD
    from .tar_stream import MAX_STREAM
    if not 32<=size<=MAX_STREAM or member_limit<=0 or payload_limit<0:
        raise CandidateLimit("7z synthetic input budget exceeded")
    with source.open("rb") as inp:
        blob=inp.read(size+1)
    if len(blob)!=size or sha256(blob).hexdigest()!=expected:
        raise ValueError("7z immutable source pin mismatch")
    path=raw_key(b"append.7z")
    claim=packed(dict(version=1,dataset_role="original",collection_id="append-fixture",
        evidence=[dict(id="synthetic",kind="synthetic",sha256=expected)],
        archives=[dict(id="7z",format="7z",expected_count=1,evidence_id="synthetic",
            volumes=[dict(path_b64=path,ordinal=0,size=size,sha256=expected,md5=None,
                          evidence_id="synthetic")])])).encode("ascii")
    cursor,report=open_virtual_7z(claim,{path:blob},
        manifest_sha256=sha256(claim).hexdigest(),archive_id="7z")
    with cursor:
        if report["next_header"]["kind_hint"]!="plain_header":
            raise ValueError("Synthetic append requires plain 7z header")
        metadata=read_header_identity(cursor,report,max_payload_bytes=max(1,min(MAX_PAYLOAD,payload_limit)))
        members=metadata["members"]
        if len(members)>member_limit or sum(m["size"] for m in members)>payload_limit:
            raise CandidateLimit("7z synthetic member or payload budget exceeded")
        extra=dict(sevenzip_signature_b64=report["signature_header_b64"],
                   sevenzip_plain_header_b64=raw_key(_read(cursor,
                       report["next_header"]["offset"],report["next_header"]["size"])))
        folders,independent_members=_sevenzip_plain_evidence(dict(extra,
            archive_bytes=size,sevenzip_stream_bytes=size,entries=len(members)))
        if folders!=metadata["folders"] or independent_members!=members:
            raise ValueError("7z header reparse mismatch")
        data={}
        for index,folder in enumerate(folders):
            compressed=_read(cursor,folder["packed_offset"],folder["packed_size"])
            if folder["packed_crc32"] is not None and zlib.crc32(compressed)!=folder["packed_crc32"]:
                raise ValueError("7z packed CRC mismatch")
            if folder["method"]=="copy":
                plain=compressed
            else:
                decoder=lzma.LZMADecompressor(format=lzma.FORMAT_RAW,
                    filters=[dict(id=lzma.FILTER_LZMA2,dict_size=folder["dictionary"])])
                try:
                    plain=decoder.decompress(compressed,max_length=folder["unpack_size"]+1)
                except lzma.LZMAError as exc:
                    raise ValueError("Invalid 7z LZMA2 payload") from exc
                if not decoder.eof or decoder.unused_data:
                    raise ValueError("Incomplete or trailing 7z payload stream")
            if (len(plain)!=folder["unpack_size"] or (folder["crc32"] is not None
                    and zlib.crc32(plain)!=folder["crc32"])):
                raise ValueError("7z folder size or CRC mismatch")
            offset=0
            group=[m for m in members if m["folder"]==index]
            if len(group)!=folder["substream_count"]:
                raise ValueError("7z substream count mismatch")
            for sub,member in enumerate(group):
                if member["substream"]!=sub:
                    raise ValueError("7z substream order mismatch")
                piece=plain[offset:offset+member["size"]]
                offset+=len(piece)
                if len(piece)!=member["size"] or zlib.crc32(piece)!=member["crc32"]:
                    raise ValueError("7z member CRC mismatch")
                data[member["ordinal"]]=piece
            if offset!=len(plain):
                raise ValueError("7z folder extent mismatch")
        return extra,members,data


def extract_appended_archive_batch(sources, catalogue_directory, output, *,
                               expected_manifest_sha256, expected_catalogue_sha256,
                               allow_synthetic_7z=False):
    """Extract pinned TAR/ZIP32 or explicitly enabled synthetic 7z to a packet.

    Preserve all occurrence metadata and regular payloads, including unindexed
    members. Never materialise archive member names as paths. The packet is
    metadata/payload evidence, not a complete reconstruction or catalogue.
    Trusted quiescent scratch only; discard any incomplete output.
    """
    import bz2
    import gzip
    import lzma
    import shutil
    import tarfile
    import zipfile
    from .international_pilot import Bounded, equal_files, historic_url
    from .source_inventory import raw_key
    from .zip_stream import inventory_zip
    from .tar_stream import MAX_STREAM as ZIP_MAX_STREAM, MAX_MEMBERS as ZIP_MAX_MEMBERS

    manifest_pin, catalogue_pin = pin(expected_manifest_sha256), pin(expected_catalogue_sha256)
    catalogue, output = Path(catalogue_directory).resolve(), Path(output).resolve()
    if output == catalogue or output in catalogue.parents or catalogue in output.parents:
        raise ValueError("Append output must be separate from catalogue")
    if output.exists():
        raise FileExistsError(output)
    inputs, seen = [], set()
    compressed_bytes = 0
    with CatalogueQueries(catalogue, expected_manifest_sha256=manifest_pin,
                          expected_database_sha256=catalogue_pin) as old:
        retained = old.db.execute("SELECT COUNT(*) FROM occurrences").fetchone()[0]
        old_pins = {r[0] for r in old.db.execute("SELECT pin FROM archives")}
    if retained >= MAX_APPEND_MEMBERS:
        raise CandidateLimit("Append member budget exceeded")
    for item in sources:
        if len(inputs) >= MAX_APPEND_ARCHIVES:
            raise CandidateLimit("Append archive count budget exceeded")
        source, expected = item
        expected = pin(expected)
        source = Path(source)
        if source.is_symlink() or not source.is_file():
            raise ValueError("Invalid appended archive")
        source = source.resolve()
        if output == source or source.parent in output.parents or output == source.parent or output in source.parents:
            raise ValueError("Append output must be outside source directories")
        if expected in seen or expected in old_pins:
            raise ValueError("Archive already present in append batch or retained catalogue")
        codecs_by_suffix = {".tar.gz": (gzip.open, "gzip_stream_bytes"),
                            ".tar.bz2": (bz2.open, "bzip2_stream_bytes"),
                            ".tar.xz": (lzma.open, "xz_stream_bytes"),
                            ".zip": (None, "zip_stream_bytes")}
        if allow_synthetic_7z is True:
            codecs_by_suffix[".7z"]=(None,"sevenzip_stream_bytes")
        formats = [v for suffix, v in codecs_by_suffix.items() if source.name.endswith(suffix)]
        if len(formats) != 1:
            raise ValueError("Unsupported appended archive format")
        size = source.stat().st_size
        compressed_bytes += size
        if compressed_bytes > MAX_APPEND_ARCHIVE_BYTES:
            raise CandidateLimit("Append compressed byte budget exceeded")
        if file_digest(source) != expected:
            raise ValueError("Appended archive pin mismatch")
        seen.add(expected)
        inputs.append((source, expected, size, *formats[0]))
    if not inputs:
        raise ValueError("Empty append batch")
    if shutil.disk_usage(output.parent).free < MAX_APPEND_PAYLOAD_BYTES + MAX_APPEND_PACKET_BYTES:
        raise ValueError("Insufficient append scratch capacity")
    output.mkdir(mode=0o700)
    raw = output / "payloads"
    raw.mkdir()
    objects = raw / "sha256"
    objects.mkdir()
    records, archives, stored = [], [], {}
    payload_bytes = stream_bytes = row_bytes = 0
    def store_payload(row, stream_input, expected_digest=None):
        nonlocal payload_bytes
        oid=row["id"]
        name=bytes.fromhex(row["name_hex"])
        payload_bytes += row["size"]
        if row["size"] < 0 or payload_bytes > MAX_APPEND_PAYLOAD_BYTES:
            raise CandidateLimit("Append payload byte budget exceeded")
        incoming = raw / ".incoming"
        h, n = sha256(), 0
        with stream_input as inp, incoming.open("xb") as out:
            while chunk := inp.read(1024 * 1024):
                n += len(chunk)
                if n > row["size"]:
                    raise ValueError("Appended member exceeds declared size")
                h.update(chunk); out.write(chunk)
        if n != row["size"]:
            raise ValueError("Truncated appended member")
        digest = h.hexdigest()
        obj = objects / digest[:2] / digest
        if digest in stored:
            if stored[digest] != n or not equal_files(incoming, obj):
                raise ValueError("Appended duplicate payload mismatch")
            incoming.unlink()
        else:
            obj.parent.mkdir(exist_ok=True)
            if obj.exists():
                raise ValueError("Unexpected appended object")
            incoming.rename(obj)
            obj.chmod(0o400)
            stored[digest] = n
        if expected_digest is not None and digest!=expected_digest:
            raise ValueError("Independent ZIP payload digest mismatch")
        row.update(sha256=digest, payload=obj.relative_to(output).as_posix())
        key = historical_key(name)
        if key:
            host, path = key
            presentation = f"r/{oid}/{kind(path)}"
            row.update(host=host, path_hex=path.hex(), url=historic_url(host, path),
                       presentation=presentation)
            if presentation.endswith(("/page.html", "/style.css")):
                if n > MAX_TEXT:
                    row["presentation_skipped"] = "text size limit"
                else:
                    _, encoding, confidence, declared = decode_text(
                        obj.read_bytes(), host, presentation.endswith("/style.css"))
                    row.update(charset=encoding, charset_confidence=confidence,
                               declared_charset=declared)
    def finish_row(row):
        nonlocal row_bytes
        row_bytes += len(packed(row))
        if row_bytes > MAX_APPEND_PACKET_BYTES:
            raise CandidateLimit("Append metadata byte budget exceeded")
        records.append(row)

    for source, expected, size, opener, stream_key in inputs:
        before_entries, before_payload = len(records), payload_bytes
        archive_extra={}
        if stream_key=="zip_stream_bytes":
            # First pass: existing strict byte-level reader checks local and
            # central headers, raw names, CRC, DEFLATE boundaries and full pin.
            # The claim is a local observation, not publisher provenance.
            claim=packed(dict(version=1,dataset_role="original",collection_id="append",
                evidence=[dict(id="local",kind="local-observation",sha256=expected)],
                archives=[dict(id="zip",format="zip",expected_count=1,evidence_id="local",
                    volumes=[dict(path_b64=raw_key(b"append.zip"),ordinal=0,size=size,
                        sha256=expected,md5=None,evidence_id="local")])])).encode("ascii")
            remaining_members=MAX_APPEND_MEMBERS-retained-len(records)
            if remaining_members<=0:
                raise CandidateLimit("Append member budget exceeded")
            with source.open("rb") as inp:
                observed=inventory_zip(claim,inp,manifest_sha256=sha256(claim).hexdigest(),
                    archive_id="zip",max_archive_bytes=min(ZIP_MAX_STREAM,MAX_APPEND_STREAM_BYTES-stream_bytes),
                    max_members=min(ZIP_MAX_MEMBERS,remaining_members),max_member_bytes=ZIP_MAX_STREAM,
                    max_payload_bytes=min(ZIP_MAX_STREAM,MAX_APPEND_PAYLOAD_BYTES-payload_bytes))
            # Second pass: independent standard-library ZIP extraction by
            # physical header offset, never by name or filesystem path.
            with zipfile.ZipFile(source) as archive:
                by_offset={entry.header_offset:entry for entry in archive.infolist()}
                if len(by_offset)!=len(observed["members"]):
                    raise ValueError("Independent ZIP member count mismatch")
                for ordinal,member in enumerate(observed["members"]):
                    oid=retained+len(records)
                    row=_zip_append_projection(member,expected,oid,ordinal)
                    entry=by_offset.pop(member["header_offset"],None)
                    if (entry is None or entry.file_size!=member["size"]
                            or entry.compress_size!=member["compressed_size"]
                            or entry.compress_type!=member["method"]
                            or entry.CRC!=int(member["crc32"],16)
                            or entry.is_dir()!=(member["type"]=="directory")):
                        raise ValueError("Independent ZIP member mismatch")
                    if member["type"]=="file":
                        store_payload(row,archive.open(entry),member["sha256"])
                    finish_row(row)
                if by_offset:
                    raise ValueError("Unexpected independent ZIP members")
            total_stream=observed["stream_bytes"]
            archive_extra["zip_end_header_b64"]=observed["end_header_b64"]
        elif stream_key=="sevenzip_stream_bytes":
            from io import BytesIO
            if size>MAX_APPEND_STREAM_BYTES-stream_bytes:
                raise CandidateLimit("Append stream byte budget exceeded")
            archive_extra,members,data=_sevenzip_synthetic_append(source,expected,size,
                MAX_APPEND_MEMBERS-retained-len(records),MAX_APPEND_PAYLOAD_BYTES-payload_bytes)
            for ordinal,member in enumerate(members):
                row=_sevenzip_append_projection(member,expected,retained+len(records),ordinal)
                if member["kind"]!="directory":
                    payload=data[ordinal] if member["kind"]=="stream" else b""
                    store_payload(row,BytesIO(payload),sha256(payload).hexdigest())
                finish_row(row)
            total_stream=size
        else:
            with opener(source, "rb") as compressed:
                stream = Bounded(compressed, MAX_APPEND_STREAM_BYTES - stream_bytes)
                with tarfile.open(fileobj=stream, mode="r|", encoding="utf-8",
                                  errors="surrogateescape") as tar:
                    for ordinal, member in enumerate(tar):
                        oid = retained + len(records)
                        if oid >= MAX_APPEND_MEMBERS:
                            raise CandidateLimit("Append member budget exceeded")
                        name = member.name.encode("utf-8", "surrogateescape")
                        row = dict(id=oid, archive_sha256=expected, member_ordinal=ordinal,
                                   name=member.name, name_hex=name.hex(), type_hex=member.type.hex(),
                                   size=member.size, mode=member.mode, uid=member.uid, gid=member.gid,
                                   uname=member.uname, gname=member.gname, mtime=member.mtime,
                                   offset=member.offset, offset_data=member.offset_data,
                                   linkname=member.linkname, pax=member.pax_headers)
                        if member.isfile():
                            store_payload(row,tar.extractfile(member))
                        finish_row(row)
                while stream.read(1024 * 1024):
                    pass
            total_stream=stream.total
        stream_bytes += total_stream
        archives.append(dict(sha256=expected, archive_bytes=size,
                             entries=len(records)-before_entries,
                             regular_payload_bytes=payload_bytes-before_payload,
                             **{stream_key:total_stream},**archive_extra))
    for source, expected, size, _, _ in inputs:
        if source.stat().st_size != size or file_digest(source) != expected:
            raise ValueError("Appended source changed during batch extraction")
    for digest, size in stored.items():
        obj = objects / digest[:2] / digest
        if obj.stat().st_size != size or file_digest(obj) != digest:
            raise ValueError("Appended payload fixity mismatch")
    packet = dict(protocol=1, retained_manifest_sha256=manifest_pin,
                  retained_catalogue_sha256=catalogue_pin, retained_members=retained,
                  archives=archives, records=records, regular_payload_bytes=payload_bytes,
                  stored_payload_bytes=sum(stored.values()))
    data = (packed(packet) + "\n").encode("ascii")
    if len(data) > MAX_APPEND_PACKET_BYTES:
        raise CandidateLimit("Append packet byte budget exceeded")
    marker = output / "append.json"
    with marker.open("xb") as f:
        f.write(data)
    marker.chmod(0o400)
    return dict(packet_sha256=sha256(data).hexdigest(), archives=len(archives),
                members=len(records), distinct_payloads=len(stored),
                regular_payload_bytes=payload_bytes, stored_payload_bytes=sum(stored.values()))


def extract_appended_tar_batch(sources, catalogue_directory, output, **pins):
    """Compatibility entry point for the original TAR-only append API."""
    return extract_appended_archive_batch(sources,catalogue_directory,output,**pins)


def verify_append_packet(packet_directory, catalogue_directory, *,
                         expected_manifest_sha256, expected_catalogue_sha256,
                         expected_packet_sha256):
    """Reopen pinned append evidence, verify all objects and derived metadata.

    Original archive headers are evidence from pinned extraction, not
    independently re-extracted here. ZIP header layout, member metadata
    and payload CRC are additionally checked. No retained payload reads.
    """
    import tarfile
    from os import scandir
    from .international_pilot import historic_url
    root = Path(packet_directory)
    marker = root / "append.json"
    if root.is_symlink() or marker.is_symlink() or not marker.is_file():
        raise ValueError("Invalid append packet")
    with marker.open("rb") as f:
        data = f.read(MAX_APPEND_PACKET_BYTES + 1)
    if len(data) > MAX_APPEND_PACKET_BYTES or sha256(data).hexdigest() != pin(expected_packet_sha256):
        raise ValueError("Append packet seal mismatch")
    packet = json.loads(data, object_pairs_hook=unique_pairs)
    manifest_pin, catalogue_pin = pin(expected_manifest_sha256), pin(expected_catalogue_sha256)
    with CatalogueQueries(catalogue_directory, expected_manifest_sha256=manifest_pin,
                          expected_database_sha256=catalogue_pin) as old:
        retained = old.db.execute("SELECT COUNT(*) FROM occurrences").fetchone()[0]
        seen = {r[0] for r in old.db.execute("SELECT pin FROM archives")}
    if (not isinstance(packet, dict)
            or set(packet) != {"protocol","retained_manifest_sha256","retained_catalogue_sha256",
                              "retained_members","archives","records","regular_payload_bytes","stored_payload_bytes"}
            or type(packet["protocol"]) is not int or packet["protocol"] != 1
            or packet["retained_manifest_sha256"] != manifest_pin
            or packet["retained_catalogue_sha256"] != catalogue_pin
            or natural(packet["retained_members"]) != retained
            or (packed(packet) + "\n").encode("ascii") != data):
        raise ValueError("Append packet binding or canonical form mismatch")
    archives, records = packet["archives"], packet["records"]
    if (not isinstance(archives,list) or not 1 <= len(archives) <= MAX_APPEND_ARCHIVES
            or not isinstance(records,list) or retained + len(records) > MAX_APPEND_MEMBERS):
        raise ValueError("Append packet count budget exceeded")
    objects, position, total, compressed, streams = {}, 0, 0, 0, 0
    base_fields = {"id","archive_sha256","member_ordinal","name","name_hex","type_hex","size",
                   "mode","uid","gid","uname","gname","mtime","offset","offset_data","linkname","pax"}
    for archive in archives:
        digest = pin(archive["sha256"])
        stream_keys = set(archive) & {"gzip_stream_bytes","bzip2_stream_bytes","xz_stream_bytes","zip_stream_bytes","sevenzip_stream_bytes"}
        is_zip="zip_stream_bytes" in stream_keys
        is_7z="sevenzip_stream_bytes" in stream_keys
        extra={"zip_end_header_b64"} if is_zip else (
            {"sevenzip_signature_b64","sevenzip_plain_header_b64"} if is_7z else set())
        if (digest in seen or len(stream_keys) != 1 or
                set(archive) != {"sha256","archive_bytes","entries","regular_payload_bytes"} | stream_keys | extra):
            raise ValueError("Append archive membership mismatch")
        seen.add(digest)
        compressed += natural(archive["archive_bytes"])
        streams += natural(archive[next(iter(stream_keys))])
        if compressed > MAX_APPEND_ARCHIVE_BYTES or streams > MAX_APPEND_STREAM_BYTES:
            raise CandidateLimit("Append archive byte budget exceeded")
        archive_total = 0
        zip_members=[]
        if is_7z:
            import zlib
            from .tar_stream import MAX_STREAM
            if archive["archive_bytes"]>MAX_STREAM or archive["regular_payload_bytes"]>MAX_STREAM:
                raise CandidateLimit("7z packet capacity exceeded")
            folders,sevenzip_members=_sevenzip_plain_evidence(archive)
            folder_crc=[0]*len(folders)
            folder_size=[0]*len(folders)
        for ordinal in range(natural(archive["entries"])):
            if position >= len(records):
                raise ValueError("Append archive member count mismatch")
            row = records[position]
            oid = retained + position
            position += 1
            required=base_fields
            if is_zip:
                projection=_zip_append_projection(row["zip_member"],digest,oid,ordinal)
                if any(row.get(k)!=v for k,v in projection.items()):
                    raise ValueError("ZIP occurrence projection mismatch")
                required=set(projection)
                zip_members.append(row["zip_member"])
            if is_7z:
                member=sevenzip_members[ordinal]
                projection=_sevenzip_append_projection(member,digest,oid,ordinal)
                if any(row.get(k)!=v for k,v in projection.items()):
                    raise ValueError("7z occurrence projection mismatch")
                required=set(projection)
            if (not isinstance(row,dict) or not required <= set(row)
                    or natural(row["id"]) != oid or row["archive_sha256"] != digest
                    or natural(row["member_ordinal"]) != ordinal):
                raise ValueError("Append occurrence identity mismatch")
            name = row["name"].encode("utf-8","surrogateescape")
            typ = bytes.fromhex(row["type_hex"])
            if row["name_hex"] != name.hex() or len(typ) != 1 or typ.hex() != row["type_hex"]:
                raise ValueError("Append raw member metadata mismatch")
            size = natural(row["size"])
            fields = set(required)
            if typ in tarfile.REGULAR_TYPES:
                archive_total += size
                total += size
                if total > MAX_APPEND_PAYLOAD_BYTES:
                    raise CandidateLimit("Append payload byte budget exceeded")
                payload_digest = pin(row["sha256"])
                rel = Path("payloads") / "sha256" / payload_digest[:2] / payload_digest
                if row["payload"] != rel.as_posix():
                    raise ValueError("Append payload path mismatch")
                obj = root / rel
                if (any((root / p).is_symlink() for p in (rel,*rel.parents) if p != Path("."))
                        or not obj.is_file() or obj.stat().st_size != size):
                    raise ValueError("Append payload fixity mismatch")
                if payload_digest not in objects:
                    if file_digest(obj) != payload_digest:
                        raise ValueError("Append payload fixity mismatch")
                    objects[payload_digest] = size
                elif objects[payload_digest] != size:
                    raise ValueError("Append duplicate size mismatch")
                if is_zip:
                    import zlib
                    crc=0
                    with obj.open("rb") as stream:
                        while chunk:=stream.read(1024*1024):
                            crc=zlib.crc32(chunk,crc)
                    if (row["zip_member"]["sha256"]!=payload_digest
                            or row["zip_member"]["crc32"]!=f"{crc:08x}"):
                        raise ValueError("ZIP payload evidence mismatch")
                if is_7z and member["kind"]=="stream":
                    index=member["folder"]
                    crc=0
                    with obj.open("rb") as stream:
                        while chunk:=stream.read(1024*1024):
                            crc=zlib.crc32(chunk,crc)
                            folder_crc[index]=zlib.crc32(chunk,folder_crc[index])
                            folder_size[index]+=len(chunk)
                    if crc!=member["crc32"]:
                        raise ValueError("7z member payload CRC mismatch")
                fields.update(("sha256","payload"))
                key = historical_key(name)
                if key is not None:
                    host, path = key
                    presentation = f"r/{oid}/{kind(path)}"
                    projection = dict(host=host,path_hex=path.hex(),url=historic_url(host,path),
                                      presentation=presentation)
                    if presentation.endswith(("/page.html","/style.css")):
                        if size > MAX_TEXT:
                            projection["presentation_skipped"] = "text size limit"
                        else:
                            _, encoding, confidence, declared = decode_text(
                                obj.read_bytes(),host,presentation.endswith("/style.css"))
                            projection.update(charset=encoding,charset_confidence=confidence,
                                              declared_charset=declared)
                    if any(k not in row or row[k] != v for k,v in projection.items()):
                        raise ValueError("Append derived metadata mismatch")
                    fields.update(projection)
            if set(row) != fields:
                raise ValueError("Unexpected append member metadata")
        if is_zip:
            _verify_zip_layout(archive,zip_members)
        if is_7z:
            for index,folder in enumerate(folders):
                if (folder_size[index]!=folder["unpack_size"] or (folder["crc32"] is not None
                        and folder_crc[index]!=folder["crc32"])):
                    raise ValueError("7z packet folder evidence mismatch")
        if archive_total != natural(archive["regular_payload_bytes"]):
            raise ValueError("Append archive payload total mismatch")
    if (position != len(records) or total != natural(packet["regular_payload_bytes"])
            or sum(objects.values()) != natural(packet["stored_payload_bytes"])):
        raise ValueError("Append packet totals mismatch")
    expected_files = {"append.json"} | {
        f"payloads/sha256/{digest[:2]}/{digest}" for digest in objects}
    expected_dirs = {"payloads","payloads/sha256"} | {
        f"payloads/sha256/{digest[:2]}" for digest in objects}
    seen_files, seen_dirs = set(), set()
    pending = [("",root)]
    while pending:
        prefix,directory = pending.pop()
        with scandir(directory) as entries:
            for entry in entries:
                name = prefix + entry.name
                if entry.is_symlink():
                    raise ValueError("Append packet symlink")
                if entry.is_dir(follow_symlinks=False) and name in expected_dirs:
                    seen_dirs.add(name)
                    pending.append((name+"/",Path(entry.path)))
                elif entry.is_file(follow_symlinks=False) and name in expected_files:
                    seen_files.add(name)
                else:
                    raise ValueError("Unexpected append packet entry")
    if seen_files != expected_files or seen_dirs != expected_dirs:
        raise ValueError("Append packet topology mismatch")
    if file_digest(marker) != expected_packet_sha256:
        raise ValueError("Append packet changed during verification")
    return packet


CANDIDATE_APPLICATION = 0x47434131  # GCA1; not a published catalogue
MAX_CANDIDATE_DATABASE = 256 * 1024**2


def build_append_candidate(catalogue_directory, packet_directory, output, *,
                           expected_manifest_sha256, expected_catalogue_sha256,
                           expected_packet_sha256):
    """Build isolated query-only metadata, without fabricated audit rows."""
    import shutil
    from .catalogue import SCHEMA, INDEXES, add_row, row_values, check_schema
    catalogue, packet_dir, output = (Path(p).resolve() for p in
                                     (catalogue_directory,packet_directory,output))
    if any(output == p or output in p.parents or p in output.parents for p in (catalogue,packet_dir)):
        raise ValueError("Candidate output must be separate")
    if output.exists():
        raise FileExistsError(output)
    binding = dict(retained_manifest_sha256=pin(expected_manifest_sha256),
                   retained_catalogue_sha256=pin(expected_catalogue_sha256),
                   packet_sha256=pin(expected_packet_sha256))
    packet = verify_append_packet(packet_directory,catalogue_directory,
                expected_manifest_sha256=expected_manifest_sha256,
                expected_catalogue_sha256=expected_catalogue_sha256,
                expected_packet_sha256=expected_packet_sha256)
    if shutil.disk_usage(output.parent).free < MAX_CANDIDATE_DATABASE:
        raise ValueError("Insufficient candidate scratch capacity")
    output.mkdir(mode=0o700)
    database = output / "candidate.sqlite3"
    raw_bytes = 0
    counts = {}
    with CatalogueQueries(catalogue,expected_manifest_sha256=expected_manifest_sha256,
                          expected_database_sha256=expected_catalogue_sha256) as old, \
         closing(sqlite3.connect(database)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA journal_mode=DELETE")
        _configure_database_budget(db, MAX_CANDIDATE_DATABASE)
        db.executescript(SCHEMA)
        db.execute(f"PRAGMA application_id={CANDIDATE_APPLICATION}")
        db.execute("PRAGMA user_version=1")
        with db:
            db.execute("INSERT INTO metadata VALUES (?,?)",("candidate_binding",packed(binding)))
            for section,table,order,added in (
                    ("archives","archives","seq",packet["archives"]),
                    ("records","occurrences","id",packet["records"])):
                count = 0
                for original in old.db.execute(f"SELECT * FROM {table} ORDER BY {order}"):
                    raw = original[-1]
                    row = json.loads(raw)
                    if original != row_values(section,row,count,raw):
                        raise ValueError("Retained typed projection mismatch")
                    raw_bytes += len(raw)
                    if raw_bytes > MAX_CANDIDATE_RAW_BYTES:
                        raise CandidateLimit("Candidate metadata byte budget exceeded")
                    add_row(db,section,row,count,raw)
                    count += 1
                for row in added:
                    raw = packed(row)
                    raw_bytes += len(raw)
                    if raw_bytes > MAX_CANDIDATE_RAW_BYTES:
                        raise CandidateLimit("Candidate metadata byte budget exceeded")
                    add_row(db,section,row,count,raw)
                    count += 1
                counts[section] = count
        db.executescript(INDEXES)
        check_schema(db)
        if (db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
                or db.execute("PRAGMA foreign_key_check").fetchone() is not None):
            raise ValueError("Candidate SQLite integrity mismatch")
        for section,table,order,added in (
                ("archives","archives","seq",packet["archives"]),
                ("records","occurrences","id",packet["records"])):
            rows = iter(db.execute(f"SELECT * FROM {table} ORDER BY {order}"))
            count = 0
            for original in old.db.execute(f"SELECT * FROM {table} ORDER BY {order}"):
                if next(rows,None) != original:
                    raise ValueError("Candidate retained row roundtrip mismatch")
                count += 1
            for row in added:
                if next(rows,None) != row_values(section,row,count,packed(row)):
                    raise ValueError("Candidate appended row roundtrip mismatch")
                count += 1
            if next(rows,None) is not None or count != counts[section]:
                raise ValueError("Candidate row membership mismatch")
    _dependency_sidecars(database)
    if not 0 < database.stat().st_size <= MAX_CANDIDATE_DATABASE:
        raise CandidateLimit("Candidate database size budget exceeded")
    database.chmod(0o400)
    receipt = dict(protocol=1,kind="append-candidate",binding=binding,counts=counts,
                   database_sha256=file_digest(database),database_bytes=database.stat().st_size)
    with (output/"candidate.json").open("x",encoding="ascii") as f:
        f.write(packed(receipt)+"\n")
    return receipt


class AppendCandidateQueries:
    """Explicitly provisional candidate resolver: no missing/affinity APIs."""
    candidates = CatalogueQueries.candidates
    source_member = CatalogueQueries.source_member
    occurrence = CatalogueQueries.occurrence

    def __init__(self,directory,*,expected_manifest_sha256,expected_catalogue_sha256,
                 expected_packet_sha256,expected_candidate_sha256):
        from .catalogue import check_schema
        directory = Path(directory)
        database,marker = directory/"candidate.sqlite3",directory/"candidate.json"
        if (directory.is_symlink() or database.is_symlink() or marker.is_symlink()
                or not database.is_file() or not marker.is_file() or marker.stat().st_size>65536):
            raise ValueError("Invalid candidate publication")
        receipt = json.loads(marker.read_bytes(),object_pairs_hook=unique_pairs)
        binding = dict(retained_manifest_sha256=pin(expected_manifest_sha256),
                       retained_catalogue_sha256=pin(expected_catalogue_sha256),
                       packet_sha256=pin(expected_packet_sha256))
        if (type(receipt.get("protocol")) is not int or receipt["protocol"]!=1
                or receipt.get("kind")!="append-candidate" or receipt.get("binding")!=binding
                or receipt.get("database_sha256")!=pin(expected_candidate_sha256)
                or not 0<natural(receipt.get("database_bytes"))<=MAX_CANDIDATE_DATABASE
                or database.stat().st_size!=receipt["database_bytes"]):
            raise ValueError("Candidate receipt mismatch")
        _dependency_sidecars(database)
        self.db = sqlite3.connect(database.resolve().as_uri()+"?mode=ro",uri=True)
        try:
            self.db.execute("PRAGMA query_only=ON")
            self.db.execute("PRAGMA trusted_schema=OFF")
            self.db.execute("BEGIN")
            _check_database_budget(self.db, MAX_CANDIDATE_DATABASE, receipt["database_bytes"])
            check_schema(self.db)
            if (self.db.execute("PRAGMA application_id").fetchone()!=(CANDIDATE_APPLICATION,)
                    or self.db.execute("PRAGMA user_version").fetchone()!=(1,)
                    or file_digest(database)!=expected_candidate_sha256
                    or self.db.execute("SELECT key,raw FROM metadata").fetchall()!=[
                        ("candidate_binding",packed(binding))]
                    or self.db.execute("SELECT COUNT(*) FROM missing").fetchone()!=(0,)
                    or self.db.execute("SELECT COUNT(*) FROM affine").fetchone()!=(0,)):
                raise ValueError("Candidate identity or fixity mismatch")
            counts = dict(archives=self.db.execute("SELECT COUNT(*) FROM archives").fetchone()[0],
                          records=self.db.execute("SELECT COUNT(*) FROM occurrences").fetchone()[0])
            if counts!=receipt.get("counts") or counts["records"]>MAX_APPEND_MEMBERS:
                raise ValueError("Candidate count mismatch")
            _dependency_sidecars(database)
            self.index,self.folded = CandidateIndex(self),CandidateIndex(self,True)
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self,*exc):
        self.db.close()


class CandidateSelectivePlan(SelectivePlan):
    """Explicit candidate-only adapter; never treats provisional audits as final."""

    def __init__(self, old_directory, candidate_directory, dependency_directory, *,
                 old_manifest_sha256, old_catalogue_sha256, packet_sha256,
                 candidate_sha256, dependency_sha256):
        self.stack = ExitStack()
        try:
            self.old = self.stack.enter_context(CatalogueQueries(
                old_directory, expected_manifest_sha256=old_manifest_sha256,
                expected_database_sha256=old_catalogue_sha256))
            self.expanded = self.stack.enter_context(AppendCandidateQueries(
                candidate_directory, expected_manifest_sha256=old_manifest_sha256,
                expected_catalogue_sha256=old_catalogue_sha256,
                expected_packet_sha256=packet_sha256,
                expected_candidate_sha256=candidate_sha256))
            self.dependencies = self.stack.enter_context(DependencyQueries(
                dependency_directory, expected_manifest_sha256=old_manifest_sha256,
                expected_database_sha256=dependency_sha256,
                expected_catalogue_sha256=old_catalogue_sha256))
            keys, self.inventory = verified_append_keys(self.old, self.expanded)
            self.probes = tuple((mode,host,path) for mode,group in enumerate(
                (sorted(keys.exact),sorted(keys.folded))) for host,path in group)
            if len(self.probes)>MAX_PLAN_PROBES:
                raise CandidateLimit("Multi-key plan probe budget exceeded")
            self._impact_ids = None
        except BaseException:
            self.stack.close()
            raise


MAX_INTEGRATION_PAYLOAD_BYTES = 128 * 1024**2


def _write_integration_manifest(output, *, archives, records, payload_bytes,
                                stored_bytes, missing, affine, resolution_counts):
    """Stream the existing JSON format, charging bytes before each write.

    The input iterators are internal, pinned catalogue rows and renderer
    audit rows. No whole-manifest string, no altered field order. A failed
    write never exposes a manifest marker; the enclosing stage is incomplete.
    """
    from .catalogue import MAX_VALUE
    destination=output/"manifest.json"
    incoming=output/".manifest.incoming"
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    digest=sha256()
    total=0
    encoder=json.JSONEncoder(ensure_ascii=True,separators=(",",":"),allow_nan=False)
    created=False
    try:
        with incoming.open("xb") as stream:
            created=True
            def write(data):
                nonlocal total
                chunk=data.encode("ascii")
                total+=len(chunk)
                if total>MAX_INTEGRATION_MANIFEST_BYTES:
                    raise CandidateLimit("Integration manifest byte budget exceeded")
                stream.write(chunk)
                digest.update(chunk)
            def value(obj):
                # One bounded JSON value at a time, matching the importer.
                encoded=encoder.encode(obj)
                if len(encoded)>MAX_VALUE:
                    raise CandidateLimit("Integration manifest value budget exceeded")
                write(encoded)
            def rows(items):
                write("[")
                for index,row in enumerate(items):
                    if index:
                        write(",")
                    value(row)
                write("]")
            write('{"payload_layout":"sha256-v1","archives":')
            rows(archives)
            write(',"regular_payload_bytes":')
            value(payload_bytes)
            write(',"stored_payload_bytes":')
            value(stored_bytes)
            write(',"records":')
            rows(records)
            write(',"missing":')
            rows(missing)
            write(',"source_affine":')
            rows(affine)
            write(',"resolution_counts":')
            value(resolution_counts)
            write("}\n")
        incoming.rename(destination)
        created=False
    finally:
        if created:
            incoming.unlink()
    return digest.hexdigest()


def integration_scratch_bytes():
    """Conservative sum for coexisting integration output and private spools.

    Not a filesystem quota: caller must still budget packet, databases,
    filesystem overhead and later publication operations separately.
    """
    return (MAX_INTEGRATION_PAYLOAD_BYTES + MAX_REGEN_BYTES +
            MAX_INTEGRATION_MANIFEST_BYTES + MAX_INTEGRATION_AUDIT_BYTES +
            MAX_SOURCE_SPOOL_BYTES)


def reconstruct_append_candidate(reconstruction, catalogue_directory, dependency_directory,
                                 inventory_directory, packet_directory, candidate_directory,
                                 output, *, expected_manifest_sha256, expected_catalogue_sha256,
                                 expected_dependency_sha256, expected_inventory_sha256,
                                 expected_packet_sha256, expected_candidate_sha256,
                                 return_audit_rows=True):
    """Build an isolated synthetic reconstruction from verified append evidence.

    Set return_audit_rows=False for bounded-memory audit handling and counts
    only. The default retains the existing list-returning interface. Both
    modes write identical manifest and report bytes via private scratch rows.

    No clean expanded inputs, hardlinks, native publication, or archive
    execution. A failed output is incomplete and must be discarded.
    """
    import shutil
    from .international_pilot import equal_files
    from .catalogue import row_values
    root, catalogue, deps, inventory, packet_dir, candidate, output = (
        Path(p).resolve() for p in (reconstruction,catalogue_directory,dependency_directory,
                                   inventory_directory,packet_directory,candidate_directory,output))
    if any(output==p or output in p.parents or p in output.parents
           for p in (root,catalogue,deps,inventory,packet_dir,candidate)):
        raise ValueError("Integration output must be separate")
    if output.exists():
        raise FileExistsError(output)
    if type(return_audit_rows) is not bool:
        raise ValueError("Expected boolean audit return option")
    if shutil.disk_usage(output.parent).free < integration_scratch_bytes():
        raise ValueError("Insufficient integration scratch capacity")
    binding = dict(expected_manifest_sha256=expected_manifest_sha256,
                   expected_catalogue_sha256=expected_catalogue_sha256)
    packet = verify_append_packet(packet_directory,catalogue,**binding,
                                 expected_packet_sha256=expected_packet_sha256)
    # Independent reparse, not trust in a caller-provided dictionary of pins.
    _, pins = _verified_retained_reparse(root,catalogue,deps,inventory,**binding,
                            expected_dependency_sha256=expected_dependency_sha256,
                            expected_inventory_sha256=expected_inventory_sha256)
    options = dict(old_manifest_sha256=expected_manifest_sha256,
                   old_catalogue_sha256=expected_catalogue_sha256,
                   packet_sha256=expected_packet_sha256,
                   candidate_sha256=expected_candidate_sha256,
                   dependency_sha256=expected_dependency_sha256)
    from tempfile import TemporaryFile
    with CandidateSelectivePlan(catalogue,candidate,deps,**options) as plan, ExitStack() as scratch:
        # Independently compare the complete appended candidate rows against
        # the verified packet, even when both have externally supplied pins.
        retained = packet["retained_members"]
        for section,table,order,start,expected in (
                ("archives","archives","seq",
                 plan.old.db.execute("SELECT COUNT(*) FROM archives").fetchone()[0],packet["archives"]),
                ("records","occurrences","id",retained,packet["records"])):
            actual = iter(plan.expanded.db.execute(
                f"SELECT * FROM {table} WHERE {order}>=? ORDER BY {order}",(start,)))
            for seq,row in enumerate(expected,start):
                if next(actual,None)!=row_values(section,row,seq,packed(row)):
                    raise ValueError("Candidate differs from verified append packet")
            if next(actual,None) is not None:
                raise ValueError("Unexpected candidate append membership")
        archives = [json.loads(raw) for (raw,) in plan.expanded.db.execute(
            "SELECT raw FROM archives ORDER BY seq")]
        def records():
            for (raw,) in plan.expanded.db.execute("SELECT raw FROM occurrences ORDER BY id"):
                yield json.loads(raw)
        stored, payload_bytes = {}, 0
        members=regular_files=html_pages=0
        hosts,charsets=Counter(),Counter()
        site_keys=set()
        output.mkdir(mode=0o700)
        (output/"payloads"/"sha256").mkdir(parents=True)
        (output/"site").mkdir()
        for row in records():
            members+=1
            if "host" in row:
                hosts[row["host"]]+=1
            if "charset" in row:
                charsets[row["charset"]]+=1
            if row.get("presentation","").endswith("/page.html") and not row.get("presentation_skipped"):
                html_pages+=1
                site_keys.add((row["host"],bytes.fromhex(row["path_hex"]).split(b"/")[1]))
            if "sha256" not in row:
                if "payload" in row or "presentation" in row:
                    raise ValueError("Invalid nonpayload occurrence")
                continue
            regular_files+=1
            digest,size = pin(row["sha256"]),natural(row["size"])
            payload_bytes += size
            if payload_bytes>MAX_INTEGRATION_PAYLOAD_BYTES:
                raise CandidateLimit("Integration payload byte budget exceeded")
            rel = Path("payloads")/"sha256"/digest[:2]/digest
            if row["payload"]!=rel.as_posix():
                raise ValueError("Invalid integration payload path")
            parent = root if row["id"]<retained else packet_dir
            source = parent/rel
            if (any((parent/p).is_symlink() for p in (rel,*rel.parents) if p!=Path("."))
                    or not source.is_file() or source.stat().st_size!=size):
                raise ValueError("Integration payload fixity mismatch")
            target = output/rel
            if digest in stored:
                if stored[digest]!=size or not equal_files(source,target):
                    raise ValueError("Integration duplicate payload mismatch")
            else:
                target.parent.mkdir(exist_ok=True)
                with source.open("rb") as inp,target.open("xb") as out:
                    shutil.copyfileobj(inp,out,1024*1024)
                if target.stat().st_size!=size or file_digest(target)!=digest:
                    raise ValueError("Integration payload fixity mismatch")
                target.chmod(0o400)
                stored[digest]=size
        if sum(natural(a["regular_payload_bytes"]) for a in archives)!=payload_bytes:
            raise ValueError("Integration archive totals mismatch")
        def read_payload(row):
            with (output/row["payload"]).open("rb") as f:
                return f.read(MAX_REGEN_DOCUMENT+1)
        def read_retained(row):
            with (root/"site"/row["presentation"]).open("rb") as f:
                return f.read(MAX_REGEN_DOCUMENT+1)
        def emit(name,data):
            target=output/"site"/name
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open("xb") as f:
                f.write(data)
        def emit_chunks(name,chunks):
            target=output/"site"/name
            with target.open("xb") as f:
                for chunk in chunks:
                    f.write(chunk)
        audit_bytes=0
        def charge_audit(size):
            nonlocal audit_bytes
            audit_bytes+=size
            if audit_bytes>MAX_INTEGRATION_AUDIT_BYTES:
                raise CandidateLimit("Scratch audit byte budget exceeded")
        audit_rows=tuple(_AuditSpool(scratch.enter_context(
            TemporaryFile(mode="w+b",dir=output.parent)),charge_audit) for _ in range(2))
        result=regenerate_site(plan,read_payload,read_retained,emit,retained_text_pins=pins,
            _audit_rows=audit_rows,_emit_chunks=emit_chunks,_scratch_dir=output.parent)
        # Aggregate conflicts in the pinned SQLite catalogue instead of
        # retaining every historical key and its digest set in Python.
        conflicting_keys=plan.expanded.db.execute(
            "SELECT COUNT(*) FROM (SELECT host,path FROM occurrences WHERE host IS NOT NULL "
            "GROUP BY host,path HAVING COUNT(DISTINCT digest)>1)").fetchone()[0]
        stored_bytes = sum(stored.values())
        manifest_sha256=_write_integration_manifest(output,archives=archives,
            records=records(),payload_bytes=payload_bytes,stored_bytes=stored_bytes,
            missing=result["missing"],affine=result["source_affine"],
            resolution_counts=result["resolution_counts"])
        summary=dict(archive_count=len(archives), archives=archives,
                     resolution_counts=result["resolution_counts"],
                     source_affine_references=len(result["source_affine"]),
                     entries=members, regular_files=regular_files,
                     distinct_payloads=len(stored), payload_layout="sha256-v1",
                     payload_bytes=payload_bytes, stored_payload_bytes=stored_bytes,
                     deduplicated_payload_bytes=payload_bytes-stored_bytes,
                     hosts=dict(hosts),
                     sites=len(site_keys), html_pages=html_pages,
                     missing_references=len(result["missing"]),
                     charsets=dict(charsets),
                     conflicting_keys=conflicting_keys)
        if len(archives)==1:
            summary["archive_sha256"]=archives[0]["sha256"]
        # Summary is written last; this is not a publication receipt.
        with (output/"summary.json").open("x",encoding="ascii") as f:
            f.write(packed(summary)+"\n")
        if return_audit_rows:
            for name in ("missing","source_affine"):
                result[name]=list(result[name])
        else:
            result["missing_count"]=len(result.pop("missing"))
            result["source_affine_count"]=len(result.pop("source_affine"))
    return dict(manifest_sha256=manifest_sha256,
                summary_sha256=file_digest(output/"summary.json"),
                members=members,distinct_payloads=len(stored),
                payload_bytes=payload_bytes,stored_payload_bytes=sum(stored.values()),
                **result)


# Synthetic single-writer publication protocol. A stage is never a live
# reconstruction; the entire verified bundle is renamed on the same filesystem.
MAX_PUBLICATION_FILES = 22000
MAX_PUBLICATION_BYTES = 1024**3
MAX_PUBLICATION_SEAL = 8 * 1024**2


def _publication_snapshot(directory, *, sync=False):
    """Yield exact legacy path order without retaining all receipt rows.

    Directory-entry keys and descent keys are distinct: a sibling 'a!' sorts
    before 'a/child', although the directory entry 'a' comes first.
    Only bounded pending path tasks are retained. Flush directories bottom-up.
    """
    import os
    import stat
    root=Path(directory)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Invalid publication directory")
    discovered=total=0
    def tasks(parent):
        nonlocal discovered
        pending=[]
        with os.scandir(parent) as children:
            for item in children:
                path=Path(item.path)
                rel=path.relative_to(root).as_posix()
                mode=item.stat(follow_symlinks=False).st_mode
                if stat.S_ISREG(mode):
                    if item.stat(follow_symlinks=False).st_nlink!=1:
                        raise ValueError("Publication hardlink not allowed")
                    if rel in ("publication.json",".publication.incoming"):
                        continue
                    kind="file"
                elif stat.S_ISDIR(mode):
                    kind="directory"
                else:
                    raise ValueError("Publication special file or symlink")
                discovered+=1
                if discovered>_capacity_limit("MAX_PUBLICATION_FILES", MAX_PUBLICATION_FILES):
                    raise CandidateLimit("Publication entry budget exceeded")
                pending.append((item.name,path,kind))
                if kind=="directory":
                    pending.append((item.name+"/",path,"descend"))
        return iter(sorted(pending,key=lambda task:task[0]))
    stack=[(root,tasks(root))]
    while stack:
        parent,pending=stack[-1]
        task=next(pending,None)
        if task is None:
            if sync:
                _sync_directory(parent)
            stack.pop()
            continue
        _,item,kind=task
        if kind=="descend":
            stack.append((item,tasks(item)))
            continue
        rel=item.relative_to(root).as_posix()
        if kind=="directory":
            yield dict(path=rel,kind=kind)
            continue
        size=item.stat().st_size
        total+=size
        if total>MAX_PUBLICATION_BYTES:
            raise CandidateLimit("Publication byte budget exceeded")
        with item.open("rb") as f:
            h=sha256()
            n=0
            while chunk:=f.read(1024*1024):
                n+=len(chunk)
                if n>size:
                    raise ValueError("Publication file changed")
                h.update(chunk)
            if n!=size:
                raise ValueError("Publication file changed")
            if sync:
                os.fsync(f.fileno())
        yield dict(path=rel,kind=kind,bytes=size,sha256=h.hexdigest())


def _sync_directory(path):
    import os
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _publication_pin_values(*, expected_manifest_sha256, expected_summary_sha256,
                            expected_catalogue_sha256, expected_inventory_sha256,
                            expected_dependency_sha256=None):
    binding=dict(manifest_sha256=pin(expected_manifest_sha256),
                 summary_sha256=pin(expected_summary_sha256),
                 catalogue_sha256=pin(expected_catalogue_sha256),
                 inventory_sha256=pin(expected_inventory_sha256))
    if expected_dependency_sha256 is not None:
        binding["dependency_sha256"]=pin(expected_dependency_sha256)
    return binding


def _publication_binding(root, *, expected_manifest_sha256, expected_summary_sha256,
                         expected_catalogue_sha256, expected_inventory_sha256,
                         expected_dependency_sha256=None):
    """Verify the isolated reconstruction and all explicitly pinned components.

    Legacy protocol 1 receipts remain readable. A dependency-bound stage
    requires its independent pin, semantic reparse and exact membership.
    """
    reconstruction=root/"reconstruction"
    catalogue=root/"catalogue"
    inventory=root/"inventory"
    binding=_publication_pin_values(expected_manifest_sha256=expected_manifest_sha256,
        expected_summary_sha256=expected_summary_sha256,
        expected_catalogue_sha256=expected_catalogue_sha256,
        expected_inventory_sha256=expected_inventory_sha256,
        expected_dependency_sha256=expected_dependency_sha256)
    allowed = {"reconstruction","catalogue","inventory","publication.json",".publication.incoming"}
    components = [
        (reconstruction, {"manifest.json","summary.json","payloads","site"}),
        (catalogue, {"catalogue.sqlite3","complete.json"}),
        (inventory, {"inventory.json"})]
    if expected_dependency_sha256 is not None:
        allowed.add("dependencies")
        components.append((root/"dependencies", {"dependencies.sqlite3","complete.json"}))
    if {p.name for p in root.iterdir()} - allowed:
        raise ValueError("Unexpected publication root entry")
    if any(p.is_symlink() or not p.is_dir() for p,_ in components):
        raise ValueError("Invalid publication component")
    for component, expected in components:
        if {p.name for p in component.iterdir()} != expected:
            raise ValueError("Unexpected publication component membership")
    if file_digest(reconstruction/"summary.json")!=binding["summary_sha256"]:
        raise ValueError("Publication summary pin mismatch")
    # Protocol 2's independent semantic verification includes a complete
    # inventory check; protocol 1 still requires the standalone check.
    if expected_dependency_sha256 is None:
        verify_presentation_inventory(reconstruction,catalogue,inventory,
            expected_manifest_sha256=binding["manifest_sha256"],
            expected_catalogue_sha256=binding["catalogue_sha256"],
            expected_inventory_sha256=binding["inventory_sha256"])
    with CatalogueQueries(catalogue,expected_manifest_sha256=binding["manifest_sha256"],
                           expected_database_sha256=binding["catalogue_sha256"]) as q:
        objects={}
        total=0
        for (raw,) in q.db.execute("SELECT raw FROM occurrences ORDER BY id"):
            row=json.loads(raw)
            if "sha256" not in row:
                continue
            digest,size=pin(row["sha256"]),natural(row["size"])
            total+=size
            if total>MAX_INTEGRATION_PAYLOAD_BYTES:
                raise CandidateLimit("Publication payload budget exceeded")
            rel=Path("payloads")/"sha256"/digest[:2]/digest
            if row["payload"]!=rel.as_posix():
                raise ValueError("Publication object path mismatch")
            obj=reconstruction/rel
            if (any((reconstruction/p).is_symlink() for p in (rel,*rel.parents) if p!=Path("."))
                    or not obj.is_file() or obj.stat().st_size!=size):
                raise ValueError("Publication object fixity mismatch")
            if digest not in objects:
                if file_digest(obj)!=digest:
                    raise ValueError("Publication object fixity mismatch")
                objects[digest]=size
            elif objects[digest]!=size:
                raise ValueError("Publication duplicate size mismatch")
        expected={"payloads","payloads/sha256"}
        for digest in objects:
            expected.update((f"payloads/sha256/{digest[:2]}",
                             f"payloads/sha256/{digest[:2]}/{digest}"))
        actual={p.relative_to(reconstruction).as_posix()
                for p in (reconstruction/"payloads").rglob("*")} | {"payloads"}
        if actual!=expected:
            raise ValueError("Publication object membership mismatch")
    if expected_dependency_sha256 is not None:
        verify_retained_reparse(reconstruction,catalogue,root/"dependencies",inventory,
            expected_manifest_sha256=binding["manifest_sha256"],
            expected_catalogue_sha256=binding["catalogue_sha256"],
            expected_inventory_sha256=binding["inventory_sha256"],
            expected_dependency_sha256=binding["dependency_sha256"])
    return binding


def seal_publication_stage(stage, **pins):
    """Seal a trusted, quiescent, completed synthetic stage.

    Flush files and directories before creating the receipt. An incomplete
    incoming receipt is never accepted; no recovery of a partial build.
    """
    import os
    root=Path(stage)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Invalid publication stage")
    marker=root/"publication.json"
    incoming=root/".publication.incoming"
    if marker.exists() or marker.is_symlink() or incoming.exists() or incoming.is_symlink():
        raise FileExistsError("Publication receipt already exists")
    from tempfile import TemporaryFile
    with TemporaryFile(mode="w+b",dir=root.parent) as spool:
        digest,count,size=_capture_publication_receipt(root,sync=True,emit=spool.write,**pins)
        return _write_publication_receipt(root,spool,digest,count,size)


def _capture_publication_receipt(root, *, sync=False, emit=None, **pins):
    """Hash exact canonical receipt bytes; optionally spool them privately."""
    binding=_publication_pin_values(**pins)
    h=sha256()
    count=size=0
    def write(data):
        nonlocal size
        size+=len(data)
        if size>MAX_PUBLICATION_SEAL:
            raise CandidateLimit("Publication seal budget exceeded")
        h.update(data)
        if emit is not None:
            emit(data)
    write(b'{"binding":'+packed(binding).encode("ascii")+b',"entries":[')
    for row in _publication_snapshot(root,sync=sync):
        if count:
            write(b",")
        write(packed(row).encode("ascii"))
        count+=1
    # Verify all semantic component pins after the bounded physical scan,
    # before accepting a digest or exposing a receipt.
    if _publication_binding(root,**pins)!=binding:
        raise ValueError("Publication binding mismatch")
    write(b'],"kind":"synthetic-publication","protocol":'+
          (b"2" if "dependency_sha256" in binding else b"1")+b'}\n')
    return h.hexdigest(),count,size


def _write_publication_receipt(root,spool,digest,count,size):
    import os
    incoming,marker=root/".publication.incoming",root/"publication.json"
    spool.seek(0)
    h=sha256()
    written=0
    with incoming.open("xb") as f:
        while chunk:=spool.read(1024*1024):
            written+=len(chunk)
            if written>size:
                raise ValueError("Publication scratch receipt mismatch")
            f.write(chunk)
            h.update(chunk)
        if written!=size or h.hexdigest()!=digest:
            raise ValueError("Publication scratch receipt mismatch")
        f.flush()
        os.fsync(f.fileno())
    os.rename(incoming,marker)
    _sync_directory(root)
    _sync_directory(root.parent)
    return dict(publication_sha256=digest,entries=count)


def recover_publication_seal(stage, *, expected_publication_sha256=None, **pins):
    """Explicit recovery of an interrupted receipt write, not a partial build.

    Recompute the receipt from independently pinned completed components.
    If a previous independent receipt pin is available it must also match.
    Without it, this is a fresh capture of trusted quiescent components,
    not authentication of an unknown earlier snapshot. Never overwrite a
    completed but inconsistent receipt. Only discard the reserved incoming
    file after successful validation; never remove reconstruction data.
    """
    import os
    root=Path(stage)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Invalid publication stage")
    marker,incoming=root/"publication.json",root/".publication.incoming"
    for path in (marker,incoming):
        if path.is_symlink() or (path.exists() and (
                not path.is_file() or path.stat().st_nlink!=1
                or path.stat().st_size>MAX_PUBLICATION_SEAL)):
            raise ValueError("Invalid publication receipt recovery file")
    if marker.exists() and incoming.exists():
        raise ValueError("Ambiguous receipt recovery state")
    from tempfile import TemporaryFile
    with TemporaryFile(mode="w+b",dir=root.parent) as spool:
        digest,count,size=_capture_publication_receipt(root,sync=True,emit=spool.write,**pins)
        if expected_publication_sha256 is not None and digest!=pin(expected_publication_sha256):
            raise ValueError("Recovered publication seal mismatch")
        if marker.exists():
            actual_size,actual_digest=_bounded_file_digest(marker,MAX_PUBLICATION_SEAL,
                                                          "Publication seal budget exceeded")
            if (actual_size,actual_digest)!=(size,digest):
                raise ValueError("Existing publication receipt mismatch")
            with marker.open("rb") as f:
                os.fsync(f.fileno())
            _sync_directory(root)
            _sync_directory(root.parent)
            return dict(publication_sha256=digest,entries=count)
        if incoming.exists():
            incoming.unlink()
            _sync_directory(root)
        return _write_publication_receipt(root,spool,digest,count,size)


def verify_publication_stage(stage, *, expected_publication_sha256, **pins):
    root=Path(stage)
    marker=root/"publication.json"
    if (root.is_symlink() or not root.is_dir() or marker.is_symlink()
            or not marker.is_file() or (root/".publication.incoming").exists()
            or (root/".publication.incoming").is_symlink()):
        raise ValueError("Incomplete publication stage")
    try:
        size,digest=_bounded_file_digest(marker,MAX_PUBLICATION_SEAL,"Publication seal budget exceeded")
    except CandidateLimit as exc:
        raise ValueError("Publication seal mismatch") from exc
    if digest!=pin(expected_publication_sha256):
        raise ValueError("Publication seal mismatch")
    actual,count,actual_size=_capture_publication_receipt(root,**pins)
    if (actual,actual_size)!=(digest,size):
        raise ValueError("Publication snapshot mismatch")
    return dict(publication_sha256=expected_publication_sha256,entries=count)


def publish_sealed_stage(stage, destination, *, expected_publication_sha256, **pins):
    """Idempotent same-parent directory rename under a single trusted writer.

    No overwrite of an existing destination, no live pointer changes.
    If interrupted after rename, retry verifies the destination and flushes
    its parent. If interrupted before rename, retry verifies the stage.
    Both paths existing or neither existing is an explicit refusal.
    """
    import os
    stage,destination=Path(stage),Path(destination)
    if (stage.is_symlink() or destination.is_symlink()
            or stage.parent.resolve()!=destination.parent.resolve()
            or stage.name==destination.name):
        raise ValueError("Publication requires separate sibling paths")
    staged,published=stage.exists(),destination.exists()
    if staged==published:
        raise ValueError("Ambiguous or absent publication state")
    selected=stage if staged else destination
    receipt=verify_publication_stage(selected,expected_publication_sha256=expected_publication_sha256,
                                     **pins)
    if staged:
        # Single writer only: no protection from a competing directory creator
        # between the existence check and rename.
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)
        os.rename(stage,destination)
    _sync_directory(destination.parent)
    return dict(receipt,recovered=published)
