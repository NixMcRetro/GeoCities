#!/usr/bin/env python3
"""Owner-operated GEO49 persistent recovery installation entry point."""
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from geocities_rebuild.geo49.install import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
