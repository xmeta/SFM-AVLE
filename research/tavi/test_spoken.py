import unittest
from research.tavi import group_requests, spoken


class Spoken(unittest.TestCase):
    def test_text_and_group(self):
        for text in ('va ta go za "田中 太郎" za "東京"', 'va zi "a \\"b\\""',
                     'va kasu xu "gu" buka', 'va xo "kata"', 'va xa "kapakakapa"'):
            frame = spoken.spell("S", "A", "B", text)
            self.assertEqual(spoken.hear(frame, session="S"), ("A", "B", text))
        turns = [("A", "B", group_requests.say(1, 0, 'va pa doli tu za "C" pani')),
                 ("B", "A", group_requests.say(1, 0, 'va pu doli mi za "C" pani'))]
        frames = [spoken.spell("S", *turn) for turn in turns]
        restored = [spoken.hear(f, session="S") for f in frames]
        self.assertEqual(restored, turns)
        self.assertEqual(group_requests.replay("ABC", restored)[1].status, "promised")

    def test_damage(self):
        text = group_requests.say(1, 0, 'va pa doli tu za "C" pani')
        frame = spoken.spell("S", "A", "B", text)
        for i in range(0, len(frame), 2):
            a, cv, b = frame[:i], frame[i:i+2], frame[i+2:]
            for change in spoken.SHORT:
                if cv != change:
                    with self.assertRaises(ValueError):
                        spoken.hear(a + change + b, session="S")
            for bad in (a+b, a+cv+cv+b):
                with self.assertRaises(ValueError):
                    spoken.hear(bad, session="S")
            if b and b[:2] != cv:
                with self.assertRaises(ValueError):
                    spoken.hear(a+b[:2]+cv+b[2:], session="S")
        with self.assertRaises(ValueError):
            spoken.hear(frame, session="T")
        for invalid in ('va ta pani', 'va za "\\u0041"', 'va  hi', 'vo gi ga ka va hi'):
            with self.assertRaises(ValueError):
                spoken.spell("S", "A", "B", invalid)
