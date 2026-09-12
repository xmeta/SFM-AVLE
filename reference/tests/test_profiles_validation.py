import hashlib
import json
import unittest
from pathlib import Path

from sfm_avle_ref.profiles import load_canonical_profiles
from sfm_avle_ref.validation_adapter import load_construct_validation

ROOT = Path(__file__).resolve().parents[2]


class ProfileValidationTests(unittest.TestCase):
    def test_runtime_profile_projections_match_normative_manifests(self):
        profiles = load_canonical_profiles(ROOT)
        self.assertEqual({"CR-T", "CR-S", "AV-M", "IL-A"}, set(profiles))
        for pid, runtime in profiles.items():
            cached = json.loads((ROOT / f"reference/profiles/{pid}-2.0.0.json").read_text())
            self.assertEqual(runtime, cached)
            source = ROOT / runtime["canonical_manifest"]
            self.assertEqual(runtime["canonical_manifest_sha256"], hashlib.sha256(source.read_bytes()).hexdigest())

    def test_construct_validation_adapter_preserves_cvl1_scope(self):
        data = load_construct_validation(ROOT / "validation/results/reference-summary.json")
        self.assertEqual("CVL-1", data["overall_level"])
        self.assertEqual("PASS", data["status"])
        self.assertIn("not empirical", data["empirical_scope_note"])


if __name__ == "__main__":
    unittest.main()
