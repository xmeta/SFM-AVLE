"""Distinguish identification from identification after a known erasure."""
from itertools import combinations, combinations_with_replacement
import unittest

from research.tavi import scope_oracle as oracle


def signatures(w):
    # Row and column bit masks give an independent truth-table calculation.
    r = w >> 4
    return (bool(r & 3 and r & 12), r & 5 == 5 or r & 10 == 10,
            bool(r & 5 and r & 10), r & 3 == 3 or r & 12 == 12)


def robust(rows):
    # Every pair of formula columns must disagree in at least two rows.
    return all(sum(row[a] != row[b] for row in rows) >= 2
               for a, b in combinations(range(4), 2))


class ScopePanels(unittest.TestCase):
    def test_identification(self):
        panel = oracle.minimum_identification_panel()
        self.assertEqual(panel, (144, 48))
        self.assertEqual(list(zip(*map(signatures, panel))),
                         [(1, 0), (0, 0), (1, 1), (0, 1)])
        self.assertTrue(oracle.is_fully_discriminating(panel))
        for w in range(256):
            self.assertEqual(oracle.truth_signature(w), signatures(w))
            self.assertFalse(oracle.is_fully_discriminating((w,)))
        self.assertEqual(sum(oracle.is_fully_discriminating(pair)
                             for pair in combinations(range(256), 2)), 2048)

    def test_anchor_and_one_erasure(self):
        panel = oracle.anchored_redundant_panel()
        self.assertEqual(panel, (0, 144, 96, 48, 80))
        self.assertEqual(panel, oracle.canonical_minimal_panel())
        for remaining in combinations(panel, 4):
            self.assertTrue(oracle.is_fully_discriminating(remaining))
        rows = set(map(signatures, range(256)))
        self.assertEqual(len(rows), 5)
        # Repeated signatures account for distinct worlds with equivalent rows.
        for n in range(4):
            for others in combinations_with_replacement(rows, n):
                self.assertFalse(robust((signatures(0),) + others))
        self.assertTrue(robust(tuple(map(signatures, panel[1:]))))
