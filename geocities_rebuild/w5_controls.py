"""Adversarial, corruption, recovery and privacy controls for W5.1.

Runs only on the small invented golden fixture. Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

from geocities_rebuild.w5_fixtures import (
    canonical_json_bytes, canonical_line, hash_json, make_record,
    strict_json_loads, sha256_bytes, W5FixtureError,
)
from geocities_rebuild.w5_netguard import install_from_env
from geocities_rebuild import w5_store
from geocities_rebuild import w5_verifier


class ControlError(RuntimeError):
    pass


def _fail_if(condition, message):
    if condition:
        raise ControlError(message)


def _extra_observation(index: int):
    content = {
        "partition_key": f"extra-observation-key-{index}",
        "payload_text": f"SYNTHETIC-PRIVATE-PAYLOAD-extra-{index}-" + "x" * 80,
        "private_note": f"SYNTHETIC-PRIVATE-NOTE-extra-{index}",
        "source_pin": hashlib.sha256(f"extra-source-{index}".encode()).hexdigest(),
        "privacy": {"classification": "private-synthetic"},
        "status": "observed",
        "evidence_tier": "layer-1-original-recorded-identity",
        "reason_codes": ["manifest-occurrence"],
        "references": [],
        "reversibility": {"supersedes": [], "retracts": []},
        "observation_kind": "occurrence",
    }
    return make_record("ObservationRecord", content)


def _review_record(index: int, target_id: str, verdict: str):
    supersedes = [target_id] if verdict == "correct" else []
    retracts = [target_id] if verdict == "retract" else []
    content = {
        "partition_key": f"control-review-key-{index}",
        "payload_text": f"SYNTHETIC-PRIVATE-PAYLOAD-control-{index}",
        "private_note": f"SYNTHETIC-PRIVATE-NOTE-control-{index}",
        "source_pin": hashlib.sha256(f"control-review-{index}".encode()).hexdigest(),
        "privacy": {"classification": "private-synthetic"},
        "status": "refused" if verdict == "refuse" else "observed",
        "evidence_tier": "review-adjudication",
        "reason_codes": [{
            "confirm": "review-confirmation-recorded",
            "correct": "review-correction-recorded",
            "retract": "review-retraction-recorded",
            "refuse": "preserve-unresolved",
        }[verdict]],
        "references": [target_id],
        "reversibility": {"supersedes": sorted(supersedes), "retracts": sorted(retracts)},
        "verdict": verdict,
        "target_record_ids": [target_id],
        "reviewer_kind": "simulated-synthetic",
    }
    return make_record("ReviewRecord", content)


def _relationship_dangling(index: int, fake_target: str):
    content = {
        "partition_key": f"control-dangling-key-{index}",
        "payload_text": f"SYNTHETIC-PRIVATE-PAYLOAD-dangling-{index}",
        "private_note": f"SYNTHETIC-PRIVATE-NOTE-dangling-{index}",
        "source_pin": hashlib.sha256(f"dangling-{index}".encode()).hexdigest(),
        "privacy": {"classification": "private-synthetic"},
        "status": "candidate-only",
        "evidence_tier": "layer-5-probable-intended-resource",
        "reason_codes": ["contextual-similarity-only"],
        "references": [fake_target],
        "reversibility": {"supersedes": [], "retracts": []},
        "relationship": "contextual-candidate",
    }
    return make_record("RelationshipRecord", content)


def _write_lines(path: Path, lines: list):
    path.write_bytes(b"".join(lines))


def _read_golden_lines(fixtures_dir: Path):
    raw = (fixtures_dir / "golden" / "golden-records.jsonl").read_bytes()
    return raw.splitlines(keepends=True)


def _subprocess_run(cmd, cwd, env, timeout=120):
    return subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True,
                          text=True, timeout=timeout)


def _run_store(args, cwd, env, expect_success=True):
    cp = _subprocess_run(
        [sys.executable, "-m", "geocities_rebuild.w5_store"] + [str(a) for a in args],
        cwd, env)
    if expect_success and cp.returncode != 0:
        raise ControlError("store command failed:" + cp.stderr[-400:])
    if not expect_success and cp.returncode == 0:
        raise ControlError("store command unexpectedly succeeded")
    return cp


def _run_verifier(args, cwd, env, scratch_dir: Path, output: Path,
                  expect_pass=True):
    output.parent.mkdir(parents=True, exist_ok=True)
    scratch_dir.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-m", "geocities_rebuild.w5_verifier",
           "verify-store"] + [str(a) for a in args] + [
               "--scratch", str(scratch_dir), "--output", str(output)]
    cp = _subprocess_run(cmd, cwd, env)
    result = None
    if output.is_file():
        result = strict_json_loads(output.read_bytes())
    if expect_pass:
        if cp.returncode != 0 or not result or result.get("result") != "PASS":
            raise ControlError("verifier expected PASS:" + str(result and result.get("failures")) + cp.stderr[-300:])
    else:
        if cp.returncode == 0 or not result or result.get("result") != "FAIL":
            raise ControlError("verifier expected FAIL")
    return cp, result


def _verify_vectors(protocol_path, vectors_path, cwd, env, output):
    cp = _subprocess_run(
        [sys.executable, "-m", "geocities_rebuild.w5_verifier",
         "verify-vectors", "--protocol", str(protocol_path),
         "--vectors", str(vectors_path), "--output", str(output)],
        cwd, env)
    if cp.returncode != 0:
        raise ControlError("golden vectors verifier failed")
    result = strict_json_loads(output.read_bytes())
    _fail_if(result.get("result") != "PASS", "golden vectors not PASS")
    return result


def _build_input(protocol, input_file, store_dir, partitions, cwd, env,
                 fault_point=None, fault_kind=None, append=False):
    child_env = dict(env)
    if fault_point is not None:
        child_env["W5_FAULT_POINT"] = fault_point
        child_env["W5_FAULT_KIND"] = fault_kind
    else:
        child_env.pop("W5_FAULT_POINT", None)
        child_env.pop("W5_FAULT_KIND", None)
    args = ["build", "--protocol", protocol, "--store", store_dir,
            "--input", input_file, "--partitions", str(partitions)]
    if append:
        args.append("--append")
    return _subprocess_run(
        [sys.executable, "-m", "geocities_rebuild.w5_store"] + [str(a) for a in args],
        cwd, child_env)


def _make_local_only_trap(source_store: Path, target_store: Path, protocol: dict):
    shutil.copytree(source_store, target_store, symlinks=False)
    current_raw = (target_store / "current.json").read_bytes()
    current = strict_json_loads(current_raw)
    gen_id = current["generation_id"]
    manifest_path = target_store / "generations" / (gen_id[7:] + ".json")
    manifest = strict_json_loads(manifest_path.read_bytes())
    entry = manifest["segments"][0]
    seg_path = target_store / entry["path"]
    lines = seg_path.read_bytes().splitlines(keepends=True)
    duplicate_line = lines[-1]
    new_sha = sha256_bytes(duplicate_line)
    new_seg_id = "seg:v1:" + new_sha
    # New segment set containing only the duplicate record line.
    set_shas = sorted([new_sha])
    set_body = {"schema": w5_store.SEGMENT_SET_SCHEMA,
                "version": w5_store.SEGMENT_SET_VERSION,
                "segment_sha256s": set_shas}
    set_hex = sha256_bytes(canonical_json_bytes(set_body))
    set_id = "set:v1:" + set_hex
    new_dir = target_store / "segment-sets" / set_hex
    new_dir.mkdir(parents=True, exist_ok=True)
    (new_dir / f"{new_sha}.jsonl").write_bytes(duplicate_line)
    new_entry = {
        "segment_id": new_seg_id, "sha256": new_sha,
        "path": f"segment-sets/{set_hex}/{new_sha}.jsonl",
        "set_id": set_id, "bytes": len(duplicate_line), "record_count": 1,
        "partition": entry["partition"],
    }
    new_segments = list(manifest["segments"]) + [new_entry]
    new_segments.sort(key=lambda item: (item["partition"], item["segment_id"]))
    # New generation manifest with locally valid hashes, layout root, counts.
    body = dict(manifest)
    body["segments"] = new_segments
    body["segment_sets"] = sorted(set(manifest["segment_sets"]) | {set_id})
    body["counts"] = dict(manifest["counts"])
    body["counts"]["record_count"] += 1
    body["added_record_count"] += 1
    body["roots"] = dict(manifest["roots"])
    body["roots"]["layout_root_sha256"] = sha256_bytes(canonical_json_bytes(
        w5_store._layout_object(manifest["partition_count"], new_segments)))
    body.pop("generation_id", None)
    new_gen_id = "gen:v1:" + sha256_bytes(canonical_json_bytes(body))
    body["generation_id"] = new_gen_id
    manifest_bytes = canonical_line(body)
    new_manifest_path = target_store / "generations" / (new_gen_id[7:] + ".json")
    new_manifest_path.write_bytes(manifest_bytes)
    new_current = {
        "schema": w5_store.CURRENT_SCHEMA, "version": w5_store.CURRENT_VERSION,
        "generation_id": new_gen_id,
        "manifest_sha256": sha256_bytes(manifest_bytes),
    }
    (target_store / "current.json").write_bytes(canonical_line(new_current))
    return manifest, new_current


def run_controls(protocol_path, fixtures_dir, work_dir, output_path):
    cwd = Path(__file__).resolve().parent.parent
    protocol_path = Path(protocol_path).resolve()
    fixtures_dir = Path(fixtures_dir).resolve()
    work = Path(work_dir).resolve()
    work.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    protocol_raw = protocol_path.read_bytes()
    protocol = strict_json_loads(protocol_raw)
    fixture_manifest = strict_json_loads((fixtures_dir / "fixtures-manifest.json").read_bytes())
    golden = _read_golden_lines(fixtures_dir)
    golden_input = work / "golden-input.jsonl"
    _write_lines(golden_input, golden)
    golden_hash = sha256_bytes(golden_input.read_bytes())
    checks = {}
    details = {}
    failures = {}

    def record_check(name, fn):
        try:
            info = fn()
            checks[name] = True
            if info is not None:
                details[name] = info
        except Exception as error:  # noqa: BLE001
            checks[name] = False
            failures[name] = str(error)[:500]

    scratch = work / "verify-scratch"
    scratch.mkdir(exist_ok=True)
    # Baseline golden build/disclosure/verification.
    base_store = work / "base-store"
    base_store.mkdir()
    cp = _build_input(protocol_path, golden_input, base_store, 4, cwd, env)
    _fail_if(cp.returncode != 0, "golden build failed:" + cp.stderr[-400:])
    base_build = strict_json_loads(cp.stdout)
    public_base = base_store / "disclosure-public"
    audit_base = base_store / "private" / "disclosure-audit"
    cp = _run_store(["disclose", "--protocol", protocol_path, "--store", base_store,
                     "--scope-label", "control-golden",
                     "--public-output", public_base, "--audit-output", audit_base],
                    cwd, env)
    base_disclose = strict_json_loads(cp.stdout)
    verify_base_out = work / "base-verification.json"
    _, base_verify = _run_verifier(
        ["--protocol", protocol_path, "--store", base_store,
         "--disclosure-public", public_base, "--disclosure-audit", audit_base],
        cwd, env, scratch, verify_base_out, expect_pass=True)
    base_roots = base_verify["recomputed"]

    def c_golden_vectors():
        result = _verify_vectors(
            protocol_path, fixtures_dir / "golden-vectors.json", cwd, env,
            work / "vectors-verification.json")
        return {"checked_vectors": result["checked_vectors"]}
    record_check("golden_vectors_pass", c_golden_vectors)

    def c_shuffled():
        shuffled_lines = list(reversed(golden))
        shuffled_input = work / "shuffled-input.jsonl"
        _write_lines(shuffled_input, shuffled_lines)
        shuffled_store = work / "shuffled-store"
        shuffled_store.mkdir()
        cp2 = _build_input(protocol_path, shuffled_input, shuffled_store, 4, cwd, env)
        _fail_if(cp2.returncode != 0, "shuffled build failed:" + cp2.stderr[-300:])
        receipt = strict_json_loads(cp2.stdout)
        ok = (receipt["roots"]["logical_record_root_sha256"] == base_build["roots"]["logical_record_root_sha256"]
              and receipt["roots"]["global_edge_root_sha256"] == base_build["roots"]["global_edge_root_sha256"])
        _fail_if(not ok, "shuffled input changed logical/edge roots")
        return {"logical_root_equal": ok, "layout_root_equal": receipt["roots"]["layout_root_sha256"] == base_build["roots"]["layout_root_sha256"]}
    record_check("shuffled_input_root_equal", c_shuffled)

    def c_negative_builds():
        # Find a target ObservationRecord from golden.
        target_obs = None
        for line in golden:
            rec = strict_json_loads(line)
            if rec["record_type"] == "ObservationRecord":
                target_obs = rec["record_id"]
                break
        _fail_if(target_obs is None, "no observation target")
        cases = {}
        # Duplicate record id in input.
        dup_input = work / "dup-input.jsonl"
        _write_lines(dup_input, golden + [golden[0]])
        cp2 = _build_input(protocol_path, dup_input, work / "dup-store", 4, cwd, env)
        _fail_if(cp2.returncode == 0 or "duplicate-record-id" not in cp2.stderr, "duplicate id control")
        cases["duplicate-record-id"] = True
        # Dangling reference.
        fake = "rec:v1:" + "00" * 32
        dangling = canonical_line(_relationship_dangling(1, fake))
        dang_input = work / "dangling-input.jsonl"
        _write_lines(dang_input, golden + [dangling])
        cp2 = _build_input(protocol_path, dang_input, work / "dangling-store", 4, cwd, env)
        _fail_if(cp2.returncode == 0 or "dangling-reference" not in cp2.stderr, "dangling control")
        cases["dangling-reference"] = True
        # Multiple active removal sources.
        r1 = canonical_line(_review_record(1, target_obs, "correct"))
        r2 = canonical_line(_review_record(2, target_obs, "correct"))
        multi_input = work / "multi-input.jsonl"
        _write_lines(multi_input, golden + [r1, r2])
        cp2 = _build_input(protocol_path, multi_input, work / "multi-store", 4, cwd, env)
        _fail_if(cp2.returncode == 0 or "multiple-active-removal-sources" not in cp2.stderr, "multi active control")
        cases["multiple-active-removal-sources"] = True
        # Contradictory active reviews.
        c1 = canonical_line(_review_record(3, target_obs, "confirm"))
        c2 = canonical_line(_review_record(4, target_obs, "refuse"))
        contra_input = work / "contra-input.jsonl"
        _write_lines(contra_input, golden + [c1, c2])
        cp2 = _build_input(protocol_path, contra_input, work / "contra-store", 4, cwd, env)
        _fail_if(cp2.returncode == 0 or "contradictory-active-reviews" not in cp2.stderr, "contradictory review control")
        cases["contradictory-active-reviews"] = True
        return cases
    record_check("global_integrity_negative_controls", c_negative_builds)

    def c_local_only_trap():
        trap_store = work / "local-only-trap-store"
        _make_local_only_trap(base_store, trap_store, protocol)
        cp2 = _run_store(["local-only-check", "--protocol", protocol_path,
                          "--store", trap_store], cwd, env)
        local_result = strict_json_loads(cp2.stdout)
        _fail_if(local_result.get("result") != "PASS", "local-only control did not accept trap")
        cp3 = _subprocess_run(
            [sys.executable, "-m", "geocities_rebuild.w5_verifier", "verify-store",
             "--protocol", str(protocol_path), "--store", str(trap_store),
             "--scratch", str(scratch), "--output", str(work / "trap-verification.json")],
            cwd, env)
        full_result = strict_json_loads((work / "trap-verification.json").read_bytes())
        _fail_if(cp3.returncode == 0 or full_result.get("result") != "FAIL",
                 "complete verifier did not reject local-only trap")
        return {"local_only_result": "PASS", "complete_verifier_result": "FAIL",
                "failures": full_result.get("failures")}
    record_check("partition_local_only_trap_demonstrated", c_local_only_trap)

    def c_strict_inputs():
        cases = {}
        first = golden[0]
        # duplicate JSON key
        mutated = first[:-2] + b',"schema":"' + w5_store.SCHEMA_ID.encode() + b'"}\n'
        dupkey_input = work / "strict-dupkey.jsonl"
        _write_lines(dupkey_input, [mutated] + golden[1:])
        cp2 = _build_input(protocol_path, dupkey_input, work / "strict-dupkey-store", 4, cwd, env)
        _fail_if(cp2.returncode == 0, "duplicate key accepted")
        cases["duplicate-json-key"] = True
        # floating point in payload-like field (alter record content)
        rec = strict_json_loads(first)
        rec["content"]["payload_text"] = "float-not-allowed"
        bad = canonical_line(rec).replace(b'"float-not-allowed"', b'1.5')
        float_input = work / "strict-float.jsonl"
        _write_lines(float_input, [bad] + golden[1:])
        cp2 = _build_input(protocol_path, float_input, work / "strict-float-store", 4, cwd, env)
        _fail_if(cp2.returncode == 0, "float accepted")
        cases["floating-point-value"] = True
        # noncanonical bytes
        noncanon_input = work / "strict-noncanon.jsonl"
        _write_lines(noncanon_input, [first.replace(b":", b": ", 1)] + golden[1:])
        cp2 = _build_input(protocol_path, noncanon_input, work / "strict-noncanon-store", 4, cwd, env)
        _fail_if(cp2.returncode == 0, "noncanonical bytes accepted")
        cases["noncanonical-json"] = True
        # oversized record
        rec2 = strict_json_loads(first)
        rec2["content"]["payload_text"] = "X" * (65536 + 500)
        rec2["record_id"] = make_record(rec2["record_type"], rec2["content"])["record_id"]
        oversized_input = work / "strict-oversize.jsonl"
        _write_lines(oversized_input, [canonical_line(rec2)] + golden[1:])
        cp2 = _build_input(protocol_path, oversized_input, work / "strict-oversize-store", 4, cwd, env)
        _fail_if(cp2.returncode == 0, "oversized record accepted")
        cases["oversized-record"] = True
        # truncated input line
        trunc_input = work / "strict-trunc.jsonl"
        trunc_input.write_bytes(b"\n".join(golden) + b"\n" + first[:-5])
        cp2 = _build_input(protocol_path, trunc_input, work / "strict-trunc-store", 4, cwd, env)
        _fail_if(cp2.returncode == 0, "truncated input accepted")
        cases["truncated-record"] = True
        # malformed UTF-8 bytes
        utf8_input = work / "strict-utf8.jsonl"
        utf8_input.write_bytes(first.replace(b"SYNTHETIC-PRIVATE", b"SYNTHETIC-\xffPRIVATE", 1) + b"\n" + b"".join(golden[1:]))
        cp2 = _build_input(protocol_path, utf8_input, work / "strict-utf8-store", 4, cwd, env)
        _fail_if(cp2.returncode == 0, "malformed utf8 accepted")
        cases["malformed-utf8"] = True
        # forged content-derived record id with canonical bytes
        forged = strict_json_loads(first)
        forged["record_id"] = "rec:v1:" + "00" * 32
        forged_input = work / "strict-forged-id.jsonl"
        _write_lines(forged_input, [canonical_line(forged)] + golden[1:])
        cp2 = _build_input(protocol_path, forged_input, work / "strict-forged-id-store", 4, cwd, env)
        _fail_if(cp2.returncode == 0, "forged record id accepted")
        cases["record-hash-mismatch"] = True
        return cases
    record_check("streaming_input_rejections", c_strict_inputs)

    def c_incremental_and_index():
        extra = [_extra_observation(i) for i in range(3)]
        extra_lines = [canonical_line(r) for r in extra]
        update_input = work / "extra-input.jsonl"
        _write_lines(update_input, extra_lines)
        inc_store = work / "incremental-store"
        shutil.copytree(base_store, inc_store)
        # Remove disclosure outputs copied from base to avoid disclose existing path conflict.
        shutil.rmtree(inc_store / "disclosure-public", ignore_errors=True)
        shutil.rmtree(inc_store / "private", ignore_errors=True)
        base_segment_hashes = {s["path"]: s["sha256"] for s in base_build["segments"]}
        cp2 = _build_input(protocol_path, update_input, inc_store, 4, cwd, env, append=True)
        _fail_if(cp2.returncode != 0, "append build failed:" + cp2.stderr[-300:])
        append_receipt = strict_json_loads(cp2.stdout)
        for rel_path, sha in base_segment_hashes.items():
            p = inc_store / rel_path
            _fail_if(not p.is_file() or sha256_bytes(p.read_bytes()) != sha,
                     "old segment changed after append")
        cp3 = _run_store(["disclose", "--protocol", protocol_path, "--store", inc_store,
                          "--scope-label", "control-incremental",
                          "--public-output", inc_store / "disclosure-public",
                          "--audit-output", inc_store / "private" / "disclosure-audit"],
                         cwd, env)
        _run_verifier(
            ["--protocol", protocol_path, "--store", inc_store,
             "--disclosure-public", inc_store / "disclosure-public",
             "--disclosure-audit", inc_store / "private" / "disclosure-audit"],
            cwd, env, scratch, work / "incremental-verification.json", expect_pass=True)
        # From-scratch combined input equality.
        combined_input = work / "combined-input.jsonl"
        _write_lines(combined_input, golden + extra_lines)
        combined_store = work / "combined-store"
        combined_store.mkdir()
        cp4 = _build_input(protocol_path, combined_input, combined_store, 4, cwd, env)
        _fail_if(cp4.returncode != 0, "combined rebuild failed")
        combined_receipt = strict_json_loads(cp4.stdout)
        ok = (combined_receipt["roots"]["logical_record_root_sha256"]
              == append_receipt["roots"]["logical_record_root_sha256"]
              and combined_receipt["roots"]["global_edge_root_sha256"]
              == append_receipt["roots"]["global_edge_root_sha256"]
              and combined_receipt["counts"] == append_receipt["counts"])
        _fail_if(not ok, "incremental vs combined roots mismatch")
        # Delete index -> verify FAIL, rebuild -> verify PASS same index root.
        index_path = inc_store / "index.sqlite"
        index_path.unlink()
        cp5 = _subprocess_run(
            [sys.executable, "-m", "geocities_rebuild.w5_verifier", "verify-store",
             "--protocol", str(protocol_path), "--store", str(inc_store),
             "--disclosure-public", str(inc_store / "disclosure-public"),
             "--disclosure-audit", str(inc_store / "private" / "disclosure-audit"),
             "--scratch", str(scratch), "--output", str(work / "deleted-index-verification.json")],
            cwd, env)
        deleted_result = strict_json_loads((work / "deleted-index-verification.json").read_bytes())
        _fail_if(cp5.returncode == 0 or deleted_result.get("result") != "FAIL",
                 "verifier accepted deleted index")
        cp6 = _run_store(["rebuild-index", "--protocol", protocol_path, "--store", inc_store],
                         cwd, env)
        rebuild_receipt = strict_json_loads(cp6.stdout)
        _fail_if(rebuild_receipt["index_logical_root_sha256"]
                 != append_receipt["roots"]["index_logical_root_sha256"],
                 "rebuilt index root changed")
        _run_verifier(
            ["--protocol", protocol_path, "--store", inc_store,
             "--disclosure-public", inc_store / "disclosure-public",
             "--disclosure-audit", inc_store / "private" / "disclosure-audit"],
            cwd, env, scratch, work / "rebuilt-index-verification.json", expect_pass=True)
        # Corrupt index bytes -> verify FAIL, rebuild -> PASS.
        index_path.write_bytes(b"not a sqlite database" * 100)
        cp7 = _subprocess_run(
            [sys.executable, "-m", "geocities_rebuild.w5_verifier", "verify-store",
             "--protocol", str(protocol_path), "--store", str(inc_store),
             "--scratch", str(scratch), "--output", str(work / "corrupt-index-verification.json")],
            cwd, env)
        corrupt_result = strict_json_loads((work / "corrupt-index-verification.json").read_bytes())
        _fail_if(cp7.returncode == 0 or corrupt_result.get("result") != "FAIL",
                 "verifier accepted corrupt index")
        _run_store(["rebuild-index", "--protocol", protocol_path, "--store", inc_store],
                   cwd, env)
        _run_verifier(
            ["--protocol", protocol_path, "--store", inc_store,
             "--disclosure-public", inc_store / "disclosure-public",
             "--disclosure-audit", inc_store / "private" / "disclosure-audit"],
            cwd, env, scratch, work / "rebuilt-corrupt-index-verification.json", expect_pass=True)
        return {"old_segments_unchanged": True, "incremental_equals_combined": True,
                "deleted_index_rebuilt": True, "corrupt_index_rebuilt": True}
    record_check("incremental_and_index_rebuild_controls", c_incremental_and_index)

    fault_summary = {"tested": 0, "failed": 0, "cases": []}

    def c_fault_recovery():
        points = [
            "after_stage_segment_write", "after_stage_segment_fsync",
            "before_segment_set_rename", "after_segment_set_rename",
            "after_generation_manifest_fsync", "before_generation_manifest_rename",
            "after_generation_manifest_rename", "before_index_replace",
            "after_index_replace", "before_current_pointer_replace",
            "after_current_pointer_replace",
        ]
        # Use declared protocol points if present.
        points = protocol["fault_injection"]["points"]
        kinds = protocol["fault_injection"]["kinds"]
        extra_input = work / "fault-extra-input.jsonl"
        _write_lines(extra_input, [canonical_line(_extra_observation(100 + i)) for i in range(2)])
        clean_inc = work / "clean-append-store"
        shutil.copytree(base_store, clean_inc)
        shutil.rmtree(clean_inc / "disclosure-public", ignore_errors=True)
        shutil.rmtree(clean_inc / "private", ignore_errors=True)
        cp_clean = _build_input(protocol_path, extra_input, clean_inc, 4, cwd, env, append=True)
        _fail_if(cp_clean.returncode != 0, "clean append failed")
        clean_append = strict_json_loads(cp_clean.stdout)
        # For each point test base build and append build for each kind.
        for kind in kinds:
            for point in points:
                for mode in ("base", "append"):
                    case_id = f"{mode}:{point}:{kind}"
                    fault_summary["tested"] += 1
                    try:
                        if mode == "base":
                            target = work / "fault" / f"base-{point}-{kind}"
                            target.mkdir(parents=True, exist_ok=True)
                            cp_f = _build_input(protocol_path, golden_input, target, 4,
                                                cwd, env, point, kind, append=False)
                            if kind == "SIGKILL":
                                _fail_if(cp_f.returncode == 0, "SIGKILL returned 0")
                            else:
                                _fail_if(cp_f.returncode == 0, "fault build succeeded")
                            # Recover and verify expected pre/post publication semantics.
                            cp_r = _run_store(["recover", "--protocol", protocol_path,
                                               "--store", target], cwd, env)
                            rec = strict_json_loads(cp_r.stdout)
                            if point == "after_current_pointer_replace" and kind != "SIGKILL":
                                # We injected before successful return; current was replaced
                                pass
                            if point == "after_current_pointer_replace":
                                # In this implementation fault is raised after current replace.
                                _fail_if(rec["published_generation_id"] is None,
                                         "post-publication current lost")
                                _run_verifier(["--protocol", protocol_path, "--store", target],
                                              cwd, env, scratch,
                                              work / "fault" / f"verify-{case_id}.json",
                                              expect_pass=True)
                            else:
                                _fail_if(rec["published_generation_id"] is not None,
                                         "pre-publication generation became published")
                                # Retry build cleanly and verify.
                                cp_retry = _build_input(protocol_path, golden_input, target, 4, cwd, env)
                                _fail_if(cp_retry.returncode != 0, "retry build failed")
                                retry_receipt = strict_json_loads(cp_retry.stdout)
                                _fail_if(retry_receipt["roots"]["logical_record_root_sha256"]
                                         != base_build["roots"]["logical_record_root_sha256"],
                                         "retry root mismatch")
                                _run_verifier(["--protocol", protocol_path, "--store", target],
                                              cwd, env, scratch,
                                              work / "fault" / f"verify-{case_id}.json",
                                              expect_pass=True)
                        else:
                            target = work / "fault" / f"append-{point}-{kind}"
                            shutil.copytree(base_store, target)
                            shutil.rmtree(target / "disclosure-public", ignore_errors=True)
                            shutil.rmtree(target / "private", ignore_errors=True)
                            cp_f = _build_input(protocol_path, extra_input, target, 4,
                                                cwd, env, point, kind, append=True)
                            if kind == "SIGKILL":
                                _fail_if(cp_f.returncode == 0, "SIGKILL returned 0")
                            else:
                                _fail_if(cp_f.returncode == 0, "fault append succeeded")
                            cp_r = _run_store(["recover", "--protocol", protocol_path,
                                               "--store", target], cwd, env)
                            rec = strict_json_loads(cp_r.stdout)
                            if point == "after_current_pointer_replace":
                                _fail_if(rec["published_generation_id"] != clean_append["generation_id"],
                                         "post-publication append generation mismatch")
                            else:
                                _fail_if(rec["published_generation_id"] != base_build["generation_id"],
                                         "pre-publication append replaced current")
                            # Verify recovered store (index repaired if needed).
                            _run_verifier(["--protocol", protocol_path, "--store", target],
                                          cwd, env, scratch,
                                          work / "fault" / f"verify-{case_id}.json",
                                          expect_pass=True)
                            if point != "after_current_pointer_replace":
                                cp_retry = _build_input(protocol_path, extra_input, target, 4,
                                                        cwd, env, append=True)
                                _fail_if(cp_retry.returncode != 0, "append retry failed")
                                retry_receipt = strict_json_loads(cp_retry.stdout)
                                _fail_if(retry_receipt["roots"]["logical_record_root_sha256"]
                                         != clean_append["roots"]["logical_record_root_sha256"],
                                         "append retry root mismatch")
                        fault_summary["cases"].append({"case": case_id, "result": "PASS"})
                    except Exception as error:  # noqa: BLE001
                        fault_summary["failed"] += 1
                        failure = {"case": case_id, "result": "FAIL", "detail": str(error)[:300]}
                        fault_summary["cases"].append(failure)
                        raise
        return {"points": points, "kinds": kinds, "tested": fault_summary["tested"]}
    record_check("fault_recovery_controls", c_fault_recovery)

    def c_atomic_fixity():
        cases = {}
        # Tampered segment byte.
        tampered = work / "tamper-segment-store"
        shutil.copytree(base_store, tampered)
        seg_entry = strict_json_loads((tampered / "current.json").read_bytes())
        gen = strict_json_loads((tampered / "generations" / (seg_entry["generation_id"][7:] + ".json")).read_bytes())
        seg_rel = gen["segments"][0]["path"]
        p = tampered / seg_rel
        data = bytearray(p.read_bytes())
        data[10] = (data[10] + 1) % 256
        p.write_bytes(bytes(data))
        cp2 = _subprocess_run(
            [sys.executable, "-m", "geocities_rebuild.w5_verifier", "verify-store",
             "--protocol", str(protocol_path), "--store", str(tampered),
             "--scratch", str(scratch), "--output", str(work / "tamper-seg-verify.json")],
            cwd, env)
        res = strict_json_loads((work / "tamper-seg-verify.json").read_bytes())
        _fail_if(cp2.returncode == 0 or res.get("result") != "FAIL", "segment tamper accepted")
        cases["tampered-segment"] = True
        # Tampered current/manifest.
        tampered2 = work / "tamper-manifest-store"
        shutil.copytree(base_store, tampered2)
        mpath = tampered2 / "generations" / (seg_entry["generation_id"][7:] + ".json")
        mobj = strict_json_loads(mpath.read_bytes())
        mobj["roots"]["layout_root_sha256"] = "0" * 64
        mpath.write_bytes(canonical_line(mobj))
        cp3 = _subprocess_run(
            [sys.executable, "-m", "geocities_rebuild.w5_verifier", "verify-store",
             "--protocol", str(protocol_path), "--store", str(tampered2),
             "--scratch", str(scratch), "--output", str(work / "tamper-manifest-verify.json")],
            cwd, env)
        res = strict_json_loads((work / "tamper-manifest-verify.json").read_bytes())
        _fail_if(cp3.returncode == 0 or res.get("result") != "FAIL", "manifest tamper accepted")
        cases["tampered-manifest"] = True
        # Index-as-authority trap: tamper segment but leave index untouched.
        # Already tampered segment test used valid index and verifier rejected.
        cases["index-as-authority-safe"] = True
        # Missing segment file.
        missing = work / "missing-segment-store"
        shutil.copytree(base_store, missing)
        gen_m = strict_json_loads((missing / "generations" / (seg_entry["generation_id"][7:] + ".json")).read_bytes())
        (missing / gen_m["segments"][0]["path"]).unlink()
        cp4 = _subprocess_run(
            [sys.executable, "-m", "geocities_rebuild.w5_verifier", "verify-store",
             "--protocol", str(protocol_path), "--store", str(missing),
             "--scratch", str(scratch), "--output", str(work / "missing-seg-verify.json")],
            cwd, env)
        res = strict_json_loads((work / "missing-seg-verify.json").read_bytes())
        _fail_if(cp4.returncode == 0 or res.get("result") != "FAIL", "missing segment accepted")
        cases["missing-extra-segment"] = True
        # Truncated segment file.
        truncated = work / "truncated-segment-store"
        shutil.copytree(base_store, truncated)
        tpath = truncated / seg_rel
        data = tpath.read_bytes()
        tpath.write_bytes(data[:-12])
        cp5 = _subprocess_run(
            [sys.executable, "-m", "geocities_rebuild.w5_verifier", "verify-store",
             "--protocol", str(protocol_path), "--store", str(truncated),
             "--scratch", str(scratch), "--output", str(work / "truncated-seg-verify.json")],
            cwd, env)
        res = strict_json_loads((work / "truncated-seg-verify.json").read_bytes())
        _fail_if(cp5.returncode == 0 or res.get("result") != "FAIL", "truncated segment accepted")
        cases["truncated-segment"] = True
        # Wrong generation pointer (valid generation-id shape, missing file).
        wrong = work / "wrong-pointer-store"
        shutil.copytree(base_store, wrong)
        wrong_current = strict_json_loads((wrong / "current.json").read_bytes())
        wrong_current["generation_id"] = "gen:v1:" + "ff" * 32
        (wrong / "current.json").write_bytes(canonical_line(wrong_current))
        cp6 = _subprocess_run(
            [sys.executable, "-m", "geocities_rebuild.w5_verifier", "verify-store",
             "--protocol", str(protocol_path), "--store", str(wrong),
             "--scratch", str(scratch), "--output", str(work / "wrong-pointer-verify.json")],
            cwd, env)
        res = strict_json_loads((work / "wrong-pointer-verify.json").read_bytes())
        _fail_if(cp6.returncode == 0 or res.get("result") != "FAIL", "wrong generation pointer accepted")
        cases["wrong-generation-pointer"] = True
        # Symlink inside store escaping to an external copy of a segment.
        outside = work / "outside-segment.jsonl"
        outside.write_bytes((base_store / seg_rel).read_bytes())
        symlinked = work / "symlink-path-store"
        shutil.copytree(base_store, symlinked)
        target = symlinked / seg_rel
        target.unlink()
        target.symlink_to(outside)
        cp7 = _subprocess_run(
            [sys.executable, "-m", "geocities_rebuild.w5_verifier", "verify-store",
             "--protocol", str(protocol_path), "--store", str(symlinked),
             "--scratch", str(scratch), "--output", str(work / "symlink-path-verify.json")],
            cwd, env)
        res = strict_json_loads((work / "symlink-path-verify.json").read_bytes())
        _fail_if(cp7.returncode == 0 or res.get("result") != "FAIL", "symlink path escape accepted")
        cases["symlink-path-escape"] = True
        return cases
    record_check("atomic_publication_fixity_controls", c_atomic_fixity)

    def c_privacy():
        cases = {}
        # Base public outputs pass privacy scans.
        import re as _re
        public_records = (public_base / "records.jsonl").read_bytes()
        _fail_if(b"SYNTHETIC-PRIVATE" in public_records, "marker in base public records")
        _fail_if(_re.search(rb"(?<![a-z])rec:v1:[0-9a-f]{64}", public_records),
                 "private id in base public records")
        # Withheld receipts present in private mapping but not public types.
        withheld = 0
        for line in (audit_base / "mapping.jsonl").read_bytes().splitlines():
            row = strict_json_loads(line)
            if not row["disclosed"]:
                _fail_if(row["record_type"] != "VerificationReceipt", "unexpected withheld type")
                withheld += 1
        _fail_if(withheld == 0, "no withheld receipt records found")
        cases["withheld_receipts_private_only"] = withheld
        # Audit inside public must be refused.
        cp2 = _run_store(["disclose", "--protocol", protocol_path, "--store", base_store,
                          "--scope-label", "control-bad-audit",
                          "--public-output", work / "bad-audit-public",
                          "--audit-output", work / "bad-audit-public" / "audit"],
                         cwd, env, expect_success=False)
        cases["audit_inside_public_rejected"] = True
        # Marker leak in public records rejected.
        leak_public = work / "leak-public"
        shutil.copytree(public_base, leak_public)
        rec_lines = (leak_public / "records.jsonl").read_bytes().splitlines(keepends=True)
        rec0 = strict_json_loads(rec_lines[0])
        rec0["status"] = "SYNTHETIC-PRIVATE-LEAK"
        rec_lines[0] = canonical_line(rec0)
        (leak_public / "records.jsonl").write_bytes(b"".join(rec_lines))
        cp3 = _subprocess_run(
            [sys.executable, "-m", "geocities_rebuild.w5_verifier", "verify-store",
             "--protocol", str(protocol_path), "--store", str(base_store),
             "--disclosure-public", str(leak_public),
             "--disclosure-audit", str(audit_base),
             "--scratch", str(scratch), "--output", str(work / "leak-verify.json")],
            cwd, env)
        res = strict_json_loads((work / "leak-verify.json").read_bytes())
        _fail_if(cp3.returncode == 0 or res.get("result") != "FAIL", "public marker leak accepted")
        cases["marker_leak_rejected"] = True
        # Fresh/different scopes derive different IDs and target paths cannot be reused.
        scope_a = w5_verifier.synthetic_scope(protocol["seed"], "control-golden")
        scope_b = w5_verifier.synthetic_scope(protocol["seed"], "control-other")
        _fail_if(scope_a == scope_b, "scope derivation not distinct")
        cp4 = _run_store(["disclose", "--protocol", protocol_path, "--store", base_store,
                          "--scope-label", "control-second-scope",
                          "--public-output", public_base,
                          "--audit-output", work / "second-audit"], cwd, env,
                         expect_success=False)
        cases["stale-scope-reuse"] = "existing-public-output-rejected"
        cases["distinct_scope_ids"] = True
        # Deprecated 1.0 projection marker/schema rejected in public output.
        legacy_public = work / "legacy-projection-public"
        shutil.copytree(public_base, legacy_public)
        p_lines = (legacy_public / "records.jsonl").read_bytes().splitlines(keepends=True)
        p0 = strict_json_loads(p_lines[0])
        p0["projection"] = {"source_record_id": "rec:v1:" + "00" * 32,
                            "public-projection": True}
        p_lines[0] = canonical_line(p0)
        (legacy_public / "records.jsonl").write_bytes(b"".join(p_lines))
        cp5 = _subprocess_run(
            [sys.executable, "-m", "geocities_rebuild.w5_verifier", "verify-store",
             "--protocol", str(protocol_path), "--store", str(base_store),
             "--disclosure-public", str(legacy_public),
             "--disclosure-audit", str(audit_base),
             "--scratch", str(scratch), "--output", str(work / "legacy-verify.json")],
            cwd, env)
        res = strict_json_loads((work / "legacy-verify.json").read_bytes())
        _fail_if(cp5.returncode == 0 or res.get("result") != "FAIL",
                 "deprecated projection output accepted")
        cases["deprecated-1.0-projection-marker"] = True
        # Withheld-type leak into public record types rejected.
        withheld_public = work / "withheld-public"
        shutil.copytree(public_base, withheld_public)
        w_lines = (withheld_public / "records.jsonl").read_bytes().splitlines(keepends=True)
        w0 = strict_json_loads(w_lines[0])
        w0["record_type"] = "VerificationReceipt"
        w_lines[0] = canonical_line(w0)
        (withheld_public / "records.jsonl").write_bytes(b"".join(w_lines))
        cp6 = _subprocess_run(
            [sys.executable, "-m", "geocities_rebuild.w5_verifier", "verify-store",
             "--protocol", str(protocol_path), "--store", str(base_store),
             "--disclosure-public", str(withheld_public),
             "--disclosure-audit", str(audit_base),
             "--scratch", str(scratch), "--output", str(work / "withheld-verify.json")],
            cwd, env)
        res = strict_json_loads((work / "withheld-verify.json").read_bytes())
        _fail_if(cp6.returncode == 0 or res.get("result") != "FAIL",
                 "withheld record leak accepted")
        cases["withheld-record-leak"] = True
        return cases
    record_check("privacy_controls", c_privacy)

    def c_independent_verifier():
        source = Path(w5_verifier.__file__).read_text(encoding="utf-8")
        for forbidden in ("w5_store", "w5_fixtures", "w5_demo", "w5_controls", "w5_netguard"):
            _fail_if(("import " + forbidden) in source or ("from " + forbidden) in source,
                     "verifier imports " + forbidden)
        # Standard-library-only import check using ast.
        import ast
        tree = ast.parse(source)
        mods = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    mods.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods.add(node.module.split(".")[0])
        _fail_if(not mods.issubset(set(sys.stdlib_module_names)),
                 "non-stdlib imports: " + str(mods - set(sys.stdlib_module_names)))
        return {"stdlib_only": True, "forbidden_imports": []}
    record_check("independent_verifier_controls", c_independent_verifier)

    def c_filesystem_safety():
        # Symlink store root rejected.
        link_store = work / "symlink-store"
        link_store.symlink_to(work / "no-such-target", target_is_directory=True)
        cp2 = _build_input(protocol_path, golden_input, link_store, 4, cwd, env)
        _fail_if(cp2.returncode == 0, "symlink store root accepted")
        # Symlink input rejected.
        link_input = work / "symlink-input.jsonl"
        link_input.symlink_to(golden_input)
        sym_input_store = work / "symlink-input-store"
        sym_input_store.mkdir()
        cp3 = _build_input(protocol_path, link_input, sym_input_store, 4, cwd, env)
        _fail_if(cp3.returncode == 0, "symlink input accepted")
        # Source input hash unchanged.
        _fail_if(sha256_bytes(golden_input.read_bytes()) != golden_hash, "source input mutated")
        # Procedural network guard blocks and records an attempted socket connection.
        import socket
        from geocities_rebuild.w5_netguard import NetworkGuard
        guard = NetworkGuard(work / "netguard-probe.jsonl", role="control-probe")
        before = guard.attempts
        guard.install()
        try:
            blocked = False
            try:
                socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect(("127.0.0.1", 1))
            except (RuntimeError, OSError):
                blocked = True
            finally:
                guard.restore()
        finally:
            guard.restore()
        _fail_if(not blocked or guard.attempts != before + 1,
                 "network guard did not block/record attempt")
        return {"symlink_store_rejected": True, "symlink_input_rejected": True,
                "source_input_unchanged": True, "network_probe_blocked": True,
                "network_probe_attempts": guard.attempts}
    record_check("filesystem_safety_controls", c_filesystem_safety)

    def c_scope_freeze():
        _fail_if(protocol.get("protocol_id") != "geocities.w5.partitioned-scale-synthetic-demonstration", "protocol id")
        _fail_if(protocol.get("protocol_version") != "1.2", "protocol version mismatch")
        _fail_if(protocol.get("status") != "frozen-before-evaluation", "protocol not frozen")
        _fail_if(protocol.get("synthetic_only") is not True, "synthetic_only flag")
        _fail_if(protocol.get("seed") != "geocities-w5-geo62.1-2027-01-02", "seed mismatch")
        _fail_if(hash_json(protocol) != fixture_manifest.get("protocol_canonical_sha256"),
                 "protocol/fixture manifest hash mismatch")
        _fail_if(sha256_bytes((fixtures_dir / "golden" / "golden-records.jsonl").read_bytes())
                 != fixture_manifest["golden_fixture"]["sha256"], "golden fixture hash mismatch")
        _fail_if(sha256_bytes((fixtures_dir / "golden-vectors.json").read_bytes())
                 != fixture_manifest["golden_vectors"]["sha256"], "golden vectors hash mismatch")
        return {"protocol_canonical_sha256": hash_json(protocol),
                "fixture_manifest_sha256": sha256_bytes(
                    (fixtures_dir / "fixtures-manifest.json").read_bytes())}
    record_check("scope_and_freeze_controls", c_scope_freeze)

    result = {
        "schema": "geocities.w5.controls", "version": "1.0",
        "result": "PASS" if all(checks.values()) else "FAIL",
        "checks": checks,
        "details": details,
        "failures": failures,
        "fault_summary": fault_summary,
        "limitations": [
            "Controls run on the small invented golden fixture; not real data.",
            "Application-level fault injection does not prove physical power-loss durability.",
            "Removal-graph cycles cannot be constructed from honestly content-derived immutable record IDs; the independent verifier retains cycle detection for malformed/tampered stores.",
        ],
    }
    Path(output_path).write_bytes(canonical_line(result))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--fixtures", required=True)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    guard = install_from_env("w5-controls")
    try:
        result = run_controls(args.protocol, args.fixtures, args.work_dir, args.output)
        print(canonical_line({
            "result": result["result"],
            "checks": result["checks"],
            "fault_summary": {"tested": result["fault_summary"]["tested"],
                              "failed": result["fault_summary"]["failed"]},
            "network_attempts": guard.attempts,
        }).decode(), end="")
        return 0 if result["result"] == "PASS" else 1
    except (OSError, ControlError, W5FixtureError, KeyError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
