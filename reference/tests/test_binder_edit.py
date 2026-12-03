import unittest
from research.tavi import binder_edit as b


class BinderEditTest(unittest.TestCase):
    def test_census(self):
        result = b.run()
        for mode, before, after, insert, subs, slots in (
            ("named", 154368, 182016, 9216, 0, [0, 0, 0, 0]),
            ("absolute", 112896, 126720, 4608, 6912, [3456, 2304, 1152, 0]),
            ("relative", 112896, 126720, 4608, 6912, [0, 1152, 2304, 3456]),
        ):
            self.assertEqual(result[mode], {
                "episodes": 4608, "before_bytes": before, "after_bytes": after,
                "insert_tokens": insert, "substitutions": subs,
                "by_slot": slots, "aligned_edits": insert + subs})

    def test_fixed_witness(self):
        # Insertion before all old binders: absolute renumbers all references,
        # relative renumbers none. Names keep stable identities, not positions.
        original = (("A", "forall"), ("A", "exists"), ("B", "forall"))
        before = list(enumerate(original))
        after = [(3, ("B", "exists"))] + before
        expected = (("B", "exists"),) + original, (3, 1, 2), False
        for mode, a, z in (
            ("named", "da ba pu bi tu ca mu ro mu pu tu",
             "da ci nu ba pu bi tu ca mu ro mu pu tu"),
            ("absolute", "da ba bi ca ro mu pu tu",
             "da ci ba bi ca ro nu tu mu"),
            ("relative", "da ba bi ca ro pu mu tu",
             "da ci ba bi ca ro pu mu tu"),
        ):
            self.assertEqual(b.encode(mode, before, (2, 0, 1), False), a)
            self.assertEqual(b.encode(mode, after, (2, 0, 1), False), z)
            self.assertEqual(b.decode(mode, z), expected)

    def test_reject(self):
        for mode, text in (
            ("named", "da ba pu bi pu ca mu ro pu tu mu"),
            ("named", "da ba pu bi tu ca mu ci nu ro pu tu nu"),
            ("absolute", "da ba bi ca ro pu tu nu"),
            ("relative", "da ba bi ca ro pu pu mu"),
            ("absolute", "da ba bi ca  ro pu tu mu"),
        ):
            with self.subTest(mode=mode, text=text), self.assertRaises(ValueError):
                b.decode(mode, text)


if __name__ == "__main__":
    unittest.main()
