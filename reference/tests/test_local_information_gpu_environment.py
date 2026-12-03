"""Offline-only environment tests. No actual model execution."""
import unittest
from copy import deepcopy
from pathlib import Path
from research.lojban_tavi import local_information_gpu_environment as env
from research.lojban_tavi import local_information_pilot as pilot


class GPUEnvironmentTest(unittest.TestCase):
    def observation(self):
        return {"gpu_name": "NVIDIA GeForce RTX 2070 SUPER", "compute_capability": "7.5",
                "vram_total_mib": 8192, "vram_free_mib": 6144, "wsl_available_mib": 4500,
                "host_available_mib": 7000, "dxg_present": True, "model_filesystem": "ext4"}

    def test_new_environment_preserves_wire_and_cpu(self):
        p = pilot.build()
        a = env.build()
        _, cpu = pilot.parents()
        self.assertEqual(a["wire_sha256_order"], [q["wire_sha256"] for q in p["requests"]])
        self.assertEqual(len(a["wire_sha256_order"]), 180)
        self.assertEqual(cpu["server_args"][cpu["server_args"].index("--gpu-layers")+1], "0")
        self.assertEqual(a["server_args"][a["server_args"].index("--gpu-layers")+1], "all")
        self.assertFalse(a["evaluation_posts_authorized"])
        self.assertIsNone(a["driver_runtime_identity"])
        self.assertEqual(a["diagnostic"]["attempts"], 3)
        self.assertEqual(a["diagnostic"]["ready_deadline_seconds"], 300)
        self.assertEqual(Path(env.__file__).with_name("local_information_gpu_e1_draft.json").read_bytes(),
                         pilot.old.encoded(a))

    def test_resource_gate(self):
        a = self.observation()
        self.assertEqual(env.assess_resources(a)["status"], "RESOURCE-PREFLIGHT-PASS")
        a["vram_free_mib"] = 3949
        a["host_available_mib"] = 5470
        self.assertEqual(env.assess_resources(a)["reasons"], ["vram-initial", "host-initial"])
        self.assertEqual(env.assess_resources({})["status"], "BLOCKED")
        self.assertEqual(env.assess_resources({"vram_total_mib": True})["status"], "BLOCKED")

    def test_running_resources(self):
        a = self.observation()
        b = {**a, "vram_free_mib": 900, "wsl_available_mib": 1000, "host_available_mib": 1000}
        self.assertEqual(set(env.assess_resources(b, a)["reasons"]),
                         {"vram-reserve", "vram-delta", "wsl-reserve", "host-reserve"})

    def ready_trial(self, index):
        return {"trial": index, "status": "READY", "ready_seconds": 60, "evaluation_posts": 0,
                "cleanup": "OWNED-EXIT-CONFIRMED", "alias": env.ALIAS, "full_offload_verified": True,
                "http": [["GET", "/health"], ["GET", "/v1/models"]]}

    def test_three_of_three_and_no_false_actual_claim(self):
        rows = [self.ready_trial(i) for i in range(1, 4)]
        self.assertFalse(env.classify_trials(rows[:2])["criterion_satisfied"])
        result = env.classify_trials(rows)
        self.assertTrue(result["criterion_satisfied"])
        self.assertFalse(result["actual_stability_verified"])
        for change in ({"ready_seconds": 301}, {"full_offload_verified": False}, {"alias": "wrong"},
                       {"evaluation_posts": 1}, {"cleanup": "UNCONFIRMED"},
                       {"http": [["POST", "/v1/chat/completions"]]}):
            bad = deepcopy(rows)
            bad[0].update(change)
            with self.assertRaises(ValueError):
                env.classify_trials(bad)
        fail = {**rows[0], "status": "TIMEOUT", "ready_seconds": None}
        self.assertFalse(env.classify_trials([fail])["criterion_satisfied"])
        with self.assertRaises(ValueError):
            env.classify_trials([fail, rows[1]])

    def test_controller_stops_and_cleans_up(self):
        from unittest.mock import Mock
        for case in ("ready", "timeout", "cleanup", "resource"):
            with self.subTest(case=case):
                d = Mock()
                d.snapshot.return_value = self.observation()
                if case == "resource":
                    d.snapshot.return_value["vram_free_mib"] = 3949
                d.elapsed.return_value = 1
                d.get.side_effect = lambda path: (
                    (503, {}) if case == "timeout" else
                    (200, {"status": "ok"}) if path == "/health" else
                    (200, {"data": [{"id": env.ALIAS}]}))
                d.full_offload.return_value = True
                d.cleanup.return_value = case != "cleanup"
                r = env.simulate_diagnostic(d)
                self.assertEqual(r["classification"]["criterion_satisfied"], case == "ready")
                self.assertFalse(r["classification"]["actual_stability_verified"])
                self.assertEqual(d.launch.call_count, 3 if case == "ready" else 0 if case == "resource" else 1)
                self.assertEqual(d.cleanup.call_count, d.launch.call_count)
                self.assertLessEqual(d.get.call_count, 101 if case == "timeout" else 6)
                for call in d.get.call_args_list:
                    self.assertIn(call.args[0], ("/health", "/v1/models"))


if __name__ == "__main__":
    unittest.main()
