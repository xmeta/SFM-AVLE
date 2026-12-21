import unittest

from research.tavi import repair_cost as rc, stream_cost


class RepairCost(unittest.TestCase):
    def test_capacity_and_compatibility(self):
        states = [rc.compact.from_index(i) for i in range(rc.N)]
        for k in range(16):
            words = [rc.encode(s, k) for s in states]
            self.assertEqual(rc.decode("".join(words), k), states)
            if k == 8:
                self.assertEqual(words, [stream_cost.encode(s, "short") for s in states])

    def test_repair_boundaries(self):
        ranks = rc.sample(8)
        for k in range(16):
            for unit in (1, 10, 100):
                _, _, rejected = rc.replay(ranks, k, unit, (0, 99))
                self.assertEqual(rejected, 1 if unit == 100 else 2)
        for unit, extra in ((1, 6), (10, 51), (100, 231)):
            self.assertEqual(rc.replay(ranks, 8, unit, (99,)), (230, extra, 1))
        self.assertEqual(rc.replay(ranks, 8, 10, ()), (230, 0, 0))
        self.assertEqual(rc.replay(ranks, 8, 10, (0,)), (230, 21, 1))
