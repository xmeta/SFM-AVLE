import unittest

from research.tavi.concepts import context, join, scope


class Context(unittest.TestCase):
    def test_example_and_substitutions(self):
        queries = tuple(map(join.unpack, ("maminapi", "mamisami", "mamirani")))
        table = [[scope.Cell(None, True, False), scope.Cell(False, False, True)]]
        text = context.pack(queries, table)
        self.assertEqual(context.evaluate(text), (True, True, False))
        self.assertEqual(context.unpack(text).fields, ("permitted", "feasible"))
        self.assertEqual(context.pack(queries[-1:], table), "kikamamirakarama")
        for i in range(0, len(text), 2):
            for cv in scope.COMPACT:
                if cv != text[i:i+2]:
                    with self.assertRaises(ValueError):
                        context.unpack(text[:i] + cv + text[i+2:])

    def test_full_capacity(self):
        expr = join.unpack("mamirani")
        second = expr._replace(left=expr.left._replace(field="reported"))
        for value in (None, True):
            table = [[scope.Cell(value, value, value)] * 4] * 4
            text = context.pack([expr, second] * 8, table)
            self.assertEqual(len(text), 142)
            self.assertEqual(context.unpack(text).records, ((value,) * 3,) * 16)
            self.assertEqual(context.evaluate(text), (value is True,) * 16)

    def test_canonical(self):
        # Valid checks even on reserved record codes, extra digits and
        # a reserved Join rank must not bypass the structural checks.
        for digits in ([0, 0, 0, 0, 0, 3], [0] * 7, [0, 0, 15, 15, 15, 0],
                       [0, 15, 0, 0, 0, 0], [15, 0, 0, 0, 0, 0]):
            with self.assertRaises(ValueError):
                context.unpack("".join(scope.COMPACT[i] for i in digits + [sum(digits) % 16]))
        expr = join.unpack("mamirani")
        cell = scope.Cell(None, True, False)
        for table in ([], [[]], [[cell], []], [[cell] * 5], [[cell]] * 5,
                      [[scope.Cell(1, True, False)]]):
            with self.assertRaises(ValueError):
                context.pack([expr], table)
        for queries in ([], [expr] * 17):
            with self.assertRaises(ValueError):
                context.pack(queries, [[cell]])

    def test_cost(self):
        table = [[scope.Cell(None, False, True)] * 4] * 3
        for n in range(1, 17):
            text = context.pack([join.unpack("mamirani")] * n, table)
            self.assertEqual(len(text) // 2, 13 + 3 * n)
