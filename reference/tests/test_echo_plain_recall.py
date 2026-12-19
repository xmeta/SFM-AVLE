"""Public development census for interleaved concept references."""
from itertools import product
import unittest

from research.tavi import echo_lexicon as lex, echo_logic as logic, echo_plain_join as join

a, b = lex.CONCEPTS[:2]
A, B, C, D = (a,), (b,), ("and", a, b), ("and", b, a)
POOL = (A, B, C, D)


def requests(sequence):
    return tuple((expr, lex.CONTEXTS[i % 4]) for i, expr in enumerate(sequence))


def frame(body):
    return body + logic.ALPHABET[logic.mul2(logic._residue(body))]


def census():
    count = original = compact = 0
    for n in range(1, 7):
        for seq in product(POOL, repeat=n):
            rows = requests(seq)
            before = join.encode(rows)
            after = join.encode(rows, recall=True)
            # Independent reference from the entire preceding sequence.
            parts = []
            for i, expr in enumerate(seq):
                recent = list(dict.fromkeys(reversed(seq[:i])))[:3]
                if expr in recent:
                    parts.append(("", "fa", "fi")[recent.index(expr)])
                else:
                    parts.append(join.encode([rows[i]])[:-4])
                parts.append(("ka", "ki", "ta", "ti")[i % 4])
            if (after != frame("".join(parts)) or len(after) > len(before)
                    or join.decode(before, recall=True) != rows
                    or join.decode(after, recall=True) != rows):
                raise AssertionError(seq)
            count += 1
            original += len(before)//2
            compact += len(after)//2
    return count, original, compact


class RecallTest(unittest.TestCase):
    def test_sequences(self):
        self.assertEqual(census(), (5460, 122424, 105564))

    def test_costs(self):
        for n, expected in ((2, (73, 51)), (3, (97, 55)), (4, (109, 109))):
            rows = requests(POOL[:n] * (24//n))
            self.assertEqual(tuple(len(join.encode(rows, recall=r))//2
                                   for r in (False, True)), expected)
        for concept in lex.CONCEPTS:
            for n in range(1, 13):
                rows = requests(((concept,),)*n)
                self.assertEqual(join.encode(rows, recall=True), join.encode(rows))

    def test_binding(self):
        # C and D are extensionally equal but have distinct syntax.
        rows = requests((C, D, A, D, C, B, B, C))
        text = join.encode(rows, recall=True)
        self.assertEqual(join.decode(text, recall=True), rows)
        for mask in range(256):
            self.assertEqual(join.interpret(text, mask, recall=True),
                             join.interpret(join.encode(rows), mask))

    def test_rejections_and_valid_mistake(self):
        prefix = join.encode(requests((A, B, C)))[:-2]
        valid = frame(prefix + "faka")
        self.assertEqual(join.decode(valid, recall=True)[-1][0], B)
        self.assertEqual(join.decode(frame(prefix + "fika"), recall=True)[-1][0], A)
        with self.assertRaises(ValueError):
            join.decode(valid)
        for body in ("faka", "fika", "pakakafaka", "pakakamakakafika",
                     prefix+"fa", prefix+"rafapakama", prefix+"fafika"):
            with self.assertRaises(ValueError):
                join.decode(frame(body), recall=True)
        for i in range(0, len(valid), 2):
            for cv in logic.ALPHABET:
                if cv != valid[i:i+2]:
                    with self.assertRaises(ValueError):
                        join.decode(valid[:i]+cv+valid[i+2:], recall=True)
