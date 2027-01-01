#!/usr/bin/python3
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
import geo49_migration  # noqa: E402
if __name__ == "__main__":
    raise SystemExit(geo49_migration.main())
