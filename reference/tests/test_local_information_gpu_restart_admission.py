import copy
import unittest
from research.lojban_tavi import local_information_gpu_restart_admission as a


class RestartAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.e=a.prior.read_pin("local_information_gpu_e1_restart_observation_v12.json",a.PIN)

    def test_pinned_evidence_and_blocked(self):
        r=a.evaluate()
        self.assertEqual(r["offline_blockers"],a.prior.BLOCKERS)
        self.assertEqual(r["blockers_removed"],0)
        self.assertFalse(r["joint_resource_admission"])
        self.assertEqual(r["production_budget"]["reserve_bytes"],536870912)
        self.assertEqual(r["production_budget"]["planned_logical_io_bytes"],19672008960)
        self.assertIsNone(r["production_budget"]["production_reauth_extra_bytes"])
        self.assertIsNone(r["backing_point_meets_plan_floor"])
        self.assertFalse(r["production_restart_verified"])

    def test_false_production_credit_rejected(self):
        self.e["fixture"]["actual_runtime_placement_credit"]=4096
        with self.assertRaises(ValueError):
            a.assess(self.e)

    def test_backing_ambiguity_cannot_have_free_bytes(self):
        self.e["backing"]["vhd_backing_volume_available_bytes"]=4000000000
        with self.assertRaises(ValueError):
            a.assess(self.e)

    def test_sufficient_backing_point_not_physical_admission(self):
        self.e["backing"].update(status="observed",vhd_mapping_verified=True,
                    vhd_backing_volume_available_bytes=4000000000)
        r=a.assess(self.e)
        self.assertTrue(r["backing_point_meets_plan_floor"])
        self.assertFalse(r["actual_target_physical_allocation_verified"])
        self.assertFalse(r["joint_resource_admission"])
        self.assertEqual(r["status"],"BLOCKED")

    def test_power_loss_claim_rejected(self):
        self.e["fixture"]["power_loss_verified"]=True
        with self.assertRaises(ValueError):
            a.assess(self.e)
