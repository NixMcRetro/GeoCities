"""Orchestrator for the W4 dependency-free synthetic demonstration.

Runs producer, simulated reviewer, scorer and independent verifier as separate
subprocess roles with procedural input separation. Hidden synthetic truth is
generated only after the producer and reviewer subprocesses have completed and
is passed only to the scorer and independent verifier.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

from geocities_rebuild.w4_fixtures import (
    canonical_bytes,
    canonical_line,
    hidden_truth_from_generation,
    load_protocol,
    load_public_fixtures,
    sha256_bytes,
    strict_json_loads,
    write_hidden_truth_split,
)
from geocities_rebuild.w4_netguard import install_from_env


ROLE_BOUNDARIES = {
    "schema": "geocities.w4.synthetic.role-boundaries",
    "version": "1.0",
    "isolation": "procedural-subprocess-input-separation-not-os-sandbox",
    "truth_generation_timing": "after-producer-and-review-subprocesses-completed",
    "network_guard": "in-process-standard-library-socket-monkeypatch-not-firewall",
    "roles": {
        "producer": {
            "hidden_truth_input": False,
            "review_input": False,
            "public_packets_input": True,
        },
        "review": {
            "hidden_truth_input": False,
            "automated_suggestion_exposed": False,
            "public_packets_input": True,
            "human_actual": False,
        },
        "scorer": {
            "hidden_truth_input": True,
            "human_review_input": False,
            "model_used": False,
        },
        "verifier": {
            "hidden_truth_input": True,
            "imports_w4_decision_modules": False,
            "human_input": False,
        },
    },
}
DETERMINISTIC_FILES = (
    "decisions.jsonl",
    "evaluation.json",
    "review-summary.json",
    "reviews.jsonl",
    "role-boundaries.json",
    "role-receipt-producer.json",
    "role-receipt-review.json",
    "role-receipt-scorer.json",
    "selection.json",
    "verifier.json",
)
MANIFEST_SCHEMA = "geocities.w4.synthetic.deterministic-manifest"
MANIFEST_VERSION = "1.0"
RESOURCE_SCHEMA = "geocities.w4.synthetic.resource-report"
RESOURCE_VERSION = "1.0"
ACCEPTANCE_SCHEMA = "geocities.w4.synthetic.acceptance"
ACCEPTANCE_VERSION = "1.0"
COMPARISON_SCHEMA = "geocities.w4.synthetic.two-run-comparison"
COMPARISON_VERSION = "1.0"


def _elapsed_ms(start_ns: int, end_ns: int) -> int:
    return max(1, (end_ns - start_ns + 500_000) // 1_000_000)


def _run_role(repo_root: Path, module: str, args: list, env: dict) -> int:
    command = [sys.executable, "-m", module] + [str(item) for item in args]
    completed = subprocess.run(
        command, cwd=str(repo_root), env=env, capture_output=True, text=True)
    if completed.returncode != 0:
        raise RuntimeError(
            f"W4 role {module} failed ({completed.returncode}): "
            + completed.stderr.strip())
    return completed.returncode


def _count_log_lines(path: Path) -> int:
    if not path.is_file() or path.is_symlink():
        return -1
    data = path.read_bytes()
    if not data:
        return 0
    return len(data.splitlines())


def _directory_bytes(root: Path) -> int:
    total = 0
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Symlink present in W4 run output")
        if path.is_file():
            total += path.stat().st_size
    return total


def _write_canonical(path: Path, value) -> bytes:
    data = canonical_line(value)
    path.write_bytes(data)
    return data


def run_demo(protocol_path, fixtures_dir, output_dir) -> dict:
    repo_root = Path(__file__).resolve().parent.parent
    output = Path(output_dir).resolve()
    if output == repo_root or repo_root in output.parents:
        raise ValueError(
            "W4 run output containing private hidden truth must be outside the Git worktree")
    if output.exists():
        if any(output.iterdir()):
            raise ValueError("W4 run output directory is not empty")
    else:
        output.mkdir(parents=True)
    protocol_source = Path(protocol_path).resolve()
    fixtures_source = Path(fixtures_dir).resolve()
    protocol, protocol_raw, protocol_raw_sha = load_protocol(protocol_source)
    _packets, manifest, manifest_raw_sha = load_public_fixtures(
        fixtures_source, protocol)

    network_log = output / "network-attempts.jsonl"
    network_log.write_bytes(b"")
    env = os.environ.copy()
    for key in list(env):
        if key.startswith("W4_TRUTH") or key.startswith("W4_HIDDEN"):
            env.pop(key)
    env["W4_NETWORK_LOG"] = str(network_log)
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    role_wall_ms = {}
    start_ns = time.monotonic_ns()

    role_start = time.monotonic_ns()
    _run_role(repo_root, "geocities_rebuild.w4_producer", [
        "--protocol", protocol_source,
        "--fixtures", fixtures_source,
        "--output", output,
    ], env)
    role_wall_ms["producer"] = _elapsed_ms(role_start, time.monotonic_ns())

    role_start = time.monotonic_ns()
    _run_role(repo_root, "geocities_rebuild.w4_review", [
        "--protocol", protocol_source,
        "--fixtures", fixtures_source,
        "--decisions", output / "decisions.jsonl",
        "--output", output,
    ], env)
    role_wall_ms["review"] = _elapsed_ms(role_start, time.monotonic_ns())

    # Hidden synthetic truth is generated only after producer and reviewer
    # subprocesses have completed, and only passed to scorer and verifier.
    truth_start = time.monotonic_ns()
    generated_truth = hidden_truth_from_generation(protocol, manifest)
    truth_path = output / "private" / "truth-eval.json"
    truth_sha, truth_bytes = write_hidden_truth_split(
        generated_truth["eval"], truth_path)
    if truth_sha != manifest["splits"]["eval"]["hidden_truth_root_sha256"]:
        raise ValueError("Generated hidden truth does not match fixture manifest")
    role_wall_ms["truth_generation"] = _elapsed_ms(
        truth_start, time.monotonic_ns())

    role_start = time.monotonic_ns()
    _run_role(repo_root, "geocities_rebuild.w4_scorer", [
        "--protocol", protocol_source,
        "--fixtures", fixtures_source,
        "--decisions", output / "decisions.jsonl",
        "--reviews", output / "reviews.jsonl",
        "--selection", output / "selection.json",
        "--review-summary", output / "review-summary.json",
        "--truth", truth_path,
        "--output", output,
    ], env)
    role_wall_ms["scorer"] = _elapsed_ms(role_start, time.monotonic_ns())

    _write_canonical(output / "role-boundaries.json", ROLE_BOUNDARIES)

    role_start = time.monotonic_ns()
    _run_role(repo_root, "geocities_rebuild.w4_verifier", [
        "--protocol", protocol_source,
        "--fixtures", fixtures_source,
        "--run-dir", output,
        "--truth", truth_path,
        "--output", output,
    ], env)
    role_wall_ms["verifier"] = _elapsed_ms(role_start, time.monotonic_ns())

    deterministic_entries = []
    root_hasher = hashlib.sha256()
    for name in DETERMINISTIC_FILES:
        raw = (output / name).read_bytes()
        deterministic_entries.append({
            "name": name,
            "sha256": sha256_bytes(raw),
            "bytes": len(raw),
        })
        root_hasher.update(name.encode("ascii") + b"\n" + raw)
    deterministic_manifest = {
        "schema": MANIFEST_SCHEMA,
        "version": MANIFEST_VERSION,
        "protocol_id": protocol["protocol_id"],
        "protocol_version": protocol["protocol_version"],
        "protocol_file_sha256": protocol_raw_sha,
        "protocol_canonical_sha256": sha256_bytes(canonical_bytes(protocol)),
        "fixture_manifest_sha256": manifest_raw_sha,
        "deterministic_files": deterministic_entries,
        "deterministic_root_sha256": root_hasher.hexdigest(),
        "hidden_truth_root_sha256": manifest["splits"]["eval"][
            "hidden_truth_root_sha256"],
        "excluded_from_determinism": [
            "resource-report.json", "acceptance.json",
            "private/truth-eval.json", "network-attempts.jsonl",
        ],
    }
    deterministic_manifest_raw = _write_canonical(
        output / "deterministic-manifest.json", deterministic_manifest)
    end_ns = time.monotonic_ns()
    wall_ms = _elapsed_ms(start_ns, end_ns)

    self_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    child_rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    peak_rss_kib = max(self_rss, child_rss)
    network_attempts = _count_log_lines(network_log)
    if network_attempts < 0:
        raise ValueError("Network log missing or invalid")

    evaluation = strict_json_loads((output / "evaluation.json").read_bytes())
    verifier = strict_json_loads((output / "verifier.json").read_bytes())
    limits = protocol["resource_limits_n100"]
    wall_limit_ms = limits["wall_seconds_max_per_run"] * 1000
    rss_limit_kib = limits["peak_rss_mib_max_per_run"] * 1024
    artifacts_limit_bytes = limits["persistent_artifacts_mib_max_per_run"] * 1024 * 1024
    network_limit = limits["network_requests_max_per_run"]

    role_wall_ms["total"] = wall_ms
    resource_report = {
        "schema": RESOURCE_SCHEMA,
        "version": RESOURCE_VERSION,
        "protocol_id": protocol["protocol_id"],
        "protocol_version": protocol["protocol_version"],
        "wall_ms": wall_ms,
        "peak_rss_kib": peak_rss_kib,
        "network_attempts": network_attempts,
        "network_log_bytes": network_log.stat().st_size,
        "role_wall_ms": role_wall_ms,
        "persistent_artifacts_bytes": 0,
        "thresholds": {
            "wall_ms_max": wall_limit_ms,
            "peak_rss_kib_max": rss_limit_kib,
            "persistent_artifacts_bytes_max": artifacts_limit_bytes,
            "network_requests_max": network_limit,
        },
        "pass": False,
    }

    def build_acceptance(resource_value: dict) -> dict:
        criteria = {
            "AC1": dict(evaluation["criteria"]["AC1"]),
            "AC2": dict(evaluation["criteria"]["AC2"]),
            "AC3": dict(evaluation["criteria"]["AC3"]),
            "AC4": dict(evaluation["criteria"]["AC4"]),
            "AC5": dict(evaluation["criteria"]["AC5"]),
            "AC6": {
                "wall_ms": resource_value["wall_ms"],
                "wall_ms_max": wall_limit_ms,
                "peak_rss_kib": resource_value["peak_rss_kib"],
                "peak_rss_kib_max": rss_limit_kib,
                "persistent_artifacts_bytes": resource_value[
                    "persistent_artifacts_bytes"],
                "persistent_artifacts_bytes_max": artifacts_limit_bytes,
                "network_attempts": resource_value["network_attempts"],
                "network_requests_max": network_limit,
                "pass": resource_value["pass"],
            },
            "AC7": {
                "independent_verifier_result": verifier["result"],
                "required_result": protocol["acceptance_criteria"][
                    "AC7_independent_verifier_required_result"],
                "pass": verifier["result"] == protocol["acceptance_criteria"][
                    "AC7_independent_verifier_required_result"],
            },
            "AC8": dict(evaluation["criteria"]["AC8"]),
            "AC9": {
                "status": "requires-two-run-compare",
                "pass": None,
                "note": (
                    "Compare deterministic roots of two independently launched "
                    "pinned runs with w4_demo.py compare."),
            },
        }
        single_run_criteria = {
            key: value for key, value in criteria.items() if key != "AC9"}
        return {
            "schema": ACCEPTANCE_SCHEMA,
            "version": ACCEPTANCE_VERSION,
            "protocol_id": protocol["protocol_id"],
            "protocol_version": protocol["protocol_version"],
            "synthetic_only": True,
            "criteria": criteria,
            "optional_model_criteria": {
                "g2_status": protocol["g2_status"],
                "model_used": False,
                "result": "not-applicable-no-model-active",
                "note": (
                    "G2 calibrated-model work remains on HOLD; optional ML "
                    "criteria are reported as inapplicable, not passed."),
            },
            "single_run_criteria_pass": all(
                value["pass"] is True for value in single_run_criteria.values()),
            "limitations": [
                "Synthetic invented data only; no real archive or frozen study data.",
                "Simulated reviewer touches are not measured human time.",
                "Procedural subprocess separation is not OS sandboxing.",
            ],
        }

    deterministic_manifest_sha = sha256_bytes(deterministic_manifest_raw)
    # Fixed-point update so persistent artifact accounting includes telemetry
    # and acceptance files themselves while keeping all values integers.
    previous = None
    for _ in range(20):
        total_bytes = _directory_bytes(output)
        resource_report["persistent_artifacts_bytes"] = total_bytes
        resource_report["pass"] = (
            wall_ms <= wall_limit_ms
            and peak_rss_kib <= rss_limit_kib
            and total_bytes <= artifacts_limit_bytes
            and network_attempts <= network_limit)
        acceptance = build_acceptance(resource_report)
        acceptance["deterministic_manifest_sha256"] = deterministic_manifest_sha
        _write_canonical(output / "resource-report.json", resource_report)
        _write_canonical(output / "acceptance.json", acceptance)
        final_bytes = _directory_bytes(output)
        if final_bytes == total_bytes and previous == final_bytes:
            break
        previous = final_bytes
    else:
        raise RuntimeError("Persistent artifact size accounting did not converge")

    # Final consistency read-back.
    final_resource = strict_json_loads(
        (output / "resource-report.json").read_bytes())
    final_acceptance = strict_json_loads(
        (output / "acceptance.json").read_bytes())
    if final_resource["persistent_artifacts_bytes"] != _directory_bytes(output):
        raise RuntimeError("Final persistent artifact size mismatch")
    if final_acceptance["criteria"]["AC7"]["pass"] is not True:
        raise RuntimeError("Independent verifier did not pass")
    return {
        "output": str(output),
        "deterministic_root_sha256": deterministic_manifest["deterministic_root_sha256"],
        "deterministic_manifest_sha256": deterministic_manifest_sha,
        "verifier_result": verifier["result"],
        "single_run_criteria_pass": final_acceptance["single_run_criteria_pass"],
        "resource_report": final_resource,
    }


def compare_runs(run_a, run_b, output_path) -> dict:
    root_a = Path(run_a).resolve()
    root_b = Path(run_b).resolve()
    manifest_a_raw = (root_a / "deterministic-manifest.json").read_bytes()
    manifest_b_raw = (root_b / "deterministic-manifest.json").read_bytes()
    manifest_a = strict_json_loads(manifest_a_raw)
    manifest_b = strict_json_loads(manifest_b_raw)
    files = []
    all_identical = (
        manifest_a.get("protocol_file_sha256") == manifest_b.get("protocol_file_sha256")
        and manifest_a.get("protocol_canonical_sha256") == manifest_b.get(
            "protocol_canonical_sha256")
        and manifest_a.get("fixture_manifest_sha256") == manifest_b.get(
            "fixture_manifest_sha256")
        and manifest_a.get("hidden_truth_root_sha256") == manifest_b.get(
            "hidden_truth_root_sha256")
        and manifest_a.get("schema") == MANIFEST_SCHEMA
        and manifest_b.get("schema") == MANIFEST_SCHEMA
    )
    entries_a = {item["name"]: item for item in manifest_a.get("deterministic_files", [])}
    entries_b = {item["name"]: item for item in manifest_b.get("deterministic_files", [])}
    names = sorted(set(entries_a) | set(entries_b))
    expected_names = sorted(DETERMINISTIC_FILES)
    if sorted(entries_a) != expected_names or sorted(entries_b) != expected_names:
        all_identical = False
    for name in names:
        path_a = root_a / name
        path_b = root_b / name
        raw_a = path_a.read_bytes() if path_a.is_file() and not path_a.is_symlink() else None
        raw_b = path_b.read_bytes() if path_b.is_file() and not path_b.is_symlink() else None
        sha_a = sha256_bytes(raw_a) if raw_a is not None else None
        sha_b = sha256_bytes(raw_b) if raw_b is not None else None
        identical = (
            raw_a is not None and raw_b is not None and raw_a == raw_b
            and entries_a.get(name, {}).get("sha256") == sha_a
            and entries_b.get(name, {}).get("sha256") == sha_b)
        files.append({
            "name": name,
            "sha256_run_a": sha_a,
            "sha256_run_b": sha_b,
            "identical": identical,
        })
        if not identical:
            all_identical = False
    root_equal = (
        manifest_a.get("deterministic_root_sha256")
        == manifest_b.get("deterministic_root_sha256")
        and manifest_a.get("deterministic_root_sha256") is not None)
    if not root_equal:
        all_identical = False
    comparison = {
        "schema": COMPARISON_SCHEMA,
        "version": COMPARISON_VERSION,
        "run_a_deterministic_manifest_sha256": sha256_bytes(manifest_a_raw),
        "run_b_deterministic_manifest_sha256": sha256_bytes(manifest_b_raw),
        "deterministic_root_run_a": manifest_a.get("deterministic_root_sha256"),
        "deterministic_root_run_b": manifest_b.get("deterministic_root_sha256"),
        "file_count": len(files),
        "files": files,
        "excluded_from_comparison": [
            "resource-report.json",
            "acceptance.json",
            "private/truth-eval.json",
            "network-attempts.jsonl",
        ],
        "two_runs_byte_identical": all_identical,
        "AC9_two_runs_byte_identical": all_identical,
        "result": "PASS" if all_identical else "FAIL",
    }
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(canonical_line(comparison))
    return comparison


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run_parser = sub.add_parser("run", help="Run one isolated synthetic demonstration")
    run_parser.add_argument("--protocol", required=True)
    run_parser.add_argument("--fixtures", required=True)
    run_parser.add_argument("--output", required=True)
    compare_parser = sub.add_parser("compare", help="Compare deterministic roots of two runs")
    compare_parser.add_argument("--run-a", required=True)
    compare_parser.add_argument("--run-b", required=True)
    compare_parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    guard = install_from_env("orchestrator")
    try:
        if args.command == "run":
            result = run_demo(args.protocol, args.fixtures, args.output)
            print(json.dumps(result, indent=2, sort_keys=True))
            return 0
        comparison = compare_runs(args.run_a, args.run_b, args.output)
        print(json.dumps(comparison, indent=2, sort_keys=True))
        return 0 if comparison["result"] == "PASS" else 1
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
