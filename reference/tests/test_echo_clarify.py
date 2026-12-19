from collections import Counter
import unittest

from research.tavi import defined_concept as gold, echo_lexicon as lex, echo_refer as ref


def holds(condition, mask, x):
    if condition in ("p", "s"):
        return bool(mask & (1 << (x + (2 if condition == "s" else 0))))
    return gold.gold(condition, mask, x)


def census():
    counts = Counter()
    for mask in range(256):
        question = next((d for d in ("p", "s", *lex.CONCEPTS)
                         if holds(d, mask, 0) != holds(d, mask, 1)), None)
        for concept in lex.CONCEPTS:
            text = ref.encode([("bind", "ta", (concept,)), ("s", "ta")])
            matches = [x for x in range(2) if gold.gold(concept, mask, x)]
            worlds = (mask, 255-mask)
            if len(matches) < 2 or question is None:
                def unexpected(_):
                    raise AssertionError("unexpected prompt")

                try:
                    result = ref.interpret(text, worlds, ask=unexpected)
                except ref.BindingError as exc:
                    expected = "indistinguishable" if matches else "absent"
                    if len(matches) == 1 or exc.reason != expected:
                        raise
                    counts[expected] += 1
                else:
                    if matches != list(result[0][1]):
                        raise AssertionError("wrong direct binding")
                    counts["unique"] += 1
                continue
            counts[question if isinstance(question, str) else "concept"] += 1
            for target in matches:
                for flip in (False, True):
                    asked = []

                    def respond(q):
                        asked.append(q)
                        return ref.answer(holds(q.condition, mask, target) != flip)

                    trace = ref.interpret(text, worlds, ask=respond)
                    if asked != [ref.Question(1, "ta", question)]:
                        raise AssertionError(asked)
                    x = 1-target if flip else target
                    if trace != (("bind", (x,), None), ("s", (x,), holds("s", 255-mask, x))):
                        raise AssertionError(trace)
                    counts["wrong_reply" if flip else "truthful"] += 1
                    if not flip:
                        counts["cv"] += len(asked[0].text)//2 + len(ref.answer(True))//2
    return counts


class ClarificationTest(unittest.TestCase):
    def test_failures(self):
        text = ref.encode([("bind", "ta", (lex.CONCEPTS[0],)), ("p", "ta")])
        for value, reason in [(None, "unanswered"), ("taka", "invalid reply"),
                              (1, "invalid reply")]:
            with self.assertRaises(ref.BindingError) as caught:
                ref.interpret(text, (247, 0), ask=lambda _: value)
            self.assertEqual(caught.exception.reason, reason)
        for worlds in [(247,), (247, True), (247, 0, 0)]:
            with self.assertRaises(ValueError):
                ref.interpret(text, worlds, ask=lambda _: self.fail("invalid input"))
        with self.assertRaises(ValueError):
            ref.answer(1)

    def test_two_turns(self):
        text = ref.encode([("bind", name, (lex.CONCEPTS[0],)) for name in ref.NAMES]
                          + [("r", "ta", "ti")])
        prompts = []

        def ask(q):
            prompts.append((q.sentence, q.name, q.condition))
            return ref.answer(q.name == "ta")

        trace = ref.interpret(text, (247, 247, 32), ask=ask)
        self.assertEqual(prompts, [(1, "ta", "s"), (2, "ti", "s")])
        self.assertEqual(trace[-1], ("r", (0, 1), True))

    def test_census(self):
        self.assertEqual(census(), dict(absent=3200, unique=1792, indistinguishable=256,
                                        p=1536, s=832, concept=576, truthful=5888,
                                        wrong_reply=5888, cv=36480))

    def test_question_wire(self):
        for name in ref.NAMES:
            for condition in ("p", "s", *lex.CONCEPTS):
                q = ref.Question(3, name, condition)
                self.assertEqual(ref.read_question(q.text, 3), q)
                self.assertIn(name, q.prompt)
                bad = "fa" + q.text[2:]
                with self.assertRaises(ValueError):
                    ref.read_question(bad, 3)
