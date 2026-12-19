import unittest
from itertools import product

from research.tavi import echo, echo_compound as c, echo_logic as logic, echo_stream
from research.tavi.compact import ALPHABET


def leaves():
    for m in product(echo.ACTS, echo.PREDICATES, echo.ORDERS, echo.ORDERS, (False, True)):
        yield ("simple", m)
    for m in product(c.QUANTS, c.ARGS, c.ARGS, c.OPS, c.NEG):
        yield ("compound", m)


A = ("simple", echo.decode("kata"))
Q = ("simple", echo.decode("kasi"))
B = ("compound", c.decode("kakaka", checked=False))


class LogicTest(unittest.TestCase):
    def test_pairs(self):
        rows = list(leaves())
        self.assertEqual(len(rows), 544)
        for a in rows:
            for b in rows:
                messages = ((a,), (b,))
                text = logic.encode(messages)
                self.assertEqual(text[:-2], echo_stream.encode([a, b]))
                self.assertEqual(logic.decode(text), messages)

    def test_scope(self):
        domains = {"A": ("a",), "B": ("b",)}
        for x, y in product((False, True), repeat=2):
            relations = {(p, u, v): x for p in ("see", "help")
                         for u, v in (("a", "b"), ("b", "a"))}
            # B = forall i,j. R(i,i) and S(i,i).
            for tokens, gold in [((A,), x), ((B,), y), ((Q,), x),
                                 (("not", A), not x), (("and", A, B), x and y),
                                 (("or", A, B), x or y),
                                 (("not", "and", A, B), not (x and y)),
                                 (("and", "not", A, B), (not x) and y),
                                 (("or", "and", A, B, "not", A), (x and y) or not x)]:
                text = logic.encode([tokens])
                self.assertEqual(logic.decode(text), (tokens,))
                self.assertEqual(logic.interpret(text, domains, relations, 255 if y else 0),
                                 (("ask" if tokens == (Q,) else "assert", gold),))
        deep = ("not",) * 4096 + (A,)
        self.assertEqual(logic.decode(logic.encode([deep])), (deep,))
        self.assertEqual(logic.encode([("not", A)]), "nananakatama")

    def test_invalid(self):
        for frames in [[], [()], [("not",)], [("and", A)], [("not", Q)], [(A, B)]]:
            with self.assertRaises(ValueError):
                logic.encode(frames)
        for body in ("nanana", "nananakasi", "tatatakata", "ka"):
            text = body + ALPHABET[logic.mul2(logic._residue(body))]
            with self.assertRaises(ValueError):
                logic.decode(text)

    def test_faults(self):
        for body in ("fakafamika", "fafasipanasa"):
            text = logic.encode([(leaf,) for leaf in echo_stream.decode(body)])
            self.assertEqual(text[:-2], body)
            for i in range(0, len(text), 2):
                for new in ALPHABET:
                    if new != text[i:i+2]:
                        with self.assertRaises(ValueError):
                            logic.decode(text[:i] + new + text[i+2:])
                if i and text[i-2:i] != text[i:i+2]:
                    with self.assertRaises(ValueError):
                        logic.decode(text[:i-2] + text[i:i+2] + text[i-2:i] + text[i+2:])
