"""Regression tests for the GEO51 persistent-service runtime metadata guard."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "geo51_service_guard", REPO / "deploy/geo51/geo51_service_guard.py")
guard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guard)


class Geo51ServiceGuardTests(unittest.TestCase):
    def test_absent_optional_state_metadata_and_unsafe_existing_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            device = os.stat(root).st_dev
            state_file = root / "service.json"
            # Clean shutdown: optional runtime state metadata may be absent.
            self.assertFalse(guard._validate_runtime_file(
                str(state_file), device, required=False))
            with self.assertRaises(guard.GuardError):
                guard._validate_runtime_file(str(state_file), device, required=True)

            state_file.write_text("{}", encoding="utf-8")
            os.chmod(state_file, 0o600)
            self.assertTrue(guard._validate_runtime_file(
                str(state_file), device, required=True))

            # Present metadata must still satisfy mode, type, path and device checks.
            os.chmod(state_file, 0o644)
            with self.assertRaises(guard.GuardError):
                guard._validate_runtime_file(str(state_file), device, required=False)
            os.chmod(state_file, 0o640)
            with self.assertRaises(guard.GuardError):
                guard._validate_runtime_file(str(state_file), device, required=False)
            os.chmod(state_file, 0o600)
            with self.assertRaises(guard.GuardError):
                guard._validate_runtime_file(str(state_file), device + 1, required=False)

            target = root / "target.json"
            target.write_text("{}", encoding="utf-8")
            os.chmod(target, 0o600)
            state_file.unlink()
            state_file.symlink_to(target)
            with self.assertRaises(guard.GuardError):
                guard._validate_runtime_file(str(state_file), device, required=False)
            state_file.unlink()

            state_file.mkdir()
            with self.assertRaises(guard.GuardError):
                guard._validate_runtime_file(str(state_file), device, required=False)
            state_file.rmdir()

            # Required persistent metadata still requires presence.
            with self.assertRaises(guard.GuardError):
                guard._validate_runtime_file(str(state_file), device, required=True)

    def test_full_guard_paths_accept_clean_shutdown_and_reject_unsafe_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            srv = root / "srv"
            srv.mkdir(mode=0o700)
            dirs = []
            for name in ("repo", "opencode/config", "opencode/data", "opencode/state",
                         "opencode/cache", "tmp", "tmp/opencode"):
                path = srv / name
                path.mkdir(parents=True, mode=0o700)
                dirs.append(str(path))
            binary = srv / "opencode-bin"
            binary.write_text("#!/bin/sh\n", encoding="utf-8")
            os.chmod(binary, 0o755)
            config = Path(dirs[1]) / "service.json"
            database = Path(dirs[2]) / "opencode.db"
            state = Path(dirs[3]) / "service.json"
            for path in (config, database):
                path.write_text("{}", encoding="utf-8")
                os.chmod(path, 0o600)
            device = os.stat(srv).st_dev
            optional = str(state)
            with mock.patch.object(guard, "OPENCODE_BIN", str(binary)), \
                 mock.patch.object(guard, "REQUIRED_DIRS", tuple(dirs)), \
                 mock.patch.object(guard, "REQUIRED_FILES", (str(config), str(database))), \
                 mock.patch.object(guard, "OPTIONAL_RUNTIME_FILES", (optional,)):
                # Clean shutdown: absent runtime state metadata is accepted.
                guard._check_paths(device)
                state.write_text("{}", encoding="utf-8")
                os.chmod(state, 0o600)
                guard._check_paths(device)
                os.chmod(state, 0o644)
                with self.assertRaises(guard.GuardError):
                    guard._check_paths(device)
                state.unlink()
                target = srv / "target.json"
                target.write_text("{}", encoding="utf-8")
                os.chmod(target, 0o600)
                state.symlink_to(target)
                with self.assertRaises(guard.GuardError):
                    guard._check_paths(device)
                state.unlink()
                state.mkdir()
                with self.assertRaises(guard.GuardError):
                    guard._check_paths(device)
                state.rmdir()


if __name__ == "__main__":
    unittest.main()
