"""Check Tier 0 argument order and query transfer against the original cells."""
import json
import unittest
from itertools import product
from pathlib import Path


class BindingTransfer(unittest.TestCase):
    def test_tier0_shapes(self):
        from research.tavi.concepts import binding, context, join, scope

        path = Path(__file__).resolve().parents[2] / "research/tavi/roots/roots_tier0.json"
        roots = json.loads(path.read_text(encoding="utf8"))["roots"]
        self.assertEqual(len(roots), 16)
        self.assertEqual(len({r["id"] for r in roots}), 16)
        left = scope.Clause("all_rows", "some_cols", "reported", "yes")
        right = scope.Clause("all_rows", "some_cols", "permitted", "missing")
        other = scope.Clause("some_cols", "all_rows", "feasible", "no")
        queries = (join.Join(left, right, "cell", "and"),
                   join.Join(other, other, "separate", "or"))
        cells = [scope.Cell(*v) for v in product((True, None, False), repeat=3)]
        for rows, cols in product(range(1, 5), repeat=2):
            table = [[cells[5 * i + j] for j in range(cols)] for i in range(rows)]
            packet = context.unpack(context.pack(queries, table))
            answers = tuple(join.evaluate(join.pack(q), table) for q in queries)
            for root in roots:
                key, arity = root["id"], root["arity"]
                with self.subTest(predicate=key, rows=rows, cols=cols):
                    self.assertEqual(len(root["args"]), arity)
                    axes = ((15, 0, 9, 2)[:rows], (3, 12, 1, 7)[:cols], (6,))[:arity]
                    if arity == 1 and cols != 1:
                        with self.assertRaises(ValueError):
                            binding.pack(key, axes, queries, table)
                        continue
                    text = binding.pack(key, axes, queries, table)
                    self.assertEqual(text[:4], root["form"])
                    bound = binding.unpack(text)
                    expected = tuple(
                        tuple((arg["role"], arg["type"], index)
                              for arg, index in zip(root["args"], indices))
                        for indices in product(*axes)
                    )
                    self.assertEqual(bound.predicate, key)
                    self.assertEqual(bound.arguments, expected)
                    self.assertEqual(bound.packet, packet)
                    self.assertEqual(bound.answers, answers)
