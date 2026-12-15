"""Partition unittest discovery into exhaustive, disjoint CI fixture groups.

Local full unittest discovery remains unchanged. Every scale job independently
discovers the scale module; new methods default to the other shard. Broad
compatibility checks the same partition against complete discovery.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import unittest

SCALE_MODULE = "test_catalogue_scale"
SCALE_SHARDS = {
    "near-ceiling": "test_incremental_publication_near_ceiling",
    "dense": "test_incremental_publication_dense_capacity",
    "expanded": "test_incremental_publication_expanded_capacity",
    "larger": "test_incremental_publication_larger_capacity",
}
GROUPS = ("non-scale", *SCALE_SHARDS, "other")


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def partition(tests):
    groups = {name: [] for name in GROUPS}
    ids = Counter(test.id() for test in tests)
    if any(count != 1 for count in ids.values()):
        raise ValueError("Duplicate discovered test identities")
    named = {f"{SCALE_MODULE}.CatalogueScaleTest.{method}": shard
             for shard, method in SCALE_SHARDS.items()}
    missing = set(named) - set(ids)
    if missing:
        raise ValueError(f"Required scale tests missing: {sorted(missing)}")
    for test in tests:
        identity = test.id()
        group = (named.get(identity, "other")
                 if identity.startswith(SCALE_MODULE + ".") else "non-scale")
        groups[group].append(test)
    if not groups["other"]:
        raise ValueError("Other scale shard unexpectedly empty")
    if Counter(test.id() for group in groups.values() for test in group) != ids:
        raise ValueError("Incomplete or overlapping CI fixture partition")
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=GROUPS)
    parser.add_argument("--list", action="store_true", help="Print partition without running tests")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root))
    loader = unittest.TestLoader()
    pattern = "test*.py" if args.group == "non-scale" else "test_catalogue_scale.py"
    tests = list(flatten(loader.discover(str(root / "tests"), pattern=pattern)))
    if loader.errors:
        raise RuntimeError("Test discovery errors:\n" + "\n".join(loader.errors))
    groups = partition(tests)
    selected = groups[args.group]
    if not selected:
        raise ValueError("Empty CI fixture group")
    if args.group != "non-scale" and groups["non-scale"]:
        raise ValueError("Unexpected non-scale tests in scale-only discovery")
    print("CI_FIXTURE_PARTITION " + json.dumps({
        "discovery_pattern": pattern, "group": args.group,
        "counts": {name: len(group) for name, group in groups.items()},
        "selected": [test.id() for test in selected],
    }, sort_keys=True), flush=True)
    if args.list:
        return 0
    result = unittest.TextTestRunner(verbosity=2, durations=20).run(unittest.TestSuite(selected))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
