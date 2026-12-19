"""Run directly with PYTHONPATH=. for the exhaustive transition census."""
import unittest
from collections import Counter

from research.tavi import defined_concept as gold, echo_lexicon as lex
from research.tavi import echo_refer as ref


def census(next_worlds):
    counts = Counter()
    for concept in lex.CONCEPTS:
        rows = (("bind", "ta", (concept,)), ("p", "ta"), ("s", "ta"), ("r", "ta", "ta"))
        text = ref.encode(rows)
        if ref.decode(text) != rows:
            raise AssertionError(rows)
        for w in range(256):
            matches = [x for x in (0, 1) if gold.gold(concept, w, x)]
            counts[len(matches)] += 1
            if len(matches) != 1:
                try:
                    ref.interpret(text, (w, w, w, w))
                except ref.BindingError as err:
                    if err.reason != ("ambiguous" if matches else "absent") or err.sentence != 1:
                        raise
                else:
                    raise AssertionError("nonunique binding accepted")
                continue
            x = matches[0]
            for v in next_worlds:
                expected = (("bind", (x,), None), ("p", (x,), bool(v & (1, 2)[x])),
                            ("s", (x,), bool(v & (4, 8)[x])),
                            ("r", (x, x), bool(v & (16, 128)[x])))
                if ref.interpret(text, (w, v, v, v)) != expected:
                    raise AssertionError((concept, w, v))
                counts["transitions"] += 1
    return counts


class ReferTest(unittest.TestCase):
    def test_binding(self):
        counts = census((0, 63, 207, 255))
        self.assertEqual(sum(counts[i] for i in range(3)), 8192)
        self.assertEqual(counts["transitions"], counts[1]*4)

    def test_two_names(self):
        a, b = lex.CONCEPTS[:2]
        rows = (("bind", "ta", (a,)), ("bind", "ti", ("and", b, b)),
                ("r", "ta", "ti"), ("r", "ti", "ta"), ("s", "ta"))
        text = ref.encode(rows)
        self.assertEqual(ref.decode(text), rows)
        for mask in range(256):
            result = ref.interpret(text, (63, 63, mask, mask, mask))
            self.assertEqual(result[2:], (("r", (0, 1), bool(mask & 32)),
                                          ("r", (1, 0), bool(mask & 64)),
                                          ("s", (0,), bool(mask & 4))))
        alias = ref.interpret(text, (63, 207, 16, 16, 0))
        self.assertEqual(alias[2:4], (("r", (0, 0), True),)*2)

    def test_boundaries(self):
        intro = ("bind", "ta", (lex.CONCEPTS[0],))
        text = ref.encode([intro, ("s", "ta")])
        self.assertEqual(text[:-2], "kapakasata")
        self.assertEqual(ref.interpret(text, (63, 195))[-1], ("s", (0,), False))
        for rows in [[("s", "ta")], [intro, intro], [intro, ("p", "ti")]]:
            with self.assertRaises(ref.BindingError):
                ref.encode(rows)
        for worlds in [(63,), (63, 0, 0), (63, False), (63, 256)]:
            with self.assertRaises(ValueError):
                ref.interpret(text, worlds)
        for body in ("satakata", "kapakara", "kapakarata", "kapakakapaka"):
            with self.assertRaises(ValueError):
                ref.decode(body + ref.logic.ALPHABET[ref.logic.mul2(ref.logic._residue(body))])
        with self.assertRaises(ValueError):
            ref.decode("ki" + text[2:])


if __name__ == "__main__":
    print(census(range(256)))
