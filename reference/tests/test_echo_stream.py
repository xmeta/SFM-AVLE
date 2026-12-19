import unittest
from itertools import combinations, product

from research.tavi import echo, echo_compound as compound, echo_stream as stream
from research.tavi.compact import ALPHABET


def inventory():
    for row in product(echo.ACTS, echo.PREDICATES, echo.ORDERS, echo.ORDERS, (False, True)):
        yield ("simple", row), echo.encode(*row)
    for row in product(compound.QUANTS, compound.ARGS, compound.ARGS,
                       compound.OPS, compound.NEG):
        yield ("compound", row), compound.encode(row, checked=False)


class StreamTest(unittest.TestCase):
    def test_all_pairs(self):
        words = {item: stream.encode([item]) for item, _ in inventory()}
        self.assertEqual(len(set(words.values())), 544)
        self.assertEqual(sum(map(len, words.values())), 3200)
        for item, old in inventory():
            text = words[item]
            self.assertEqual(stream.decode(text), (item,))
            self.assertEqual(len(text), len(old))
            conflict = len(old) == 6 and old[:4] in words.values()
            self.assertEqual(old != text, conflict)
        for a, x in words.items():
            for b, y in words.items():
                self.assertEqual(stream.decode(x + y), (a, b))

    def test_example(self):
        self.assertEqual("faka" + "fifaka", "fakafi" + "faka")
        a = ("simple", echo.decode("faka"))
        b = ("compound", compound.decode("fifaka", checked=False))
        c = ("compound", compound.decode("fakafi", checked=False))
        self.assertEqual(stream.decode("fakafifaka"), (a, b))
        self.assertEqual(stream.decode(stream.encode([c, a, b])), (c, a, b))
        for bad in ("", None, "fak", "fakaka", "fakaxa", "xaka"):
            with self.assertRaises(ValueError):
                stream.decode(bad)

    def test_single_message_faults(self):
        def accepts(parts):
            try:
                stream.decode("".join(parts))
            except ValueError:
                return False
            return True

        for length, expected in [(2, (960, 64, 0, 32, 0)),
                                 (3, (23040, 1728, 288, 1438, 136))]:
            total = silent = letters = swaps = missed = 0
            for item, _ in inventory():
                word = stream.encode([item])
                if len(word) != 2 * length:
                    continue
                parts = [word[i:i+2] for i in range(0, len(word), 2)]
                for i, old in enumerate(parts):
                    for new in ALPHABET:
                        if new != old:
                            total += 1
                            if accepts(parts[:i] + [new] + parts[i+1:]):
                                silent += 1
                                letters += old[0] == new[0] or old[1] == new[1]
                for i, j in combinations(range(length), 2):
                    if parts[i] != parts[j]:
                        swapped = parts.copy()
                        swapped[i], swapped[j] = swapped[j], swapped[i]
                        swaps += 1
                        missed += accepts(swapped)
            self.assertEqual((total, silent, letters, swaps, missed), expected)
