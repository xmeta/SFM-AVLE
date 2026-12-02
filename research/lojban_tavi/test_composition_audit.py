"""Regression tests for the post-review resource reporting boundary."""
import unittest

from research.lojban_tavi import compare
from research.lojban_tavi import composition_audit as audit


class ResourceAttributionTest(unittest.TestCase):
    def setUp(self):
        self.contract, _ = audit.load()
        self.parent = compare.load_contract()
        self.inventory = {p: audit.resource(p, pin)
                          for p, pin in self.contract["resource_git_blob_pins"].items()}
        self.external = {"html_bytes": 100, "wasm_bytes": 70}
        self.report = audit.attributed_resources(
            self.contract, self.parent, self.inventory, self.external)

    def size(self, paths):
        return sum((audit.ROOT / p).stat().st_size for p in paths)

    def test_shared_and_specific_are_disjoint_and_exhaustive_for_attribution(self):
        shared = self.report["shared_resources"]
        common = set(shared["paths"])
        self.assertEqual(common, {"research/lojban_tavi/contract.json",
                                  "research/lojban_tavi/compare.py"})
        self.assertEqual(shared["local_bytes"], self.size(common))
        resources = self.report["candidate_resources"]
        self.assertEqual(len(resources), 10)
        self.assertEqual(set(resources), {name for group in self.parent["classes"].values()
                                          for name in group})
        for name, row in resources.items():
            with self.subTest(name=name):
                specific = row["candidate_specific_paths"]
                self.assertEqual(len(specific), len(set(specific)))
                self.assertFalse(common.intersection(specific))
                family = ("lojban" if name.startswith("lojban") else "tavi") + (
                    "_code" if name.endswith(("-fixed", "-compact")) else "_literal")
                self.assertEqual(set(specific), set(self.contract["resources"][family]) - common)
                self.assertEqual(row["shared_local_bytes"], self.size(common))
                self.assertEqual(row["candidate_specific_local_bytes"], self.size(specific))
                total = self.size(common | set(specific))
                self.assertEqual(row["attributed_local_total_bytes"], total)
                self.assertEqual(row["shared_local_bytes"] + row["candidate_specific_local_bytes"], total)
                spec_bytes = self.size(p for p in common | set(specific) if p.endswith(".md"))
                self.assertEqual(row["attributed_spec_bytes"], spec_bytes)
                self.assertEqual(row["attributed_code_and_data_bytes"], total - spec_bytes)
                self.assertNotIn("unique_local_bytes", row)
                self.assertNotIn("executed_harness_and_distribution", row)

    def test_literal_does_not_inherit_compact_import(self):
        for name in ("tavi-literal-payload", "tavi-literal-utterance"):
            row = self.report["candidate_resources"][name]
            self.assertEqual(set(row["candidate_specific_paths"]),
                             {"research/tavi/language.py", "research/tavi/LANGUAGE.md"})
        for name in ("tavi-fixed", "tavi-compact"):
            self.assertIn("research/tavi/compact.py",
                          self.report["candidate_resources"][name]["candidate_specific_paths"])

    def test_external_parser_and_unmeasured_closure_are_separate(self):
        self.assertEqual(self.report["runtime_dependency_closure"],
                         {"state": "NOT-MEASURED", "bytes": None})
        for name, row in self.report["candidate_resources"].items():
            self.assertEqual(row["external_parser"],
                             self.external if name.startswith("lojban") else None)
            self.assertEqual(row["learning"], "NOT-MEASURED")
            self.assertEqual(row["introduction"], "NOT-MEASURED")

    def test_duplicate_registered_paths_are_not_double_counted(self):
        self.contract["resources"]["tavi_literal"].extend(
            ["research/tavi/language.py", "research/lojban_tavi/compare.py"])
        changed = audit.attributed_resources(
            self.contract, self.parent, self.inventory, self.external)
        self.assertEqual(changed, self.report)


if __name__ == "__main__":
    unittest.main()
