import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_backing_point as b


class BackingPointTest(unittest.TestCase):
    def test_unique_mapping(self):
        record = ("private", 2, r"C:\private", "ext4.vhdx")
        self.assertEqual(b._candidate(["private"], [record]),
                         ("observed", r"C:\private\ext4.vhdx"))
        self.assertEqual(b._candidate(["private"], [("private", 2, r"\\?\C:\private", "ext4.vhdx")]),
                         ("observed", r"C:\private\ext4.vhdx"))
        for names, records in [([], [record]), (["private", "other"], [record]),
                               (["private"], [record, record])]:
            self.assertEqual(b._candidate(names, records), ("ambiguous", None))

    def test_invalid_mapping(self):
        for base, name in [(r"\\host\share", "ext4.vhdx"), (r"C:\x\..\y", "ext4.vhdx"),
                           (r"C:\x", r"..\ext4.vhdx"), (r"C:\x", "x:stream.vhdx")]:
            self.assertEqual(b._candidate(["private"], [("private", 2, base, name)]),
                             ("mapping_unknown", None))
        self.assertEqual(b._candidate(["private"], [("private", 1, r"C:\x", "ext4.vhdx")]),
                         ("unsupported", None))
        self.assertEqual(b._candidate(["private"], [("private", 2, r"C:\x", None)]),
                         ("mapping_unknown", None))

    def test_continuity_and_unknown_volume(self):
        record = ("private", 2, r"C:\x", "ext4.vhdx")
        with patch.object(b, "_running", side_effect=[["private"], ["other"]]), patch.object(
            b, "_registry", return_value=[record]), patch.object(b, "_volume", return_value=1):
            self.assertEqual(b._sample(), ("ambiguous", None))
        with patch.object(b, "_running", return_value=["private"]), patch.object(
            b, "_registry", return_value=[record]), patch.object(b, "_volume", return_value=None):
            self.assertEqual(b._sample(), ("volume_unknown", None))

    def test_public_result_strict_and_no_admission(self):
        for raw, expected in [(b'["observed",123]', True), (b'["observed",true]', False),
                              (b'["private",null]', False), (b'["volume_unknown",123]', False)]:
            with patch.object(b.os, "name", "nt"), patch.object(
                b.subprocess, "run", return_value=SimpleNamespace(stdout=raw)):
                result = b.observe()
            self.assertEqual(result["vhd_mapping_verified"], expected)
            self.assertEqual(result["vhd_backing_volume_available_bytes"], 123 if expected else None)
            for key in ("target_placement_verified", "physical_allocation_verified",
                        "sustained_resource_stability_verified", "live_transfer_authorized",
                        "gpu_execution_authorized"):
                self.assertFalse(result[key])
            self.assertNotIn("private", json.dumps(result))

    def test_running_decode(self):
        self.assertEqual(b._decode_running("private\r\n".encode("utf-16-le")), ["private"])
        with self.assertRaises(ValueError):
            b._decode_running(b"x" * 8193)

    def test_windows_memory_is_independent_point(self):
        with patch.object(b.os,"name","nt"), patch.object(b,"_host_memory_bytes",return_value=6144*1024**2):
            r=b.observe_host_memory()
        self.assertEqual(r["available_mib"],6144)
        self.assertTrue(r["point_pass"])
        self.assertFalse(r["joint_resource_admission"])
        self.assertFalse(r["stability_verified"])
