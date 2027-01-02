"""W5.1 synthetic demonstration orchestrator and resource measurement.

Standard-library only. Runs fixture preparation, store/disclosure/verifier
roles as serialized child processes, measures aggregate process memory and
disk amplification, and compares two independent pinned runs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from geocities_rebuild.w5_fixtures import (
    PARTITION_KEY_MODES, SCENARIOS, canonical_line, hash_json, strict_json_loads,
    W5FixtureError,
)
from geocities_rebuild.w5_netguard import install_from_env

RUN_RESULTS_SCHEMA = "geocities.w5.run-results"
RUN_RESULTS_VERSION = "1.0"
DET_FILES_SCHEMA = "geocities.w5.deterministic-files"
DET_FILES_VERSION = "1.0"
COMPARISON_SCHEMA = "geocities.w5.two-run-comparison"
COMPARISON_VERSION = "1.0"
NEEDED_CORPORA = ["uniform30", "uniform120", "skew120", "mixed120", "update20"]


class W5DemoError(RuntimeError):
    pass


def _file_sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1 << 20):
            hasher.update(chunk)
    return hasher.hexdigest()


def _tree_bytes(root: Path, *, allow_symlinks_in=()):
    if not root.exists():
        return 0
    total = 0
    allowed = tuple(Path(p) for p in allow_symlinks_in)
    for item in root.rglob("*"):
        if item.is_symlink():
            if any(item == prefix or prefix in item.parents for prefix in allowed):
                continue
            raise W5DemoError("symlink_in_workspace:" + str(item))
        if item.is_file():
            total += item.stat().st_size
    return total


def _tree_inventory(root: Path):
    entries = []
    for item in sorted(root.rglob("*")):
        if item.is_symlink():
            raise W5DemoError("symlink_in_store:" + str(item))
        if item.is_file():
            entries.append((item.relative_to(root).as_posix(), item))
    return entries


def _thermal_max_millidegrees():
    values = []
    thermal = Path("/sys/class/thermal")
    if thermal.is_dir():
        for item in sorted(thermal.glob("thermal_zone*/temp")):
            try:
                values.append(int(item.read_text().strip()))
            except (OSError, ValueError):
                pass
    return max(values) if values else None


def _disk_free(path: Path):
    target = path
    while not target.exists():
        target = target.parent
    return shutil.disk_usage(target).free


def _check_host_guards(protocol: dict, output: Path, stage: str, *,
                       fixture_total_ms: int = 0, core_total_ms: int = 0,
                       evaluation_start_ns: int | None = None):
    limits = protocol["resource_limits"]
    free = _disk_free(output)
    if free < limits["disk_free_floor_bytes_min"]:
        raise W5DemoError(f"disk_free_floor_stop:{stage}:{free}")
    temp = _thermal_max_millidegrees()
    if temp is not None and temp >= limits["thermal_stop_millidegrees_c"]:
        raise W5DemoError(f"thermal_stop:{stage}:{temp}")
    workspace = _tree_bytes(output)
    if workspace > limits["workspace_persistent_bytes_max"]:
        raise W5DemoError(f"workspace_cap_stop:{stage}:{workspace}")
    if fixture_total_ms > limits["cumulative_fixture_preparation_seconds_max"] * 1000:
        raise W5DemoError("fixture_prep_wall_stop")
    if core_total_ms > limits["cumulative_core_wall_seconds_max"] * 1000:
        raise W5DemoError("core_wall_stop")
    if evaluation_start_ns is not None:
        elapsed = (time.monotonic_ns() - evaluation_start_ns) // 1_000_000
        if elapsed > limits["cumulative_total_evaluation_seconds_max"] * 1000:
            raise W5DemoError("total_evaluation_wall_stop")
    return {"disk_free_bytes": free, "thermal_max_millidegrees_c": temp,
            "workspace_bytes": workspace}


def run_child(name: str, command: list, cwd: Path, env: dict,
              stdout_path: Path, stderr_path: Path, timeout_s: float):
    start = time.monotonic_ns()
    stdout_path.parent.mkdir(parents=True, exist_ok=True)
    stderr_path.parent.mkdir(parents=True, exist_ok=True)
    with stdout_path.open("wb") as out_stream, stderr_path.open("wb") as err_stream:
        proc = subprocess.Popen(
            command, cwd=str(cwd), env=env, stdout=out_stream, stderr=err_stream)
        deadline = time.monotonic() + timeout_s
        status = None
        rusage = None
        while True:
            pid, status, ru = os.wait4(proc.pid, os.WNOHANG)
            if pid == proc.pid:
                rusage = ru
                break
            if time.monotonic() > deadline:
                try:
                    os.kill(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                pid, status, ru = os.wait4(proc.pid, 0)
                rusage = ru
                proc.returncode = -9
                raise W5DemoError(f"role_timeout:{name}")
            time.sleep(0.01)
        proc.returncode = os.waitstatus_to_exitcode(status)
    end = time.monotonic_ns()
    if rusage is None:
        rusage = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {
        "name": name,
        "returncode": proc.returncode,
        "wall_ms": max(1, (end - start + 500_000) // 1_000_000),
        "peak_rss_kib": int(rusage.ru_maxrss),
        "stdout_hash": _file_sha256(stdout_path),
        "stderr_hash": _file_sha256(stderr_path),
    }
    if proc.returncode != 0:
        stderr = stderr_path.read_text(encoding="utf-8", errors="replace")[-1000:]
        stdout = stdout_path.read_text(encoding="utf-8", errors="replace")[-500:]
        raise W5DemoError(f"role_failed:{name}:{proc.returncode}:{stderr}:{stdout}")
    return result


def _persistent_breakdown(store: Path):
    breakdown = {
        "segments": 0, "manifests_and_generations": 0, "index": 0,
        "disclosure_public": 0, "disclosure_private": 0, "other": 0,
    }
    for rel, path in _tree_inventory(store):
        size = path.stat().st_size
        if rel.startswith("segment-sets/"):
            breakdown["segments"] += size
        elif rel.startswith("generations/") or rel in ("current.json",):
            breakdown["manifests_and_generations"] += size
        elif rel.startswith("index.sqlite"):
            breakdown["index"] += size
        elif rel.startswith("disclosure-public/"):
            breakdown["disclosure_public"] += size
        elif rel.startswith("private/"):
            breakdown["disclosure_private"] += size
        else:
            breakdown["other"] += size
    breakdown["total"] = sum(breakdown.values())
    return breakdown


def _deterministic_store_manifest(store: Path):
    entries = []
    for rel, path in _tree_inventory(store):
        if rel == "index.sqlite" or rel.startswith("index.sqlite") or rel == ".w5-write.lock":
            continue
        # Stream file hashing in bounded chunks. Reading whole disclosure
        # files into the orchestrator would inflate its own peak RSS and the
        # pre-exec memory inherited by later child processes.
        file_hasher = hashlib.sha256()
        size = 0
        with path.open("rb") as stream:
            while chunk := stream.read(1 << 20):
                file_hasher.update(chunk)
                size += len(chunk)
        entries.append({"path": rel, "bytes": size, "sha256": file_hasher.hexdigest()})
    hasher = hashlib.sha256()
    for entry in entries:
        hasher.update(entry["path"].encode("utf-8") + b"\n" + entry["sha256"].encode("ascii") + b"\n")
    return {"entries": entries, "root_sha256": hasher.hexdigest()}


def _fixture_manifest_check(fixtures_dir: Path, protocol: dict):
    path = fixtures_dir / "fixtures-manifest.json"
    raw = path.read_bytes()
    manifest = strict_json_loads(raw)
    if manifest.get("schema") != "geocities.w5.fixtures" or manifest.get("version") != "1.0":
        raise W5DemoError("invalid_fixture_manifest_schema")
    if manifest.get("protocol_canonical_sha256") != hash_json(protocol):
        raise W5DemoError("fixture_manifest_protocol_hash_mismatch")
    golden = manifest.get("golden_fixture", {})
    gpath = fixtures_dir / golden.get("path", "")
    if not gpath.is_file():
        raise W5DemoError("golden_fixture_missing")
    graw = gpath.read_bytes()
    if len(graw) != golden.get("bytes") or hashlib.sha256(graw).hexdigest() != golden.get("sha256"):
        raise W5DemoError("golden_fixture_hash_mismatch")
    vec = manifest.get("golden_vectors", {})
    vpath = fixtures_dir / vec.get("path", "")
    if not vpath.is_file() or hashlib.sha256(vpath.read_bytes()).hexdigest() != vec.get("sha256"):
        raise W5DemoError("golden_vectors_hash_mismatch")
    return manifest


def _run_ephemeral_child(name, module, args, cwd, env, base_dir, timeout=300):
    return run_child(name, [sys.executable, "-m", module] + [str(a) for a in args],
                     cwd, env, base_dir / f"{name}.stdout", base_dir / f"{name}.stderr", timeout)


def run_demonstration(protocol_path, fixtures_dir, output_dir, controls_module="geocities_rebuild.w5_controls"):
    protocol_source = Path(protocol_path).resolve()
    fixtures_source = Path(fixtures_dir).resolve()
    output = Path(output_dir).resolve()
    repo_root = Path(__file__).resolve().parent.parent
    if output == repo_root or repo_root in output.parents:
        raise W5DemoError("output_inside_repository")
    if output.exists() and any(output.iterdir()):
        raise W5DemoError("output_directory_not_empty")
    output.mkdir(parents=True, exist_ok=True)
    if _disk_free(output) < 10 * 1024**3:
        raise W5DemoError("disk_free_before_below_minimum")
    protocol_raw = protocol_source.read_bytes()
    protocol = strict_json_loads(protocol_raw)
    if protocol.get("protocol_id") != "geocities.w5.partitioned-scale-synthetic-demonstration":
        raise W5DemoError("unsupported_protocol")
    if protocol.get("status") != "frozen-before-evaluation":
        raise W5DemoError("protocol_not_frozen")
    fixture_manifest = _fixture_manifest_check(fixtures_source, protocol)
    env = os.environ.copy()
    for key in list(env):
        if key.startswith("W5_TRUTH") or key.startswith("W5_HIDDEN"):
            env.pop(key)
    network_log = output / "network-attempts.jsonl"
    network_log.write_bytes(b"")
    env["W5_NETWORK_LOG"] = str(network_log)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    limits = protocol["resource_limits"]
    evaluation_start_ns = time.monotonic_ns()

    # Fixture preparation phase (serial).
    inputs_dir = output / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    fixture_results = {}
    fixture_total_ms = 0
    for corpus in NEEDED_CORPORA:
        expected = fixture_manifest["corpora"].get(corpus)
        if expected is None:
            raise W5DemoError("fixture_manifest_missing_corpus:" + corpus)
        out_file = inputs_dir / f"{corpus}.jsonl"
        result = _run_ephemeral_child(
            "fixture-" + corpus, "geocities_rebuild.w5_fixtures",
            ["generate", "--protocol", protocol_source, "--corpus", corpus,
             "--output", out_file], repo_root, env, output / "receipts/fixtures",
            timeout=300)
        fixture_total_ms += result["wall_ms"]
        child_stdout = (output / "receipts/fixtures" / f"fixture-{corpus}.stdout").read_bytes()
        generated = strict_json_loads(child_stdout)
        if (generated["record_count"] != expected["records"]
                or generated["bytes"] != expected["bytes"]
                or generated["sha256"] != expected["sha256"]):
            raise W5DemoError("generated_corpus_hash_mismatch:" + corpus)
        fixture_results[corpus] = {**result, "result": generated}
        _check_host_guards(protocol, output, "fixture-" + corpus,
                           fixture_total_ms=fixture_total_ms,
                           evaluation_start_ns=evaluation_start_ns)

    scenarios_result = {}
    scenario_dirs = []
    prior_persistent = {}
    role_metrics_all = {}
    scenario_start_all = time.monotonic_ns()
    core_total_ms = 0

    for scenario_name in ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9", "S10"]:
        scenario_spec = protocol["scenarios"][scenario_name]
        if scenario_name == "S10":
            base_corpus = scenario_spec["corpus"]
            update_corpus = scenario_spec["incremental_corpus"]
            partition_count = scenario_spec["partitions"]
            input_files = [inputs_dir / f"{base_corpus}.jsonl", inputs_dir / f"{update_corpus}.jsonl"]
            input_bytes = sum(p.stat().st_size for p in input_files)
        else:
            corpus = scenario_spec["corpus"]
            partition_count = scenario_spec["partitions"]
            input_files = [inputs_dir / f"{corpus}.jsonl"]
            input_bytes = input_files[0].stat().st_size
        scenario_grid = time.monotonic_ns()
        scenario_dir = output / "scenarios" / scenario_name
        scenario_dir.mkdir(parents=True, exist_ok=True)
        scenario_dirs.append(scenario_dir)
        store_dir = scenario_dir / "store"
        env_scn = dict(env)
        roles = []
        build_receipts = []
        scenario_max_scratch = 0
        scenario_max_child_rss = 0

        def role(name, module, args, timeout, receipt_dir=None):
            nonlocal scenario_max_child_rss
            rec_dir = receipt_dir or (scenario_dir / "receipts")
            r = _run_ephemeral_child(name, module, args, repo_root, env_scn, rec_dir, timeout=timeout)
            roles.append({k: r[k] for k in ("name", "returncode", "wall_ms", "peak_rss_kib", "stdout_hash", "stderr_hash")})
            scenario_max_child_rss = max(scenario_max_child_rss, r["peak_rss_kib"])
            role_metrics_all.setdefault(scenario_name, []).append(r)
            return r, rec_dir / f"{name}.stdout"

        # Base build (and append for S10).
        r, stdout_path = role(
            "build-base", "geocities_rebuild.w5_store",
            ["build", "--protocol", protocol_source, "--store", store_dir,
             "--input", input_files[0], "--partitions", partition_count], 600)
        build_base = strict_json_loads(stdout_path.read_bytes())
        build_receipts.append(build_base)
        scenario_max_scratch = max(scenario_max_scratch, build_base["scratch_peak_bytes"])
        if build_base.get("network_attempts") != 0:
            raise W5DemoError("network_attempts_in_build")
        base_store_bytes = _tree_bytes(store_dir)
        base_segment_hashes = {
            s["path"]: s["sha256"] for s in build_base["segments"]
        }
        if scenario_name == "S10":
            prior_persistent[scenario_name] = base_store_bytes
            r, stdout_path = role(
                "build-append", "geocities_rebuild.w5_store",
                ["build", "--protocol", protocol_source, "--store", store_dir,
                 "--input", input_files[1], "--partitions", partition_count, "--append"], 600)
            build_append = strict_json_loads(stdout_path.read_bytes())
            build_receipts.append(build_append)
            scenario_max_scratch = max(scenario_max_scratch, build_append["scratch_peak_bytes"])
            if build_append.get("parent_generation_id") != build_base["generation_id"]:
                raise W5DemoError("s10_parent_generation_mismatch")
            if build_append.get("network_attempts") != 0:
                raise W5DemoError("network_attempts_in_append")
            for rel_path, sha in base_segment_hashes.items():
                p = store_dir / rel_path
                if not p.is_file() or p.is_symlink() or _file_sha256(p) != sha:
                    raise W5DemoError("s10_base_segment_changed:" + rel_path)
            final_build_receipt = build_append
        else:
            final_build_receipt = build_base

        # Disclosure.
        scope_label = protocol["disclosure"]["scenario_scope_labels"][scenario_name]
        public_dir = store_dir / "disclosure-public"
        audit_dir = store_dir / "private" / "disclosure-audit"
        r, stdout_path = role(
            "disclose", "geocities_rebuild.w5_store",
            ["disclose", "--protocol", protocol_source, "--store", store_dir,
             "--scope-label", scope_label, "--public-output", public_dir,
             "--audit-output", audit_dir], 600)
        disclosure_receipt = strict_json_loads(stdout_path.read_bytes())
        scenario_max_scratch = max(scenario_max_scratch, disclosure_receipt["scratch_peak_bytes"])
        if disclosure_receipt.get("network_attempts") != 0:
            raise W5DemoError("network_attempts_in_disclosure")

        # Independent verifier.
        verify_scratch = scenario_dir / "verify-scratch"
        verify_scratch.mkdir(mode=0o700, exist_ok=True)
        verification_path = scenario_dir / "verification.json"
        metrics_path = scenario_dir / "verification-metrics.json"
        r, stdout_path = role(
            "verify", "geocities_rebuild.w5_verifier",
            ["verify-store", "--protocol", protocol_source, "--store", store_dir,
             "--disclosure-public", public_dir, "--disclosure-audit", audit_dir,
             "--scratch", verify_scratch, "--output", verification_path,
             "--metrics-output", metrics_path], 600)
        verification = strict_json_loads(verification_path.read_bytes())
        verify_metrics = strict_json_loads(metrics_path.read_bytes())
        if verification.get("result") != "PASS":
            raise W5DemoError("verifier_failed:" + scenario_name + ":" + str(verification.get("failures")))
        if verify_metrics.get("network_attempts") != 0:
            raise W5DemoError("network_attempts_in_verifier")
        scenario_max_scratch = max(scenario_max_scratch, verify_metrics["scratch_peak_bytes"])
        shutil.rmtree(verify_scratch, ignore_errors=True)

        # Index rebuild verification on S3 (scale) and S10 (append generation).
        index_rebuild_result = None
        if scenario_name in ("S3", "S10"):
            r, stdout_path = role(
                "rebuild-index", "geocities_rebuild.w5_store",
                ["rebuild-index", "--protocol", protocol_source, "--store", store_dir], 600)
            index_rebuild_result = strict_json_loads(stdout_path.read_bytes())
            scenario_max_scratch = max(scenario_max_scratch, index_rebuild_result["scratch_peak_bytes"])
            if (index_rebuild_result["index_logical_root_sha256"]
                    != verification["recomputed"]["index_logical_root_sha256"]):
                raise W5DemoError("index_rebuild_root_changed:" + scenario_name)
            # Re-verify store after rebuild on S3 only to bound runtime.
            if scenario_name == "S3":
                verify2_path = scenario_dir / "verification-after-rebuild.json"
                metrics2_path = scenario_dir / "verification-after-rebuild-metrics.json"
                verify_scratch2 = scenario_dir / "verify-scratch-2"
                verify_scratch2.mkdir(mode=0o700, exist_ok=True)
                r, stdout_path = role(
                    "verify-after-rebuild", "geocities_rebuild.w5_verifier",
                    ["verify-store", "--protocol", protocol_source, "--store", store_dir,
                     "--disclosure-public", public_dir, "--disclosure-audit", audit_dir,
                     "--scratch", verify_scratch2, "--output", verify2_path,
                     "--metrics-output", metrics2_path], 600)
                verify2 = strict_json_loads(verify2_path.read_bytes())
                if verify2.get("result") != "PASS":
                    raise W5DemoError("verify_after_rebuild_failed")
                metrics2 = strict_json_loads(metrics2_path.read_bytes())
                scenario_max_scratch = max(scenario_max_scratch, metrics2["scratch_peak_bytes"])
                shutil.rmtree(verify_scratch2, ignore_errors=True)

        # S10 independent from-scratch rebuild control.
        incremental_control = None
        if scenario_name == "S10":
            rebuild_dir = scenario_dir / "rebuild-store"
            r, stdout_path = role(
                "rebuild-from-scratch", "geocities_rebuild.w5_store",
                ["build", "--protocol", protocol_source, "--store", rebuild_dir,
                 "--input", input_files[0], "--input", input_files[1],
                 "--partitions", partition_count], 600)
            rebuild_receipt = strict_json_loads(stdout_path.read_bytes())
            scenario_max_scratch = max(scenario_max_scratch, rebuild_receipt["scratch_peak_bytes"])
            rebuild_verify_path = scenario_dir / "rebuild-verification.json"
            rebuild_metrics_path = scenario_dir / "rebuild-verification-metrics.json"
            rebuild_scratch = scenario_dir / "rebuild-verify-scratch"
            rebuild_scratch.mkdir(mode=0o700, exist_ok=True)
            r, stdout_path = role(
                "verify-rebuild-from-scratch", "geocities_rebuild.w5_verifier",
                ["verify-store", "--protocol", protocol_source, "--store", rebuild_dir,
                 "--scratch", rebuild_scratch, "--output", rebuild_verify_path,
                 "--metrics-output", rebuild_metrics_path], 600)
            rebuild_verify = strict_json_loads(rebuild_verify_path.read_bytes())
            if rebuild_verify.get("result") != "PASS":
                raise W5DemoError("rebuild_from_scratch_verifier_failed")
            rebuild_metrics = strict_json_loads(rebuild_metrics_path.read_bytes())
            scenario_max_scratch = max(scenario_max_scratch, rebuild_metrics["scratch_peak_bytes"])
            shutil.rmtree(rebuild_scratch, ignore_errors=True)
            counts_match = all(rebuild_receipt["counts"][k] == verification["recomputed"][k]
                               for k in ("record_count", "edge_count", "reference_edge_count",
                                         "removal_edge_count", "active_count", "superseded_count",
                                         "retracted_count"))
            if (rebuild_receipt["roots"]["logical_record_root_sha256"]
                    != verification["recomputed"]["logical_record_root_sha256"]
                    or rebuild_receipt["roots"]["global_edge_root_sha256"]
                    != verification["recomputed"]["global_edge_root_sha256"]
                    or not counts_match):
                raise W5DemoError("s10_incremental_rebuild_roots_mismatch")
            incremental_control = {
                "rebuild_generation_id": rebuild_receipt["generation_id"],
                "rebuild_record_count": rebuild_receipt["record_count"],
                "logical_root_equal": True,
                "global_edge_root_equal": True,
                "counts_equal": True,
                "rebuild_verifier_roots_equal": (
                    rebuild_verify["recomputed"]["logical_record_root_sha256"]
                    == verification["recomputed"]["logical_record_root_sha256"]),
            }
            if not incremental_control["rebuild_verifier_roots_equal"]:
                raise W5DemoError("s10_rebuild_verifier_root_mismatch")

        # Scenario totals and deterministic inventory.
        persistent_breakdown = _persistent_breakdown(store_dir)
        persistent_bytes = persistent_breakdown["total"]
        prior_bytes = prior_persistent.get(scenario_name, 0)
        total_peak = input_bytes + max(prior_bytes + scenario_max_scratch, persistent_bytes)
        det_manifest = _deterministic_store_manifest(store_dir)
        (scenario_dir / "deterministic-store-files.json").write_bytes(canonical_line(det_manifest))
        scenario_wall_ms = (time.monotonic_ns() - scenario_grid) // 1_000_000
        core_total_ms += scenario_wall_ms
        scenario_record = {
            "scenario": scenario_name,
            "corpus": scenario_spec.get("corpus"),
            "incremental_corpus": scenario_spec.get("incremental_corpus"),
            "partition_count": partition_count,
            "scope_label": scope_label,
            "input_corpora": (["uniform120", "update20"] if scenario_name == "S10"
                              else [scenario_spec["corpus"]]),
            "input_hashes": [
                {"path": Path(p).name,
                 "sha256": _file_sha256(Path(p)),
                 "bytes": Path(p).stat().st_size}
                for p in input_files],
            "input_bytes": input_bytes,
            "generation_id": final_build_receipt["generation_id"],
            "parent_generation_id": final_build_receipt.get("parent_generation_id"),
            "generation_number": final_build_receipt.get("generation_number"),
            "roots": verification["recomputed"],
            "counts": {k: verification["recomputed"][k] for k in (
                "record_count", "edge_count", "reference_edge_count",
                "removal_edge_count", "active_count", "superseded_count",
                "retracted_count")},
            "disclosure": {
                "scope_id": disclosure_receipt["scope_id"],
                "public_record_count": disclosure_receipt["public_record_count"],
                "public_record_root_sha256": disclosure_receipt["public_record_root_sha256"],
                "public_id_registry_sha256": disclosure_receipt["public_id_registry_sha256"],
                "mapping_count": disclosure_receipt["mapping_count"],
                "mapping_root_sha256": disclosure_receipt["mapping_root_sha256"],
            },
            "verification_result": verification["result"],
            "verification_checks": verification["checks"],
            "index_rebuild": index_rebuild_result,
            "incremental_control": incremental_control,
            "deterministic_root_sha256": det_manifest["root_sha256"],
            "deterministic_file_count": len(det_manifest["entries"]),
            "persistent_bytes": persistent_breakdown,
            "scratch_peak_bytes": scenario_max_scratch,
            "prior_persistent_bytes": prior_bytes,
            "total_peak_disk_bytes": total_peak,
            "max_child_peak_rss_kib": scenario_max_child_rss,
            "scenario_wall_ms": scenario_wall_ms,
            "roles": roles,
        }
        scenario_record["budget_checks"] = {
            "persistent_x_input_ok": persistent_bytes * 10000 <= input_bytes * 25000,
            "scratch_x_input_ok": scenario_max_scratch * 10000 <= input_bytes * 20000,
            "total_peak_x_input_ok": total_peak * 10000 <= input_bytes * 40000,
            "wall_ok": scenario_wall_ms <= (300000 if scenario_name in ("S1", "S2", "S3", "S4") else 600000),
        }
        scenarios_result[scenario_name] = scenario_record
        guards = _check_host_guards(
            protocol, output, scenario_name, fixture_total_ms=fixture_total_ms,
            core_total_ms=core_total_ms, evaluation_start_ns=evaluation_start_ns)
        scenarios_result[scenario_name]["host_guards"] = guards

    # Controls suite (separate child process, synthetic golden fixture only).
    controls_output = output / "controls.json"
    controls_dir = output / "controls"
    controls_dir.mkdir(parents=True, exist_ok=True)
    controls_result = _run_ephemeral_child(
        "controls", controls_module,
        ["--protocol", protocol_source, "--fixtures", fixtures_source,
         "--work-dir", controls_dir, "--output", controls_output],
        repo_root, env, output / "receipts/controls", timeout=300)
    controls_data = strict_json_loads(controls_output.read_bytes())
    if controls_result["wall_ms"] > limits["test_suite_seconds_max"] * 1000:
        raise W5DemoError("controls_suite_wall_stop")
    core_total_ms += controls_result["wall_ms"]  # counted in evaluation total, not scenario core

    # Aggregate process memory measurement.
    orchestrator_peak_rss_kib = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    for name, rec in scenarios_result.items():
        rec["aggregate_peak_rss_kib"] = orchestrator_peak_rss_kib + rec["max_child_peak_rss_kib"]
        rec["memory_ok"] = rec["aggregate_peak_rss_kib"] <= protocol["memory_measurement"]["max_aggregate_peak_rss_kib"]
    memory_growth = []
    memory_pass = True
    for small, large in protocol["memory_measurement"]["growth_pairs"]:
        p30 = scenarios_result[small]["aggregate_peak_rss_kib"]
        p120 = scenarios_result[large]["aggregate_peak_rss_kib"]
        delta = p120 - p30
        allowed = max(32768, (p30 + 3) // 4)
        ok = delta <= allowed
        memory_pass = memory_pass and ok
        memory_growth.append({
            "small_scenario": small, "large_scenario": large,
            "peak_small_kib": p30, "peak_large_kib": p120,
            "delta_kib": delta, "allowed_delta_kib": allowed, "pass": ok})

    # Root determinism across layouts.
    root_checks = {
        "S1_S4_logical_root_equal": len({scenarios_result[s]["roots"]["logical_record_root_sha256"] for s in ("S1", "S2", "S3", "S4")}) == 1,
        "S1_S4_edge_root_equal": len({scenarios_result[s]["roots"]["global_edge_root_sha256"] for s in ("S1", "S2", "S3", "S4")}) == 1,
        "S5_S7_logical_root_equal": len({scenarios_result[s]["roots"]["logical_record_root_sha256"] for s in ("S5", "S6", "S7")}) == 1,
        "S5_S7_edge_root_equal": len({scenarios_result[s]["roots"]["global_edge_root_sha256"] for s in ("S5", "S6", "S7")}) == 1,
        "S1_S4_layout_roots_differ": len({scenarios_result[s]["roots"]["layout_root_sha256"] for s in ("S1", "S2", "S3", "S4")}) == 4,
        "S5_S7_layout_roots_differ": len({scenarios_result[s]["roots"]["layout_root_sha256"] for s in ("S5", "S6", "S7")}) == 3,
    }
    network_attempts = 0
    if network_log.exists():
        network_attempts = len(network_log.read_bytes().splitlines())
    storage_pass = all(
        all(rec["budget_checks"].values()) for rec in scenarios_result.values())
    memory_pass = memory_pass and all(rec["memory_ok"] for rec in scenarios_result.values())
    controls_ok = controls_data.get("result") == "PASS"
    role_network_zero = all(
        r.get("returncode") == 0 for rec in scenarios_result.values() for r in rec["roles"])

    acceptance = {
        "W5-AC1": {
            "pass": root_checks["S1_S4_logical_root_equal"] and root_checks["S1_S4_edge_root_equal"] and root_checks["S5_S7_logical_root_equal"] and root_checks["S5_S7_edge_root_equal"] and controls_data.get("checks", {}).get("shuffled_input_root_equal", False),
            "evidence": root_checks,
        },
        "W5-AC2": {"pass": memory_pass, "evidence": {
            "aggregate_formula": protocol["memory_measurement"]["aggregate_formula"],
            "orchestrator_peak_rss_kib": orchestrator_peak_rss_kib,
            "growth_pairs": memory_growth,
            "max_aggregate_peak_rss_kib": max(r["aggregate_peak_rss_kib"] for r in scenarios_result.values()),
        }},
        "W5-AC3": {"pass": storage_pass, "evidence": {
            "scenarios": {k: v["budget_checks"] for k, v in scenarios_result.items()}}},
        "W5-AC4": {"pass": controls_ok and controls_data.get("checks", {}).get("global_integrity_negative_controls", False) and controls_data.get("checks", {}).get("partition_local_only_trap_demonstrated", False), "evidence": controls_data.get("checks", {})},
        "W5-AC5": {"pass": controls_data.get("checks", {}).get("golden_vectors_pass", False) and controls_data.get("checks", {}).get("streaming_input_rejections", False), "evidence": controls_data.get("checks", {})},
        "W5-AC6": {"pass": (scenarios_result["S10"]["incremental_control"] or {}).get("rebuild_verifier_roots_equal", False) and controls_data.get("checks", {}).get("incremental_and_index_rebuild_controls", False), "evidence": {"S10": scenarios_result["S10"]["incremental_control"], "S3_index_rebuild": scenarios_result["S3"]["index_rebuild"], "controls": controls_data.get("checks", {})}},
        "W5-AC7": {"pass": controls_data.get("checks", {}).get("fault_recovery_controls", False), "evidence": controls_data.get("fault_summary", {})},
        "W5-AC8": {"pass": controls_ok and controls_data.get("checks", {}).get("atomic_publication_fixity_controls", False), "evidence": controls_data.get("checks", {})},
        "W5-AC9": {"pass": controls_data.get("checks", {}).get("privacy_controls", False) and all(r["verification_checks"].get("disclosure_public_and_private_audit") for r in scenarios_result.values()), "evidence": controls_data.get("checks", {})},
        "W5-AC10": {"pass": None, "status": "pending-two-run-compare", "evidence": {"all_verifications_pass": all(r["verification_result"] == "PASS" for r in scenarios_result.values()), "controls_independent_verifier": controls_data.get("checks", {}).get("independent_verifier_controls", False)}},
        "W5-AC11": {"pass": all(r["budget_checks"]["wall_ok"] for r in scenarios_result.values()) and network_attempts == 0 and controls_data.get("checks", {}).get("filesystem_safety_controls", False), "evidence": {"network_attempts": network_attempts, "core_total_ms": core_total_ms, "fixture_total_ms": fixture_total_ms, "max_scenario_wall_ms": max(r["scenario_wall_ms"] for r in scenarios_result.values())}},
        "W5-AC12": {"pass": controls_data.get("checks", {}).get("scope_and_freeze_controls", False), "evidence": {"protocol_canonical_sha256": hash_json(protocol), "fixture_manifest_canonical_sha256": hashlib.sha256(canonical_line(fixture_manifest)).hexdigest()}},
    }
    # Detailed deterministic file manifest across scenarios.
    all_det = {}
    for name, rec in scenarios_result.items():
        det = strict_json_loads((output / "scenarios" / name / "deterministic-store-files.json").read_bytes())
        all_det[name] = det
    det_bundle = {
        "schema": DET_FILES_SCHEMA, "version": DET_FILES_VERSION,
        "protocol_canonical_sha256": hash_json(protocol),
        "fixture_manifest_canonical_sha256": hashlib.sha256(canonical_line(fixture_manifest)).hexdigest(),
        "scenarios": all_det,
    }
    det_bundle_bytes = canonical_line(det_bundle)
    (output / "deterministic-files.json").write_bytes(det_bundle_bytes)
    deterministic_root = hashlib.sha256(det_bundle_bytes).hexdigest()
    result = {
        "schema": RUN_RESULTS_SCHEMA, "version": RUN_RESULTS_VERSION,
        "protocol_id": protocol["protocol_id"],
        "protocol_version": protocol["protocol_version"],
        "protocol_canonical_sha256": hash_json(protocol),
        "protocol_file_sha256": hashlib.sha256(protocol_raw).hexdigest(),
        "fixture_manifest_canonical_sha256": hashlib.sha256(canonical_line(fixture_manifest)).hexdigest(),
        "fixture_generation": fixture_results,
        "fixture_total_wall_ms": fixture_total_ms,
        "scenarios": scenarios_result,
        "controls": controls_data,
        "resources": {
            "orchestrator_peak_rss_kib": orchestrator_peak_rss_kib,
            "core_total_ms": core_total_ms,
            "fixture_total_ms": fixture_total_ms,
            "max_scenario_wall_ms": max(r["scenario_wall_ms"] for r in scenarios_result.values()),
            "network_attempts": network_attempts,
            "workspace_bytes": _tree_bytes(output, allow_symlinks_in=(output / "controls",)),
            "disk_free_bytes_after": _disk_free(output),
            "thermal_max_millidegrees_c": _thermal_max_millidegrees(),
            "deterministic_bundle_sha256": deterministic_root,
            "deterministic_file_count": sum(len(v["entries"]) for v in all_det.values()),
        },
        "root_checks": root_checks,
        "memory_growth": memory_growth,
        "acceptance": acceptance,
        "overall_pass_excluding_two_run_compare": all(v["pass"] is True for k, v in acceptance.items() if k != "W5-AC10"),
        "limitations": [
            "Synthetic invented records only; no real archives, frozen studies or private evidence.",
            "Fault injection and interruption controls simulate application error paths, not physical power-loss durability.",
            "Scoped public IDs and allowlist checks do not eliminate residual public graph correlation risk.",
            "Performance and storage results are bounded synthetic measurements, not full-collection predictions.",
        ],
    }
    (output / "run-results.json").write_bytes(canonical_line(result))
    return result


def compare_runs(run_a, run_b, output_path):
    root_a = Path(run_a).resolve()
    root_b = Path(run_b).resolve()
    res_a_raw = (root_a / "run-results.json").read_bytes()
    res_b_raw = (root_b / "run-results.json").read_bytes()
    res_a = strict_json_loads(res_a_raw)
    res_b = strict_json_loads(res_b_raw)
    det_a_raw = (root_a / "deterministic-files.json").read_bytes()
    det_b_raw = (root_b / "deterministic-files.json").read_bytes()
    det_a = strict_json_loads(det_a_raw)
    det_b = strict_json_loads(det_b_raw)
    identical = det_a_raw == det_b_raw
    scenario_roots_equal = True
    file_checks = []
    for name in sorted(det_a.get("scenarios", {})):
        da = det_a["scenarios"][name]
        db = det_b.get("scenarios", {}).get(name)
        ok = db is not None and da.get("root_sha256") == db.get("root_sha256") and da.get("entries") == db.get("entries")
        file_checks.append({"scenario": name, "root_sha256": da.get("root_sha256"),
                            "identical": ok})
        scenario_roots_equal = scenario_roots_equal and ok
    protocol_equal = (
        res_a.get("protocol_canonical_sha256") == res_b.get("protocol_canonical_sha256")
        and res_a.get("fixture_manifest_canonical_sha256") == res_b.get("fixture_manifest_canonical_sha256")
        and res_a.get("protocol_file_sha256") == res_b.get("protocol_file_sha256"))
    controls_equal = res_a.get("controls", {}).get("result") == res_b.get("controls", {}).get("result") == "PASS"
    result_identical = identical and scenario_roots_equal and protocol_equal and controls_equal
    comparison = {
        "schema": COMPARISON_SCHEMA, "version": COMPARISON_VERSION,
        "protocol_canonical_sha256": res_a.get("protocol_canonical_sha256"),
        "fixture_manifest_canonical_sha256": res_a.get("fixture_manifest_canonical_sha256"),
        "deterministic_files_run_a_sha256": hashlib.sha256(det_a_raw).hexdigest(),
        "deterministic_files_run_b_sha256": hashlib.sha256(det_b_raw).hexdigest(),
        "det_bundle_equal": identical,
        "protocol_and_fixture_identity_equal": protocol_equal,
        "controls_equal": controls_equal,
        "scenario_file_checks": file_checks,
        "scenario_deterministic_file_count": sum(
            len(v["entries"]) for v in det_a.get("scenarios", {}).values()),
        "two_runs_byte_identical": result_identical,
        "W5-AC10_reproducibility_pass": result_identical,
        "result": "PASS" if result_identical else "FAIL",
        "excluded_from_comparison": [
            "wall_ms", "peak_rss_kib", "scratch_peak_bytes", "persistent_bytes",
            "index.sqlite binary cache (logical index root is compared in verifier receipts)",
            "resource telemetry and temp paths",
        ],
    }
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(canonical_line(comparison))
    return comparison


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--protocol", required=True)
    run.add_argument("--fixtures", required=True)
    run.add_argument("--output", required=True)
    cmp = sub.add_parser("compare")
    cmp.add_argument("--run-a", required=True)
    cmp.add_argument("--run-b", required=True)
    cmp.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    guard = install_from_env("w5-orchestrator")
    try:
        if args.command == "run":
            result = run_demonstration(args.protocol, args.fixtures, args.output)
            summary = {
                "result": "PASS" if result["overall_pass_excluding_two_run_compare"] else "FAIL",
                "overall_pass_excluding_two_run_compare": result["overall_pass_excluding_two_run_compare"],
                "acceptance": {k: v["pass"] for k, v in result["acceptance"].items()},
                "resources": result["resources"],
            }
            print(canonical_line(summary).decode(), end="")
            return 0 if result["overall_pass_excluding_two_run_compare"] else 1
        comparison = compare_runs(args.run_a, args.run_b, args.output)
        print(canonical_line(comparison).decode(), end="")
        return 0 if comparison["result"] == "PASS" else 1
    except (OSError, W5DemoError, W5FixtureError, KeyError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
