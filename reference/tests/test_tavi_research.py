import subprocess
import sys
import unittest
from pathlib import Path


class TaviResearchTests(unittest.TestCase):
    def test_published_language_and_comparison(self):
        root = Path(__file__).resolve().parents[2]
        subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "research/tavi", "-p", "test_language.py"],
            cwd=root, check=True,
        )
