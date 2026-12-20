from itertools import product
import unittest

from research.tavi.concepts import join, scope


class ScopeJoin(unittest.TestCase):
    def test_code_space(self):
        syntax = set()
        projections = [set() for _ in range(4)]
        for digits in product(scope.COMPACT, repeat=4):
            text = "".join(digits)
            try:
                expr = join.unpack(text)
            except ValueError:
                continue
            self.assertEqual(join.pack(expr), text)
            syntax.add(expr)
            for i in range(4):
                projections[i].add(digits[:i] + digits[i+1:])
        self.assertEqual(len(syntax), 3888)
        # A shared projection would be an undetected single substitution.
        self.assertEqual([len(s) for s in projections], [3888] * 4)

    def test_witnesses(self):
        p = scope.Cell(None, True, False)
        f = scope.Cell(None, False, True)
        both = scope.Cell(None, True, True)
        texts = ("maminapi", "mamisami", "mamirani")
        for table, expected in (([[p], [f]], [True, False, False]),
                                ([[p, f]], [True, True, False]),
                                ([[both]], [True, True, True])):
            self.assertEqual([join.evaluate(t, table) for t in texts], expected)
        for table in ([], [[]], [[both], []], [[both, scope.Cell(None, 1, True)]]):
            with self.assertRaises(ValueError):
                join.evaluate(texts[0], table)
        expr = join.unpack(texts[0])
        with self.assertRaises(ValueError):
            join.pack(expr._replace(right=expr.right._replace(outer="all_rows")))
        for bad in ("", texts[0] + "ka", "xxminapi", None):
            with self.assertRaises(ValueError):
                join.unpack(bad)
