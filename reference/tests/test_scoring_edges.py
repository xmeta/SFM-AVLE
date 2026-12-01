import json
import math
import unittest
from pathlib import Path

from sfm_avle_ref.engine import score_evaluation
from sfm_avle_ref.scoring import (
    UNDEFINED, c3_reuse, c4_channel, f1_counts, interactive_repair_gain, novelty_generalization_ratio,
    p1_cell, q_cost, score_ngr_cells, semantic_fidelity,
    v1, x1, x2, x3,
)

FIX = Path(__file__).resolve().parents[1] / "fixtures"


class EdgeCaseTests(unittest.TestCase):
    def test_ngr_threshold_cap_and_zero_baseline(self):
        cases = [
            (0.9, 0.75, 5, "DEFINED", 1.0),
            (0.4, 0.8, 5, "DEFINED", 0.5),
            (0.0, 0.8, 5, "DEFINED", 0.0),
            (0.9, 0.0, 5, "NGR-UNDEFINED-ZERO-BASELINE", None),
            (0.9, 0.0, 4, "NGR-UNDEFINED", None),
            (0.9, 0.75, 4, "NGR-UNDEFINED", None),
            (0.9, None, None, "NGR-UNDEFINED", None),
            (0.9, 0.75, None, "NGR-UNDEFINED", None),
        ]
        for observed, baseline, count, status, value in cases:
            with self.subTest(baseline=baseline, count=count, observed=observed):
                self.assertEqual({"value": value, "status": status},
                                 novelty_generalization_ratio(observed, baseline, count))

    def test_ngr_rejects_malformed_or_duplicate_cells(self):
        cell = {"novelty_class": "O2", "complexity_stratum": "low", "open_fidelity": 0.9,
                "matched_set_id": "known/1", "matched_known_count": 5, "matched_known_fidelity": 0.75}
        for changes in ({"matched_set_id": None}, {"open_fidelity": True}, {"open_fidelity": -0.1},
                        {"matched_known_fidelity": 1.01}, {"matched_known_fidelity": math.nan},
                        {"matched_known_count": False}, {"matched_known_count": -1},
                        {"matched_known_count": 1.5}, {"matched_known_count": 0},
                        {"complexity_stratum": ""}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                score_ngr_cells([{**cell, **changes}])
        with self.assertRaisesRegex(ValueError, "unique"):
            score_ngr_cells([cell, cell])

    def test_denominator_zero_v1_category_is_excluded(self):
        fixture = json.loads((FIX / "denominator-zero.json").read_text())
        inp = fixture["input"]
        self.assertIsNone(f1_counts(inp["tp"], inp["fp"], inp["fn"], positive_gold_required=True))
        out = v1({"empty": inp, "valid": {"tp": 2, "fp": 0, "fn": 0}})
        self.assertEqual(["empty"], out["excluded_categories"])
        self.assertEqual(1.0, out["q"])

    def test_unreachable_cost_scores_zero(self):
        fixture = json.loads((FIX / "unreachable.json").read_text())
        inp = fixture["input"]
        self.assertEqual(0.0, q_cost(inp["cost"], inp["budget"], inp["gamma"]))

    def test_required_na_is_rejected(self):
        fixture = json.loads((FIX / "na.json").read_text())
        with self.assertRaisesRegex(ValueError, fixture["expected_error"]):
            score_evaluation({"profile": fixture["profile"], "observations": fixture["observations"]})

    def test_empty_prediction_semantic_fidelity_zero(self):
        self.assertEqual(0.0, semantic_fidelity(0, 0, 3))

    def test_c4_clean_zero_does_not_create_fake_robustness(self):
        out = c4_channel(0.0, [0.0, 0.0])
        self.assertIsNone(out["relative_retention"])
        self.assertEqual(0.0, out["q"])

    def test_interactive_unreachable_states_are_not_numeric(self):
        self.assertEqual("ONE-SHOT-UNREACHABLE", interactive_repair_gain(UNDEFINED, 10)["status"])
        self.assertEqual("INTERACTIVE-UNREACHABLE", interactive_repair_gain(10, UNDEFINED)["status"])
        self.assertEqual("UNREACHABLE-BOTH", interactive_repair_gain(UNDEFINED, UNDEFINED)["status"])
        self.assertEqual("IRG-UNDEFINED-ZERO-BASELINE", interactive_repair_gain(0, 0)["status"])

    def test_invalid_speech_benchmark_cell_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "INVALID-SPEECH-BENCHMARK-CELL"):
            p1_cell(0, 1, 0, 0.8)


    def test_c3a_equal_weight_tau_x_h_golden_fixture(self):
        fx = json.loads((FIX / "c3a-reuse.json").read_text())["equal_weight"]
        out = c3_reuse(fx["costs"], fx["budgets"])
        self.assertAlmostEqual(fx["expected_q"], out["q"])
        self.assertAlmostEqual(fx["expected_h3"], out["q_by_horizon"]["h3"])
        self.assertAlmostEqual(fx["expected_h10"], out["q_by_horizon"]["h10"])
        self.assertAlmostEqual(fx["expected_h30"], out["q_by_horizon"]["h30"])
        self.assertEqual("EQUAL-OVER-REQUIRED-TAU-X-H", out["weight_rule"])

    def test_c3a_positive_custom_cell_weights(self):
        fx = json.loads((FIX / "c3a-reuse.json").read_text())
        base, weighted = fx["equal_weight"], fx["weighted"]
        out = c3_reuse(base["costs"], base["budgets"], weights=weighted["weights"])
        self.assertAlmostEqual(weighted["expected_q"], out["q"])
        self.assertEqual("PREREGISTERED-POSITIVE-CELL-WEIGHTS", out["weight_rule"])

    def test_c3a_undefined_required_cell_propagates_zero_and_state(self):
        fx = json.loads((FIX / "c3a-reuse.json").read_text())["equal_weight"]
        costs = json.loads(json.dumps(fx["costs"]))
        costs["0.99"]["h30"] = UNDEFINED
        out = c3_reuse(costs, fx["budgets"])
        self.assertEqual(0.0, out["q"])
        self.assertEqual("UNDEFINED", out["cells"]["0.99"]["h30"]["status"])
        self.assertEqual(0.0, out["cells"]["0.99"]["h30"]["q"])

    def test_c3a_zero_weight_is_rejected(self):
        fx = json.loads((FIX / "c3a-reuse.json").read_text())
        weights = json.loads(json.dumps(fx["weighted"]["weights"]))
        weights["0.90"]["h3"] = 0.0
        weights["0.90"]["h10"] = 0.3
        with self.assertRaisesRegex(ValueError, "strictly positive"):
            c3_reuse(fx["equal_weight"]["costs"], fx["equal_weight"]["budgets"], weights=weights)

    def test_crossmodal_golden_fixture(self):
        fx = json.loads((FIX / "crossmodal.json").read_text())
        self.assertAlmostEqual(fx["X1"]["expected"], x1(fx["X1"]["neutral_structure_agreement"], fx["X1"]["semantic_correctness"]))
        self.assertAlmostEqual(fx["X2"]["expected"], x2(fx["X2"]["text_roundtrip"], fx["X2"]["phonology_roundtrip"]))
        cells = {k: tuple(v) for k, v in fx["X3"]["cells"].items()}
        self.assertAlmostEqual(fx["X3"]["expected"], x3(cells))


if __name__ == "__main__":
    unittest.main()
