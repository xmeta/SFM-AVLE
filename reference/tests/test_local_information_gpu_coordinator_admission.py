import unittest
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_coordinator_admission as a


class CoordinatorAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.e=a.previous.prior.read_pin("local_information_gpu_e1_coordinator_observation_v13.json",a.PIN)

    def test_registered_capacity_not_target_admission(self):
        r=a.evaluate()
        self.assertTrue(r["registered_volume_point_meets_plan_floor"])
        self.assertFalse(r["experiment_target_backing_capacity_verified"])
        self.assertFalse(r["joint_resource_admission"])
        self.assertEqual(r["offline_blockers"],a.previous.prior.BLOCKERS)
        self.assertEqual(r["blockers_removed"],0)
        self.assertEqual(r["critical_path"]["object_count"],44)
        self.assertEqual(r["production_budget"]["planned_logical_io_bytes"],19672008960)
        self.assertIsNone(r["production_budget"]["production_reauth_extra_bytes"])
        self.assertEqual(r["status"],"BLOCKED")

    def test_unresolved_backing_stays_unknown(self):
        self.e["backing"].update(status="default-unavailable",scope=None,available_bytes=None,
                               registered_running_volume_point_verified=False)
        r=a.assess(self.e)
        self.assertIsNone(r["registered_volume_point_meets_plan_floor"])
        self.assertFalse(r["joint_resource_admission"])

    def test_false_target_binding_rejected(self):
        self.e["backing"]["prior_experiment_target_identity_verified"]=True
        with self.assertRaises(ValueError):
            a.assess(self.e)

    def test_anchor_restart_overclaim_rejected(self):
        self.e["fixture"]["anchor_restart_verified"]=True
        with self.assertRaises(ValueError):
            a.assess(self.e)

    def test_production_credit_rejected(self):
        self.e["fixture"]["actual_runtime_placement_credit"]=4096
        with self.assertRaises(ValueError):
            a.assess(self.e)

    def test_graph_forged_pin_or_credit_rejected(self):
        graph=a.critical.evaluate()
        graph["nodes"]["copy:model"]["pin"]={"bytes":1,"sha256":"0"*64}
        with patch.object(a.critical,"evaluate",return_value=graph):
            with self.assertRaises(ValueError):
                a.assess(self.e)
