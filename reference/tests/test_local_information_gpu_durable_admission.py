import copy
import unittest

from research.lojban_tavi import local_information_gpu_durable_admission as a


class DurableAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.e=a.read_pin("local_information_gpu_e1_durable_observation_v11.json",a.EVIDENCE_PIN)

    def test_exact_observations_and_blocked_propagation(self):
        r=a.evaluate()
        self.assertEqual(r["offline_blockers"],a.BLOCKERS)
        self.assertEqual(r["blockers_removed"],0)
        self.assertEqual(r["placement_plan"]["chunks"],3147)
        self.assertEqual(r["resources"]["point_deficits_mib"]["vram_free_mib"],948)
        self.assertIsNone(r["resources"]["point_deficits_mib"]["host_available_mib"])
        self.assertEqual(r["dependencies"]["edge_count"],114)
        self.assertEqual(r["dependencies"]["rela_binding_counts"],{"1":10,"2":12})
        self.assertFalse(r["live_transfer_authorized"])
        self.assertFalse(r["actual_loader_verified"])
        self.assertEqual(r["gpu_startup_count"],0)
        self.assertEqual(r["evaluation_posts"],0)

    def test_fake_fixture_credit_rejected(self):
        f=copy.deepcopy(self.e["fixture"])
        f["actual_runtime_placement_credit"]=1
        with self.assertRaises(ValueError):
            a.assess(self.e["resource_point"],f)

    def test_resource_false_claim_rejected(self):
        p=copy.deepcopy(self.e["resource_point"])
        p["vhd_mapping_verified"]=True
        with self.assertRaises(ValueError):
            a.assess(p,self.e["fixture"])

    def test_good_point_still_not_admission(self):
        p=copy.deepcopy(self.e["resource_point"])
        for k,v in p["thresholds_mib"].items():
            p["metrics"][k]=v
            p["point_threshold_met"][k]=True
        r=a.assess(p,self.e["fixture"])
        self.assertTrue(r["resources"]["all_point_thresholds_met"])
        self.assertFalse(r["resources"]["joint_current_resource_admission"])
        self.assertEqual(r["status"],"BLOCKED")

    def test_bad_pin_rejected(self):
        with self.assertRaises(ValueError):
            a.read_pin("local_information_gpu_e1_durable_observation_v11.json","0"*64)
