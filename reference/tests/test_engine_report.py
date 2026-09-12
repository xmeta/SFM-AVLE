import json
import unittest
from pathlib import Path

from sfm_avle_ref.engine import score_evaluation
from sfm_avle_ref.report import generate_minimum_report, scored_to_report_input

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "reference" / "examples" / "evaluation-input.json"


class EngineReportTests(unittest.TestCase):
    def test_all_mechanically_computable_metric_dispatches_run(self):
        source = json.loads(EXAMPLE.read_text())
        scored = score_evaluation(source)
        self.assertEqual(25, len(scored["metric_scores"]))
        self.assertEqual(9, len(scored["domains"]))
        self.assertAlmostEqual(85.329548, scored["clqi3"], places=6)

    def test_minimum_report_is_populated_and_pins_implementation(self):
        source = json.loads(EXAMPLE.read_text())
        scored = score_evaluation(source)
        report = generate_minimum_report(scored_to_report_input(source, scored), repo=ROOT)
        self.assertEqual("3.6.0", report["sfm_avle"]["version"])
        self.assertEqual("0.1.0", report["reference_implementation"]["version"])
        self.assertRegex(report["reference_implementation"]["commit"], r"^[0-9a-f]{40}$")
        self.assertIsNotNone(report["core_metrics"]["F1"]["q"])
        self.assertIsNotNone(report["modality_interoperability"]["X3"]["q"])
        self.assertEqual("CMR-GOLD-RELIABILITY/1", report["cmr_gold_quality"]["policy_id"])
        self.assertEqual("CVL-0", report["framework_construct_validation"]["overall_level"])


if __name__ == "__main__":
    unittest.main()
