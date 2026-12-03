import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import lexical_scope as s


class LexicalScopeTest(unittest.TestCase):
    def test_census(self):
        report = s.run()
        self.assertEqual(report["protocol"], "TAVI-LEXICAL-SCOPE/0.1.0")
        self.assertEqual(report["contract_blob"], "c541191bb4ae099512ddfb34cd7f6eb08a876f2c")
        self.assertEqual(report["contract_sha256"], sha256(s.PATH.read_bytes()).hexdigest())
        self.assertEqual(report["evidence_role"], "PUBLIC-DEVELOPMENT-FORMAL-TEXT")
        self.assertEqual(report["certification_effect"], "NONE")
        self.assertEqual(report["candidates"], {
            "named": {"structures": 320, "world_cells": 20480, "tokens": 3776, "ascii_bytes": 11008},
            "absolute": {"structures": 320, "world_cells": 20480, "tokens": 3136, "ascii_bytes": 9088},
            "relative": {"structures": 320, "world_cells": 20480, "tokens": 3136, "ascii_bytes": 9088}})
        self.assertEqual(report["contrast"], {
            "true_cells": 10240, "truth_classes": 96, "shape_pairs": 160,
            "pair_world_cells": 10240, "truth_changed": 1408, "discriminated_pairs": 56,
            "pair_difference_histogram": {"0": 104, "8": 12, "24": 24, "32": 8, "40": 12}})

    def test_scope_witness(self):
        # P and R both empty: forall x NOT exists y (P(x) AND R(x,y))
        # is true, but forall x (P(x) AND NOT exists y R(x,y)) is false.
        prefix = ("forall", "exists", "prefix", (0, 1), "and", "inner")
        local = ("forall", "exists", "local", (0, 1), "and", "inner")
        pa = ("q", "forall", ("not", ("q", "exists", ("and", ("p", 0), ("r", 0, 1)))))
        la = ("q", "forall", ("and", ("p", 0), ("not", ("q", "exists", ("r", 0, 1)))))
        for mode, pm, lm in (
            ("named", "da ba pu no bi tu ke po pu ro pu tu", "da ba pu ke po pu no bi tu ro pu tu"),
            ("absolute", "da ba no bi ke po pu ro pu tu", "da ba ke po pu no bi ro pu tu"),
            ("relative", "da ba no bi ke po tu ro tu pu", "da ba ke po pu no bi ro tu pu"),
        ):
            self.assertEqual(s.tree(prefix), pa)
            self.assertEqual(s.tree(local), la)
            self.assertEqual(s.encode(mode, pa), pm)
            self.assertEqual(s.encode(mode, la), lm)
            self.assertEqual(s.decode(mode, pm), pa)
            self.assertEqual(s.decode(mode, lm), la)
            self.assertTrue(s.evaluate(s.decode(mode, pm), 0))
            self.assertFalse(s.evaluate(s.decode(mode, lm), 0))
        self.assertTrue(s.gold(prefix, 0))
        self.assertFalse(s.gold(local, 0))
        self.assertEqual(s.decode("named", "da ba tu ke po tu no bi pu ro tu pu"), la)

    def test_lexical_scope_rejections(self):
        for mode, msg in (
            ("named", "da ba pu ke bi tu ro pu tu po tu"),
            ("absolute", "da ba ke bi ro pu tu po tu"),
            ("relative", "da ba ke bi ro tu pu po tu"),
            ("named", "da ba pu bi pu ro pu pu"),
            ("absolute", "da ba bi ba ro pu tu"),
            ("relative", "da po pu"),
            ("relative", "da ba ke po pu"),
            ("absolute", "da ba po pu po pu"),
        ):
            with self.subTest(mode=mode, msg=msg), self.assertRaises(ValueError):
                s.decode(mode, msg)
        with self.assertRaises(ValueError):
            s.encode("relative", ("q", "forall", ("p", 1)))

    def test_contract_and_candidate_drift(self):
        raw = s.PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "contract.json"
            with patch.object(s, "PATH", path):
                with self.assertRaises(FileNotFoundError):
                    s.run()
                path.write_bytes(raw + b" ")
                with self.assertRaisesRegex(ValueError, "contract changed"):
                    s.run()
        with patch.object(s, "MODES", ("named", "absolute")):
            with self.assertRaisesRegex(ValueError, "registered modes"):
                s.run()
        with patch.object(s, "REFS", ("tu", "pu")):
            with self.assertRaisesRegex(ValueError, "surface"):
                s.run()


if __name__ == "__main__":
    unittest.main()
