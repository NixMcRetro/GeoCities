"""Multi-publisher reconciliation against one explicitly pinned torrent."""
from .source_reconciliation import reconcile
from .publisher_metadata import read_torrent_v1, MAX_BYTES
from .source_inventory import MAX_ENTRIES

MAX_PUBLISHERS = 32


def reconcile_publishers(torrent, *, torrent_sha256, publishers):
    """Keep every mapped claim and every conflict; never choose a winner.

    publishers is a bounded list of (XML bytes, SHA-256 pin, explicit mappings).
    No automatic manifest promotion. Unmapped rows are retained by source.
    """
    if not isinstance(publishers, (tuple, list)) or not 1 <= len(publishers) <= MAX_PUBLISHERS:
        raise ValueError("Invalid publisher count")
    if any(not isinstance(p, (tuple, list)) or len(p) != 3 or type(p[0]) is not bytes
           for p in publishers):
        raise ValueError("Invalid publisher input")
    if sum(len(p[0]) for p in publishers) > MAX_BYTES:
        raise ValueError("Aggregate publisher byte budget exceeded")
    reports, seen, claims, count = [], set(), {}, 0
    for xml, pin, mappings in publishers:
        if pin in seen:
            raise ValueError("Duplicate publisher metadata identity")
        report = reconcile(xml, torrent, xml_sha256=pin, torrent_sha256=torrent_sha256,
                           mappings=mappings)
        seen.add(pin)
        count += len(report["paired"])+len(report["unmapped_publisher"])
        if count > MAX_ENTRIES:
            raise ValueError("Aggregate publisher entry budget exceeded")
        reports.append({"metadata_sha256": pin, "unmapped_publisher": report["unmapped_publisher"]})
        for pair in report["paired"]:
            key = pair["torrent"]["path_b64"]
            claims.setdefault(key, []).append({"metadata_sha256": pin, **pair})
    tor = read_torrent_v1(torrent)
    rows = []
    for row in tor["entries"]:
        evidence = claims.get(row["path_b64"], [])
        conflicts = []
        for field in ("size", "md5", "sha1", "sha256"):
            values = {p["publisher"][field] for p in evidence if field in p["publisher"]}
            if field == "size":
                values.add(row["size"])
            if len(values) > 1:
                conflicts.append(field)
        missing = [field for field in ("size","md5","sha1","sha256")
                   if not any(field in p["publisher"] for p in evidence)]
        rows.append({"torrent": row, "claims": evidence, "conflicting_fields": conflicts,
                     "missing_publisher_fields": missing,
                     "status": "conflict" if conflicts else "unmapped" if not evidence else "review_required"})
    return {"torrent_metadata_sha256": torrent_sha256, "publishers": reports, "rows": rows,
            "provenance_verified": False, "payload_fixity_verified": False,
            "completeness_verified": False}
