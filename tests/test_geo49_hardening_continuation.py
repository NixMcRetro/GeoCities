"""GEO49.1 synthetic OpenCode interruption qualification harness tests."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "geo49_opencode_isolated_test", REPO / "deploy/geo49/opencode_isolated_test.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

FAKE_SERVER = r'''#!/usr/bin/python3
import json
import os
from pathlib import Path
import signal
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

if "--version" in sys.argv:
    print("fake-opencode 2.7.0-synthetic")
    raise SystemExit(0)
port = int(sys.argv[sys.argv.index("--port") + 1])
state = Path(os.environ["XDG_DATA_HOME"]) / "sessions.json"
sessions = json.loads(state.read_text()) if state.exists() else []

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def reply(self, payload):
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.path == "/api/info":
            self.reply({"version": "fake-2.7.0", "pid": os.getpid()})
        elif self.path == "/api/session":
            self.reply({"data": sessions})
        else:
            self.send_error(404)
    def do_POST(self):
        if self.path != "/api/session":
            self.send_error(404); return
        length = int(self.headers.get("Content-Length", "0"))
        request = json.loads(self.rfile.read(length) or b"{}")
        item = {"id": "sess-" + str(len(sessions) + 1), "title": request.get("title")}
        sessions.append(item)
        state.write_text(json.dumps(sessions))
        self.reply({"data": item})

server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
def stop(signum, frame):
    threading.Thread(target=server.shutdown, daemon=True).start()
signal.signal(signal.SIGTERM, stop)
try:
    server.serve_forever()
finally:
    server.server_close()
'''


class Geo49HardeningContinuationTests(unittest.TestCase):
    def test_isolated_harness_graceful_and_crash_session_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            binary = base / "fake-opencode"
            binary.write_text(FAKE_SERVER)
            os.chmod(binary, 0o755)
            work_root = base / "isolated"
            report = MODULE.run_qualification(binary, work_root=str(work_root),
                                              command_mode="standalone")
            self.assertEqual(report["result"], "PASS")
            self.assertTrue(report["isolated_paths_verified"])
            self.assertEqual(report["model_or_tool_operations"], 0)
            self.assertTrue(report["graceful_restart"])
            self.assertTrue(report["session_persisted_after_graceful"])
            self.assertTrue(report["crash_restart"])
            self.assertTrue(report["session_persisted_after_crash"])

    def test_isolation_guard_rejects_live_or_escaped_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env = MODULE.isolated_env(base / "root")
            with self.assertRaises(MODULE.QualificationError):
                MODULE._validate_isolation("/home/geocities/geocities-would-not-be-isolated", env)
            escaped = dict(env)
            escaped["OPENCODE_DB"] = "/home/geocities/opencode.db"
            with self.assertRaises(MODULE.QualificationError):
                MODULE._validate_isolation(base / "root", escaped)


if __name__ == "__main__":
    unittest.main()
