from datetime import date
from itertools import product
import unittest

from research.tavi.unified_context import Frame, Transfer, ground, replay, ITEMS
from research.tavi.unified import WORDS


class TurnContext(unittest.TestCase):
    def test_role_and_day(self):
        a, b = Frame("A", "B"), Frame("B", "A")
        self.assertEqual(ground(a, 'va teru mi tu za "mi tu"'),
                         ("say", ("participant", "A"), ("participant", "B"), ("name", "mi tu")))
        self.assertEqual(ground(a, 'va ni natu kuru mi', local_day=date(2024, 2, 28)),
                         ("at_time", ("calendar_day", "2024-02-29"), ("come", ("participant", "A"))))
        self.assertEqual(ground(b, "va nani", local_day=date(2025, 1, 1)),
                         ("calendar_day", "2024-12-31"))
        self.assertEqual(ground(a, "va natu"), ("tomorrow",))
        for frame, day in [(None, None), (b, "2024-01-02"), (a, date.max)]:
            with self.assertRaises(ValueError):
                ground(frame, "va natu", local_day=day)

    def test_agreements(self):
        for sender, request, promise, noun, counted in product(
                "AB", ("doli tu mi", "tori mi tu"), ("doli mi tu", "tori tu mi"),
                sorted(ITEMS), (False, True)):
            other = "B" if sender == "A" else "A"
            item = ('kasu xu "gu" ' if counted else '') + noun
            turns = [(Frame(sender, other), f"va pa {request} {item}"),
                     (Frame(other, sender), f"va pu {promise} {item}")]
            self.assertEqual(replay(turns), ("promised", Transfer(
                other, sender, WORDS[noun][0], 2 if counted else None)))

    def test_repair(self):
        a, b = Frame("A", "B"), Frame("B", "A")
        start = [(a, "va pa doli tu mi pani")]
        held = start + [(b, "va ho")]
        new = held + [(a, 'va te doli tu mi kasu xu "gu" buka')]
        old = (b, "va pu doli mi tu pani")
        final = (b, 'va pu doli mi tu kasu xu "gu" buka')
        self.assertEqual(replay(start), ("pending", None))
        self.assertEqual(replay(held), ("held", None))
        self.assertEqual(replay(new + [(b, "va haku")]), ("refused", None))
        self.assertEqual(replay(new + [final]), ("promised", Transfer("B", "A", "book", 2)))
        for wrong in [new+[old], new+[final, final], start+[(a, old[1])], [],
                      start+[(b, "va haku"), old], start+[(b, "va he")],
                      start+[(b, "va pu doli tu mi pani")],
                      start+[(b, "va pu doli mi mi pani")],
                      new+[(b, "va pu doli mi tu buka")],
                      new+[(b, 'va pu doli mi tu kasu xu "gi" buka')],
                      [(a, 'va pa doli tu mi kasu xu "ga" pani')],
                      [(a, 'va pa doli tu mi kasu xu "lagigi" pani')],
                      [(a, 'va pa doli tu mi za "water"')]]:
            with self.assertRaises(ValueError):
                replay(wrong)
