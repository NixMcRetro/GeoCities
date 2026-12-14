"""Run the existing large synthetic replay fixture in a fresh interpreter."""
from pathlib import Path
import sys
import unittest

# The script directory is tests/; explicitly locate the repository package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_international_pilot import InternationalPilotTest


if __name__ == "__main__":
    # The private method is intentionally not discovered a second time.
    suite = unittest.TestSuite([
        InternationalPilotTest("_large_missing_report_http_acceptance")
    ])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
