"""Compare typed references with independent Binding frames across Tier 0."""
import unittest
from itertools import product


class ChainTransfer(unittest.TestCase):
    def test_ordered_root_pairs(self):
        from research.tavi.concepts import binding, chain, join, scope

        self.assertEqual(len(binding.ROOTS), 16)
        clause = scope.Clause("all_rows", "some_cols", "reported", "yes")
        queries = (join.Join(clause, clause, "separate", "and"),)
        axes = ((15, 0), (3,), (9,))
        for first, second in product(binding.ROOTS.values(), repeat=2):
            with self.subTest(first=first["id"], second=second["id"]):
                statements = tuple(
                    (root["id"], axes[:root["arity"]], queries,
                     [[scope.Cell(value, None, False)], [scope.Cell(True, None, False)]])
                    for root, value in ((first, True), (second, False))
                )
                expected = tuple(binding.unpack(binding.pack(*s)) for s in statements)
                # IDs match by position. Types must match, roles may change.
                mask = sum(1 << i for i, (a, b) in enumerate(zip(first["args"], second["args"]))
                           if a["type"] == b["type"])
                packed = chain.pack(statements)
                self.assertEqual(packed[2][6:8], binding.CV[mask])
                self.assertEqual(chain.unpack(packed), expected)

    def test_cost_comparison(self):
        from research.tavi.concepts import binding, chain, join, scope

        for rows, cols, expected in ((2, 1, (2, 37, 217, 539, -2)),
                                     (3, 4, (59, 30, 136, 230, -178))):
            table = [[scope.Cell(None, True, False)] * cols for _ in range(rows)]
            axes = (range(rows), range(cols), (9,))
            items = [(r["id"], axes[:r["arity"]], [join.unpack("mamirani")], table)
                     for r in binding.ROOTS.values() if cols == 1 or r["arity"] != 1]
            deltas = []
            for pair in product(items, repeat=2):
                base = sum(len(binding.pack(*s)) for s in pair)
                delta = sum(map(len, chain.pack(pair))) - base
                self.assertEqual(sum(map(len, chain.choose(pair)[1])), base + min(delta, 0))
                deltas.append(delta // 2)
            self.assertEqual((sum(d < 0 for d in deltas), deltas.count(0),
                              sum(d > 0 for d in deltas), sum(deltas),
                              sum(min(d, 0) for d in deltas)), expected)
