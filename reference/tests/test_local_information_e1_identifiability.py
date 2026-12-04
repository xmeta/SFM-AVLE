from copy import deepcopy
import unittest

from research.lojban_tavi import local_information_e1_identifiability as s


class IdentifiabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan=s.load()

    def test_exact_wire_and_design(self):
        r=s.evaluate()
        self.assertEqual(r["fixed_wire_hashes_verified"],180)
        d=r["design"]
        self.assertEqual(d["primary_decisions_across_arms"],216)
        self.assertEqual(d["shared_unique_primary_semantic_cells"],24)
        self.assertEqual(d["public_oracle_distinct_target_keys"],8)
        self.assertEqual(d["public_oracle_exact_semantic_requests"],144)
        self.assertEqual(d["public_oracle_exact_masked_requests"],36)
        self.assertEqual(d["max_vertex_disjoint_world_pairs"],8)
        self.assertEqual(d["masked_late_indicator_design_rank"],2)
        self.assertFalse(d["actual_model_semantic_identification_verified"])
        self.assertIsNone(r["descriptive_front"])
        self.assertTrue(r["synthetic_analysis"]["masked_label_change_preserves_both_fronts"])
        self.assertEqual(r["synthetic_replay_reports"]["synthetic_report_equivalence_scenarios"],3)

    def test_pin_refuses_noncanonical_or_changed_bytes(self):
        raw=s._parent_bytes()
        for value in (raw+b" ",raw[:-1],b"{}",bytearray(raw)):
            with self.assertRaises(ValueError):
                s.load(value)

    def test_failure_categories_and_full_public_equivalence(self):
        for reason in ("TRANSPORT","ENVELOPE","HTTP_STATUS"):
            f=s._synthetic_replay(self.plan,reason)
            p={**f,"omitted_artifacts":["server-local.log"],"artifact_verification":"PARTIAL-ORIGINALS-NOT-VERIFIED"}
            out=s.compare_replays(self.plan,f,p)
            self.assertEqual(out["categories"]["FAILED-"+reason],1)
            self.assertEqual(out["categories"]["OBSERVED-FORMAT-INVALID"],1)
            self.assertEqual(out["categories"]["NOT-ATTEMPTED"],177)
            self.assertEqual(out["by_scoring_role"]["latent-label-agreement"],{"NOT-ATTEMPTED":36})
            self.assertFalse(out["artifact_authentication_performed"])

    def test_reject_forged_failure_and_mask_credit(self):
        for change in (lambda f:f["rows"][2].update(correct=0),
                       lambda f:f["attempts"][2].update(failure_message="ENVELOPE"),
                       lambda f:f["rows"][144].update(semantic_correct=1),
                       lambda f:f["rows"][144].update(correct=0),
                       lambda f:f["rows"][0].update(cell_indices=[999])):
            f=s._synthetic_replay(self.plan)
            change(f)
            with self.assertRaises(ValueError):
                s.classify_replay(self.plan,f)

    def test_reject_public_report_drift(self):
        f=s._synthetic_replay(self.plan)
        p=deepcopy(f)
        p.update(omitted_artifacts=["server-local.log"],artifact_verification="PARTIAL-ORIGINALS-NOT-VERIFIED")
        p["rows"][0]["correct"]=0
        with self.assertRaises(ValueError):
            s.compare_replays(self.plan,f,p)
        p={**f,"omitted_artifacts":["000-wire.json"],"artifact_verification":"PARTIAL-ORIGINALS-NOT-VERIFIED"}
        with self.assertRaises(ValueError):
            s.compare_replays(self.plan,f,p)
