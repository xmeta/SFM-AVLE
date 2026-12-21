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

    def test_full_8domain_scoring_and_combined(self) -> None:
        basic, dialogue = build_synthetic_8domain_panel(channel="text", actor="human")
        report = evaluate_panel(
            basic, dialogue, expected_channel="text", expected_actor="human"
        )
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
            channel="speech", actor="human", include_dialogues=False
        )
        report = evaluate_panel(
            basic, [], expected_channel="speech", expected_actor="human"
        )
        self.assertEqual(report.basic_score_b, Fraction(1, 1))
        self.assertIsNone(report.dialogue_score_d)
        self.assertIsNone(report.combined_bd_product)
        self.assertIsNone(report.combined_score)

    def test_unmeasured_vs_unexpressible_separation(self) -> None:
        basic, dialogue = build_synthetic_8domain_panel(channel="text", actor="machine")
        # Add one unmeasured item (excluded from denominator) and one
        # unexpressible item (kept in denominator as failure) in people_relationships.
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
            )
        )
        report = evaluate_panel(
            basic, dialogue, expected_channel="text", expected_actor="machine"
        )
        self.assertEqual(report.unmeasured_basic_count, 1)
        self.assertEqual(report.unexpressible_basic_count, 1)
        self.assertEqual(
            report.basic_domain_rates["people_relationships"], Fraction(1, 2)
        )
        # B = (7 * 1 + 1/2) / 8 = 15/16
        self.assertEqual(report.basic_score_b, Fraction(15, 16))
        self.assertAlmostEqual(
            report.combined_score, 100.0 * math.sqrt(15.0 / 16.0)
        )

    def test_zero_utterance_control_excluded_from_d(self) -> None:
        basic, dialogue = build_synthetic_8domain_panel(channel="text", actor="human")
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
                post_repair_success=True,
                critical_misunderstanding=False,
                stale_state_executed=False,
                referent_matched=True,
                state_before=(("done", "yes"),),
                state_after=(("done", "yes"),),
                expected_state=(("done", "yes"),),
            )
        )
        report = evaluate_panel(
            basic, dialogue, expected_channel="text", expected_actor="human"
        )
        self.assertEqual(report.zero_utterance_controls_excluded, 1)
        self.assertEqual(report.dialogue_score_d, Fraction(1, 1))

    def test_channel_and_actor_mixing_rejected(self) -> None:
        basic, dialogue = build_synthetic_8domain_panel(channel="text", actor="human")
        mixed_channel = [
            *dialogue[:-1],
            DialogueResult(
                **{**dialogue[-1].__dict__, "channel": "speech"}
            ),
        ]
        with self.assertRaisesRegex(ValueError, "Channel mismatch"):
            evaluate_panel(
                basic, mixed_channel, expected_channel="text", expected_actor="human"
            )

        mixed_actor = [
            *basic[:-1],
            BasicItemResult(
                **{**basic[-1].__dict__, "actor": "machine"}
            ),
        ]
        with self.assertRaisesRegex(ValueError, "Actor mismatch"):
            evaluate_panel(
                mixed_actor, dialogue, expected_channel="text", expected_actor="human"
            )

    def test_first_try_success_requires_positive_utterance(self) -> None:
        with self.assertRaisesRegex(ValueError, "positive utterance_units"):
            BasicItemResult(
                item_id="bad_zero",
                domain="time_schedule",
                speech_act="question",
                channel="text",
                actor="human",
                expression_kind="dedicated",
                status="measured",
                intent_preserved=True,
                required_info_preserved=True,
                intent_inverted=False,
                critical_misunderstanding=False,
                utterance_units=0,
                first_try_success=True,
                post_repair_success=True,
            )

    def test_stale_state_or_missing_correction_fails_dialogue(self) -> None:
        basic, dialogue = build_synthetic_8domain_panel(channel="text", actor="human")
        # Replace time_schedule dialogue with one that kept station_front instead of north_exit.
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
                        }
                    )
                )
            else:
                updated.append(d)
        report = evaluate_panel(
            basic, updated, expected_channel="text", expected_actor="human"
        )
        self.assertEqual(report.dialogue_domain_rates["time_schedule"], Fraction(0, 1))
        self.assertEqual(report.dialogue_score_d, Fraction(7, 8))
        self.assertEqual(report.dialogue_domain_min, Fraction(0, 1))
        self.assertEqual(report.critical_misunderstanding_rate, Fraction(1, 16))


if __name__ == "__main__":
    unittest.main()
