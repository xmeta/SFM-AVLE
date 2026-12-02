"""Mutation regression tests for the two #79 review findings."""
import inspect
import unittest
from unittest.mock import patch

from research.tavi import scope, scope_audit


class ScopeAuditMutationTest(unittest.TestCase):
    def test_registered_variable_replacement_is_detected(self):
        with patch.object(scope, "NAMES", ("pu", "tu", "mu", "zu")):
            self.assertEqual(scope.decode("da ve zu de se tu di re zu tu"),
                             ("assert", "see", "xy", "xy", False))
            with self.assertRaisesRegex(ValueError, "candidate variable inventory differs"):
                scope_audit.run()

    def check_removed_guard(self, old, new, case):
        original = inspect.getsource(scope.interpret)
        self.assertEqual(original.count(old), 1)
        # Mutate a temporary function namespace only; never write the candidate file.
        namespace = dict(vars(scope))
        exec(compile(original.replace(old, new), "<test-only scope mutant>", "exec"), namespace)
        mutant = namespace["interpret"]
        domains, relations = scope_audit.invalid_domain_cases()[case]
        message = "da ve pu de se tu di re pu tu"
        self.assertEqual(mutant(message, domains, relations), ("assert", True))
        with patch.object(scope, "interpret", mutant):
            with self.assertRaisesRegex(ValueError, "accepted invalid control: " + case):
                scope_audit.run()

    def test_removed_nonempty_guard_is_detected(self):
        self.check_removed_guard("and d and all(", "and all(", "empty domain")

    def test_removed_disjoint_guard_is_detected(self):
        self.check_removed_guard(" and not set(a).intersection(b)", "", "overlapping domains")

    def test_unmodified_candidate(self):
        report = scope_audit.run()
        self.assertEqual(report["registered_variables"], ["pu", "tu", "mu", "nu"])
        self.assertEqual(report["matching_cells"], 6144)
        self.assertEqual(report["surfaces"], 384)
        self.assertEqual(report["canonical_assertion_cost"],
                         {"denominator": 16, "syllables_total": 168, "ascii_bytes_total": 488})
        self.assertEqual(len(report["invalid_rejected"]), 16)
        self.assertEqual(report["unregistered_encoder_rejections"], 2)


if __name__ == "__main__":
    unittest.main()
