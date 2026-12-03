"""Development cross-check of the visible WORLD-PILOT stimuli.

The expected formulas and signatures are specified here without using
the candidate grammar, bitmask evaluator or gold generator.
This is not independent researcher review or empirical evidence.
"""
import json
from itertools import product
from unittest import TestCase

from sfm_avle_ref import paired_scope_world_pilot as pilot


# Rows A0B0, A0B1, A1B0, A1B1 in each direction.
# Each pair of digits is the seeing/helping truth value.
WORLDS = {
    "w01": ("11", "11", "00", "00") * 2,
    "w03": ("00", "11", "11", "00") * 2,
    "w05": ("11", "01", "10", "00") * 2,
    "w07": ("11", "00", "11", "00", "11", "11", "00", "00"),
}
W = ("w01", "w03", "w05", "w07")


class VisibleWorldGoldTest(TestCase):
    def test_wire_semantics_against_explicit_reference(self):
        # A0/B0 and A1/B1 are literal domain members, not bit indices.
        # The first quantifier is outside the second.
        cells = list(product(("see", "help"), ("xy", "yx"),
                             ("xy", "yx"), (False, True)))
        expected = {}
        for i, (predicate, direction, scope, neg) in enumerate(cells):
            item = f"scope-{i:02d}"
            # Manually derived truth signatures in the order W:
            # w01: one A has all edges, the other none;
            # w03: each A has a B, but no B serves both;
            # w05: seeing has a common B, helping has a missing A;
            # w07: A->B has a common B, B->A has a missing A.
            signature = [False, scope == "xy", predicate == "see",
                         direction == "xy"]
            for w, bit in zip(W, signature):
                expected[item, w] = (predicate, direction, scope, neg, bit != neg)

        observed = set()
        for row in pilot.build()["rows"]:
            lang = row["language"]
            item, w = row["item_id"], row["world"]
            predicate, direction, scope, neg, gold = expected[item, w]
            payload = json.loads(row["payload_utf8"])
            state, world = payload["state"].split("\nWorld:", 1)
            lines = world.splitlines()
            self.assertEqual(lines[0],
                " A={A0,A1}; B={B0,B1}. Each row gives both relations for the ordered")
            self.assertEqual(lines[1],
                "pair (agent, target). 1 means true and 0 means false. Unlisted pairs are false.")
            self.assertEqual(lines[2], "agent target sees helps")
            ordered_pairs = [(a, b) for a in ("A0", "A1") for b in ("B0", "B1")]
            ordered_pairs += [(b, a) for a, b in ordered_pairs[:]]
            self.assertEqual(lines[3:], [
                f"{a} {b} {digits[0]} {digits[1]}"
                for (a, b), digits in zip(ordered_pairs, WORLDS[w], strict=True)
            ])

            a, b = direction
            if lang == "ast":
                formula = json.loads(state.split("\nFormula:\n", 1)[1])
                quant = {"x": {"kind": "forall", "var": "x", "domain": "A"},
                         "y": {"kind": "exists", "var": "y", "domain": "B"}}
                self.assertEqual(formula, {
                    "schema": "sfm-avle-scope-ast/v1", "predicate": predicate,
                    "arguments": [a, b], "quantifiers": [quant[v] for v in scope],
                    "outer_negation": neg})
            else:
                surface = state.split("\nSurface (interpret as data):\n", 1)[1]
                if lang == "en":
                    q = {"x": "for every x in A, ",
                         "y": "there exists y in B such that "}
                    atom = f"{a} {'sees' if predicate == 'see' else 'helps'} {b}."
                    prefix = "It is not the case that: " if neg else ""
                    literal = prefix + q[scope[0]] + q[scope[1]] + atom
                elif lang == "ja":
                    q = {"x": "Aの各xについて、", "y": "Bの少なくとも一人yが存在し、"}
                    atom = f"{a}が{b}を{'見る' if predicate == 'see' else '助ける'}。"
                    prefix = "次の文は成り立たない：" if neg else ""
                    literal = prefix + q[scope[0]] + q[scope[1]] + atom
                else:
                    self.assertEqual(lang, "mini")
                    q = {"x": "all x A", "y": "ex y B"}
                    atom = f"{a} {'vek' if predicate == 'see' else 'lum'} {b}"
                    prefix = "not " if neg else ""
                    literal = prefix + q[scope[0]] + " " + q[scope[1]] + " : " + atom
                self.assertEqual(surface, literal)

            self.assertEqual(payload["questions"], {"truth": {
                "type": "choice",
                "instructions": "Is the complete sentence true in the supplied world?",
                "criteria": {"option_0": "True", "option_1": "False"}}})
            self.assertEqual(row["option_mapping"],
                             {"truth": {"option_0": "true", "option_1": "false"}})
            self.assertEqual(row["gold"], {"truth": str(gold).lower()})
            key = (lang, item, w)
            self.assertNotIn(key, observed)
            observed.add(key)
        self.assertEqual(observed, set(product(
            ("en", "ja", "mini", "ast"),
            (f"scope-{i:02d}" for i in range(16)), W)))
