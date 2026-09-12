import json
import unittest
from pathlib import Path

from sfm_avle_ref.engine import score_evaluation
from sfm_avle_ref.report import generate_minimum_report, scored_to_report_input

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "reference" / "examples" / "evaluation-input.json"
EXPECTED_CLQI3 = 85.257256384482


class EngineReportTests(unittest.TestCase):
    def test_all_mechanically_computable_metric_dispatches_run(self):
        source = json.loads(EXAMPLE.read_text())
        scored = score_evaluation(source)
        self.assertEqual(25, len(scored["metric_scores"]))
        self.assertEqual(9, len(scored["domains"]))
        self.assertAlmostEqual(EXPECTED_CLQI3, scored["clqi3"], places=6)

    def test_minimum_report_is_populated_and_pins_implementation(self):
        source = json.loads(EXAMPLE.read_text())
        scored = score_evaluation(source)
        report = generate_minimum_report(scored_to_report_input(source, scored), repo=ROOT)
        self.assertEqual("3.7.0", report["sfm_avle"]["version"])
        self.assertEqual("0.3.0", report["reference_implementation"]["version"])
        self.assertRegex(report["reference_implementation"]["commit"], r"^[0-9a-f]{40}$")
        self.assertIsNotNone(report["core_metrics"]["F1"]["q"])
        self.assertIsNotNone(report["modality_interoperability"]["X3"]["q"])
        self.assertEqual("CMR-GOLD-RELIABILITY/1", report["cmr_gold_quality"]["policy_id"])
        self.assertEqual("CVL-0", report["framework_construct_validation"]["overall_level"])
        self.assertEqual("sfm-avle-certification/v1", report["certification"]["schema"])
        self.assertEqual("CUSTOM", report["certification"]["certification_class"])
        self.assertIsNone(report["certification"]["certification_id"])
        self.assertEqual("0.3.0", report["certification"]["identity"]["implementation"]["implementation_version"])
        c3 = report["core_metrics"]["C3"]
        self.assertEqual("WEIGHTED-GEOMETRIC-MEAN-OVER-TAU-X-H", c3["by_channel"]["HH"]["reuse_cell_aggregation"])
        self.assertEqual(3, len(c3["by_channel"]["HH"]["reuse_cells"]))


if __name__ == "__main__":
    unittest.main()
