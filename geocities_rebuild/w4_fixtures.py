"""Deterministic synthetic fixture and packet builder for W4 demonstration.

No real archive, frozen R10/R3 data or external network resource is used.
The generator holds hidden synthetic truth separately from public evidence
packets; producer and reviewer roles never receive the hidden truth file.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random

from geocities_rebuild.w4_netguard import install_from_env


GENERATOR = "geocities_rebuild.w4_fixtures"
GENERATOR_VERSION = "1.0"
PACKET_SCHEMA = "geocities.w4.synthetic.packet"
PACKET_VERSION = "1.0"
TRUTH_SCHEMA = "geocities.w4.synthetic.truth"
TRUTH_VERSION = "1.0"
MANIFEST_SCHEMA = "geocities.w4.synthetic.fixtures"
MANIFEST_VERSION = "1.0"
FORBIDDEN_PACKET_KEYS = {
    "truth", "truth_label", "stratum", "expected_outcome", "expected_label",
    "hidden_truth", "label", "answer", "ground_truth",
}


def canonical_bytes(value) -> bytes:
    def check(item):
        if isinstance(item, float):
            raise ValueError("Floating-point values are not permitted in W4 synthetic canonical JSON")
        if isinstance(item, dict):
            for key, child in item.items():
                if not isinstance(key, str):
                    raise ValueError("Non-string key")
                check(child)
        elif isinstance(item, (list, tuple)):
            for child in item:
                check(child)
    check(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def canonical_line(value) -> bytes:
    return canonical_bytes(value) + b"\n"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_float_token(token):
    raise ValueError("Floating-point values are not permitted in W4 synthetic JSON")


def strict_json_loads(data):
    if isinstance(data, bytes):
        data = data.decode("utf-8")
    return json.loads(data, object_pairs_hook=_reject_duplicate_keys,
                      parse_float=_reject_float_token)


def load_json(path) -> dict:
    return strict_json_loads(Path(path).read_text(encoding="utf-8"))


def load_protocol(path) -> tuple[dict, bytes, str]:
    source = Path(path)
    if source.is_symlink():
        raise ValueError("W4 protocol path must not be a symlink")
    raw = source.read_bytes()
    protocol = strict_json_loads(raw)
    if protocol.get("protocol_id") != "geocities.w4.dependency-free-synthetic-demonstration":
        raise ValueError("Unsupported W4 protocol")
    if protocol.get("protocol_version") != "1.0":
        raise ValueError("Unsupported W4 protocol version")
    return protocol, raw, sha256_bytes(raw)


def _rng(*parts):
    seed = "|".join(str(part) for part in parts)
    return random.Random(seed)


def _hex64(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(
        ch in "0123456789abcdef" for ch in value)


def _digest(label: str) -> str:
    return sha256_bytes(canonical_bytes({"synthetic_digest": label}))


def _source_id(case_id: str, role: str, number: int) -> str:
    return "src-" + sha256_bytes(canonical_bytes({
        "kind": "synthetic-source", "case_id": case_id, "role": role,
        "number": number,
    }))[:16]


def _make_reference(case_id: str, stratum: str, index: int, rng,
                    reference_error: dict | None) -> dict:
    hosts = ["www.example.test", "members.example.test",
             "siliconvalley.example.test", "neighborhoods.example.test"]
    paths = [
        "/Site/Index.html", "/archive/Photo.GIF", "/pages/about.htm",
        "/~member/home.html", "/Neighborhood/1234/notes.txt",
        "/dir%20space/page%202.html", "/Case/Path/Image.PNG",
    ]
    if reference_error is not None:
        kind = reference_error["kind"]
        raw, scheme, host, path, query = {
            "unsupported-scheme": ("mailto:member@example.test", "mailto", "", "member@example.test", None),
            "malformed-syntax": ("http://[broken-synthetic-host/path", "http", "[broken-synthetic-host", "/path", None),
            "empty-reference": ("", "", "", "", None),
            "control-character": ("http://www.example.test/bad\x07path", "http", "www.example.test", "/bad\x07path", None),
        }[kind]
        if kind == "malformed-syntax" and index % 2:
            raw = "http://www.example.test/%ZZbad-percent"
            scheme, host, path = "http", "www.example.test", "/%ZZbad-percent"
        return {"raw": raw, "scheme": scheme, "host": host, "path": path, "query": query}
    host = rng.choice(hosts)
    path = rng.choice(paths)
    query = rng.choice([None, "view=full", "a=1&b=2", "img=2"])
    scheme = rng.choice(["http", "https"])
    raw = f"{scheme}://{host}{path}" + (f"?{query}" if query else "")
    return {"raw": raw, "scheme": scheme, "host": host, "path": path, "query": query}


def _reference_error(rng, stratum: str) -> dict | None:
    if stratum != "malformed_or_unsupported":
        return None
    kind = rng.choice(["malformed-syntax", "unsupported-scheme",
                       "empty-reference", "control-character"])
    return {"kind": kind, "detail": "synthetic reference error"}


def _completeness(case_id: str, protocol: dict, complete: bool, rng) -> dict:
    if complete:
        return {
            "attested": True,
            "scope": protocol["evidence_scope"],
            "manifest_sha256": _digest("complete|" + case_id),
            "missing_reason": None,
        }
    return {
        "attested": False,
        "scope": protocol["evidence_scope"],
        "manifest_sha256": None,
        "missing_reason": rng.choice(["unattested-packet", "missing-scope-manifest",
                                      "partial-evidence-capture"]),
    }


def _exact_candidate(case_id: str, payload_digest: str, byte_length: int,
                     duplicate_copy: bool, rng, role: str, number: int) -> dict:
    return {
        "source_id": _source_id(case_id, role, number),
        "payload_sha256": payload_digest,
        "byte_length": byte_length,
        "duplicate_copy": duplicate_copy,
        "capture_metadata": rng.choice(["synthetic-member-label", "none",
                                        "synthetic-context-only"]),
    }


def _contextual_candidates(case_id: str, count: int, rng, stratum: str,
                           min_similarity: int = 7600) -> list:
    result = []
    common = _digest("contextual|" + case_id)
    for number in range(count):
        digest = common if (number and rng.random() < 0.35) else _digest(
            f"contextual|{case_id}|{number}")
        result.append({
            "source_id": _source_id(case_id, "contextual", number),
            "match_kind": rng.choice(["casefold-path", "basename", "snippet",
                                      "visual-description"]),
            "similarity_bp": rng.randint(min_similarity, 10000),
            "payload_sha256": digest,
            "dated": bool(rng.randint(0, 1)),
        })
    return result


def _temporal_claims(case_id: str, rng) -> list:
    count = rng.randint(1, 3)
    claims = []
    for number in range(count):
        kind = rng.choice(["archive-mtime", "authored-claim"])
        value = rng.choice(["1999", "2001-03-04", "2002-05-06T12:00:00Z",
                            "unknown", "Last updated 1999"])
        claims.append({
            "kind": kind,
            "value": value,
            "timezone_known": bool(kind == "archive-mtime" and rng.randint(0, 1)),
            "conflict": bool(rng.randint(0, 1)),
        })
    if len(claims) == 1 and rng.random() < 0.5:
        claims.append({
            "kind": "authored-claim", "value": rng.choice(["1998", "2004"]),
            "timezone_known": False, "conflict": True,
        })
    return claims


def _packet(case_id: str, split: str, stratum: str, index: int, protocol: dict) -> dict:
    rng = _rng(protocol["seed"], "packet", case_id)
    error = _reference_error(rng, stratum)
    reference = _make_reference(case_id, stratum, index, rng, error)
    complete = index != _incomplete_index(protocol, split, stratum)
    completeness = _completeness(case_id, protocol, complete, rng)
    exact, contextual, temporal = [], [], []
    if stratum == "exact_deterministic":
        digest = _digest("exact|" + case_id)
        length = rng.randint(16, 4096)
        exact.append(_exact_candidate(case_id, digest, length, False, rng, "exact", 0))
        if rng.random() < 0.45:
            exact.append(_exact_candidate(case_id, digest, length, True, rng, "exact", 1))
        if rng.random() < 0.35:
            contextual = _contextual_candidates(case_id, 1, rng, stratum, 9000)
    elif stratum == "conflicting_evidence":
        distinct = rng.choice([2, 2, 3])
        for number in range(distinct):
            digest = _digest(f"conflict|{case_id}|{number}")
            length = rng.randint(32, 2048)
            exact.append(_exact_candidate(case_id, digest, length, False, rng,
                                          "conflict", number))
            if rng.random() < 0.35:
                exact.append(_exact_candidate(case_id, digest, length, True, rng,
                                              "conflict-copy", number + 10))
        if rng.random() < 0.3:
            contextual = _contextual_candidates(case_id, 1, rng, stratum, 8500)
    elif stratum == "contextual_only":
        contextual = _contextual_candidates(
            case_id, rng.randint(1, 3), rng, stratum, 8000)
    elif stratum == "temporal_uncertainty":
        contextual = _contextual_candidates(case_id, rng.randint(0, 2), rng, stratum, 7000)
        temporal = _temporal_claims(case_id, rng)
    elif stratum == "bounded_no_evidence":
        pass
    elif stratum == "malformed_or_unsupported":
        pass
    else:
        raise ValueError(f"Unknown synthetic stratum: {stratum}")
    # Ensure boundary incomplete S4/S5 packets retain contextual candidates so
    # the documented naive reviewer limitation and disagreement path is exercised.
    if not complete and stratum in ("contextual_only", "temporal_uncertainty"):
        if not contextual:
            contextual = _contextual_candidates(case_id, 1, rng, stratum, 8500)
    packet = {
        "schema": PACKET_SCHEMA,
        "version": PACKET_VERSION,
        "case_id": case_id,
        "evidence": {
            "reference": reference,
            "reference_error": error,
            "completeness": completeness,
            "exact_candidates": exact,
            "contextual_candidates": contextual,
            "temporal_claims": temporal,
            "synthetic_context": {
                "sequence": rng.randint(1, 1000000),
                "source_family": rng.choice(["synthetic-alpha", "synthetic-beta",
                                             "synthetic-gamma"]),
                "note": rng.choice(["invented fixture", "controlled synthetic packet"]),
            },
        },
    }
    return packet


def _incomplete_index(protocol: dict, split: str, stratum: str) -> int:
    per = protocol["splits"][split]["per_stratum"]
    value = int(sha256_bytes(canonical_bytes({
        "seed": protocol["seed"], "kind": "incomplete-index",
        "split": split, "stratum": stratum,
    }))[:12], 16)
    return value % per


def _case_ids(protocol: dict) -> dict:
    ids = {}
    for split in ("dev", "eval"):
        per = protocol["splits"][split]["per_stratum"]
        for stratum in protocol["strata"]:
            rng = _rng(protocol["seed"], "case-ids", split, stratum)
            ids[(split, stratum)] = [
                f"case-{rng.getrandbits(64):016x}" for _ in range(per)
            ]
    # Extremely unlikely collision check; fail closed if fixture IDs clash.
    flattened = [cid for values in ids.values() for cid in values]
    if len(set(flattened)) != len(flattened):
        raise ValueError("Synthetic case identifier collision")
    return ids


def generate_fixture_set(protocol: dict) -> dict:
    ids = _case_ids(protocol)
    packets = {"dev": {}, "eval": {}}
    truth = {"dev": {}, "eval": {}}
    for split in ("dev", "eval"):
        per = protocol["splits"][split]["per_stratum"]
        for stratum in protocol["strata"]:
            label = protocol["stratum_truth_labels"][stratum]
            for index, case_id in enumerate(ids[(split, stratum)]):
                packet = _packet(case_id, split, stratum, index, protocol)
                validate_packet(packet, protocol)
                packets[split][case_id] = packet
                truth[split][case_id] = {
                    "case_id": case_id, "split": split, "stratum": stratum,
                    "truth_label": label,
                }
    manifest = build_fixture_manifest(protocol, packets, truth)
    return {"protocol": protocol, "packets": packets, "truth": truth,
            "manifest": manifest}


def build_fixture_manifest(protocol: dict, packets: dict, truth: dict) -> dict:
    protocol_sha = sha256_bytes(canonical_bytes(protocol))
    splits = {}
    for split in ("dev", "eval"):
        files = []
        root_hasher = hashlib.sha256()
        for case_id in sorted(packets[split]):
            packet = packets[split][case_id]
            data = canonical_line(packet)
            digest = sha256_bytes(data)
            files.append({
                "case_id": case_id,
                "path": f"packets/{split}/{case_id}.json",
                "sha256": digest,
                "bytes": len(data),
            })
            root_hasher.update(case_id.encode("ascii") + b"\n" + data)
        truth_rows = [truth[split][case_id] for case_id in sorted(truth[split])]
        truth_bytes = canonical_bytes(truth_rows)
        splits[split] = {
            "case_count": len(files),
            "packet_root_sha256": root_hasher.hexdigest(),
            "files": files,
            "hidden_truth_root_sha256": sha256_bytes(truth_bytes),
        }
    return {
        "schema": MANIFEST_SCHEMA,
        "version": MANIFEST_VERSION,
        "protocol_sha256": protocol_sha,
        "generator": GENERATOR,
        "generator_version": GENERATOR_VERSION,
        "splits": splits,
    }


def _scan_forbidden(value, path="$"):
    if isinstance(value, dict):
        for key, child in value.items():
            if key in FORBIDDEN_PACKET_KEYS:
                raise ValueError(f"forbidden hidden-truth key in packet: {path}.{key}")
            _scan_forbidden(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _scan_forbidden(child, f"{path}[{index}]")


def validate_packet(packet: dict, protocol: dict) -> None:
    if not isinstance(packet, dict):
        raise ValueError("Packet must be an object")
    if set(packet) != {"schema", "version", "case_id", "evidence"}:
        raise ValueError("Invalid packet envelope fields")
    if packet["schema"] != PACKET_SCHEMA or packet["version"] != PACKET_VERSION:
        raise ValueError("Unsupported packet schema/version")
    if not isinstance(packet["case_id"], str) or not (
            packet["case_id"].startswith("case-") and len(packet["case_id"]) == 21
            and all(ch in "0123456789abcdef" for ch in packet["case_id"][5:])):
        raise ValueError("Opaque synthetic case identifier required")
    _scan_forbidden(packet)
    text = canonical_bytes(packet).decode("utf-8")
    for stratum in protocol["strata"]:
        if stratum in text:
            raise ValueError("Packet contains hidden stratum label")
    for label in protocol["truth_labels"]:
        if label in text:
            raise ValueError("Packet contains hidden truth label")
    evidence = packet["evidence"]
    expected = {"reference", "reference_error", "completeness", "exact_candidates",
                "contextual_candidates", "temporal_claims", "synthetic_context"}
    if not isinstance(evidence, dict) or set(evidence) != expected:
        raise ValueError("Invalid packet evidence fields")
    ref = evidence["reference"]
    if not isinstance(ref, dict) or set(ref) != {
            "raw", "scheme", "host", "path", "query"}:
        raise ValueError("Invalid reference object")
    if any(not isinstance(ref[key], (str, type(None)))
           for key in ("raw", "scheme", "host", "path", "query")):
        raise ValueError("Invalid reference field type")
    error = evidence["reference_error"]
    if error is not None:
        if not isinstance(error, dict) or set(error) != {"kind", "detail"}:
            raise ValueError("Invalid reference error object")
        if error["kind"] not in {"malformed-syntax", "unsupported-scheme",
                                 "empty-reference", "control-character"}:
            raise ValueError("Invalid synthetic reference error kind")
        if not isinstance(error["detail"], str):
            raise ValueError("Invalid synthetic reference error detail")
    completeness = evidence["completeness"]
    if not isinstance(completeness, dict) or set(completeness) != {
            "attested", "scope", "manifest_sha256", "missing_reason"}:
        raise ValueError("Invalid completeness object")
    if type(completeness["attested"]) is not bool:
        raise ValueError("Invalid completeness attested flag")
    if completeness["scope"] != protocol["evidence_scope"]:
        raise ValueError("Invalid completeness scope")
    if completeness["attested"]:
        if not _hex64(completeness["manifest_sha256"]) or completeness["missing_reason"] is not None:
            raise ValueError("Invalid complete packet manifest fields")
    else:
        if completeness["manifest_sha256"] is not None or not isinstance(
                completeness["missing_reason"], str) or not completeness["missing_reason"]:
            raise ValueError("Invalid incomplete packet fields")
    seen_source_ids = set()
    for candidate in evidence["exact_candidates"]:
        if not isinstance(candidate, dict) or set(candidate) != {
                "source_id", "payload_sha256", "byte_length", "duplicate_copy",
                "capture_metadata"}:
            raise ValueError("Invalid exact candidate")
        if any(not isinstance(candidate[k], str) or not candidate[k]
               for k in ("source_id", "payload_sha256", "capture_metadata")):
            raise ValueError("Invalid exact candidate string field")
        if not _hex64(candidate["payload_sha256"]):
            raise ValueError("Invalid exact candidate digest")
        if type(candidate["byte_length"]) is not int or candidate["byte_length"] < 0:
            raise ValueError("Invalid exact candidate length")
        if type(candidate["duplicate_copy"]) is not bool:
            raise ValueError("Invalid duplicate_copy flag")
        if candidate["source_id"] in seen_source_ids:
            raise ValueError("Duplicate synthetic candidate source id")
        seen_source_ids.add(candidate["source_id"])
    for candidate in evidence["contextual_candidates"]:
        if not isinstance(candidate, dict) or set(candidate) != {
                "source_id", "match_kind", "similarity_bp", "payload_sha256", "dated"}:
            raise ValueError("Invalid contextual candidate")
        if candidate["match_kind"] not in {
                "casefold-path", "basename", "snippet", "visual-description"}:
            raise ValueError("Invalid contextual match kind")
        if type(candidate["similarity_bp"]) is not int or not 0 <= candidate["similarity_bp"] <= 10000:
            raise ValueError("Invalid contextual similarity")
        if not _hex64(candidate["payload_sha256"]):
            raise ValueError("Invalid contextual payload digest")
        if type(candidate["dated"]) is not bool:
            raise ValueError("Invalid contextual dated flag")
        if not isinstance(candidate["source_id"], str) or candidate["source_id"] in seen_source_ids:
            raise ValueError("Invalid contextual source id")
        seen_source_ids.add(candidate["source_id"])
    for claim in evidence["temporal_claims"]:
        if not isinstance(claim, dict) or set(claim) != {
                "kind", "value", "timezone_known", "conflict"}:
            raise ValueError("Invalid temporal claim")
        if claim["kind"] not in {"archive-mtime", "authored-claim"}:
            raise ValueError("Invalid temporal claim kind")
        if not isinstance(claim["value"], str) or not claim["value"]:
            raise ValueError("Invalid temporal claim value")
        if type(claim["timezone_known"]) is not bool or type(claim["conflict"]) is not bool:
            raise ValueError("Invalid temporal flags")
    context = evidence["synthetic_context"]
    if not isinstance(context, dict) or not context:
        raise ValueError("Invalid synthetic context")


def write_public_fixtures(protocol: dict, output_dir, *, protocol_path=None) -> dict:
    fixture = generate_fixture_set(protocol)
    output = Path(output_dir)
    (output / "packets" / "dev").mkdir(parents=True, exist_ok=True)
    (output / "packets" / "eval").mkdir(parents=True, exist_ok=True)
    for split in ("dev", "eval"):
        for case_id, packet in sorted(fixture["packets"][split].items()):
            (output / "packets" / split / f"{case_id}.json").write_bytes(canonical_line(packet))
    (output / "fixtures-manifest.json").write_bytes(canonical_line(fixture["manifest"]))
    if protocol_path is not None:
        source = Path(protocol_path).read_bytes()
        (output / "protocol.json").write_bytes(source)
    return fixture


def write_hidden_truth(truth: dict, output_dir) -> dict:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for split in ("dev", "eval"):
        rows = [truth[split][case_id] for case_id in sorted(truth[split])]
        data = canonical_bytes(rows)
        path = output / f"truth-{split}.json"
        path.write_bytes(data)
        hashes[split] = sha256_bytes(data)
    return hashes


def write_hidden_truth_split(rows_by_case: dict, path) -> tuple[str, int]:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = [rows_by_case[case_id] for case_id in sorted(rows_by_case)]
    data = canonical_bytes(rows)
    output.write_bytes(data)
    return sha256_bytes(data), len(data)


def load_public_fixtures(fixtures_dir, protocol: dict) -> tuple[dict, dict, str]:
    root = Path(fixtures_dir)
    manifest_path = root / "fixtures-manifest.json"
    if manifest_path.is_symlink():
        raise ValueError("Fixture manifest must not be a symlink")
    manifest_raw = manifest_path.read_bytes()
    manifest = strict_json_loads(manifest_raw)
    if manifest.get("schema") != MANIFEST_SCHEMA or manifest.get("version") != MANIFEST_VERSION:
        raise ValueError("Unsupported fixture manifest schema/version")
    if manifest.get("protocol_sha256") != sha256_bytes(canonical_bytes(protocol)):
        raise ValueError("Fixture manifest protocol hash mismatch")
    packets = {}
    for split in ("dev", "eval"):
        entry = manifest["splits"][split]
        if entry["case_count"] != protocol["splits"][split]["case_count"]:
            raise ValueError("Fixture count mismatch")
        split_packets = {}
        root_hasher = hashlib.sha256()
        for item in entry["files"]:
            case_id = item["case_id"]
            path = root / item["path"]
            if not path.is_file() or path.is_symlink():
                raise ValueError("Missing or invalid fixture packet file")
            raw = path.read_bytes()
            if sha256_bytes(raw) != item["sha256"] or len(raw) != item["bytes"]:
                raise ValueError("Fixture packet hash/size mismatch")
            if not raw.endswith(b"\n"):
                raise ValueError("Fixture packet not newline-terminated")
            packet = strict_json_loads(raw)
            validate_packet(packet, protocol)
            if packet["case_id"] != case_id:
                raise ValueError("Fixture packet case id mismatch")
            split_packets[case_id] = packet
            root_hasher.update(case_id.encode("ascii") + b"\n" + raw)
        if sorted(split_packets) != sorted(item["case_id"] for item in entry["files"]):
            raise ValueError("Fixture packet listing mismatch")
        if root_hasher.hexdigest() != entry["packet_root_sha256"]:
            raise ValueError("Fixture packet root mismatch")
        packets[split] = split_packets
    return packets, manifest, sha256_bytes(manifest_raw)


def hidden_truth_from_generation(protocol: dict, manifest: dict) -> dict:
    generated = generate_fixture_set(protocol)
    if canonical_bytes(generated["manifest"]) != canonical_bytes(manifest):
        raise ValueError("Regenerated fixture set does not match frozen fixture manifest")
    for split in ("dev", "eval"):
        rows = [generated["truth"][split][cid] for cid in sorted(generated["truth"][split])]
        digest = sha256_bytes(canonical_bytes(rows))
        if digest != manifest["splits"][split]["hidden_truth_root_sha256"]:
            raise ValueError("Regenerated hidden truth does not match frozen fixture manifest")
    return generated["truth"]


def validate_hidden_truth_file(path, expected_cases: list, manifest_entry: dict,
                               protocol: dict) -> dict:
    source = Path(path)
    if source.is_symlink():
        raise ValueError("Hidden truth path must not be a symlink")
    raw = source.read_bytes()
    if sha256_bytes(raw) != manifest_entry["hidden_truth_root_sha256"]:
        raise ValueError("Hidden truth hash mismatch")
    rows = strict_json_loads(raw)
    if not isinstance(rows, list):
        raise ValueError("Invalid hidden truth format")
    truth = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {
                "case_id", "split", "stratum", "truth_label"}:
            raise ValueError("Invalid hidden truth row")
        if row["stratum"] not in protocol["strata"]:
            raise ValueError("Invalid hidden truth stratum")
        if row["truth_label"] != protocol["stratum_truth_labels"][row["stratum"]]:
            raise ValueError("Invalid hidden truth label")
        truth[row["case_id"]] = row
    if sorted(truth) != sorted(expected_cases):
        raise ValueError("Hidden truth case set mismatch")
    return truth


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build", help="Write public synthetic packets and manifest")
    build.add_argument("--protocol", required=True)
    build.add_argument("--output", required=True)
    build.add_argument("--with-hidden", action="store_true")
    build.add_argument("--write-protocol", action="store_true")
    args = parser.parse_args(argv)
    guard = install_from_env("fixtures")
    try:
        protocol, _, _ = load_protocol(args.protocol)
        fixture = write_public_fixtures(
            protocol, args.output,
            protocol_path=args.protocol if args.write_protocol else None)
        result = {"manifest_sha256": sha256_bytes(canonical_line(fixture["manifest"])),
                  "dev_count": len(fixture["packets"]["dev"]),
                  "eval_count": len(fixture["packets"]["eval"]),
                  "network_attempts": guard.attempts}
        if args.with_hidden:
            result["hidden_hashes"] = write_hidden_truth(fixture["truth"], Path(args.output) / "hidden")
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError) as error:
        print(f"ERROR: {error}", file=__import__("sys").stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
