import unittest

from research.tavi.concepts import binding, chain, join, scope


def statement(root, rows=(1, 2, 3), cols=(4, 5, 6, 7)):
    queries = [join.unpack(t) for t in ("maminapi", "mamisami", "mamirani")]
    table = [[scope.Cell(None, True, False)] * len(cols) for _ in rows]
    return root, (rows, cols), queries, table


class Chain(unittest.TestCase):
    def test_first_anchor_and_cost(self):
        statements = [statement(k) for k in ("observes", "confirms", "endorses")]
        encoded = chain.pack(statements)
        self.assertEqual(sum(len(binding.pack(*s)) for s in statements), 93 * 2)
        self.assertEqual(sum(map(len, encoded)), 83 * 2)
        statements[1] = statement("confirms", cols=(7, 6, 5, 4))
        wire = chain.pack(statements)
        self.assertEqual([scope.COMPACT.index(p[6:8]) for p in wire[2:]], [1, 3])
        self.assertEqual(chain.unpack(wire), tuple(binding.unpack(binding.pack(*s))
                                                   for s in statements))
        for n in (0, 1, 17):
            with self.assertRaises(ValueError):
                chain.pack(statements[:1] * n)
        statements_wire = chain.pack(statements[:1] * 16)
        self.assertEqual(len(chain.unpack(statements_wire)), 16)
        with self.assertRaises(ValueError):
            chain.unpack(statements_wire[:-1])

    def test_resealed_invalid_references(self):
        first = binding.pack(*statement("observes"))
        for item, mask in ((statement("observes"), 0), (statement("source"), 1),
                           (statement("observes", rows=(1,)), 1), (statement("observes"), 4)):
            raw = binding.pack(*item)
            pos = 6 + (len(item[1][0]) * 2 if mask == 1 else 0)
            part = raw[:6] + scope.COMPACT[mask] + raw[pos:]
            header = scope.COMPACT[1] + chain._seal((first, part))
            with self.assertRaises(ValueError):
                chain.unpack((header, first, part))

    def test_single_substitutions(self):
        wire = chain.pack([statement("observes"), statement("endorses")])
        for i, part in enumerate(wire):
            for pos in range(0, len(part), 2):
                for cv in scope.COMPACT:
                    if cv != part[pos:pos+2]:
                        damaged = part[:pos] + cv + part[pos+2:]
                        with self.assertRaises(ValueError):
                            chain.unpack(wire[:i] + (damaged,) + wire[i+1:])

    def test_selection(self):
        for items, expected in (
            ([statement("observes"), statement("confirms")], "chain"),
            ([statement("observes"), statement("source")], "binding"),
            ([statement("observes"), statement("member")], "binding"),
        ):
            mode, wire = chain.choose(items)
            self.assertEqual(mode, expected)
            baseline = tuple(binding.pack(*s) for s in items)
            self.assertLessEqual(sum(map(len, wire)), sum(map(len, baseline)))
            resolved = chain.unpack(wire) if mode == "chain" else tuple(map(binding.unpack, wire))
            self.assertEqual(resolved, tuple(map(binding.unpack, baseline)))
