import unittest
from research.lojban_tavi import local_information_gpu_finite_schedule as s


class FiniteScheduleTests(unittest.TestCase):
    def test_fixed_plan(self):
        r=s.evaluate()
        self.assertEqual((r["copy_calls"],r["whole_calls"],r["acknowledged_boundaries"]),(811,811,1622))
        self.assertEqual(r["base_logical_payload_io_bytes"],19672008960)
        self.assertGreater(r["one_clean_restart_extra_payload_io_ceiling_bytes"],2*r["payload_bytes"])
        self.assertLess(r["one_clean_restart_extra_payload_io_ceiling_bytes"],4*r["payload_bytes"])
        self.assertIsNone(r["actual_total_elapsed_upper_bound_seconds"])
        self.assertIsNone(r["actual_total_io_upper_bound_bytes"])
        self.assertFalse(r["live_transfer_authorized"])
        self.assertEqual(r["runtime_placement_credit"],0)

    def test_exact_volatile_prefix_and_completed_boundary(self):
        block=s.UNIT*s.UNITS
        r=s._envelope([1,block+1])
        self.assertEqual(r["copy_calls"],3)
        self.assertEqual(r["whole_calls"],3)
        self.assertEqual(r["one_clean_restart_extra_payload_io_ceiling_bytes"],2*(2*block+2))
        self.assertEqual(r["one_clean_restart_extra_calls_ceiling"],4)
        small=s._envelope([1,2])
        self.assertEqual(small["one_clean_restart_extra_payload_io_ceiling_bytes"],6)
        self.assertEqual(small["one_clean_restart_extra_calls_ceiling"],2)

    def test_invalid_sizes(self):
        for sizes in ([],[False],[0],[-1],[2104932769],[1]*45):
            with self.assertRaises(ValueError):
                s._envelope(sizes)
