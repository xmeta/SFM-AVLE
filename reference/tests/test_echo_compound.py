"""Echo Compound public census, using the frozen #114 population and gold."""
from itertools import combinations, product
import unittest

from research.tavi import compound_scope as parent, echo_compound as echo
from research.tavi.compact import ALPHABET


def population():
    p = parent.contract()[0]["population"]
    return product(product(p["quantifiers"], repeat=2),
                   map(tuple, p["argument_pairs"]), map(tuple, p["argument_pairs"]),
                   p["connectives"], p["negations"])


class EchoCompoundTest(unittest.TestCase):
    def test_all_meanings(self):
        rows = list(population())
        self.assertEqual(len(set(rows)), 512)
        for row in rows:
            for checked in (False, True):
                text = echo.encode(row, checked=checked)
                self.assertEqual(len(text), 8 if checked else 6)
                self.assertEqual(echo.decode(text, checked=checked), row)
                for mask in range(256):
                    self.assertEqual(echo.interpret(text, mask, checked=checked),
                                     parent.gold(row, mask))

    def test_channel(self):
        for checked in (False, True):
            total = silent = letters = silent_letters = swaps = missed = 0

            def accepted(parts):
                try:
                    echo.decode("".join(parts), checked=checked)
                except ValueError:
                    return False
                return True

            for row in population():
                word = echo.encode(row, checked=checked)
                parts = [word[i:i+2] for i in range(0, len(word), 2)]
                for i, old in enumerate(parts):
                    for new in ALPHABET:
                        if old == new:
                            continue
                        total += 1
                        single = old[0] == new[0] or old[1] == new[1]
                        letters += single
                        if accepted(parts[:i] + [new] + parts[i+1:]):
                            silent += 1
                            silent_letters += single
                for i, j in combinations(range(len(parts)), 2):
                    if parts[i] != parts[j]:
                        changed = parts.copy()
                        changed[i], changed[j] = changed[j], changed[i]
                        swaps += 1
                        missed += accepted(changed)
            self.assertEqual((total, silent, letters, silent_letters, swaps, missed),
                             (30720, 0, 16384, 0, 2880, 0) if checked else
                             (23040, 1536, 12288, 0, 1440, 96))

    def test_boundaries(self):
        self.assertEqual(echo.decode("kakaka", checked=False), next(population()))
        for text in ("", "kakaka", "xakakaka", "kakakaki"):
            with self.assertRaises(ValueError):
                echo.decode(text, checked=True)
        for mask in (-1, 256, True):
            with self.assertRaises(ValueError):
                echo.interpret("kakaka", mask, checked=False)
