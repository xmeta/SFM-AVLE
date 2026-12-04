import io
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_resource_point as r


class ResourcePointTest(unittest.TestCase):
    def test_point_is_not_admission(self):
        with patch.object(r.os, "name", "posix"), patch.object(
            r.os, "uname", return_value=SimpleNamespace(release="microsoft"), create=True
        ), patch("builtins.open", return_value=io.StringIO("MemAvailable: 4194304 kB\n")), patch.object(
            r, "_command", side_effect=["8192, 5120", "6291456", "ext4"]
        ), patch.object(r.os, "statvfs", return_value=SimpleNamespace(f_bavail=10, f_frsize=4096), create=True):
            result = r.observe()
        self.assertTrue(all(result["point_threshold_met"].values()))
        self.assertEqual(result["metrics"]["ext4_root_available_bytes"], 40960)
        self.assertIsNone(result["vhd_backing_volume_available_bytes"])
        for key in ("live_transfer_authorized", "gpu_execution_authorized",
                    "physical_allocation_verified", "sustained_resource_stability_verified"):
            self.assertFalse(result[key])
        self.assertNotIn("microsoft", json.dumps(result))

    def test_invalid_gpu_and_unavailable_host(self):
        with patch.object(r.os, "name", "posix"), patch.object(
            r.os, "uname", return_value=SimpleNamespace(release="microsoft"), create=True
        ), patch("builtins.open", return_value=io.StringIO("MemAvailable: 1024 kB\n")), patch.object(
            r, "_command", side_effect=["8192, 9000", OSError("private"), "other"]
        ):
            result = r.observe()
        self.assertIsNone(result["point_threshold_met"]["vram_free_mib"])
        self.assertIsNone(result["point_threshold_met"]["host_available_mib"])
        self.assertFalse(result["point_threshold_met"]["wsl_available_mib"])
        self.assertNotIn("private", json.dumps(result))

    def test_numeric_rejects_nondecimal(self):
        for value in ("-1", "NaN", "1.2", "1\n2"):
            with self.assertRaises(ValueError):
                r._uint(value)
