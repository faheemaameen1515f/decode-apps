"""Run T3 tests."""

from __future__ import annotations

import os
import sys
import time
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.join(ROOT, "tests")
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def main():
    suite = unittest.TestLoader().discover(TESTS, pattern="test_*.py")
    start = time.perf_counter()
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print("elapsed_seconds", round(time.perf_counter() - start, 4))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
