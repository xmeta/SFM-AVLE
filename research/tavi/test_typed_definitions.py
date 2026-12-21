import unittest

from research.tavi.binding_oracle import FiniteWorld, evaluate_node
from research.tavi.dialogue_person import Frame
from research.tavi.semantic import E, Meaning, P, analyze
from research.tavi.typed_definitions import (
    Definition,
    LexiconSnapshot,
    MAX_DEFS,
    MAX_NODES,
    Session,
    TypedTurnFrame,
    UnknownAtomError,
    _compute_digest,
    breakeven_report,
    decode_synced_turn,
    encode_synced_turn,
    param,
    resolve_synced_turn,
)


def scene_world_a():
    return FiniteWorld(
        entities=frozenset({"alice", "bob", "carol"}),
        constants={"i": "alice", "you": "bob"},
        unary={"person": frozenset({"alice", "bob", "carol"})},
        binary={
            "meet": frozenset({("alice", "bob"), ("alice", "carol")}),
            "know": frozenset({("bob", "carol"), ("carol", "bob")}),
        },
    )


def scene_world_b():
    return FiniteWorld(
        entities=frozenset({"dave", "erin", "frank"}),
        constants={"i": "dave", "you": "erin"},
        unary={"person": frozenset({"dave", "erin", "frank"})},
        binary={
            "meet": frozenset({("dave", "frank")}),
            "know": frozenset({("erin", "frank")}),
        },
    )


class TypedDefinitionsTests(unittest.TestCase):
    def test_four_categories_and_composition(self):
        s = Session("s1")
        # 1. entity
        s.define_from_text("mi", "va da pani kopa")
        # 2. unary_predicate: meet(i, x) (valid semantic.RULES binary op `meet`)
        s.define(
            "pa",
            "unary_predicate",
            (E,),
            P,
            Meaning(P, "meet", (Meaning(E, "i"), param(0, E))),
        )
        # 3. binary_relation: mutual_know(x, y) := know(x, y) AND know(y, x)
        s.define(
            "ka",
            "binary_relation",
            (E, E),
            P,
            Meaning(
                P,
                "and",
                (
                    Meaning(P, "know", (param(0, E), param(1, E))),
                    Meaning(P, "know", (param(1, E), param(0, E))),
                ),
            ),
        )
        # 4. function: known_by(x) -> relative entity { y in person | x knows y }
        s.define(
            "ta",
            "function",
            (E,),
            E,
            Meaning(
                E,
                "relative",
                (
                    Meaning(E, "person"),
                    Meaning(P, "know", (param(0, E), Meaning(E, "gap", (0,)))),
                ),
            ),
        )
        # Evaluate calls on two distinct worlds (new-scene transfer).
        w_a, w_b = scene_world_a(), scene_world_b()
        self.assertTrue(evaluate_node(s.call("pa", Meaning(E, "you")), w_a))
        self.assertFalse(evaluate_node(s.call("pa", Meaning(E, "you")), w_b))
        self.assertEqual(evaluate_node(s.call("ta", Meaning(E, "you")), w_a), frozenset({"carol"}))
        self.assertEqual(evaluate_node(s.call("ta", Meaning(E, "you")), w_b), frozenset({"frank"}))
        self.assertTrue(
            evaluate_node(
                s.call("ka", Meaning(E, "you"), s.call("ta", Meaning(E, "you"))),
                w_a,
            )
        )
        self.assertFalse(
            evaluate_node(
                s.call("ka", Meaning(E, "you"), s.call("ta", Meaning(E, "you"))),
                w_b,
            )
        )

    def test_sync_spoken_and_dialogue_bidirectional(self):
        sender = Session("sync1")
        receiver = Session("sync1")
        sender.define_from_text("mi", "va da pani kopa")
        sender.define_from_text("pa", "va di @mi peko")
        receiver.sync_from(sender.snapshot())
        self.assertEqual(sender.state_digest(), receiver.state_digest())

        # Surface expansion works directly on receiver after sync_from (bidirectional).
        self.assertEqual(receiver.expand_text("va @mi"), "va da pani kopa")
        self.assertEqual(receiver.expand_text("va @pa"), "va di da pani kopa peko")

        # Sender -> Receiver spoken channel round-trip.
        frame_ab = encode_synced_turn(sender, "A", "B", "va pa doli tu mi @pa")
        speaker, listener, body, meaning = decode_synced_turn(frame_ab, receiver)
        self.assertEqual((speaker, listener), ("A", "B"))
        self.assertEqual(meaning, analyze("va pa doli tu mi di da pani kopa peko"))
        self.assertEqual(body, "va pa doli tu mi di da pani kopa peko")

        # Receiver -> Sender spoken channel round-trip using synced @mi.
        frame_ba = encode_synced_turn(receiver, "B", "A", "va pa doli tu mi @mi")
        speaker2, listener2, body2, _ = decode_synced_turn(frame_ba, sender)
        self.assertEqual((speaker2, listener2), ("B", "A"))
        self.assertEqual(body2, "va pa doli tu mi da pani kopa")

        # Dialogue grounding uses participant A/B and verifies matching state.
        grounded = resolve_synced_turn(Frame("A", "B"), sender, receiver, "va pa doli tu mi @mi")
        self.assertEqual(grounded.op, "request")
        self.assertEqual(grounded.args[0].args[0], Meaning(E, "participant", ("B",)))
        self.assertEqual(grounded.args[0].args[1], Meaning(E, "participant", ("A",)))

        # Quoted payload containing @mi is NOT expanded.
        self.assertEqual(sender.expand_text('va za "A @mi B"'), 'va za "A @mi B"')

    def test_sync_atomicity_on_invalid_snapshot(self):
        receiver = Session("atom1")
        receiver.define_from_text("mi", "va pani")
        before_snapshot = receiver.snapshot()
        before_digest = receiver.state_digest()

        # Build a snapshot with a valid digest where entry 2 is valid and entry 3 duplicates "mi".
        good_entry = Definition(
            def_id="def-2-pa",
            name="pa",
            category="entity",
            params=(),
            return_kind=E,
            body=Meaning(E, "cup"),
            surface="kopa",
        )
        bad_entry = Definition(
            def_id="def-3-dup",
            name="mi",
            category="entity",
            params=(),
            return_kind=E,
            body=Meaning(E, "box"),
            surface="peko",
        )
        entries = before_snapshot.entries + (good_entry, bad_entry)
        crafted = LexiconSnapshot(
            session_id="atom1",
            state_digest=_compute_digest("atom1", entries),
            entries=entries,
        )
        with self.assertRaises(ValueError):
            receiver.sync_from(crafted)
        # Receiver state must remain completely unchanged (no partial commit of `pa`).
        self.assertEqual(receiver.state_digest(), before_digest)
        self.assertEqual(receiver.snapshot(), before_snapshot)
        with self.assertRaises(ValueError):
            receiver.expand_text("va @pa")

    def test_sync_mismatches_rejected(self):
        s_a = Session("sync1")
        s_b = Session("sync1")
        s_other = Session("other")
        s_a.define_from_text("mi", "va pani")
        s_a.define_from_text("pa", "va kopa")
        # Reordered definitions produce a different digest.
        s_b.define_from_text("pa", "va kopa")
        s_b.define_from_text("mi", "va pani")
        s_other.define_from_text("mi", "va pani")
        s_other.define_from_text("pa", "va kopa")

        frame = encode_synced_turn(s_a, "A", "B", "va @mi")
        with self.assertRaises(ValueError):
            decode_synced_turn(frame, s_b)
        with self.assertRaises(ValueError):
            decode_synced_turn(frame, s_other)
        # Missing definition rejected.
        s_missing = Session("sync1")
        s_missing.define_from_text("mi", "va pani")
        with self.assertRaises(ValueError):
            decode_synced_turn(frame, s_missing)
        # Tampered spoken frame rejected.
        bad_frame = TypedTurnFrame(
            frame.session_id,
            frame.state_digest,
            frame.frame[:-2] + ("aa" if frame.frame[-2:] != "aa" else "bb"),
        )
        with self.assertRaises(ValueError):
            decode_synced_turn(bad_frame, s_a)
        # Cross-session sync rejected.
        with self.assertRaises(ValueError):
            s_other.sync_from(s_a.snapshot())
        # Surface inconsistent with IR body rejected.
        with self.assertRaises(ValueError):
            s_a.define("ka", "entity", (), E, Meaning(E, "water"), surface="kopa")

    def test_negative_controls_and_recursive_ir_validation(self):
        s = Session("neg1")
        # Undefined term.
        with self.assertRaises(ValueError):
            s.expand_text("va @mi")
        # Self-reference / cycle.
        with self.assertRaises(ValueError):
            s.define_from_text("mi", "va @mi")
        # Redefinition.
        s.define_from_text("mi", "va pani")
        with self.assertRaises(ValueError):
            s.define_from_text("mi", "va kopa")
        # Duplicate def_id.
        with self.assertRaises(ValueError):
            s.define("pa", "entity", (), E, Meaning(E, "water"), def_id="def-1-mi")
        # Unknown atomic concept rejected explicitly via origin flag.
        with self.assertRaises(UnknownAtomError):
            s.define("ka", "entity", (), E, Meaning(E, "water"), origin="new_atom")
        # Unregistered IR operator rejected even with origin="composition".
        with self.assertRaises(ValueError):
            s.define("ka", "entity", (), E, Meaning(E, "unknown_concept"))
        # Wrong child kind inside body rejected recursively.
        with self.assertRaises(ValueError):
            s.define("ke", "unary_predicate", (E,), P, Meaning(P, "meet", (Meaning(P, "rain"), param(0, E))))
        # Unbound gap inside definition body rejected.
        with self.assertRaises(ValueError):
            s.define("ta", "entity", (), E, Meaning(E, "gap", (0,)))
        # Valid predicate definition for call-time argument validation.
        s.define("no", "unary_predicate", (E,), P, Meaning(P, "meet", (Meaning(E, "i"), param(0, E))))
        # Open gap substituted into definition call rejected (capture prevention).
        with self.assertRaises(ValueError):
            s.call("no", Meaning(E, "gap", (0,)))
        # Unbound param in call argument rejected.
        with self.assertRaises(ValueError):
            s.call("no", param(0, E))
        # Unknown concept in call argument rejected.
        with self.assertRaises(ValueError):
            s.call("no", Meaning(E, "unknown_concept"))
        # Arity & type mismatch rejected.
        with self.assertRaises(ValueError):
            s.call("no")
        with self.assertRaises(ValueError):
            s.call("no", Meaning(P, "rain"))
        # Node expansion budget exceeded.
        big = Meaning(E, "water")
        for _ in range(MAX_NODES):
            big = Meaning(E, "relative", (big, Meaning(P, "meet", (Meaning(E, "gap", (0,)), Meaning(E, "gap", (0,))))))
        with self.assertRaises(ValueError):
            s.define("bu", "entity", (), E, big)

    def test_strict_tuple_args_and_immutability(self):
        s = Session("imm1")
        # Mutable list in Meaning.args rejected on define().
        mutable_args = [Meaning(E, "i"), param(0, E)]
        with self.assertRaises(ValueError):
            s.define("pa", "unary_predicate", (E,), P, Meaning(P, "meet", mutable_args))
        # Valid tuple definition stays immutable after registration.
        entry = s.define("pa", "unary_predicate", (E,), P, Meaning(P, "meet", (Meaning(E, "i"), param(0, E))))
        digest_before = s.state_digest()
        with self.assertRaises(TypeError):
            entry.body.args[0] = Meaning(E, "unknown_concept")
        self.assertEqual(s.state_digest(), digest_before)
        # Mutable list in Meaning.args rejected on call() arguments.
        with self.assertRaises(ValueError):
            s.call("pa", Meaning(E, "relative", [Meaning(E, "person"), Meaning(P, "rain")]))

    def test_breakeven_model(self):
        r1 = breakeven_report(def_cost_D=10, normal_len_L=8, ref_len_l=2, uses_n=2, sync_cost=2, repair_cost=0)
        self.assertEqual(r1["overhead"], 12)
        self.assertEqual(r1["net_saving"], 0)
        self.assertFalse(r1["profitable"])
        self.assertEqual(r1["min_uses_to_break_even"], 3)

        r2 = breakeven_report(def_cost_D=10, normal_len_L=8, ref_len_l=2, uses_n=3, sync_cost=2, repair_cost=0)
        self.assertTrue(r2["profitable"])
        self.assertEqual(r2["net_saving"], 6)

        r3 = breakeven_report(def_cost_D=10, normal_len_L=2, ref_len_l=3, uses_n=100)
        self.assertFalse(r3["profitable"])
        self.assertIsNone(r3["min_uses_to_break_even"])

    def test_max_defs_limit(self):
        s = Session("lim")
        consonants = "bcdfghjk"
        vowels = "aiueo"
        count = 0
        for c1 in consonants:
            for c2 in consonants:
                if count == MAX_DEFS:
                    break
                s.define_from_text(f"{c1}a{c2}{vowels[0]}", "va pani")
                count += 1
            if count == MAX_DEFS:
                break
        with self.assertRaises(ValueError):
            s.define_from_text("taki", "va pani")


if __name__ == "__main__":
    unittest.main()
