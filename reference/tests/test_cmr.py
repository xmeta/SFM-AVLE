import unittest

from sfm_avle_ref.cmr import EquivalenceStatus, canonicalize, compare, equivalence_is_success


class CMRTests(unittest.TestCase):
    def setUp(self):
        self.a = {
            "schema": "sfm-avle-cmr/v1",
            "entities": [{"id": "e2", "type": "x"}, {"id": "e1", "type": "x"}],
            "propositions": [
                {"predicate": "b", "arguments": [2]},
                {"predicate": "a", "arguments": [1]},
            ],
            "metadata": {"annotator": "A"},
        }

    def test_canonicalization_sorts_set_like_members_and_drops_metadata(self):
        b = {
            "schema": "sfm-avle-cmr/v1",
            "entities": list(reversed(self.a["entities"])),
            "propositions": list(reversed(self.a["propositions"])),
            "metadata": {"annotator": "B"},
        }
        self.assertEqual(canonicalize(self.a), canonicalize(b))
        self.assertEqual(EquivalenceStatus.EQUIVALENT, compare(self.a, b))

    def test_undecided_proof_checker_is_preserved(self):
        b = {**self.a, "propositions": [{"predicate": "c", "arguments": [1]}]}
        status = compare(self.a, b, lambda _a, _b: "UNDECIDED")
        self.assertEqual(EquivalenceStatus.UNDECIDED, status)
        self.assertFalse(equivalence_is_success(status))


if __name__ == "__main__":
    unittest.main()
