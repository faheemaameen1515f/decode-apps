"""Run every T1 test and print a short timing."""

from __future__ import annotations

import os
import sys
import time
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
TESTS = os.path.join(ROOT, "tests")
if TESTS not in sys.path:
    sys.path.insert(0, TESTS)


def main():
    loader = unittest.TestLoader()
    suite = loader.discover(TESTS, pattern="test_*.py")
    start = time.perf_counter()
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    elapsed = time.perf_counter() - start
    print("elapsed_seconds", round(elapsed, 4))
    print("tests", result.testsRun, "failures", len(result.failures), "errors", len(result.errors))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
