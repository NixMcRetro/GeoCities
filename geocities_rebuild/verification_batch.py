"""Bounded synthetic batch orchestration; no downloads or source mutation."""
from .source_manifest import parse_manifest, _path, _id
from .verification_checkpoint import verify_checkpointed

MAX_BATCH_VOLUMES = 256
MAX_BATCH_BYTES = 4 * 1024 * 1024 * 1024


def verify_batch(data, source, workspace, *, manifest_sha256, snapshot_id,
                 start=0, max_volumes=32, max_bytes=64*1024*1024,
                 per_volume_bytes=64*1024*1024, reuse=False):
    """Process a deterministic slice of claims, with conservative I/O accounting.

    Reserve expected length plus one byte for each attempt, including cache hits
    and failed reads. Oversize claims are reported, not silently skipped.
    The cursor is scheduling progress, not evidence that earlier claims passed.
    A later pass must retry deferred/failed volumes separately.
    """
    parsed = parse_manifest(data)
    if manifest_sha256 != parsed["manifest_sha256"]:
        raise ValueError("Manifest pin mismatch")
    _id(snapshot_id)
    if (type(start) is not int or start < 0 or
        type(max_volumes) is not int or not 1 <= max_volumes <= MAX_BATCH_VOLUMES or
        type(max_bytes) is not int or not 1 <= max_bytes <= MAX_BATCH_BYTES or
        type(per_volume_bytes) is not int or not 0 <= per_volume_bytes <= MAX_BATCH_BYTES or
        type(reuse) is not bool):
        raise ValueError("Invalid batch limit")
    volumes = [v for a in parsed["claims"]["archives"] for v in a["volumes"]]
    if start > len(volumes):
        raise ValueError("Cursor beyond manifest")
    rows, reserved, cursor = [], 0, start
    stop = "end_of_claims"
    while cursor < len(volumes):
        if len(rows) >= max_volumes:
            stop = "volume_limit"
            break
        volume = volumes[cursor]
        size = volume["size"]
        if size > per_volume_bytes:
            rows.append({"path_b64": volume["path_b64"], "status": "deferred_volume_limit"})
            cursor += 1
            continue
        # verify_volume can read one extra byte to detect growth; charge for it.
        if size+1 > max_bytes-reserved:
            stop = "byte_budget"
            break
        reserved += size+1
        result = verify_checkpointed(data, source, workspace, _path(volume["path_b64"]),
                                     snapshot_id=snapshot_id, reuse=reuse,
                                     byte_limit=size)
        rows.append(result)
        cursor += 1
    return {"manifest_sha256": manifest_sha256, "snapshot_id": snapshot_id,
            "start": start, "next_index": cursor, "claim_count": len(volumes),
            "stop": stop, "reserved_read_bytes": reserved, "results": rows,
            "all_claims_verified": False, "provenance_verified": False}
