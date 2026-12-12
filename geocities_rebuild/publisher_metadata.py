"""Offline bounded metadata readers. Claims only, never fetch or execute content."""
import hashlib
import re
from xml.parsers import expat

from .source_inventory import components, raw_key, MAX_ENTRIES

MAX_BYTES = 16 * 1024 * 1024
MAX_NODES = 300000
MAX_DEPTH = 32
MAX_PATH = 4096
MAX_INT = (1 << 63) - 1


def _input(data):
    if type(data) is not bytes or not 0 < len(data) <= MAX_BYTES:
        raise ValueError("Metadata byte budget exceeded or invalid input")


def _path(path):
    if len(path) > MAX_PATH:
        raise ValueError("Path budget exceeded")
    components(path)
    return raw_key(path)


def _size(value):
    if type(value) is not int or not 0 <= value <= MAX_INT:
        raise ValueError("Invalid size")
    return value


def _result(data, kind, rows, **extra):
    return dict(metadata_sha256=hashlib.sha256(data).hexdigest(),
                kind=kind, entries=rows, provenance_verified=False,
                payload_fixity_verified=False, **extra)


def read_publisher_xml(data):
    """Read Archive.org-style files/file records; no implicit local path mapping.

    XML names are XML-decoded UTF-8 representations, not original filesystem
    bytes. Unknown fields are ignored, not treated as checksums.
    """
    _input(data)
    data.decode("utf-8")
    parser = expat.ParserCreate("UTF-8")
    stack, rows, seen = [], [], set()
    row, field, chunks = None, None, []
    nodes = 0

    def forbidden(*args):
        raise ValueError("DTD, entities and external references forbidden")

    def start(name, attrs):
        nonlocal row, field, chunks, nodes
        nodes += 1
        if nodes > MAX_NODES or len(stack) >= MAX_DEPTH:
            raise ValueError("XML structural budget exceeded")
        stack.append(name)
        if len(stack) == 1 and name != "files":
            raise ValueError("Unexpected XML root")
        if len(stack) == 2:
            if name != "file" or "name" not in attrs or len(rows) >= MAX_ENTRIES:
                raise ValueError("Invalid publisher file entry")
            key = _path(attrs["name"].encode("utf-8"))
            if key in seen:
                raise ValueError("Duplicate publisher path")
            seen.add(key)
            row = {"publisher_path_b64": key}
        if len(stack) == 3 and name in {"size", "md5", "sha1", "sha256"}:
            if name in row:
                raise ValueError("Duplicate checksum or size field")
            field, chunks = name, []
        elif field is not None:
            raise ValueError("Nested checksum field")

    def chars(value):
        if field is not None:
            chunks.append(value)
            if sum(map(len, chunks)) > 256:
                raise ValueError("Checksum field too long")

    def end(name):
        nonlocal row, field, chunks
        if len(stack) == 3 and field is not None:
            value = "".join(chunks).strip()
            if field == "size":
                if not re.fullmatch(r"[0-9]{1,19}", value):
                    raise ValueError("Invalid publisher size")
                row[field] = _size(int(value))
            else:
                length = {"md5": 32, "sha1": 40, "sha256": 64}[field]
                if not re.fullmatch(r"[0-9a-fA-F]{%d}" % length, value):
                    raise ValueError("Invalid publisher checksum")
                row[field] = value.lower()
            field, chunks = None, []
        if len(stack) == 2:
            rows.append(row)
            row = None
        stack.pop()

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = chars
    parser.StartDoctypeDeclHandler = forbidden
    parser.EntityDeclHandler = forbidden
    parser.ExternalEntityRefHandler = forbidden
    parser.XmlDeclHandler = lambda version, encoding, standalone: (
        forbidden() if encoding and encoding.lower() != "utf-8" else None)
    try:
        parser.Parse(data, True)
    except expat.ExpatError as exc:
        raise ValueError("Invalid XML metadata") from exc
    if not rows:
        raise ValueError("Empty publisher list")
    return _result(data, "publisher-xml", rows, path_encoding="xml-decoded-utf8")


class _Bencode:
    """Strict canonical bencode, preserving the exact top-level info slice."""
    def __init__(self, data):
        self.data, self.i, self.nodes, self.info_span = data, 0, 0, None

    def token(self, depth=0):
        self.nodes += 1
        if depth > MAX_DEPTH or self.nodes > MAX_NODES or self.i >= len(self.data):
            raise ValueError("Bencode structural budget or truncation")
        d, i = self.data, self.i
        ch = d[i:i+1]
        if ch == b"i":
            end = d.find(b"e", i+1, i+22)
            if end < 0 or not re.fullmatch(rb"0|-?[1-9][0-9]{0,18}", d[i+1:end]):
                raise ValueError("Invalid bencode integer")
            self.i = end+1
            value = int(d[i+1:end])
            if not -MAX_INT-1 <= value <= MAX_INT:
                raise ValueError("Integer overflow")
            return value
        if ch in (b"d", b"l"):
            self.i += 1
            result = {} if ch == b"d" else []
            last = None
            while d[self.i:self.i+1] != b"e":
                if ch == b"d":
                    key = self.token(depth+1)
                    if type(key) is not bytes or (last is not None and key <= last):
                        raise ValueError("Unsorted or duplicate dictionary key")
                    last = key
                    start = self.i
                    result[key] = self.token(depth+1)
                    if depth == 0 and key == b"info":
                        self.info_span = (start, self.i)
                else:
                    result.append(self.token(depth+1))
            self.i += 1
            return result
        end = d.find(b":", i, i+10)
        if end < 0 or not re.fullmatch(rb"0|[1-9][0-9]{0,8}", d[i:end]):
            raise ValueError("Invalid byte-string length")
        n = int(d[i:end])
        self.i = end+1+n
        if self.i > len(d):
            raise ValueError("Truncated byte string")
        return d[end+1:self.i]


def _segment(value):
    if type(value) is not bytes or b"/" in value:
        raise ValueError("Invalid torrent path component")
    components(value)
    return value


def read_torrent_v1(data):
    """Read canonical v1 metainfo, retaining raw byte paths and piece claims.

    Does not run a torrent client, verify pieces or authenticate the publisher.
    UTF-8 aliases, if present, never replace original path/name fields.
    """
    _input(data)
    parser = _Bencode(data)
    top = parser.token()
    if parser.i != len(data) or type(top) is not dict or parser.info_span is None:
        raise ValueError("Invalid torrent metainfo")
    info = top[b"info"]
    if type(info) is not dict or b"meta version" in info or b"file tree" in info:
        raise ValueError("Only v1 metainfo supported")
    name = _segment(info.get(b"name"))
    piece_length = _size(info.get(b"piece length"))
    pieces = info.get(b"pieces")
    if not piece_length or type(pieces) is not bytes or len(pieces) % 20:
        raise ValueError("Invalid piece metadata")
    if (b"files" in info) == (b"length" in info):
        raise ValueError("Expected exactly one file layout")
    rows, paths, total = [], set(), 0
    files = info.get(b"files", [{b"path": [name], b"length": info.get(b"length")}])
    if type(files) is not list or not 1 <= len(files) <= MAX_ENTRIES:
        raise ValueError("Invalid file count")
    for item in files:
        if type(item) is not dict or b"attr" in item or b"symlink path" in item:
            raise ValueError("Unsupported torrent file entry")
        parts = item.get(b"path")
        if type(parts) is not list or not 1 <= len(parts) <= MAX_DEPTH:
            raise ValueError("Invalid torrent path")
        path = b"/".join(_segment(p) for p in parts)
        key = _path(path)
        if key in paths:
            raise ValueError("Duplicate torrent path")
        paths.add(key)
        size = _size(item.get(b"length"))
        rows.append(dict(path_b64=key, size=size, stream_offset=total))
        total = _size(total+size)
    raw_paths = {tuple(components(b"/".join(_segment(p) for p in item[b"path"])))
                 for item in files}
    if any(path[:i] in raw_paths for path in raw_paths for i in range(1, len(path))):
        raise ValueError("Torrent file/directory collision")
    if len(pieces)//20 != (total+piece_length-1)//piece_length:
        raise ValueError("Piece count does not match total length")
    start, end = parser.info_span
    return _result(data, "torrent-v1", rows, name_b64=raw_key(name),
                   multi_file=b"files" in info, total_bytes=total,
                   info_sha1=hashlib.sha1(data[start:end], usedforsecurity=False).hexdigest(),
                   info_sha256=hashlib.sha256(data[start:end]).hexdigest(),
                   piece_length=piece_length, pieces_hex=pieces.hex())
