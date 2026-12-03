import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from research.tavi import defined_concept as d


class DefinedConceptTest(unittest.TestCase):
    def test_census(self):
        result = d.run()
        self.assertEqual(result["protocol"], "TAVI-DEFINED-CONCEPT/0.1.0")
        self.assertEqual(result["contract_blob"], "a78ae72633bba5bed0ef654475400401c2c835cd")
        self.assertEqual(result["contract_sha256"], sha256(d.PATH.read_bytes()).hexdigest())
        self.assertEqual(result["evidence_role"], "PUBLIC-DEVELOPMENT-FORMAL-TEXT")
        self.assertEqual(result["certification_effect"], "NONE")
        self.assertEqual(result["diagnostics"], {
            "concepts": 32, "requests": 128, "world_cells": 32768, "concept_cells": 16384,
            "distinct_concept_vectors": 32, "distinct_request_vectors": 120,
            "true_request_cells": 16384, "break_even_uses": 2})
        self.assertEqual(result["candidates"], {
            "inline": {"messages": 128, "tokens": 1632, "ascii_bytes": 4768},
            "reuse": {"messages": 160, "tokens": 1208, "ascii_bytes": 3464}})

    def test_expansion_and_session_isolation(self):
        call = "da ba ko so pu nu pu"
        inline = "da ba ko so pu bi ke po tu ro pu tu"
        definition = "di nu bi ke po tu ro pu tu"
        s = d.Session()
        with self.assertRaisesRegex(ValueError, "undefined concept"):
            s.request(call, "reuse")
        ast = s.install(definition)
        self.assertEqual(ast, ("q", "any", ("and", ("p", 1), ("r", 0, 1))))
        expanded = s.request(call, "reuse")
        self.assertEqual(expanded, ("q", "all", ("or", ("s", 0), ast)))
        self.assertEqual(expanded, s.request(inline, "inline"))
        self.assertFalse(d.evaluate(expanded, 0))
        self.assertTrue(d.evaluate(expanded, 255))
        # P(1) only; R(0,1) only: concept extension is {0}, not {1}.
        self.assertTrue(d.evaluate(ast, 34, (0,)))
        self.assertFalse(d.evaluate(ast, 34, (1,)))
        with self.assertRaisesRegex(ValueError, "already defined"):
            s.install(definition)
        fresh = d.Session()
        with self.assertRaisesRegex(ValueError, "undefined concept"):
            fresh.request(call, "reuse")
        fresh.install("di nu no bi ke po tu ro pu tu")
        other = fresh.request(call, "reuse")
        self.assertNotEqual(other, expanded)
        self.assertTrue(d.evaluate(other, 0))
        self.assertFalse(d.evaluate(expanded, 0))

    def test_rejections(self):
        for msg in ("di nu bi ke po pu ro pu tu",
                    "di nu bi ke po tu ro pu pu",
                    "di nu bi ke po tu nu pu",
                    "di nu no bi ke no po tu ro pu tu",
                    "di nu bi ke po tu ro pu tu no",
                    "di nu bi ke po tu ro pu",
                    "di pu bi ke po tu ro pu tu"):
            s = d.Session()
            with self.subTest(msg=msg), self.assertRaises(ValueError):
                s.install(msg)
            with self.assertRaisesRegex(ValueError, "undefined concept"):
                s.request("da ba ko so pu nu pu", "reuse")
        s = d.Session()
        s.install("di nu bi ke po tu ro pu tu")
        for msg in ("da ba ko so pu nu tu", "da ba ko so pu nu pu no",
                    "da ba ko so tu nu pu", "da ba ko so pu nu"):
            with self.subTest(msg=msg), self.assertRaises(ValueError):
                s.request(msg, "reuse")

    def test_contract_and_candidate_drift(self):
        raw = d.PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "contract.json"
            with patch.object(d, "PATH", path):
                with self.assertRaises(FileNotFoundError):
                    d.run()
                path.write_bytes(raw + b" ")
                with self.assertRaisesRegex(ValueError, "contract changed"):
                    d.run()
        with patch.object(d, "Q", {"ba": "any", "bi": "all"}):
            with self.assertRaisesRegex(ValueError, "definition structure"):
                d.run()


if __name__ == "__main__":
    unittest.main()
