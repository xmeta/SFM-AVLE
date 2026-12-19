"""Fixed versus relative reference on the #181 public sequences."""
from collections import Counter
from itertools import product
import unittest

from research.tavi import echo_lexicon as lex, echo_logic as logic, echo_plain_join as join

a, b = lex.CONCEPTS[:2]
A, B, C, D = (a,), (b,), ("and", a, b), ("and", b, a)
POOL = A, B, C, D
MODES = ({"recall": True}, {"fixed": True})


def requests(seq):
    return tuple((expr, lex.CONTEXTS[i % 4]) for i, expr in enumerate(seq))


def frame(body):
    return body + logic.ALPHABET[logic.mul2(logic._residue(body))]


def errors(seq, mode):
    """Key each opportunity by request index, not character offset."""
    rows = requests(seq)
    actual = join.encode(rows, **mode)
    opportunities = {}
    names = list(dict.fromkeys(seq))[:2]
    body = "fa" if mode.get("fixed") else ""
    for i, expr in enumerate(seq):
        if not i or seq[i-1] != expr:
            if mode.get("fixed"):
                refs = names if expr in seq[:i] else []
            else:
                refs = list(dict.fromkeys(reversed(seq[:i])))[1:3]
            if expr in refs:
                opportunities[i] = len(body)
                body += ("fa", "fi")[refs.index(expr)]
            else:
                body += join.encode([rows[i]])[:-4]
        body += ("ka", "ki", "ta", "ti")[i % 4]
    if actual != frame(body) or join.decode(actual, **mode) != rows:
        raise AssertionError((seq, mode))
    outcomes = {}
    for i, pos in opportunities.items():
        swapped = "fi" if body[pos:pos+2] == "fa" else "fa"
        try:
            changed = join.decode(frame(body[:pos] + swapped + body[pos+2:]), **mode)
        except ValueError:
            outcomes[i] = "rejected"
            continue
        if len(changed) != len(rows) or changed[i] == rows[i] or changed[:i] != rows[:i]:
            raise AssertionError((seq, i))
        stop = next((j for j in range(i+1, len(seq)) if seq[j] != seq[i]), len(seq))
        outcomes[i] = ("later" if changed[stop:] != rows[stop:] else
                       "run" if stop > i+1 else "single")
    return len(actual)//2, outcomes


def census():
    costs = [0, 0]
    all_errors = [Counter(), Counter()]
    matched = [Counter(), Counter()]
    for n in range(1, 7):
        for seq in product(POOL, repeat=n):
            results = [errors(seq, m) for m in MODES]
            for j, (cost, events) in enumerate(results):
                costs[j] += cost
                if n == 6:
                    all_errors[j].update(events.values())
                    matched[j].update(events[i] for i in events.keys() & results[1-j][1].keys())
    return costs, all_errors, matched


class FixedTest(unittest.TestCase):
    def test_modes(self):
        rows = requests((A, B, C, A, B))
        fixed = join.encode(rows, fixed=True)
        self.assertEqual(fixed[:-2][-8:], "fatifika")
        with self.assertRaises(ValueError):
            join.decode(fixed, recall=True)
        with self.assertRaises(ValueError):
            join.decode(join.encode(rows, recall=True), fixed=True)
        for body in ("fafaka", "fapakakafika", "fapakakafaka", "fapakakamakakafa"):
            with self.assertRaises(ValueError):
                join.decode(frame(body), fixed=True)
        with self.assertRaises(ValueError):
            join.encode(rows, recall=True, fixed=True)
        with self.assertRaises(ValueError):
            join.decode(fixed, recall=True, fixed=True)
        for mask in range(256):
            self.assertEqual(join.interpret(fixed, mask, fixed=True),
                             join.interpret(join.encode(rows), mask))

    def test_cycles(self):
        for n, expected in ((2, [51, 52]), (3, [55, 84]), (4, [109, 100])):
            rows = requests(POOL[:n] * (24//n))
            self.assertEqual([len(join.encode(rows, **m))//2 for m in MODES], expected)
            for mode in MODES:
                self.assertEqual(join.decode(join.encode(rows, **mode), **mode), rows)

    def test_census(self):
        costs, total, matched = census()
        self.assertEqual(costs, [105564, 112464])
        self.assertEqual(total, [
            dict(single=2592, rejected=1860, later=720, run=480),
            dict(single=1872, rejected=2868, run=384)])
        self.assertEqual(matched, [
            dict(single=1872, rejected=1860, later=648, run=408),
            dict(single=1632, rejected=2796, run=360)])
