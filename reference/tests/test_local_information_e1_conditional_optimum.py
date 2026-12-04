import itertools
import unittest

from research.lojban_tavi import local_information_e1_conditional_optimum as m


class ConditionalOptimumTests(unittest.TestCase):
    def test_all_small_serial_orders(self):
        b=m.BLOCK
        for sizes in ([1,b,b+1,3*b+1],[b+1,b+2,2*b],[1,1,2],[2*b+1,2*b,3*b,1]):
            order,_,best=m.optimize(sizes)
            self.assertEqual(sorted(order),list(range(len(sizes))))
            for perm in itertools.permutations(sizes):
                r=m.schedule._envelope(list(perm))
                for key in ("one_clean_restart_extra_payload_io_ceiling_bytes","one_clean_restart_extra_calls_ceiling"):
                    self.assertLessEqual(best[key],r[key])

    def test_fixed_optimum_and_lower_bound(self):
        r=m._placement()
        self.assertEqual(r["single_job_lower_bound_bytes"],8412558144)
        self.assertEqual(r["single_job_lower_bound_calls"],1003)
        self.assertEqual(r["extra_payload_io_reduction_bytes"],2347470784)
        self.assertEqual(r["extra_calls_reduction"],309)
        self.assertEqual(r["dispatch_window_reduction_seconds"],6180)
        self.assertIsNone(r["actual_total_elapsed_upper_bound_seconds"])
        self.assertFalse(r["production_transfer_authorized"])

    def test_mask_conditioned_public_lookup(self):
        r=m.evaluate()
        x=r["scientific_negative_control"]
        self.assertEqual(x["unmodified_lookup"]["supported_arms"],0)
        self.assertEqual(x["mask_conditioned_lookup"]["supported_arms"],9)
        self.assertEqual(x["minimum_masked_bit_changes_for_all_nine_supported_given_perfect_informative"],36)
        self.assertFalse(x["response_uses_candidate_surface"])
        self.assertEqual(x["actual_model_measurements"],0)
        self.assertIsNone(x["fidelity_constrained_front"])
        self.assertEqual(r["offline_blockers_remaining"],6)

    def test_invalid_inputs(self):
        for sizes in ([],[True],[0],[-1],[2104932769],[1]*45):
            with self.assertRaises(ValueError):
                m.optimize(sizes)
        with self.assertRaises(ValueError):
            m.evaluate(b"{}")
        with self.assertRaises(ValueError):
            m._target("missing marker")
