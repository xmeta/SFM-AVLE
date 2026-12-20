import operator
import unittest
from fractions import Fraction
from itertools import product

from research.tavi.numbers import evaluate, literal


def numeral(n):
    # Group binary digits in pairs, independently of the production encoder.
    bits = format(n, "b")
    bits = bits.zfill(len(bits) + len(bits) % 2)
    return "".join(
        ("g" if i + 2 == len(bits) else "b") + "aiue"[int(bits[i:i + 2], 2)]
        for i in range(0, len(bits), 2)
    )


class TaviNumbers(unittest.TestCase):
    def check_value(self, text, expected, members=None):
        actual = evaluate(text, members)
        self.assertIs(type(actual), type(expected), text)
        self.assertEqual(actual, expected, text)

    def test_canonical_numerals(self):
        for n in range(4096):
            word = numeral(n)
            self.assertEqual(literal(n), word)
            self.check_value(word, Fraction(n))

    def test_binary_operations(self):
        comparisons = dict(za=operator.eq, zi=operator.ne, zu=operator.lt,
                           ze=operator.le, zo=operator.gt, lo=operator.ge)
        for a, b in product(range(16), repeat=2):
            args = numeral(a) + numeral(b)
            self.check_value("la" + args, Fraction(a + b))
            self.check_value("li" + args, Fraction(a - b))
            self.check_value("lu" + args, Fraction(a * b))
            if b:
                self.check_value("le" + args, Fraction(a, b))
            else:
                with self.assertRaises(ValueError):
                    evaluate("le" + args)
            for op, compare in comparisons.items():
                self.check_value(op + args, compare(a, b))

    def test_nested_exact_arithmetic(self):
        self.check_value("luligigulegige", Fraction(-1, 3))
        self.check_value("zalalegigulegigugi", True)
        self.check_value("zuligagilegage", True)
        self.check_value("zobigage", True)

    def test_count_all_worlds(self):
        for size in range(7):
            for members in product((False, True), repeat=size):
                count = members.count(True)
                self.check_value("ha", Fraction(count), members)
                for k in range(size + 2):
                    threshold = numeral(k)
                    self.check_value("hi" + threshold, count == k, members)
                    self.check_value("hu" + threshold, count >= k, members)
                    self.check_value("he" + threshold, count <= k, members)
        self.check_value("hilagigi", True, (True, False, True))
        self.check_value("hilagigi", False, (True, False, False))

    def test_reject_invalid_literals(self):
        for n in (-1, 1 << 256, True, False, 1.0, Fraction(1), "1", None):
            with self.subTest(n=n), self.assertRaises(ValueError):
                literal(n)

    def test_reject_invalid_expressions(self):
        for text in (None, 42, b"ga", "", "g", "G a", "GA", " ga", "ga ", "ga\n", "la gi gu",
                     "duku", "dutu", "ladukugi", "go", "bo", "ka", "bi", "bigaqi", "baga", "babige",
                     "gagi", "la", "lagi", "zaga", "hi", "hagi", "higagi",
                     "legiligigi", "lazagagagi", "zazagagagi", "hizagaga",
                     "hiligagi", "hulegigu", "heligagi"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                evaluate(text, (True,))

    def test_require_observed_membership(self):
        for members in (None, [True], (1,), (False, 0), (None,), "yes"):
            for text in ("ha", "higa", "huga", "hega"):
                with self.subTest(text=text, members=members), self.assertRaises(ValueError):
                    evaluate(text, members)

    def test_syllable_limit(self):
        largest = (1 << 256) - 1
        self.assertEqual(literal(largest), "be" * 127 + "ge")
        self.check_value(numeral(largest), Fraction(largest))
        self.check_value("lagi" * 63 + "biga", Fraction(67))
        for word in (numeral(largest + 1), "lagi" * 64 + "ga"):
            with self.assertRaises(ValueError):
                evaluate(word)
