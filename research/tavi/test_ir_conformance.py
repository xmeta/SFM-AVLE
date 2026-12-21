import unittest

from research.tavi.binding_oracle import FiniteWorld, evaluate_node
from research.tavi.ir_conformance import (
    EMBEDDING_STATUS,
    OPAQUE_LEGACY_OPS,
    classify_embedding,
    find_opaque_legacy_ops,
    inspect_layers,
)
from research.tavi.semantic import E, Meaning, P, analyze
from research.tavi.typed_definitions import Session as TypedSession, param
from research.tavi.unified import TAGS


def sample_world():
    return FiniteWorld(
        entities=frozenset({"alice", "bob", "water", "cup"}),
        constants={"i": "alice", "you": "bob"},
        unary={
            "person": frozenset({"alice", "bob"}),
            "water": frozenset({"water"}),
            "cup": frozenset({"cup"}),
        },
        binary={
            "meet": frozenset({("alice", "bob")}),
            "see": frozenset({("bob", "water")}),
            "designed_for": frozenset({("cup", "water")}),
        },
        props={"rain": True},
    )


class IRConformanceTests(unittest.TestCase):
    def test_all_unified_tags_explicitly_classified(self):
        # Every tag in unified.TAGS must have an explicit conformance status.
        self.assertEqual(set(EMBEDDING_STATUS.keys()), set(TAGS.values()))
        self.assertEqual(OPAQUE_LEGACY_OPS, frozenset({"binding", "chain", "refer", "daily"}))

    def test_opaque_legacy_forms_preserved_and_rejected_by_oracle_and_typed_defs(self):
        world = sample_world()
        session = TypedSession("ir239")
        legacy_cases = (
            ("xi", "mofekitapimikamamirakarafa", "bound", "binding"),
            ("xe", "kina mofekitapimikamamirakarafa mofekitikamamirakarafa", "sequence", "chain"),
            ("ze", "kapakasatama", "discourse", "refer"),
            ("zu", "pani", "utterance", "daily"),
        )
        seen_kinds = set()
        for tag, payload, expected_kind, expected_op in legacy_cases:
            text = f'va {tag} "{payload}"'
            meaning = analyze(text)
            self.assertEqual((meaning.kind, meaning.op), (expected_kind, expected_op))
            seen_kinds.add(expected_kind)
            self.assertEqual(classify_embedding(meaning), "opaque_legacy")
            self.assertEqual(find_opaque_legacy_ops(meaning), (expected_op,))

            # inspect_layers keeps type_error=None while explicitly flagging world_status=out_of_scope.
            report = inspect_layers(text, world=world)
            self.assertIsNone(report.type_error)
            self.assertEqual(report.world_status, "out_of_scope")
            self.assertEqual(report.opaque_legacy_ops, (expected_op,))

            # #244 finite-world oracle must explicitly reject opaque legacy forms.
            with self.assertRaises(ValueError):
                evaluate_node(meaning, world)

            # #245 typed definitions must explicitly reject opaque legacy forms as unregistered ops.
            with self.assertRaises(ValueError):
                session.define("pa", "entity", (), E, meaning)

        self.assertEqual(len(seen_kinds), 4)

    def test_three_layer_separation(self):
        world = sample_world()
        # 1. Hard type error: analysis fails, no warnings, world skipped.
        type_err = inspect_layers("va no pani", world=world)
        self.assertIsNotNone(type_err.type_error)
        self.assertIsNone(type_err.meaning)
        self.assertEqual(type_err.selection_warnings, ())
        self.assertEqual(type_err.world_status, "not_applicable")

        # 2. Advisory selection warning: valid type, warning present, world evaluation unaffected.
        # "water meets you" is type-valid, triggers "unusual agent", evaluates False in sample_world.
        warned = inspect_layers("va ta mafu pani tu", world=world)
        self.assertIsNone(warned.type_error)
        self.assertTrue(len(warned.selection_warnings) >= 1)
        self.assertEqual(warned.world_status, "evaluated")
        self.assertEqual(warned.world_value, ("assert", False))

        # 3. Clean valid turn with no warnings: evaluates cleanly in finite world.
        clean = inspect_layers("va ta mafu mi tu", world=world)
        self.assertIsNone(clean.type_error)
        self.assertEqual(clean.selection_warnings, ())
        self.assertEqual(clean.world_status, "evaluated")
        self.assertEqual(clean.world_value, ("assert", True))

        # 4. Valid type + out-of-scope modal operator: type_error=None, world_status=out_of_scope.
        modal = inspect_layers("va ta fo rani", world=world)
        self.assertIsNone(modal.type_error)
        self.assertEqual(modal.world_status, "out_of_scope")
        self.assertEqual(modal.opaque_legacy_ops, ())

    def test_connected_to_typed_definitions_and_binding_oracle(self):
        world = sample_world()
        session = TypedSession("conn239")
        session.define_from_text("mi", "va da pani kopa")
        report = inspect_layers("va @mi", world=world, session=session)
        self.assertIsNone(report.type_error)
        self.assertEqual(report.world_status, "evaluated")
        self.assertEqual(report.world_value, frozenset({"cup"}))

        # Typed predicate call (#245) agrees directly with #244 finite-world evaluation.
        session.define("pa", "unary_predicate", (E,), P, Meaning(P, "meet", (Meaning(E, "i"), param(0, E))))
        self.assertTrue(evaluate_node(session.call("pa", Meaning(E, "you")), world))

        # Undefined @term is caught in type_error layer without crashing world check.
        missing = inspect_layers("va @ka", world=world, session=session)
        self.assertIsNotNone(missing.type_error)
        self.assertEqual(missing.world_status, "not_applicable")


if __name__ == "__main__":
    unittest.main()
