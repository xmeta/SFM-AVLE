import hashlib
import json
import math
import unittest

from sfm_avle_ref.diagnostics import (
    PROTOCOL, conservative_frontier, evaluate, paired_comparison,
)


class DiagnosticTests(unittest.TestCase):
    def test_paired_constant_difference_preserves_covariance(self):
        rows = [{"cluster_id": str(i), "a": i + 1, "b": i} for i in range(10)]
        result = paired_comparison(rows, replicates=1000)
        self.assertEqual(result["difference"], 1)
        self.assertEqual(result["interval"], [1, 1])
        self.assertEqual(result["direction"], "A-HIGHER")
        self.assertEqual(result, paired_comparison(list(reversed(rows)), replicates=1000))

    def test_paired_zero_is_not_equivalence(self):
        result = paired_comparison([{"cluster_id": str(i), "a": i, "b": i}
                                    for i in range(2)], replicates=1000)
        self.assertEqual(result["direction"], "INCONCLUSIVE")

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

    def test_evidence_boundary(self):
        doc = {"protocol_id": PROTOCOL, "kind": "frontier", "metadata": {
            "leu_ids": ["A"], "benchmark_ids": ["synthetic"],
            "profile_id": "AV-M", "calibration_id": "AV-M/4.0.0",
            "preregistration_id": "test", "evaluation_date": "2026-11-27",
            "sampling_unit": "episode", "estimand_scope": "test",
            "missing_data_rule": "error", "base_report_sha256": ["a" * 64],
            "iid_clusters_attested": True,
        }}
        digest = hashlib.sha256(json.dumps(doc).encode()).hexdigest()
        r = evaluate(doc, input_sha256=digest)
        self.assertEqual(r["result"]["status"], "NOT-ASSESSABLE")
        self.assertEqual(r["certification_effect"], "NONE")
        self.assertEqual(r["evidence_status"], "ASSUMPTIONS-NOT-INDEPENDENTLY-VERIFIED")


if __name__ == "__main__":
    unittest.main()
