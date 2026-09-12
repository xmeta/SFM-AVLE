import unittest

from sfm_avle_ref.aggregation import clqi3, domain_score, pareto_relation, sensitivity


class AggregationTests(unittest.TestCase):
    def test_domain_and_clqi_are_geometric(self):
        self.assertAlmostEqual((0.81 * 1.0) ** 0.5, domain_score({"a": 0.81, "b": 1.0}))
        self.assertAlmostEqual(90.0, clqi3({"F": 0.81, "C": 1.0}))

    def test_zero_required_metric_collapses_domain(self):
        self.assertEqual(0.0, domain_score({"a": 1.0, "b": 0.0}))

    def test_pareto_precedence_relation(self):
        self.assertEqual("A-DOMINATES-B", pareto_relation({"F": 0.9, "C": 0.9}, {"F": 0.8, "C": 0.9}))
        self.assertEqual("NON-DOMINATED", pareto_relation({"F": 0.9, "C": 0.7}, {"F": 0.8, "C": 0.9}))

    def test_sensitivity_returns_base_and_alternatives(self):
        out = sensitivity({"F": 0.9, "C": 0.8}, {"drop-x": {"F": 0.9, "C": 0.7}})
        self.assertEqual({"base", "drop-x"}, set(out))
        self.assertNotEqual(out["base"], out["drop-x"])


if __name__ == "__main__":
    unittest.main()
