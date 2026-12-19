from itertools import product
import unittest

from research.tavi import defined_concept as gold, echo_lexicon as lex, echo_logic
from research.tavi import echo_plain, echo_plain_join as join


def compare(worlds):
    """Replay all shapes with either selected masks or the full 256-world census."""
    count = 0
    for a, b, op in product(lex.CONCEPTS, lex.CONCEPTS, ("and", "or")):
        rows = tuple(((op, a, b), ctx) for ctx in lex.CONTEXTS)
        text = join.encode(rows)
        old = [(("define", a),), (("define", b),), (("join", (op, 0, 1)),)]
        old.extend((("use", (2,) + ctx),) for ctx in lex.CONTEXTS)
        if (join.decode(text) != rows or len(text) != 20 or len(echo_logic.encode(old)) != 44):
            raise AssertionError(rows)
        for mask in worlds:
            ds = []
            for x in (0, 1):
                left, right = gold.gold(a, mask, x), gold.gold(b, mask, x)
                ds.append(left and right if op == "and" else left or right)
            expected = []
            for q, link in lex.CONTEXTS:
                values = []
                for x, d in enumerate(ds):
                    s = bool(mask & (4 << x))
                    values.append(s and d if link == "and" else s or d)
                expected.append(("assert", (all if q == "all" else any)(values)))
            if join.interpret(text, mask) != tuple(expected):
                raise AssertionError((rows, mask))
            count += len(expected)
    return count


class JoinTest(unittest.TestCase):
    def test_pairs(self):
        self.assertEqual(compare((0, 63, 170, 255)), 32768)

    def test_old_frames(self):
        for c in lex.CONCEPTS:
            for n in range(1, 13):
                old = [(c, lex.CONTEXTS[i % 4]) for i in range(n)]
                rows = tuple(((concept,), ctx) for concept, ctx in old)
                text = join.encode(rows)
                self.assertEqual(text, echo_plain.encode(old))
                self.assertEqual(join.decode(text), rows)

    def test_single_attribute_edits(self):
        forms = {}
        for a, b, op, ctx in product(lex.CONCEPTS, lex.CONCEPTS, ("and", "or"), lex.CONTEXTS):
            forms[a + b + (op,) + ctx] = join.encode([((op, a, b), ctx)])[:-2]
        # Group by every field except the edited one.
        pairs = 0
        for i in range(11):
            buckets = {}
            for key, word in forms.items():
                neighbors = buckets.setdefault(key[:i] + key[i+1:], [])
                for other in neighbors:
                    self.assertEqual(sum(x != y for x, y in zip(word, other)), 1)
                    pairs += 1
                neighbors.append(word)
        self.assertEqual(pairs, 61440)

    def test_scope(self):
        a, b = lex.CONCEPTS[:2]
        ctx = ("any", "and")
        rows = ((("and", a, b), ctx), (("or", a, b), ctx),
                (("and", a, "or", b, b), ctx), (("or", "and", a, b, b), ctx))
        text = join.encode(rows)
        self.assertEqual(join.decode(text), rows)
        self.assertEqual(join.interpret(text, 63),
                         tuple(("assert", v) for v in (False, True, False, True)))
        self.assertEqual(join.encode(rows[:1])[:-2], "rapakamakata")
        deep = ((("and",)*1024 + (a,)*1025, ctx),)
        self.assertEqual(join.decode(join.encode(deep)), deep)

    def test_rejections(self):
        a = lex.CONCEPTS[0]
        for expr in ((), ("and", a), (a, a), ("unknown", a)):
            with self.assertRaises(ValueError):
                join.encode([(expr, lex.CONTEXTS[0])])
        for body in ("rapaka", "rapakapaka", "pakakapakaka", "kakaka", "fakaka"):
            suffix = echo_logic.ALPHABET[echo_logic.mul2(echo_logic._residue(body))]
            with self.assertRaises(ValueError):
                join.decode(body + suffix)


if __name__ == "__main__":
    print(compare(range(256)))
