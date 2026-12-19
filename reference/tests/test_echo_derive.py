import unittest
from itertools import product

from research.tavi import echo_derive as d, echo_revision as rev, echo_refer as ref
from research.tavi.echo_lexicon import CONCEPTS

X, Y = ref.NAMES
A, B = (CONCEPTS[0],), (CONCEPTS[1],)
CLAIMS = tuple(product(("p", "s"), ref.NAMES)) + tuple(product(("r",), ref.NAMES, ref.NAMES))
TEXT = ref.encode([("bind", X, A), ("bind", Y, A), *CLAIMS])
RULES = (("or", 3, 4), ("not", 11), ("and", 5, 6), ("or", 12, 13),
         ("and", 14, 11), ("not", 4), ("or", 8, 9), ("and", 17, 15))
WIRE = d.encode(RULES)


def step(state, event):
    v = state.version
    return d.advance(state, rev.apply(v, rev.prepare(v, event)))


def oracle(ids, worlds):
    # False < unknown < True. Rebuild from raw coordinates, ignoring cached values.
    vals = {}
    for i, (op, *args) in enumerate(CLAIMS, 3):
        keys = tuple(ids[a] for a in args)
        if None in keys:
            vals[i] = 1
        else:
            bit = ((16, 32), (64, 128))[keys[0]][keys[1]] if op == "r" else (
                {"p": (1, 2), "s": (4, 8)}[op][keys[0]])
            vals[i] = 2*int(bool(worlds[i-1] & bit))
    roots = {i: {i} for i in vals}
    for i, (op, *parents) in enumerate(RULES, 11):
        values = [vals[p] for p in parents]
        vals[i] = 2-values[0] if op == "not" else (min if op == "and" else max)(values)
        roots[i] = set().union(*(roots[p] for p in parents if op == "not" or vals[p] == vals[i]))
    return tuple((False, None, True)[vals[i]] for i in range(11, 19)), roots


def census():
    changed = held = 0
    for x, y, target, w in product(range(2), range(2), ref.NAMES, range(256)):
        ids = {X: x, Y: y}
        masks = ((63, 207)[x], (63, 207)[y], *((w+37*i) % 256 for i in range(8)))
        state = d.start(rev.start(TEXT, masks), WIRE)
        for event, value in ((None, ids[target]), (rev.correction(target, B), 1-ids[target]),
                             (rev.retract(target), None), (rev.correction(target, A), ids[target])):
            ids[target] = value
            if event:
                previous = state
                state = step(state, event)
                if target == X and state.results[5] is not previous.results[5]:
                    raise AssertionError("unrelated branch recomputed")
                if value is None:
                    for i in state.affected:
                        old, new = previous.results[i-11].truth, state.results[i-11].truth
                        changed += old != new
                        held += old == new
            truth, roots = oracle(ids, masks)
            for i in range(11, 19):
                evidence = state.evidence(i)
                if set(evidence) != roots[i]:
                    raise AssertionError(("wrong evidence", i, ids))
                for j, (_, resolved, _) in evidence.items():
                    if resolved != tuple(ids[a] for a in CLAIMS[j-3][1:]):
                        raise AssertionError(("stale ID", j, ids))
            if tuple(r.truth for r in state.results) != truth:
                raise AssertionError((ids, w, event))
    return changed, held


class DeriveTest(unittest.TestCase):
    def test_census(self):
        self.assertEqual(census(), (10752, 4608))

    def test_alternatives(self):
        base = d.start(rev.start(TEXT, (63,)*10), WIRE)
        self.assertEqual(set(base.evidence(11)), {3, 4})
        fixed = step(base, rev.correction(X, B))
        self.assertEqual(fixed.evidence(11)[3][1], (1,))
        self.assertEqual(base.evidence(11)[3][1], (0,))
        one = step(fixed, rev.retract(X))
        self.assertEqual(one.evidence(11), {4: ("p", (0,), True)})
        self.assertIs(one.results[0].truth, True)
        both = step(one, rev.retract(Y))
        self.assertIsNone(both.results[0].truth)
        self.assertEqual(set(both.evidence(11)), {3, 4})
        self.assertTrue(all(t[2] is None for t in both.evidence(11).values()))
        self.assertIsNone(both.results[1].truth)

    def test_rejection(self):
        v = rev.start(TEXT, (63,)*10)
        state = d.start(v, WIRE)
        for n in (1, 2, 11, 12):
            with self.assertRaises(ValueError):
                d.start(v, d.encode([("not", n)]))
        for body in ("nakima", "nati", "rama", "fata"):
            with self.assertRaises(ValueError):
                d.start(v, ref._frame(body))
        other = rev.start(TEXT, (63,)*10)
        with self.assertRaises(ValueError):
            d.advance(state, rev.apply(other, rev.prepare(other, rev.retract(X))))
        with self.assertRaises(ValueError):
            d.start(v, "na" + WIRE[2:])
        with self.assertRaises(ValueError):
            state.evidence(0)

    def test_deep_chain(self):
        v = rev.start(TEXT, (63,)*10)
        rules = [("not", 3)] + [("not", i) for i in range(11, 2058)]
        state = d.start(v, d.encode(rules))
        self.assertEqual(state.evidence(2058), {3: ("p", (0,), True)})
        self.assertIsNone(step(state, rev.retract(X)).results[-1].truth)
