import json
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_vhd_binding_point as b


class VhdBindingTests(unittest.TestCase):
    def setUp(self):
        self.a,self.b=uuid.UUID(int=1),uuid.UUID(int=2)
        self.rows=[(self.a,"alpha",2,r"C:\synthetic-a","ext4.vhdx"),
                   (self.b,"beta",2,r"C:\synthetic-b","ext4.vhdx")]

    def test_default_running_binding_without_target_credit(self):
        self.assertEqual(b._select(["alpha","beta"],self.b,self.rows),
                         ("observed","registered-running-default",
                          (self.b,r"C:\synthetic-b\ext4.vhdx")))
        self.assertEqual(b._select(["alpha"],self.b,self.rows)[1],"sole-running")
        self.assertEqual(b._select(["alpha","beta"],None,self.rows)[0],
                         "default-unavailable")

    def test_collision_and_missing_filename(self):
        row=(self.b,"beta",2,r"C:\synthetic-a","ext4.vhdx")
        self.assertEqual(b._select(["alpha"],self.a,[self.rows[0],row])[0],
                         "registration-conflict")
        self.assertEqual(b._select(["alpha"],self.a,[(self.a,"alpha",2,
                         r"C:\synthetic-a",None)])[0],"mapping-unknown")
        self.assertEqual(b._select(["alpha"],self.a,self.rows+[self.rows[0]])[0],
                         "registration-conflict")

    def test_continuity_and_volume_failure(self):
        with patch.object(b.prior,"_running",return_value=["alpha"]), patch.object(
            b,"_registry",return_value=(self.a,self.rows)), patch.object(
            b,"_identity",side_effect=[(1,2),(1,3)]), patch.object(
            b.prior,"_volume",return_value=4000000000):
            self.assertEqual(b._sample(),["changed",None,None])
        with patch.object(b.prior,"_running",return_value=["alpha"]), patch.object(
            b,"_registry",return_value=(self.a,self.rows)), patch.object(
            b,"_identity",return_value=(1,2)), patch.object(
            b.prior,"_volume",return_value=None):
            self.assertEqual(b._sample(),["volume-unknown",None,None])

    def test_strict_public_result(self):
        for raw,passed in [(b'["observed","sole-running",4000000000]',True),
                           (b'["observed","sole-running",true]',False),
                           (b'["changed",null,1]',False)]:
            with patch.object(b.os,"name","nt"),patch.object(
                b.subprocess,"run",return_value=SimpleNamespace(stdout=raw)):
                r=b.observe()
            self.assertIs(r["registered_running_volume_point_verified"],passed)
            self.assertFalse(r["prior_experiment_target_identity_verified"])
            self.assertFalse(r["physical_allocation_verified"])
            self.assertFalse(r["joint_resource_admission"])
            self.assertNotIn("alpha",json.dumps(r))
