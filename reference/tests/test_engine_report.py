import json
import unittest
from pathlib import Path

from sfm_avle_ref.engine import score_evaluation
from sfm_avle_ref.report import generate_minimum_report, scored_to_report_input
from sfm_avle_ref.profiles import load_canonical_profiles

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
        self.assertEqual("3.8.0", report["sfm_avle"]["version"])
        self.assertEqual("0.4.1", report["reference_implementation"]["version"])
        self.assertRegex(report["reference_implementation"]["commit"], r"^[0-9a-f]{40}$")
        self.assertIsNotNone(report["core_metrics"]["F1"]["q"])
        self.assertIsNotNone(report["modality_interoperability"]["X3"]["q"])
        self.assertEqual("CMR-GOLD-RELIABILITY/1", report["cmr_gold_quality"]["policy_id"])
        self.assertEqual("CVL-0", report["framework_construct_validation"]["overall_level"])
        self.assertEqual("sfm-avle-certification/v1", report["certification"]["schema"])
        self.assertEqual("CUSTOM", report["certification"]["certification_class"])
        self.assertIsNone(report["certification"]["certification_id"])
        self.assertEqual("0.4.1", report["certification"]["identity"]["implementation"]["implementation_version"])
        c3 = report["core_metrics"]["C3"]
        self.assertEqual("WEIGHTED-GEOMETRIC-MEAN-OVER-TAU-X-H", c3["by_channel"]["HH"]["reuse_cell_aggregation"])
        self.assertEqual(3, len(c3["by_channel"]["HH"]["reuse_cells"]))

    def test_ngr_is_reported_per_cell_without_changing_scores(self):
        source = json.loads(EXAMPLE.read_text())
        channels = source["observations"]["C2"]["channels"]
        first = channels["HH"]["ngr_cells"][0]
        channels["HH"]["ngr_cells"].append({
            **first, "complexity_stratum": "high", "matched_known_count": 4,
        })
        channels["AA"]["ngr_cells"] = [{**first, "matched_set_id": "aa/1", "open_fidelity": 0.375}]
        scored = score_evaluation(source)
        report = generate_minimum_report(scored_to_report_input(source, scored), repo=ROOT)
        by_channel = report["core_metrics"]["C2"]["by_channel"]
        self.assertEqual([1.0, None], [r["novelty_generalization_ratio"] for r in by_channel["HH"]["ngr_cells"]])
        self.assertEqual(["DEFINED", "NGR-UNDEFINED"], [r["ngr_status"] for r in by_channel["HH"]["ngr_cells"]])
        self.assertEqual(0.5, by_channel["AA"]["ngr_cells"][0]["novelty_generalization_ratio"])
        self.assertEqual("aa/1", by_channel["AA"]["ngr_cells"][0]["matched_set_id"])
        for channel in channels.values():
            del channel["ngr_cells"]
        legacy = score_evaluation(source)
        self.assertEqual(scored["metric_scores"], legacy["metric_scores"])
        self.assertEqual(scored["clqi3"], legacy["clqi3"])
        self.assertEqual([], legacy["metric_details"]["C2"]["by_channel"]["HH"]["ngr_cells"])

    def test_current_cr_s_report_binds_ai_benchmark_policy(self):
        source = json.loads(EXAMPLE.read_text())
        scored = score_evaluation(source)
        profile = load_canonical_profiles(ROOT)["CR-S"]
        canonical_source = {"profile": profile, "evaluation_date": source.get("evaluation_date")}
        report = generate_minimum_report(scored_to_report_input(canonical_source, scored), repo=ROOT)
        gov = report["ai_benchmark_governance"]
        self.assertEqual("AI-CERT-BENCH/1.0.0", gov["policy_id"])
        self.assertEqual("REQUIRED", gov["applicability"])
        self.assertEqual("NOT-ASSESSED", gov["status"])
        bindings = {x["policy_id"]: x["content_sha256"] for x in report["certification"]["identity"]["claim_policies"]}
        self.assertEqual(gov["policy_sha256"], bindings["AI-CERT-BENCH/1.0.0"])

    def test_current_il_a_report_marks_ai_governance_not_applicable(self):
        source = json.loads(EXAMPLE.read_text())
        scored = score_evaluation(source)
        profile = load_canonical_profiles(ROOT)["IL-A"]
        canonical_source = {"profile": profile, "evaluation_date": source.get("evaluation_date")}
        report = generate_minimum_report(scored_to_report_input(canonical_source, scored), repo=ROOT)
        self.assertEqual("NOT-APPLICABLE", report["ai_benchmark_governance"]["status"])
        self.assertNotIn("AI-CERT-BENCH/1.0.0", {x.get("policy_id") for x in report["certification"]["identity"]["claim_policies"]})


if __name__ == "__main__":
    unittest.main()
