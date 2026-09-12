import json
import math
import unittest
from pathlib import Path

from sfm_avle_ref.engine import score_evaluation
from sfm_avle_ref.scoring import (
    UNDEFINED, c4_channel, f1_counts, interactive_repair_gain, p1_cell, q_cost, semantic_fidelity,
    v1, x1, x2, x3,
)

FIX = Path(__file__).resolve().parents[1] / "fixtures"


class EdgeCaseTests(unittest.TestCase):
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


    def test_c3a_raw_reuse_fails_explicitly_until_normative_issue_20_is_resolved(self):
        doc = {
            "profile": {"profile_id": "T", "calibration_id": "T/1.0.0", "calibration_equivalence_id": "T/1", "required_metrics": ["C3"]},
            "observations": {"C3": {"channels": {"HH": {
                "one_shot": {"costs": {"0.90": 10}, "budgets": {"0.90": 20}},
                "reuse": {"costs": {"0.90": 5}, "budgets": {"0.90": 10}}
            }}}}
        }
        with self.assertRaisesRegex(ValueError, "SPEC-AMBIGUITY-C3A-TAU-AGGREGATION"):
            score_evaluation(doc)

    def test_crossmodal_golden_fixture(self):
        fx = json.loads((FIX / "crossmodal.json").read_text())
        self.assertAlmostEqual(fx["X1"]["expected"], x1(fx["X1"]["neutral_structure_agreement"], fx["X1"]["semantic_correctness"]))
        self.assertAlmostEqual(fx["X2"]["expected"], x2(fx["X2"]["text_roundtrip"], fx["X2"]["phonology_roundtrip"]))
        cells = {k: tuple(v) for k, v in fx["X3"]["cells"].items()}
        self.assertAlmostEqual(fx["X3"]["expected"], x3(cells))


if __name__ == "__main__":
    unittest.main()
