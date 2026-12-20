import unittest

from research.tavi.dialogue import commitments, decode, encode, exchanges, reply, utterances


class DailyDevelopment(unittest.TestCase):
    def test_appendix(self):
        expected = {
            "people": (("hand", "guide"), ("hand", "recorder")),
            "health": (("stay",), ("go_ahead",)),
            "travel": (("wait_platform", 3), ("wait_platform", 4)),
            "plans": (("meet_today", 15), ("meet_today", 16)),
            "shopping": (("box", 2, 4), ("loose", 2, 2)),
            "work": (("restore",), ("wipe",)),
            "social": (("continue",), ("ask", "walk")),
            "safety": (("pass", "west"), ("pass", "east")),
        }
        seen = []
        for index, (domain, turns) in enumerate(exchanges()):
            seen.append(domain)
            side = index % 2
            goal = expected[domain][side]
            history = [(role, decode(text)) for role, text in turns]
            state = commitments(turns)
            if domain == "social":
                self.assertEqual(history, [
                    ("A", ("report", "disappointed")), ("B", ("empathize",)),
                    ("B", ("ask_wish",)), ("A", ("request", ("listen", "brainstorm")[side])),
                    ("B", goal)])
            elif domain == "work":
                self.assertEqual(state, {"A": goal, "B": expected[domain][1-side]})
            elif domain == "plans":
                self.assertEqual(state, {"A": goal, "B": goal})
            else:
                self.assertEqual(state, {"B": goal})
                if domain == "travel":
                    self.assertEqual(history[:2], [
                        ("B", ("promise", "wait_platform", 2)), ("A", ("correct", *goal))])
                    self.assertEqual(commitments(turns[:-1]), {})
                elif domain == "safety":
                    self.assertEqual(history[0], ("A", ("forbid", "pass", ("east", "west")[side])))
                elif domain == "shopping":
                    self.assertEqual(history[0], ("A", ("request", *goal[:2])))
                else:
                    self.assertEqual(history[0], ("A", ("request", *goal)))
        self.assertEqual(seen, [name for name in expected for _ in range(2)])

    def test_forms(self):
        for text in utterances():
            self.assertEqual(encode(*decode(text)), text)
        self.assertEqual(reply(encode("request", "box", 7)), ("confirm", "box", 7, 14))
        self.assertEqual(reply(encode("correct", "wait_platform", 12)),
                         ("promise", "wait_platform", 12))
        for text in ("", "s", "sasa", "ke", "panafu", "paribaga", "korigugu", "zz", "pa"):
            with self.assertRaises(ValueError):
                decode(text)

    def test_agreement(self):
        offer = ("B", encode("propose", "meet_today", 11))
        decline = ("A", encode("refuse"))
        self.assertEqual(commitments([offer, decline]), {})
        for dialogue in ([offer, ("B", "sa")], [offer, decline, ("A", "sa")]):
            with self.assertRaises(ValueError):
                commitments(dialogue)
