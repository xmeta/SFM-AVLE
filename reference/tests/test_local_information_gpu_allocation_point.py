import unittest
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_allocation_point as a


class AllocationPointTests(unittest.TestCase):
    def test_metadata_is_not_target_or_capacity(self):
        raw = [["observed","sole-running",100,120,4000000000],[7000,8192,6000,7000,0.1]]
        with patch.object(a.os,"name","nt"), patch.object(a.subprocess,"run") as run:
            run.return_value.stdout=a.json.dumps(raw).encode()
            out=a.observe()
        self.assertTrue(out["registered_file_metadata_verified"])
        self.assertEqual(out["registered_file_allocation_bytes"],120)
        self.assertTrue(out["host_endpoints_meet_floor"])
        self.assertTrue(out["native_vram_point_meets_floor"])
        for key in ("actual_attached_file_verified","prior_experiment_target_identity_verified",
                    "future_physical_allocation_verified","joint_resource_admission","sustained_io_verified",
                    "live_transfer_authorized"):
            self.assertIs(out[key],False)
        self.assertIsNone(out["wsl_available_mib"])

    def test_schema_refuses_leaked_or_impossible_evidence(self):
        for raw in ([["changed",None,100,None,None],[None,None,None,None,0]],
                    [["observed","private-name",100,120,9],[None,None,None,None,0]],
                    [["observed","sole-running",True,120,9],[None,None,None,None,0]],
                    [["observed","sole-running",100,120,9],[5,8,9,6,0]],
                    [["observed","sole-running",100,120,9],[5,8,None,6,0]],
                    [["observed","sole-running",100,120,9],[5,8,7,6,float("nan")]]):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                a._validate(raw)

    def test_changed_file_refused(self):
        b=a.binding
        selected=("observed","sole-running",("registration","synthetic-file"))
        with patch.object(b.prior,"_running",return_value=["synthetic"]), \
             patch.object(b,"_registry",return_value=("default",[])), \
             patch.object(b,"_select",return_value=selected), \
             patch.object(b.prior,"_volume",return_value=100), \
             patch.object(a,"_metadata",side_effect=[(1,b"a",0,100,120),(1,b"b",0,100,120)]):
            self.assertEqual(a._backing(),["changed",None,None,None,None])

    def test_mapping_failure_never_opens_file(self):
        b=a.binding
        with patch.object(b.prior,"_running",return_value=[]), \
             patch.object(b,"_registry",return_value=(None,[])), \
             patch.object(b,"_select",return_value=("running-ambiguous",None,None)), \
             patch.object(a,"_metadata") as metadata:
            self.assertEqual(a._backing(),["mapping-unknown",None,None,None,None])
            metadata.assert_not_called()

    def test_invalid_volume_never_opens_file(self):
        b=a.binding
        selected=("observed","sole-running",("registration","synthetic-file"))
        with patch.object(b.prior,"_running",return_value=["synthetic"]), \
             patch.object(b,"_registry",return_value=("default",[])), \
             patch.object(b,"_select",return_value=selected), \
             patch.object(b.prior,"_volume",return_value=None), \
             patch.object(a,"_metadata") as metadata:
            self.assertEqual(a._backing(),["metadata-unknown",None,None,None,None])
            metadata.assert_not_called()
