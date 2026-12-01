import copy
import hashlib
import json
import unittest
from pathlib import Path

from sfm_avle_ref.certification import (
    derive_certification_id, finalize_certificate, sha256_object, validate_ai_governance_report, validate_final_certificate,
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
            "spec_version": "3.8.0",
            "profile_id": "CR-S",
            "calibration_id": "CR-S/5.0.0",
            "calibration_equivalence_id": "CR-S/5",
            "calibration_manifest_sha256": "a" * 64,
            "budget_registry_id": "SFM-AVLE-BUDGETS/1.0.4",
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
                "implementation_version": "0.4.0",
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
    def test_supported_versions_for_issuance_and_verification(self):
        for cls in ("CANONICAL", "CUSTOM"):
            draft = draft_certificate()
            draft["certification_class"] = cls
            current = finalize_certificate(draft)
            self.assertEqual([], validate_final_certificate(current))
            for version in ("3.7.0", "3.9.0", "3.9.0-rc.1", "3.9.0-rc.1+build.1",
                            "3.9.0-rc.2", "3.9.0+build.1", "4.0.0", None):
                with self.subTest(cls=cls, version=version):
                    historical_or_unknown = copy.deepcopy(current)
                    historical_or_unknown["identity"]["spec_version"] = version
                    historical_or_unknown["certification_id"] = derive_certification_id(historical_or_unknown)
                    for repo in (None, ROOT):
                        with self.assertRaisesRegex(ValueError, "unsupported spec_version for certificate issuance"):
                            finalize_certificate(historical_or_unknown, repo=repo)
                        errors = validate_final_certificate(historical_or_unknown, repo=repo)
                        if version == "3.7.0":
                            self.assertEqual([], errors)
                        else:
                            self.assertIn("unsupported spec_version for certificate verification", errors)

    def test_certificate_emitted_by_370_issuer(self):
        path = ROOT / "reference/fixtures/certification-3.7.0.json"
        cert = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual("3.7.0", cert["identity"]["spec_version"])
        self.assertEqual(
            "SFM-AVLE-CERT/92c0f63a8b052116d726a1335cbd19be58583d68339584b1558a8804b998a03b",
            cert["certification_id"],
        )
        for repo in (None, ROOT):
            with self.subTest(repo=repo):
                self.assertEqual([], validate_final_certificate(cert, repo=repo))
                with self.assertRaisesRegex(ValueError, "unsupported spec_version for certificate issuance"):
                    finalize_certificate(cert, repo=repo)
        cert["identity"]["implementation"]["environment_id"] += "-changed"
        self.assertTrue(any("certification_id" in error for error in validate_final_certificate(cert, repo=ROOT)))

    def test_finalize_is_deterministic_and_valid(self):
        cert = finalize_certificate(draft_certificate())
        self.assertEqual([], validate_final_certificate(cert))
        self.assertEqual(cert["certification_id"], derive_certification_id(cert))
        self.assertEqual(cert["identity"]["gate_results_sha256"], sha256_object(cert["gate_results"]))
        self.assertEqual(
            "SFM-AVLE-CERT/f9708a3e00ef693c5feb51d1a4f93bbb9321c32506b86ec8c6949b9ba67f4e1d",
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
        ai_path = ROOT / profile["ai_certification_benchmark_policy_path"]
        identity["claim_policies"] = [{
            "policy_id": profile["ai_certification_benchmark_policy_id"],
            "content_sha256": hashlib.sha256(ai_path.read_bytes()).hexdigest(),
        }]
        cert = finalize_certificate(draft, repo=ROOT)
        self.assertEqual([], validate_final_certificate(cert, repo=ROOT))
        cert["identity"]["budget_registry_sha256"] = "0" * 64
        self.assertIn("canonical identity mismatch: budget_registry_sha256", validate_final_certificate(cert, repo=ROOT))

    def test_current_canonical_ai_profile_requires_exact_ai_policy_binding(self):
        draft = draft_certificate()
        profile = load_canonical_profiles(ROOT)["CR-S"]
        identity = draft["identity"]
        identity.update({
            "calibration_id": profile["calibration_id"],
            "calibration_equivalence_id": profile["calibration_equivalence_id"],
            "calibration_manifest_sha256": profile["canonical_manifest_sha256"],
            "budget_registry_id": profile["budget_registry_id"],
            "budget_registry_sha256": hashlib.sha256((ROOT / profile["budget_registry_path"]).read_bytes()).hexdigest(),
            "gate_policy_id": profile["certification_gate_policy_id"],
            "gate_policy_sha256": hashlib.sha256((ROOT / profile["certification_gate_policy_path"]).read_bytes()).hexdigest(),
        })
        identity["coverage"] = {
            "text_channels": profile["required_text_channels"],
            "speech_channels": profile["required_speech_channels"],
            "cross_modal_directions": profile["required_cross_modal_directions"],
            "empirical_cross_modal_channels": profile["required_empirical_cross_modal_channels"],
        }
        identity["claim_policies"] = []
        with self.assertRaisesRegex(ValueError, "AI certification benchmark policy binding"):
            finalize_certificate(draft, repo=ROOT)

    def test_il_a_current_canonical_does_not_require_ai_benchmark_policy(self):
        draft = draft_certificate()
        profile = load_canonical_profiles(ROOT)["IL-A"]
        identity = draft["identity"]
        identity.update({
            "profile_id": "IL-A",
            "calibration_id": profile["calibration_id"],
            "calibration_equivalence_id": profile["calibration_equivalence_id"],
            "calibration_manifest_sha256": profile["canonical_manifest_sha256"],
            "budget_registry_id": profile["budget_registry_id"],
            "budget_registry_sha256": hashlib.sha256((ROOT / profile["budget_registry_path"]).read_bytes()).hexdigest(),
            "gate_policy_id": profile["certification_gate_policy_id"],
            "gate_policy_sha256": hashlib.sha256((ROOT / profile["certification_gate_policy_path"]).read_bytes()).hexdigest(),
            "claim_policies": [],
        })
        identity["coverage"] = {
            "text_channels": profile["required_text_channels"],
            "speech_channels": profile["required_speech_channels"],
            "cross_modal_directions": profile["required_cross_modal_directions"],
            "empirical_cross_modal_channels": profile["required_empirical_cross_modal_channels"],
        }
        cert = finalize_certificate(draft, repo=ROOT)
        self.assertEqual([], validate_final_certificate(cert, repo=ROOT))

    def test_ai_governance_rejects_unsupported_spec_versions(self):
        certificate = finalize_certificate(draft_certificate())
        report = {}
        expected_errors = {
            "3.7.0": [],
            "3.8.0": ["AI-containing certificate missing ai_benchmark_governance report block"],
        }
        for version in ("3.7.0", "3.8.0", "3.9.0", "3.9.0-rc.1", "3.9.0-rc.1+build.1",
                        "3.9.0-rc.2", "3.9.0+build.1", "4.0.0", None):
            candidate = copy.deepcopy(certificate)
            candidate["identity"]["spec_version"] = version
            candidate["certification_id"] = derive_certification_id(candidate)
            expected = expected_errors.get(version, ["unsupported spec_version for certificate verification"])
            for repo in (None, ROOT):
                with self.subTest(version=version, repo=repo):
                    self.assertEqual(expected, validate_ai_governance_report(candidate, report, repo=repo))

    def test_ai_governance_pass_binds_policy_and_hidden_commitment(self):
        draft = draft_certificate()
        policy_path = ROOT / "spec/3.8.0/certification/ai-benchmark-policy-1.0.0.yaml"
        policy_sha = hashlib.sha256(policy_path.read_bytes()).hexdigest()
        draft["identity"]["claim_policies"] = [{"policy_id": "AI-CERT-BENCH/1.0.0", "content_sha256": policy_sha}]
        draft["identity"]["benchmarks"][0]["seed_commitment_sha256"] = "7" * 64
        report = {"ai_benchmark_governance": {
            "policy_id": "AI-CERT-BENCH/1.0.0", "policy_sha256": policy_sha,
            "applicability": "REQUIRED", "status": "PASS",
            "hidden_certification": {
                "generator_id": "sfm-avle-reference", "generator_version": "0.4.0",
                "generator_source_sha256": "1" * 64, "seed_commitment_sha256": "7" * 64,
                "split_id": "hidden-certification", "item_content_sha256": "2" * 64,
                "custodian_id": "custodian", "access_log_sha256": "3" * 64,
                "public_exact_overlap_count": 0, "public_exact_overlap_status": "PASS",
                "generator_collapse_audit_status": "PASS",
            },
            "release_and_retirement": {"release_mode": "EMBARGOED-ACTIVE"},
            "exception": {"used": False, "reason": None},
        }}
        self.assertEqual([], validate_ai_governance_report(draft, report, repo=ROOT))

    def test_ai_governance_limited_caps_pass(self):
        draft = draft_certificate()
        policy_path = ROOT / "spec/3.8.0/certification/ai-benchmark-policy-1.0.0.yaml"
        policy_sha = hashlib.sha256(policy_path.read_bytes()).hexdigest()
        draft["identity"]["claim_policies"] = [{"policy_id": "AI-CERT-BENCH/1.0.0", "content_sha256": policy_sha}]
        report = {"ai_benchmark_governance": {
            "policy_id": "AI-CERT-BENCH/1.0.0", "policy_sha256": policy_sha,
            "applicability": "REQUIRED", "status": "CONTAMINATION-CONTROL-LIMITED",
            "exception": {"used": True, "reason": "provider does not permit hidden item execution"},
        }}
        errors = validate_ai_governance_report(draft, report, repo=ROOT)
        self.assertIn("CONTAMINATION-CONTROL-LIMITED cannot issue PASS certificate", errors)

    def test_ai_governance_fail_requires_not_certified(self):
        draft = draft_certificate()
        policy_path = ROOT / "spec/3.8.0/certification/ai-benchmark-policy-1.0.0.yaml"
        policy_sha = hashlib.sha256(policy_path.read_bytes()).hexdigest()
        draft["identity"]["claim_policies"] = [{"policy_id": "AI-CERT-BENCH/1.0.0", "content_sha256": policy_sha}]
        report = {"ai_benchmark_governance": {
            "policy_id": "AI-CERT-BENCH/1.0.0", "policy_sha256": policy_sha,
            "applicability": "REQUIRED", "status": "FAIL",
        }}
        self.assertIn("AI benchmark governance FAIL requires NOT CERTIFIED", validate_ai_governance_report(draft, report, repo=ROOT))


if __name__ == "__main__":
    unittest.main()
