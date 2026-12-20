import unittest

from research.lojban_tavi import number_compare, number_explore, number_fragment as loj
from research.tavi import number_split as split


class NumberComparison(unittest.TestCase):
    def test_frozen_panel(self):
        result = number_compare.compare()
        for name, expected in (("tavi", (11688, 23376)), ("lojban", (16240, 43000))):
            groups = result[name].values()
            self.assertEqual(sum(row["common"] for row in groups), 2664)
            self.assertEqual(sum(row["cases"] for row in groups), 2664)
            self.assertEqual(tuple(sum(row[k] for row in groups)
                                   for k in ("syllables", "bytes")), expected)

    def test_lojban(self):
        for text, tree, length in (("pamu", 15, 2), ("pa fe'i re", ("/", 1, 2), 4),
                                   ("li pa na du li re", ("!=", 1, 2), 6),
                                   ("li pa dubjavme'a li re", ("<=", 1, 2), 8),
                                   ("su'ezi da broda", None, 0),
                                   ("su'ore da broda", ("min", 2), 6),
                                   ("xo da broda", ("size",), 4)):
            if tree is None:
                with self.assertRaises(ValueError):
                    loj.decode(text)
                continue
            self.assertEqual(loj.decode(text), tree)
            self.assertEqual(loj.encode(tree), text)
            self.assertEqual(loj.syllables(text), length)
        for text in ("nopa", "paxa", "li pa du re", "pa  su'i re", "li pa", "pa du re"):
            with self.assertRaises(ValueError):
                loj.decode(text)

    def test_candidate(self):
        rows, forms = number_explore.explore()
        self.assertEqual(len(forms), 2664)
        self.assertEqual(sum(row["syllables"] for row in rows.values()), 11048)
        for n in range(4096):
            self.assertEqual(split.decode(split.literal(n)), n)
        limit = 6 * (2**128 - 1)
        self.assertEqual(split.decode(split.literal(limit - 1)), limit - 1)
        with self.assertRaises(ValueError):
            split.literal(limit)
        for text in ("ba", "bagiha", "gagi", "laga", "gu" * 129):
            with self.assertRaises(ValueError):
                split.decode(text)
