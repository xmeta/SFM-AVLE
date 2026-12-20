import unittest
from itertools import product

from research.lojban_tavi import integrated as panel


class IntegratedPanel(unittest.TestCase):
    def test_totals(self):
        data = panel.report()
        self.assertEqual(data["totals"], [9228, 46692, 164980])
        self.assertEqual(data["control"], [6560, 21584, 21584])
        self.assertAlmostEqual(data["balanced"], 0.4509044469)
        self.assertAlmostEqual(data["without"]["property"], 0.6550405385)
        self.assertEqual(sorted(data["differences"][2].values()), [2, 2, 4, 4, 6, 6])
        self.assertEqual(sorted(data["differences"][3].values()), [156, 156, 174, 174, 258, 258])

    def test_direction_and_binding(self):
        for bits in product((False, True), repeat=9):
            r = [bits[i:i+3] for i in (0, 3, 6)]
            self.assertEqual(panel.gold(r), {
                "AE_xy": all(any(r[x][y] for y in range(3)) for x in range(3)),
                "EA_xy": any(all(r[x][y] for x in range(3)) for y in range(3)),
                "AE_yx": all(any(r[y][x] for y in range(3)) for x in range(3)),
                "EA_yx": any(all(r[y][x] for x in range(3)) for y in range(3)),
            })
        for text in ("da broda de", "ro da se broda ro de", "ro da broda de extra",
                     "ro da broda da", "ro da  broda de"):
            with self.assertRaises(ValueError):
                panel.parse_lojban(text)
