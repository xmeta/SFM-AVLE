from fractions import Fraction
import unittest

from research.tavi.freq_cost import (
    IntentSpec,
    evaluate_cost,
    expected_intent_cost,
    intent_success_prob,
    rank_candidates_by_split,
)
from research.tavi.typed_definitions import breakeven_report


class FreqCostTests(unittest.TestCase):
    def test_issue_226_canonical_water_control(self):
        probs = {"water": Fraction(9, 10), "sparkling": Fraction(1, 10)}
        c_2_6 = [
            IntentSpec("water", "request", Fraction(2)),
            IntentSpec("sparkling", "request", Fraction(6)),
        ]
        c_6_2 = [
            IntentSpec("water", "request", Fraction(6)),
            IntentSpec("sparkling", "request", Fraction(2)),
        ]
        c_2_2 = [
            IntentSpec("water", "request", Fraction(2)),
            IntentSpec("sparkling", "request", Fraction(2)),
        ]
        self.assertEqual(evaluate_cost(c_2_6, probs)["total_expected_cost"], Fraction(24, 10))
        self.assertEqual(evaluate_cost(c_6_2, probs)["total_expected_cost"], Fraction(56, 10))
        self.assertEqual(evaluate_cost(c_2_2, probs)["total_expected_cost"], Fraction(20, 10))
        self.assertEqual(evaluate_cost(c_2_6, probs)["uniform_cost"], Fraction(4))
        self.assertEqual(evaluate_cost(c_6_2, probs)["uniform_cost"], Fraction(4))

    def test_unachieved_and_retry_exhaustion_in_achievement_rate(self):
        probs = {"water": Fraction(9, 10), "cancel": Fraction(1, 10)}
        specs_unach = [
            IntentSpec("water", "request", Fraction(2), achieved=True),
            IntentSpec("cancel", "cancel", Fraction(2), achieved=False, budget_penalty=Fraction(20)),
        ]
        res = evaluate_cost(specs_unach, probs, low_freq_threshold=Fraction(1, 10))
        self.assertEqual(res["total_expected_cost"], Fraction(38, 10))
        self.assertEqual(res["low_freq_achievement_rate"], Fraction(0))
        self.assertEqual(res["low_freq_expected_cost_p95"], Fraction(20))

        # error_prob=1 must yield achievement rate 0 even when achieved=True.
        specs_err1 = [
            IntentSpec("water", "request", Fraction(2), error_prob=Fraction(0)),
            IntentSpec("cancel", "cancel", Fraction(2), error_prob=Fraction(1), max_retries=1),
        ]
        self.assertEqual(intent_success_prob(specs_err1[1]), Fraction(0))
        self.assertEqual(
            evaluate_cost(specs_err1, probs, low_freq_threshold=Fraction(1, 10))["low_freq_achievement_rate"],
            Fraction(0),
        )

    def test_short_form_confusion_reverses_advantage(self):
        short_confusable = IntentSpec(
            "water", "request", Fraction(2),
            error_prob=Fraction(3, 10),
            retry_cost=Fraction(2),
            budget_penalty=Fraction(20),
            max_retries=1,
        )
        clear_long = IntentSpec(
            "water", "request", Fraction(4),
            error_prob=Fraction(0),
            max_retries=1,
        )
        self.assertGreater(expected_intent_cost(short_confusable), expected_intent_cost(clear_long))

    def test_dev_eval_split_inversion_ties_and_fidelity_filter(self):
        dev_probs = {"a": Fraction(9, 10), "b": Fraction(1, 10)}
        eval_probs = {"a": Fraction(1, 10), "b": Fraction(9, 10)}
        candidates = {
            "short_a": [IntentSpec("a", "request", Fraction(2)), IntentSpec("b", "request", Fraction(6))],
            "short_b": [IntentSpec("a", "request", Fraction(6)), IntentSpec("b", "request", Fraction(2))],
        }
        report = rank_candidates_by_split(dev_probs, eval_probs, candidates)
        self.assertEqual(report["selected_on_dev"], "short_a")
        self.assertEqual(report["best_on_eval"], "short_b")
        self.assertTrue(report["rank_reversed"])
        self.assertFalse(report["tie_on_dev"])

        # Exact tie must NOT be flagged as rank_reversed.
        tied_eval = {"a": Fraction(1, 2), "b": Fraction(1, 2)}
        tied_report = rank_candidates_by_split(dev_probs, tied_eval, candidates)
        self.assertTrue(tied_report["tie_on_eval"])
        self.assertFalse(tied_report["rank_reversed"])

        # Candidate with high misunderstanding rate on critical intent is filtered out.
        crit_probs = {"emg": Fraction(1)}
        crit_candidates = {
            "unsafe_short": [IntentSpec("emg", "emergency", Fraction(1), misunderstand_prob=Fraction(1))],
            "safe_long": [IntentSpec("emg", "emergency", Fraction(4), misunderstand_prob=Fraction(0))],
        }
        safe_report = rank_candidates_by_split(
            crit_probs, crit_probs, crit_candidates,
            max_critical_misunderstand_rate=Fraction(0),
        )
        self.assertEqual(safe_report["selected_on_dev"], "safe_long")

        # Mismatched budget_penalty across candidates is explicitly rejected.
        bad_candidates = {
            "honest": [IntentSpec("a", "request", Fraction(2), budget_penalty=Fraction(20))],
            "cheater": [IntentSpec("a", "request", Fraction(2), achieved=False, budget_penalty=Fraction(0))],
        }
        with self.assertRaises(ValueError):
            rank_candidates_by_split({"a": Fraction(1)}, {"a": Fraction(1)}, bad_candidates)

    def test_amortized_definition_cost_matches_245(self):
        b = breakeven_report(def_cost_D=10, normal_len_L=8, ref_len_l=2, uses_n=3, sync_cost=2)
        self.assertTrue(b["profitable"])
        probs = {"item": Fraction(1)}
        plain = evaluate_cost([IntentSpec("item", "request", Fraction(8))], probs)
        defined = evaluate_cost(
            [IntentSpec("item", "request", Fraction(2))],
            probs,
            def_cost_D=Fraction(10),
            sync_cost=Fraction(2),
            total_turns=3,
        )
        self.assertEqual(
            (plain["total_expected_cost"] - defined["total_expected_cost"]) * 3,
            Fraction(b["net_saving"]),
        )
        # Also test overhead_by_candidate inside rank_candidates_by_split.
        ranked = rank_candidates_by_split(
            probs, probs,
            {
                "plain": [IntentSpec("item", "request", Fraction(8))],
                "defined": [IntentSpec("item", "request", Fraction(2))],
            },
            overhead_by_candidate={"defined": (Fraction(10), Fraction(2), 3)},
        )
        self.assertEqual(ranked["selected_on_dev"], "defined")
        self.assertEqual(ranked["dev_scores"]["defined"], Fraction(6))

    def test_critical_rare_event_rate(self):
        probs = {"water": Fraction(8, 10), "emergency": Fraction(1, 10), "quantity": Fraction(1, 10)}
        specs = [
            IntentSpec("water", "request", Fraction(2), misunderstand_prob=Fraction(0)),
            IntentSpec("emergency", "emergency", Fraction(3), misunderstand_prob=Fraction(1, 20)),
            IntentSpec("quantity", "quantity", Fraction(4), misunderstand_prob=Fraction(3, 20)),
        ]
        res = evaluate_cost(specs, probs)
        self.assertEqual(res["critical_misunderstand_rate"], Fraction(1, 10))

    def test_invalid_inputs_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_cost([IntentSpec("a", "request", Fraction(2))], {"a": Fraction(9, 10)})
        with self.assertRaises(ValueError):
            IntentSpec("a", "request", Fraction(2), error_prob=Fraction(11, 10))
        with self.assertRaises(ValueError):
            evaluate_cost([IntentSpec("a", "request", Fraction(2))], {"a": Fraction(1)}, total_turns=0)


if __name__ == "__main__":
    unittest.main()
