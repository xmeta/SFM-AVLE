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
        self.assertEqual("a2feb3bfd25f76bd4cd340c7155405da654284ec47ebe19ab1094d51d0f88917", a["content_sha256"])

    def test_seed_changes_content(self):
        self.assertNotEqual(generate("OPEN", seed=1, count=4)["content_sha256"], generate("OPEN", seed=2, count=4)["content_sha256"])


if __name__ == "__main__":
    unittest.main()
