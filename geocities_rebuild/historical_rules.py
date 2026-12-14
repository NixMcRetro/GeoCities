"""Read-only inspection of historical shell evidence. Never evaluate its text."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

REGISTRY = Path(__file__).resolve().parents[1] / "research" / "historical-rules"
PREFIX = "scripts/geocities.archiveteam.torrent/"
SOURCES = {
    "2022-archived": ("7dbc1807692c909450c8b93bc9ee2827c819cd37", (
        ("006a-more-merging.sh", "8b49f225977b90b4cb71177f12c6b263a3594be1", 316),
        ("006b-merge-regions.sh", "6f61b8333f6afcf9f1a06c3872b7257dbb091cc8", 130),
        ("007-fix-filename-encodings.sh", "35d1539917187601d4ac92df43c85468add023f2", 215),
        ("009-case-insensitivity-dirs.sh", "fbc71c6c5534ece8907b1b32340c086e02f7720f", 335),
        ("010-symlink-cancer.sh", "0733b0af601da58bb36661b3b7ef290bcf1f47c5", 171),
    )),
    "WIP-Ubuntu-22.04": ("bc139883ffa584b838452b0cb40de6705e79f8fe", (
        ("006a-more-merging.sh", "9f00e16baa2a2874346366784da86e94f239d42a", 316),
        ("006b-merge-regions.sh", "765e4fb9c48edd94773fbd3e378daf451892bba5", 129),
        ("007-fix-filename-encodings.sh", "03189e2e8d42cf3fc39dc0a75a87a47290fab329", 213),
        ("009-case-insensitivity-dirs.sh", "255f68316ba93a771320295308fa11a0e8ce8de9", 7),
        ("010-symlink-cancer.sh", "3325e61826c8c97cdb9199ddad768ae3347f76a4", 161),
    )),
}
PATTERNS = (
    ("removal", r"\b(?:rm|rmdir)\b|(?:^|\s)-delete\b"),
    ("move", r"\bmv\b"),
    ("merge", r"merge_directories\.pl"),
    ("encoding", r"\bconvmv\b"),
    ("directory_create", r"\bmkdir\b"),
    ("database_or_helper", r"\bpsql\b|ingest-doubles\.pl|remove-double-dirs\.pl"),
    ("traversal", r"\bfind\b"),
)


def classify(text):
    """Lexical tags only: not a parser, safety decision, or execution plan."""
    return [tag for tag, pattern in PATTERNS
            if re.search(pattern, text.strip(), flags=re.ASCII)] or ["other_or_control"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON key")
        result[key] = value
    return result


def validate(data, branch):
    """Check a pinned evidence dataset; all records must remain review-only."""
    commit, expected = SOURCES[branch]
    require(isinstance(data, dict) and set(data) == {
        "schema_version", "mode", "source_branch", "source_commit", "files"
    }, "Unexpected registry structure")
    require(type(data["schema_version"]) is int and data["schema_version"] == 1
            and data["mode"] == "inert_evidence" and data["source_branch"] == branch
            and data["source_commit"] == commit, "Invalid source or mode")
    files = data["files"]
    require(isinstance(files, list) and len(files) == len(expected), "Invalid file list")
    for f, (name, sha, count) in zip(files, expected):
        require(isinstance(f, dict) and set(f) == {
            "path", "blob_sha", "physical_line_count", "entries"
        }, "Unexpected file structure")
        require(f["path"] == PREFIX + name and f["blob_sha"] == sha, "Invalid file provenance")
        limit = f["physical_line_count"]
        require(type(limit) is int and limit > 0, "Invalid line count")
        entries = f["entries"]
        require(isinstance(entries, list) and len(entries) == count, "Invalid entry count")
        previous = 0
        for e in entries:
            require(isinstance(e, dict) and set(e) == {
                "line", "text", "tags", "status", "context_lines"
            }, "Unexpected evidence fields")
            line, text = e["line"], e["text"]
            require(type(line) is int and previous < line <= limit, "Invalid evidence line")
            previous = line
            require(isinstance(text, str) and text.strip()
                    and not text.lstrip().startswith("#") and "\n" not in text,
                    "Invalid evidence text")
            require(e["status"] == "review_required", "Evidence cannot be approved here")
            require(e["tags"] == classify(text), "Incorrect lexical tags")
            context = e["context_lines"]
            require(isinstance(context, list) and len(context) <= 3
                    and all(type(i) is int and 0 < i < line for i in context)
                    and context == sorted(set(context)), "Invalid context lines")
    return data


def load(branch):
    if branch not in SOURCES:
        raise ValueError("Unknown pinned source")
    path = REGISTRY / (branch + ".json")
    with path.open(encoding="utf-8") as stream:
        return validate(json.load(stream, object_pairs_hook=unique_object), branch)


def compare():
    old, new = (load(branch) for branch in SOURCES)
    result = []
    for a, b in zip(old["files"], new["files"]):
        left = Counter(e["text"] for e in a["entries"])
        right = Counter(e["text"] for e in b["entries"])
        shared = sum((left & right).values())
        result.append({"path": a["path"], "archived": len(a["entries"]),
                       "wip": len(b["entries"]), "shared_exact_lines": shared,
                       "archived_only": sum((left - right).values()),
                       "wip_only": sum((right - left).values())})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps({"mode": "inert_evidence", "comparison": compare()}, indent=2))


if __name__ == "__main__":
    main()
