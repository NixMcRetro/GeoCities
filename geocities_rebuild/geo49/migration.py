"""GEO49 non-destructive storage inventory, copy-planning and verification.

Copy operations are delegated to the maintained upstream rsync utility; this
module adds deterministic SHA-256 manifests, read-only verification, refusal to
copy to same filesystem for independent backups, and staged-copy orchestration.
It never deletes source files and never enables rsync --delete.
"""

import argparse
import hashlib
import json
import os
import stat
import subprocess
import sys
from pathlib import Path


class MigrationError(Exception):
    """Fail-closed migration/verification error."""


RSYNC_BASE = [
    "rsync", "--recursive", "--links", "--perms", "--times", "--group", "--owner",
    "--hard-links", "--acls", "--xattrs", "--numeric-ids", "--one-file-system",
    "--checksum", "--protect-args", "--itemize-changes", "--fsync",
]


def _hash_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def manifest_tree(root):
    """Build a deterministic content+metadata manifest without following links."""
    root_path = Path(root)
    try:
        root_info = os.lstat(root_path)
    except OSError as error:
        raise MigrationError("Cannot stat manifest root") from error
    if stat.S_ISLNK(root_info.st_mode) or not stat.S_ISDIR(root_info.st_mode):
        raise MigrationError("Manifest root must be a real directory")
    entries = []
    stack = [(root_path, b"")]
    while stack:
        current, relative = stack.pop()
        try:
            with os.scandir(current) as iterator:
                children = sorted(list(iterator), key=lambda entry: os.fsencode(entry.name))
        except OSError as error:
            raise MigrationError("Cannot list directory in manifest") from error
        for child in children:
            child_relative = posixpath_join(relative, os.fsencode(child.name))
            child_path = Path(child.path)
            try:
                info = os.lstat(child_path)
            except OSError as error:
                raise MigrationError("Cannot stat entry in manifest") from error
            mode = stat.S_IMODE(info.st_mode)
            record = dict(path_hex=child_relative.hex(), mode=mode,
                          uid=info.st_uid, gid=info.st_gid, mtime_ns=info.st_mtime_ns)
            if stat.S_ISLNK(info.st_mode):
                target = os.readlink(child_path)
                record.update(kind="symlink", size=None, sha256=None,
                              target_hex=os.fsencode(target).hex())
            elif stat.S_ISDIR(info.st_mode):
                record.update(kind="directory", size=None, sha256=None)
                stack.append((child_path, child_relative))
            elif stat.S_ISREG(info.st_mode):
                try:
                    digest = _hash_file(child_path)
                except OSError as error:
                    raise MigrationError("Cannot hash file in manifest") from error
                record.update(kind="file", size=info.st_size, sha256=digest)
            else:
                record.update(kind="special", size=None, sha256=None)
            entries.append(record)
    entries.sort(key=lambda entry: entry["path_hex"])
    return dict(version=1, entries=entries)


def posixpath_join(prefix, name_bytes):
    if not prefix:
        return name_bytes
    return prefix + b"/" + name_bytes


def manifest_summary(manifest):
    counts = {}
    total_bytes = 0
    for entry in manifest["entries"]:
        counts[entry["kind"]] = counts.get(entry["kind"], 0) + 1
        if entry["kind"] == "file":
            total_bytes += entry["size"]
    return dict(entries=len(manifest["entries"]), kinds=counts,
                file_bytes=total_bytes,
                manifest_sha256=hashlib.sha256(
                    json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
                ).hexdigest())


def write_manifest(manifest, path):
    target = Path(path)
    if target.exists() or target.is_symlink():
        raise MigrationError("Refusing to overwrite existing manifest file")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.geo49-tmp-{os.getpid()}")
    try:
        with temporary.open("x", encoding="utf-8") as stream:
            json.dump(manifest, stream, sort_keys=True, separators=(",", ":"))
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, target)
    finally:
        if temporary.exists():
            temporary.unlink()


def read_manifest(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise MigrationError("Cannot read manifest") from error
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("entries"), list):
        raise MigrationError("Invalid manifest structure")
    return data


def compare_manifests(source, destination, *, check_metadata=False, limit=20):
    src = {entry["path_hex"]: entry for entry in source["entries"]}
    dst = {entry["path_hex"]: entry for entry in destination["entries"]}
    missing = sorted(set(src) - set(dst))
    extra = sorted(set(dst) - set(src))
    mismatches = []
    metadata_mismatches = []
    for path_hex in sorted(set(src) & set(dst)):
        left, right = src[path_hex], dst[path_hex]
        fields = ("kind", "size", "sha256", "target_hex")
        if any(left.get(field) != right.get(field) for field in fields):
            mismatches.append(path_hex)
        elif check_metadata and (
                any(left.get(field) != right.get(field)
                    for field in ("mode", "uid", "gid")) or
                left.get("mtime_ns", 0) // 1_000_000_000 !=
                right.get("mtime_ns", 0) // 1_000_000_000):
            metadata_mismatches.append(path_hex)
    passed = not (missing or extra or mismatches or metadata_mismatches)
    return dict(result="PASS" if passed else "FAIL",
                source_entries=len(src), destination_entries=len(dst),
                missing=len(missing), extra=len(extra),
                content_or_type_mismatches=len(mismatches),
                metadata_mismatches=len(metadata_mismatches),
                sample_issues=[dict(category=category, path_hex=value)
                               for category, values in (
                                   ("missing", missing), ("extra", extra),
                                   ("mismatch", mismatches),
                                   ("metadata", metadata_mismatches))
                               for value in values[:limit]])


def verify_trees(source, destination, *, check_metadata=False):
    source_manifest = manifest_tree(source)
    destination_manifest = manifest_tree(destination)
    result = compare_manifests(source_manifest, destination_manifest,
                               check_metadata=check_metadata)
    result["source_manifest"] = manifest_summary(source_manifest)
    result["destination_manifest"] = manifest_summary(destination_manifest)
    return result


def _validate_distinct_paths(source, destination):
    source_path = Path(source)
    destination_path = Path(destination)
    try:
        source_real = source_path.resolve(strict=True)
    except OSError as error:
        raise MigrationError("Source directory missing") from error
    if not source_real.is_dir():
        raise MigrationError("Source must be a directory")
    destination_real = destination_path.resolve(strict=False)
    if destination_path.is_symlink():
        raise MigrationError("Destination must not be a symlink")
    if destination_real == source_real or source_real in destination_real.parents \
            or destination_real in source_real.parents:
        raise MigrationError("Source and destination must not overlap")
    return source_real, destination_path


def rsync_argv(source, destination, *, apply=False, preserve_ownership=True):
    argv = list(RSYNC_BASE)
    if not preserve_ownership:
        for flag in ("--owner", "--group"):
            if flag in argv:
                argv.remove(flag)
    if not apply:
        argv.append("--dry-run")
    argv.extend([str(source).rstrip("/") + "/", str(destination).rstrip("/") + "/"])
    return argv


def copy_tree(source, destination, *, apply=False, resume=False,
              runner=subprocess.run, check_metadata=False, manifest_path=None):
    source_real, destination_path = _validate_distinct_paths(source, destination)
    if destination_path.exists():
        if not destination_path.is_dir():
            raise MigrationError("Destination exists and is not a directory")
        if any(destination_path.iterdir()) and not resume:
            raise MigrationError("Destination is non-empty; use --resume explicitly")
    elif not destination_path.parent.exists():
        raise MigrationError("Destination parent does not exist")
    preserve_ownership = (os.geteuid() == 0)
    argv = rsync_argv(source_real, destination_path, apply=apply,
                      preserve_ownership=preserve_ownership)
    if not apply:
        return dict(result="DRY_RUN", command=argv, source=str(source_real),
                    destination=str(destination_path))
    source_before = manifest_tree(source_real)
    if not destination_path.exists():
        destination_path.mkdir(mode=0o700)
    try:
        completed = runner(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, check=False)
    except OSError as error:
        raise MigrationError("rsync could not be executed") from error
    if completed.returncode != 0:
        raise MigrationError("rsync copy failed: " + completed.stderr.strip()[:300])
    source_after = manifest_tree(source_real)
    if compare_manifests(source_before, source_after, check_metadata=True)["result"] != "PASS":
        raise MigrationError("Source changed during copy")
    destination_manifest = manifest_tree(destination_path)
    verification = compare_manifests(source_before, destination_manifest,
                                     check_metadata=check_metadata)
    if verification["result"] != "PASS":
        verification["result"] = "FAIL"
        return verification
    if manifest_path is not None:
        write_manifest(source_before, manifest_path)
    result = dict(verification)
    result.update(copy_result="PASS", source=str(source_real),
                  destination=str(destination_path),
                  source_manifest=manifest_summary(source_before),
                  destination_manifest=manifest_summary(destination_manifest),
                  command=argv)
    return result


def backup_precheck(source, destination, *, independent_confirmed, stat_func=os.stat):
    if not independent_confirmed:
        raise MigrationError("Independent off-N100 backup location not confirmed")
    source_real, destination_path = _validate_distinct_paths(source, destination)
    source_text = str(source_real)
    destination_text = str(destination_path.resolve(strict=False))
    if source_text == "/srv/geocities" or source_text.startswith("/srv/geocities/"):
        if destination_text == "/srv/geocities" or destination_text.startswith("/srv/geocities/"):
            raise MigrationError("Backup destination must not be inside /srv/geocities")
    try:
        source_device = stat_func(source_real).st_dev
        target_probe = destination_path if destination_path.exists() else destination_path.parent
        target_device = stat_func(target_probe).st_dev
    except OSError as error:
        raise MigrationError("Cannot stat backup locations") from error
    if source_device == target_device:
        raise MigrationError("Backup destination is on the same filesystem/device")
    return source_real, destination_path


def inventory_summary(root):
    """Metadata-only read-only inventory (no hashing and no content output)."""
    root_path = Path(root)
    try:
        info = os.lstat(root_path)
    except OSError as error:
        raise MigrationError("Cannot stat inventory root") from error
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise MigrationError("Inventory root must be a real directory")
    counts = {"directory": 0, "file": 0, "symlink": 0, "special": 0}
    total_bytes = 0
    stack = [root_path]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as iterator:
                children = list(iterator)
        except OSError as error:
            raise MigrationError("Cannot list inventory directory") from error
        for child in children:
            try:
                child_info = os.lstat(child.path)
            except OSError as error:
                raise MigrationError("Cannot stat inventory entry") from error
            if stat.S_ISLNK(child_info.st_mode):
                counts["symlink"] += 1
            elif stat.S_ISDIR(child_info.st_mode):
                counts["directory"] += 1
                stack.append(Path(child.path))
            elif stat.S_ISREG(child_info.st_mode):
                counts["file"] += 1
                total_bytes += child_info.st_size
            else:
                counts["special"] += 1
    return dict(root=str(root_path), entries=sum(counts.values()),
                counts=counts, file_bytes=total_bytes)


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    inv = sub.add_parser("inventory")
    inv.add_argument("root")
    inv.add_argument("--json", action="store_true")
    man = sub.add_parser("manifest")
    man.add_argument("root")
    man.add_argument("--output", required=True)
    ver = sub.add_parser("verify")
    ver.add_argument("source")
    ver.add_argument("destination")
    ver.add_argument("--check-metadata", action="store_true")
    ver.add_argument("--json", action="store_true")
    cp = sub.add_parser("copy")
    cp.add_argument("source")
    cp.add_argument("destination")
    cp.add_argument("--apply", action="store_true")
    cp.add_argument("--resume", action="store_true")
    cp.add_argument("--check-metadata", action="store_true")
    cp.add_argument("--manifest-out")
    cp.add_argument("--json", action="store_true")
    bk = sub.add_parser("backup")
    bk.add_argument("source")
    bk.add_argument("destination")
    bk.add_argument("--independent-off-n100-confirmed", action="store_true")
    bk.add_argument("--apply", action="store_true")
    bk.add_argument("--resume", action="store_true")
    bk.add_argument("--check-metadata", action="store_true")
    bk.add_argument("--manifest-out")
    bk.add_argument("--json", action="store_true")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "inventory":
            result = inventory_summary(args.root)
        elif args.command == "manifest":
            manifest = manifest_tree(args.root)
            write_manifest(manifest, args.output)
            result = dict(result="PASS", **manifest_summary(manifest))
        elif args.command == "verify":
            result = verify_trees(args.source, args.destination,
                                  check_metadata=args.check_metadata)
        elif args.command == "copy":
            result = copy_tree(args.source, args.destination, apply=args.apply,
                               resume=args.resume, check_metadata=args.check_metadata,
                               manifest_path=args.manifest_out)
        else:
            source, destination = backup_precheck(
                args.source, args.destination,
                independent_confirmed=args.independent_off_n100_confirmed)
            if not args.apply and destination.exists() and any(destination.iterdir()) and not args.resume:
                raise MigrationError("Destination is non-empty; use --resume explicitly")
            result = copy_tree(source, destination, apply=args.apply,
                               resume=args.resume, check_metadata=args.check_metadata,
                               manifest_path=args.manifest_out)
            if isinstance(result, dict) and result.get("result") != "DRY_RUN":
                result["independent_off_n100_confirmed"] = True
        if args.json:
            print(json.dumps(result, indent=2, sort_keys=True))
        else:
            if isinstance(result, dict) and "result" in result:
                print("GEO49_" + args.command.upper() + "_" + result["result"])
            else:
                print(json.dumps(result, sort_keys=True))
        return 0 if not isinstance(result, dict) or result.get("result") != "FAIL" else 1
    except (MigrationError, OSError) as error:
        print("GEO49_MIGRATION_FAIL " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
