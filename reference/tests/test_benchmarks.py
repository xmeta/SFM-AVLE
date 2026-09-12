import unittest

from sfm_avle_ref.benchmarks import FAMILIES, generate
from sfm_avle_ref.contracts import validate_benchmark


class BenchmarkTests(unittest.TestCase):
    def test_all_families_generate_valid_documents(self):
        for family in FAMILIES:
            doc = generate(family, seed=11, count=5)
            self.assertEqual([], validate_benchmark(doc), family)
            self.assertEqual(family, doc["family"])
            self.assertEqual(5, len(doc["items"]))

    def test_generation_is_deterministic(self):
        a = generate("OPEN", seed=7, count=4)
        b = generate("OPEN", seed=7, count=4)
        self.assertEqual(a, b)
        self.assertEqual("7efb35014579b042938df5bc3cd17abf67377dd36d8d90a1ab090a9be0d3edec", a["content_sha256"])

    def test_seed_changes_content(self):
        self.assertNotEqual(generate("OPEN", seed=1, count=4)["content_sha256"], generate("OPEN", seed=2, count=4)["content_sha256"])


if __name__ == "__main__":
    unittest.main()
