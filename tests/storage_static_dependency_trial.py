"""Bounded synthetic static dependency discovery. Never render, execute or fetch."""
from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
import re
from storage_manifest_trial import ManifestTrial
from storage_url_resolution_trial import lookup_key

VERSION = "synthetic-static-v2"
MAX_BYTES = 64 * 1024
MAX_REFS = 256
MAX_TOKENS = 8192
MAX_REF = 2048
WS = " \t\r\n\f"
ATTR = re.compile(r"""[ \t\r\n\f]+([^ \t\r\n\f="'<>/]+)(?:[ \t\r\n\f]*=[ \t\r\n\f]*(?:"([^"]*)"|'([^']*)'|([^ \t\r\n\f>]+)))?""")
TAG = re.compile(r"<[A-Za-z][^ \t\r\n\f/>]*")
ABS = re.compile(r"(http://[^/?#]+)(/[^#]*)")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
CSS_STRING = re.compile(r'''"(?:\\[\s\S]|[^"\\])*"|'(?:\\[\s\S]|[^'\\])*' ''', re.X)  # lexical subset
CSS_URL = re.compile(r"url[ \t\r\n\f]*\(", re.I)
CSS_IMPORT = re.compile(r"@import(?=[ \t\r\n\f'\"])", re.I)
CSS_BARE = re.compile(r"[^ \t\r\n\f()'\"\\]+")
NAME = re.compile(r"[A-Za-z0-9_-]+")


@dataclass(frozen=True)
class RawRef:
    start: int
    end: int
    raw_hex: str
    context: str
    role: str
    value: str | None


@dataclass(frozen=True)
class Edge:
    reference: RawRef
    base: str | None
    literal_url: str | None
    fragment: str | None
    state: str


@dataclass(frozen=True)
class Report:
    parser: str
    parent_sha256: str
    ordinal: int
    payload_sha256: str
    raw_name_hex: str
    document_url: str
    kind: str
    edges: tuple
    issues: tuple
    complete: bool


def resolve(base, value):
    """Conservative ASCII RFC-style subset; retain case, escapes, empty query.

    Reject unsupported identities rather than trying to emulate a browser.
    Fragment is returned separately and is never sent to the storage index.
    """
    if value is None or base is None:
        return None, None, "unresolved"
    value = value.strip(WS)
    if len(value) > MAX_REF or any(not 32 < ord(c) < 127 for c in value):
        return None, None, "unsupported-reference-bytes"
    ref, mark, frag = value.partition("#")
    fragment = frag if mark else None
    if "\\" in ref or re.search(r"%(?![0-9a-fA-F]{2})", ref):
        return None, fragment, "invalid-reference"
    if SCHEME.match(ref) and not ref.startswith("http://"):
        return None, fragment, ("external-dependency" if ref.startswith("https://")
                                else "unsupported-scheme")
    if ref.startswith("//"):
        ref = "http:" + ref
    if ref.startswith("http://"):
        candidate = ref
        # A host-only reference is deliberately unresolved; do not invent bytes.
    else:
        match = ABS.fullmatch(base)
        if not match:
            return None, fragment, "unresolved-base"
        origin, target = match.groups()
        path = target.partition("?")[0]
        if not ref:
            candidate = base
        elif ref.startswith("?"):
            candidate = origin + path + ref
        else:
            rel, sep, query = ref.partition("?")
            joined = rel if rel.startswith("/") else path.rsplit("/",1)[0]+"/"+rel
            # Preserve empty path segments, never decode percent sequences.
            pieces = joined.split("/")
            out = []
            for pos, part in enumerate(pieces):
                if part == ".":
                    if pos == len(pieces)-1:
                        out.append("")
                elif part == "..":
                    if len(out)>1:
                        out.pop()
                    if pos == len(pieces)-1:
                        out.append("")
                else:
                    out.append(part)
            candidate = origin + "/".join(out) + sep + query
    try:
        lookup_key(candidate)
    except ValueError:
        if candidate.startswith("http://"):
            authority = candidate[7:].split("/",1)[0].split("?",1)[0]
            if authority and not authority.lower().endswith(".invalid"):
                return candidate, fragment, "external-dependency"
        return candidate, fragment, "unsupported-url"
    return candidate, fragment, ("fragment-only" if not ref and mark else "resolved")


class Collector:
    def __init__(self, payload):
        # Latin-1 is a reversible byte carrier, not an encoding inference.
        self.raw = payload.decode("latin-1")
        self.refs = []
        self.issues = []
        self.tokens = 0

    def step(self):
        self.tokens += 1
        if self.tokens > MAX_TOKENS:
            raise ValueError("Static token cap")

    def issue(self, where, reason):
        if len(self.issues) >= MAX_REFS:
            raise ValueError("Static issue cap")
        self.issues.append((where, reason))

    def emit(self, start, end, context, role, value):
        if len(self.refs) >= MAX_REFS or not 0 <= start <= end <= len(self.raw):
            raise ValueError("Static reference cap or span")
        if end-start > MAX_REF:
            raise ValueError("Static reference byte cap")
        self.refs.append(RawRef(start,end,self.raw[start:end].encode("latin-1").hex(),
                                context,role,value))

    def css(self, data, offset, context):
        i = 0
        pending_import = False
        while i < len(data):
            self.step()
            if data[i] in WS:
                i += 1
                continue
            if data.startswith("/*",i):
                end = data.find("*/",i+2)
                if end < 0:
                    self.issue(offset+i,"unterminated-css-comment")
                    return
                i = end+2
                continue
            imp = CSS_IMPORT.match(data,i)
            if imp:
                if pending_import:
                    self.issue(offset+i,"incomplete-css-import")
                pending_import = True
                i = imp.end()
                continue
            u = CSS_URL.match(data,i)
            if u:
                k = u.end()
                while k<len(data) and data[k] in WS:
                    k += 1
                q = CSS_STRING.match(data,k)
                if q:
                    start,end = k+1,q.end()-1
                    k = q.end()
                else:
                    bare = CSS_BARE.match(data,k)
                    start,end = k,bare.end() if bare else k
                    k = end
                while k<len(data) and data[k] in WS:
                    k += 1
                if k>=len(data) or data[k]!=")":
                    self.issue(offset+i,"unsupported-css-url-syntax")
                    return
                literal = data[start:end]
                value = literal if "\\" not in literal else None
                if value is None:
                    self.issue(offset+start,"unsupported-css-escape")
                self.emit(offset+start,offset+end,context,
                          "stylesheet" if pending_import else "css-url",value)
                pending_import = False
                i = k+1
                continue
            q = CSS_STRING.match(data,i)
            if q:
                if pending_import:
                    literal = data[i+1:q.end()-1]
                    value = literal if "\\" not in literal else None
                    if value is None:
                        self.issue(offset+i,"unsupported-css-escape")
                    self.emit(offset+i+1,offset+q.end()-1,context,"stylesheet",value)
                    pending_import = False
                i = q.end()
                continue
            if pending_import:
                self.issue(offset+i,"unsupported-css-import")
                pending_import = False
            if data[i] in "'\"\\":
                self.issue(offset+i,"unsupported-css-token")
                return
            word = NAME.match(data,i)
            i = word.end() if word else i+1
        if pending_import:
            self.issue(offset+len(data),"incomplete-css-import")


# Explicit subset: a reference is not necessarily an embedded resource.
ROLES = {
    ("a","href"):"navigation", ("area","href"):"navigation",
    ("base","href"):"base", ("img","src"):"image",
    ("img","lowsrc"):"image", ("img","dynsrc"):"media",
    ("body","background"):"background", ("table","background"):"background",
    ("td","background"):"background", ("th","background"):"background",
    ("tr","background"):"background", ("frame","src"):"frame",
    ("iframe","src"):"frame", ("link","href"):"link",
    ("bgsound","src"):"media", ("embed","src"):"media",
    ("object","data"):"object", ("object","codebase"):"unsupported",
    ("object","classid"):"unsupported", ("object","archive"):"unsupported",
    ("applet","code"):"unsupported", ("applet","archive"):"unsupported",
    ("applet","codebase"):"unsupported", ("script","src"):"script",
    ("input","src"):"image", ("form","action"):"unsupported",
    ("source","src"):"media", ("audio","src"):"media", ("video","src"):"media",
    ("video","poster"):"image", ("param","value"):"object-param",
}


class HTML(HTMLParser):
    def __init__(self,c):
        super().__init__(convert_charrefs=False)
        self.c = c
        self.lines = [0]+[m.end() for m in re.finditer("\n",c.raw)]
        self.style = False
        self.iframe = False

    def position(self):
        line,col = self.getpos()
        return self.lines[line-1]+col

    def handle_starttag(self,tag,attrs):
        self.c.step()
        start = self.position()
        token = self.get_starttag_text()
        if self.iframe:
            self.c.issue(start,"unparsed-iframe-fallback")
            return
        if tag == "iframe":
            self.iframe = True
        if tag in ("script","applet","object"):
            self.c.issue(start,"active-or-unsupported-content")
        if tag == "style":
            self.style = True
        m = TAG.match(token)
        if not m:
            self.c.issue(start,"unsupported-tag")
            return
        i = m.end()
        seen = set()
        while i<len(token):
            if token[i:].strip(WS) in (">","/>"):
                break
            a = ATTR.match(token,i)
            if not a:
                self.c.issue(start+i,"unsupported-attribute-syntax")
                break
            self.c.step()
            name = a[1].lower()
            duplicate = name in seen
            seen.add(name)
            if duplicate:
                self.c.issue(start+a.start(1),"duplicate-attribute")
            g = next((g for g in (2,3,4) if a[g] is not None),None)
            if name.startswith("on") or name in ("srcset","srcdoc","ping"):
                self.c.issue(start+a.start(1),"unsupported-dynamic-or-composite-reference")
            if g is not None:
                lo,hi = a.span(g)
                raw = a[g]
                if name=="style":
                    if "&" in raw:
                        self.c.issue(start+lo,"entity-in-inline-css")
                    else:
                        self.c.css(raw,start+lo,tag+"@style")
                role = ROLES.get((tag,name))
                if role:
                    if duplicate:
                        role = "unsupported"
                    if role in ("unsupported","object-param","script"):
                        self.c.issue(start+lo,"unsupported-reference-role")
                    self.c.emit(start+lo,start+hi,tag+"@"+name,role,unescape(raw))
            i = a.end()

    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        self.handle_endtag(tag)

    def handle_endtag(self,tag):
        self.c.step()
        if self.iframe:
            if tag=="iframe":
                self.iframe = False
            else:
                self.c.issue(self.position(),"unparsed-iframe-fallback")
            return
        if tag=="style":
            self.style = False

    def handle_data(self,data):
        self.c.step()
        if self.iframe:
            if data.strip(WS):
                self.c.issue(self.position(),"unparsed-iframe-fallback")
            return
        if self.style:
            self.c.css(data,self.position(),"style")

    def handle_comment(self,data):
        self.c.step()
        if "[if" in data.lower():
            self.c.issue(self.position(),"conditional-comment")

    def unknown_decl(self,data):
        self.c.issue(self.position(),"unsupported-declaration")


def scan(trial, parent_pin, ordinal, kind):
    if type(trial) is not ManifestTrial or type(ordinal) is not int:
        raise ValueError("Synthetic pinned parent required")
    trial.verify(trial.manifest(),parent_pin)
    row = trial.index.rows[ordinal]
    if len(row.payload)>MAX_BYTES or kind not in ("html","css"):
        raise ValueError("Unsupported static input or byte cap")
    c = Collector(row.payload)
    if kind=="html":
        parser = HTML(c)
        parser.feed(c.raw)
        parser.close()
        if parser.style:
            c.issue(len(c.raw),"unclosed-style")
        if parser.iframe:
            c.issue(len(c.raw),"unclosed-iframe")
    else:
        c.css(c.raw,0,"stylesheet")
    bases = [r for r in c.refs if r.role=="base"]
    base = row.url
    if bases:
        b,fragment,state = resolve(base,bases[0].value)
        base = b if state=="resolved" and fragment is None else None
        if base is None or len(bases)>1:
            c.issue(bases[0].start,"unsupported-or-multiple-base")
            base = None
    edges = []
    for r in sorted(c.refs,key=lambda r:(r.start,r.end,r.context)):
        effective = row.url if r.role=="base" else base
        url,fragment,state = resolve(effective,r.value)
        if r.role in ("unsupported","object-param","script"):
            state = "unsupported-role"
        edges.append(Edge(r,effective,url,fragment,state))
    complete = not c.issues and all(e.state in ("resolved","fragment-only","external-dependency")
                                    for e in edges)
    return Report(VERSION,parent_pin,ordinal,row.digest,row.raw_name_hex,
                  row.url,kind,tuple(edges),tuple(c.issues),complete)
