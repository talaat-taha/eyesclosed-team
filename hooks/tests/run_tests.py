#!/usr/bin/env python3
"""Run every test in this folder with the standard library. Exit 0 only when all pass."""
import os
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True  # before any import of ours
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"  # and for every Python the tests start
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
suite = unittest.defaultTestLoader.discover(str(here), pattern="test_*.py")
res = unittest.TextTestRunner(verbosity=1).run(suite)
sys.exit(0 if res.wasSuccessful() else 1)
