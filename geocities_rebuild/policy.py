"""Typed review-only historical policy candidates; no mutation or shell execution."""
from dataclasses import dataclass
from enum import Enum
from urllib.parse import unquote_to_bytes
from . import historical_rules


class Operation(str, Enum):
    ENCODING = "propose_encoding"
    ALIAS = "propose_alias"
    CLASSIFY = "classify_capture"
    VARIANT = "record_variant"
    SUBTREE = "classify_subtree"


@dataclass(frozen=True)
class Evidence:
    branch: str
    script: str
    line: int
    comments: tuple[int, ...]


@dataclass(frozen=True)
class Candidate:
    id: str
    operation: Operation
    scope: str
    intent: str
    uncertainty: str
    disagreement: str
    evidence: tuple[Evidence, ...]
    fixture: str
    status: str = "review_required"


OLD = "2022-archived"
NEW = "WIP-Ubuntu-22.04"
CATALOGUE = (
    Candidate("P007-01", Operation.ENCODING, "Eureka/Mine/2901",
              "Propose KOI8-R decoding as a separate alias, retaining original bytes.",
              "Comments 3-16 describe manual HTML/link inspection; no actual filename evidence checked.",
              "Both branches retain this command; agreement does not prove the encoding.",
              (Evidence(OLD, "007-fix-filename-encodings.sh", 234, (3, 10, 11, 15, 16)),
               Evidence(NEW, "007-fix-filename-encodings.sh", 226, (3, 10, 11, 15, 16))),
              "encoding"),
    Candidate("P009-01", Operation.CLASSIFY, "Encoded query/index captures",
              "Classify possible sorted directory listings without discarding them.",
              "Old comments 11-15 call these duplicates; payload and URL semantics unverified.",
              "WIP omits the old removal list and questions conflict scan scope at lines 11-16.",
              (Evidence(OLD, "009-case-insensitivity-dirs.sh", 16, (11, 12, 14, 15)),
               Evidence(NEW, "009-case-insensitivity-dirs.sh", 18, (11, 12, 13, 14, 15, 16))),
              "query_index"),
    Candidate("P006A-01", Operation.ALIAS, "Santiago catchup bare host",
              "Propose collection-scoped bare-to-www host alias, with all occurrences retained.",
              "Comments say only non-existing data copied; exact precedence unverified.",
              "Both branches propose the merge; conflict directory layout changed.",
              (Evidence(OLD, "006a-more-merging.sh", 142, (3, 4, 141)),
               Evidence(NEW, "006a-more-merging.sh", 144, (3, 4, 143))),
              "hosts"),
    Candidate("P006B-01", Operation.VARIANT, "Australian regional host",
              "Retain regional host identity and conflicting captures; possible alias only after review.",
              "Historical collapse does not prove equivalent regional content.",
              "Conflict destination differs: geocities_conflicts_15 vs conflicts/main3.",
              (Evidence(OLD, "006b-merge-regions.sh", 99, (3, 4)),
               Evidence(OLD, "006b-merge-regions.sh", 130, (3, 4)),
               Evidence(NEW, "006b-merge-regions.sh", 100, (3, 4)),
               Evidence(NEW, "006b-merge-regions.sh", 131, (3, 4))),
              "hosts"),
    Candidate("P010-01", Operation.SUBTREE, "Repeated directory components",
              "Classify candidate recursive copies; compare complete subtree evidence separately.",
              "Comments 1-9 hypothesise server symlinks and condition removal on equal data.",
              "Both branches retain example; repeated path alone cannot establish equivalence.",
              (Evidence(OLD, "010-symlink-cancer.sh", 12, (1, 2, 5, 7, 8, 9)),
               Evidence(NEW, "010-symlink-cancer.sh", 12, (1, 2, 5, 7, 8, 9))),
              "subtree"),
)


def validate_catalogue():
    sources = {branch: historical_rules.load(branch) for branch in (OLD, NEW)}
    ids = set()
    for rule in CATALOGUE:
        if rule.id in ids or rule.status != "review_required" or not isinstance(rule.operation, Operation):
            raise ValueError("Invalid candidate")
        ids.add(rule.id)
        if not all((rule.scope, rule.intent, rule.uncertainty, rule.disagreement, rule.fixture, rule.evidence)):
            raise ValueError("Incomplete candidate")
        for ref in rule.evidence:
            source = sources[ref.branch]
            f = next(f for f in source["files"] if f["path"] == historical_rules.PREFIX + ref.script)
            if not any(e["line"] == ref.line for e in f["entries"]):
                raise ValueError("Missing evidence record")
            if any(not 0 < n < ref.line for n in ref.comments):
                raise ValueError("Invalid comment locator")
    return len(ids)


def request_key(host: str, target: bytes):
    """Synthetic exact key only: split query first, decode once, reject unsafe paths.

    No alias application, live forwarding, index inference, or filesystem access.
    None means no query; b'' means an explicitly empty query.
    """
    path, sep, query = target.partition(b"?")
    if not path.startswith(b"/") or b"#" in target:
        raise ValueError("Invalid request target")
    # Encoded separators are not interchangeable with raw separators.
    import re
    if re.search(br"%(?![0-9a-fA-F]{2})|%2f|%5c", path, re.I):
        raise ValueError("Unsafe or invalid encoding")
    decoded = unquote_to_bytes(path)
    if b"\x00" in decoded or b"\\" in decoded or any(p in (b".", b"..") for p in decoded.split(b"/")):
        raise ValueError("Unsafe path")
    return host.lower(), decoded, query if sep else None


def exact_candidates(rows, host, target):
    key = request_key(host, target)
    return tuple(r for r in rows if (r.host.lower(), r.path, r.query) == key)
