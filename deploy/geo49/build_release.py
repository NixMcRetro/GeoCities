#!/usr/bin/env python3
"""Build or check the versioned GEO49 release candidate package."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from geocities_rebuild.geo49.install import GEO49_VERSION, verify_package_manifest  # noqa: E402

PACKAGE_NAME = f"geo49-{GEO49_VERSION}"
DOCS = (
    "GEO49-RECOVERY-AND-MIGRATION.md",
    "GEO49-OWNER-RUNBOOK.md",
    "GEO49-SECURITY-REVIEW.md",
    "GEO49-TEST-RESULTS.md",
    "GEO49-ACCEPTANCE-CHECKLIST.md",
)

INSTALL_ENTRY = '''#!/usr/bin/python3
"""GEO49 root-staged installer entry; use python3 -I -P -B."""
import os
import sys

sys.dont_write_bytecode = True
_root = os.path.dirname(os.path.realpath(__file__))
_lib = os.path.join(_root, "lib")
_prefixes = (os.path.realpath(sys.base_prefix), os.path.realpath(sys.prefix),
             "/usr/lib", "/usr/local/lib")
_safe = []
for _item in sys.path:
    if not _item:
        continue
    _real = os.path.realpath(_item)
    if _real == _lib or any(_real == _prefix or _real.startswith(_prefix.rstrip("/") + "/")
                            for _prefix in _prefixes):
        if _real not in _safe:
            _safe.append(_real)
sys.path[:] = [_lib] + [_item for _item in _safe if _item != _lib]
import geo49_install  # noqa: E402
if __name__ == "__main__":
    raise SystemExit(geo49_install.main())
'''

MIGRATE_ENTRY = INSTALL_ENTRY.replace("geo49_install", "geo49_migration")


def build_files():
    files = {}
    files["VERSION"] = (GEO49_VERSION + "\n").encode()
    files["install.py"] = INSTALL_ENTRY.encode()
    files["migrate.py"] = MIGRATE_ENTRY.encode()
    modules = {
        "lib/geo49_mounts.py": REPO / "geocities_rebuild/geo49/mounts.py",
        "lib/geo49_preflight.py": REPO / "geocities_rebuild/geo49/preflight.py",
        "lib/geo49_install.py": REPO / "geocities_rebuild/geo49/install.py",
        "lib/geo49_migration.py": REPO / "geocities_rebuild/geo49/migration.py",
        "systemd/geocities-research-mounts.service.in":
            REPO / "deploy/geo49/systemd/geocities-research-mounts.service.in",
        "systemd/geocities-opencode.service.in":
            REPO / "deploy/geo49/systemd/geocities-opencode.service.in",
        "tools/opencode_isolated_test.py":
            REPO / "deploy/geo49/opencode_isolated_test.py",
    }
    for relative, source in modules.items():
        files[relative] = source.read_bytes()
    for name in DOCS:
        source = REPO / "docs" / name
        if not source.is_file():
            raise SystemExit(f"Missing release documentation: {name}")
        files[f"docs/{name}"] = source.read_bytes()
    return files


def render_manifest(files):
    lines = []
    for relative in sorted(files):
        lines.append(f"{hashlib.sha256(files[relative]).hexdigest()}  {relative}")
    return ("\n".join(lines) + "\n").encode(), {relative: hashlib.sha256(data).hexdigest()
                                                for relative, data in files.items()}


def build(output_root, check=False):
    files = build_files()
    manifest_bytes, hashes = render_manifest(files)
    package = output_root / PACKAGE_NAME
    if check:
        if not package.is_dir():
            raise SystemExit("Release package missing")
        actual = verify_package_manifest(package)
        if actual["files"] != hashes:
            raise SystemExit("Release package differs from canonical sources")
        external = output_root / f"{PACKAGE_NAME}.sha256"
        expected = f"{hashlib.sha256(manifest_bytes).hexdigest()}  MANIFEST.sha256\n"
        if not external.is_file() or external.read_text(encoding="utf-8") != expected:
            raise SystemExit("Release manifest hash file mismatch")
        print(f"GEO49_RELEASE_CHECK_PASS {PACKAGE_NAME} "
              f"manifest={hashlib.sha256(manifest_bytes).hexdigest()} files={len(files)}")
        return
    if package.exists():
        shutil.rmtree(package)
    package.mkdir(parents=True)
    for relative, data in files.items():
        target = package / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        os.chmod(target, 0o755 if relative in ("install.py", "migrate.py") else 0o644)
    manifest = package / "MANIFEST.sha256"
    manifest.write_bytes(manifest_bytes)
    os.chmod(manifest, 0o644)
    external = output_root / f"{PACKAGE_NAME}.sha256"
    external.write_text(
        f"{hashlib.sha256(manifest_bytes).hexdigest()}  MANIFEST.sha256\n", encoding="utf-8")
    os.chmod(external, 0o644)
    verify_package_manifest(package)
    print(f"GEO49_RELEASE_BUILT {PACKAGE_NAME} files={len(files)} "
          f"manifest={hashlib.sha256(manifest_bytes).hexdigest()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path,
                        default=REPO / "deploy/geo49/release")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    build(args.output_root.resolve(), check=args.check)


if __name__ == "__main__":
    main()
