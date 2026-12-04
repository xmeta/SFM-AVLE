import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from research.lojban_tavi import local_information_e1_evidence_gate as g


class EvidenceGateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(g.runner, "run", side_effect=AssertionError("run forbidden")), \
             patch.object(g.runner, "http", side_effect=AssertionError("HTTP forbidden")), \
             patch.object(g.runner.subprocess, "Popen", side_effect=AssertionError("spawn forbidden")):
            cls.result = g.evaluate()

    def test_real_replay_counterexample(self):
        a=self.result["cases"]["lookup"]["public_panel"]
        b=self.result["cases"]["marker-conditioned"]["public_panel"]
        self.assertEqual(a["strong_supported_arms"],0)
        self.assertEqual(b["strong_supported_arms"],9)
        self.assertEqual(b["semantic"],{"correct":936,"observed_decisions":936,"planned_decisions":936})
        self.assertEqual(a["latent"]["correct"],432)
        self.assertEqual(b["latent"],{"correct":396,"observed_decisions":432,"planned_decisions":432})
        self.assertEqual(b["lookup_compatible_valid_requests"]["marker-conditioned"],180)
        self.assertEqual(b["lookup_compatible_valid_requests"]["unmodified"],144)
        self.assertEqual(len(b["by_arm"]),9)
        for arm in b["by_arm"].values():
            self.assertEqual(arm["semantic"]["correct"],104)
            self.assertEqual(arm["latent"]["correct"],44)
            self.assertEqual(set(arm["decode_axes"]),{"predicate","direction","scope","negation"})
            for v in arm["decode_axes"].values():
                self.assertEqual(v["correct"],v["planned_decisions"])

    def test_failures_and_scientific_credit(self):
        for name,reason in (("transport","TRANSPORT"),("http","HTTP_STATUS"),("envelope","ENVELOPE")):
            r=self.result["cases"][name]["public_panel"]
            self.assertEqual(r["outcomes"]["categories"],{
                "OBSERVED-VALID":18,"OBSERVED-FORMAT-INVALID":1,
                "FAILED-"+reason:1,"NOT-ATTEMPTED":160})
            self.assertIsNone(r["latent"]["correct"])
            self.assertEqual(r["latent"]["observed_decisions"],0)
            self.assertEqual(r["frontier_status"],"COMPUTED")
        for case in self.result["cases"].values():
            r=case["public_panel"]
            self.assertTrue(r["full_public_replay_equal"])
            self.assertTrue(r["original_bytes_preserved"])
            self.assertEqual(r["omitted_auxiliary_count"],3)
            s=case["scientific_admission"]
            self.assertEqual(s["status"],"BLOCKED")
            self.assertFalse(s["public_panel_generalization_credit"])
            self.assertEqual(s["actual_model_measurements"],0)
            self.assertIsNone(s["actual_observed_cost"])
            self.assertIsNone(s["descriptive_front"])
            self.assertIsNone(s["fidelity_constrained_front"])
        self.assertEqual(self.result["offline_blockers"],list(g.BLOCKERS))
        self.assertEqual(self.result["gpu_startup_count"],0)
        self.assertEqual(self.result["evaluation_posts"],0)

    def test_actual_artifact_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with patch.object(g.runner, "run", side_effect=AssertionError("run forbidden")), \
                 patch.object(g.runner, "http", side_effect=AssertionError("HTTP forbidden")), \
                 patch.object(g.runner.subprocess, "Popen", side_effect=AssertionError("spawn forbidden")):
                g.fixture(root, failure="TRANSPORT")
                before=g.pub.census(root)
                with self.assertRaises(ValueError):
                    g.pub.build_publication(root,g.design.PLAN_PIN,g.design.MANIFEST_PIN,
                                            evidence_kind="OBSERVED")
                for name in ("000-response.json","000-attempt.json","plan.json"):
                    with self.subTest(name=name):
                        p=root/name
                        p.write_bytes(before[name]+b" ")
                        with self.assertRaises(ValueError):
                            g.assess(root)
                        p.write_bytes(before[name])
                p=root/"summary.json"
                summary=g.pub.strict_json(before[p.name])
                summary["rows"][144]["semantic_correct"]=1
                p.write_bytes(g.pub.encoded(summary))
                with self.assertRaises(ValueError):
                    g.assess(root)
                p.write_bytes(before[p.name])
                self.assertEqual(g.pub.census(root),before)
