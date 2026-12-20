import unittest

from research.tavi import dialogue as d, frequent as f, protected as p
from research.tavi.protection_panel import check


class Transmission(unittest.TestCase):
    def test_registers(self):
        for wide, alphabet in ((False, p.SHORT), (True, p.WIDE)):
            for sign in (-1, 1):
                states = (sign,) * 8
                frame = p.encode(states, wide=wide)
                self.assertEqual(p.decode(frame, wide=wide), states)
                self.assertEqual(check(frame, alphabet, lambda x: p.decode(x, wide=wide)),
                                 len(frame)//2 * (len(alphabet)-1))
            for bad in ("", "ka", "kaa", "XXka", "ka"*6):
                with self.assertRaises(ValueError):
                    p.decode(bad, wide=wide)

    def test_dialogue(self):
        self.assertTrue(set(f.SLOTS).isdisjoint(d.REVERSE))
        self.assertEqual(len(set(f.SLOTS)), len(f.SLOTS))
        for fold in (0, 1):
            table, n, old, short, total = f.compare(f.split(fold), f.split(1-fold))
            self.assertLess(short, old)
            self.assertEqual(total, short+n)
            for text in f.split(1-fold):
                frame = p.protect(f.shorten(text, table))
                check(frame, p.TALK, p.verify)
                self.assertEqual(f.expand(p.verify(frame), table), text)
            with self.assertRaises(ValueError):
                f.expand(d.encode("promise", "wait_platform", 7), table)
        with self.assertRaises(ValueError):
            f.expand("za", ())
