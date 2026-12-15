"""Isolated, read-only-manifest SQLite catalogue prototype (standard library).

No payload or archive reads, no replay changes. A successful import creates a
new catalogue in a separate scratch directory; never overwrites a database.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
from contextlib import closing
from time import perf_counter

CHUNK = 65536
MAX_VALUE = 8 * 1024**2
MAX_MANIFEST = 2 * 1024**3
MAX_ROWS = {"archives": 1000, "records": 500000, "missing": 3000000,
            "source_affine": 3000000}
CATALOGUE_VERSION = 1
APPLICATION_ID = 0x47434C31  # GCL1
MAX_DATABASE = 4 * 1024**3
DATABASE_PAGE_BYTES = 4096
MAX_MARKER = 65536
PIN = re.compile(r"[0-9a-f]{64}\Z")
SCHEMA = """
CREATE TABLE metadata(key TEXT PRIMARY KEY, raw TEXT NOT NULL);
CREATE TABLE archives(pin TEXT PRIMARY KEY, seq INTEGER UNIQUE NOT NULL, raw TEXT NOT NULL);
CREATE TABLE occurrences(
 id INTEGER PRIMARY KEY, archive TEXT NOT NULL REFERENCES archives(pin),
 ordinal INTEGER NOT NULL, host TEXT, path BLOB, folded BLOB, digest TEXT,
 size INTEGER, year INTEGER, presentation TEXT, capture_date TEXT,
 http_last_modified TEXT, raw TEXT NOT NULL, UNIQUE(archive, ordinal));
CREATE TABLE missing(
 id INTEGER PRIMARY KEY, source INTEGER NOT NULL REFERENCES occurrences(id),
 archive TEXT NOT NULL REFERENCES archives(pin), reason TEXT NOT NULL,
 role TEXT NOT NULL, target BLOB NOT NULL, raw TEXT NOT NULL);
CREATE TABLE affine(
 seq INTEGER PRIMARY KEY, source INTEGER NOT NULL REFERENCES occurrences(id),
 target INTEGER NOT NULL REFERENCES occurrences(id), raw TEXT NOT NULL);
"""
INDEXES = """
CREATE INDEX exact_url ON occurrences(host,path,id) WHERE host IS NOT NULL;
CREATE INDEX folded_url ON occurrences(host,folded,id) WHERE folded IS NOT NULL;
CREATE INDEX payload_digest ON occurrences(digest) WHERE digest IS NOT NULL;
CREATE INDEX member_year ON occurrences(year,id) WHERE host IS NOT NULL;
CREATE INDEX missing_reason ON missing(reason,id);
CREATE INDEX missing_role ON missing(role,id);
CREATE INDEX missing_archive ON missing(archive,id);
CREATE INDEX missing_target ON missing(target,id);
CREATE INDEX missing_source ON missing(source,id);
CREATE INDEX affine_target ON affine(target,seq);
"""
TABLES = {"archives": ("archives", "seq"), "records": ("occurrences", "id"),
          "missing": ("missing", "id"), "source_affine": ("affine", "seq")}


def packed(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                      allow_nan=False)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


class Stream:
    """Bounded incremental parser for the pilot's top-level JSON object.

    Arrays are streamed one element at a time. Only a single bounded JSON
    value plus one read chunk is retained. Other top-level values are bounded.
    """
    def __init__(self, stream):
        self.stream = stream
        self.buffer = ""
        self.pos = 0
        self.eof = False
        self.decoder = json.JSONDecoder(object_pairs_hook=unique_pairs)

    def more(self):
        if self.pos:
            self.buffer = self.buffer[self.pos:]
            self.pos = 0
        chunk = self.stream.read(CHUNK)
        self.buffer += chunk
        self.eof = not chunk

    def peek(self):
        while True:
            while self.pos < len(self.buffer) and self.buffer[self.pos] in " \r\n\t":
                self.pos += 1
            if self.pos < len(self.buffer):
                return self.buffer[self.pos]
            if self.eof:
                return ""
            self.more()

    def take(self, expected):
        if self.peek() != expected:
            raise ValueError("Unexpected JSON delimiter")
        self.pos += 1

    def value(self):
        self.peek()
        # Compact consumed input before repeatedly attempting a large value.
        self.buffer = self.buffer[self.pos:]
        self.pos = 0
        while True:
            try:
                value, end = self.decoder.raw_decode(self.buffer)
                # A number at a chunk edge may have more digits or an exponent.
                # Require a visible delimiter or EOF before accepting a value.
                if end < len(self.buffer) and self.buffer[end] in " \r\n\t,]}:" or self.eof:
                    if end > MAX_VALUE:
                        raise ValueError("JSON value exceeds prototype limit")
                    self.pos = end
                    return value
            except json.JSONDecodeError:
                pass
            if self.eof or len(self.buffer) > MAX_VALUE:
                raise ValueError("Malformed or oversized JSON value")
            self.more()

    def entries(self):
        self.take("{")
        seen = set()
        if self.peek() != "}":
            while True:
                key = self.value()
                if not isinstance(key, str) or key in seen:
                    raise ValueError("Invalid or duplicate manifest field")
                seen.add(key)
                self.take(":")
                if key in MAX_ROWS:
                    self.take("[")
                    count = 0
                    if self.peek() != "]":
                        while True:
                            count += 1
                            if count > MAX_ROWS[key]:
                                raise ValueError("Prototype row budget exceeded: " + key)
                            row = self.value()
                            if not isinstance(row, dict):
                                raise ValueError("Expected manifest row")
                            yield key, row
                            if self.peek() != ",":
                                break
                            self.take(",")
                    self.take("]")
                else:
                    yield "metadata", (key, self.value())
                if self.peek() != ",":
                    break
                self.take(",")
        self.take("}")
        if self.peek() or not set(MAX_ROWS).issubset(seen):
            raise ValueError("Incomplete or trailing manifest data")


def pin(value):
    if not isinstance(value, str) or not PIN.fullmatch(value):
        raise ValueError("Invalid digest")
    return value


def natural(value):
    if type(value) is not int or not 0 <= value < 2**63:
        raise ValueError("Invalid integer identity")
    return value


def occurrence_identity(archive, ordinal):
    """Stable source-member token, independent of manifest-local row IDs.

    The archive pin denotes exact source bytes and the ordinal uses the
    established source member numbering convention. Equal payload hashes
    or historical URL keys never collapse distinct source members.
    """
    return pin(archive) + ":" + str(natural(ordinal))


def parse_occurrence_identity(token):
    if not isinstance(token, str):
        raise ValueError("Expected source-member identity")
    match = re.fullmatch(r"([0-9a-f]{64}):(0|[1-9][0-9]{0,18})", token)
    if not match:
        raise ValueError("Invalid source-member identity")
    return match[1], natural(int(match[2]))


def text_bytes(value):
    if not isinstance(value, str):
        raise ValueError("Expected string")
    return value.encode("utf-8", "surrogatepass")


def year_of(value):
    if type(value) not in (int, float):
        return None
    try:
        return datetime.fromtimestamp(value, timezone.utc).year
    except (ValueError, OverflowError, OSError):
        return None


def feed_digest(h, raw):
    data = raw.encode("ascii")
    h.update(len(data).to_bytes(8, "big"))
    h.update(data)


def file_digest(path):
    h = sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024**2):
            h.update(chunk)
    return h.hexdigest()


def row_values(section, row, seq, raw):
    """Canonical typed projection shared by the importer and legacy verifier."""
    if section == "archives":
        return (pin(row["sha256"]), seq, raw)
    if section == "records":
        oid = natural(row["id"])
        if oid != seq:
            raise ValueError("Occurrence IDs must preserve manifest order")
        host = row.get("host")
        path = bytes.fromhex(row["path_hex"]) if host is not None else None
        presentation = row.get("presentation")
        if (host is None) != (presentation is None) or (host is not None and
                (not isinstance(host, str) or not host.isascii() or host != host.lower()
                 or not path.startswith(b"/"))):
            raise ValueError("Invalid indexed occurrence")
        digest = pin(row["sha256"]) if "sha256" in row else None
        if host is not None and digest is None:
            raise ValueError("Indexed occurrence lacks payload")
        size = natural(row["size"]) if "size" in row else None
        return (oid, pin(row["archive_sha256"]), natural(row["member_ordinal"]),
                host, path, path.lower() if path is not None and b"?" not in path else None,
                digest, size, year_of(row.get("mtime")), presentation, None, None, raw)
    if section == "missing":
        mid = natural(row["id"])
        if mid != seq + 1:
            raise ValueError("Missing reference IDs must preserve manifest order")
        return (mid, natural(row["source_id"]), pin(row["source_archive_sha256"]),
                row["reason"], row["role"], text_bytes(row["target"]), raw)
    if section == "source_affine":
        return (seq, natural(row["source_id"]), natural(row["target_id"]), raw)
    raise ValueError("Unknown catalogue section")


def add_row(db, section, row, seq, raw):
    values = row_values(section, row, seq, raw)
    table, _ = TABLES[section]
    db.execute("INSERT INTO " + table + " VALUES (" +
               ",".join("?" for _ in values) + ")", values)


def schema_rows(db):
    return db.execute(
        "SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name"
    ).fetchall()


def check_schema(db):
    # Compare to the trusted implementation, not a database-supplied digest.
    with closing(sqlite3.connect(":memory:")) as reference:
        reference.executescript(SCHEMA + INDEXES)
        if schema_rows(db) != schema_rows(reference):
            raise ValueError("Unexpected catalogue schema")


def read_marker(directory):
    marker_path = directory / "complete.json"
    if (marker_path.is_symlink() or not marker_path.is_file() or
            marker_path.stat().st_size > MAX_MARKER):
        raise ValueError("Invalid catalogue completion marker")
    with marker_path.open("rb") as f:
        data = f.read(MAX_MARKER + 1)
    if len(data) > MAX_MARKER:
        raise ValueError("Oversized completion marker")
    marker = json.loads(data, object_pairs_hook=unique_pairs)
    if (not isinstance(marker, dict) or marker.get("result") != "PASS" or
            marker.get("row_roundtrip_verified") is not True or
            marker.get("sqlite_integrity_verified") is not True):
        raise ValueError("Invalid catalogue completion marker")
    pin(marker.get("source_manifest_sha256"))
    if natural(marker.get("source_manifest_bytes")) > MAX_MANIFEST:
        raise ValueError("Invalid source manifest size")
    counts = marker.get("counts")
    if not isinstance(counts, dict) or set(counts) != set(TABLES):
        raise ValueError("Invalid catalogue counts")
    for section, count in counts.items():
        if natural(count) > MAX_ROWS[section]:
            raise ValueError("Catalogue count exceeds prototype bound")
    return marker


def verify_legacy_rows(db, manifest, marker, expected_manifest_sha256):
    """Verify old unsealed v1 against an independently pinned source, read only."""
    manifest = Path(manifest)
    expected = pin(expected_manifest_sha256)
    if (marker["source_manifest_sha256"] != expected or
            manifest.stat().st_size != marker["source_manifest_bytes"] or
            file_digest(manifest) != expected):
        raise ValueError("Legacy manifest pin mismatch")
    cursors = {section: db.execute("SELECT * FROM " + table + " ORDER BY " + order)
               for section, (table, order) in TABLES.items()}
    counts = Counter()
    metadata_count = 0
    with manifest.open(encoding="utf-8") as stream:
        for section, row in Stream(stream).entries():
            if section == "metadata":
                key, value = row
                if db.execute("SELECT raw FROM metadata WHERE key=?", (key,)).fetchone() != (packed(value),):
                    raise ValueError("Legacy metadata mismatch")
                metadata_count += 1
                continue
            expected_row = row_values(section, row, counts[section], packed(row))
            if cursors[section].fetchone() != expected_row:
                raise ValueError("Legacy row or indexed projection mismatch: " + section)
            counts[section] += 1
    for section, cursor in cursors.items():
        if cursor.fetchone() is not None or counts[section] != marker["counts"][section]:
            raise ValueError("Legacy catalogue count mismatch: " + section)
    if db.execute("SELECT COUNT(*) FROM metadata").fetchone() != (metadata_count,):
        raise ValueError("Unexpected legacy metadata")
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Legacy SQLite integrity check failed")
    if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("Legacy SQLite foreign key check failed")
    if file_digest(manifest) != expected:
        raise ValueError("Legacy manifest changed during verification")


def _configure_main_database_budget(db, *, new=False):
    """Main-file cap only; journals and SQLite sorting scratch are separate.

    New catalogues use explicit 4 KiB pages. Existing valid databases retain
    their actual SQLite page geometry, including on resume/publication.
    """
    if new:
        db.execute(f"PRAGMA page_size={DATABASE_PAGE_BYTES}")
    size = db.execute("PRAGMA page_size").fetchone()[0]
    if new and size != DATABASE_PAGE_BYTES:
        raise ValueError("Catalogue database page size mismatch")
    if type(MAX_DATABASE) is not int or MAX_DATABASE < size:
        raise ValueError("Catalogue database byte budget below one page")
    pages = MAX_DATABASE // size
    if db.execute(f"PRAGMA max_page_count={pages}").fetchone() != (pages,):
        raise ValueError("Catalogue database page budget not accepted")


def _check_main_database_budget(db, database):
    size = database.stat().st_size
    page_size = db.execute("PRAGMA page_size").fetchone()[0]
    pages = db.execute("PRAGMA page_count").fetchone()[0]
    if not 0 < size <= MAX_DATABASE or pages <= 0 or pages*page_size != size:
        raise ValueError("Catalogue database page or byte budget mismatch")


def open_catalogue(directory, *, legacy_manifest=None,
                   expected_manifest_sha256=None, expected_database_sha256=None):
    """Return a checked read-only connection and hold a read transaction.

    Sealed catalogues require schema/header identity and full database fixity
    against their completion marker. An independent pin is optional but
    recommended when available. Old unsealed v1 requires its original
    manifest and an independently supplied manifest SHA-256; no reimport
    or marker upgrade is performed. Trusted, quiescent local files only:
    this is not authentication or protection against hostile concurrent
    filesystem mutation. Caller must close the returned connection.
    """
    directory = Path(directory).resolve()
    marker = read_marker(directory)
    database = directory / "catalogue.sqlite3"
    if database.is_symlink() or not database.is_file():
        raise ValueError("Invalid catalogue database")
    size = natural(marker.get("database_bytes"))
    if not 0 < size <= MAX_DATABASE or database.stat().st_size != size:
        raise ValueError("Catalogue database size mismatch")
    if expected_manifest_sha256 is not None and (
            pin(expected_manifest_sha256) != marker["source_manifest_sha256"]):
        raise ValueError("Catalogue source manifest pin mismatch")
    version = marker.get("catalogue_version")
    sealed = type(version) is int and version == CATALOGUE_VERSION
    if not sealed:
        if ("catalogue_version" in marker or "database_sha256" in marker or
                legacy_manifest is None or expected_manifest_sha256 is None):
            raise ValueError("Unsealed or unsupported catalogue: legacy source and pin required")
    elif legacy_manifest is not None:
        raise ValueError("Legacy verification only applies to unsealed catalogues")
    if sealed:
        pin(marker.get("database_sha256"))
    if expected_database_sha256 is not None:
        pin(expected_database_sha256)

    def reject_sidecars():
        for suffix in ("-journal", "-wal", "-shm"):
            sidecar = database.with_name(database.name + suffix)
            if sidecar.exists() or sidecar.is_symlink():
                raise ValueError("Unexpected catalogue sidecar")

    reject_sidecars()
    db = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
    try:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN")
        _check_main_database_budget(db, database)
        check_schema(db)  # establishes the read snapshot before hashing
        header = (db.execute("PRAGMA application_id").fetchone()[0],
                  db.execute("PRAGMA user_version").fetchone()[0])
        if header != ((APPLICATION_ID, CATALOGUE_VERSION) if sealed else (0, 0)):
            raise ValueError("Catalogue header identity mismatch")
        if sealed or expected_database_sha256 is not None:
            digest = file_digest(database)
            if (sealed and digest != marker["database_sha256"] or
                    expected_database_sha256 is not None and digest != expected_database_sha256):
                raise ValueError("Catalogue database fixity mismatch")
        if not sealed:
            verify_legacy_rows(db, legacy_manifest, marker, expected_manifest_sha256)
        reject_sidecars()
        return db
    except BaseException:
        db.close()
        raise


def build_catalogue(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    if output == root or root in output.parents:
        raise ValueError("Catalogue must be outside the reconstruction")
    manifest, summary_path = root / "manifest.json", root / "summary.json"
    if not manifest.is_file() or not summary_path.is_file():
        raise ValueError("Completed reconstruction required")
    size = manifest.stat().st_size
    if size > MAX_MANIFEST or summary_path.stat().st_size > MAX_VALUE:
        raise ValueError("Prototype input size budget exceeded")
    if shutil.disk_usage(output.parent).free < 3 * size + 512 * 1024**2:
        raise ValueError("Insufficient scratch disk budget")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    original_hash = file_digest(manifest)
    output.mkdir(mode=0o700)  # exclusive; never replace an existing directory
    database = output / "catalogue.sqlite3"
    started = perf_counter()
    counts = Counter()
    hashes = {section: sha256() for section in TABLES}
    db = sqlite3.connect(database)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA journal_mode=DELETE")
        _configure_main_database_budget(db, new=True)
        db.executescript(SCHEMA)
        db.execute(f"PRAGMA application_id={APPLICATION_ID}")
        db.execute(f"PRAGMA user_version={CATALOGUE_VERSION}")
        with db:
            with manifest.open(encoding="utf-8") as stream:
                for section, row in Stream(stream).entries():
                    if section == "metadata":
                        key, value = row
                        db.execute("INSERT INTO metadata VALUES (?,?)", (key, packed(value)))
                        continue
                    raw = packed(row)
                    add_row(db, section, row, counts[section], raw)
                    feed_digest(hashes[section], raw)
                    counts[section] += 1
            layout = db.execute("SELECT raw FROM metadata WHERE key='payload_layout'").fetchone()
            if layout != ('"sha256-v1"',):
                raise ValueError("Unsupported payload layout")
            if db.execute("""SELECT 1 FROM missing m JOIN occurrences o ON o.id=m.source
                             WHERE o.archive<>m.archive OR o.host IS NULL LIMIT 1""").fetchone():
                raise ValueError("Missing reference source identity mismatch")
            if db.execute("""SELECT 1 FROM affine a JOIN occurrences s ON s.id=a.source
                             JOIN occurrences t ON t.id=a.target
                             WHERE s.host IS NULL OR t.host IS NULL LIMIT 1""").fetchone():
                raise ValueError("Invalid affine occurrence identity")
            for section, key in (("archives", "archive_count"), ("records", "entries"),
                                 ("missing", "missing_references"), ("source_affine", "source_affine_references")):
                if counts[section] != summary[key]:
                    raise ValueError("Manifest/summary count mismatch: " + section)
        # Index creation is a distinct transaction after successful import.
        db.executescript(INDEXES)
        load_seconds = perf_counter() - started
        for section, (table, order) in TABLES.items():
            digest = sha256()
            for (raw,) in db.execute("SELECT raw FROM " + table + " ORDER BY " + order):
                feed_digest(digest, raw)
            if digest.digest() != hashes[section].digest():
                raise ValueError("Catalogue row roundtrip mismatch: " + section)
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite integrity check failed")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("SQLite foreign key check failed")
        if file_digest(manifest) != original_hash:
            raise ValueError("Manifest changed during import")
        _check_main_database_budget(db, database)
        report = dict(result="PASS", catalogue_version=CATALOGUE_VERSION, counts={k: counts[k] for k in TABLES},
                      source_manifest_bytes=size, source_manifest_sha256=original_hash,
                      import_and_index_seconds=round(load_seconds, 4),
                      row_roundtrip_verified=True, sqlite_integrity_verified=True)
    finally:
        db.close()
    os.chmod(database, 0o400)
    report["database_bytes"] = database.stat().st_size
    if not 0 < report["database_bytes"] <= MAX_DATABASE:
        raise ValueError("Catalogue database byte budget exceeded")
    report["database_sha256"] = file_digest(database)
    report["total_seconds"] = round(perf_counter() - started, 4)
    (output / "complete.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report



STAGE_PROTOCOL = 1
STAGE_APPLICATION_ID = 0x47435331  # GCS1; never a published catalogue
STAGE_SCHEMA = """
CREATE TABLE ingestion_checkpoint(
 id INTEGER PRIMARY KEY CHECK(id=1), raw TEXT NOT NULL);
"""
MAX_BATCH_ROWS = 1000
MAX_BATCH_BYTES = 16 * 1024**2
SUMMARY_KEYS = {"archives": "archive_count", "records": "entries",
                "missing": "missing_references",
                "source_affine": "source_affine_references"}


def stage_checkpoint(db):
    rows = db.execute("SELECT id,raw FROM ingestion_checkpoint").fetchall()
    if len(rows) != 1 or rows[0][0] != 1:
        raise ValueError("Missing or invalid ingestion checkpoint")
    return json.loads(rows[0][1], object_pairs_hook=unique_pairs)


def commit_stage_batch(db, state, processed, complete=False):
    """Rows and continuation advance in exactly the same transaction."""
    next_state = dict(state, processed=processed, complete=complete)
    db.execute("UPDATE ingestion_checkpoint SET raw=? WHERE id=1",
               (packed(next_state),))
    db.commit()
    return next_state


def check_stage_prefix(db, counts, metadata_count):
    for section, (table, _) in TABLES.items():
        if db.execute("SELECT COUNT(*) FROM " + table).fetchone() != (counts[section],):
            raise ValueError("Checkpoint row count mismatch: " + section)
    if db.execute("SELECT COUNT(*) FROM metadata").fetchone() != (metadata_count,):
        raise ValueError("Checkpoint metadata count mismatch")


def resumable_stage(root, output, *, expected_manifest_sha256,
                    expected_summary_sha256, resume=False, batch_rows=1000):
    """Isolated metadata-only import prototype; never publishes a catalogue.

    Explicit resume uses an independently pinned manifest and summary,
    replays their committed prefix from the beginning and checks every
    typed projection before inserting more rows. No unverified byte offset,
    archive reads, or modification of an existing published catalogue.
    Single operator, trusted quiescent local inputs and stage only.
    """
    if type(batch_rows) is not int or not 1 <= batch_rows <= MAX_BATCH_ROWS:
        raise ValueError("Invalid transaction row budget")
    if type(resume) is not bool:
        raise ValueError("Explicit resume flag required")
    root, output = Path(root).resolve(), Path(output).resolve()
    if output == root or root in output.parents or output in root.parents:
        raise ValueError("Stage must be separate from reconstruction")
    manifest, summary_path = root/"manifest.json", root/"summary.json"
    size = manifest.stat().st_size
    if size > MAX_MANIFEST or summary_path.stat().st_size > MAX_VALUE:
        raise ValueError("Prototype input size budget exceeded")
    source_pin, summary_pin = pin(expected_manifest_sha256), pin(expected_summary_sha256)
    if file_digest(manifest) != source_pin or file_digest(summary_path) != summary_pin:
        raise ValueError("Stage source pin mismatch")
    summary = json.loads(summary_path.read_text(encoding="utf-8"), object_pairs_hook=unique_pairs)
    expected_counts = {section: natural(summary[key]) for section, key in SUMMARY_KEYS.items()}
    if any(n > MAX_ROWS[section] for section, n in expected_counts.items()):
        raise ValueError("Stage row budget exceeded")
    job = dict(protocol=STAGE_PROTOCOL, manifest_sha256=source_pin,
               manifest_bytes=size, summary_sha256=summary_pin,
               counts=expected_counts)
    database = output/"stage.sqlite3"
    if resume:
        if (not database.is_file() or database.is_symlink() or
                (output/"complete.json").exists() or
                (output/"catalogue.sqlite3").exists()):
            raise ValueError("Not an isolated resumable stage")
        if not 0 < database.stat().st_size <= MAX_DATABASE:
            raise ValueError("Stage database byte budget exceeded")
        for suffix in ("-wal", "-shm", "-journal"):
            sidecar = database.with_name(database.name+suffix)
            if sidecar.is_symlink() or (suffix != "-journal" and sidecar.exists()):
                raise ValueError("Unexpected stage sidecar")
    else:
        if shutil.disk_usage(output.parent).free < 3*size + 512*1024**2:
            raise ValueError("Insufficient scratch disk budget")
        output.mkdir(mode=0o700)
    # Resume must not silently recreate a missing file.
    uri = database.as_uri() + ("?mode=rw" if resume else "?mode=rwc")
    with closing(sqlite3.connect(uri, uri=True, timeout=5)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=FULL")
        if db.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
            raise ValueError("Unexpected stage journal mode")
        _configure_main_database_budget(db, new=not resume)
        if resume:
            _check_main_database_budget(db, database)
        if not resume:
            db.executescript("BEGIN IMMEDIATE;" + SCHEMA + INDEXES + STAGE_SCHEMA)
            db.execute(f"PRAGMA application_id={STAGE_APPLICATION_ID}")
            db.execute(f"PRAGMA user_version={STAGE_PROTOCOL}")
            db.execute("INSERT INTO ingestion_checkpoint VALUES(1,?)",
                       (packed(dict(job=job, processed=0, complete=False)),))
            db.commit()
        db.execute("BEGIN IMMEDIATE")
        with closing(sqlite3.connect(":memory:")) as reference:
            reference.executescript(SCHEMA + INDEXES + STAGE_SCHEMA)
            if schema_rows(db) != schema_rows(reference):
                raise ValueError("Unexpected stage schema")
        if (db.execute("PRAGMA application_id").fetchone() != (STAGE_APPLICATION_ID,) or
                db.execute("PRAGMA user_version").fetchone() != (STAGE_PROTOCOL,)):
            raise ValueError("Unexpected stage header identity")
        state = stage_checkpoint(db)
        if (not isinstance(state, dict) or set(state) != {"job", "processed", "complete"} or
                state["job"] != job or type(state["complete"]) is not bool):
            raise ValueError("Stage checkpoint identity mismatch")
        committed = natural(state["processed"])
        counts = Counter()
        metadata_count = processed = pending_rows = pending_bytes = 0
        prefix_checked = False

        def begin_next():
            db.execute("BEGIN IMMEDIATE")
            if stage_checkpoint(db) != state:
                raise ValueError("Stage checkpoint changed concurrently")

        with manifest.open(encoding="utf-8") as stream:
            for section, row in Stream(stream).entries():
                if section == "metadata":
                    key, value = row
                    raw = packed(value)
                    values = (key, raw)
                    lookup = ("SELECT * FROM metadata WHERE key=?", (key,))
                else:
                    table, order = TABLES[section]
                    seq = counts[section]
                    raw = packed(row)
                    values = row_values(section, row, seq, raw)
                    lookup = ("SELECT * FROM " + table + " WHERE " + order + "=?",
                              (seq + (section == "missing"),))
                    if seq >= expected_counts[section]:
                        raise ValueError("Manifest exceeds expected row count")
                if processed < committed:
                    if db.execute(*lookup).fetchone() != values:
                        raise ValueError("Committed stage prefix mismatch")
                else:
                    if not prefix_checked:
                        check_stage_prefix(db, counts, metadata_count)
                        prefix_checked = True
                    if state["complete"]:
                        raise ValueError("Completed stage has additional source rows")
                    row_bytes = len(raw)
                    if row_bytes > MAX_BATCH_BYTES:
                        raise ValueError("Stage row exceeds transaction byte budget")
                    if pending_rows and pending_bytes + row_bytes > MAX_BATCH_BYTES:
                        state = commit_stage_batch(db, state, processed)
                        begin_next()
                        pending_rows = pending_bytes = 0
                    if section == "metadata":
                        db.execute("INSERT INTO metadata VALUES (?,?)", values)
                    else:
                        add_row(db, section, row, counts[section], raw)
                    pending_rows += 1
                    pending_bytes += row_bytes
                if section == "metadata":
                    metadata_count += 1
                else:
                    counts[section] += 1
                processed += 1
                if pending_rows == batch_rows:
                    state = commit_stage_batch(db, state, processed)
                    begin_next()
                    pending_rows = pending_bytes = 0

        if processed < committed:
            raise ValueError("Checkpoint beyond source EOF")
        check_stage_prefix(db, counts, metadata_count)
        if any(counts[s] != expected_counts[s] for s in TABLES):
            raise ValueError("Manifest/summary count mismatch")
        if db.execute("SELECT raw FROM metadata WHERE key='payload_layout'").fetchone() != ('"sha256-v1"',):
            raise ValueError("Unsupported payload layout")
        if db.execute("""SELECT 1 FROM missing m JOIN occurrences o ON o.id=m.source
                         WHERE o.archive<>m.archive OR o.host IS NULL LIMIT 1""").fetchone():
            raise ValueError("Missing reference source identity mismatch")
        if db.execute("""SELECT 1 FROM affine a JOIN occurrences s ON s.id=a.source
                         JOIN occurrences t ON t.id=a.target
                         WHERE s.host IS NULL OR t.host IS NULL LIMIT 1""").fetchone():
            raise ValueError("Invalid affine occurrence identity")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or db.execute(
                "PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("Stage integrity check failed")
        if file_digest(manifest) != source_pin or file_digest(summary_path) != summary_pin:
            raise ValueError("Stage source changed during ingestion")
        if not state["complete"]:
            state = commit_stage_batch(db, state, processed, complete=True)
        else:
            db.rollback()
        _check_main_database_budget(db, database)
    return dict(result="STAGED", counts=expected_counts, processed=processed,
                previously_committed=committed, complete=True)



def stage_source_job(root, expected_manifest_sha256, expected_summary_sha256):
    """Read-only pinned source identity for independent verification."""
    root = Path(root).resolve()
    manifest, summary = root/"manifest.json", root/"summary.json"
    size = manifest.stat().st_size
    if size > MAX_MANIFEST or summary.stat().st_size > MAX_VALUE:
        raise ValueError("Stage source exceeds input budget")
    mp, sp = pin(expected_manifest_sha256), pin(expected_summary_sha256)
    if file_digest(manifest) != mp or file_digest(summary) != sp:
        raise ValueError("Stage source pin mismatch")
    data = json.loads(summary.read_text(encoding="utf-8"), object_pairs_hook=unique_pairs)
    counts = {section: natural(data[key]) for section, key in SUMMARY_KEYS.items()}
    if any(counts[s] > MAX_ROWS[s] for s in TABLES):
        raise ValueError("Stage source row budget exceeded")
    return dict(protocol=STAGE_PROTOCOL, manifest_sha256=mp,
                manifest_bytes=size, summary_sha256=sp, counts=counts)


def reject_stage_sidecars(database):
    for suffix in ("-journal", "-wal", "-shm"):
        path = database.with_name(database.name + suffix)
        if path.exists() or path.is_symlink():
            raise ValueError("Stage requires clean recovery before verification")


def check_source_projection(db, root, job):
    """Independent full readback, not the ingestion checkpoint's own assertion."""
    marker = dict(source_manifest_sha256=job["manifest_sha256"],
                  source_manifest_bytes=job["manifest_bytes"], counts=job["counts"])
    verify_legacy_rows(db, root/"manifest.json", marker, job["manifest_sha256"])
    if db.execute("SELECT raw FROM metadata WHERE key='payload_layout'").fetchone() != ('"sha256-v1"',):
        raise ValueError("Unsupported payload layout")
    if db.execute("""SELECT 1 FROM missing m JOIN occurrences o ON o.id=m.source
                     WHERE o.archive<>m.archive OR o.host IS NULL LIMIT 1""").fetchone():
        raise ValueError("Missing reference source identity mismatch")
    if db.execute("""SELECT 1 FROM affine a JOIN occurrences s ON s.id=a.source
                     JOIN occurrences t ON t.id=a.target
                     WHERE s.host IS NULL OR t.host IS NULL LIMIT 1""").fetchone():
        raise ValueError("Invalid affine occurrence identity")
    if file_digest(root/"summary.json") != job["summary_sha256"]:
        raise ValueError("Stage summary changed during verification")


def verified_stage_connection(root, stage, job):
    """Hold verified read snapshot; caller closes connection."""
    database = stage/"stage.sqlite3"
    if (database.is_symlink() or not database.is_file() or
            not 0 < database.stat().st_size <= MAX_DATABASE):
        raise ValueError("Invalid stage database")
    for name in ("complete.json", "catalogue.sqlite3"):
        if (stage/name).exists() or (stage/name).is_symlink():
            raise ValueError("Not an isolated stage")
    reject_stage_sidecars(database)
    db = sqlite3.connect(database.as_uri()+"?mode=ro", uri=True)
    try:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN")
        _check_main_database_budget(db, database)
        with closing(sqlite3.connect(":memory:")) as reference:
            reference.executescript(SCHEMA + INDEXES + STAGE_SCHEMA)
            if schema_rows(db) != schema_rows(reference):
                raise ValueError("Unexpected stage schema")
        if (db.execute("PRAGMA application_id").fetchone() != (STAGE_APPLICATION_ID,) or
                db.execute("PRAGMA user_version").fetchone() != (STAGE_PROTOCOL,)):
            raise ValueError("Unexpected stage header")
        state = stage_checkpoint(db)
        if (not isinstance(state, dict) or set(state) != {"job","processed","complete"} or
                state["job"] != job or state["complete"] is not True):
            raise ValueError("Stage checkpoint incomplete or wrong source")
        processed = natural(state["processed"])
        check_source_projection(db, root, job)
        if processed != sum(job["counts"].values()) + db.execute(
                "SELECT COUNT(*) FROM metadata").fetchone()[0]:
            raise ValueError("Completed stage checkpoint count mismatch")
        reject_stage_sidecars(database)
        return db
    except BaseException:
        db.close()
        raise


def verify_completed_stage(root, stage, *, expected_manifest_sha256,
                           expected_summary_sha256):
    root, stage = Path(root).resolve(), Path(stage).resolve()
    job = stage_source_job(root, expected_manifest_sha256, expected_summary_sha256)
    with closing(verified_stage_connection(root, stage, job)):
        digest = file_digest(stage/"stage.sqlite3")
        return dict(result="VERIFIED_STAGE", counts=job["counts"],
                    stage_sha256=digest, source_manifest_sha256=job["manifest_sha256"],
                    source_summary_sha256=job["summary_sha256"])


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish_stage(root, stage, output, *, expected_manifest_sha256,
                  expected_summary_sha256):
    """Prototype publication into an exclusive new directory; retain stage.

    Trusted quiescent local filesystem only. Publication is marker-last;
    failed output is retained, never repaired or overwritten automatically.
    No production deployment, physical quota or power-loss claim.
    """
    root, stage, output = map(lambda p: Path(p).resolve(), (root, stage, output))
    for protected in (root, stage):
        if output == protected or protected in output.parents or output in protected.parents:
            raise ValueError("Publication directory must be separate")
    job = stage_source_job(root, expected_manifest_sha256, expected_summary_sha256)
    source = stage/"stage.sqlite3"
    with closing(verified_stage_connection(root, stage, job)):
        source_size = source.stat().st_size
        if shutil.disk_usage(output.parent).free < 2*source_size + 512*1024**2:
            raise ValueError("Insufficient publication scratch budget")
        stage_digest = file_digest(source)
        output.mkdir(mode=0o700)
        database = output/"catalogue.sqlite3"
        # Snapshot is held and source is trusted/quiescent. Copy closed
        # rollback-journal database bytes, not its checkpoint sidecars.
        with source.open("rb") as src, database.open("xb") as dst:
            shutil.copyfileobj(src, dst, length=1024**2)
        if (file_digest(database) != stage_digest or
                file_digest(source) != stage_digest):
            raise ValueError("Stage copy fixity mismatch")
        reject_stage_sidecars(source)
        # Transform only the disposable copy, never the source stage.
        with closing(sqlite3.connect(database.as_uri()+"?mode=rw", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            _configure_main_database_budget(db)
            db.execute("BEGIN IMMEDIATE")
            db.execute("DROP TABLE ingestion_checkpoint")
            db.execute(f"PRAGMA application_id={APPLICATION_ID}")
            db.execute(f"PRAGMA user_version={CATALOGUE_VERSION}")
            db.commit()
        # Independently reopen and verify the final published representation.
        with closing(sqlite3.connect(database.as_uri()+"?mode=ro", uri=True)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("BEGIN")
            _check_main_database_budget(db, database)
            check_schema(db)
            if (db.execute("PRAGMA application_id").fetchone() != (APPLICATION_ID,) or
                    db.execute("PRAGMA user_version").fetchone() != (CATALOGUE_VERSION,)):
                raise ValueError("Publication header identity mismatch")
            check_source_projection(db, root, job)
        reject_stage_sidecars(database)
        if file_digest(source) != stage_digest:
            raise ValueError("Stage changed during publication")
        os.chmod(database, 0o400)
        with database.open("rb") as f:
            os.fsync(f.fileno())
        report = dict(result="PASS", catalogue_version=CATALOGUE_VERSION,
                      counts=job["counts"], source_manifest_bytes=job["manifest_bytes"],
                      source_manifest_sha256=job["manifest_sha256"],
                      source_summary_sha256=job["summary_sha256"],
                      source_stage_sha256=stage_digest,
                      row_roundtrip_verified=True, sqlite_integrity_verified=True,
                      database_bytes=database.stat().st_size,
                      database_sha256=file_digest(database))
        # Prepare and sync the full marker before making it visible.
        # Exclusive hard link prevents replacement, including after failure.
        prepared = output/"prepared.json"
        with prepared.open("x", encoding="utf-8") as f:
            f.write(json.dumps(report, indent=2)+"\n")
            f.flush()
            os.fchmod(f.fileno(), 0o400)
            os.fsync(f.fileno())
        sync_directory(output)
        sync_directory(output.parent)
        os.link(prepared, output/"complete.json")
        sync_directory(output)
    return report


def benchmark(output, **verification):
    """Read-only lookup diagnostics; sample real keys locally, emit no keys."""
    db = open_catalogue(output, **verification)
    try:
        db.execute("PRAGMA query_only=ON")
        queries = {}
        def check(name, sql, params):
            plan = [r[3] for r in db.execute("EXPLAIN QUERY PLAN " + sql, params)]
            started = perf_counter()
            rows = db.execute(sql, params).fetchall()
            queries[name] = dict(rows=len(rows), seconds=round(perf_counter()-started, 6),
                                 indexed_search=any("SEARCH" in p and "INDEX" in p for p in plan))
        first = db.execute("SELECT host,path,folded FROM occurrences WHERE host IS NOT NULL LIMIT 1").fetchone()
        if first:
            check("exact", "SELECT id FROM occurrences WHERE host=? AND path=? ORDER BY id LIMIT 50", first[:2])
            if first[2] is not None:
                check("case", "SELECT id FROM occurrences WHERE host=? AND folded=? ORDER BY id LIMIT 50", (first[0],first[2]))
        first = db.execute("SELECT reason,role,archive,id FROM missing ORDER BY id LIMIT 1").fetchone()
        if first:
            for column, value in zip(("reason", "role", "archive"), first[:3]):
                check(column, "SELECT id FROM missing WHERE "+column+"=? AND id>=? ORDER BY id LIMIT 50", (value,first[3]))
        return dict(queries=queries, sqlite_version=sqlite3.sqlite_version)
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = build_catalogue(args.root, args.output)
    report["benchmark"] = benchmark(args.output)
    import resource
    report["peak_process_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
