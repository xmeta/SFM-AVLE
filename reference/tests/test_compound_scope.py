import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import compound_scope as c


class CompoundScopeTest(unittest.TestCase):
    def test_census(self):
        result = c.run()
        self.assertEqual(result["protocol"], "TAVI-COMPOUND-SCOPE/0.1.0")
        self.assertEqual(result["contract_sha256"], sha256(c.PATH.read_bytes()).hexdigest())
        self.assertEqual(result["contract_blob"], "1fff773a13d93e5a079e97966805e6a5e682fda8")
        self.assertEqual(result["evidence_role"], "PUBLIC-DEVELOPMENT-FORMAL-TEXT")
        self.assertEqual(result["certification_effect"], "NONE")
        self.assertEqual(result["candidates"], {
            "named": {"structures": 512, "world_cells": 131072, "tokens": 6528, "ascii_bytes": 19072},
            "position": {"structures": 512, "world_cells": 131072, "tokens": 5504, "ascii_bytes": 16000},
        })

    def test_scope_and_repeated_arguments(self):
        qs = ("forall", "forall")
        for neg, truth in (("none", False), ("whole", True), ("left", True), ("right", False)):
            m = (qs, (0, 0), (1, 1), "and", neg)
            self.assertEqual(c.gold(m, 240), truth)
            for mode in c.MODES:
                self.assertEqual(c.evaluate(c.decode(mode, c.encode(mode, m)), 240), truth)
        for left, truth in (((0, 0), True), ((0, 1), False), ((1, 1), True)):
            m = (qs, left, (1, 0), "and", "none")
            self.assertEqual(c.gold(m, 249), truth)
            for mode in c.MODES:
                self.assertEqual(c.evaluate(c.decode(mode, c.encode(mode, m)), 249), truth)
        # Matrix negation is inside the quantifiers: forall x not R(x,x)
        # is false if precisely one diagonal cell is true.
        m = (qs, (0, 0), (0, 1), "and", "whole")
        self.assertFalse(c.gold(m, 241))
        self.assertFalse(c.evaluate(m, 241))
        self.assertEqual(c.encode("position", m), "da ba ba no ke ro pu pu so pu tu")
        self.assertEqual(c.encode("named", m), "da ba pu ba tu no ke ro pu pu so pu tu")

    def test_reject_and_contract(self):
        for mode, msg in (
            ("position", "da ba ba no ke no ro pu pu so pu tu"),
            ("position", "da ba ba ke ro pu nu so pu tu"),
            ("position", "da ba ba ke ro pu pu so pu"),
            ("position", "da ba ba ke ro pu pu ro pu tu"),
            ("named", "da ba pu ba pu ke ro pu pu so pu pu"),
            ("position", "da ba ba ke ro pu pu so pu tu no"),
        ):
            with self.subTest(msg=msg), self.assertRaises(ValueError):
                c.decode(mode, msg)
        raw = c.PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "contract.json"
            with patch.object(c, "PATH", file):
                with self.assertRaises(FileNotFoundError):
                    c.run()
                file.write_bytes(raw + b" ")
                with self.assertRaisesRegex(ValueError, "contract changed"):
                    c.run()
        with patch.object(c, "REFS", ("tu", "pu")):
            with self.assertRaisesRegex(ValueError, "surface"):
                c.run()


if __name__ == "__main__":
    unittest.main()
