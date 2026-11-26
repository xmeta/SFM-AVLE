import hashlib
import json
import math
import unittest
import copy
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

from sfm_avle_ref.diagnostics import (
    PROTOCOL, conservative_frontier, evaluate, paired_comparison,
)


class DiagnosticTests(unittest.TestCase):
    def test_paired_constant_difference_preserves_covariance(self):
        rows = [{"cluster_id": str(i), "a": i + 1, "b": i} for i in range(10)]
        result = paired_comparison(rows, replicates=1000)
        self.assertEqual(result["difference"], 1)
        self.assertEqual(result["interval"], [1, 1])
        self.assertEqual(result["descriptive_direction"], "INTERVAL-ABOVE-ZERO")
        self.assertEqual(result["direction_claim"], "NOT-ASSESSABLE")
        self.assertEqual(result, paired_comparison(list(reversed(rows)), replicates=1000))

    def test_paired_zero_is_not_equivalence(self):
        result = paired_comparison([{"cluster_id": str(i), "a": i, "b": i}
                                    for i in range(2)], replicates=1000)
        self.assertEqual(result["descriptive_direction"], "INTERVAL-INCLUDES-ZERO")

    def test_single_cluster_not_assessable(self):
        result = paired_comparison([{"cluster_id": "x", "a": 1, "b": 0}], replicates=1000)
        self.assertEqual(result["status"], "NOT-ASSESSABLE")
        self.assertIsNone(result["interval"])

    def test_invalid_pairs(self):
        row = {"cluster_id": "x", "a": 1, "b": 0}
        with self.assertRaises(ValueError):
            paired_comparison([row, row])
        with self.assertRaises(ValueError):
            paired_comparison([{**row, "a": float("nan")}])
        with self.assertRaises(ValueError):
            paired_comparison([{**row, "a": True}])
        with self.assertRaises(KeyError):
            paired_comparison([{"cluster_id": "x", "a": 1}])

    @staticmethod
    def policies(n=1000):
        return [{"policy_id": name, "rows": [
            {"cluster_id": str(i), "fidelity": f, "cost": c} for i in range(n)]}
                for name, f, c in [("cheap", .8, 1), ("good", 1, 3), ("tie", 1, 3)]]

    def test_frontier_bound_and_tie(self):
        result = conservative_frontier(self.policies(), thresholds=[.7, .9, .99],
                                       cost_unit="bytes")
        self.assertAlmostEqual(result["policies"][0]["fidelity_lcb"],
                               .8 - math.sqrt(math.log(3/.05)/2000))
        self.assertEqual([f["policy_id"] for f in result["frontier"]],
                         ["cheap", "good", None])
        self.assertEqual(result["frontier"][-1]["status"], "NO-SUPPORTED-POLICY")
        self.assertIsNone(result["frontier"][-1]["mean_cost"])

    def test_failed_trials_included(self):
        policies = [{"policy_id": "x", "rows": [
            {"cluster_id": "a", "fidelity": 1, "cost": 1},
            {"cluster_id": "b", "fidelity": 0, "cost": 9}]}]
        r = conservative_frontier(policies, thresholds=[.5], cost_unit="bytes")
        self.assertEqual(r["policies"][0]["mean_cost"], 5)
        self.assertEqual(r["policies"][0]["mean_fidelity"], .5)

    def test_frontier_rejects_invalid_cells(self):
        ps = self.policies(5)
        ps[0]["rows"].pop()
        with self.assertRaises(ValueError):
            conservative_frontier(ps, thresholds=[.8], cost_unit="bytes")
        for value in (-1, float("inf"), True):
            ps = self.policies(5)
            ps[0]["rows"][0]["cost"] = value
            with self.assertRaises(ValueError):
                conservative_frontier(ps, thresholds=[.8], cost_unit="bytes")
        with self.assertRaises(ValueError):
            conservative_frontier(self.policies(5), thresholds=[0], cost_unit="bytes")
        with self.assertRaises(ValueError):
            conservative_frontier(self.policies(5), thresholds=[.8], alpha=1, cost_unit="bytes")

    def test_review_counterexample(self):
        # True population mean can be zero even if both sampled differences equal 0.1.
        r = paired_comparison([{"cluster_id": str(i), "a": .1, "b": 0} for i in range(2)], replicates=1000)
        self.assertEqual(r["interval"], [.1, .1])
        self.assertIn("DEGENERATE-INTERVAL", r["warnings"])
        self.assertEqual(r["direction_claim"], "NOT-ASSESSABLE")
        self.assertEqual(r["inference_status"], "EXPLORATORY-NO-COVERAGE-GUARANTEE")

    @staticmethod
    def example():
        return json.loads((ROOT / "reference/examples/paired-diagnostic.json").read_text())

    def test_evidence_boundary(self):
        doc = self.example()
        doc["metadata"]["iid_clusters_attested"] = False
        digest = hashlib.sha256(json.dumps(doc).encode()).hexdigest()
        r = evaluate(doc, input_sha256=digest)
        self.assertEqual(r["result"]["status"], "NOT-ASSESSABLE")
        self.assertEqual(r["certification_effect"], "NONE")
        self.assertEqual(r["evidence_status"], "ASSUMPTIONS-NOT-INDEPENDENTLY-VERIFIED")
        doc["rows"][0].pop("a")
        with self.assertRaises(KeyError):
            evaluate(doc, input_sha256=digest)

    def test_comparison_bindings(self):
        for key, value in [("unit", "seconds"), ("metric_id", "C2"), ("channel_id", "AA"),
                           ("cluster_weight_rule", "UNEQUAL"), ("orientation", "LOWER-BETTER")]:
            doc = self.example()
            doc["metadata"]["targets"]["B"]["measurement"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                evaluate(doc, input_sha256="a"*64)
        doc = self.example()
        doc["rows"][0]["a"] = 1.1
        with self.assertRaises(ValueError):
            evaluate(doc, input_sha256="a"*64)
        doc = self.example()
        doc["metadata"]["targets"]["B"]["report_sha256"] = "f"*64
        with self.assertRaises(ValueError):
            evaluate(doc, input_sha256="a"*64)
        doc = self.example()
        doc["metadata"]["leu_ids"] = ["synthetic-A", "synthetic-A"]
        with self.assertRaises(ValueError):
            evaluate(doc, input_sha256="a"*64)

    def test_same_leu_different_conditions_allowed(self):
        doc = self.example()
        meta = doc["metadata"]
        meta["leu_ids"] = ["synthetic-A"]
        meta["targets"]["B"].update(leu_id="synthetic-A", condition_id="alternative")
        self.assertEqual(evaluate(doc, input_sha256="a"*64)["result"]["status"], "COMPUTED")

    def test_frontier_binding_and_planning(self):
        doc = self.example()
        meta = doc["metadata"]
        target = copy.deepcopy(meta.pop("targets")["A"])
        target["measurement"]["metric_id"] = "C3"
        meta.update(target=target, leu_ids=[target["leu_id"]], base_report_sha256=[target["report_sha256"]],
                    fidelity_definition_id="graded-fidelity/1", target_distribution_id="synthetic/1",
                    cost_aggregation_rule="EQUAL-CLUSTER-MEAN-TOTAL-COST", failure_accounting_rule="include-all",
                    cost_unit="bytes", candidate_manifest_sha256="d"*64,
                    registered_policy_ids=["cheap", "good", "tie"],
                    fixed_policies_independent_holdout_attested=True)
        doc.update(kind="frontier", policies=self.policies(5), thresholds=[.99, 1], cost_unit="bytes")
        r = evaluate(doc, input_sha256="a"*64)["result"]
        self.assertGreater(r["frontier"][0]["minimum_clusters_if_perfect"], 5)
        self.assertIsNone(r["frontier"][1]["minimum_clusters_if_perfect"])
        meta["fixed_policies_independent_holdout_attested"] = False
        self.assertEqual(evaluate(doc, input_sha256="a"*64)["result"]["status"], "NOT-ASSESSABLE")
        meta["registered_policy_ids"].pop()
        with self.assertRaises(ValueError):
            evaluate(doc, input_sha256="a"*64)

    def test_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.json"
            def invoke():
                return subprocess.run([sys.executable, "-m", "sfm_avle_ref.diagnostics", str(path)],
                                      capture_output=True, text=True)
            for raw in ("null", "[]", '{"a":1,"a":2}', '{"a":{"b":0,"b":1}}', '{"a":NaN}', '{"a":1e999}', "{"):
                path.write_text(raw)
                r = invoke()
                self.assertEqual(r.returncode, 2, raw)
                self.assertNotIn("Traceback", r.stderr)
            path.unlink()
            self.assertEqual(invoke().returncode, 2)
            doc = self.example()
            path.write_text(json.dumps(doc))
            r = invoke()
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout)["result"]["direction_claim"], "NOT-ASSESSABLE")
            doc["metadata"]["iid_clusters_attested"] = False
            path.write_text(json.dumps(doc))
            r = invoke()
            self.assertEqual(r.returncode, 2)
            self.assertEqual(json.loads(r.stdout)["result"]["status"], "NOT-ASSESSABLE")


if __name__ == "__main__":
    unittest.main()
