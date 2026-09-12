import copy
import hashlib
import unittest
from pathlib import Path

from sfm_avle_ref.certification import (
    derive_certification_id, finalize_certificate, sha256_object, validate_final_certificate,
)
from sfm_avle_ref.profiles import load_canonical_profiles

ROOT = Path(__file__).resolve().parents[2]


def draft_certificate():
    policy = "SFM-AVLE-GATES/1.0.0"
    gates = {
        "G1": {"status": "PASS", "criterion_binding": f"{policy}#G1"},
        "G2": {"status": "NOT APPLICABLE", "criterion_binding": f"{policy}#G2"},
        "G3": {"status": "PASS", "criterion_binding": f"{policy}#G3"},
        "G4": {"status": "NOT APPLICABLE", "criterion_binding": f"{policy}#G4"},
        "G5": {"status": "NOT APPLICABLE", "criterion_binding": f"{policy}#G5"},
        "G6": {"status": "PASS", "criterion_binding": f"{policy}#G6"},
        "G7": {"status": "PASS", "criterion_binding": f"{policy}#G7"},
        "G8": {"status": "PASS", "criterion_binding": f"{policy}#G8"},
        "G9": {"status": "NOT APPLICABLE", "criterion_binding": f"{policy}#G9"},
    }
    return {
        "schema": "sfm-avle-certification/v1",
        "certification_id": None,
        "certification_class": "CANONICAL",
        "identity": {
            "spec_version": "3.7.0",
            "profile_id": "CR-S",
            "calibration_id": "CR-S/4.0.0",
            "calibration_equivalence_id": "CR-S/4",
            "calibration_manifest_sha256": "a" * 64,
            "budget_registry_id": "SFM-AVLE-BUDGETS/1.0.3",
            "budget_registry_sha256": "b" * 64,
            "gate_policy_id": policy,
            "gate_policy_sha256": "c" * 64,
            "claim_policies": [],
            "benchmark_set_id": "REFERENCE-CERT/1.0.0",
            "benchmarks": [
                {"benchmark_id": "BETA", "benchmark_version": "1.0.0", "content_sha256": "e" * 64, "split_id": "test"},
                {"benchmark_id": "ALPHA", "benchmark_version": "1.0.0", "content_sha256": "d" * 64, "split_id": "test"},
            ],
            "implementation": {
                "implementation_id": "sfm-avle-reference",
                "implementation_version": "0.3.0",
                "source_sha256": "f" * 64,
                "source_commit": "1" * 40,
                "environment_id": "reference-env/1",
            },
            "coverage": {
                "text_channels": ["HH", "AA", "HA", "AH"],
                "speech_channels": ["S-TT", "S-HH"],
                "cross_modal_directions": ["T->PHI", "PHI->T"],
                "empirical_cross_modal_channels": ["S-HH"],
            },
            "gate_results_sha256": None,
            "evaluation_report_sha256": "9" * 64,
            "base_canonical_calibration_id": None,
            "deviations": [],
        },
        "status": "PASS",
        "gate_results": gates,
        "reproducibility_level": "R3",
        "lifecycle": {"supersedes": [], "revocation_reference": None},
    }


class CertificationTests(unittest.TestCase):
    def test_finalize_is_deterministic_and_valid(self):
        cert = finalize_certificate(draft_certificate())
        self.assertEqual([], validate_final_certificate(cert))
        self.assertEqual(cert["certification_id"], derive_certification_id(cert))
        self.assertEqual(cert["identity"]["gate_results_sha256"], sha256_object(cert["gate_results"]))
        self.assertEqual(
            "SFM-AVLE-CERT/40e36e2419d4aa2addd542c5f1edb28656a73c318ef9be3535ea1b74c3730ba8",
            cert["certification_id"],
        )

    def test_identity_is_order_and_unicode_normalization_stable(self):
        a = draft_certificate()
        b = copy.deepcopy(a)
        b["identity"]["benchmarks"].reverse()
        b["identity"]["coverage"]["text_channels"].reverse()
        b["identity"]["coverage"]["speech_channels"].reverse()
        policies = [
            {"policy_id": "CLAIM-B/1", "content_sha256": "4" * 64},
            {"policy_id": "CLAIM-A/1", "content_sha256": "3" * 64},
        ]
        a["identity"]["claim_policies"] = copy.deepcopy(policies)
        b["identity"]["claim_policies"] = list(reversed(copy.deepcopy(policies)))
        a["identity"]["implementation"]["environment_id"] = "caf\u00e9-env"
        b["identity"]["implementation"]["environment_id"] = "cafe\u0301-env"
        self.assertEqual(finalize_certificate(a)["certification_id"], finalize_certificate(b)["certification_id"])

    def test_status_tampering_breaks_certificate_id(self):
        cert = finalize_certificate(draft_certificate())
        cert["status"] = "FAIL"
        self.assertIn("certification_id does not match canonical identity payload", validate_final_certificate(cert))

    def test_gate_result_tampering_breaks_digest(self):
        cert = finalize_certificate(draft_certificate())
        cert["gate_results"]["G3"]["status"] = "FAIL"
        self.assertIn("gate_results_sha256 does not match gate_results", validate_final_certificate(cert))

    def test_incomplete_draft_is_refused(self):
        draft = draft_certificate()
        draft["identity"]["benchmark_set_id"] = None
        with self.assertRaisesRegex(ValueError, "identity missing benchmark_set_id"):
            finalize_certificate(draft)

    def test_unbound_claim_policy_is_refused(self):
        draft = draft_certificate()
        draft["gate_results"]["G4"]["criterion_binding"] = "CLAIM-SAFETY/1#G4"
        with self.assertRaisesRegex(ValueError, "unbound criterion policy for G4"):
            finalize_certificate(draft)
        draft["identity"]["claim_policies"] = [{"policy_id": "CLAIM-SAFETY/1", "content_sha256": "2" * 64}]
        self.assertEqual([], validate_final_certificate(finalize_certificate(draft)))

    def test_pass_status_cannot_hide_conditional_gate(self):
        draft = draft_certificate()
        draft["gate_results"]["G6"]["status"] = "CONDITIONAL"
        with self.assertRaisesRegex(ValueError, "PASS certificate contains"):
            finalize_certificate(draft)

    def test_current_g4_pass_requires_claim_specific_policy(self):
        draft = draft_certificate()
        draft["gate_results"]["G4"]["status"] = "PASS"
        with self.assertRaisesRegex(ValueError, "G4 assessed claim requires claim-specific policy binding"):
            finalize_certificate(draft)
        draft["identity"]["claim_policies"] = [{"policy_id": "CLAIM-SAFETY/1", "content_sha256": "2" * 64}]
        draft["gate_results"]["G4"]["criterion_binding"] = "CLAIM-SAFETY/1#G4"
        self.assertEqual([], validate_final_certificate(finalize_certificate(draft)))

    def test_current_canonical_identity_binds_to_repository_artifacts(self):
        draft = draft_certificate()
        profile = load_canonical_profiles(ROOT)["CR-S"]
        identity = draft["identity"]
        identity["calibration_id"] = profile["calibration_id"]
        identity["calibration_equivalence_id"] = profile["calibration_equivalence_id"]
        identity["calibration_manifest_sha256"] = profile["canonical_manifest_sha256"]
        identity["budget_registry_id"] = profile["budget_registry_id"]
        identity["budget_registry_sha256"] = hashlib.sha256((ROOT / profile["budget_registry_path"]).read_bytes()).hexdigest()
        identity["gate_policy_id"] = profile["certification_gate_policy_id"]
        identity["gate_policy_sha256"] = hashlib.sha256((ROOT / profile["certification_gate_policy_path"]).read_bytes()).hexdigest()
        identity["coverage"] = {
            "text_channels": profile["required_text_channels"],
            "speech_channels": profile["required_speech_channels"],
            "cross_modal_directions": profile["required_cross_modal_directions"],
            "empirical_cross_modal_channels": profile["required_empirical_cross_modal_channels"],
        }
        cert = finalize_certificate(draft, repo=ROOT)
        self.assertEqual([], validate_final_certificate(cert, repo=ROOT))
        cert["identity"]["budget_registry_sha256"] = "0" * 64
        self.assertIn("canonical identity mismatch: budget_registry_sha256", validate_final_certificate(cert, repo=ROOT))


if __name__ == "__main__":
    unittest.main()
