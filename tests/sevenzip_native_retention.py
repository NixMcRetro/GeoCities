"""C4A write-once diagnostic contract bundle, trusted private fixture root only."""
import stat

from sevenzip_budget_record import canonical, sha
from sevenzip_native_contract import Anchor, CAP, CAPS, SCOPE, require, validate
from storage_comparison_trial import put, sync_dir
from storage_decoder_publication_trial import checked_read, fingerprint

MARKER = "complete.json"
MARKER_CAP = 4096
RECEIPT = "receipt.json"


def location(root, anchor):
    require(type(anchor) is Anchor and stat.S_ISDIR(root.lstat().st_mode))
    return root / ("diagnostic-" + anchor.job_id)


def completion(anchor, files):
    return canonical(dict(schema="diagnostic-native-bundle-v1", scope=SCOPE,
                          job_id=anchor.job_id, files={
                              n: dict(bytes=len(b), sha256=sha(b)) for n, b in files.items()}))


def retain(root, anchor, data, artifacts, *, stop=None):
    """Keep completed classified failures too; incomplete writes never reopen."""
    result = validate(data, anchor, artifacts)
    files = {RECEIPT: data} | artifacts
    require(stop is None or stop in files)
    path = location(root, anchor)
    path.mkdir(mode=0o700)
    sync_dir(root)
    for name, raw in files.items():
        put(path/name, raw)
        sync_dir(path)
        if name == stop:
            raise RuntimeError("Synthetic retention interruption")
    put(path/MARKER, completion(anchor, files))
    sync_dir(path)
    sync_dir(root)
    return result


def reopen(root, anchor):
    """Validate exact inventory and re-read after replay; no untrusted namespace claim."""
    try:
        path = location(root, anchor)
        root_id = fingerprint(root.lstat())
        before = path.lstat()
        require(stat.S_ISDIR(before.st_mode))
        path_id = fingerprint(before)
        names = {p.name for p in path.iterdir()}
        require({RECEIPT, MARKER} <= names <= (set(CAPS) | {RECEIPT, MARKER}))
        caps = {RECEIPT: CAP, MARKER: MARKER_CAP} | CAPS
        captured = {n: checked_read(path/n, caps[n]) for n in names}
        files = {n: captured[n][0] for n in names if n != MARKER}
        require(captured[MARKER][0] == completion(anchor, files))
        artifacts = {n: b for n, b in files.items() if n != RECEIPT}
        result = validate(files[RECEIPT], anchor, artifacts)
        require(all(checked_read(path/n, caps[n]) == captured[n] for n in names)
                and {p.name for p in path.iterdir()} == names
                and fingerprint(root.lstat()) == root_id
                and fingerprint(path.lstat()) == path_id)
        return result
    except (OSError, TypeError, KeyError, ValueError, RecursionError) as exc:
        raise ValueError("Invalid retained diagnostic-native contract bundle") from exc
