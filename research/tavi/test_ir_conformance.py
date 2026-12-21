import unittest

from research.tavi import compact, language, protected
from research.tavi.binding_oracle import FiniteWorld, evaluate_node
from research.tavi.concepts import context, join, scope
from research.tavi.ir_conformance import (
    EMBEDDING_STATUS,
    OPAQUE_LEGACY_OPS,
    _classify_world_error,
    classify_embedding,
    find_opaque_legacy_ops,
    find_unsupported_oracle_ops,
    inspect_layers,
)
from research.tavi.semantic import E, Meaning, P, analyze
from research.tavi.typed_definitions import Session as TypedSession, _validate_ir, param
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
    def test_all_unified_tags_and_number_ops_lowered_and_classified(self):
        self.assertEqual(set(EMBEDDING_STATUS.keys()), set(TAGS.values()))
        self.assertEqual(OPAQUE_LEGACY_OPS, frozenset({"binding", "chain", "refer", "daily"}))

        clause = scope.Clause("all_rows", "some_cols", "reported", "yes")
        expr = join.Join(clause, clause, "cell", "and")
        data = context.pack((expr,), [[scope.Cell(True, None, None)]])
        states = (1, 0, 0, 0, 0, 0, 0, 0)

        samples = {
            "name": 'va za "Tokyo"',
            "loan": 'va zi "cafe"',
            "scope": 'va xa "kapakakapa"',
            "binding": 'va xi "mofekitapimikamamirakarafa"',
            "chain": 'va xe "kina mofekitapimikamamirakarafa mofekitikamamirakarafa"',
            "physical": f'va xo "{language.encode(states)}"',
            "daily": 'va zu "pani"',
            "number": 'va xu "gu"',
            "refer": 'va ze "kapakasatama"',
            "join": f'va vo "{join.pack(expr)}"',
            "context": f'va zo "{data}"',
            "compact": f'va vi "{compact.encode(states)}"',
            "checked16": f'va ve "{protected.encode(states)}"',
            "checked40": f'va vu "{protected.encode(states, wide=True)}"',
        }
        self.assertEqual(set(samples.keys()), set(TAGS.values()))
        for tag_name, text in samples.items():
            with self.subTest(tag=tag_name):
                meaning = analyze(text)
                self.assertEqual(classify_embedding(meaning), EMBEDDING_STATUS[tag_name])

        # Number arithmetic, comparison, and count expressions all classify as lowered_common_ir.
        for num_expr in (
            "gu", "lagugi", "ligugi", "lugugi", "legugi",
            "zagugi", "zigugi", "zugugi", "zegugi", "zogugi", "logugi",
            "ha", "higu", "hugu", "hegu",
        ):
            with self.subTest(number_expr=num_expr):
                meaning = analyze(f'va xu "{num_expr}"')
                self.assertEqual(classify_embedding(meaning), "lowered_common_ir")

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

            # inspect_layers keeps type_error=None and classifies world_error_kind='opaque_legacy'.
            report = inspect_layers(text, world=world)
            self.assertIsNone(report.type_error)
            self.assertEqual(report.world_status, "out_of_scope")
            self.assertEqual(report.world_error_kind, "opaque_legacy")
            self.assertEqual(report.opaque_legacy_ops, (expected_op,))

            # #244 finite-world oracle must explicitly reject opaque legacy forms.
            with self.assertRaises(ValueError):
                evaluate_node(meaning, world)

            # #245 typed definitions must reject specifically as an unregistered IR operator
            # (not merely due to top-level return_kind mismatch).
            with self.assertRaisesRegex(ValueError, "unknown or unregistered IR operator"):
                _validate_ir(meaning, params=(), depth=0, budget=[0])
            with self.assertRaisesRegex(ValueError, "unknown or unregistered IR operator"):
                session.define("pa", "unary_predicate", (E,), P, Meaning(P, "not", (meaning,)))

        self.assertEqual(len(seen_kinds), 4)

    def test_three_layer_separation_and_error_kinds(self):
        world = sample_world()
        # 1. Hard type error: analysis fails, no warnings, world skipped.
        type_err = inspect_layers("va no pani", world=world)
        self.assertIsNotNone(type_err.type_error)
        self.assertIsNone(type_err.meaning)
        self.assertEqual(type_err.selection_warnings, ())
        self.assertEqual(type_err.world_status, "not_applicable")
        self.assertIsNone(type_err.world_error_kind)

        # 2. Advisory selection warning: valid type, warning present, world evaluation unaffected.
        warned = inspect_layers("va ta mafu pani tu", world=world)
        self.assertIsNone(warned.type_error)
        self.assertTrue(len(warned.selection_warnings) >= 1)
        self.assertEqual(warned.world_status, "evaluated")
        self.assertEqual(warned.world_value, ("assert", False))
        self.assertIsNone(warned.world_error_kind)

        # 3. Clean valid turn with no warnings: evaluates cleanly in finite world.
        clean = inspect_layers("va ta mafu mi tu", world=world)
        self.assertIsNone(clean.type_error)
        self.assertEqual(clean.selection_warnings, ())
        self.assertEqual(clean.world_status, "evaluated")
        self.assertEqual(clean.world_value, ("assert", True))
        self.assertIsNone(clean.world_error_kind)

        # 4. Out-of-scope utterance act -> world_error_kind='unsupported_operator'.
        propose = inspect_layers("va po rani", world=world)
        self.assertIsNone(propose.type_error)
        self.assertEqual(propose.world_status, "out_of_scope")
        self.assertEqual(propose.world_error_kind, "unsupported_operator")

        # 5. Unknown world symbol -> world_error_kind='unknown_symbol'.
        unknown = inspect_layers("va ta kiku mi buka", world=world)
        self.assertIsNone(unknown.type_error)
        self.assertEqual(unknown.world_status, "out_of_scope")
        self.assertEqual(unknown.world_error_kind, "unknown_symbol")

        # 6. Modal `fo` (`probably`) explicitly classified as unsupported_operator (not unknown_symbol).
        modal = inspect_layers("va ta fo rani", world=world)
        self.assertIsNone(modal.type_error)
        self.assertEqual(modal.world_status, "out_of_scope")
        self.assertEqual(modal.world_error_kind, "unsupported_operator")
        self.assertEqual(find_unsupported_oracle_ops(modal.meaning), ("probably",))

        # 7. Fallback evaluation_error branch verified explicitly.
        self.assertEqual(_classify_world_error("unbound gap index 0 at depth 0"), "evaluation_error")

    def test_connected_to_typed_definitions_and_binding_oracle(self):
        world = sample_world()
        session = TypedSession("conn239")
        session.define_from_text("mi", "va da pani kopa")
        report = inspect_layers("va @mi", world=world, session=session)
        self.assertIsNone(report.type_error)
        self.assertEqual(report.world_status, "evaluated")
        self.assertEqual(report.world_value, frozenset({"cup"}))
        self.assertIsNone(report.world_error_kind)

        # Typed predicate call (#245) agrees directly with #244 finite-world evaluation.
        session.define("pa", "unary_predicate", (E,), P, Meaning(P, "meet", (Meaning(E, "i"), param(0, E))))
        self.assertTrue(evaluate_node(session.call("pa", Meaning(E, "you")), world))

        # Undefined @term is caught in type_error layer without crashing world check.
        missing = inspect_layers("va @ka", world=world, session=session)
        self.assertIsNotNone(missing.type_error)
        self.assertEqual(missing.world_status, "not_applicable")
        self.assertIsNone(missing.world_error_kind)


if __name__ == "__main__":
    unittest.main()
