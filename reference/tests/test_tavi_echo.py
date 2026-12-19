"""Public formal comparison under the original scope-2 substitution model."""
import unittest
from collections import Counter
from functools import partial
from itertools import product

from research.tavi import echo, scope_code
from research.tavi.compact import ALPHABET
from research.tavi.scope_audit import DOMAINS, oracle, world


class EchoTest(unittest.TestCase):
    def census(self, encode, decode):
        errors = Counter()
        for meaning in product(("assert", "ask"), ("see", "help"),
                               ("xy", "yx"), ("xy", "yx"), (False, True)):
            text = encode(*meaning)
            self.assertEqual(len(text), 4)
            self.assertEqual(decode(text), meaning)
            swapped = text[2:] + text[:2]
            if swapped != text:
                errors["changed_order"] += 1
                try:
                    decode(swapped)
                except ValueError:
                    pass
                else:
                    errors["silent_order"] += 1
            for pos in (0, 2):
                old = text[pos:pos+2]
                self.assertIn(old, ALPHABET)
                for cv in ALPHABET:
                    if cv == old:
                        continue
                    single = sum(a != b for a, b in zip(cv, old)) == 1
                    errors["total"] += 1
                    errors["single"] += single
                    try:
                        result = decode(text[:pos] + cv + text[pos+2:])
                    except ValueError:
                        continue
                    self.assertNotEqual(result, meaning)
                    errors["silent"] += 1
                    errors["silent_single"] += single
                    if decode is echo.decode:
                        self.assertEqual(result[1:4], meaning[1:4])
                        self.assertNotEqual(result[0] != meaning[0], result[4] != meaning[4])
        return tuple(errors[k] for k in ("total", "single", "silent", "silent_single",
                                         "changed_order", "silent_order"))

    def test_substitutions(self):
        self.assertEqual(self.census(partial(scope_code.encode, "scope-2"),
                                     partial(scope_code.decode, "scope-2")),
                         (960, 512, 512, 288, 30, 2))
        self.assertEqual(self.census(echo.encode, echo.decode), (960, 512, 64, 0, 32, 0))

    def test_semantics(self):
        for act, p, d, s, n in product(("assert", "ask"), ("see", "help"),
                                       ("xy", "yx"), ("xy", "yx"), (False, True)):
            text = echo.encode(act, p, d, s, n)
            for mask in range(16):
                self.assertEqual(echo.interpret(text, DOMAINS, world(p, d, mask)),
                                 (act, oracle(s, n, mask)))

    def test_examples_and_rejections(self):
        for text, act, n in (("kata", "assert", False), ("nita", "assert", True),
                             ("kasi", "ask", False)):
            self.assertEqual(echo.decode(text), (act, "see", "xy", "xy", n))
        for text in (None, "", "ka", "kakaa", "kaki", "xaka", "kuka", "kaka "):
            with self.assertRaises(ValueError):
                echo.decode(text)
