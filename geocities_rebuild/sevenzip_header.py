"""Strict synthetic 7z header identity reader; no member extraction.

Supports only single-coder, single-input/output Copy/LZMA2 folders and
inline file properties. Encoded header: one bounded Copy/LZMA2/LZMA1 stream.
Raw names are bytes, not filesystem paths. Never use for real archives.
"""
import hashlib
import lzma
import struct
import zlib

from .tar_stream import CHUNK, _limit
from .sevenzip_virtual import _Virtual

MAX_HEADER = 4*1024*1024
MAX_DICTIONARY = 8*1024*1024
MAX_MEMBERS = 10000
MAX_NAME = 8192
MAX_PAYLOAD = 64*1024*1024


class _Header:
    def __init__(self,data):
        self.data = data
        self.pos = 0

    def take(self,n):
        if not 0 <= n <= len(self.data)-self.pos:
            raise ValueError("Truncated 7z header")
        start = self.pos
        self.pos += n
        return self.data[start:self.pos]

    def byte(self):
        return self.take(1)[0]

    def expect(self,n):
        if self.byte()!=n:
            raise ValueError("Unexpected or unsupported 7z property")

    def number(self,maximum=MAX_PAYLOAD):
        first = self.byte()
        mask = 128
        for n in range(8):
            if not first & mask:
                value = ((first & (mask-1)) << (8*n)) | int.from_bytes(self.take(n),"little")
                break
            mask >>= 1
        else:
            value = int.from_bytes(self.take(8),"little")
        if value>maximum:
            raise ValueError("7z number exceeds budget")
        return value

    def done(self):
        if self.pos != len(self.data):
            raise ValueError("Trailing 7z header bytes")


def _bits(h,n):
    raw = h.take((n+7)//8)
    if n%8 and raw[-1] & ((1<<(8-n%8))-1):
        raise ValueError("Nonzero unused bit-vector bits")
    return [bool(raw[i//8] & (128>>(i%8))) for i in range(n)]


def _defined(h,n):
    b = h.byte()
    if b==1:
        return [True]*n
    if b==0:
        return _bits(h,n)
    raise ValueError("Invalid definition vector")


def _values(h,n,width,external=False):
    flags = _defined(h,n)
    if external:
        h.expect(0)
    return [int.from_bytes(h.take(width),"little") if flag else None for flag in flags]


def _streams(h,limit,*,encoded_header=False):
    h.expect(6)
    pos = h.number()
    n = h.number(MAX_MEMBERS)
    if not n:
        raise ValueError("No packed streams")
    h.expect(9)
    packed = [h.number() for _ in range(n)]
    if not all(packed) or sum(packed)>MAX_PAYLOAD:
        raise ValueError("Invalid packed extent")
    tag = h.byte()
    pack_crc = [None]*n
    if tag==10:
        pack_crc = _values(h,n,4)
        tag = h.byte()
    if tag!=0:
        raise ValueError("Unsupported pack property")
    h.expect(7)
    h.expect(11)
    if h.number(MAX_MEMBERS)!=n:
        raise ValueError("One packed stream per folder required")
    h.expect(0)
    folders = []
    for _ in range(n):
        if h.number(MAX_MEMBERS)!=1:
            raise ValueError("One coder per folder required")
        flags = h.byte()
        if flags & 0xd0 or not flags & 0x0f:
            raise ValueError("Unsupported coder flags")
        method_id = h.take(flags & 0x0f)
        options = {}
        if method_id==b"\x06\xf1\x07\x01":
            raise ValueError("Encrypted 7z coder unsupported")
        if flags==1 and method_id==b"\0":
            method, dictionary = "copy", None
        elif flags==0x21 and method_id==b"\x21":
            if h.number(1)!=1:
                raise ValueError("Invalid LZMA2 properties")
            prop = h.byte()
            if prop>40:
                raise ValueError("Invalid LZMA2 dictionary")
            dictionary = 0xffffffff if prop==40 else (2 | (prop&1)) << (prop//2+11)
            if dictionary>MAX_DICTIONARY:
                raise ValueError("LZMA2 dictionary exceeds budget")
            method = "lzma2"
        elif encoded_header and flags==0x23 and method_id==b"\x03\x01\x01":
            if h.number(5)!=5:
                raise ValueError("Invalid LZMA1 properties")
            props = h.take(5)
            prop = props[0]
            if prop>=225:
                raise ValueError("Invalid LZMA1 properties")
            lc, lp, pb = prop%9, (prop//9)%5, prop//45
            dictionary = int.from_bytes(props[1:],"little")
            if not 4096<=dictionary<=MAX_DICTIONARY or lc+lp>4:
                raise ValueError("LZMA1 dictionary or properties exceed budget")
            method = "lzma1"
            options = {"lc":lc,"lp":lp,"pb":pb}
        else:
            raise ValueError("Unsupported coder")
        folders.append({"method":method,"dictionary":dictionary,**options})
    h.expect(12)
    sizes = [h.number(limit) for _ in range(n)]
    if sum(sizes)>limit:
        raise ValueError("Total unpack size exceeds budget")
    tag = h.byte()
    folder_crc = [None]*n
    if tag==10:
        folder_crc = _values(h,n,4)
        tag = h.byte()
    if tag!=0:
        raise ValueError("Unsupported unpack property")
    tag = h.byte()
    counts = [1]*n
    explicit = []
    sub_crc = None
    if tag==8:
        tag = h.byte()
        if tag==13:
            counts = [h.number(MAX_MEMBERS) for _ in range(n)]
            if not all(counts) or sum(counts)>MAX_MEMBERS:
                raise ValueError("Invalid substream count")
            tag = h.byte()
        if tag==9:
            explicit = [h.number(limit) for _ in range(sum(counts)-n)]
            tag = h.byte()
        if len(explicit)!=sum(counts)-n:
            raise ValueError("Missing substream sizes")
        if tag==10:
            unknown = sum(c for c,crc in zip(counts,folder_crc) if c!=1 or crc is None)
            sub_crc = iter(_values(h,unknown,4))
            tag = h.byte()
        if tag!=0:
            raise ValueError("Unsupported substream property")
        tag = h.byte()
    if tag!=0:
        raise ValueError("Unsupported streams property")
    members = []
    explicit = iter(explicit)
    offset = 32+pos
    for i,(folder,count,size,p) in enumerate(zip(folders,counts,sizes,packed)):
        if folder["method"]=="copy" and p!=size:
            raise ValueError("Copy size mismatch")
        prefix = [next(explicit) for _ in range(count-1)]
        last = size-sum(prefix)
        if last<0:
            raise ValueError("Substream size exceeds folder")
        folder.update(packed_offset=offset,packed_size=p,packed_crc32=pack_crc[i],
                      unpack_size=size,crc32=folder_crc[i],substream_count=count)
        offset += p
        for j,s in enumerate(prefix+[last]):
            checksum = (folder_crc[i] if count==1 and folder_crc[i] is not None
                        else next(sub_crc) if sub_crc is not None else None)
            members.append({"folder":i,"substream":j,"size":s,"crc32":checksum})
    return folders,members


def _files(h,members):
    count = h.number(MAX_MEMBERS)
    props = {}
    while True:
        tag = h.byte()
        if tag==0:
            break
        if tag==25:
            # 7-Zip may insert multiple zero-filled alignment properties.
            if any(h.take(h.number(MAX_HEADER))):
                raise ValueError("Nonzero dummy property")
            continue
        if tag in props or tag not in (14,15,17,18,19,20,21):
            raise ValueError(f"Duplicate or unsupported file property: {tag:#04x}")
        props[tag] = h.take(h.number(MAX_HEADER))
    if 17 not in props:
        raise ValueError("Missing raw filenames")
    names = _Header(props[17])
    names.expect(0)
    raw_names = []
    for _ in range(count):
        name = bytearray()
        while True:
            unit = names.take(2)
            if unit==b"\0\0":
                break
            name.extend(unit)
            if len(name)>MAX_NAME:
                raise ValueError("Raw filename exceeds budget")
        if not name:
            raise ValueError("Empty raw filename")
        raw_names.append(bytes(name))
    names.done()
    empty = [False]*count
    if 14 in props:
        p = _Header(props[14])
        empty = _bits(p,count)
        p.done()
    empty_file = [False]*sum(empty)
    if 15 in props:
        if 14 not in props:
            raise ValueError("Empty file vector without empty streams")
        p = _Header(props[15])
        empty_file = _bits(p,sum(empty))
        p.done()
    if count-sum(empty)!=len(members):
        raise ValueError("File/substream count mismatch")
    fields = {}
    for tag,key,width in [(18,"ctime_filetime",8),(19,"atime_filetime",8),
                          (20,"mtime_filetime",8),(21,"attributes",4)]:
        if tag in props:
            p = _Header(props[tag])
            fields[key] = _values(p,count,width,external=True)
            p.done()
        else:
            fields[key] = [None]*count
    result = []
    streams, empties = iter(members), iter(empty_file)
    for ordinal,raw in enumerate(raw_names):
        try:
            raw.decode("utf-16le","strict")
            valid = True
        except UnicodeError:
            valid = False
        record = {"ordinal":ordinal,"raw_utf16le_hex":raw.hex(),"valid_utf16":valid}
        if empty[ordinal]:
            record.update(kind="empty_file" if next(empties) else "directory",
                          folder=None,substream=None,size=0,crc32=None)
        else:
            record.update(kind="stream",**next(streams))
        record.update({key:values[ordinal] for key,values in fields.items()})
        result.append(record)
    return result


def _read(cursor,offset,n):
    cursor.seek(offset)
    chunks = bytearray()
    while len(chunks)<n:
        b = cursor.read(min(CHUNK,n-len(chunks)))
        if not b:
            raise ValueError("Truncated 7z header stream")
        chunks.extend(b)
    return bytes(chunks)


def _extent(folders,end):
    for f in folders:
        if f["packed_offset"]+f["packed_size"]>end:
            raise ValueError("Packed stream overlaps header")


def read_header_identity(cursor,report,*,max_header_bytes=MAX_HEADER,
                         max_payload_bytes=MAX_PAYLOAD):
    """Read from a verified cursor/report pair from the existing preflight.

    Require a verified cursor and its complete bound preflight identity before
    reading. Use a detached internal report, not caller-owned mutable metadata.
    This is not a publisher authenticity check or an in-process sandbox.
    No archive-supplied names are opened or used for extraction.
    """
    _limit(max_header_bytes,MAX_HEADER,1)
    _limit(max_payload_bytes,MAX_PAYLOAD,1)
    if not isinstance(cursor, _Virtual):
        raise ValueError("Verified 7z cursor required")
    report = cursor._bound_report(report)
    next_header = report["next_header"]
    offset,n = next_header["offset"],next_header["size"]
    if not 0<n<=max_header_bytes:
        raise ValueError("Header size exceeds budget")
    outer = _read(cursor,offset,n)
    if hashlib.sha256(outer).hexdigest()!=next_header["sha256"]:
        raise ValueError("Header pin mismatch")
    h = _Header(outer)
    tag = h.byte()
    encoded = tag==23
    data_end = offset
    if encoded:
        folders,streams = _streams(h,max_header_bytes,encoded_header=True)
        h.done()
        if len(folders)!=1 or len(streams)!=1:
            raise ValueError("One encoded header stream required")
        f = folders[0]
        _extent(folders,offset)
        if f["packed_offset"]+f["packed_size"]!=offset or f["packed_size"]>max_header_bytes:
            raise ValueError("Unexpected encoded header extent")
        data_end = f["packed_offset"]
        packed = _read(cursor,f["packed_offset"],f["packed_size"])
        if f["packed_crc32"] is not None and zlib.crc32(packed)!=f["packed_crc32"]:
            raise ValueError("Encoded header packed CRC mismatch")
        if f["method"]=="copy":
            plain = packed
        else:
            filters = [{"id":lzma.FILTER_LZMA2,"dict_size":f["dictionary"]}]
            if f["method"]=="lzma1":
                filters = [{"id":lzma.FILTER_LZMA1,"dict_size":f["dictionary"],
                            **{k:f[k] for k in ("lc","lp","pb")}}]
            try:
                d = lzma.LZMADecompressor(format=lzma.FORMAT_RAW,filters=filters)
                plain = d.decompress(packed,max_length=f["unpack_size"]+1)
            except lzma.LZMAError as exc:
                raise ValueError("Invalid encoded header") from exc
            # 7z LZMA1 encoded headers may omit EOS. In that dialect the
            # pinned packed extent, exact declared length and mandatory
            # decoded CRC are checked; Python cannot attest full compressed
            # consumption without EOS. Never permit this for member streams.
            if d.unused_data or (not d.eof and
                    (f["method"]!="lzma1" or not d.needs_input)):
                raise ValueError("Incomplete or trailing encoded header")
        checksum = streams[0]["crc32"]
        if len(plain)!=f["unpack_size"] or checksum is None or zlib.crc32(plain)!=checksum:
            raise ValueError("Encoded header size or CRC mismatch")
        h = _Header(plain)
        tag = h.byte()
    else:
        plain = outer
    if tag!=1:
        raise ValueError("Unsupported header marker")
    tag = h.byte()
    folders,members = [],[]
    if tag==4:
        folders,members = _streams(h,max_payload_bytes)
        tag = h.byte()
    if tag!=5:
        raise ValueError("FilesInfo required")
    records = _files(h,members)
    h.expect(0)
    h.done()
    _extent(folders,data_end)
    if folders and (folders[0]["packed_offset"]!=32 or
                    folders[-1]["packed_offset"]+folders[-1]["packed_size"]!=data_end):
        raise ValueError("Unexpected main packed extent")
    if not folders and data_end!=32:
        raise ValueError("Unexpected data before header")
    cursor.seek(0)
    return {"manifest_sha256":report["manifest_sha256"],
            "archive_sha256":report["logical_sha256"],"encoded":encoded,
            "archive_id":report["archive_id"],"collection_id":report["collection_id"],
            "dataset_role":report["dataset_role"],
            "preflight_report_sha256":cursor.report_sha256,
            "snapshot_identity":report.get("snapshot_identity"),
            "header_sha256":hashlib.sha256(plain).hexdigest(),
            "encoded_header_method":f["method"] if encoded else None,
            "encoded_header_eof":(d.eof if f["method"]!="copy" else None) if encoded else None,
            "solid":any(f["substream_count"]>1 for f in folders),
            "folders":folders,"members":records,
            "member_payload_verified":False}
