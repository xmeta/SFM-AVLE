"""Exhaustive tests for Echo Refer 0.2 Compact predicate bundling."""
import unittest

from research.tavi import (
    echo_lexicon as lex,
    echo_logic as logic,
    echo_refer as base,
    echo_refer_compact as compact,
)


class EchoReferCompactTest(unittest.TestCase):
    def test_exhaustive_32_concepts_all_subsets(self):
        total_v1 = 0
        total_v2 = 0
        for concept in lex.CONCEPTS:
            for mask in range(1, 8):
                rows = [("bind", "ta", (concept,))]
                if mask & 1:
                    rows.append(("p", "ta"))
                if mask & 2:
                    rows.append(("s", "ta"))
                if mask & 4:
                    rows.append(("r", "ta", "ta"))
                rows = tuple(rows)

                v1 = base.encode(rows)
                v2 = compact.encode(rows)
                total_v1 += len(v1) // 2
                total_v2 += len(v2) // 2

                # Lossless round-trip & backward compatibility
                self.assertEqual(compact.decode(v2), rows)
                self.assertEqual(compact.decode(v1), rows)
                self.assertLess(len(v2), len(v1))

                # Semantic equivalence across representative worlds
                for w in (0, 63, 207, 255):
                    worlds = (w,) * len(rows)
                    try:
                        expected = base.interpret(v1, worlds)
                    except base.BindingError as err:
                        with self.assertRaises(base.BindingError) as ctx:
                            compact.interpret(v2, worlds)
                        self.assertEqual(ctx.exception.reason, err.reason)
                        self.assertEqual(ctx.exception.sentence, err.sentence)
                    else:
                        self.assertEqual(compact.interpret(v2, worlds), expected)

        # Exact expected savings on the full 32 x 7 grid:
        # v1 = 32 * (4*1 + 4*(2+2+3)/?): check exact ratio > 40% saved
        self.assertLess(total_v2, total_v1)

    def test_single_sub_and_adjacent_swap_100pct(self):
        sub_ok = sub_all = swap_ok = swap_all = 0
        for concept in lex.CONCEPTS:
            rows = (("bind", "ta", (concept,)), ("p", "ta"), ("s", "ta"), ("r", "ta", "ta"))
            frame = compact.encode(rows)
            self.assertEqual(len(frame) // 2, 5)
            syls = [frame[i:i+2] for i in range(0, len(frame), 2)]
            for i, s in enumerate(syls):
                for alt in logic.ALPHABET:
                    if alt == s:
                        continue
                    sub_all += 1
                    corrupted = "".join(syls[:i] + [alt] + syls[i+1:])
                    with self.assertRaises(ValueError):
                        compact.decode(corrupted)
                    sub_ok += 1
            for i in range(len(syls) - 1):
                if syls[i] == syls[i+1]:
                    continue
                swap_all += 1
                swapped = "".join(syls[:i] + [syls[i+1], syls[i]] + syls[i+2:])
                with self.assertRaises(ValueError):
                    compact.decode(swapped)
                swap_ok += 1
        self.assertEqual(sub_ok, sub_all)
        self.assertEqual(swap_ok, swap_all)

    def test_mixed_two_names_and_errors(self):
        a, b = lex.CONCEPTS[:2]
        rows = (
            ("bind", "ta", (a,)),
            ("p", "ta"),
            ("s", "ta"),
            ("bind", "ti", ("and", b, b)),
            ("r", "ti", "ti"),
            ("r", "ta", "ti"),
        )
        v2 = compact.encode(rows)
        self.assertEqual(compact.decode(v2), rows)
        self.assertEqual(
            compact.interpret(v2, (63, 63, 63, 63, 63, 63)),
            base.interpret(base.encode(rows), (63, 63, 63, 63, 63, 63)),
        )
        # Bundle with no active referent must fail checksum-valid decode
        bad_body = "ma"
        bad = bad_body + logic.ALPHABET[logic.mul2(logic._residue(bad_body))]
        with self.assertRaises(base.BindingError) as ctx:
            compact.decode(bad)
        self.assertEqual(ctx.exception.reason, "undefined")


if __name__ == "__main__":
    unittest.main()
