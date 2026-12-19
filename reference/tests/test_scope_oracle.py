"""Tests for quantifier-scope discriminating minimal-pair world oracle."""
import unittest

from research.tavi import scope_oracle as oracle


class ScopeOracleTest(unittest.TestCase):
    def test_exhaustive_separation_counts(self):
        # In 2-individual worlds, only relation bits (4..7) affect AE/EA.
        # Out of 16 relation matrices, exactly 2 separate AE_xy vs EA_xy:
        # identity (1001) and anti-diagonal (0110) -> 2 * 16 = 32 / 256 worlds.
        sep_xy = oracle.separating_worlds(("AE_xy", "EA_xy"))
        sep_yx = oracle.separating_worlds(("AE_yx", "EA_yx"))
        self.assertEqual(len(sep_xy), 32)
        self.assertEqual(len(sep_yx), 32)
        self.assertEqual(sorted({w >> 4 for w in sep_xy}), [0b0110, 0b1001])
        self.assertEqual(sorted({w >> 4 for w in sep_yx}), [0b0110, 0b1001])

    def test_canonical_panel_discriminates_all_pairs(self):
        panel = oracle.canonical_minimal_panel()
        self.assertEqual(len(panel), 5)
        self.assertTrue(oracle.is_fully_discriminating(panel))
        self.assertEqual(oracle.non_identifiable_pairs(panel), ())

    def test_bijection_alone_is_insufficient_for_direction(self):
        # Identity + anti-diagonal separate AE vs EA, but NOT xy vs yx!
        bijections = (0b1001 << 4, 0b0110 << 4)
        self.assertFalse(oracle.is_fully_discriminating(bijections))
        bad = oracle.non_identifiable_pairs(bijections)
        self.assertIn(("AE_xy", "AE_yx"), bad)
        self.assertIn(("EA_xy", "EA_yx"), bad)

    def test_empty_world_fails_all_separations(self):
        self.assertFalse(oracle.is_fully_discriminating((0,)))
        self.assertEqual(len(oracle.non_identifiable_pairs((0,))), 6)


if __name__ == "__main__":
    unittest.main()
