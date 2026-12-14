"""Synthetic format evidence only: no rendering, execution or decompression."""
from dataclasses import dataclass
import re
import struct
import zlib
from storage_manifest_trial import ManifestTrial, bounded
from storage_comparison_trial import sha
from storage_static_dependency_trial import scan

VERSION="synthetic-payload-assessment-v2"
MAX_BYTES=64*1024
MAX_BLOCKS=4096
MAX_PIXELS=16*1024*1024
KINDS={"image","gif","png","midi","html","css","unknown"}


@dataclass(frozen=True)
class Assessment:
    version: str
    parent_sha256: str
    ordinal: int
    payload_sha256: str
    expected_kind: str
    observed_kind: str
    structure: str
    http_status: int | None
    response_state: str
    soft_404_suspected: bool
    quarantine_evidence: str | None
    reasons: tuple


class Framing:
    def __init__(self,data):
        self.data=data
        self.pos=0
        self.steps=0
    def take(self,n):
        self.steps+=1
        if self.steps>MAX_BLOCKS or n<0 or self.pos+n>len(self.data):
            raise ValueError("framing-bound-or-truncation")
        out=self.data[self.pos:self.pos+n]
        self.pos+=n
        return out
    def byte(self):
        return self.take(1)[0]
    def blocks(self):
        count=0
        while (n:=self.byte()):
            self.take(n)
            count+=n
        return count
    def end(self):
        if self.pos!=len(self.data):
            raise ValueError("trailing-bytes")


def dimensions(w,h):
    if not w or not h or w*h>MAX_PIXELS:
        raise ValueError("dimension-bound")


def gif(data):
    f=Framing(data)
    f.take(6)
    w,h,flags,bg,ratio=struct.unpack("<HHBBB",f.take(7))
    dimensions(w,h)
    if flags&128:
        f.take(3*(2**((flags&7)+1)))
    images=0
    while True:
        marker=f.byte()
        if marker==0x3b:
            if not images:
                raise ValueError("no-image-block")
            f.end()
            return
        if marker==0x21:
            label=f.byte()
            if label==0xf9:
                if f.byte()!=4:
                    raise ValueError("invalid-graphic-control")
                f.take(4)
                if f.byte()!=0:
                    raise ValueError("invalid-extension-end")
            else:
                f.blocks()
            continue
        if marker!=0x2c:
            raise ValueError("unsupported-gif-block")
        x,y,iw,ih,packed=struct.unpack("<HHHHB",f.take(9))
        dimensions(iw,ih)
        if x+iw>w or y+ih>h:
            raise ValueError("image-outside-screen")
        if packed&128:
            f.take(3*(2**((packed&7)+1)))
        elif not flags&128:
            raise ValueError("missing-colour-table")
        if not 2<=f.byte()<=8 or not f.blocks():
            raise ValueError("invalid-image-data-framing")
        images+=1


def png(data):
    f=Framing(data)
    f.take(8)
    seen_header=False
    idat=False
    idat_ended=False
    idat_bytes=0
    palette=False
    colour=None
    while True:
        n=int.from_bytes(f.take(4),"big")
        typ=f.take(4)
        body=f.take(n)
        checksum=int.from_bytes(f.take(4),"big")
        if not re.fullmatch(b"[A-Za-z]{4}",typ) or zlib.crc32(typ+body)!=checksum:
            raise ValueError("invalid-png-chunk-or-crc")
        if not seen_header and typ!=b"IHDR":
            raise ValueError("missing-first-ihdr")
        if idat and typ!=b"IDAT":
            idat_ended=True
        if typ==b"IHDR":
            if seen_header or n!=13:
                raise ValueError("invalid-ihdr")
            w,h,depth,colour,compression,filtering,interlace=struct.unpack(">IIBBBBB",body)
            dimensions(w,h)
            depths={0:(1,2,4,8,16),2:(8,16),3:(1,2,4,8),4:(8,16),6:(8,16)}
            if (depth not in depths.get(colour,()) or compression!=0
                    or filtering!=0 or interlace not in (0,1)):
                raise ValueError("unsupported-ihdr")
            seen_header=True
        elif typ==b"PLTE":
            if palette or idat or not 0<n<=768 or n%3 or colour in (0,4):
                raise ValueError("invalid-palette")
            palette=True
        elif typ==b"IDAT":
            if idat_ended or (colour==3 and not palette):
                raise ValueError("invalid-idat-order")
            idat=True
            idat_bytes+=n
        elif typ==b"IEND":
            if n or not idat_bytes:
                raise ValueError("invalid-iend")
            f.end()
            return
        elif 65<=typ[0]<=90:
            raise ValueError("unsupported-critical-chunk")


def midi(data):
    f=Framing(data)
    if f.take(4)!=b"MThd" or int.from_bytes(f.take(4),"big")!=6:
        raise ValueError("invalid-midi-header")
    fmt,n,division=struct.unpack(">HHH",f.take(6))
    if fmt not in (0,1,2) or not 1<=n<=256 or (fmt==0 and n!=1) or not division:
        raise ValueError("unsupported-midi-header")
    for _ in range(n):
        if f.take(4)!=b"MTrk":
            raise ValueError("missing-midi-track")
        body=f.take(int.from_bytes(f.take(4),"big"))
        if not body.endswith(b"\xff\x2f\x00"):
            raise ValueError("missing-end-of-track-marker")
    f.end()


def detect(data):
    if data.startswith((b"GIF87a",b"GIF89a")):
        return "gif",gif
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png",png
    if data.startswith(b"MThd"):
        return "midi",midi
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg",None
    if data.startswith(b"RIFF"):
        return "riff",None
    prefix=data[:8192].lstrip(b" \t\r\n\f")
    if re.match(rb"(?i)(?:<!doctype\s+html\b|<html\b|<head\b|<title\b|<body\b)",prefix):
        return "html",None
    return "unknown",None


def assess(trial,parent_pin,ordinal,expected_kind,*,quarantine_evidence=None):
    if type(trial) is not ManifestTrial or type(ordinal) is not int or ordinal not in trial.index.rows:
        raise ValueError("Pinned synthetic occurrence required")
    trial.verify(trial.manifest(),parent_pin)
    if type(expected_kind) is not str or expected_kind not in KINDS:
        raise ValueError("Explicit expected format required")
    if quarantine_evidence is not None:
        bounded(quarantine_evidence,"synthetic:quarantine:")
    row=trial.index.rows[ordinal]
    if sha(row.payload)!=row.digest:
        raise ValueError("Payload fixity mismatch")
    status=trial.resource.responses[ordinal].status
    response=("unknown-status" if status is None else "captured-http-error" if status>=400
              else "captured-success" if status==200 else "other-http-response")
    reasons=[]
    observed,check=detect(row.payload)
    soft=False
    if observed=="html" and status==200:
        title=re.search(rb"(?is)<title(?:\s[^>]*)?>\s*([^<]{1,160})</title\s*>",row.payload[:8192])
        soft=bool(title and re.search(rb"(?i)\b(?:404|page not found|file not found|not found)\b",title[1]))
        if soft:
            reasons.append("title-error-heuristic")
    # CSS has no reliable magic: label only an explicitly expected ASCII subset.
    if (expected_kind=="css" and observed=="unknown" and row.payload
            and len(row.payload)<=MAX_BYTES and all(b in (9,10,12,13) or 32<=b<127 for b in row.payload)
            and not row.payload.lstrip().startswith(b"<")
            and (b"{" in row.payload or row.payload.lstrip().startswith(b"@import"))):
        observed="css"
    expected_match=(expected_kind=="unknown" or expected_kind==observed
                    or expected_kind=="image" and observed in ("gif","png","jpeg"))
    if not expected_match:
        reasons.append("format-mismatch")
    if len(row.payload)>MAX_BYTES:
        structure="unassessed-size-cap"
    elif not row.payload:
        structure="empty-payload"
    elif expected_kind==observed and observed in ("html","css"):
        try:
            report=scan(trial,parent_pin,ordinal,observed)
        except ValueError:
            structure="unassessed-static-text"
        else:
            structure="static-text-subset" if report.complete else "incomplete-static-text"
    elif check is None:
        structure="unverified-format"
    else:
        try:
            check(row.payload)
        except (ValueError,struct.error) as exc:
            structure="invalid-framing"
            reasons.append(str(exc))
        else:
            structure="framing-pass"
    if quarantine_evidence is not None:
        reasons.append("quarantined")
    # A framing pass is not a successful decode, safe replay or historical proof.
    return Assessment(VERSION,parent_pin,ordinal,row.digest,expected_kind,observed,
                      structure,status,response,soft,quarantine_evidence,tuple(reasons))
