"""Synthetic offline regression. No model, server, socket or POST."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_integrated_preflight as g
from research.lojban_tavi import local_information_pilot as p


class PreflightTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan, cls.manifest, _, _ = g.parents()

    def test_contract_never_activates(self):
        with patch.object(p.subprocess, "Popen", side_effect=AssertionError("process")), \
             patch.object(p, "http", side_effect=AssertionError("network")):
            report = g.build()
        self.assertEqual(report["requests"], 180)
        self.assertEqual(len(report["context"]), 180)
        self.assertTrue(all(not v for v in report["gates"].values()))
        self.assertTrue(all(not row["context_verified"] and row["server_prompt_tokens"] is None
                            for row in report["context"]))
        self.assertFalse(report["execution_ready"])
        self.assertIsNone(report["fidelity_constrained_front"])
        self.assertEqual(report["planned_wire_utf8_bytes"], 442066)
        self.assertEqual(report["completion_token_ceiling"], 5760)
        self.assertEqual(report["diagnostic"]["required_ready"], 3)
        self.assertEqual(Path(g.__file__).with_name("local_information_gpu_integrated_preflight_lock.json").read_bytes(),
                         p.old.encoded(g.lock()))

    def fixture(self, directory, n, failure=None):
        directory.mkdir()
        def put(name, data):
            path = directory.joinpath(name)
            path.write_bytes(p.old.encoded(data))
            return p.artifact(path)
        put("plan.json", self.plan)
        put("runtime-manifest.json", self.manifest)
        put("start.json", {"protocol": p.PROTOCOL, "plan_sha256": g.PLAN_PIN,
                           "manifest_sha256": g.MANIFEST_PIN,
                           "wrapper_sha256": p.old.file_digest(Path(p.__file__)),
                           "started_utc": "2026-01-01T00:00:00Z",
                           "evidence_kind": "SYNTHETIC-ONLY",
                           **{k: self.manifest[k] for k in ("model_sha256", "server_sha256", "runtime_dependencies")}})
        put("models.json", {"fixture": True})
        attempts = []
        for q in self.plan["requests"]:
            i = q["sequence"]
            put(f"{i:03d}-wire.json", q["wire"])
            if i >= n and not (i == n and failure == "HTTP_STATUS"):
                continue
            if i < n:
                content = " " + q["gold"] if n == 145 and i == 144 else q["gold"]
                response = {"model": q["wire"]["model"], "choices": [{"message": {
                    "role": "assistant", "content": content}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}}
                status, state, error = 200, "OBSERVED", None
            else:
                response = {"fixture_error": "unavailable"}
                status, state, error = 503, "FAILED", failure
            meta = put(f"{i:03d}-response.json", response)
            attempt = {"sequence": i, "arm": q["arm"], "task": q["task"],
                       "wire_sha256": q["wire_sha256"], "state": state,
                       "http_status": status, "failure_message": error,
                       "elapsed_ns": 100, "response": meta}
            put(f"{i:03d}-attempt.json", attempt)
            attempts.append(attempt)
        stage = None if n == 180 else "STARTUP" if n == 0 else "REQUEST"
        put("end.json", {"protocol": p.PROTOCOL, "evidence_kind": "SYNTHETIC-ONLY",
                         "run_status": "COMPLETE" if n == 180 else "STOPPED",
                         "failure_stage": stage, "failure_message": failure,
                         "ended_utc": "2026-01-01T00:00:01Z", "elapsed_seconds": 1,
                         "cleanup": {"status": "NOT-STARTED" if n == 0 else "OWNED-LEADER-EXITED", "failure": None},
                         "attempts": attempts, "artifacts": {x.name: p.artifact(x) for x in directory.iterdir()}})
        report = p.replay(directory, g.PLAN_PIN, g.MANIFEST_PIN)
        put("summary.json", report)
        return report

    def test_complete_stopped_public_replay(self):
        with tempfile.TemporaryDirectory() as td:
            for n, failure in ((0, "STARTUP"), (145, "HTTP_STATUS"), (180, None)):
                with self.subTest(n=n):
                    directory = Path(td).joinpath(str(n))
                    report = self.fixture(directory, n, failure)
                    result = g.replay_synthetic(directory)
                    self.assertFalse(result["publishable"])
                    self.assertEqual(result["synthetic_observed_batches"], n)
                    self.assertTrue(result["public_replay_equal"])
                    self.assertEqual(result["evaluation_posts"], 0)
                    self.assertIsNone(result["actual_observed_cost"])
                    accounting = result["synthetic_accounting"]
                    self.assertIsNone(accounting["withheld"]["observed_semantic_correct"])
                    self.assertIsNone(accounting["informative"]["observed_latent_label_matches"])
                    if n == 0:
                        self.assertIsNone(accounting["fidelity_constrained_front"])
                    if n == 145:
                        bad, missing = report["rows"][144:146]
                        self.assertEqual(bad["status"], "OBSERVED")
                        self.assertFalse(bad["format_valid"])
                        self.assertEqual(bad["latent_label_matches"], 0)
                        self.assertEqual(missing["status"], "MISSING")
                        self.assertIsNone(missing["decisions"])
                        self.assertIsNone(missing["latent_label_matches"])
                        self.assertEqual(result["synthetic_attempts"], 146)
                    if n == 180:
                        self.assertEqual(accounting["withheld"]["complete_latent_label_matches"], 432)

    def test_actual_or_unmarked_replay_denied(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            root.joinpath("start.json").write_text("{}")
            with self.assertRaises(ValueError):
                g.replay_synthetic(root)


if __name__ == "__main__":
    unittest.main()
