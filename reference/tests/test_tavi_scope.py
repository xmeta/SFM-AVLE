import unittest
from itertools import product

from research.tavi.concepts.scope import CV, Cell, Clause, decode, encode, evaluate


class Scope(unittest.TestCase):
    def test_compact(self):
        from research.tavi.concepts.scope import COMPACT, pack, unpack
        accepted = set()
        for parts in product(COMPACT, repeat=3):
            text = "".join(parts)
            try:
                clause = unpack(text)
            except ValueError:
                continue
            self.assertEqual(pack(clause), text)
            self.assertEqual(decode(encode(clause)), clause)
            accepted.add(clause)
            for i in range(0, 6, 2):
                for cv in COMPACT:
                    if cv != text[i:i + 2]:
                        with self.assertRaises(ValueError):
                            unpack(text[:i] + cv + text[i + 2:])
        self.assertEqual(len(accepted), 72)

    def test_language(self):
        forms = set()
        for x, y, field, mode in product(("all", "some"), ("all", "some"),
                                         ("reported", "permitted", "feasible"),
                                         ("yes", "no", "missing")):
            for a, b in (("rows", "cols"), ("cols", "rows")):
                clause = Clause(x + "_" + a, y + "_" + b, field, mode)
                word = encode(clause)
                self.assertEqual(decode(word), clause)
                forms.add(word)
        self.assertEqual(len(forms), 72)
        for word in forms:
            for i in range(0, 10, 2):
                for cv in CV:
                    if cv != word[i:i + 2]:
                        with self.assertRaises(ValueError):
                            decode(word[:i] + cv + word[i + 2:])
        for bad in ("", "katikakati", "kamikakami ", "kamikaka", "kamixxkami"):
            with self.assertRaises(ValueError):
                decode(bad)

    def test_scope(self):
        for mask in range(16):
            table = [[Cell(bool(mask & (1 << (2*r+c))), None, None)
                      for c in range(2)] for r in range(2)]
            self.assertEqual(evaluate("kamikakami", table), bool(mask & 3 and mask & 12))
            self.assertEqual(evaluate("mikakakami", table),
                             mask & 5 == 5 or mask & 10 == 10)

    def test_independent_fields(self):
        for values in product((True, False, None), repeat=3):
            for field, v in zip(("reported", "permitted", "feasible"), values):
                for mode, target in zip(("yes", "no", "missing"), (True, False, None)):
                    text = encode(Clause("all_rows", "some_cols", field, mode))
                    self.assertEqual(evaluate(text, [[Cell(*values)]]), v is target)
        cell = Cell(True, False, None)
        for bad in ([], [[]], [[cell], []], [[cell, Cell(1, False, None)]]):
            with self.assertRaises(ValueError):
                evaluate("kamikakami", bad)
