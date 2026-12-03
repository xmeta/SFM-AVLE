"""Synthetic accounting tests; no process startup and no network."""
import unittest
from pathlib import Path
from research.lojban_tavi import local_information_pilot as pilot
from research.lojban_tavi import local_information_costs as costs


class InformationCostsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = pilot.build()

    def fixture(self, observed, fail=False):
        responses = {}
        attempts = []
        for q in self.plan["requests"][:observed]:
            i = q["sequence"]
            raw = pilot.old.encoded({"model": q["wire"]["model"], "choices": [{"message": {
                "role": "assistant", "content": q["gold"]}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}})
            responses[i] = raw
            attempts.append({"sequence": i, "state": "OBSERVED", "wire_sha256": q["wire_sha256"],
                             "elapsed_ns": 100, "response": {"bytes": len(raw)}})
        if fail:
            q = self.plan["requests"][observed]
            attempts.append({"sequence": observed, "state": "FAILED", "wire_sha256": q["wire_sha256"],
                             "elapsed_ns": 300, "response": None})
        summary = pilot.summarize(self.plan, responses)
        return {**summary, "attempts": attempts, "plan_sha256": "synthetic",
                "manifest_sha256": "synthetic", "run_status": "COMPLETE" if observed == 180 else "STOPPED",
                "artifact_verification": "SYNTHETIC"}

    def test_missing_not_zero(self):
        r = costs.summarize(self.plan, self.fixture(0))
        self.assertEqual(r["informative"]["planned_requests"], 144)
        self.assertEqual(r["withheld"]["planned_requests"], 36)
        self.assertEqual(r["informative"]["observed_requests"], 0)
        self.assertIsNone(r["informative"]["observed_semantic_correct"])
        self.assertIsNone(r["informative"]["attempt_elapsed_ns"])
        self.assertIsNone(r["informative"]["server_reported_usage_complete"]["total_tokens"])
        self.assertIsNone(r["fidelity_constrained_front"])

    def test_draft_lock_exact(self):
        pin = pilot.old.digest(pilot.old.encoded(self.plan))
        manifest = pilot.build_manifest(pin)
        lock = costs.draft_lock(self.plan, manifest)
        # File lives beside the new module; old snapshot is only the parent source.
        raw = Path(costs.__file__).with_name("local_information_draft_lock.json").read_bytes()
        self.assertEqual(raw, pilot.old.encoded(lock))
        self.assertEqual(lock["planned_wire_utf8_bytes"], 442066)
        self.assertFalse(lock["formal_preregistration"])
        self.assertEqual(lock["run_status"], "NOT-RUN")
        self.assertEqual(lock["frontier_status"], "INCOMPLETE")
        self.assertIsNone(lock["fidelity_constrained_front"])
        self.assertTrue(all(a["observed_usage"] is None for a in lock["planned_primary"]))

    def test_partial_failed_attempt_distinct(self):
        r = costs.summarize(self.plan, self.fixture(5, True))
        v = r["informative"]
        self.assertEqual((v["attempted_requests"], v["observed_requests"]), (6, 5))
        self.assertEqual(v["attempt_elapsed_ns"], 800)
        self.assertEqual(v["observed_elapsed_ns"], 500)
        self.assertEqual(v["server_reported_usage_observed"]["total_tokens"], 60)
        self.assertIsNone(v["server_reported_usage_complete"]["total_tokens"])
        self.assertIsNone(v["captured_response_bytes_for_attempts"])
        self.assertGreater(v["captured_response_bytes_observed"], 0)
        self.assertIsNone(v["actual_transmitted_wire_bytes"])

    def test_complete_and_separate_latent(self):
        summary = self.fixture(180)
        r = costs.summarize(self.plan, summary)
        self.assertEqual(r["informative"]["planned_completion_token_cap"], 4032)
        self.assertEqual(r["withheld"]["planned_completion_token_cap"], 1728)
        self.assertEqual(r["informative"]["planned_wire_utf8_bytes"], 390694)
        self.assertEqual(r["withheld"]["planned_wire_utf8_bytes"], 51372)
        self.assertEqual(r["withheld"]["scoring_role"], "latent-label-agreement")
        self.assertEqual(r["withheld"]["complete_latent_label_matches"], 432)
        self.assertIsNone(r["withheld"]["observed_semantic_correct"])
        self.assertIsNone(r["informative"]["observed_latent_label_matches"])
        self.assertEqual(r["fidelity_constrained_front"], summary["comparison"]["fidelity_constrained_front"])
        for a in r["arms"]:
            self.assertEqual(a["primary"]["planned_requests"], 2)
            self.assertEqual(a["withheld"]["planned_requests"], 4)
            self.assertEqual([x["episodes"] for x in a["planned_reuse"]], [1, 10, 100])

    def test_inconsistent_usage_is_not_cost(self):
        replay = self.fixture(2)
        replay["rows"][0]["server_reported_usage"] = {
            "prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 99}
        result = costs.summarize(self.plan, replay)["informative"]
        self.assertEqual(result["observed_requests"], 2)
        self.assertEqual(result["observed_valid_usage_requests"], 1)
        self.assertEqual(result["server_reported_usage_observed"],
                         dict.fromkeys(("prompt_tokens", "completion_tokens", "total_tokens")))


if __name__ == "__main__":
    unittest.main()
