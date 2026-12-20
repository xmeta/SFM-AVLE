import unittest

from research.tavi import transfer as t, transfer_short as short


class Transfer(unittest.TestCase):
    def test_identification(self):
        examples = t.demos()
        pairs = [(x, tuple(s*x[j] for j, s in t.SENDER)) for x in examples]
        self.assertEqual(t.infer(pairs), t.SENDER)
        with self.assertRaises(ValueError):
            t.infer(pairs[:2])
        with self.assertRaises(ValueError):
            t.infer(pairs + [(examples[0], pairs[1][1])])

    def test_predeclared(self):
        for mode, length, teaching in zip(t.MODES, (34992, 21584, 28144, 31104), (13, 9, 12, 12)):
            row = t.panel(mode, noise=False)
            self.assertEqual((row["held"], row["syllables"], row["demo_syllables"]),
                             (6557, length, teaching))

    def test_short_channel(self):
        row = t.panel("short", codec=(short.encode, short.decode))
        self.assertEqual((row["held"], row["syllables"], row["demo_syllables"]), (6557, 28656, 12))
        for channel, n in (("replace", 429840), ("delete", 28656), ("swap", 20634)):
            self.assertEqual(row["noise"][channel], dict(trials=n, rejected=n, wrong=0))
