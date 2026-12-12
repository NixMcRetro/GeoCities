"""Explicit, pinned publisher-to-torrent reconciliation. No path guessing."""
import hashlib
import re

from .publisher_metadata import read_publisher_xml, read_torrent_v1
from .source_inventory import MAX_ENTRIES, raw_key, components


def reconcile(xml, torrent, *, xml_sha256, torrent_sha256, mappings):
    """Compare exact names and explicitly supplied one-to-one aliases.

    mappings contains (publisher raw UTF-8 path, torrent raw relative path)
    byte pairs. All input identities are pinned; pins are not authentication.
    Conflicting and unmatched claims are retained, never repaired or discarded.
    """
    for data, pin in ((xml, xml_sha256), (torrent, torrent_sha256)):
        if (type(data) is not bytes or not isinstance(pin, str) or
                not re.fullmatch(r"[0-9a-f]{64}", pin) or
                hashlib.sha256(data).hexdigest() != pin):
            raise ValueError("Metadata pin mismatch")
    pub, tor = read_publisher_xml(xml), read_torrent_v1(torrent)
    left = {row["publisher_path_b64"]: row for row in pub["entries"]}
    right = {row["path_b64"]: row for row in tor["entries"]}
    paired, used = {}, set()
    for pair in mappings:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError("Expected explicit path pair")
        a, b = pair
        for path in (a, b):
            components(path)
            if len(path) > 4096:
                raise ValueError("Path budget exceeded")
        x, y = raw_key(a), raw_key(b)
        if (len(paired) >= MAX_ENTRIES or x in paired or y in used or
                x not in left or y not in right):
            raise ValueError("Unknown or duplicate mapping")
        paired[x] = y
        used.add(y)
    rows = []
    for x, y in sorted(paired.items()):
        p, t = left[x], right[y]
        status = ("size_conflict" if "size" in p and p["size"] != t["size"]
                  else "missing_publisher_size" if "size" not in p
                  else "size_agreement")
        rows.append({"publisher": p, "torrent": t, "status": status,
                     "mapping": "explicit", "has_file_digest":
                     any(k in p for k in ("md5", "sha1", "sha256"))})
    return {"version": 1, "publisher_metadata_sha256": xml_sha256,
            "torrent_metadata_sha256": torrent_sha256, "torrent_info_sha1": tor["info_sha1"],
            "paired": rows, "unmapped_publisher": [left[k] for k in sorted(left.keys()-paired.keys())],
            "unmapped_torrent": [right[k] for k in sorted(right.keys()-used)],
            "provenance_verified": False, "payload_fixity_verified": False,
            "completeness_verified": False}
