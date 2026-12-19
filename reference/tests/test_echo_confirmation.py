"""Run directly with PYTHONPATH=. for every eligible intention."""
from collections import Counter
from itertools import product
import unittest

from research.tavi import defined_concept as gold, echo_lexicon as lex
from research.tavi import echo_refer as ref, echo_confirmation as check

MODES = ("single", "hold", "repair")


def truth(d, w, x):
    if d in ("p", "s"):
        return bool(w & (1 << (x + (2 if d == "s" else 0))))
    return gold.gold(d, w, x)


def census():
    counts = Counter()
    costs = Counter()
    for w in range(256):
        d = next((v for v in ("p", "s", *lex.CONCEPTS)
                  if truth(v, w, 0) != truth(v, w, 1)), None)
        if d is None:
            continue
        for c in lex.CONCEPTS:
            if not all(gold.gold(c, w, x) for x in (0, 1)):
                continue
            text = ref.encode([("bind", "ta", (c,)), ("p", "ta")])
            for target, mode, flips in product(range(2), MODES, ((), (1,), (2,), (1, 2), (1, 3))):
                key = (mode, flips)
                turns = []

                def respond(t):
                    if t.question.condition != d or t.number != len(turns)+1:
                        raise AssertionError(t)
                    turns.append(t)
                    reply = ref.answer(truth(d, w, target) != (t.number in flips))
                    costs[key] += (len(t.text) + len(reply))//2
                    return reply

                try:
                    trace = ref.interpret(text, (w, 255-w), ask=check.confirm(respond, mode=mode))
                except ref.BindingError as error:
                    if error.reason != "disagreement":
                        raise
                    outcome = "held"
                else:
                    x = trace[0][1][0]
                    if trace[1] != ("p", (x,), truth("p", 255-w, x)):
                        raise AssertionError(trace)
                    outcome = "correct" if x == target else "wrong"
                counts[key, outcome] += 1
    return counts, costs


class ConfirmationTest(unittest.TestCase):
    def test_all_binary_histories(self):
        q = ref.Question(1, "ta", "p")
        for bits, mode in product(product((False, True), repeat=3), MODES):
            seen = []

            def reply(t):
                seen.append(t.text)
                return ref.answer(bits[t.number-1])

            ask = check.confirm(reply, mode=mode)
            if mode == "hold" and bits[0] != bits[1]:
                with self.assertRaises(ref.BindingError) as err:
                    ask(q)
                self.assertEqual(err.exception.reason, "disagreement")
            else:
                expected = sum(bits) >= 2 if mode == "repair" else bits[0]
                self.assertEqual(ask(q), ref.answer(expected))
            n = 1 if mode == "single" else 2 + int(mode == "repair" and bits[0] != bits[1])
            self.assertEqual(seen, [q.text] + [check.REPEAT]*(n-1))

    def test_stop_without_binding(self):
        q = ref.Question(3, "ti", "s")
        for n in (1, 2, 3):
            for bad, reason in [(None, "unanswered"), (check.WITHDRAW, "withdrawn"),
                                (check.REPEAT, "invalid reply"), (True, "invalid reply")]:
                replies = iter([check.YES, check.NO][:n-1] + [bad])
                with self.assertRaises(ref.BindingError) as err:
                    check.confirm(lambda t: next(replies), mode="repair")(q)
                self.assertEqual((err.exception.reason, err.exception.sentence), (reason, 3))

    def test_fresh_question(self):
        text = ref.encode([("bind", name, (lex.CONCEPTS[0],)) for name in ref.NAMES])
        seen = []

        def reply(turn):
            seen.append((turn.question.name, turn.number))
            return ref.answer(turn.question.name == "ta")

        trace = ref.interpret(text, (247, 247), ask=check.confirm(reply, mode="repair"))
        self.assertEqual(trace, (("bind", (0,), None), ("bind", (1,), None)))
        self.assertEqual(seen, [("ta", 1), ("ta", 2), ("ti", 1), ("ti", 2)])


if __name__ == "__main__":
    counts, costs = census()
    for mode, expected in (("single", "cwcww"), ("hold", "chhwh"), ("repair", "cccww")):
        for flips, outcome in zip(((), (1,), (2,), (1, 2), (1, 3)), expected, strict=True):
            key = mode, flips
            name = {"c": "correct", "h": "held", "w": "wrong"}[outcome]
            expected_cv = 36480 if mode == "single" else (
                83584 if mode == "repair" and flips in ((1,), (2,), (1, 3)) else 60032)
            if counts[key, name] != 5888 or costs[key] != expected_cv:
                raise AssertionError(key)
    for key, cv in costs.items():
        print(key, [counts[key, s] for s in ("correct", "held", "wrong")], cv)
