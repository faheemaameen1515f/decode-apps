"""Hard-case tests for the UI monkey demo."""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from run_demo import main


class TestMonkey(unittest.TestCase):
    def test_demo_finds_at_least_22(self):
        code = main()
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
