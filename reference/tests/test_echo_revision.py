from itertools import product
import unittest

from research.tavi import echo_lexicon as lex, echo_refer as ref, echo_revision as rev

A, B = (lex.CONCEPTS[0],), (lex.CONCEPTS[1],)
X, Y = ref.NAMES
CLAIMS = tuple(product(("p", "s"), ref.NAMES)) + tuple(product(("r",), ref.NAMES, ref.NAMES))
TEXT = ref.encode([("bind", X, A), ("bind", Y, A), *CLAIMS])


def expected(ids, masks):
    rows = [("bind", (ids[n],), None) for n in ref.NAMES]
    for (op, *names), mask in zip(CLAIMS, masks, strict=True):
        args = tuple(ids[n] for n in names)
        truth = None
        if None not in args:
            if op == "r":
                truth = bool(mask & ((16, 32), (64, 128))[args[0]][args[1]])
            else:
                truth = bool(mask & {"p": (1, 2), "s": (4, 8)}[op][args[0]])
        rows.append((op, args, truth))
    return tuple(rows)


def change(v, text):
    return rev.apply(v, rev.prepare(v, text))


class RevisionTest(unittest.TestCase):
    def test_census(self):
        for x, y, target, w in product(range(2), range(2), ref.NAMES, range(256)):
            ids = {X: x, Y: y}
            masks = tuple((w + 37*i) % 256 for i in range(8))
            worlds = ((63, 207)[x], (63, 207)[y], *masks)
            original = rev.start(TEXT, worlds)
            fixed = change(original, rev.correction(target, B))
            self.assertEqual(original.trace, expected(ids, masks))
            ids[target] ^= 1
            self.assertEqual(fixed.trace, expected(ids, masks))
            self.assertEqual(fixed.affected, tuple(i for i, row in enumerate(original.rows, 1)
                                                   if target in row[1:]))
            removed = change(fixed, rev.retract(target))
            ids[target] = None
            self.assertEqual(removed.trace, expected(ids, masks))
            restored = change(removed, rev.correction(target, A))
            self.assertEqual(restored.trace, original.trace)
            self.assertIs(restored.previous.previous.previous, original)
            for i in range(10):
                if i+1 not in fixed.affected:
                    self.assertIs(fixed.trace[i], original.trace[i])

    def test_stale_and_cross_session(self):
        original = rev.start(TEXT, [63]*10)
        edit = rev.prepare(original, rev.retract(X))
        first = rev.apply(original, edit)
        for other in (first, rev.start(TEXT, [63]*10)):
            with self.assertRaises(ValueError):
                rev.apply(other, edit)
        with self.assertRaises(ValueError):
            change(first, rev.retract(X))
        second = change(first, rev.retract(Y))
        restored = change(second, rev.correction(X, B))
        self.assertEqual(restored.trace[-3], ("r", (1, None), None))
        self.assertEqual(restored.event, rev.correction(X, B))

    def test_reject_and_preserve(self):
        text = ref.encode([("bind", X, A)])
        v = rev.start(text, [63])
        for op, reason in (("and", "absent"), ("or", "ambiguous")):
            with self.assertRaises(ref.BindingError) as err:
                change(v, rev.correction(X, (op, *A, *B)))
            self.assertEqual(err.exception.reason, reason)
        for bad in (rev.retract(Y), ref._frame("mata"), ref._frame("mitaka"),
                    ref._frame("matapakaka"), "mi" + rev.correction(X, A)[2:]):
            with self.assertRaises(ValueError):
                change(v, bad)
        self.assertEqual(v.trace, (("bind", (0,), None),))

    def test_do_not_repeat_original_question(self):
        prompts = []
        def ask(q):
            prompts.append(q)
            return ref.answer(True)

        text = ref.encode([("bind", X, ("or", *A, *B)), ("p", X)])
        original = rev.start(text, [63, 1], ask=ask)
        fixed = change(original, rev.correction(X, B))
        self.assertEqual(len(prompts), 1)
        self.assertNotEqual(original.trace[-1], fixed.trace[-1])
