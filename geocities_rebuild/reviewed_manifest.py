"""Synthetic-only reviewed promotion from pinned publisher metadata."""
import hashlib
import json

from .multi_publisher import reconcile_publishers
from .source_inventory import classify

MAX_AUDIT_BYTES = 64 * 1024 * 1024
from .source_manifest import parse_manifest, _id, _fields, _list, _path, _digest


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def report_pin(report):
    return hashlib.sha256(canonical(report)).hexdigest()


def convert_reviewed(torrent, *, torrent_sha256, publishers, review):
    """Recompute pinned reconciliation; accept only explicitly reviewed whole groups.

    Review names exact report digest, reviewer, collection and archive groups.
    Every selected volume names a publisher pin. Conflicting/unmapped rows
    cannot be promoted by this pilot. All original reconciliation rows survive
    in the returned audit, including SHA-1 claims unsupported by manifest v1.
    """
    report = reconcile_publishers(torrent, torrent_sha256=torrent_sha256,
                                  publishers=publishers)
    _fields(review, "version report_sha256 reviewer collection_id archives")
    if type(review["version"]) is not int or review["version"] != 1:
        raise ValueError("Unsupported review version")
    if review["report_sha256"] != report_pin(report):
        raise ValueError("Review does not match pinned reconciliation")
    _id(review["reviewer"])
    _id(review["collection_id"])
    rows = {r["torrent"]["path_b64"]: r for r in report["rows"]}
    multipart = {}
    for path in rows:
        fmt, stem, _ = classify(_path(path))
        if stem is not None:
            multipart.setdefault((fmt, stem), set()).add(path)
    pins = {p["metadata_sha256"] for p in report["publishers"]}
    evidence = [{"id":"torrent", "kind":"publisher-metadata", "sha256":torrent_sha256},
                {"id":"review", "kind":"local-observation", "sha256":report_pin(review)}]
    evidence.extend({"id":"p-"+p, "kind":"publisher-metadata", "sha256":p} for p in sorted(pins))
    selected, archives = set(), []
    for group in _list(review["archives"]):
        _fields(group, "id format expected_count volumes")
        vols = []
        for v in _list(group["volumes"]):
            _fields(v, "path_b64 ordinal publisher_sha256")
            path = v["path_b64"]
            _path(path)
            pin = v["publisher_sha256"]
            _digest(pin, 64)
            row = rows.get(path)
            if (path in selected or row is None or row["status"] != "review_required"
                    or pin not in pins):
                raise ValueError("Unreviewable, conflicting or duplicate volume")
            claim = next((c["publisher"] for c in row["claims"]
                          if c["metadata_sha256"] == pin), None)
            if claim is None or claim.get("size") != row["torrent"]["size"]:
                raise ValueError("Selected publisher must claim agreeing size")
            if not (claim.get("sha256") or claim.get("md5")):
                raise ValueError("Selected publisher lacks supported file digest")
            selected.add(path)
            vols.append({"path_b64":path, "ordinal":v["ordinal"], "size":claim["size"],
                         "sha256":claim.get("sha256"), "md5":claim.get("md5"),
                         "evidence_id":"p-"+pin})
        # A reviewed subset cannot omit a known member of a multipart stem.
        fmt, stem, _ = classify(_path(vols[0]["path_b64"]))
        if stem is not None and {v["path_b64"] for v in vols} != multipart[(fmt, stem)]:
            raise ValueError("Review omits known multipart volumes")
        archives.append({"id":group["id"], "format":group["format"],
                         "expected_count":group["expected_count"], "evidence_id":"review",
                         "volumes":vols})
    manifest = canonical({"version":1, "dataset_role":"original",
                          "collection_id":review["collection_id"], "evidence":evidence,
                          "archives":archives})
    parsed = parse_manifest(manifest)
    audit = {"version":1, "manifest_sha256":parsed["manifest_sha256"],
             "review":review, "reconciliation":report,
             "unpromoted_paths":sorted(rows.keys()-selected),
             "provenance_verified":False, "completeness_verified":False}
    audit_bytes = canonical(audit)
    if len(audit_bytes) > MAX_AUDIT_BYTES:
        raise ValueError("Review audit exceeds byte budget")
    return dict(audit, manifest=manifest, audit_bytes=audit_bytes,
                audit_sha256=hashlib.sha256(audit_bytes).hexdigest())
