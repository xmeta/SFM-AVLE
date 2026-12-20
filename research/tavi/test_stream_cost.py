import unittest
from research.tavi import compact, stream_cost as sc


class StreamCost(unittest.TestCase):
    def test_concatenation(self):
        expected = [compact.from_index(i) for i in range(sc.N)]
        for mode, total in zip(sc.MODES, (34704, 41264, 32800, 32776)):
            stream = "".join(sc.encode(states, mode) for states in expected)
            self.assertEqual(len(stream), 2*total)
            self.assertEqual(sc.decode(stream, mode), expected)
            with self.assertRaises(ValueError):
                sc.decode(stream[-2:], mode)

    def test_boundary_mutation(self):
        short = sc.encode(compact.from_index(sc.HOT[0]), "short")
        long = sc.encode(compact.from_index(0), "short")
        stream = short + long + short
        for i in range(0, len(stream), 2):
            for cv in sc.CV:
                if cv != stream[i:i+2]:
                    with self.assertRaises(ValueError):
                        sc.decode(stream[:i] + cv + stream[i+2:], "short")
        for text in ("", short + long[:-2], "ka", "ka!!", "kaki"):
            with self.assertRaises(ValueError):
                sc.decode(text, "short")
