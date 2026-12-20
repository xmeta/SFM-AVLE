"""Compare transported queries with joins on the original table."""
import unittest
from itertools import product


class ContextTransfer(unittest.TestCase):
    def test_all_joins(self):
        from research.tavi.concepts import context, join, scope

        table = [[scope.Cell(True, None, False), scope.Cell(False, True, None),
                  scope.Cell(None, False, True)],
                 [scope.Cell(None, True, True), scope.Cell(True, False, False),
                  scope.Cell(False, None, None)]]
        fields = ("reported", "permitted", "feasible")
        queries = []
        for outer, inner in product(scope.BINDERS, repeat=2):
            if outer.endswith("rows") == inner.endswith("rows"):
                continue
            clauses = [scope.Clause(outer, inner, f, m)
                       for f, m in product(fields, scope.MODES)]
            queries.extend(join.Join(*args) for args in
                           product(clauses, clauses, join.LEVELS, join.OPS))
        self.assertEqual(len(set(queries)), 3888)
        expected = [join.evaluate(join.pack(q), table) for q in queries]
        for size in (1, 16):
            for start in range(0, len(queries), size):
                batch = tuple(queries[start:start + size])
                text = context.pack(batch, table)
                packet = context.unpack(text)
                used = {c.field for q in batch for c in (q.left, q.right)}
                selected = tuple(f for f in fields if f in used)
                records = tuple(tuple(getattr(cell, f) for f in selected)
                                for row in table for cell in row)
                self.assertEqual(packet.queries, batch)
                self.assertEqual((packet.rows, packet.cols), (2, 3))
                self.assertEqual(packet.fields, selected)
                self.assertEqual(packet.records, records)
                self.assertEqual(context.evaluate(text), tuple(expected[start:start + size]))
