"""Unit tests for research/tavi/ila_everyday_eval.py (#225)."""

from fractions import Fraction
import math
import unittest

from research.tavi.ila_everyday_eval import (
    DOMAINS,
    SPEECH_ACTS,
    BasicItemResult,
    DialogueResult,
    build_synthetic_8domain_panel,
    evaluate_panel,
    run_discriminative_controls,
)


class IlaEverydayEvalTest(unittest.TestCase):
    def test_eight_domains_and_speech_acts_defined(self) -> None:
        self.assertEqual(len(DOMAINS), 8)
        self.assertEqual(len(SPEECH_ACTS), 8)

    def test_discriminative_controls_all_rejected(self) -> None:
        controls = run_discriminative_controls()
        self.assertEqual(len(controls), 5)
        for name, rejected in controls.items():
            self.assertTrue(rejected, f"Control failed to reject: {name}")

    def test_faithful_canned_phrase_not_rejected_by_form_alone(self) -> None:
        item = BasicItemResult(
            item_id="b_faithful_canned",
            domain="emotion_smalltalk",
            speech_act="thanks",
            channel="text",
            actor="human",
            expression_kind="canned",
            status="measured",
            intent_preserved=True,
            required_info_preserved=True,
            intent_inverted=False,
            critical_misunderstanding=False,
            utterance_units=2,
            first_try_success=True,
            post_repair_success=True,
            generalization_passed=True,
        )
        self.assertTrue(item.succeeded)

    def test_full_8domain_scoring_and_combined(self) -> None:
        basic, dialogue = build_synthetic_8domain_panel(
            channel="text", actor="human", source_split="dev"
        )
        report = evaluate_panel(
            basic,
            dialogue,
            expected_channel="text",
            expected_actor="human",
            expected_split="dev",
            expected_basic_ids=[x.item_id for x in basic],
            expected_dialogue_ids=[x.dialogue_id for x in dialogue],
        )
        self.assertTrue(report.panel_complete)
        self.assertEqual(report.basic_measurement_rate, Fraction(1, 1))
        self.assertEqual(report.dialogue_measurement_rate, Fraction(1, 1))
        self.assertEqual(report.overall_measurement_rate, Fraction(1, 1))
        self.assertEqual(report.basic_score_b, Fraction(1, 1))
        self.assertEqual(report.dialogue_score_d, Fraction(1, 1))
        self.assertEqual(report.combined_bd_product, Fraction(1, 1))
        self.assertAlmostEqual(report.combined_score, 100.0)
        self.assertEqual(report.basic_domain_min, Fraction(1, 1))
        self.assertEqual(report.dialogue_domain_min, Fraction(1, 1))
        self.assertEqual(report.critical_misunderstanding_rate, Fraction(0, 1))
        self.assertEqual(report.dedicated_basic_count, 4)
        self.assertEqual(report.compositional_basic_count, 4)
        self.assertEqual(report.dedicated_avg_utterance_units, Fraction(4, 1))
        self.assertEqual(report.compositional_avg_utterance_units, Fraction(7, 1))
        self.assertEqual(report.first_try_success_rate, Fraction(15, 16))
        self.assertEqual(report.post_repair_success_rate, Fraction(1, 1))

    def test_unmeasured_dialogue_leaves_combined_none(self) -> None:
        basic, _ = build_synthetic_8domain_panel(
            channel="speech",
            actor="human",
            source_split="eval",
            include_dialogues=False,
        )
        report = evaluate_panel(
            basic,
            [],
            expected_channel="speech",
            expected_actor="human",
            expected_split="eval",
            expected_basic_ids=[x.item_id for x in basic],
        )
        self.assertFalse(report.fixed_panel_verified)
        self.assertFalse(report.panel_complete)
        self.assertEqual(report.basic_score_b, Fraction(1, 1))
        self.assertIsNone(report.dialogue_score_d)
        self.assertIsNone(report.combined_bd_product)
        self.assertIsNone(report.combined_score)

    def test_unmeasured_gates_aggregate_scores_while_unexpressible_fails(self) -> None:
        basic, dialogue = build_synthetic_8domain_panel(
            channel="text", actor="machine", source_split="eval"
        )
        basic.append(
            BasicItemResult(
                item_id="b_unmeasured",
                domain="people_relationships",
                speech_act="question",
                channel="text",
                actor="machine",
                expression_kind="unexpressed",
                status="unmeasured",
                intent_preserved=False,
                required_info_preserved=False,
                intent_inverted=False,
                critical_misunderstanding=False,
                utterance_units=0,
                first_try_success=False,
                post_repair_success=False,
                source_split="eval",
            )
        )
        basic.append(
            BasicItemResult(
                item_id="b_unexpressible",
                domain="people_relationships",
                speech_act="question",
                channel="text",
                actor="machine",
                expression_kind="unexpressed",
                status="unexpressible",
                intent_preserved=False,
                required_info_preserved=False,
                intent_inverted=False,
                critical_misunderstanding=False,
                utterance_units=0,
                first_try_success=False,
                post_repair_success=False,
                source_split="eval",
            )
        )
        report = evaluate_panel(
            basic,
            dialogue,
            expected_channel="text",
            expected_actor="machine",
            expected_split="eval",
        )
        self.assertFalse(report.panel_complete)
        self.assertEqual(report.unmeasured_basic_count, 1)
        self.assertEqual(report.unexpressible_basic_count, 1)
        self.assertEqual(report.basic_measurement_rate, Fraction(9, 10))
        self.assertEqual(
            report.basic_domain_rates["people_relationships"], Fraction(1, 2)
        )
        self.assertEqual(report.basic_domain_denom_counts["people_relationships"], 2)
        # Gated because unmeasured_basic_count > 0.
        self.assertIsNone(report.basic_score_b)
        self.assertIsNone(report.combined_score)

    def test_unexpressible_only_counts_as_failure_in_complete_panel(self) -> None:
        basic, dialogue = build_synthetic_8domain_panel(
            channel="text", actor="machine", source_split="eval"
        )
        basic.append(
            BasicItemResult(
                item_id="b_unexpressible",
                domain="people_relationships",
                speech_act="question",
                channel="text",
                actor="machine",
                expression_kind="unexpressed",
                status="unexpressible",
                intent_preserved=False,
                required_info_preserved=False,
                intent_inverted=False,
                critical_misunderstanding=False,
                utterance_units=0,
                first_try_success=False,
                post_repair_success=False,
                source_split="eval",
            )
        )
        report = evaluate_panel(
            basic,
            dialogue,
            expected_channel="text",
            expected_actor="machine",
            expected_split="eval",
            expected_basic_ids=[x.item_id for x in basic],
            expected_dialogue_ids=[x.dialogue_id for x in dialogue],
        )
        self.assertTrue(report.fixed_panel_verified)
        self.assertTrue(report.panel_complete)
        self.assertEqual(report.basic_measurement_rate, Fraction(1, 1))
        self.assertEqual(report.basic_score_b, Fraction(15, 16))
        self.assertAlmostEqual(
            report.combined_score, 100.0 * math.sqrt(15.0 / 16.0)
        )

    def test_duplicate_and_expected_id_validation(self) -> None:
        basic, dialogue = build_synthetic_8domain_panel(
            channel="text", actor="human", source_split="dev"
        )
        with self.assertRaisesRegex(ValueError, "Duplicate basic item_id"):
            evaluate_panel(
                [*basic, basic[0]],
                dialogue,
                expected_channel="text",
                expected_actor="human",
                expected_split="dev",
            )
        with self.assertRaisesRegex(ValueError, "Basic panel ID mismatch"):
            evaluate_panel(
                basic[:-1],
                dialogue,
                expected_channel="text",
                expected_actor="human",
                expected_split="dev",
                expected_basic_ids=[x.item_id for x in basic],
            )

    def test_channel_actor_and_split_mixing_rejected(self) -> None:
        basic, dialogue = build_synthetic_8domain_panel(
            channel="text", actor="human", source_split="dev"
        )
        mixed_channel = [
            *dialogue[:-1],
            DialogueResult(**{**dialogue[-1].__dict__, "channel": "speech"}),
        ]
        with self.assertRaisesRegex(ValueError, "Channel mismatch"):
            evaluate_panel(
                basic,
                mixed_channel,
                expected_channel="text",
                expected_actor="human",
                expected_split="dev",
            )

        mixed_actor = [
            *basic[:-1],
            BasicItemResult(**{**basic[-1].__dict__, "actor": "machine"}),
        ]
        with self.assertRaisesRegex(ValueError, "Actor mismatch"):
            evaluate_panel(
                mixed_actor,
                dialogue,
                expected_channel="text",
                expected_actor="human",
                expected_split="dev",
            )

        mixed_split = [
            *basic[:-1],
            BasicItemResult(**{**basic[-1].__dict__, "source_split": "eval"}),
        ]
        with self.assertRaisesRegex(ValueError, "Split mismatch"):
            evaluate_panel(
                mixed_split,
                dialogue,
                expected_channel="text",
                expected_actor="human",
                expected_split="dev",
            )

    def test_success_flag_invariants(self) -> None:
        with self.assertRaisesRegex(ValueError, "must be False when status"):
            BasicItemResult(
                item_id="bad_unexpressible",
                domain="time_schedule",
                speech_act="question",
                channel="text",
                actor="human",
                expression_kind="unexpressed",
                status="unexpressible",
                intent_preserved=False,
                required_info_preserved=False,
                intent_inverted=False,
                critical_misunderstanding=False,
                utterance_units=0,
                first_try_success=True,
                post_repair_success=False,
            )

        with self.assertRaisesRegex(ValueError, "requires turns_used >= 1"):
            DialogueResult(
                dialogue_id="bad_turns_zero",
                domain="time_schedule",
                speech_act="question",
                channel="text",
                actor="human",
                turn_budget=3,
                turns_used=0,
                status="measured",
                requires_communication=True,
                total_utterance_units=5,
                goal_achieved=True,
                first_try_success=True,
                post_repair_success=True,
                critical_misunderstanding=False,
                stale_state_executed=False,
                referent_matched=True,
                state_before=(("x", "1"),),
                state_after=(("x", "2"),),
                expected_state=(("x", "2"),),
            )

        with self.assertRaisesRegex(ValueError, "require final success"):
            DialogueResult(
                dialogue_id="bad_over_budget",
                domain="time_schedule",
                speech_act="question",
                channel="text",
                actor="human",
                turn_budget=2,
                turns_used=3,
                status="measured",
                requires_communication=True,
                total_utterance_units=5,
                goal_achieved=True,
                first_try_success=False,
                post_repair_success=True,
                critical_misunderstanding=False,
                stale_state_executed=False,
                referent_matched=True,
                state_before=(("x", "1"),),
                state_after=(("x", "2"),),
                expected_state=(("x", "2"),),
            )

    def test_zero_utterance_control_excluded_from_d(self) -> None:
        basic, dialogue = build_synthetic_8domain_panel(
            channel="text", actor="human", source_split="dev"
        )
        dialogue.append(
            DialogueResult(
                dialogue_id="d_zero_ctrl",
                domain="time_schedule",
                speech_act="agreement",
                channel="text",
                actor="human",
                turn_budget=2,
                turns_used=0,
                status="measured",
                requires_communication=False,
                total_utterance_units=0,
                goal_achieved=True,
                first_try_success=False,
                post_repair_success=False,
                critical_misunderstanding=False,
                stale_state_executed=False,
                referent_matched=True,
                state_before=(("done", "yes"),),
                state_after=(("done", "yes"),),
                expected_state=(("done", "yes"),),
                source_split="dev",
            )
        )
        report = evaluate_panel(
            basic,
            dialogue,
            expected_channel="text",
            expected_actor="human",
            expected_split="dev",
            expected_basic_ids=[x.item_id for x in basic],
            expected_dialogue_ids=[x.dialogue_id for x in dialogue],
        )
        self.assertEqual(report.zero_utterance_controls_excluded, 1)
        self.assertEqual(report.dialogue_score_d, Fraction(1, 1))

    def test_stale_state_or_missing_correction_fails_dialogue(self) -> None:
        basic, dialogue = build_synthetic_8domain_panel(
            channel="text", actor="human", source_split="dev"
        )
        updated = []
        for d in dialogue:
            if d.domain == "time_schedule":
                updated.append(
                    DialogueResult(
                        **{
                            **d.__dict__,
                            "stale_state_executed": True,
                            "state_after": (
                                ("status", "confirmed"),
                                ("location", "station_front"),
                            ),
                            "critical_misunderstanding": True,
                            "first_try_success": False,
                            "post_repair_success": False,
                        }
                    )
                )
            else:
                updated.append(d)
        report = evaluate_panel(
            basic,
            updated,
            expected_channel="text",
            expected_actor="human",
            expected_split="dev",
            expected_basic_ids=[x.item_id for x in basic],
            expected_dialogue_ids=[x.dialogue_id for x in updated],
        )
        self.assertEqual(report.dialogue_domain_rates["time_schedule"], Fraction(0, 1))
        self.assertEqual(report.dialogue_score_d, Fraction(7, 8))
        self.assertEqual(report.dialogue_domain_min, Fraction(0, 1))
        self.assertEqual(report.critical_misunderstanding_rate, Fraction(1, 16))



    def test_missing_fixed_panel_ids_gates_scores_to_diagnostic_only(self) -> None:
        basic, dialogue = build_synthetic_8domain_panel(
            channel="text", actor="human", source_split="dev"
        )
        report = evaluate_panel(
            basic,
            dialogue,
            expected_channel="text",
            expected_actor="human",
            expected_split="dev",
        )
        self.assertFalse(report.fixed_panel_verified)
        self.assertFalse(report.panel_complete)
        self.assertIsNone(report.basic_score_b)
        self.assertIsNone(report.dialogue_score_d)
        self.assertIsNone(report.combined_score)
        self.assertEqual(report.basic_domain_rates["time_schedule"], Fraction(1, 1))

    def test_final_critical_misunderstanding_blocks_success(self) -> None:
        item = BasicItemResult(
            item_id="b_crit_err",
            domain="help_safety",
            speech_act="refusal",
            channel="text",
            actor="human",
            expression_kind="dedicated",
            status="measured",
            intent_preserved=True,
            required_info_preserved=True,
            intent_inverted=False,
            critical_misunderstanding=True,
            utterance_units=4,
            first_try_success=False,
            post_repair_success=False,
        )
        self.assertFalse(item.succeeded)

        with self.assertRaisesRegex(ValueError, "require final success"):
            BasicItemResult(
                item_id="b_crit_flag_conflict",
                domain="help_safety",
                speech_act="refusal",
                channel="text",
                actor="human",
                expression_kind="dedicated",
                status="measured",
                intent_preserved=True,
                required_info_preserved=True,
                intent_inverted=False,
                critical_misunderstanding=True,
                utterance_units=4,
                first_try_success=True,
                post_repair_success=True,
            )


if __name__ == "__main__":
    unittest.main()
