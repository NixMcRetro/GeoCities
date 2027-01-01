#!/usr/bin/env python3
"""GEO49 unprivileged migration planning/copy/verification entry point."""
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from geocities_rebuild.geo49.migration import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
