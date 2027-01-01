"""Geo22 bounded real-TAR pilot: immutable payloads and private static replay.

Run only on an explicitly authorised local working copy. Standard library only.
No archived programs are executed; no network retrieval or production selection.
"""
import argparse
import bz2
from collections import Counter, defaultdict
from datetime import datetime, timezone
import codecs
import gzip
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
from io import BytesIO
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import stat
from pathlib import Path
import posixpath
import re
import shutil
import tarfile
from urllib.parse import parse_qs, quote_from_bytes, unquote_to_bytes, urlencode, urljoin, urlsplit

MAX_ENTRIES = 10000
MAX_PAYLOAD = 512 * 1024**2
MAX_STREAM = 1024**3
MAX_TEXT = 8 * 1024**2
EXTEND_ENTRIES = 75000
EXTEND_PAYLOAD = 2 * 1024**3
EXTEND_STREAM = 2 * 1024**3
MAX_CATALOGUE = 100000
MAX_REFERENCES = 2000000
REDIRECT_EVIDENCE_LIMIT = 100000
MISSING_PAGE_SIZE = 50
CONFLICT_PREVIEW_SIZE = 8
HOST = re.compile(rb"[A-Za-z0-9][A-Za-z0-9.-]*\.[A-Za-z]{2,63}\Z")
CHARSET = re.compile(rb"<meta\b[^>]{0,2048}?\bcharset\s*=\s*['\"]?\s*([a-zA-Z0-9_.:-]+)", re.I)
CSS_URL = re.compile(r"url\(\s*(?:\"([^\"]*)\"|'([^']*)'|([^)\s]*))\s*\)|(@import\s+)(?:\"([^\"]*)\"|'([^']*)')", re.I)
ASSET_TYPES = {".gif": "image/gif", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
               ".png": "image/png", ".bmp": "image/bmp", ".webp": "image/webp",
               ".ico": "image/x-icon", ".wav": "audio/wav", ".mp3": "audio/mpeg",
               ".mid": "audio/midi", ".midi": "audio/midi", ".txt": "text/plain"}
CSP = ("default-src 'none'; img-src 'self'; style-src 'self' 'unsafe-inline'; "
       "media-src 'self'; font-src 'self'; frame-src 'self'; base-uri 'none'; "
       "form-action 'none'; object-src 'none'; script-src 'none'; "
       "sandbox allow-same-origin allow-downloads")

def digest_file(path):
    with path.open("rb") as f:
        return sha256_file(f)

def sha256_file(f):
    h = sha256()
    while chunk := f.read(1024 * 1024):
        h.update(chunk)
    return h.hexdigest()

def equal_files(first, second):
    """Verify duplicate bytes rather than relying on the hash alone."""
    with first.open("rb") as a, second.open("rb") as b:
        while True:
            left = a.read(1024 * 1024)
            right = b.read(1024 * 1024)
            if left != right:
                return False
            if not left:
                return True

class Bounded:
    def __init__(self, source, limit=MAX_STREAM):
        self.source, self.total, self.limit = source, 0, limit
    def read(self, size):
        data = self.source.read(min(size, self.limit - self.total + 1))
        self.total += len(data)
        if self.total > self.limit:
            raise ValueError("Decompressed TAR stream limit exceeded")
        return data

def historical_key(name):
    # No filesystem access based on archive names. Retain exact names in manifest.
    # One explicit TAR root wrapper is not part of the historical URL.
    if name.startswith(b"./"):
        name = name[2:]
    parts = name.rstrip(b"/").split(b"/")
    if len(parts) < 2 or not HOST.fullmatch(parts[0]) or any(
            p in (b"", b".", b"..") or b"\x00" in p for p in parts):
        return None
    return parts[0].lower().decode("ascii"), b"/" + b"/".join(parts[1:])

def kind(path):
    suffix = posixpath.splitext(path.split(b"?", 1)[0])[1].lower().decode("ascii", "ignore")
    if suffix in (".htm", ".html"):
        return "page.html"
    if suffix == ".css":
        return "style.css"
    return "asset" + (suffix if suffix in ASSET_TYPES else ".download")

def historic_url(host, path):
    # Interpret the first literal '?' as a candidate mirror query convention.
    # Explicit %3F requests are also resolved via the exact raw member name.
    stem, sep, query = path.partition(b"?")
    return "http://" + host + quote_from_bytes(stem, safe="/") + (
        "?" + quote_from_bytes(query, safe="=&;:+,%/?") if sep else "")

def decode_text(data, host, css=False):
    declared = None
    if css:
        m = re.match(rb'\s*@charset\s+["\']([^"\']+)["\']', data, re.I)
    else:
        m = CHARSET.search(data[:65536])
    if m:
        declared = m[1].decode("ascii", "replace")
    for marker, encoding in ((codecs.BOM_UTF8, "utf-8-sig"),
                             (codecs.BOM_UTF32_LE, "utf-32"), (codecs.BOM_UTF32_BE, "utf-32"),
                             (codecs.BOM_UTF16_LE, "utf-16"), (codecs.BOM_UTF16_BE, "utf-16")):
        if data.startswith(marker):
            return data.decode(encoding, "replace"), encoding, "BOM", declared
    if declared:
        try:
            enc = codecs.lookup(declared).name
            if enc in ("iso8859-1", "ascii"):
                enc = "cp1252"  # HTML browser-compatible interpretation
            return data.decode(enc), enc, "declared", declared
        except (LookupError, UnicodeError, TypeError):
            pass
    try:
        return data.decode("utf-8"), "utf-8", "valid UTF-8; no usable declaration", declared
    except UnicodeError:
        pass
    region = host.split(".")[0]
    encoding = {"jp": "cp932", "kr": "cp949", "tw": "big5", "hk": "big5",
                "cn": "gb18030", "ru": "cp1251"}.get(region, "cp1252")
    return data.decode(encoding, "replace"), encoding, "heuristic; review required", declared

class BaseFinder(HTMLParser):
    def __init__(self):
        super().__init__()
        self.base = None
    def handle_starttag(self, tag, attrs):
        if tag == "base" and self.base is None:
            self.base = dict(attrs).get("href")

class Presentation(HTMLParser):
    def __init__(self, rewrite):
        super().__init__(convert_charrefs=False)
        self.out, self.rewrite, self.in_style = [], rewrite, False
    def css(self, value):
        return rewrite_css(value, self.rewrite)
    def tag(self, tag, attrs, closing):
        a = dict(attrs)
        if tag == "base" or (tag == "meta" and (
                "charset" in a or (a.get("http-equiv") or "").lower() in
                ("content-type", "refresh", "content-security-policy", "set-cookie"))):
            return
        result = []
        for key, value in attrs:
            if key.startswith("on") or key in ("srcdoc", "srcset", "ping", "integrity"):
                continue
            if value is None:
                result.append(key)
                continue
            if key in ("href", "src", "background", "poster", "data", "longdesc",
                       "action", "formaction", "codebase", "archive"):
                value = self.rewrite(value, key)
            elif key == "style":
                value = self.css(value)
            result.append(key + '="' + escape(value, quote=True) + '"')
        self.out.append("<" + tag + (" " + " ".join(result) if result else "") + closing)
        if tag == "style":
            self.in_style = True
    def handle_starttag(self, tag, attrs):
        self.tag(tag, attrs, ">")
    def handle_startendtag(self, tag, attrs):
        self.tag(tag, attrs, "/>")
    def handle_endtag(self, tag):
        if tag != "base":
            self.out.append("</" + tag + ">")
        if tag == "style":
            self.in_style = False
    def handle_data(self, data):
        self.out.append(self.css(data) if self.in_style else data)
    def handle_entityref(self, name):
        self.out.append("&" + name + ";")
    def handle_charref(self, name):
        self.out.append("&#" + name + ";")
    def handle_comment(self, data):
        self.out.append("<!--" + data + "-->")
    def handle_decl(self, decl):
        self.out.append("<!" + decl + ">")

def rewrite_css(text, rewrite):
    def sub(m):
        if m.group(4):
            return m.group(4) + '"' + rewrite(m.group(5) or m.group(6) or "", "css-import") + '"'
        return 'url("' + rewrite(next((x for x in m.groups()[:3] if x is not None), ""), "css-url") + '")'
    return CSS_URL.sub(sub, text)

def page(title, body):
    return ('<!doctype html><html><head><meta charset="utf-8"><title>' +
            escape(title) + '</title></head><body>' + body + '</body></html>')

def reference_candidates(url, encoding, index, folded):
    """Return the first eligible candidate tier, without choosing an occurrence."""
    try:
        u = urlsplit(url)
        if u.scheme.lower() not in ("http", "https") or u.username or u.password or (
                u.port is not None and u.port not in (80, 443)):
            return [], "unsupported-url"
        host = u.hostname
        if not host:
            return [], "unsupported-url"
        host = host.lower()
        path = unquote_to_bytes(u.path or "/")
        paths = [path]
        try:
            alternate = path.decode("utf-8").encode(encoding)
            if alternate != path:
                paths.append(alternate)
        except (UnicodeError, LookupError):
            pass
        query = b"?" + u.query.encode("utf-8") if u.query else b""
        for p in paths:
            matches = index.get((host, p + query), [])
            if matches:
                return matches, "exact" if p == path else "charset-path"
            if not query and b"?" not in p:
                options = [p.rstrip(b"/") + b"/" + name for name in
                           (b"index.html", b"index.htm", b"Index.html", b"INDEX.HTM")]
                matches = [r for candidate in options for r in index.get((host, candidate), [])]
                if matches:
                    return matches, "directory-index"
        # Exact paths and exact index candidates always precede case fallback.
        if not query and b"?" not in path:
            for p in paths:
                matches = folded.get((host, p.lower()), [])
                if matches:
                    return matches, "unique-case"
                options = [p.rstrip(b"/").lower() + b"/" + name for name in
                           (b"index.html", b"index.htm")]
                matches = [r for candidate in options for r in folded.get((host, candidate), [])]
                if matches:
                    return matches, "unique-case-index"
    except (ValueError, UnicodeError):
        return [], "malformed-url"
    return [], "not-captured"


def reuse_base(base, objects):
    """Verify and link the existing immutable object store into a new build."""
    if not (base / "summary.json").is_file():
        raise ValueError("Base reconstruction is incomplete")
    with (base / "manifest.json").open(encoding="utf-8") as f:
        manifest = json.load(f)
    records = manifest["records"]
    archives = manifest["archives"]
    if (manifest["payload_layout"] != "sha256-v1" or len(archives) != 2 or
            len(records) > 2 * MAX_ENTRIES):
        raise ValueError("Expected a completed two-source sha256-v1 base")
    archive_pins = {a["sha256"] for a in archives}
    if len(archive_pins) != 2:
        raise ValueError("Invalid base source identities")
    stored, index, identities = {}, defaultdict(list), set()
    payload_size = 0
    for oid, row in enumerate(records):
        identity = (row["archive_sha256"], row["member_ordinal"])
        if (row["id"] != oid or identity in identities or identity[0] not in archive_pins or
                type(identity[1]) is not int or identity[1] < 0):
            raise ValueError("Invalid base occurrence identity")
        identities.add(identity)
        if "sha256" not in row:
            if "presentation" in row or "payload" in row:
                raise ValueError("Invalid base non-payload occurrence")
            continue
        digest, size = row["sha256"], row["size"]
        if not re.fullmatch(r"[0-9a-f]{64}", digest) or type(size) is not int or size < 0:
            raise ValueError("Invalid base payload identity")
        relative = Path("payloads") / "sha256" / digest[:2] / digest
        if row["payload"] != relative.as_posix():
            raise ValueError("Unexpected base payload path")
        payload_size += size
        if digest not in stored:
            original = base / relative
            if (original.resolve() != original or not original.is_file() or
                    original.stat().st_mode & 0o222 or original.stat().st_size != size or
                    digest_file(original) != digest):
                raise ValueError("Base payload fixity or immutability mismatch")
            obj = objects / digest[:2] / digest
            obj.parent.mkdir(exist_ok=True)
            os.link(original, obj, follow_symlinks=False)
            stored[digest] = size
        elif stored[digest] != size:
            raise ValueError("Inconsistent base payload size")
        if "presentation" in row:
            key = historical_key(bytes.fromhex(row["name_hex"]))
            if (key is None or key != (row["host"], bytes.fromhex(row["path_hex"])) or
                    row["presentation"] != f"r/{oid}/{kind(key[1])}" or
                    row["url"] != historic_url(*key)):
                raise ValueError("Invalid base presentation identity")
            index[key].append(row)
    if (payload_size != manifest["regular_payload_bytes"] or
            sum(stored.values()) != manifest["stored_payload_bytes"] or
            sum(a["entries"] for a in archives) != len(records)):
        raise ValueError("Base catalogue totals do not match")
    return archives, records, stored, index, payload_size


def choose_reference(matches, method, source_sha):
    """Select only within the canonical candidate tier, retaining ambiguity."""
    if not matches:
        return None, method
    same = [r for r in matches if r["archive_sha256"] == source_sha]
    if len({r["sha256"] for r in matches}) == 1:
        return (same or matches)[0], method
    if same and len({r["sha256"] for r in same}) == 1:
        return same[0], "same-source-" + method
    return None, "conflicting-candidates"


def dependency_identity(row):
    return row["archive_sha256"] + ":" + str(row["member_ordinal"])


def build(source, root, expected=None, *, additional=None, additional_expected=None,
          base=None, dependency_sink=None):
    # Optional synthetic observation only; no CLI or persisted graph yet.
    # A consumer must reject partial streams from a failed build.
    if dependency_sink is not None and not callable(dependency_sink):
        raise ValueError("Expected callable dependency sink")
    root = root.resolve()
    sources = [(source.resolve(strict=True), expected)]
    if additional is not None:
        sources.append((additional.resolve(strict=True), additional_expected))
    if root.exists() or any(not p.is_file() or root.is_relative_to(p.parent) for p, _ in sources):
        raise ValueError("Use a new working directory outside all source archive directories")
    extending = base is not None
    if extending:
        base = base.resolve(strict=True)
        if additional is not None or not expected or not source.name.endswith('.tar.bz2'):
            raise ValueError("Extend requires one pinned BZIP2 TAR source")
        if root.is_relative_to(base) or base.is_relative_to(root):
            raise ValueError("Expanded reconstruction must be separate from base")
    required = 8 if extending else len(sources) * 2
    if shutil.disk_usage(root.parent).free < required * 1024**3:
        raise ValueError(f"At least {required} GiB of free working space required")
    pins = [digest_file(p) for p, _ in sources]
    if len(set(pins)) != len(pins):
        raise ValueError("Duplicate source archive content")
    for (_, expected_pin), pin in zip(sources, pins):
        if expected_pin and pin.lower() != expected_pin.lower():
            raise ValueError("Source SHA-256 does not match supplied transfer hash")
    archives = []
    root.mkdir(mode=0o700)
    raw = root / "payloads"; raw.mkdir()
    objects = raw / "sha256"; objects.mkdir()
    stored = {}
    site = root / "site"; site.mkdir()
    records, index, payload_size = [], defaultdict(list), 0
    reused_count = reused_bytes = 0
    base_missing = None
    if extending:
        archives, records, stored, index, payload_size = reuse_base(base, objects)
        if pins[0] in {a["sha256"] for a in archives}:
            raise ValueError("Archive already present in base")
        reused_count, reused_bytes = len(stored), sum(stored.values())
        base_missing = len(records)
    entry_limit = EXTEND_ENTRIES if extending else MAX_ENTRIES
    payload_limit = EXTEND_PAYLOAD if extending else MAX_PAYLOAD
    stream_limit = EXTEND_STREAM if extending else MAX_STREAM
    reference_limit = MAX_REFERENCES if extending else 100000 * len(sources)
    for (source, _), pin in zip(sources, pins):
        before_bytes, before_entries = payload_size, len(records)
        opener = bz2.open if extending else gzip.open
        with opener(source, "rb") as compressed:
            stream = Bounded(compressed, stream_limit)
            with tarfile.open(fileobj=stream, mode="r|", encoding="utf-8", errors="surrogateescape") as tar:
                for member_ordinal, member in enumerate(tar):
                    ordinal = len(records)
                    if member_ordinal >= entry_limit or ordinal >= MAX_CATALOGUE:
                        raise ValueError("Member count limit exceeded")
                    name = member.name.encode("utf-8", "surrogateescape")
                    row = dict(id=ordinal, archive_sha256=pin, member_ordinal=member_ordinal,
                               name=member.name, name_hex=name.hex(),
                               type_hex=member.type.hex(), size=member.size, mode=member.mode,
                               uid=member.uid, gid=member.gid, uname=member.uname, gname=member.gname,
                               mtime=member.mtime, offset=member.offset, offset_data=member.offset_data,
                               linkname=member.linkname, pax=member.pax_headers)
                    records.append(row)
                    if not member.isfile():
                        continue
                    payload_size += member.size
                    if member.size < 0 or payload_size - before_bytes > payload_limit:
                        raise ValueError("Regular-file payload limit exceeded")
                    h, n = sha256(), 0
                    # A single staging file, never named from an archive path.
                    incoming = raw / ".incoming"
                    with tar.extractfile(member) as inp, incoming.open("xb") as out:
                        while chunk := inp.read(1024 * 1024):
                            n += len(chunk); h.update(chunk); out.write(chunk)
                    if n != member.size:
                        raise ValueError("Truncated member")
                    digest = h.hexdigest()
                    obj = objects / digest[:2] / digest
                    if digest in stored:
                        if stored[digest] != n or not equal_files(incoming, obj):
                            raise ValueError("Conflicting bytes for identical payload digest")
                        incoming.unlink()
                    else:
                        obj.parent.mkdir(exist_ok=True)
                        # No destination may pre-exist on the new-object path.
                        if obj.exists():
                            raise ValueError("Unexpected pre-existing payload object")
                        incoming.rename(obj)
                        obj.chmod(0o400)
                        stored[digest] = n
                    row.update(sha256=digest, payload=obj.relative_to(root).as_posix())
                    key = historical_key(name)
                    if key:
                        host, path = key
                        row.update(host=host, path_hex=path.hex(), url=historic_url(host, path),
                                   presentation=f"r/{ordinal}/{kind(path)}")
                        index[key].append(row)
            # Drain the compressed stream to EOF, including TAR padding.
            while stream.read(1024 * 1024):
                pass
        if digest_file(source) != pin:
            raise ValueError("Source changed during extraction")
        archive = dict(sha256=pin, archive_bytes=source.stat().st_size,
                       entries=len(records)-before_entries,
                       regular_payload_bytes=payload_size-before_bytes)
        archive["bzip2_stream_bytes" if extending else "gzip_stream_bytes"] = stream.total
        archives.append(archive)
    # Check all original sources again after extraction of the complete batch.
    for (source, _), pin in zip(sources, pins):
        if digest_file(source) != pin:
            raise ValueError("Source changed during batch extraction")
    # Verify every unique object from disk. Duplicate occurrences were
    # compared byte-for-byte before discarding only the temporary copy.
    for digest, size in stored.items():
        obj = objects / digest[:2] / digest
        if obj.stat().st_size != size or digest_file(obj) != digest:
            raise ValueError("Extracted payload fixity mismatch")
    stored_bytes = sum(stored.values())
    missing, sites = [], defaultdict(list)
    resolution = Counter()
    folded = defaultdict(list)
    for (host, path), rows in index.items():
        # Never fold a query or a literal question-mark filename.
        if b"?" not in path:
            folded[host, path.lower()].extend(rows)

    source_affine = []
    base_resolution = Counter()
    observed_references = observed_sources = 0
    def emit_reference(ref, role, url, tier, method, target, cross_archive):
        nonlocal observed_references, reference_ordinal
        if dependency_sink is None:
            return
        if observed_references >= reference_limit:
            raise ValueError("Dependency observation reference limit exceeded")
        observed_references += 1
        reference_ordinal += 1
        dependency_sink(dict(event="reference", source_identity=source_identity,
                             ordinal=reference_ordinal, ref=ref, target=url,
                             role=role, charset=encoding, tier=tier, method=method,
                             selected_identity=dependency_identity(target) if target else None,
                             selected_sha256=target["sha256"] if target else None,
                             cross_archive_only=cross_archive))

    for row in records:
        if "presentation" not in row:
            continue
        name = row["presentation"]
        dest = site / name; dest.parent.mkdir(parents=True)
        datafile = root / row["payload"]
        if not name.endswith(("/page.html", "/style.css")):
            shutil.copyfile(datafile, dest)
            continue
        source_identity = dependency_identity(row) if dependency_sink is not None else None
        reference_ordinal = 0
        if dependency_sink is not None:
            observed_sources += 1
            dependency_sink(dict(event="source-start", source_identity=source_identity,
                                 payload_sha256=row["sha256"],
                                 kind="css" if name.endswith("/style.css") else "html"))
        if row["size"] > MAX_TEXT:
            row["presentation_skipped"] = "text size limit"
            dest.write_text(page("Preserved, not rendered", "<p>Text exceeds pilot rendering limit.</p>"), encoding="utf-8")
            if dependency_sink is not None:
                dependency_sink(dict(event="source-end", source_identity=source_identity,
                                     coverage="skipped-text-limit", references=0, charset=None))
            continue
        css = name.endswith("/style.css")
        data = datafile.read_bytes()
        text, encoding, confidence, declared = decode_text(data, row["host"], css)
        row.update(charset=encoding, charset_confidence=confidence, declared_charset=declared)
        base = row["url"]
        if not css:
            finder = BaseFinder(); finder.feed(text); finder.close()
            if finder.base:
                try:
                    base = urljoin(base, finder.base)
                except ValueError:
                    pass
        def rewrite(ref, role):
            ref = ref.strip()
            original_ref = ref
            if ref.startswith("#"):
                emit_reference(ref, role, ref, "local-fragment", "local-fragment", None, False)
                return ref
            try:
                url = urljoin(base, ref)
                matches, tier = reference_candidates(url, encoding, index, folded)
                target, method = choose_reference(matches, tier, row["archive_sha256"])
                fragment = urlsplit(url).fragment
            except (ValueError, UnicodeError):
                url, target, fragment, method = ref, None, "", "malformed-url"
                tier = method
            resolution[method] += 1
            if base_missing is not None and row['id'] < base_missing:
                base_resolution[method] += 1
            if target:
                if method.startswith("same-source-"):
                    if len(source_affine) >= reference_limit:
                        raise ValueError("Source-affine audit limit exceeded")
                    source_affine.append(dict(source_id=row["id"], target_id=target["id"],
                                              target=url, role=role, method=method,
                                              ref=original_ref))
                # Count only links that require another archive, not duplicates
                # where an equivalent occurrence also exists in the source.
                key = (target["host"], bytes.fromhex(target["path_hex"]))
                cross_archive = not any(r["archive_sha256"] == row["archive_sha256"]
                                        for r in index[key])
                if cross_archive:
                    resolution["cross-archive-only"] += 1
                emit_reference(ref, role, url, tier, method, target, cross_archive)
                relative = posixpath.relpath(target["presentation"], posixpath.dirname(name))
                return relative + ("#" + fragment if fragment else "")
            emit_reference(ref, role, url, tier, method, None, False)
            if len(missing) >= reference_limit:
                raise ValueError("Missing-reference report limit exceeded")
            missing.append(dict(id=len(missing)+1, source=row["url"], source_id=row["id"],
                                source_archive_sha256=row["archive_sha256"], target=url,
                                role=role, reason=method, ref=original_ref))
            if role == "href":
                return "../../missing.html#m" + str(len(missing))
            return "../../not-captured"
        if css:
            text = re.sub(r'^\s*@charset\s+["\'][^"\']+["\']\s*;', "", text, flags=re.I)
            result = '@charset "UTF-8";\n' + rewrite_css(text, rewrite)
        else:
            parser = Presentation(rewrite); parser.feed(text); parser.close()
            result = "".join(parser.out)
            # Retain original doctype position; HTTP also supplies explicit UTF-8.
            result = re.sub(r"(<head\b[^>]*>)", r'\1<meta charset="utf-8">', result, count=1, flags=re.I)
            key = bytes.fromhex(row["path_hex"]).split(b"/")[1]
            sites[(row["host"], key)].append(row)
        dest.write_text(result, encoding="utf-8", errors="replace")
        if dependency_sink is not None:
            dependency_sink(dict(event="source-end", source_identity=source_identity,
                                 coverage="parser-complete", references=reference_ordinal,
                                 charset=encoding))
    body = '<h1>GeoCities - Private Archive Pilot</h1><p>Original bytes retained by SHA-256 with separate occurrence records. Capture dates unknown.</p><p><a href="missing.html">Missing resources</a></p>'
    for (host, key), rows in sorted(sites.items()):
        label = key.decode("utf-8", "replace")
        body += "<h2>" + escape(host + "/" + label) + "</h2><ul>"
        def order(r):
            return (not bool(re.search(r"/index\.html?(?:\?|$)", r["url"], re.I)), r["url"], r["id"])
        for row in sorted(rows, key=order):
            body += '<li><a href="' + row["presentation"] + '">' + escape(row["url"]) + "</a></li>"
        body += "</ul>"
    (site/"index.html").write_text(page("GeoCities private directory", body), encoding="utf-8")
    report = '<h1>Missing or unavailable references</h1><p><a href="index.html">Directory</a>. No live fallback.</p><ol>'
    for m in missing:
        report += '<li id="m%d">%s - %s (%s)</li>' % (m["id"], escape(m["source"]), escape(m["target"]), escape(m["role"]))
    (site/"missing.html").write_text(page("Missing resources", report+"</ol>"), encoding="utf-8", errors="replace")
    manifest = dict(payload_layout="sha256-v1", archives=archives, regular_payload_bytes=payload_size,
                    stored_payload_bytes=stored_bytes,
                    records=records, missing=missing, source_affine=source_affine, resolution_counts=dict(resolution))
    if len(archives) == 1:
        manifest.update(archive_sha256=pins[0], archive_bytes=archives[0]["archive_bytes"],
                        gzip_stream_bytes=archives[0]["gzip_stream_bytes"])
    with (root/"manifest.json").open("w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=True)
        f.write("\n")
    summary = dict(archive_count=len(archives), archives=archives, resolution_counts=dict(resolution),
                   source_affine_references=len(source_affine),
                   entries=len(records), regular_files=sum("sha256" in r for r in records),
                   distinct_payloads=len(stored), payload_layout="sha256-v1",
                   payload_bytes=payload_size, stored_payload_bytes=stored_bytes,
                   deduplicated_payload_bytes=payload_size-stored_bytes, hosts=dict(Counter(r["host"] for r in records if "host" in r)),
                   sites=len(sites), html_pages=sum(map(len, sites.values())), missing_references=len(missing),
                   charsets=dict(Counter(r["charset"] for r in records if "charset" in r)),
                   conflicting_keys=sum(len({r["sha256"] for r in rs}) > 1 for rs in index.values()))
    if len(archives) == 1:
        summary["archive_sha256"] = pins[0]
    if extending:
        summary.update(reused_base_objects=reused_count, reused_base_bytes=reused_bytes,
                       new_objects=len(stored)-reused_count,
                       new_object_bytes=stored_bytes-reused_bytes,
                       base_reference_resolution_counts=dict(base_resolution))
    (root/"summary.json").write_text(json.dumps(summary, indent=2)+"\n")
    print(json.dumps(summary, indent=2), flush=True)
    if dependency_sink is not None:
        dependency_sink(dict(event="build-end", protocol=1, sources=observed_sources,
                             references=observed_references))
    return summary


def verify_workspace(root):
    """Read-only integrity verification of a completed reconstruction workspace.

    Checks the manifest/summary relationship, archive identities and counts,
    source-member uniqueness, exact payload objects and their SHA-256 digests,
    derived presentation files, and missing/source-affine reference identities.
    It does not re-extract archives, alter files, or prove historical fidelity.
    """
    root = Path(root).resolve()
    manifest_path, summary_path = root / "manifest.json", root / "summary.json"
    for path in (manifest_path, summary_path):
        if path.is_symlink() or not path.is_file():
            raise ValueError("Incomplete reconstruction metadata")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or not isinstance(summary, dict):
        raise ValueError("Invalid reconstruction metadata")
    if manifest.get("payload_layout") != "sha256-v1" or summary.get("payload_layout") != "sha256-v1":
        raise ValueError("Unsupported payload layout")
    archives = manifest.get("archives")
    if not isinstance(archives, list) or not archives or len(archives) > MAX_CATALOGUE:
        raise ValueError("Invalid archive description")
    pins, archive_entries = [], {}
    for archive in archives:
        if not isinstance(archive, dict):
            raise ValueError("Invalid archive description")
        pin = archive.get("sha256")
        if not isinstance(pin, str) or not re.fullmatch(r"[0-9a-f]{64}", pin) or pin in pins:
            raise ValueError("Invalid archive identity")
        entries = archive.get("entries")
        if type(entries) is not int or not 0 <= entries <= MAX_CATALOGUE:
            raise ValueError("Invalid archive entry count")
        regular_bytes = archive.get("regular_payload_bytes")
        if type(regular_bytes) is not int or regular_bytes < 0:
            raise ValueError("Invalid archive payload byte count")
        pins.append(pin)
        archive_entries[pin] = entries
    if len(archives) == 1 and manifest.get("archive_sha256") != pins[0]:
        raise ValueError("Single-archive manifest pin mismatch")
    records = manifest.get("records")
    if not isinstance(records, list) or len(records) > MAX_CATALOGUE:
        raise ValueError("Invalid reconstruction records")
    expected_objects, stored = set(), {}
    archive_counts, seen_identities = Counter(), set()
    regular_rows = payload_bytes = 0
    presentation_paths, page_rows, site_keys = set(), 0, set()
    record_by_id = {}
    for index, row in enumerate(records):
        if not isinstance(row, dict) or row.get("id") != index:
            raise ValueError("Invalid reconstruction record identity")
        pin = row.get("archive_sha256")
        ordinal = row.get("member_ordinal")
        if pin not in archive_entries or type(ordinal) is not int or ordinal < 0:
            raise ValueError("Invalid source-member identity")
        if (pin, ordinal) in seen_identities:
            raise ValueError("Duplicate source-member identity")
        seen_identities.add((pin, ordinal))
        archive_counts[pin] += 1
        record_by_id[index] = row
        if "sha256" in row:
            digest, size = row["sha256"], row.get("size")
            if (not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
                    or type(size) is not int or size < 0):
                raise ValueError("Invalid payload identity")
            payload_path = f"payloads/sha256/{digest[:2]}/{digest}"
            if row.get("payload") != payload_path:
                raise ValueError("Invalid payload object path")
            if digest in stored and stored[digest] != size:
                raise ValueError("Conflicting sizes for one payload digest")
            stored[digest] = size
            expected_objects.add(payload_path)
            regular_rows += 1
            payload_bytes += size
        elif "payload" in row:
            raise ValueError("Payload path without a digest")
        if "presentation" in row:
            host, path_hex = row.get("host"), row.get("path_hex")
            if not isinstance(host, str) or not host or not isinstance(path_hex, str):
                raise ValueError("Invalid presentation identity")
            try:
                path = bytes.fromhex(path_hex)
            except ValueError as error:
                raise ValueError("Invalid presentation path") from error
            if not path.startswith(b"/") or b"\x00" in path:
                raise ValueError("Invalid presentation path")
            expected = f"r/{index}/{kind(path)}"
            if row["presentation"] != expected or expected in presentation_paths:
                raise ValueError("Invalid presentation path")
            presentation_paths.add(expected)
            if expected.endswith("/page.html") and "presentation_skipped" not in row:
                page_rows += 1
                parts = path.split(b"/")
                site_keys.add((host, parts[1] if len(parts) > 1 else b""))
    if archive_counts != Counter(archive_entries):
        raise ValueError("Archive entry counts do not match records")

    raw = root / "payloads"
    if raw.is_symlink() or not raw.is_dir():
        raise ValueError("Missing payload directory")
    observed_objects = set()
    for directory, dirs, files in os.walk(raw, followlinks=False):
        for name in dirs:
            if (Path(directory) / name).is_symlink():
                raise ValueError("Symlink in payload directory")
        for name in files:
            path = Path(directory) / name
            rel = path.relative_to(root).as_posix()
            if path.is_symlink() or not path.is_file() or rel not in expected_objects:
                raise ValueError("Unexpected payload object")
            observed_objects.add(rel)
    if observed_objects != expected_objects:
        raise ValueError("Missing payload object")
    for rel in sorted(expected_objects):
        path = root / rel
        if path.stat().st_size != stored[path.name] or digest_file(path) != path.name:
            raise ValueError("Payload object fixity mismatch")

    site = root / "site"
    if site.is_symlink() or not site.is_dir():
        raise ValueError("Missing presentation directory")
    expected_site = {"index.html", "missing.html"} | presentation_paths
    observed_site = set()
    for directory, dirs, files in os.walk(site, followlinks=False):
        for name in dirs:
            if (Path(directory) / name).is_symlink():
                raise ValueError("Symlink in presentation directory")
        for name in files:
            path = Path(directory) / name
            rel = path.relative_to(site).as_posix()
            if path.is_symlink() or not path.is_file() or rel not in expected_site:
                raise ValueError("Unexpected presentation file")
            observed_site.add(rel)
    if observed_site != expected_site:
        raise ValueError("Missing presentation file")

    missing = manifest.get("missing")
    if not isinstance(missing, list) or len(missing) > MAX_REFERENCES:
        raise ValueError("Invalid missing-reference report")
    for expected_id, item in enumerate(missing, 1):
        if not isinstance(item, dict) or item.get("id") != expected_id:
            raise ValueError("Invalid missing-reference identity")
        source = record_by_id.get(item.get("source_id"))
        if (source is None or item.get("source_archive_sha256") != source["archive_sha256"]
                or item.get("reason") not in ("not-captured", "conflicting-candidates",
                                               "unsupported-url", "malformed-url")
                or not isinstance(item.get("role"), str) or not item["role"]
                or not isinstance(item.get("target"), str)
                or ("ref" in item and not isinstance(item["ref"], str))):
            raise ValueError("Invalid missing-reference details")
    affine = manifest.get("source_affine")
    if not isinstance(affine, list) or len(affine) > MAX_REFERENCES:
        raise ValueError("Invalid source-affine report")
    for item in affine:
        if (not isinstance(item, dict)
                or item.get("source_id") not in record_by_id
                or item.get("target_id") not in record_by_id
                or not isinstance(item.get("role"), str) or not item["role"]
                or not isinstance(item.get("method"), str) or not item["method"]
                or not isinstance(item.get("target"), str)
                or ("ref" in item and not isinstance(item["ref"], str))):
            raise ValueError("Invalid source-affine details")

    checks = {
        "archive_count": len(archives), "entries": len(records),
        "regular_files": regular_rows, "distinct_payloads": len(stored),
        "payload_bytes": payload_bytes, "stored_payload_bytes": sum(stored.values()),
        "deduplicated_payload_bytes": payload_bytes - sum(stored.values()),
        "missing_references": len(missing), "source_affine_references": len(affine),
        "html_pages": page_rows, "sites": len(site_keys),
    }
    for key, expected in checks.items():
        if summary.get(key) != expected:
            raise ValueError("Summary mismatch: " + key)
    if "archive_sha256" in summary and len(archives) == 1 and summary["archive_sha256"] != pins[0]:
        raise ValueError("Summary single-archive pin mismatch")
    if "archives" in summary and summary["archives"] != archives:
        raise ValueError("Summary archive description mismatch")
    if "hosts" in summary:
        if summary["hosts"] != dict(Counter(r["host"] for r in records if "host" in r)):
            raise ValueError("Summary host counts mismatch")
    if "charsets" in summary:
        if summary["charsets"] != dict(Counter(r["charset"] for r in records if "charset" in r)):
            raise ValueError("Summary charset counts mismatch")
    if "conflicting_keys" in summary:
        buckets = defaultdict(set)
        for row in records:
            if "host" in row and "path_hex" in row and "sha256" in row:
                try:
                    path = bytes.fromhex(row["path_hex"])
                except ValueError as error:
                    raise ValueError("Invalid record path") from error
                buckets[row["host"], path].add(row["sha256"])
        if summary["conflicting_keys"] != sum(len(v) > 1 for v in buckets.values()):
            raise ValueError("Summary conflicting-key count mismatch")
    return dict(result="PASS", archives=len(archives), records=len(records),
                regular_files=regular_rows, distinct_payloads=len(stored),
                payload_bytes=payload_bytes, payload_objects_verified=len(stored),
                presentation_files_verified=len(presentation_paths),
                missing_references=len(missing), source_affine_references=len(affine),
                manifest_sha256=digest_file(manifest_path),
                summary_sha256=digest_file(summary_path))


def reference_form(value):
    text = value.strip()
    if not text: return "empty"
    if text.startswith("#"): return "fragment"
    if text.startswith("//"): return "protocol_relative"
    scheme = re.match(r"^([A-Za-z][A-Za-z0-9+.-]*):", text)
    if scheme:
        name = scheme.group(1).lower()
        if name == "http": return "absolute_http"
        if name == "https": return "absolute_https"
        return "other_scheme"
    if "\\" in text: return "backslash_path"
    if text.startswith("/"): return "root_relative"
    if text.startswith(("./", "../")) or text in (".", ".."):
        return "dot_relative"
    if text.startswith("?"): return "query_only"
    return "relative"


def address_path_shape(path):
    parts = path.lstrip(b"/").split(b"/")
    if len(parts) >= 3 and re.fullmatch(rb"[0-9]{4}", parts[1]):
        return "neighbourhood_two_part"
    if len(parts) >= 4 and re.fullmatch(rb"[0-9]{4}", parts[2]):
        return "neighbourhood_three_part"
    if len(parts) == 1 or not path.strip(b"/"):
        return "host_root"
    return "username_or_directory"


def reference_host_relation(source_host, target_host):
    if not target_host:
        return "invalid"
    if target_host == source_host:
        return "same_host"
    if source_host and (target_host == "www." + source_host or
                        source_host == "www." + target_host):
        return "bare_www_swap"
    def geocities(host):
        return host == "geocities.com" or host.endswith(".geocities.com")
    if target_host and source_host and geocities(target_host) and geocities(source_host):
        return "geocities_family_other"
    if bool(target_host and geocities(target_host)) != bool(
            source_host and geocities(source_host)):
        return "geocities_vs_external"
    return "external_other"


def parse_meta_refresh(content):
    """Parse a meta refresh content attribute without applying or following it.

    Deliberately records non-standard delay separators (missing, colon, comma)
    and leading-dot delays rather than silently normalising them into browser
    equivalence. Syntax labels are parser-dependent observations.
    """
    if content is None:
        return dict(delay=None, separator="missing", syntax="missing-content", target=None)
    text = content.strip()
    if not text:
        return dict(delay=None, separator="missing", syntax="empty-content", target=None)
    delay_match = re.match(r"([0-9]+(?:\.[0-9]*)?|\.[0-9]+)", text)
    if not delay_match:
        return dict(delay=None, separator="missing", syntax="unparsed-content", target=None)
    delay = delay_match.group(1)
    rest = text[delay_match.end():]
    separator_match = re.match(r"\s*([;:,]?)", rest)
    separator = separator_match.group(1) or "missing"
    rest = rest[separator_match.end():].lstrip()
    if not rest:
        if separator == ";":
            syntax = "delay-only"
        elif separator == "missing":
            syntax = "delay-only-no-separator"
        else:
            syntax = "delay-only-nonstandard-separator"
        return dict(delay=delay, separator=separator, syntax=syntax, target=None)
    url_match = re.match(r"(?i)url\s*=\s*", rest)
    if not url_match:
        return dict(delay=delay, separator=separator, syntax="unparsed-trailing", target=None)
    after = rest[url_match.end():]
    if not after:
        return dict(delay=delay, separator=separator, syntax="empty-target", target=None)
    if after[0] in "'\"":
        quote = after[0]
        end = after.find(quote, 1)
        if end < 0:
            target, syntax = after[1:].strip(), "quoted-unterminated"
        else:
            target, syntax = after[1:end].strip(), "quoted"
            if after[end + 1:].strip():
                syntax = "quoted-trailing"
    else:
        target = re.split(r"[\s;]", after.strip(), maxsplit=1)[0]
        syntax = "unquoted"
    variants = []
    if separator != ";":
        variants.append("separator-" + separator)
    if delay.startswith("."):
        variants.append("leading-dot-delay")
    if variants:
        syntax = "nonstandard-" + "+".join(variants) + "-" + syntax
    if not target:
        return dict(delay=delay, separator=separator, syntax="empty-target", target=None)
    return dict(delay=delay, separator=separator, syntax=syntax, target=target)


class MetaRefreshParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.base = None
        self.events = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "base" and self.base is None and values.get("href") is not None:
            self.base = values.get("href")
        if tag == "meta" and (values.get("http-equiv") or "").strip().lower() == "refresh":
            self.events.append(dict(content_present="content" in values,
                                    content=values.get("content")))


def redirect_audit(root, evidence_path=None):
    """Read-only observation of authored HTML meta-refresh evidence.

    Never follows targets, changes presentation or fetches the network. Emits
    aggregate counts only on stdout; optional JSONL evidence is written outside
    the workspace with exclusive creation and contains private historical data.
    """
    root = Path(root).resolve()
    manifest_path = root / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("Incomplete reconstruction metadata")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    records = manifest.get("records")
    if not isinstance(records, list):
        raise ValueError("Invalid reconstruction metadata")
    target_path = None
    if evidence_path is not None:
        target_path = Path(evidence_path).resolve(strict=False)
        if target_path == root or root in target_path.parents:
            raise ValueError("Evidence file must be outside the reconstruction workspace")
        if not target_path.parent.is_dir():
            raise ValueError("Evidence output directory does not exist")
    index, folded = defaultdict(list), defaultdict(list)
    for row in records:
        if not isinstance(row, dict) or "host" not in row or "path_hex" not in row:
            continue
        try:
            path = bytes.fromhex(row["path_hex"])
        except (TypeError, ValueError) as error:
            raise ValueError("Invalid record path") from error
        index[(row["host"], path)].append(row)
        if b"?" not in path:
            folded[(row["host"], path.lower())].append(row)
    summary = dict(
        scope="aggregate-meta-refresh-evidence", result="PASS",
        note=("Read-only parser-dependent observation of authored HTML meta-refresh "
              "elements. Targets are not followed or applied; HTTP Location headers "
              "are absent; archive mtime is metadata, not capture time."),
        records=len(records), pages_scanned=0, pages_skipped_text_limit=0,
        pages_parser_error=0, pages_with_refresh=0, meta_refresh_elements=0,
        target_elements=0, no_target_elements=0, syntax={}, separators={},
        delay_buckets={}, target_forms={}, statuses={}, host_relations={},
        source_path_shapes={}, target_path_shapes={}, identity_transitions={},
        identity_shape_change_targets=0, evidence_records=0)
    counters = {key: Counter() for key in (
        "syntax", "separators", "delay_buckets", "target_forms", "statuses",
        "host_relations", "source_path_shapes", "target_path_shapes",
        "identity_transitions")}
    evidence_handle = None
    evidence_created = False
    try:
        if target_path is not None:
            fd = os.open(str(target_path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            evidence_created = True
            evidence_handle = os.fdopen(fd, "w", encoding="utf-8")
        for row in records:
            if not isinstance(row, dict) or not row.get("presentation", "").endswith("/page.html"):
                continue
            if row.get("presentation_skipped"):
                summary["pages_skipped_text_limit"] += 1
                continue
            payload = row.get("payload")
            digest = row.get("sha256")
            if not isinstance(payload, str):
                raise ValueError("Missing presentation payload")
            parts = Path(payload).parts
            if (len(parts) != 4 or parts[:2] != ("payloads", "sha256") or
                    not isinstance(digest, str) or len(digest) != 64 or
                    parts[2] != digest[:2] or parts[3] != digest):
                raise ValueError("Invalid presentation payload path")
            data_path = root / payload
            if any(p.is_symlink() for p in (data_path, *data_path.parents)):
                raise ValueError("Invalid payload path")
            data = data_path.read_bytes()
            if len(data) > MAX_TEXT:
                raise ValueError("Redirect audit text size limit")
            summary["pages_scanned"] += 1
            if not re.search(rb"http-equiv", data, re.I):
                continue
            text, encoding, _, _ = decode_text(data, row["host"], css=False)
            parser = MetaRefreshParser()
            try:
                parser.feed(text)
                parser.close()
            except Exception:
                summary["pages_parser_error"] += 1
            if not parser.events:
                continue
            summary["pages_with_refresh"] += 1
            base = row["url"]
            if parser.base:
                try:
                    base = urljoin(base, parser.base)
                except ValueError:
                    pass
            source_shape = address_path_shape(bytes.fromhex(row["path_hex"]))
            source_identity = row["archive_sha256"] + ":" + str(row["member_ordinal"])
            for event in parser.events:
                summary["meta_refresh_elements"] += 1
                parsed = parse_meta_refresh(
                    event["content"] if event["content_present"] else None)
                syntax = parsed["syntax"]
                counters["syntax"][syntax] += 1
                counters["separators"][parsed["separator"]] += 1
                if parsed["delay"] is None:
                    counters["delay_buckets"]["invalid"] += 1
                elif "." in parsed["delay"]:
                    counters["delay_buckets"]["fractional"] += 1
                elif re.fullmatch(r"0+(?:\.0+)?", parsed["delay"]):
                    counters["delay_buckets"]["zero"] += 1
                else:
                    counters["delay_buckets"]["positive"] += 1
                target_ref = parsed["target"]
                if target_ref is None:
                    summary["no_target_elements"] += 1
                    record = dict(
                        evidence_version=1, evidence_type="html-meta-refresh",
                        source_id=row["id"], source_identity=source_identity,
                        source_archive_sha256=row["archive_sha256"],
                        source_url=row["url"], source_mtime=row.get("mtime"),
                        source_payload_sha256=digest,
                        raw_content=event["content"] if event["content_present"] else None,
                        delay=parsed["delay"], separator=parsed["separator"],
                        syntax=syntax, target_ref=None, base_url=base,
                        resolved_url=None, status="no-target", method="no-target",
                        candidate_count=0, selected_id=None, selected_identity=None,
                        selected_sha256=None, selected_url=None, target_mtime=None,
                        host_relation=None, source_path_shape=source_shape,
                        target_path_shape=None, identity_transition=None,
                        followed=False, decision_effect="observation-only",
                        evidence_time_basis="unknown-capture-time; archive mtime is metadata only")
                    status = "no-target"
                else:
                    summary["target_elements"] += 1
                    form = reference_form(target_ref)
                    counters["target_forms"][form] += 1
                    matches = []
                    selected = None
                    resolved_url = None
                    method = "malformed-url"
                    target_host = ""
                    target_shape = "invalid"
                    if form == "fragment":
                        method = "local-fragment"
                        try:
                            resolved_url = urljoin(base, target_ref)
                        except ValueError:
                            resolved_url = target_ref
                    else:
                        try:
                            resolved_url = urljoin(base, target_ref)
                            matches, tier = reference_candidates(
                                resolved_url, encoding, index, folded)
                            selected, method = choose_reference(
                                matches, tier, row["archive_sha256"])
                            parsed_url = urlsplit(resolved_url)
                            target_host = (parsed_url.hostname or "").lower()
                            target_shape = address_path_shape(
                                unquote_to_bytes(parsed_url.path or "/"))
                        except (ValueError, UnicodeError):
                            method = "malformed-url"
                    status = method
                    counters["statuses"][method] += 1
                    if target_host:
                        relation = reference_host_relation(row["host"], target_host)
                    else:
                        relation = "invalid"
                    counters["host_relations"][relation] += 1
                    counters["source_path_shapes"][source_shape] += 1
                    counters["target_path_shapes"][target_shape] += 1
                    if source_shape == target_shape:
                        transition = "same:" + source_shape
                    else:
                        transition = source_shape + "->" + target_shape
                        summary["identity_shape_change_targets"] += 1
                    counters["identity_transitions"][transition] += 1
                    record = dict(
                        evidence_version=1, evidence_type="html-meta-refresh",
                        source_id=row["id"], source_identity=source_identity,
                        source_archive_sha256=row["archive_sha256"],
                        source_url=row["url"], source_mtime=row.get("mtime"),
                        source_payload_sha256=digest,
                        raw_content=event["content"] if event["content_present"] else None,
                        delay=parsed["delay"], separator=parsed["separator"],
                        syntax=syntax, target_ref=target_ref, base_url=base,
                        resolved_url=resolved_url, status=status, method=method,
                        candidate_count=len(matches),
                        selected_id=selected["id"] if selected else None,
                        selected_identity=(selected["archive_sha256"] + ":" +
                                           str(selected["member_ordinal"])) if selected else None,
                        selected_sha256=selected["sha256"] if selected else None,
                        selected_url=selected["url"] if selected else None,
                        target_mtime=selected.get("mtime") if selected else None,
                        host_relation=relation, source_path_shape=source_shape,
                        target_path_shape=target_shape,
                        identity_transition=transition,
                        followed=False, decision_effect="observation-only",
                        evidence_time_basis="unknown-capture-time; archive mtime is metadata only")
                summary["evidence_records"] += 1
                if evidence_handle is not None:
                    if summary["evidence_records"] > REDIRECT_EVIDENCE_LIMIT:
                        raise ValueError("Redirect evidence record limit exceeded")
                    evidence_handle.write(json.dumps(record, ensure_ascii=True,
                                                     sort_keys=True) + "\n")
        if evidence_handle is not None:
            evidence_handle.flush()
            os.fsync(evidence_handle.fileno())
            evidence_handle.close()
            evidence_handle = None
            summary["evidence_file_sha256"] = digest_file(target_path)
    except Exception:
        if evidence_handle is not None:
            try:
                evidence_handle.close()
            finally:
                pass
        if evidence_created and target_path is not None and target_path.exists():
            target_path.unlink()
        raise
    for key, counter in counters.items():
        summary[key] = dict(sorted(counter.items()))
    return summary


def reference_host_category(host):
    if host == "www.geocities.com": return "www_geocities"
    if host == "geocities.com": return "bare_geocities"
    if host == "pic.geocities.com": return "pic_geocities"
    if host in ("pics.geocities.com", "pictures.geocities.com"): return "pics_geocities"
    if host in ("share.geocities.com", "us.share.geocities.com") or (
            host and host.endswith(".share.geocities.com")): return "share_geocities"
    if host and re.fullmatch(r"ww[0-9]+\.geocities\.com", host): return "numbered_geocities"
    if host and re.fullmatch(r"[a-z]{2,}\.geocities\.com", host): return "regional_geocities"
    if host in ("visit.geocities.yahoo.com", "visit.geocities.com"): return "visit_geocities"
    if host == "geocities.yahoo.com": return "geocities_yahoo"
    if host and host.endswith(".yimg.com"): return "yimg"
    if host and host.endswith(".geocities.com"): return "other_sub_geocities"
    if host: return "other_external"
    return "invalid"


def missing_audit(root):
    """Read-only aggregate population study of unresolved references.

    Reads manifest metadata only; emits no URLs, hostnames, paths, identities or
    private target names. Counts are exact-string target observations, not unique
    historical resources or proof of shared ownership.
    """
    root = Path(root).resolve()
    manifest_path = root / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("Incomplete reconstruction metadata")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    records, missing = manifest.get("records"), manifest.get("missing")
    if not isinstance(records, list) or not isinstance(missing, list):
        raise ValueError("Invalid reconstruction metadata")
    source_by_id, source_sites = {}, {}
    for row in records:
        if not isinstance(row, dict) or "id" not in row:
            continue
        source_by_id[row["id"]] = row
        if "host" in row and "path_hex" in row:
            try:
                path = bytes.fromhex(row["path_hex"])
            except (TypeError, ValueError) as error:
                raise ValueError("Invalid record path") from error
            parts = path.lstrip(b"/").split(b"/")
            if len(parts) >= 3 and re.fullmatch(rb"[0-9]{4}", parts[1]):
                site = (row["host"], "neighbourhood_two_part", b"/".join(parts[:2]))
            elif len(parts) >= 4 and re.fullmatch(rb"[0-9]{4}", parts[2]):
                site = (row["host"], "neighbourhood_three_part", b"/".join(parts[:3]))
            elif len(parts) == 1 or not path.strip(b"/"):
                site = (row["host"], "host_root", b"")
            else:
                site = (row["host"], "username_or_directory", parts[0])
            source_sites[row["id"]] = site
    targets = {}
    parsed_by_target = {}
    refs_by_reason = Counter()
    refs_by_category = Counter()
    refs_by_prefix = Counter()
    for item in missing:
        if not isinstance(item, dict) or not isinstance(item.get("target"), str):
            raise ValueError("Invalid missing-reference record")
        target = item["target"]
        reason = item.get("reason", "unknown")
        refs_by_reason[reason] += 1
        if target not in targets:
            targets[target] = dict(refs=0, reasons=set(), sites=set(), archives=set(),
                                   hosts=set(), roles=set())
            try:
                parsed = urlsplit(target)
                host = (parsed.hostname or "").lower()
                path = unquote_to_bytes(parsed.path or "/")
                scheme = (parsed.scheme or "none").lower()
                category = reference_host_category(host)
                shape = address_path_shape(path) if host else "invalid"
                if path.startswith(b"/pictures"):
                    prefix = "pictures"
                elif path.startswith(b"/clipart"):
                    prefix = "clipart"
                elif path.startswith(b"/images"):
                    prefix = "images"
                else:
                    prefix = "none"
            except (ValueError, UnicodeError):
                host, scheme, category, shape, prefix = "", "malformed", "invalid", "invalid", "none"
            parsed_by_target[target] = (scheme, category, prefix, shape)
        info = targets[target]
        info["refs"] += 1
        info["reasons"].add(reason)
        info["roles"].add(item.get("role", "unknown"))
        scheme, category, prefix, _ = parsed_by_target[target]
        refs_by_category[category] += 1
        refs_by_prefix[prefix] += 1
        source = source_by_id.get(item.get("source_id"))
        if source:
            info["archives"].add(source.get("archive_sha256"))
            info["hosts"].add(source.get("host"))
            site = source_sites.get(source.get("id"))
            if site:
                info["sites"].add(site)
    def bucket(value, bounds):
        for high, label in bounds[:-1]:
            if value <= high:
                return label
        return bounds[-1][1] + "+"
    repeat_buckets = [(1, "1"), (4, "2-4"), (9, "5-9"), (49, "10-49"),
                      (99, "50-99"), (499, "100-499"), (10**12, "500")]
    site_buckets = [(1, "1"), (4, "2-4"), (9, "5-9"), (49, "10-49"), (10**12, "50")]
    reasons_unique, unique_by_category, unique_by_prefix, unique_by_shape = (
        Counter(), Counter(), Counter(), Counter())
    unique_by_scheme = Counter()
    targets_by_repeat, refs_by_repeat = Counter(), Counter()
    targets_by_sites, refs_by_sites = Counter(), Counter()
    unique_cross_archive = unique_cross_source_host = unique_multisite = 0
    multi_site_refs = 0
    max_refs = max_sites = 0
    for target, info in targets.items():
        n = info["refs"]
        max_refs = max(max_refs, n)
        rb = bucket(n, repeat_buckets)
        targets_by_repeat[rb] += 1
        refs_by_repeat[rb] += n
        sites = len(info["sites"])
        max_sites = max(max_sites, sites)
        sb = bucket(sites, site_buckets)
        targets_by_sites[sb] += 1
        refs_by_sites[sb] += n
        for reason in info["reasons"]:
            reasons_unique[reason] += 1
        scheme, category, prefix, shape = parsed_by_target[target]
        unique_by_scheme[scheme] += 1
        unique_by_category[category] += 1
        unique_by_prefix[prefix] += 1
        unique_by_shape[shape] += 1
        if len(info["archives"]) > 1:
            unique_cross_archive += 1
        if len(info["hosts"]) > 1:
            unique_cross_source_host += 1
        if len(info["sites"]) > 1:
            unique_multisite += 1
            multi_site_refs += n
    return dict(
        scope="aggregate-missing-reference-population", result="PASS",
        note=("Manifest-only exact-string target census; repeats and source-site spans "
              "are observations, not proof of shared resources, site identity or "
              "recoverability. No URLs, hostnames, paths or identities are emitted."),
        records=len(records), missing_references=len(missing),
        unique_targets=len(targets),
        repeated_targets=sum(1 for info in targets.values() if info["refs"] > 1),
        references_to_repeated_targets=sum(info["refs"] for info in targets.values()
                                            if info["refs"] > 1),
        max_references_for_one_target=max_refs,
        targets_by_reference_count=dict(sorted(targets_by_repeat.items())),
        references_by_reference_count=dict(sorted(refs_by_repeat.items())),
        targets_by_source_site_count=dict(sorted(targets_by_sites.items())),
        references_by_source_site_count=dict(sorted(refs_by_sites.items())),
        max_distinct_source_sites=max_sites,
        unique_targets_by_reason=dict(sorted(reasons_unique.items())),
        references_by_reason=dict(sorted(refs_by_reason.items())),
        unique_targets_by_scheme=dict(sorted(unique_by_scheme.items())),
        unique_targets_by_host_category=dict(sorted(unique_by_category.items())),
        references_by_host_category=dict(sorted(refs_by_category.items())),
        unique_targets_by_path_prefix=dict(sorted(unique_by_prefix.items())),
        references_by_path_prefix=dict(sorted(refs_by_prefix.items())),
        unique_targets_by_target_path_shape=dict(sorted(unique_by_shape.items())),
        unique_targets_referenced_from_multiple_archives=unique_cross_archive,
        unique_targets_referenced_from_multiple_source_hosts=unique_cross_source_host,
        unique_targets_referenced_from_multiple_source_sites=unique_multisite,
        references_to_multiple_source_site_targets=multi_site_refs,
    )


def reference_audit(root):
    """Read-only aggregate census of reference syntax and identity evidence.

    Emits counts only; never writes files, fetches the network or exposes
    historical URLs, hostnames, paths or site identities. Representative of the
    observed HTML/CSS parser subset, not browser-equivalent parsing or historical
    identity proof.
    """
    root = Path(root).resolve()
    manifest_path = root / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("Incomplete reconstruction metadata")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    records, missing = manifest.get("records"), manifest.get("missing")
    if not isinstance(records, list) or not isinstance(missing, list):
        raise ValueError("Invalid reconstruction metadata")

    host_category = reference_host_category

    def path_shape(path):
        parts = path.lstrip(b"/").split(b"/")
        if len(parts) >= 3 and re.fullmatch(rb"[0-9]{4}", parts[1]):
            return "neighbourhood_two_part"
        if len(parts) >= 4 and re.fullmatch(rb"[0-9]{4}", parts[2]):
            return "neighbourhood_three_part"
        if len(parts) == 1: return "host_root"
        return "username_or_directory"

    def site_identity(host, path):
        parts = path.lstrip(b"/").split(b"/")
        if len(parts) >= 3 and re.fullmatch(rb"[0-9]{4}", parts[1]):
            return (host, "neighbourhood", b"/".join(parts[:2]))
        if len(parts) >= 4 and re.fullmatch(rb"[0-9]{4}", parts[2]):
            return (host, "neighbourhood", b"/".join(parts[:3]))
        if parts and parts[0]: return (host, "directory", parts[0])
        return (host, "root", b"")

    index, folded, basename_host = set(), defaultdict(set), defaultdict(set)
    record_by_id = {}
    url_payloads, url_rows = defaultdict(set), defaultdict(list)
    payload_groups = defaultdict(lambda: {"urls": set(), "hosts": set(), "sites": set(),
                                          "occurrences": 0})
    page_digest_sites, page_basename_groups = defaultdict(set), defaultdict(set)
    page_shapes, candidate_sites = Counter(), set()
    for row in records:
        if not isinstance(row, dict):
            raise ValueError("Invalid reconstruction record")
        if "id" in row: record_by_id[row["id"]] = row
        if "host" not in row or "path_hex" not in row:
            continue
        try:
            path = bytes.fromhex(row["path_hex"])
        except (TypeError, ValueError) as error:
            raise ValueError("Invalid record path") from error
        host, digest = row["host"], row.get("sha256")
        key = (host, path)
        index.add(key)
        if b"?" not in path:
            folded[host, path.lower()].add(path)
        base = path.rsplit(b"/", 1)[-1].lower()
        if base: basename_host[host, base].add(path)
        site = site_identity(host, path)
        if "presentation" in row:
            is_page = row["presentation"].endswith("/page.html")
            if is_page:
                shape = path_shape(path)
                page_shapes[shape] += 1
                candidate_sites.add(site)
                if digest:
                    page_digest_sites[digest].add(site)
                    page_basename_groups[digest, base].add((site, path))
        if digest:
            url_payloads[key].add(digest)
            url_rows[key].append(row)
            group = payload_groups[digest]
            group["urls"].add(key); group["hosts"].add(host); group["sites"].add(site)
            group["occurrences"] += 1

    missing_reasons, missing_schemes = Counter(), Counter()
    host_relations, target_host_categories, shared_prefixes = Counter(), Counter(), Counter()
    potential_leads, numbered_patterns = Counter(), Counter()
    numbered_geocities = 0
    target_shapes = Counter()
    source_shapes = Counter()
    same_host_username_to_neighbourhood = 0
    same_host_neighbourhood_to_username = 0
    for item in missing:
        if not isinstance(item, dict) or "target" not in item:
            raise ValueError("Invalid missing-reference record")
        missing_reasons[item.get("reason", "unknown")] += 1
        try:
            parsed = urlsplit(item["target"])
            target_host = (parsed.hostname or "").lower()
        except (ValueError, UnicodeError):
            missing_schemes["malformed"] += 1
            host_relations["invalid"] += 1
            continue
        scheme = (parsed.scheme or "none").lower()
        missing_schemes[scheme if scheme in ("http", "https") else "other"] += 1
        target_host_categories[host_category(target_host)] += 1
        if target_host.startswith("ww") and re.match(r"ww[0-9]+\.", target_host):
            numbered_patterns[re.sub(r"[0-9]+", "#", target_host)] += 1
        if re.fullmatch(r"ww[0-9]+\.geocities\.com", target_host):
            numbered_geocities += 1
        source = record_by_id.get(item.get("source_id"))
        source_host = source.get("host") if source else None
        if target_host == source_host:
            host_relations["same_host"] += 1
        elif source_host and (target_host == "www." + source_host or
                              source_host == "www." + target_host):
            host_relations["bare_www_swap"] += 1
        elif (target_host.endswith(".geocities.com") and source_host and
              source_host.endswith(".geocities.com")):
            host_relations["geocities_family_other"] += 1
        elif bool(target_host.endswith(".geocities.com")) != bool(
                source_host and source_host.endswith(".geocities.com")):
            host_relations["geocities_vs_external"] += 1
        elif target_host:
            host_relations["external_other"] += 1
        else:
            host_relations["invalid"] += 1
        try:
            path = unquote_to_bytes(parsed.path or "/")
        except Exception:
            path = b"/"
        for prefix, label in ((b"/pictures", "pictures"), (b"/clipart", "clipart"),
                              (b"/images", "images")):
            if path.startswith(prefix): shared_prefixes[label] += 1
        if target_host.endswith("geocities.com") or target_host.endswith(".geocities.com"):
            alt = target_host[4:] if target_host.startswith("www.") else "www." + target_host
            if (alt, path) in index or (alt, path.lower()) in folded:
                potential_leads["target_host_swap_path_exists"] += 1
            if (target_host, path.lower()) in folded and (target_host, path) not in index:
                potential_leads["folded_path_exists_only"] += 1
            if source_host and target_host != source_host and (source_host, path) in index:
                potential_leads["source_host_target_path_exists"] += 1
        if source_host and target_host == source_host and source:
            source_shape = path_shape(bytes.fromhex(source["path_hex"]))
            target_shape = path_shape(path)
            source_shapes[source_shape] += 1
            target_shapes[target_shape] += 1
            if source_shape == "username_or_directory" and target_shape.startswith("neighbourhood"):
                same_host_username_to_neighbourhood += 1
            if source_shape.startswith("neighbourhood") and target_shape == "username_or_directory":
                same_host_neighbourhood_to_username += 1
        base = path.rsplit(b"/", 1)[-1].lower()
        if base and target_host:
            candidates = basename_host.get((target_host, base))
            if candidates and any(p != path for p in candidates):
                potential_leads["same_host_basename_other_path"] += 1
    forms, raw_features, structure = Counter(), Counter(), Counter()
    parsed_cache = {}
    pages_scanned = styles_scanned = skipped = unique_scanned = 0
    meta_pages = 0
    class ReferenceParser(HTMLParser):
        ATTRS = ("href", "src", "background", "poster", "data", "longdesc", "action",
                 "formaction", "codebase", "archive", "cite", "profile", "usemap",
                 "manifest")
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.refs, self.base, self.styles, self.scripts = [], None, 0, 0
            self.meta = self.meta_targets = 0
        def handle_starttag(self, tag, attrs):
            values = dict(attrs)
            if tag == "base" and values.get("href") and self.base is None:
                self.base = values["href"]
            if tag == "script":
                self.scripts += 1
            if (tag == "meta" and
                    (values.get("http-equiv") or "").strip().lower() == "refresh" and
                    "content" in values):
                self.meta += 1
                match = re.search(r"url\s*=\s*['\"]?([^'\";\s]+)",
                                  values.get("content") or "", re.I)
                if match:
                    self.meta_targets += 1
                    self.refs.append(("meta-refresh", match.group(1)))
            for key, value in attrs:
                if key in self.ATTRS and value is not None:
                    self.refs.append((key, value))
                if key == "style" and value:
                    self.styles += 1
                    for groups in re.findall(
                            r"url\(\s*(?:[\"']([^\"']*)[\"']|([^)\s]*))\s*\)|"
                            r"@import\s+[\"']([^\"']+)[\"']", value, re.I):
                        ref = next((part for part in groups if part), "")
                        if ref: self.refs.append(("style", ref))

    def classify_reference(value):
        text = value.strip()
        if not text: return "empty"
        if text.startswith("#"): return "fragment"
        if text.startswith("//"): return "protocol_relative"
        scheme = re.match(r"^([A-Za-z][A-Za-z0-9+.-]*):", text)
        if scheme:
            name = scheme.group(1).lower()
            if name == "http": return "absolute_http"
            if name == "https": return "absolute_https"
            return "other_scheme"
        if "\\" in text: return "backslash_path"
        if text.startswith("/"): return "root_relative"
        if text.startswith(("./", "../")) or text in (".", ".."):
            return "dot_relative"
        if text.startswith("?"): return "query_only"
        return "relative"

    for row in records:
        name = row.get("presentation", "")
        kind_name = ("css" if name.endswith("/style.css") else
                     "html" if name.endswith("/page.html") else None)
        if kind_name is None:
            continue
        if row.get("presentation_skipped"):
            skipped += 1
            continue
        payload = row.get("payload")
        if not isinstance(payload, str):
            raise ValueError("Missing presentation payload")
        parts = Path(payload).parts
        digest = row.get("sha256")
        if (len(parts) != 4 or parts[:2] != ("payloads", "sha256") or
                not isinstance(digest, str) or len(digest) != 64 or
                parts[2] != digest[:2] or parts[3] != digest):
            raise ValueError("Invalid presentation payload path")
        cache_key = (payload, kind_name)
        if cache_key not in parsed_cache:
            path = root / payload
            if any(p.is_symlink() for p in (path, *path.parents)):
                raise ValueError("Invalid payload path")
            data = path.read_bytes()
            if len(data) > MAX_TEXT:
                raise ValueError("Reference audit text size limit")
            stats = Counter()
            refs = []
            if kind_name == "html":
                parser = ReferenceParser()
                try:
                    parser.feed(data.decode("utf-8", "replace")); parser.close()
                except Exception:
                    pass
                refs.extend(parser.refs)
                stats["base_elements"] += bool(parser.base)
                stats["style_attributes"] += parser.styles
                stats["script_elements"] += parser.scripts
                stats["meta_refresh_elements"] += parser.meta
                stats["meta_refresh_targets"] += parser.meta_targets
                if parser.base:
                    try:
                        base_host = (urlsplit(urljoin(row["url"], parser.base)).hostname or "").lower()
                        stats["base_same_host" if base_host == row["host"] else "base_other_host"] += 1
                    except (ValueError, UnicodeError):
                        stats["base_invalid"] += 1
                for block in re.finditer(rb"<style\b[^>]*>(.*?)</style\s*>", data, re.I | re.S):
                    stats["style_blocks"] += 1
                    for groups in re.findall(
                            r"url\(\s*(?:\"([^\"]*)\"|'([^']*)'|([^)\s]*))\s*\)|"
                            r"(@import\s+)(?:\"([^\"]*)\"|'([^']*)')",
                            block.group(1).decode("utf-8", "replace"), re.I):
                        ref = next((part for part in groups if part), "")
                        if ref: refs.append(("styleblock", ref))
            else:
                for groups in re.findall(
                        r"url\(\s*(?:\"([^\"]*)\"|'([^']*)'|([^)\s]*))\s*\)|"
                        r"(@import\s+)(?:\"([^\"]*)\"|'([^']*)')",
                        data.decode("utf-8", "replace"), re.I):
                    ref = next((part for part in groups if part), "")
                    if ref: refs.append(("css", ref))
            for role, value in refs:
                form = classify_reference(value)
                stats["form:" + form] += 1
                if "%" in value: stats["feature:percent"] += 1
                if re.search(r"%[0-9A-Fa-f]{2}", value): stats["feature:percent_hex"] += 1
                if re.search(r"%2[fF]|%5[cC]", value): stats["feature:encoded_separator"] += 1
                if any(ord(ch) > 127 for ch in value): stats["feature:non_ascii"] += 1
                if " " in value: stats["feature:space"] += 1
                if "\\" in value: stats["feature:backslash"] += 1
            parsed_cache[cache_key] = stats
            unique_scanned += 1
        stats = parsed_cache[cache_key]
        if kind_name == "html":
            pages_scanned += 1
            if stats.get("meta_refresh_elements", 0): meta_pages += 1
        else:
            styles_scanned += 1
        for key, value in stats.items():
            if key.startswith("form:"): forms[key[5:]] += value
            elif key.startswith("feature:"): raw_features[key[8:]] += value
            else: structure[key] += value

    conflicts = [rows for rows in url_rows.values()
                 if len({row.get("sha256") for row in rows if row.get("sha256")}) > 1]
    conflict_stats = Counter()
    for rows in conflicts:
        conflict_stats["exact_url_conflict_keys"] += 1
        if len({row.get("archive_sha256") for row in rows}) > 1:
            conflict_stats["cross_archive_conflict_keys"] += 1
        else:
            conflict_stats["same_archive_conflict_keys"] += 1
        stamps = {row.get("mtime") for row in rows}
        if len(stamps) == 1:
            conflict_stats["same_mtime_conflict_keys"] += 1
        else:
            conflict_stats["different_mtime_conflict_keys"] += 1
    groups = list(payload_groups.values())
    multi_url = [g for g in groups if len(g["urls"]) > 1]
    multi_host = [g for g in groups if len(g["hosts"]) > 1]
    multi_site = [g for g in groups if len(g["sites"]) > 1]
    duplicate_pages = [sites_ for sites_ in page_digest_sites.values() if len(sites_) > 1]
    same_digest_basename_neigh_user = sum(
        1 for values in page_basename_groups.values()
        if len(values) > 1 and
        {"neighbourhood", "directory"} <= {site[1] for site, _ in values})
    return {
        "scope": "aggregate-reference-and-identity-census",
        "result": "PASS",
        "note": ("Parser-dependent aggregate observations; counts are not browser-"
                 "equivalent parsing, historical identity proof or complete coverage."),
        "records": len(records),
        "pages_scanned": pages_scanned,
        "styles_scanned": styles_scanned,
        "skipped_text_sources": skipped,
        "unique_payload_kinds_scanned": unique_scanned,
        "reference_forms": dict(forms),
        "raw_reference_features": dict(raw_features),
        "structure": dict(structure),
        "missing": {
            "reasons": dict(missing_reasons),
            "schemes": dict(missing_schemes),
            "host_relations": dict(host_relations),
            "target_host_categories": dict(target_host_categories),
            "shared_path_prefixes": dict(shared_prefixes),
            "potential_resolution_leads": dict(potential_leads),
            "missing_source_path_shapes": dict(source_shapes),
            "missing_target_path_shapes": dict(target_shapes),
            "numbered_external_host_pattern_count": len(numbered_patterns),
            "numbered_external_host_references": sum(numbered_patterns.values()),
            "numbered_geocities_host_references": numbered_geocities,
            "same_host_username_to_neighbourhood_candidates": same_host_username_to_neighbourhood,
            "same_host_neighbourhood_to_username_candidates": same_host_neighbourhood_to_username,
        },
        "content": {
            "payload_digests": len(groups),
            "multi_url_payload_digests": len(multi_url),
            "multi_url_occurrences": sum(g["occurrences"] for g in multi_url),
            "multi_host_payload_digests": len(multi_host),
            "multi_host_occurrences": sum(g["occurrences"] for g in multi_host),
            "multi_site_payload_digests": len(multi_site),
            "multi_site_occurrences": sum(g["occurrences"] for g in multi_site),
            "max_sites_per_payload": max((len(g["sites"]) for g in multi_site), default=0),
            "candidate_site_groups": len(candidate_sites),
            "page_path_shapes": dict(page_shapes),
            "identical_page_digests_across_sites": len(duplicate_pages),
            "identical_page_occurrences_across_sites": sum(len(s) for s in duplicate_pages),
            "same_digest_basename_across_neighbourhood_and_username": same_digest_basename_neigh_user,
            **dict(conflict_stats),
        },
        "redirects": {
            "pages_with_meta_refresh": meta_pages,
            "meta_refresh_elements": structure.get("meta_refresh_elements", 0),
            "meta_refresh_targets": structure.get("meta_refresh_targets", 0),
        },
    }


class Handler(SimpleHTTPRequestHandler):
    def guess_type(self, path):
        ext = Path(path).suffix.lower()
        return {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
                **ASSET_TYPES}.get(ext, "application/octet-stream")
    def end_headers(self):
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        if urlsplit(self.path).path.endswith(".download"):
            self.send_header("Content-Disposition", "attachment")
        super().end_headers()
    def list_directory(self, path):
        self.send_error(404)
        return None

def member_datetime(row):
    """Interpret TAR member mtime as metadata, never as a capture date."""
    value = row.get("mtime")
    if type(value) not in (int, float):
        return None
    try:
        return datetime.fromtimestamp(value, tz=timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None


def member_time_label(row):
    stamp = member_datetime(row)
    return ("TAR member mtime: " + stamp.isoformat().replace("+00:00", "Z")
            + " (not a verified capture date)" if stamp is not None
            else "TAR member mtime unavailable")


DATE_SCAN_LIMIT = 1024 * 1024
DATE_TOKEN = re.compile(r"(?<![0-9])(?:19[0-9]{2}|20[0-9]{2})-[0-9]{2}-[0-9]{2}(?![0-9])")
DATE_META = {"date", "dc.date", "dc.date.created", "dc.date.modified",
             "dcterms.created", "dcterms.modified", "last-modified",
             "article:published_time", "article:modified_time"}
DATE_VISIBLE = re.compile(r"\b(?:last\s+(?:updated|modified)|updated\s+on|modified\s+on)"
                          r"\s*[:=-]?\s*((?:19[0-9]{2}|20[0-9]{2})-[0-9]{2}-[0-9]{2})", re.I)


class DateClaims(HTMLParser):
    """Narrow lexical evidence, not authenticated author or HTTP metadata."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.claims = []
        self.hidden = []
        self.truncated = False

    def record(self, source, value):
        for match in DATE_TOKEN.finditer(value):
            try:
                day = datetime.strptime(match.group(), "%Y-%m-%d").date().isoformat()
            except ValueError:
                continue
            claim = dict(kind=source, date=day, line=self.getpos()[0])
            if claim not in self.claims:
                if len(self.claims) >= 32:
                    self.truncated = True
                    return
                self.claims.append(claim)

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template"):
            self.hidden.append(tag)
        if self.hidden or tag != "meta":
            return
        fields = dict(attrs)
        for field in ("name", "property", "http-equiv"):
            key = (fields.get(field) or "").lower()
            if key in DATE_META:
                kind = "HTML http-equiv claim" if field == "http-equiv" else "HTML metadata claim"
                self.record(kind + ": " + key, fields.get("content") or "")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()

    def handle_data(self, data):
        if not self.hidden:
            for match in DATE_VISIBLE.finditer(data):
                self.record("HTML text update claim", match[1])


def inspect_date_claims(root, row):
    """Inspect only small, digest-verified immutable local payload objects."""
    result = dict(status="not inspected", claims=[], truncated=False,
                  verified_capture_date=None, recorded_http_last_modified=None)
    if root is None:
        result["status"] = "no object store supplied"
        return result
    if not row["presentation"].endswith("/page.html"):
        result["status"] = "non-HTML occurrence; no HTML claims inspected"
        return result
    digest, size = row.get("sha256"), row.get("size")
    if (not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest) or
            type(size) is not int or size < 0):
        result["status"] = "invalid payload identity"
        return result
    if size > DATE_SCAN_LIMIT:
        result["status"] = "HTML exceeds 1 MiB inspection limit"
        return result
    relative = Path("payloads") / "sha256" / digest[:2] / digest
    if row.get("payload") != relative.as_posix():
        result["status"] = "unsupported object layout"
        return result
    obj = root / relative
    try:
        if obj.resolve() != obj:
            raise ValueError("noncanonical object path")
        fd = os.open(obj, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_mode & 0o222 or
                    info.st_size != size):
                raise ValueError("object metadata mismatch")
            data = stream.read(DATE_SCAN_LIMIT + 1)
        if len(data) != size or sha256(data).hexdigest() != digest:
            raise ValueError("object digest mismatch")
        text, _, _, _ = decode_text(data, row["host"])
        parser = DateClaims()
        parser.feed(text)
        parser.close()
    except (OSError, ValueError, UnicodeError, LookupError):
        result["status"] = "object or HTML verification failed"
        return result
    result.update(status="digest-verified HTML inspected", claims=parser.claims,
                  truncated=parser.truncated)
    return result


class ArchiveDirectory:
    """Read-only navigation over a completed, bounded occurrence manifest."""

    def __init__(self, records, missing=(), root=None):
        self.root = Path(root).resolve() if root is not None else None
        if len(records) > MAX_CATALOGUE:
            raise ValueError("Directory occurrence limit exceeded")
        self.index = defaultdict(list)
        self.by_presentation = {}
        self.by_id = {}
        self.by_replay = {}
        self.groups = defaultdict(lambda: defaultdict(set))
        self.site_groups = defaultdict(lambda: defaultdict(set))
        for row in records:
            if "presentation" not in row:
                continue
            host = row["host"]
            path = bytes.fromhex(row["path_hex"])
            oid = row["id"]
            if (type(oid) is not int or oid < 0 or
                    historical_key(host.encode("ascii") + path) != (host, path) or
                    row["presentation"] != f"r/{oid}/{kind(path)}" or
                    not re.fullmatch(r"[0-9a-f]{64}", row["archive_sha256"])):
                raise ValueError("Invalid presentation occurrence in manifest")
            if type(row["member_ordinal"]) is not int or row["member_ordinal"] < 0:
                raise ValueError("Invalid source member ordinal")
            replay = self.replay_link(row)
            presentation = "/" + row["presentation"]
            if replay in self.by_replay or presentation in self.by_presentation:
                raise ValueError("Duplicate presentation identity")
            self.by_replay[replay] = row
            self.by_presentation[presentation] = row
            if oid in self.by_id:
                raise ValueError("Duplicate occurrence ID")
            self.by_id[oid] = row
            self.index[host, path].append(row)
            if row["presentation"].endswith("/page.html"):
                stem = path.partition(b"?")[0]
                group = stem.split(b"/")[1]
                self.groups[host][group].add(path)
                self.site_groups[host][self.site_key(stem)].add(path)

        self.indexed_hosts = {host for host, _ in self.index}
        self.date_years = defaultdict(list)
        for oid, row in sorted(self.by_id.items()):
            stamp = member_datetime(row)
            self.date_years[str(stamp.year) if stamp else "unknown"].append(row)
        self.folded = defaultdict(list)
        for (host, path), rows in self.index.items():
            if b"?" not in path:
                self.folded[host, path.lower()].extend(rows)
        # The folded index is discovery only. Retain exact paths, all
        # occurrences and source-specific replay even for equal payloads.
        self.case_groups = []
        for (host, folded_path), rows in sorted(self.folded.items()):
            if len({r["path_hex"] for r in rows}) < 2:
                continue
            digests = len({r["sha256"] for r in rows})
            self.case_groups.append((host, folded_path, rows, digests))
        self.missing = list(missing)
        if len(self.missing) > MAX_REFERENCES:
            raise ValueError("Missing-reference report limit exceeded")
        self.missing_by_id = {}
        self.missing_filters = {key: defaultdict(list) for key in
                                ('reason', 'role', 'scope', 'archive')}
        self.missing.sort(key=lambda item: item['id'])
        for item in self.missing:
            mid = item["id"]
            source = self.by_id.get(item["source_id"])
            if (type(mid) is not int or mid < 1 or mid in self.missing_by_id or source is None or
                    item["source_archive_sha256"] != source["archive_sha256"]):
                raise ValueError("Invalid missing-reference identity")
            self.missing_by_id[mid] = item
            for key, value in (("reason", item["reason"]), ("role", item["role"]),
                               ("scope", self.target_scope(item)),
                               ("archive", item["source_archive_sha256"])):
                self.missing_filters[key][value].append(item)

    REASONS = {
        "not-captured": ("Not found in this reconstruction",
                         "No eligible match in the currently indexed archives. Other collections may contain it."),
        "conflicting-candidates": ("Conflicting candidates",
                                   "Different payloads remain plausible. No version was selected automatically."),
        "unsupported-url": ("Unsupported URL",
                            "The URL scheme, authority, or port is outside the replay resolver's supported rules."),
        "malformed-url": ("Malformed URL",
                          "The resolver could not interpret this URL."),
    }

    def target_scope(self, item):
        try:
            url = urlsplit(item["target"])
            if url.scheme.lower() not in ("http", "https") or not url.hostname:
                return "Non-HTTP or unclassified target"
            host = url.hostname.lower()
            if host == self.by_id[item["source_id"]]["host"]:
                return "Same historical host"
            if host in self.groups or host in self.indexed_hosts:
                return "Other indexed host"
            return "Host outside current reconstruction"
        except (ValueError, UnicodeError):
            return "Non-HTTP or unclassified target"

    def conflict_details(self, item):
        source = self.by_id[item["source_id"]]
        # The recorded charset is required for exactly the original candidate tier.
        if not source.get("charset"):
            return [], "Source charset unavailable"
        rows, tier = reference_candidates(item["target"], source["charset"],
                                         self.index, self.folded)
        same = [r for r in rows if r["archive_sha256"] == source["archive_sha256"]]
        if len({r["sha256"] for r in rows}) < 2 or (
                same and len({r["sha256"] for r in same}) == 1):
            return [], "Recorded conflict not reproduced; no candidate selected"
        explanation = ("Multiple distinct payloads in source archive" if same
                       else "Different payloads; no candidate in source archive")
        return rows, tier + " - " + explanation

    def date_link(self, row):
        return self.link("/dates/" + str(row["id"]), "Date evidence")

    def version_link(self, row):
        return self.link("/versions/" + str(row["id"]), "Exact URL versions")

    def date_page(self, query):
        params = parse_qs(query, keep_blank_values=True, max_num_fields=2, strict_parsing=True)
        if any(k not in ("year", "page") or len(v) != 1 for k, v in params.items()):
            raise ValueError("Invalid date filter")
        year = params.get("year", [""])[0]
        if year and year not in self.date_years:
            raise ValueError("Unknown member year")
        number = self.report_number(params.get("page", ["1"])[0])
        parts = ["<p>Indexed occurrences by recorded TAR member modification year (UTC), "
                 "not capture chronology. No automatic selection. Verified capture dates and "
                 "recorded HTTP Last-Modified are unavailable in this pilot manifest.</p><ul>"]
        for y, rows in sorted(self.date_years.items()):
            parts.append("<li>" + self.link("/dates?" + urlencode({"year": y}), y) +
                         ": " + str(len(rows)) + " occurrences</li>")
        parts.append("</ul>")
        if not year:
            if number != 1:
                raise ValueError("Choose a year before paging")
            return self.document("Historical date evidence", "".join(parts))
        parts.append(self.date_rows(self.date_years[year], number,
                                    "/dates?" + urlencode({"year": year}) + "&"))
        return self.document("Historical date evidence", "".join(parts))

    def date_rows(self, rows, number, prefix):
        pages = max(1, (len(rows) + MISSING_PAGE_SIZE - 1) // MISSING_PAGE_SIZE)
        if not 1 <= number <= pages:
            raise ValueError("Date occurrence page out of range")
        start = (number - 1) * MISSING_PAGE_SIZE
        parts = ["<p>" + str(len(rows)) + " occurrences; page " + str(number) +
                 " of " + str(pages) + ".</p><ol>"]
        for row in rows[start:start + MISSING_PAGE_SIZE]:
            parts.append('<li id="d%d">' % row["id"] +
                         self.link(self.replay_link(row), row["url"]) + "<br>" +
                         escape(member_time_label(row)) + " | " + self.date_link(row) +
                         " | " + self.version_link(row) + "<br>Source " +
                         escape(row["archive_sha256"]) + ", member " +
                         str(row["member_ordinal"]) + ", SHA-256 " +
                         escape(row["sha256"]) + "</li>")
        parts.append("</ol>")
        for n, label in ((1, "First"), (number - 1, "Previous"),
                         (number + 1, "Next"), (pages, "Last")):
            if 1 <= n <= pages and n != number:
                parts.append(self.link(prefix + "page=" + str(n), label) + " | ")
        return "".join(parts)

    def date_detail(self, oid):
        row = self.by_id.get(oid)
        if row is None:
            return 404, self.document("Occurrence not found", "")
        evidence = inspect_date_claims(self.root, row)
        parts = ["<p>" + escape(member_time_label(row)) +
                 "</p><p>Verified capture date: unknown. Recorded HTTP Last-Modified: unavailable.</p>",
                 "<p>HTML author/page claims (unverified): " + escape(evidence["status"]) + "</p><ul>"]
        for claim in evidence["claims"]:
            parts.append("<li>" + escape(claim["kind"]) + ": " + escape(claim["date"]) +
                         " (parser line " + str(claim["line"]) + ")</li>")
        if evidence["truncated"]:
            parts.append("<li>Claim limit reached; evidence incomplete.</li>")
        parts.append("</ul><p>Absence of a recognised claim is not proof of absence of dates. "
                     "HTML http-equiv is not a recorded HTTP response header.</p><p>" +
                     self.link(self.replay_link(row), "Replay this occurrence") + " | " +
                     self.version_link(row) + "</p>")
        return 200, self.document("Occurrence date evidence", "".join(parts))

    def version_page(self, oid, query):
        row = self.by_id.get(oid)
        if row is None:
            return 404, self.document("Occurrence not found", "")
        params = parse_qs(query, keep_blank_values=True, max_num_fields=1, strict_parsing=True)
        if any(k != "page" or len(v) != 1 for k, v in params.items()):
            raise ValueError("Invalid version page")
        number = self.report_number(params.get("page", ["1"])[0])
        rows = self.index[row["host"], bytes.fromhex(row["path_hex"])]
        rows = sorted(rows, key=lambda r: (r["archive_sha256"], r["member_ordinal"]))
        return 200, self.document("Exact URL versions", "<p>Exact host, path and query only. "
                                  "Source/member order is not capture chronology. " +
                                  str(len({r["sha256"] for r in rows})) +
                                  " distinct payloads. No automatic selection.</p>" +
                                  self.date_rows(rows, number, "/versions/" + str(oid) + "?"))

    def late_mtime_audit(self):
        rows = [r for y, rs in sorted(self.date_years.items()) if y != "unknown" and int(y) > 2009
                for r in rs]
        counts = Counter()
        claims = Counter()
        for row in rows[:32]:
            evidence = inspect_date_claims(self.root, row)
            stamp = member_datetime(row)
            counts[str(stamp.year) + ": " + evidence["status"]] += 1
            for claim in evidence["claims"]:
                claims[claim["kind"] + ": " + claim["date"][:4]] += 1
        return dict(indexed_post_2009_occurrences=len(rows), inspected=min(32, len(rows)),
                    inspection_limit=32, inspection_status=dict(counts),
                    unverified_claim_years=dict(claims),
                    note="Member mtime and HTML claims are not verified capture dates.")

    def index_conflict_audit(self):
        """Aggregate eligible source-affine conflict evidence; no private URLs."""
        tiers = Counter()
        shapes = Counter()
        combinations = Counter()
        distinct_targets = set()
        for item in self.missing_filters["reason"].get("conflicting-candidates", ()):
            rows, explanation = self.conflict_details(item)
            tier = explanation.split(" - ", 1)[0] if rows else "unreproduced"
            tiers[tier] += 1
            if not rows:
                continue
            same = [r for r in rows if r["archive_sha256"] == item["source_archive_sha256"]]
            relevant = same or rows
            distinct_targets.add((item["source_archive_sha256"], item["target"]))
            if tier not in ("directory-index", "unique-case-index"):
                continue
            paths = {bytes.fromhex(r["path_hex"]) for r in relevant}
            names = {p.rsplit(b"/", 1)[-1] for p in paths}
            parents = {p.rsplit(b"/", 1)[0] for p in paths}
            # Only fixed generic index filenames may appear in exported counts.
            # Unknown names are classified without exposing their bytes.
            labels = sorted(n.decode("ascii") if n.lower() in (b"index.htm", b"index.html")
                            else "other" for n in names)
            combinations[" + ".join(labels)] += 1
            shape = ("filename spelling and directory case" if len(names) > 1 and len(parents) > 1
                     else "filename spelling only" if len(names) > 1
                     else "directory case only" if len(parents) > 1
                     else "same exact path")
            shapes[shape] += 1
        return dict(conflict_reference_tiers=dict(tiers),
                    reproduced_distinct_source_target_pairs=len(distinct_targets),
                    index_conflict_shapes=dict(shapes),
                    index_filename_combinations=dict(combinations),
                    note="Counts are reference occurrences unless labelled pairs. No winner selected.")

    def case_page(self, query):
        params = parse_qs(query, keep_blank_values=True, max_num_fields=2, strict_parsing=True)
        if any(k not in ("kind", "page") or len(v) != 1 for k, v in params.items()):
            raise ValueError("Invalid case report filter")
        mode = params.get("kind", ["all"])[0]
        if mode not in ("all", "equivalent", "conflicting"):
            raise ValueError("Invalid case group kind")
        number = self.report_number(params.get("page", ["1"])[0])
        selected = [(i, group) for i, group in enumerate(self.case_groups, 1)
                    if mode == "all" or (group[3] == 1) == (mode == "equivalent")]
        pages = max(1, (len(selected) + MISSING_PAGE_SIZE - 1) // MISSING_PAGE_SIZE)
        if number > pages:
            raise ValueError("Case page out of range")
        equivalent = sum(g[3] == 1 for g in self.case_groups)
        parts = ["<p>ASCII case discovery only; query-bearing paths excluded. "
                 "Identical payloads do not establish identical derived links or capture dates. "
                 "Exact path resolution is unchanged.</p>",
                 "<p>" + str(equivalent) + " equivalent-payload groups; " +
                 str(len(self.case_groups) - equivalent) + " conflicting-payload groups.</p>"]
        for k in ("all", "equivalent", "conflicting"):
            parts.append(self.link("/cases?" + urlencode({"kind": k}), k.title()) + " | ")
        parts.append("<p>" + str(len(selected)) + " matching groups; page " +
                     str(number) + " of " + str(pages) + ".</p><ol>")
        start = (number - 1) * MISSING_PAGE_SIZE
        for i, (host, path, rows, digests) in selected[start:start + MISSING_PAGE_SIZE]:
            parts.append('<li id="c%d">' % i + self.link("/cases/" + str(i), historic_url(host, path)) +
                         " - " + str(len(rows)) + " occurrences, " + str(digests) +
                         " distinct payloads</li>")
        parts.append("</ol>")
        for n, label in ((1, "First"), (number - 1, "Previous"),
                         (number + 1, "Next"), (pages, "Last")):
            if 1 <= n <= pages and n != number:
                parts.append(self.link("/cases?" + urlencode({"kind": mode, "page": n}), label) + " | ")
        return self.document("Case-collision groups", "".join(parts))

    def case_detail(self, number, query):
        if not 1 <= number <= len(self.case_groups):
            return 404, self.document("Case group not found", "")
        params = parse_qs(query, keep_blank_values=True, max_num_fields=1, strict_parsing=True)
        if any(k != "page" or len(v) != 1 for k, v in params.items()):
            raise ValueError("Invalid case detail query")
        page_number = self.report_number(params.get("page", ["1"])[0])
        host, path, rows, digests = self.case_groups[number - 1]
        rows = sorted(rows, key=lambda r: (r["path_hex"], r["archive_sha256"], r["member_ordinal"]))
        pages = (len(rows) + MISSING_PAGE_SIZE - 1) // MISSING_PAGE_SIZE
        if page_number > pages:
            raise ValueError("Case occurrence page out of range")
        label = "Equivalent payloads" if digests == 1 else "Conflicting payloads"
        parts = ["<p>" + label + ": " + str(len(rows)) + " occurrences, " +
                 str(digests) + " distinct payloads. No automatic selection. "
                 "Original paths and source-specific replay are retained.</p><ul>"]
        start = (page_number - 1) * MISSING_PAGE_SIZE
        for row in rows[start:start + MISSING_PAGE_SIZE]:
            parts.append('<li id="o%d">' % row["id"] + self.link(self.replay_link(row), row["url"]) +
                         " - source " + escape(row["archive_sha256"]) +
                         ", member " + str(row["member_ordinal"]) +
                         ", SHA-256 " + escape(row["sha256"]) + "<br>" +
                         escape(member_time_label(row)) + "</li>")
        parts.append("</ul>")
        for n, label in ((1, "First"), (page_number - 1, "Previous"),
                         (page_number + 1, "Next"), (pages, "Last")):
            if 1 <= n <= pages and n != page_number:
                parts.append(self.link("/cases/" + str(number) + "?page=" + str(n), label) + " | ")
        return 200, self.document(historic_url(host, path), "".join(parts))

    def evidence_audit(self):
        case_groups = Counter()
        case_occurrences = 0
        for rows in self.folded.values():
            if len({r["path_hex"] for r in rows}) < 2:
                continue
            case_occurrences += len(rows)
            label = ("different payloads" if len({r["sha256"] for r in rows}) > 1
                     else "identical payloads")
            case_groups[label] += 1
        exact_conflicts = Counter()
        for rows in self.index.values():
            if len({r["sha256"] for r in rows}) < 2:
                continue
            stamps = [member_datetime(r) for r in rows]
            if any(stamp is None for stamp in stamps):
                exact_conflicts["some or all mtimes unavailable"] += 1
            elif len(set(stamps)) == 1:
                exact_conflicts["same mtime"] += 1
            else:
                exact_conflicts["different mtimes"] += 1
        archives = defaultdict(Counter)
        for row in self.by_id.values():
            stamp = member_datetime(row)
            archives[row["archive_sha256"]][str(stamp.year) if stamp else "unavailable"] += 1
        conflict_shapes = Counter()
        conflict_tiers = Counter()
        for item in self.missing:
            if item["reason"] != "conflicting-candidates":
                continue
            rows, explanation = self.conflict_details(item)
            conflict_tiers[explanation] += 1
            if not rows:
                continue
            same = [r for r in rows if r["archive_sha256"] ==
                    item["source_archive_sha256"]]
            relevant = same or rows
            paths = {r["path_hex"] for r in relevant}
            if len(paths) == 1:
                shape = "one exact path, repeated occurrences"
            elif len(paths) < len(relevant):
                shape = "different paths and repeated occurrences"
            else:
                shape = "different paths only"
            conflict_shapes[shape] += 1
        return {
            "case_collision_groups": dict(case_groups),
            "case_collision_occurrences": case_occurrences,
            "exact_url_conflicts_by_mtime": dict(exact_conflicts),
            "indexed_occurrence_mtime_years_by_archive": {
                pin: dict(sorted(counts.items())) for pin, counts in sorted(archives.items())},
            "unresolved_conflict_tiers": dict(conflict_tiers),
            "unresolved_conflict_shapes": dict(conflict_shapes),
            "index_conflict_evidence": self.index_conflict_audit(),
            "note": "TAR mtimes are metadata, not capture dates. Query-bearing paths excluded from case groups."
        }

    @staticmethod
    def count_list(counts):
        return "<ul>" + "".join("<li>" + escape(str(k)) + ": " + str(v) + "</li>"
                               for k, v in sorted(counts.items())) + "</ul>"

    @staticmethod
    def missing_link(mid):
        return "/missing/" + str(mid) + "#m" + str(mid)

    @staticmethod
    def missing_list_link(key="", value="", number=1):
        params = {}
        if key:
            params[key] = value
        if number != 1:
            params["page"] = number
        return "/missing.html" + ("?" + urlencode(params) if params else "")

    @staticmethod
    def report_number(value):
        if not re.fullmatch(r"[1-9][0-9]{0,8}", value):
            raise ValueError("Invalid report page or reference ID")
        return int(value)

    def missing_item(self, m, *, detail=False, candidate_page=1):
        source = self.by_id[m["source_id"]]
        label = self.REASONS.get(m["reason"], (m["reason"], ""))[0]
        parts = ['<li id="m%d" value="%d"><strong>%s</strong> - %s<br>Source: %s'
                 '<br>Role: %s; %s<br>%s' %
                 (m["id"], m["id"], escape(label), escape(m["target"]),
                  self.link(self.replay_link(source), source["url"]),
                  escape(m["role"]), escape(self.target_scope(m)),
                  self.link(self.missing_link(m["id"]), "Reference " + str(m["id"])))]
        if detail and isinstance(m.get("ref"), str):
            parts.append("<p>Original reference: <code>" + escape(m["ref"]) + "</code></p>")
        if m["reason"] == "conflicting-candidates":
            rows, explanation = self.conflict_details(m)
            parts.append("<p>" + escape(explanation) + ". No automatic selection.</p>")
            if rows:
                rows = sorted(rows, key=lambda r: (r["archive_sha256"], r["member_ordinal"]))
                limit = MISSING_PAGE_SIZE if detail else CONFLICT_PREVIEW_SIZE
                start = (candidate_page - 1) * limit
                parts.append("<p>" + str(len(rows)) + " candidate occurrences.</p><ul>")
                for row in rows[start:start + limit]:
                    description = ("Source " + row["archive_sha256"] +
                                   ", member " + str(row["member_ordinal"]) +
                                   ", SHA-256 " + row["sha256"] +
                                   (" (same archive)" if row["archive_sha256"] ==
                                    source["archive_sha256"] else " (other archive)"))
                    parts.append("<li>" + self.link(self.replay_link(row), row["url"]) +
                                 " - " + escape(description) + "<br>" +
                                 escape(member_time_label(row)) + "</li>")
                parts.append("</ul>")
                if not detail and len(rows) > limit:
                    parts.append(self.link(self.missing_link(m["id"]), "All candidate pages"))
                if detail:
                    pages = (len(rows) + limit - 1) // limit
                    if candidate_page > pages:
                        raise ValueError("Candidate page out of range")
                    for n, label in ((candidate_page - 1, "Previous candidates"),
                                     (candidate_page + 1, "Next candidates")):
                        if 1 <= n <= pages:
                            parts.append("<p>" + self.link("/missing/" + str(m["id"]) +
                                         "?page=" + str(n) + "#m" + str(m["id"]), label) + "</p>")
            elif candidate_page != 1:
                raise ValueError("No candidate pages for this reference")
        elif candidate_page != 1:
            raise ValueError("No candidate pages for this reference")
        parts.append("</li>")
        return "".join(parts)

    def missing_page(self, conflicts_only=False, query=""):
        params = parse_qs(query, keep_blank_values=True, max_num_fields=2,
                          strict_parsing=True)
        if any(len(v) != 1 for v in params.values()):
            raise ValueError("Repeated report parameter")
        number = self.report_number(params.pop("page", ["1"])[0])
        if conflicts_only:
            if params:
                raise ValueError("Unexpected conflict report filter")
            params = {"reason": ["conflicting-candidates"]}
        if len(params) > 1 or any(k not in self.missing_filters for k in params):
            raise ValueError("Choose one report filter")
        key, values = next(iter(params.items()), ("", [""]))
        value = values[0]
        selected = self.missing_filters[key].get(value, ()) if key else self.missing
        pages = max(1, (len(selected) + MISSING_PAGE_SIZE - 1) // MISSING_PAGE_SIZE)
        if number > pages:
            raise ValueError("Report page out of range")
        start = (number - 1) * MISSING_PAGE_SIZE
        visible = selected[start:start + MISSING_PAGE_SIZE]
        parts = [
            "<p>These are reference occurrences, not unique resources. "
            "The report covers only the current reconstruction. No live fallback.</p>",
            "<p>" + str(len(self.missing)) + " unresolved reference occurrences. "
            '<a href="/missing.html">All occurrences</a> | '
            '<a href="/missing/conflicts">Conflicting candidates only</a></p>',
            "<p>Older /missing.html#mID bookmarks do not transmit the fragment to "
            "the server. For reference ID, use /missing/ID (for example /missing/1). "
            "Replay links use the direct reference address.</p>",
            "<h2>Reasons</h2>",
        ]
        for reason, items in sorted(self.missing_filters["reason"].items()):
            label, description = self.REASONS.get(reason, (reason, "Unclassified reason."))
            parts.append("<p><strong>" +
                         self.link(self.missing_list_link("reason", reason), label) +
                         ": " + str(len(items)) + "</strong> - " + escape(description) + "</p>")
        for filter_key, heading in (("archive", "Source archive"),
                                    ("role", "Reference role"), ("scope", "Target scope")):
            parts.append("<h2>" + heading + " (all occurrences)</h2><ul>")
            for item_value, items in sorted(self.missing_filters[filter_key].items()):
                parts.append("<li>" + self.link(self.missing_list_link(filter_key, item_value),
                             item_value) + ": " + str(len(items)) + "</li>")
            parts.append("</ul>")
        if key:
            parts.append("<p>Filter: " + escape(key + " = " + value) + "</p>")
        parts.append("<p>Showing " + str(start + 1 if visible else 0) + "-" +
                     str(start + len(visible)) + " of " + str(len(selected)) +
                     " matching occurrences; page " + str(number) + " of " + str(pages) + ".</p>")
        links = []
        for n, label in ((1, "First"), (number - 1, "Previous"),
                         (number + 1, "Next"), (pages, "Last")):
            if 1 <= n <= pages and n != number:
                links.append(self.link(self.missing_list_link(key, value, n), label))
        navigation = "<p>" + " | ".join(links) + "</p>"
        parts.append(navigation + "<h2>Reference occurrences</h2><ol>")
        parts.extend(self.missing_item(m) for m in visible)
        parts.append("</ol>" + navigation)
        return self.document("Conflicting references" if conflicts_only else
                             "Missing or unavailable references", "".join(parts))

    def missing_detail(self, mid, query):
        item = self.missing_by_id.get(mid)
        if item is None:
            return 404, self.document("Reference not found", "")
        params = parse_qs(query, keep_blank_values=True, max_num_fields=1,
                          strict_parsing=True)
        if any(k != "page" or len(v) != 1 for k, v in params.items()):
            raise ValueError("Invalid candidate page query")
        number = self.report_number(params.get("page", ["1"])[0])
        return 200, self.document("Missing reference " + str(mid),
                                  "<ol>" + self.missing_item(item, detail=True,
                                                             candidate_page=number) + "</ol>")

    @staticmethod
    def site_key(stem):
        # Conservative path-shape inference, never merge hosts or case.
        # Numeric addresses in the historical neighbourhood layout are
        # candidates, not proof of ownership or historical membership.
        parts = stem.lstrip(b"/").split(b"/")
        if len(parts) == 1:
            return ("host-root", b"")
        if len(parts) >= 3 and re.fullmatch(rb"[0-9]{4}", parts[1]):
            return ("neighbourhood", b"/".join(parts[:2]))
        if len(parts) >= 4 and re.fullmatch(rb"[0-9]{4}", parts[2]):
            return ("neighbourhood", b"/".join(parts[:3]))
        return ("directory", parts[0])

    @staticmethod
    def site_link(host, category, prefix):
        return "/sites/" + host + "/" + category + "/" + quote_from_bytes(prefix, safe="")

    @staticmethod
    def site_label(category, prefix):
        return "Host-level pages" if category == "host-root" else prefix.decode("utf-8", "replace")

    @staticmethod
    def replay_link(row):
        # Full source digest and source-local ordinal survive reordered builds.
        return ("/replay/" + row["archive_sha256"] + "/" +
                str(row["member_ordinal"]) + "/" + row["host"] +
                quote_from_bytes(bytes.fromhex(row["path_hex"]), safe="/"))

    def replay_row(self, request):
        # Only manifest-derived canonical paths are accepted; never translate
        # an arbitrary historical pathname into a filesystem path.
        return self.by_replay.get(urlsplit(request).path) if not urlsplit(request).query else None

    def rewrite_presentation(self, row, text):
        # Work from the existing derived presentation, not original HTML or
        # a second URL resolver. Preserve the previously chosen occurrences.
        base = "/" + row["presentation"]
        def rewrite(ref, role):
            if ref.startswith("#"):
                return ref
            try:
                u = urlsplit(urljoin(base, ref))
                if u.scheme or u.netloc or u.query:
                    return "/not-captured"
                target = self.by_presentation.get(u.path)
                if target is not None:
                    link = self.replay_link(target)
                elif u.path == "/missing.html" and re.fullmatch(r"m[1-9][0-9]{0,8}", u.fragment):
                    return self.missing_link(int(u.fragment[1:]))
                elif u.path in ("/missing.html", "/not-captured"):
                    link = u.path
                else:
                    return "/not-captured"
                return link + ("#" + u.fragment if u.fragment else "")
            except (ValueError, UnicodeError):
                return "/not-captured"
        if row["presentation"].endswith("/style.css"):
            return rewrite_css(text, rewrite)
        parser = Presentation(rewrite)
        parser.feed(text)
        parser.close()
        return "".join(parser.out)

    @staticmethod
    def history_link(host, path):
        # Encode the complete member path, including literal query separators.
        return "/history/" + host + quote_from_bytes(path, safe="/")

    @staticmethod
    def browse_link(host, group=None):
        return "/browse/" + host + ("/" + quote_from_bytes(group, safe="")
                                    if group is not None else "")

    @staticmethod
    def link(url, label):
        return '<a href="' + escape(url, quote=True) + '">' + escape(label) + '</a>'

    @staticmethod
    def document(title, body):
        return page(title, '<nav><a href="/browse/">Hosts</a> | <a href="/cases">Case collisions</a> | '
                    '<a href="/dates">Date evidence</a> | '
                    '<a href="/index.html">Original directory</a> | '
                    '<a href="/missing.html">Missing resources</a></nav>'
                    '<h1>' + escape(title) + '</h1>' + body)

    def hosts_page(self):
        items = []
        for host, groups in sorted(self.groups.items()):
            items.append("<li>" + self.link(self.browse_link(host), host) +
                         f" - {len(self.site_groups[host]):,} candidate site groups; "
                         f"{sum(len(p) for p in groups.values()):,} HTML URL keys</li>")
        return self.document("GeoCities - Historical directory",
                             "<p>Choose an original hostname. Candidate sites are inferred from "
                             "historical path shapes, not verified owners or memberships.</p><ul>" +
                             "".join(items) + "</ul>")

    def host_page(self, host):
        groups = self.groups.get(host)
        if groups is None:
            return None
        body = "<p>Candidate sites are inferred, not verified. Original path case is retained.</p>"
        sites = self.site_groups[host]
        neighbourhoods = defaultdict(list)
        for (category, prefix), paths in sorted(sites.items()):
            if category == "neighbourhood":
                neighbourhoods[prefix.rsplit(b"/", 1)[0]].append((prefix, paths))
        def site_item(category, prefix, paths):
            return ("<li>" + self.link(self.site_link(host, category, prefix),
                                      self.site_label(category, prefix)) +
                    f" - {len(paths):,} HTML URL keys</li>")
        if neighbourhoods:
            body += "<h2>Numbered neighbourhood address candidates</h2>"
            for area, entries in sorted(neighbourhoods.items()):
                body += "<h3>" + escape(area.decode("utf-8", "replace")) + "</h3><ul>"
                body += "".join(site_item("neighbourhood", prefix, paths) for prefix, paths in entries)
                body += "</ul>"
        body += "<h2>Other directory / account candidates and host-level pages</h2><ul>"
        body += "".join(site_item(category, prefix, paths)
                        for (category, prefix), paths in sorted(sites.items())
                        if category != "neighbourhood")
        body += "</ul><h2>Original top-level directory groups</h2><ul>"
        for group, paths in sorted(groups.items()):
            body += ("<li>" + self.link(self.browse_link(host, group), group.decode("utf-8", "replace")) +
                     f" - {len(paths):,} HTML URL keys</li>")
        return self.document(host, body + "</ul>")

    def site_page(self, host, category, prefix):
        paths = self.site_groups.get(host, {}).get((category, prefix))
        if paths is None:
            return None
        return self.paths_page(host, paths, self.site_label(category, prefix),
                               "<p>Inferred grouping only; all captured URL keys and variants are retained.</p>")

    def group_page(self, host, group):
        paths = self.groups.get(host, {}).get(group)
        if paths is None:
            return None
        return self.paths_page(host, paths, group.decode("utf-8", "replace"), "")

    def paths_page(self, host, paths, label, intro):
        items = []
        def order(path):
            return (not bool(re.search(rb"/index\.html?(?:\?|$)", path, re.I)), path.count(b"/"), path)
        for path in sorted(paths, key=order):
            rows = self.index[host, path]
            items.append("<li>" + self.link(self.history_link(host, path),
                                          historic_url(host, path)) +
                         (f" - {len(rows)} occurrences" if len(rows) > 1 else "") +
                         " | " + self.version_link(rows[0]) + "</li>")
        return self.document(host + " - " + label,
                             "<p>" + self.link(self.browse_link(host), "Back to host") + "</p>" +
                             intro + "<ul>" + "".join(items) + "</ul>")

    def lookup(self, host, path):
        rows = self.index.get((host, path), [])
        if not rows and b"?" not in path:
            prefix = path.rstrip(b"/") + b"/"
            rows = [row for name in (b"index.html", b"index.htm", b"Index.html", b"INDEX.HTM")
                    for row in self.index.get((host, prefix + name), [])]
        return rows

    def variants_page(self, host, path, rows, case_only=False):
        items = []
        for row in sorted(rows, key=lambda r: (r["archive_sha256"], r["member_ordinal"], r["id"])):
            label = ("Source " + row["archive_sha256"][:12] +
                     ", member " + str(row["member_ordinal"]))
            items.append("<li>" + self.link(self.replay_link(row), label) +
                         " - " + escape(row["sha256"][:16]) +
                         " - " + escape(row["url"]) + "<br>" +
                         escape(member_time_label(row)) + " | " + self.date_link(row) +
                         " | " + self.version_link(row) + "</li>")
        digests = len({r["sha256"] for r in rows})
        equivalence = ("Equivalent payloads" if digests == 1 else "Conflicting payloads")
        intro = ("No exact path or directory-index match. These are case-related candidates; "
                 "choose explicitly." if case_only else
                 "Multiple occurrences or index candidates are available. Choose a source-specific version.")
        return self.document(historic_url(host, path),
                             "<p>" + intro + " " + equivalence + "; " + str(len(rows)) + " occurrences, " +
                             str(digests) + " distinct payloads. Capture dates are unknown. "
                             "Member modification times do not establish capture chronology.</p><ul>" +
                             "".join(items) + "</ul>")

    def route(self, request):
        """Return (status, body or redirect location), or None for static replay."""
        try:
            u = urlsplit(request)
            if u.scheme or u.netloc:
                return 400, self.document("Invalid request", "")
            if u.path in ("/", "/browse", "/browse/"):
                return 200, self.hosts_page()
            if u.path == "/dates":
                return 200, self.date_page(u.query)
            if u.path.startswith("/dates/"):
                if u.query:
                    raise ValueError("Unexpected date detail query")
                oid = u.path[len("/dates/"):]
                return self.date_detail(0 if oid == "0" else self.report_number(oid))
            if u.path.startswith("/versions/"):
                oid = u.path[len("/versions/"):]
                return self.version_page(0 if oid == "0" else self.report_number(oid), u.query)
            if u.path == "/cases":
                return 200, self.case_page(u.query)
            if u.path.startswith("/cases/"):
                return self.case_detail(self.report_number(u.path[len("/cases/"):]), u.query)
            if u.path == "/missing.html":
                return 200, self.missing_page(query=u.query)
            if u.path == "/missing/conflicts":
                return 200, self.missing_page(conflicts_only=True, query=u.query)
            if u.path.startswith("/missing/"):
                return self.missing_detail(self.report_number(u.path[len("/missing/"):]), u.query)
            if u.path.startswith("/browse/"):
                host, sep, group = u.path[len("/browse/"):].partition("/")
                host = host.lower()
                body = self.group_page(host, unquote_to_bytes(group)) if sep and group else self.host_page(host)
            elif u.path.startswith("/sites/"):
                parts = u.path[len("/sites/"):].split("/", 2)
                body = (self.site_page(parts[0].lower(), parts[1], unquote_to_bytes(parts[2]))
                        if len(parts) == 3 and "/" not in parts[2] else None)
            elif u.path.startswith("/history/"):
                host, sep, rest = u.path[len("/history/"):].partition("/")
                if not sep:
                    return 404, self.document("Historical path not captured", "")
                host = host.lower()
                path = b"/" + unquote_to_bytes(rest)
                # A normal query-bearing address is accepted as well as the
                # lossless path-encoded alias. Do not strip or fold queries.
                if u.query:
                    path += b"?" + u.query.encode("utf-8")
                rows = self.lookup(host, path)
                if len(rows) == 1:
                    return 302, self.replay_link(rows[0])
                if rows:
                    body = self.variants_page(host, path, rows)
                elif b"?" not in path and historical_key(host.encode("ascii") + path):
                    candidates, tier = reference_candidates(historic_url(host, path),
                                                             "utf-8", self.index, self.folded)
                    body = (self.variants_page(host, path, candidates, case_only=True)
                            if candidates and tier in ("unique-case", "unique-case-index")
                            else None)
                else:
                    body = None
            else:
                return None
        except (ValueError, UnicodeError):
            return 400, self.document("Invalid request", "")
        if body is None:
            return 404, self.document("Historical path not captured", "<p>No live fallback.</p>")
        return 200, body


class BrowseHandler(Handler):
    def __init__(self, *args, archive_directory, **kwargs):
        self.archive_directory = archive_directory
        super().__init__(*args, **kwargs)

    def send_head(self):
        if self.path.startswith("/replay/"):
            try:
                row = self.archive_directory.replay_row(self.path)
            except (ValueError, UnicodeError):
                row = None
            if row is None:
                self.send_error(404, "Historical occurrence not captured")
                return None
            original = self.path
            self.path = "/" + row["presentation"]
            try:
                if not row["presentation"].endswith(("/page.html", "/style.css")):
                    # Use the existing MIME and attachment handling for assets.
                    return super().send_head()
                local = Path(self.directory) / row["presentation"]
                with local.open("rb") as f:
                    data = f.read(4 * MAX_TEXT + 1)
                if len(data) > 4 * MAX_TEXT:
                    self.send_error(413, "Presentation exceeds replay limit")
                    return None
                data = self.archive_directory.rewrite_presentation(
                    row, data.decode("utf-8")).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", self.guess_type(str(local)))
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                return BytesIO(data)
            except (OSError, UnicodeError, ValueError):
                self.send_error(404, "Presentation unavailable")
                return None
            finally:
                self.path = original
        result = self.archive_directory.route(self.path)
        if result is None:
            return super().send_head()
        status, value = result
        self.send_response(status)
        if status == 302:
            self.send_header("Location", value)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        data = value.encode("utf-8", "replace")
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        return BytesIO(data)


def serve(root, port, browse=False):
    from functools import partial
    if not (root/"summary.json").is_file() or not (root/"site"/"index.html").is_file():
        raise ValueError("Incomplete build; refuse to serve")
    handler = partial(Handler, directory=str(root/"site"))
    if browse:
        manifest = json.loads((root/"manifest.json").read_text())
        directory = ArchiveDirectory(manifest["records"], manifest["missing"], root=root)
        handler = partial(BrowseHandler, directory=str(root/"site"), archive_directory=directory)
    with ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
        print(f"Private preview: http://127.0.0.1:{port}/", flush=True)
        server.serve_forever()

def verify_browse(root):
    """Read-only HTTP acceptance in a temporary loopback server, no fixed port.

    Measure the actual manifest startup and response sizes; report aggregates
    only. Never open original archives or replace a running preview.
    """
    from functools import partial
    from http.client import HTTPConnection
    from threading import Thread
    from time import perf_counter
    import resource

    if not (root / "summary.json").is_file() or not (root / "site/index.html").is_file():
        raise ValueError("Incomplete build; refuse to validate")
    started = perf_counter()
    with (root / "manifest.json").open(encoding="utf-8") as stream:
        manifest = json.load(stream)
    load_seconds = perf_counter() - started
    started = perf_counter()
    directory = ArchiveDirectory(manifest["records"], manifest["missing"], root=root)
    index_seconds = perf_counter() - started
    # Independent reference ordering and membership expectations from manifest.
    missing = sorted(manifest["missing"], key=lambda row: row["id"])
    total = len(missing)
    counts = Counter(row["reason"] for row in missing)
    report = dict(records=len(manifest["records"]), missing_references=total,
                  reason_counts=dict(counts), manifest_load_seconds=round(load_seconds, 4),
                  directory_index_seconds=round(index_seconds, 4), checks={})

    def require(condition, message):
        if not condition:
            raise ValueError("Browser validation: " + message)

    handler = partial(BrowseHandler, directory=str(root / "site"),
                      archive_directory=directory)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            def get(name, route, expected_status=200, expected_ids=None, marker=None):
                connection = HTTPConnection("127.0.0.1", server.server_port, timeout=15)
                try:
                    before = perf_counter()
                    connection.request("GET", route)
                    response = connection.getresponse()
                    # Reject unexpectedly large responses instead of reading an
                    # unbounded legacy report. This is a diagnostic budget.
                    body = response.read(8 * 1024**2 + 1)
                    elapsed = perf_counter() - before
                    require(len(body) <= 8 * 1024**2, name + " response exceeds 8 MiB")
                    require(response.status == expected_status, name + " HTTP status")
                    require(response.getheader("Content-Length") == str(len(body)),
                            name + " content length")
                    require(response.getheader("Content-Security-Policy") == CSP,
                            name + " CSP")
                    require(response.getheader("Cache-Control") == "no-store",
                            name + " cache policy")
                    if expected_ids is not None:
                        actual = [int(value) for value in re.findall(rb'<li id="m([0-9]+)"', body)]
                        require(actual == expected_ids, name + " reference IDs")
                    if marker is not None:
                        require(marker.encode("utf-8") in body, name + " report count")
                    report["checks"][name] = dict(status=response.status, bytes=len(body),
                                                  seconds=round(elapsed, 4))
                    return body
                finally:
                    connection.close()

            def check_pages(name, route, rows):
                pages = max(1, (len(rows) + MISSING_PAGE_SIZE - 1) // MISSING_PAGE_SIZE)
                for number in sorted({1, min(2, pages), pages}):
                    query = ("&" if "?" in route else "?") + "page=" + str(number)
                    start = (number - 1) * MISSING_PAGE_SIZE
                    expected = [m["id"] for m in rows[start:start + MISSING_PAGE_SIZE]]
                    body = get(name + "_" + str(number), route + query,
                               expected_ids=expected,
                               marker="of " + str(len(rows)) + " matching occurrences")
                    if number < pages:
                        require(b">Next</a>" in body, name + " next link")
                    if number > 1:
                        require(b">Previous</a>" in body, name + " previous link")

            # The hosts page can legitimately be larger than a report page;
            # avoid rendering it here. Test only bounded report routes.
            check_pages("all", "/missing.html", missing)
            conflicts = [m for m in missing if m["reason"] == "conflicting-candidates"]
            check_pages("conflicts", "/missing/conflicts", conflicts)
            for reason in sorted(counts):
                check_pages("reason_" + reason, "/missing.html?" + urlencode({"reason": reason}),
                            [m for m in missing if m["reason"] == reason])
            if missing:
                # Sample each non-reason filter using the first occurrence.
                # Names in results remain generic, not private archive data.
                first = missing[0]
                for key, field in (("archive", "source_archive_sha256"), ("role", "role")):
                    value = first[field]
                    check_pages(key, "/missing.html?" + urlencode({key: value}),
                                [m for m in missing if m[field] == value])
                scope = directory.target_scope(first)
                check_pages("scope", "/missing.html?" + urlencode({"scope": scope}),
                            [m for m in missing if directory.target_scope(m) == scope])
                for item, label in ((first, "first"), (missing[-1], "last")):
                    get("reference_" + label, "/missing/" + str(item["id"]),
                        expected_ids=[item["id"]])
                if conflicts:
                    item = conflicts[0]
                    get("reference_conflict", "/missing/" + str(item["id"]),
                        expected_ids=[item["id"]], marker="No automatic selection.")
            # Test the case browser against independently classified exact paths.
            expected_cases = defaultdict(list)
            for row in manifest["records"]:
                if "presentation" in row:
                    path = bytes.fromhex(row["path_hex"])
                    if b"?" not in path:
                        expected_cases[row["host"], path.lower()].append(row)
            groups = [rows for _, rows in sorted(expected_cases.items())
                      if len({r["path_hex"] for r in rows}) > 1]
            report["case_groups"] = dict(equivalent=sum(len({r["sha256"] for r in rows}) == 1
                                                        for rows in groups),
                                         conflicting=sum(len({r["sha256"] for r in rows}) > 1
                                                         for rows in groups),
                                         occurrences=sum(map(len, groups)))
            for mode in ("all", "equivalent", "conflicting"):
                ids = [i for i, rows in enumerate(groups, 1) if mode == "all" or
                       (len({r["sha256"] for r in rows}) == 1) == (mode == "equivalent")]
                pages = max(1, (len(ids) + MISSING_PAGE_SIZE - 1) // MISSING_PAGE_SIZE)
                for number in sorted({1, pages}):
                    body = get("case_" + mode + "_" + str(number),
                               "/cases?" + urlencode({"kind": mode, "page": number}),
                               marker=str(len(ids)) + " matching groups")
                    actual = [int(v) for v in re.findall(rb'<li id="c([0-9]+)"', body)]
                    start = (number - 1) * MISSING_PAGE_SIZE
                    require(actual == ids[start:start + MISSING_PAGE_SIZE], "case group IDs")
                if ids and mode != "all":
                    i = ids[0]
                    rows = sorted(groups[i-1], key=lambda r: (r["path_hex"], r["archive_sha256"],
                                                              r["member_ordinal"]))
                    body = get("case_detail_" + mode, "/cases/" + str(i),
                               marker="No automatic selection.")
                    actual = [int(v) for v in re.findall(rb'<li id="o([0-9]+)"', body)]
                    require(actual == [r["id"] for r in rows[:MISSING_PAGE_SIZE]], "case occurrence IDs")
            get("case_invalid", "/cases?page=0", 400)
            get("case_unknown", "/cases/" + str(len(groups) + 1), 404)
            report["index_conflict_evidence"] = directory.index_conflict_audit()
            get("dates", "/dates", marker="not capture chronology")
            years = defaultdict(list)
            for row in sorted(manifest["records"], key=lambda r: r["id"]):
                if "presentation" in row:
                    stamp = member_datetime(row)
                    years[str(stamp.year) if stamp else "unknown"].append(row)
            for year in sorted(years):
                rows = years[year]
                pages = (len(rows) + MISSING_PAGE_SIZE - 1) // MISSING_PAGE_SIZE
                for number in sorted({1, pages}):
                    body = get("dates_" + year + "_" + str(number),
                               "/dates?" + urlencode({"year": year, "page": number}),
                               marker=str(len(rows)) + " occurrences")
                    actual = [int(v) for v in re.findall(rb'<li id="d([0-9]+)"', body)]
                    start = (number - 1) * MISSING_PAGE_SIZE
                    require(actual == [r["id"] for r in rows[start:start + MISSING_PAGE_SIZE]],
                            "date occurrence IDs")
            if directory.by_id:
                first = next(iter(directory.by_id.values()))
                get("date_detail", "/dates/" + str(first["id"]), marker="Verified capture date: unknown")
                get("version_detail", "/versions/" + str(first["id"]), marker="No automatic selection.")
            for i, row in enumerate(r for year, rows in sorted(years.items())
                                    if year != "unknown" and int(year) > 2009 for r in rows):
                if i >= 32:
                    break
                get("late_date_" + str(i), "/dates/" + str(row["id"]),
                    marker="Verified capture date: unknown")
            report["late_mtime_evidence"] = directory.late_mtime_audit()
            get("dates_invalid", "/dates?page=0", 400)
            get("invalid_page", "/missing.html?page=0", 400)
            get("unknown_reference", "/missing/" + str(max([m["id"] for m in missing], default=0) + 1), 404)
        finally:
            server.shutdown()
            worker.join(timeout=5)
    # Linux ru_maxrss is KiB, the supported target. Process high-water,
    # including JSON loading and validation, not an isolated server RSS.
    report["peak_process_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report["result"] = "PASS"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("build")
    p.add_argument("source", type=Path); p.add_argument("output", type=Path); p.add_argument("--sha256")
    p = sub.add_parser("combine")
    p.add_argument("source", type=Path); p.add_argument("additional", type=Path)
    p.add_argument("output", type=Path); p.add_argument("--sha256"); p.add_argument("--additional-sha256")
    p = sub.add_parser("extend", help="extend a completed two-source base with one pinned BZIP2 TAR")
    p.add_argument("base", type=Path); p.add_argument("source", type=Path)
    p.add_argument("output", type=Path); p.add_argument("--sha256", required=True)
    p = sub.add_parser("audit", help="aggregate case and TAR mtime evidence from existing manifest")
    p.add_argument("output", type=Path)
    p = sub.add_parser("reference-audit", help="read-only aggregate reference and identity census")
    p.add_argument("output", type=Path)
    p = sub.add_parser("redirect-audit", help="read-only meta-refresh evidence classification")
    p.add_argument("output", type=Path)
    p.add_argument("--evidence", type=Path, help="optional private JSONL evidence outside workspace")
    p = sub.add_parser("missing-audit", help="read-only aggregate missing-reference population study")
    p.add_argument("output", type=Path)
    p = sub.add_parser("verify-workspace", help="read-only manifest, payload and presentation integrity check")
    p.add_argument("output", type=Path)
    p = sub.add_parser("verify-browse", help="automated read-only HTTP report acceptance")
    p.add_argument("output", type=Path)
    p = sub.add_parser("serve")
    p.add_argument("output", type=Path); p.add_argument("--port", type=int, default=8765)
    p.add_argument("--browse", action="store_true", help="read-only historical directory and entry aliases")
    args = parser.parse_args()
    if args.command == "build":
        build(args.source, args.output, args.sha256)
    elif args.command == "combine":
        build(args.source, args.output, args.sha256, additional=args.additional,
              additional_expected=args.additional_sha256)
    elif args.command == "extend":
        build(args.source, args.output, args.sha256, base=args.base)
    elif args.command == "audit":
        manifest = json.loads((args.output / "manifest.json").read_text())
        directory = ArchiveDirectory(manifest["records"], manifest["missing"], root=args.output)
        report = directory.evidence_audit()
        report["late_mtime_evidence"] = directory.late_mtime_audit()
        print(json.dumps(report, indent=2))
    elif args.command == "reference-audit":
        print(json.dumps(reference_audit(args.output.resolve()), indent=2))
    elif args.command == "redirect-audit":
        print(json.dumps(redirect_audit(args.output.resolve(), args.evidence), indent=2))
    elif args.command == "missing-audit":
        print(json.dumps(missing_audit(args.output.resolve()), indent=2))
    elif args.command == "verify-workspace":
        print(json.dumps(verify_workspace(args.output.resolve()), indent=2))
    elif args.command == "verify-browse":
        print(json.dumps(verify_browse(args.output.resolve()), indent=2))
    else:
        serve(args.output.resolve(), args.port, args.browse)

if __name__ == "__main__":
    main()
