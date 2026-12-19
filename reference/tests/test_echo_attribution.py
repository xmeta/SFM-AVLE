from itertools import product
import unittest

from research.tavi import echo_attribution as at, echo_lexicon as lex
from research.tavi import echo_refer as ref, echo_revision as rev, echo_derive as derive

X, Y = ref.NAMES
A, B = (lex.CONCEPTS[0],), (lex.CONCEPTS[1],)
TEXT = ref.encode([("bind", X, A), ("bind", Y, A), ("p", X), ("p", Y)])
RULES = derive.encode([("or", 3, 4), ("not", 5)])
WORLDS = (63, 63, 1, 2)


def initial(owner=0):
    labels = (at.Label(owner, 1), at.Label(1-owner, 0), at.Label(1, 0), at.Label(0, 1))
    return at.start(at.pack(labels, TEXT), [t.speaker for t in labels], WORLDS, RULES)


def request(base, label, name=X, op="correct"):
    text = rev.correction(name, B) if op == "correct" else rev.retract(name)
    return at.Request(base, at.pack([label], text))


class AttributionTest(unittest.TestCase):
    def test_policy(self):
        accepted = rejected = 0
        for owner, actor, claimed, src, quoted, op, scope in product(
                range(2), range(2), range(2), range(2), (False, True),
                ("correct", "retract"), ("none", "exact", "name", "op", "owner", "delegate")):
            base = initial(owner)
            label = at.Label(claimed, src, quoted)
            req = request(base, label, X, op)
            self.assertEqual(at.unpack(req.wire)[0], (label,))
            other = "correct" if op == "retract" else "retract"
            grant = None if scope == "none" else at.Grant(
                base, 1-owner if scope == "owner" else owner,
                1-actor if scope == "delegate" else actor,
                Y if scope == "name" else X, other if scope == "op" else op)
            allowed = actor == claimed and not quoted and (owner == actor or scope == "exact")
            if allowed:
                updated = at.apply(base, req, actor, grant=grant)
                self.assertEqual(dict(updated.bindings)[X], label)
                self.assertIs(updated.previous, base)
                accepted += 1
            else:
                with self.assertRaises(PermissionError):
                    at.apply(base, req, actor, grant=grant)
                rejected += 1
        self.assertEqual((accepted, rejected), (56, 328))

    def test_sources_and_expiry(self):
        base = initial()
        editor = at.Label(1, 1)
        grant = at.Grant(base, 0, 1, X, "correct")
        req = request(base, editor)
        updated = at.apply(base, req, 1, grant=grant)
        self.assertEqual(base.evidence(6)[3][2], ((X, at.Label(0, 1)),))
        self.assertEqual(updated.evidence(6)[3],
                         (("p", (1,), False), at.Label(1, 0), ((X, editor),)))
        self.assertEqual(updated.evidence(6)[4], (("p", (0,), False), at.Label(0, 1),
                                                 ((Y, at.Label(1, 0)),)))
        for state in (updated, initial()):
            with self.assertRaises(ValueError):
                at.apply(state, req, 1, grant=grant)
            with self.assertRaises(PermissionError):
                at.apply(state, request(state, editor), 1, grant=grant)
        removed = at.apply(updated, request(updated, at.Label(0, 0), op="retract"), 0)
        self.assertIsNone(removed.evidence(6)[3][0][2])
        self.assertEqual(removed.evidence(6)[3][2], ((X, at.Label(0, 0)),))

    def test_label_sequence(self):
        labels = [at.Label(*fields) for fields in product(range(2), range(2), (False, True))]
        for pair in product(labels, repeat=2):
            text = ref.encode([("bind", X, A), ("p", X)])
            self.assertEqual(at.unpack(at.pack(pair, text)), (pair, text))

    def test_boundary(self):
        labels = initial().labels
        for first in (at.Label(1, 1), at.Label(0, 1, True)):
            with self.assertRaises(PermissionError):
                at.start(at.pack((first, *labels[1:]), TEXT), (0, 1, 1, 0), WORLDS, RULES)
        with self.assertRaises(ValueError):
            at.start(at.pack(labels[:-1], TEXT), (0, 1, 1), WORLDS, RULES)
        initial_state = initial()
        with self.assertRaises(PermissionError):
            at.apply(initial_state, request(initial_state, at.Label(0, 0)), False)
        with self.assertRaises(ValueError):
            at.unpack("ka" + at.pack(labels, TEXT)[2:])
        with self.assertRaises(ValueError):
            at.Label(0, True)
