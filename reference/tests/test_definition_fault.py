import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import definition_fault as f


class DefinitionFaultTest(unittest.TestCase):
    def test_census(self):
        report = f.run()
        self.assertEqual(report["protocol"], "TAVI-DEFINITION-FAULT/0.1.0")
        self.assertEqual(report["contract_blob"], "be1acaa099da0723b7b19839ecffd30b0103cfbb")
        self.assertEqual(report["contract_sha256"], sha256(f.PATH.read_bytes()).hexdigest())
        self.assertEqual(report["certification_effect"], "NONE")
        self.assertEqual(report["verified_ast_vectors"], 128)
        self.assertEqual(report["empirical_fault_probability"], "NOT-MEASURED")
        results = report["results"]
        self.assertEqual(results["ordered_pairs"], 992)
        self.assertEqual(results["reuse"], {
            "events": 992, "request_slots": 3968, "structural_mismatches": 3968,
            "world_cells": 1015808, "truth_mismatches": 253952,
            "distinguishable_request_slots": 3952,
            "affected_slots_histogram": {"3": 16, "4": 976},
            "by_context_truth_mismatches": [30720, 96256, 96256, 30720]})
        self.assertEqual(results["inline"], {
            "events": 3968, "request_slots": 15872, "structural_mismatches": 3968,
            "world_cells": 4063232, "truth_mismatches": 253952,
            "distinguishable_request_slots": 3952,
            "affected_slots_histogram": {"0": 16, "1": 3952},
            "by_context_truth_mismatches": [30720, 96256, 96256, 30720]})
        self.assertEqual(results["missing"], {"reuse_attempts": 128, "reuse_rejected": 128,
                                               "inline_attempts": 128, "inline_recovered": 128})

    def test_wrong_but_valid_definition(self):
        intended = ("any", "and", "xy", "none")
        wrong = ("any", "and", "xy", "whole")
        correct_session = f.candidate.Session()
        wrong_session = f.candidate.Session()
        correct_session.install("di nu bi ke po tu ro pu tu")
        wrong_session.install("di nu no bi ke po tu ro pu tu")
        call = "da ba ko so pu nu pu"
        ctx = ("all", "or")
        a = correct_session.request(call, "reuse")
        b = wrong_session.request(call, "reuse")
        self.assertEqual(a, f.ast(intended, ctx))
        self.assertEqual(b, f.ast(wrong, ctx))
        self.assertFalse(f.candidate.evaluate(a, 0))
        self.assertTrue(f.candidate.evaluate(b, 0))
        self.assertFalse(f.gold(intended, ctx, 256) & 1)
        self.assertTrue(f.gold(wrong, ctx, 256) & 1)
        inline = "da ba ko so pu bi ke po tu ro pu tu"
        for session in (f.candidate.Session(), correct_session, wrong_session):
            self.assertEqual(session.request(inline, "inline"), a)

    def test_contract_and_parent_integrity(self):
        raw = f.PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "contract.json"
            with patch.object(f, "PATH", path):
                with self.assertRaises(FileNotFoundError):
                    f.run()
                path.write_bytes(raw + b" ")
                with self.assertRaisesRegex(ValueError, "contract changed"):
                    f.run()
            # Correct own contract, changed pinned parent bytes.
            root = Path(tmp)
            parent = root / "research/tavi/defined_concept.py"
            parent.parent.mkdir(parents=True)
            parent.write_text("# altered\n", encoding="utf-8")
            with patch.object(f, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "parent changed"):
                    f.run()


if __name__ == "__main__":
    unittest.main()
