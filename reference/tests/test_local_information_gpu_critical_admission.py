from copy import deepcopy
import unittest
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_critical_admission as c


class CriticalAdmissionTests(unittest.TestCase):
    def test_pinned_integration(self):
        r=c.evaluate()
        self.assertEqual(r["status"],"BLOCKED")
        self.assertEqual(len(r["offline_blockers"]),6)
        self.assertEqual(r["blockers_removed"],0)
        self.assertEqual(r["new_allocation_point"]["native_vram_deficit_mib"],856)
        self.assertFalse(r["new_allocation_point"]["native_gpu_identity_bound_to_prior_experiment"])
        self.assertFalse(r["full_v050_plan_serialization_verified_by_new_module"])
        self.assertEqual(r["necessary_missing_name_subset"]["exact_names"],6)
        self.assertTrue(r["necessary_missing_name_subset"]["included_in_fixed_44_not_additive"])
        self.assertEqual(r["scientific_design"]["design"]["public_oracle_distinct_target_keys"],8)
        self.assertEqual(r["conditional_finite_schedule"]["one_clean_restart_total_payload_io_ceiling_bytes"],30432037888)
        self.assertEqual(r["runtime_placement_credit"],0)
        self.assertIsNone(r["actual_observed_cost"])
        self.assertIsNone(r["fidelity_constrained_front"])

    def test_no_false_attachment_or_allocation_credit(self):
        e=c.prior.previous.prior.read_pin("local_information_gpu_e1_allocation_observation_v14.json",c.PIN)
        for k in ("actual_attached_file_verified","prior_experiment_target_identity_verified",
                  "future_physical_allocation_verified","joint_resource_admission","sustained_io_verified"):
            a=deepcopy(e["allocation_point"])
            a[k]=True
            with self.assertRaises(ValueError):
                c._allocation(a)

    def test_changed_observation_hash_refused(self):
        e=c.prior.previous.prior.read_pin("local_information_gpu_e1_allocation_observation_v14.json",c.PIN)
        e["allocation_point"]["native_vram_free_mib"]=4265
        with self.assertRaises(ValueError):
            c.assess(e)

    def test_conditional_envelope_not_actual_budget(self):
        e=c.prior.previous.prior.read_pin("local_information_gpu_e1_allocation_observation_v14.json",c.PIN)
        b=c.schedule.evaluate()
        b["actual_total_elapsed_upper_bound_seconds"]=1
        with patch.object(c.schedule,"evaluate",return_value=b), self.assertRaises(ValueError):
            c.assess(e)

    def test_scientific_credit_rejected(self):
        e=c.prior.previous.prior.read_pin("local_information_gpu_e1_allocation_observation_v14.json",c.PIN)
        s=c.science.evaluate()
        s["actual_model_measurements"]=180
        with patch.object(c.science,"evaluate",return_value=s), self.assertRaises(ValueError):
            c.assess(e)
