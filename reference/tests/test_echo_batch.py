from itertools import combinations, groupby, product
import unittest

from research.tavi import echo_batch, echo_logic as logic, echo_lexicon as lex
from research.tavi import defined_concept as gold


def run(index, count):
    return [(lex.CONCEPTS[index], lex.CONTEXTS[i % 4]) for i in range(count)]


class BatchTest(unittest.TestCase):
    def check_requests(self, requests):
        text = logic.encode_requests(requests)
        frames = logic.decode(text)
        resolved = lex.resolve(frames)
        actual = [resolved[t] for t, in frames if t[0] != "define"]
        expected = [("q", q, (op, ("s", 0), gold.expected_ast(c)))
                    for c, (q, op) in requests]
        self.assertEqual(actual, expected)
        return len(text)//2, sum(t[0] == "define" for t, in frames)

    def test_frequency(self):
        for i, n in product(range(32), range(1, 13)):
            cost, definitions = self.check_requests(run(i, n))
            self.assertEqual(cost, (4, 4, 7, 7, 10, 10, 10, 10, 13, 13, 13, 13)[n-1])
            self.assertEqual(definitions, int(n >= 7))

    def test_selection(self):
        requests = sum((run(i, n) for i, n in enumerate((3, 11, 12, 8, 9, 7))), [])
        requests += run(0, 3) + run(1, 1) + run(0, 8)
        # Exhaustive subset reference with dynamic programming for each run.
        def cost(chosen):
            words = len(chosen)
            for c, rows in groupby(requests, key=lambda row: row[0]):
                width = 4 if c in chosen else 2
                dp = [0]
                for _ in rows:
                    dp.append(1 + min(dp[-width:]))
                words += dp[-1]
            return 3*words + 1, len(chosen)

        self.assertEqual(self.check_requests(requests),
                         min(cost(subset) for k in range(5)
                             for subset in combinations(lex.CONCEPTS[:6], k)))
        self.assertEqual(self.check_requests((run(0, 1)+run(1, 1))*12), (73, 0))

    def test_codebook(self):
        codes, groups = echo_batch.tables(tuple(logic.WORDS))
        self.assertEqual((len(codes), len(groups)), (1856, 1856))
        definitions = tuple((("define", c),) for c in lex.CONCEPTS[:4])
        prefix = logic.encode(definitions)[:-2]

        def frame(body):
            return body + logic.ALPHABET[logic.mul2(logic._residue(body))]

        for group, word in codes.items():
            self.assertEqual(logic.decode(frame(prefix + word)),
                             definitions + tuple((t,) for t in group))
        with self.assertRaises(ValueError):
            logic.decode(frame(logic.OPS["not"] + next(iter(groups))))
        with self.assertRaises(ValueError):
            logic.decode(frame(next(w for g, w in codes.items() if g[0][0] == "use")))
        for bad in ([], [((), lex.CONTEXTS[0])], [(lex.CONCEPTS[0], ())]):
            with self.assertRaises(ValueError):
                logic.encode_requests(bad)

    def test_compact_codec(self):
        from research.tavi import echo_batch_codec as codec

        ops = tuple(logic.WORDS)
        codes, groups = echo_batch.tables(ops)
        for syllables in product(logic.ALPHABET, repeat=3):
            word = "".join(syllables)
            if word in groups:
                group = codec.decode_group(word, ops)
                self.assertEqual(group, groups[word])
                self.assertEqual(codec.encode_group(group, ops), word)
            else:
                with self.assertRaises(ValueError):
                    codec.decode_group(word, ops)
        for index in (False, 1.0, -1, 4):
            with self.assertRaises(ValueError):
                codec.encode_group((("use", (index, "all", "and")),) * 2, ops)
        for bad in ("ka", "kaka", "kakaka!", "xakaka"):
            with self.assertRaises(ValueError):
                codec.decode_group(bad, ops)
        with self.assertRaises(ValueError):
            codec.encode_group((next(iter(codes))[0], next(reversed(codes))[0]), ops)

    def test_truth(self):
        requests = run(0, 8) + run(1, 2)
        text = logic.encode_requests(requests)
        for mask in range(256):
            self.assertEqual(logic.interpret(text, None, None, None, concept_mask=mask),
                             tuple(("assert", gold.gold_request(c, ctx, mask))
                                   for c, ctx in requests))
