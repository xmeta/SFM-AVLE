from itertools import product
import unittest

from research.tavi import defined_concept as gold, echo_lexicon as lex
from research.tavi import echo_logic as old, echo_plain as plain, echo_plain_probe as study


class PlainTest(unittest.TestCase):
    def test_census(self):
        for c in lex.CONCEPTS:
            rows = tuple((c, ctx) for ctx in lex.CONTEXTS)
            text = plain.encode(rows)
            self.assertEqual(plain.decode(text), rows)
            for mask in range(256):
                self.assertEqual(plain.interpret(text, mask),
                                 tuple(("assert", gold.gold_request(c, ctx, mask))
                                       for _, ctx in rows))
        self.assertEqual(plain.encode([(("any", "and", "xy", "none"), ctx)
                                      for ctx in (("all", "or"), ("all", "and"))]),
                         "patakikasi")

    def test_all_transitions(self):
        requests = tuple(product(lex.CONCEPTS, lex.CONTEXTS))
        for pair in product(requests, repeat=2):
            self.assertEqual(plain.decode(plain.encode(pair)), pair)
        for c in lex.CONCEPTS:
            for n in range(1, 13):
                rows = tuple((c, lex.CONTEXTS[i % 4]) for i in range(n))
                text = plain.encode(rows)
                self.assertEqual(len(text), 2*(3+n))
                self.assertEqual(plain.decode(text), rows)

    def test_comparison(self):
        for enc in (old.encode_requests, plain.encode):
            self.assertEqual(study.costs(enc), (3648, 73))
        self.assertEqual(study.probe(plain.encode), (64, 64, (2, 3, 1, 0, 4, 5), (64,)*6, 64))
        self.assertEqual(study.probe(old.encode_requests), (64, 64, (None,)*6, (0,)*6, 0))

    def test_invalid(self):
        for body in ("kakaka", "papaka", "pakapika", "pakakapaka",
                     "pakakapakaka", "rakaka", "pakakarikaka"):
            with self.assertRaises(ValueError):
                plain.decode(body + old.ALPHABET[old.mul2(old._residue(body))])
        for text in ("", None, "patakikas", "patakikasa"):
            with self.assertRaises(ValueError):
                plain.decode(text)
        with self.assertRaises(ValueError):
            plain.encode([])
