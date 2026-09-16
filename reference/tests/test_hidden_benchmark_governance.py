import copy
import unittest
from pathlib import Path

from sfm_avle_ref.benchmarks import (
    audit_hidden_benchmark,
    generate,
    generate_hidden,
    seed_commitment,
)
from sfm_avle_ref.contracts import validate_benchmark

ROOT = Path(__file__).resolve().parents[2]
SEED_PACKAGE = {
    "schema": "sfm-avle-hidden-seed/v1",
    "seed": 20260912,
    "nonce": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
}


class HiddenBenchmarkGovernanceTests(unittest.TestCase):
    def test_seed_commitment_and_hidden_generation_are_deterministic_without_seed_disclosure(self):
        commitment = seed_commitment(SEED_PACKAGE)
        self.assertEqual("bfd91e663a9f1ba903511395b69fd9be43821d0e461ce2ee4058596e7ce1e0f1", commitment)
        a = generate_hidden("OPEN", seed_package=SEED_PACKAGE, count=12, split_id="cert-1")
        b = generate_hidden("OPEN", seed_package=SEED_PACKAGE, count=12, split_id="cert-1")
        self.assertEqual(a, b)
        self.assertEqual(commitment, a["seed_commitment_sha256"])
        self.assertIsNone(a["seed"])
        self.assertEqual("HIDDEN-CERTIFICATION", a["benchmark_role"])
        self.assertEqual([], validate_benchmark(a))

    def test_public_seed_and_hidden_commitment_are_distinct_contracts(self):
        public = generate("OPEN", seed=20260912, count=4)
        hidden = generate_hidden("OPEN", seed_package=SEED_PACKAGE, count=4)
        self.assertIsInstance(public["seed"], int)
        self.assertIsNone(public["seed_commitment_sha256"])
        self.assertIsNone(hidden["seed"])
        self.assertRegex(hidden["seed_commitment_sha256"], r"^[0-9a-f]{64}$")

    def test_exact_overlap_detects_item_reuse_even_when_id_changes(self):
        hidden = generate_hidden("OPEN", seed_package=SEED_PACKAGE, count=6)
        public = generate("OPEN", seed=3, count=1)
        copied = copy.deepcopy(hidden["items"][0])
        copied["id"] = "renamed-public-item"
        public["items"] = [copied]
        audit = audit_hidden_benchmark(hidden, [public])
        self.assertEqual(1, audit["public_exact_overlap_count"])
        self.assertEqual("FAIL", audit["public_exact_overlap_status"])
        self.assertEqual("FAIL", audit["overall_status"])

    def test_reference_hidden_set_has_multiple_structure_signatures(self):
        hidden = generate_hidden("OPEN", seed_package=SEED_PACKAGE, count=24)
        audit = audit_hidden_benchmark(hidden, [])
        self.assertEqual(0, audit["public_exact_overlap_count"])
        self.assertGreater(audit["unique_structure_signature_count"], 1)
        self.assertFalse(audit["generator_collapse_detected"])
        self.assertEqual("PASS", audit["overall_status"])


if __name__ == "__main__":
    unittest.main()
