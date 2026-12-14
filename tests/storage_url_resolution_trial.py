"""Review-only synthetic resolver; no HTTP parsing, I/O, or replay."""
import re
from dataclasses import dataclass
from storage_url_trial import key_bytes

MAX_ROWS = 192
MAX_RULES = 64
# Deliberately narrow: only synthetic .invalid hosts, literal ASCII targets.
PATTERN = re.compile(r"(http://)([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.invalid)(/[^#]*)", re.I)


def lookup_key(raw):
    key_bytes(raw)
    match = PATTERN.fullmatch(raw)
    if not match or match[1] != "http://":
        raise ValueError("Unsupported synthetic identity")
    host, target = match[2], match[3]
    path = target.partition("?")[0]
    if ("\\" in target or re.search(r"%(?![0-9a-fA-F]{2})", target)
            or any(p in (".", "..") for p in path.split("/"))):
        raise ValueError("Unsupported synthetic target")
    return host.lower(), target


@dataclass(frozen=True)
class Rule:
    source: str
    target: str
    tier: str
    evidence: str


@dataclass(frozen=True)
class Result:
    tier: str
    candidates: tuple
    ordinals: tuple
    ambiguous: bool
    payload_conflict: bool


class Resolver:
    def __init__(self, rows, rules=()):
        if not 1 <= len(rows) <= MAX_ROWS or len(rules) > MAX_RULES:
            raise ValueError("Bounded synthetic resolver required")
        self.index = {}
        self.digests = {}
        for m, payload in rows:
            i = m["ordinal"]
            if type(i) is not int or i != len(self.digests):
                raise ValueError("Invalid ordinal")
            from storage_comparison_trial import sha
            if sha(payload) != m["sha256"] or len(payload) != m["size"]:
                raise ValueError("Fixture fixity mismatch")
            self.digests[i] = m["sha256"]
            self.index.setdefault(lookup_key(m["url_identity"]), []).append(i)
        self.rules = {"alias": {}, "case": {}}
        for rule in rules:
            if rule.tier not in self.rules or not rule.evidence.startswith("synthetic:"):
                raise ValueError("Only explicit synthetic evidence allowed")
            s, t = lookup_key(rule.source), lookup_key(rule.target)
            if s == t or t not in self.index:
                raise ValueError("Self or unresolved target")
            if rule.tier == "case":
                sp, sep, sq = s[1].partition("?")
                tp, tsep, tq = t[1].partition("?")
                # Do not fold escape spelling, query bytes or authority.
                if (s[0] != t[0] or (sep, sq) != (tsep, tq)
                        or "%" in sp or "%" in tp
                        or sp.lower() != tp.lower() or sp == tp):
                    raise ValueError("Unsafe case proposal")
            self.rules[rule.tier].setdefault(s, set()).add(t)

    def resolve(self, raw):
        key = lookup_key(raw)
        tier = "exact"
        targets = {key} if key in self.index else set()
        if not targets:
            for tier in ("alias", "case"):
                targets = self.rules[tier].get(key, set())
                if targets:
                    break
        if not targets:
            return Result("missing", (), (), False, False)
        candidates = tuple(sorted(targets))
        ids = tuple(sorted(i for k in candidates for i in self.index[k]))
        conflict = len({self.digests[i] for i in ids}) > 1
        # No winner, even when all bytes are equal. Preserve every occurrence.
        return Result(tier, candidates, ids, len(candidates) > 1 or conflict, conflict)
