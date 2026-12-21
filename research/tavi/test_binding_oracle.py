import unittest

from research.tavi.binding_oracle import FiniteWorld, evaluate, evaluate_node
from research.tavi.semantic import Meaning, analyze
from research.tavi.unified import parse


def sample_world():
    return FiniteWorld(
        entities=frozenset({"alice", "bob", "carol", "bag1", "bag2", "book1"}),
        constants={"i": "alice", "you": "bob"},
        unary={
            "person": frozenset({"alice", "bob", "carol"}),
            "bag": frozenset({"bag1", "bag2"}),
            "book": frozenset({"book1"}),
        },
        binary={
            "meet": frozenset({("alice", "bob"), ("alice", "carol"), ("bob", "carol")}),
            "know": frozenset({("bob", "carol"), ("carol", "alice")}),
            "see": frozenset({("alice", "alice"), ("carol", "carol"), ("bob", "bag1")}),
            "designed_for": frozenset({("bag1", "book1")}),
            "contains": frozenset({("bag2", "book1")}),
        },
        props={"rain": True, "context_claim": False},
    )


class BindingOracleTests(unittest.TestCase):
    def test_multiple_local_gaps_counterexample(self):
        # Exact #244 counterexample on this finite world: person whom I meet AND you know.
        world = sample_world()
        text = "va ri pana me mafu mi re sira tu re"
        gold = frozenset(
            x for x in world.unary["person"]
            if (world.constants["i"], x) in world.binary["meet"]
            and (world.constants["you"], x) in world.binary["know"]
        )
        self.assertEqual(gold, frozenset({"carol"}))
        self.assertEqual(evaluate(text, world), gold)

    def test_self_relation(self):
        world = sample_world()
        text = "va ri pana miru re re"
        gold = frozenset(
            x for x in world.unary["person"]
            if (x, x) in world.binary["see"]
        )
        self.assertEqual(gold, frozenset({"alice", "carol"}))
        self.assertEqual(evaluate(text, world), gold)

    def test_nested_inner_and_outer_refs(self):
        world = FiniteWorld(
            entities=frozenset({"a", "b", "c"}),
            constants={"i": "a"},
            unary={"person": frozenset({"a", "b", "c"})},
            binary={
                "meet": frozenset({("a", "b"), ("a", "c"), ("b", "c")}),
                "see": frozenset({("b", "c"), ("c", "c")}),
                "know": frozenset({("c", "b")}),
            },
        )
        # Outer gap ru re = x, inner gap re = y:
        # person x such that I meet x AND there exists person y such that
        # x meets y AND x sees y AND y knows x.
        nested = "va ri pana me mafu mi re mafu re ri pana me miru ru re re sira re ru re"
        self.assertEqual(parse(nested).meaning()[0], "relative")
        gold = frozenset(
            x for x in world.unary["person"]
            if ("a", x) in world.binary["meet"]
            and any(
                (x, y) in world.binary["meet"]
                and (x, y) in world.binary["see"]
                and (y, x) in world.binary["know"]
                for y in world.unary["person"]
            )
        )
        self.assertEqual(gold, frozenset({"b"}))
        self.assertEqual(evaluate(nested, world), gold)

    def test_da_di_desugaring_equivalence_on_sample_world(self):
        world = sample_world()
        self.assertEqual(
            evaluate("va da buka kaba", world),
            evaluate("va ri kaba reka re buka", world),
        )
        self.assertEqual(evaluate("va da buka kaba", world), frozenset({"bag1"}))
        self.assertEqual(
            evaluate("va di buka kaba", world),
            evaluate("va ri kaba noka re buka", world),
        )
        self.assertEqual(evaluate("va di buka kaba", world), frozenset({"bag2"}))

    def test_negation_and_utterance_acts(self):
        world = sample_world()
        self.assertEqual(evaluate("va ta no me rani sena", world), ("assert", True))
        self.assertEqual(evaluate("va ta me no rani sena", world), ("assert", False))
        self.assertEqual(evaluate("va ke la rani no sena", world), ("question", True))

    def test_short_circuit_and_empty_head_still_rejected(self):
        world = sample_world()
        # False AND <unknown predicate> must still raise ValueError.
        with self.assertRaises(ValueError):
            evaluate("va ta me sena kiku mi buka", world)
        # True OR <unsupported modal> must still raise ValueError.
        with self.assertRaises(ValueError):
            evaluate("va ta so rani fo rani", world)
        # False BUT <unsupported modal> must still raise ValueError.
        with self.assertRaises(ValueError):
            evaluate("va ta la sena fo rani", world)
        # Relative clause with empty head candidate set must still validate its body.
        empty_bag_world = FiniteWorld(
            entities=frozenset({"alice"}),
            constants={"i": "alice"},
            unary={"bag": frozenset()},
        )
        with self.assertRaises(ValueError):
            evaluate("va ri kaba kiku mi re", empty_bag_world)

    def test_world_domain_validation_and_immutability(self):
        # Out-of-domain unary element rejected.
        with self.assertRaises(ValueError):
            FiniteWorld(entities=frozenset({"alice"}), unary={"person": frozenset({"ghost"})})
        # Out-of-domain binary pair rejected.
        with self.assertRaises(ValueError):
            FiniteWorld(entities=frozenset({"alice"}), binary={"see": frozenset({("alice", "ghost")})})
        # Non-bool proposition value rejected.
        with self.assertRaises(ValueError):
            FiniteWorld(entities=frozenset({"alice"}), props={"rain": 1})
        # Post-construction mutation blocked and caller dict mutation isolated.
        raw_unary = {"person": {"alice"}}
        world = FiniteWorld(entities=frozenset({"alice"}), unary=raw_unary)
        raw_unary["person"].add("ghost")
        self.assertEqual(world.unary["person"], frozenset({"alice"}))
        with self.assertRaises(TypeError):
            world.unary["person"] = frozenset()

    def test_env_domain_validation_and_namespace_collision(self):
        world = FiniteWorld(entities=frozenset({"alice"}))
        gap0 = Meaning("entity", "gap", (0,))
        # Valid in-domain binding succeeds.
        self.assertEqual(evaluate_node(gap0, world, ("alice",)), frozenset({"alice"}))
        # Out-of-domain entity in env is explicitly rejected.
        with self.assertRaises(ValueError):
            evaluate_node(gap0, world, ("ghost",))
        # Non-tuple env (e.g. bare string) is explicitly rejected.
        with self.assertRaises(ValueError):
            evaluate_node(gap0, world, "alice")
        # Name collision between constants and unary is explicitly rejected.
        with self.assertRaises(ValueError):
            FiniteWorld(
                entities=frozenset({"alice"}),
                constants={"person": "alice"},
                unary={"person": frozenset({"alice"})},
            )

    def test_negative_controls(self):
        world = sample_world()
        # Syntax-level rejections: 0 local gaps, unbound outer gap, capture inside da/di.
        for bad_syntax in (
            "va ri pana rani",
            "va ri pana mafu mi ru re",
            "va ri pana mafu mi da re kaba",
        ):
            with self.subTest(syntax=bad_syntax), self.assertRaises(ValueError):
                parse(bad_syntax)
        # Type-level rejection: multiple gaps accepted by parser, rejected by semantic analyzer.
        with self.assertRaises(ValueError):
            analyze("va ri buka me re re")
        # Out-of-scope modal operator explicitly rejected by finite oracle.
        with self.assertRaises(ValueError):
            evaluate("va fo rani", world)
        # Unknown predicate explicitly rejected (never coerced to False).
        with self.assertRaises(ValueError):
            evaluate("va ta kiku mi buka", world)


if __name__ == "__main__":
    unittest.main()
