#!/usr/bin/env python3
"""Isolated synthetic OpenCode interruption/session-persistence qualification.

Uses a brand-new temporary HOME/XDG/DB/port and a synthetic random
OPENCODE_PASSWORD. It never reads or reuses the live user's config, service
files, database, password or port, and creates no model prompts/tool calls.
Supports a fake binary for offline CI orchestration tests.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request


class QualificationError(Exception):
    pass


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def isolated_env(root):
    root = Path(root)
    env = {
        "HOME": str(root / "home"),
        "XDG_CONFIG_HOME": str(root / "xdg-config"),
        "XDG_DATA_HOME": str(root / "xdg-data"),
        "XDG_STATE_HOME": str(root / "xdg-state"),
        "XDG_CACHE_HOME": str(root / "xdg-cache"),
        "TMPDIR": str(root / "tmp"),
        "OPENCODE_DB": str(root / "xdg-data/opencode/opencode.db"),
        "OPENCODE_PASSWORD": secrets.token_hex(24),
        "PATH": "/usr/bin:/bin",
        "NO_PROXY": "127.0.0.1,localhost",
        "no_proxy": "127.0.0.1,localhost",
        "LC_ALL": "C.UTF-8",
        "LANG": "C.UTF-8",
    }
    for key in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
                "XDG_CACHE_HOME", "TMPDIR"):
        Path(env[key]).mkdir(parents=True, exist_ok=True, mode=0o700)
    (root / "project").mkdir(parents=True, exist_ok=True, mode=0o700)
    return env


def _validate_isolation(root, env):
    root_path = Path(root).resolve()
    forbidden = (Path("/home/geocities"), Path("/srv/geocities"))
    for base in forbidden:
        if root_path == base or base in root_path.parents:
            raise QualificationError("Refusing non-isolated work root")
    for key in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
                "XDG_CACHE_HOME", "TMPDIR", "OPENCODE_DB"):
        value = Path(env[key]).resolve()
        if root_path not in value.parents and value != root_path:
            raise QualificationError("Isolated environment path escapes work root")


def api_request(base_url, password, method, path, payload=None, timeout=5):
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(base_url + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
    token = base64.b64encode(("opencode:" + password).encode()).decode()
    request.add_header("Authorization", "Basic " + token)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
            return response.status, json.loads(body.decode()) if body else {}
    except (urllib.error.URLError, ValueError, TimeoutError) as error:
        raise QualificationError(f"API request failed: {method} {path}") from error


def wait_ready(base_url, password, process, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise QualificationError(f"Server exited early with code {process.returncode}")
        try:
            status, info = api_request(base_url, password, "GET", "/api/info", timeout=2)
            if status == 200:
                return info
        except QualificationError:
            time.sleep(0.25)
    raise QualificationError("Server did not become ready")


def start_server(binary, port, env, root, command_mode):
    command = [str(binary), "serve"]
    if command_mode == "service":
        command.append("--service")
    command += ["--hostname", "127.0.0.1", "--port", str(port)]
    return subprocess.Popen(command, cwd=str(Path(root) / "project"), env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def stop_server(process, sig, timeout=30):
    if process.poll() is None:
        process.send_signal(sig)
    try:
        code = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=10)
        raise QualificationError("Server did not stop within timeout")
    stderr = ""
    try:
        stdout, stderr = process.communicate(timeout=2)
    except ValueError:
        pass
    return code, stderr[-500:]


def extract_session_id(payload):
    data = payload.get("data", payload)
    if isinstance(data, dict):
        for key in ("id", "sessionID"):
            if isinstance(data.get(key), str):
                return data[key]
    raise QualificationError("Session creation response lacked id")


def list_sessions(base_url, password):
    status, payload = api_request(base_url, password, "GET", "/api/session")
    if status != 200:
        raise QualificationError("Session list failed")
    data = payload.get("data", payload)
    if isinstance(data, list):
        return {item.get("id") for item in data if isinstance(item, dict)}
    if isinstance(data, dict) and isinstance(data.get("sessions"), list):
        return {item.get("id") for item in data["sessions"] if isinstance(item, dict)}
    raise QualificationError("Unexpected session list response")


def run_qualification(binary, work_root=None, command_mode="service", keep=False):
    if not os.path.isfile(binary) or not os.access(binary, os.X_OK):
        raise QualificationError("OpenCode binary missing or not executable")
    temporary_parent = "/tmp/opencode" if Path("/tmp/opencode").is_dir() else None
    root = Path(work_root) if work_root else Path(tempfile.mkdtemp(
        prefix="geo49-opencode-isolated-", dir=temporary_parent))
    if work_root and root.exists() and any(root.iterdir()):
        raise QualificationError("Work root must be new or empty")
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    os.chmod(root, 0o700)
    env = isolated_env(root)
    _validate_isolation(root, env)
    password = env["OPENCODE_PASSWORD"]
    version = subprocess.run([str(binary), "--version"], env=env, capture_output=True,
                             text=True, check=False)
    if version.returncode != 0:
        raise QualificationError("Binary version check failed")
    port = free_port()
    base_url = f"http://127.0.0.1:{port}"
    report = dict(result="PASS", work_root=str(root), command_mode=command_mode,
                  version=version.stdout.strip(), port=port,
                  isolated_paths_verified=True,
                  model_or_tool_operations=0,
                  graceful_restart=False, crash_restart=False,
                  session_persisted_after_graceful=False,
                  session_persisted_after_crash=False)
    process = None
    try:
        process = start_server(binary, port, env, root, command_mode)
        info = wait_ready(base_url, password, process)
        report["server_info_version"] = info.get("version") if isinstance(info, dict) else None
        status, created = api_request(base_url, password, "POST", "/api/session",
                                      {"title": "GEO49 isolated persistence probe"})
        if status != 200:
            raise QualificationError("Session creation failed")
        session_id = extract_session_id(created)
        if session_id not in list_sessions(base_url, password):
            raise QualificationError("Created session not listed")
        code, _stderr = stop_server(process, signal.SIGTERM)
        report["graceful_exit_code"] = code
        process = None
        # Restart same isolated state and verify durable session remains.
        process = start_server(binary, port, env, root, command_mode)
        wait_ready(base_url, password, process)
        if session_id not in list_sessions(base_url, password):
            raise QualificationError("Session did not persist after graceful restart")
        report["graceful_restart"] = True
        report["session_persisted_after_graceful"] = True
        # Crash (SIGKILL) and restart; session data must remain durable.
        code, _stderr = stop_server(process, signal.SIGKILL)
        report["crash_exit_code"] = code
        process = None
        process = start_server(binary, port, env, root, command_mode)
        wait_ready(base_url, password, process)
        if session_id not in list_sessions(base_url, password):
            raise QualificationError("Session did not persist after crash restart")
        report["crash_restart"] = True
        report["session_persisted_after_crash"] = True
        code, _stderr = stop_server(process, signal.SIGTERM)
        report["final_exit_code"] = code
        process = None
        return report
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
        if not keep:
            shutil.rmtree(root, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", default="/home/geocities/.opencode/bin/opencode")
    parser.add_argument("--work-root")
    parser.add_argument("--command-mode", choices=("service", "standalone"), default="service")
    parser.add_argument("--keep", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = run_qualification(Path(args.binary).resolve(), args.work_root,
                                   args.command_mode, keep=args.keep)
    except QualificationError as error:
        print("GEO49_OPENCODE_ISOLATED_FAIL " + str(error), file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2) if args.json else "GEO49_OPENCODE_ISOLATED_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
