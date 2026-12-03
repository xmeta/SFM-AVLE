import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import single_symbol_check as s


class SingleSymbolCheckTest(unittest.TestCase):
    def test_census(self):
        report = s.run()
        self.assertEqual(report["protocol"], "TAVI-SINGLE-SYMBOL-CHECK/0.1.0")
        self.assertEqual(report["contract_blob"], "1d7c46bf5db90f2e254f6bf4c9e1e8546f643b49")
        self.assertEqual(report["contract_sha256"], sha256(s.PATH.read_bytes()).hexdigest())
        self.assertEqual(report["evidence_role"], "PUBLIC-DEVELOPMENT-FORMAL-TEXT")
        self.assertEqual(report["certification_effect"], "NONE")
        self.assertEqual(report["verified_ast_vectors"], 128)
        self.assertEqual(report["repair"], "NOT-MEASURED")
        self.assertEqual(report["empirical_error_probability"], "NOT-MEASURED")
        keys = ("messages", "tokens", "ascii_bytes", "events", "request_slots",
                "correct", "wrong", "rejected", "truth_mismatch_cells")
        expected = {
            "inline_raw": (128, 1632, 4768, 19584, 78336, 58752, 512, 19072, 40704),
            "reuse_raw": (160, 1208, 3464, 14496, 57984, 32256, 512, 25216, 40704),
            "inline_checked": (128, 1760, 5152, 21120, 84480, 63360, 0, 21120, 0),
            "reuse_checked": (160, 1368, 3944, 16416, 65664, 36864, 0, 28800, 0),
        }
        self.assertEqual(report["candidates"],
                         {mode: dict(zip(keys, vals, strict=True)) for mode, vals in expected.items()})

    def test_literal_check_and_corruption(self):
        # da=0, ba=4, ke=6, so=9, pu=11, nu=2, pu=11; sum=43.
        words = ("da", "ba", "ke", "so", "pu", "nu", "pu")
        self.assertEqual(s.seal(words), words + ("so",))
        self.assertEqual(s.unseal(words + ("so",)), words)
        for j, old in enumerate(words + ("so",)):
            frame = words + ("so",)
            for new in s.ALPHABET:
                if old != new:
                    with self.assertRaisesRegex(ValueError, "checksum"):
                        s.unseal(frame[:j] + (new,) + frame[j+1:])
        with self.assertRaises(ValueError):
            s.unseal(("da",))
        with self.assertRaises(ValueError):
            s.unseal(("da", "xx"))

    def test_wrong_definition_blocks_checked_calls(self):
        definition = tuple("di nu bi ke po tu ro pu tu".split())
        wrong = tuple("di nu ba ke po tu ro pu tu".split())
        call = tuple("da ba ko so pu nu pu".split())
        raw = s.receive([definition] + [call]*4, True, False)
        bad = s.receive([wrong] + [call]*4, True, False)
        self.assertNotEqual(raw, bad)
        self.assertTrue(all(a is not None for a in bad))
        sealed = s.seal(definition)
        bad_frame = wrong + sealed[-1:]
        self.assertEqual(s.receive([bad_frame] + [s.seal(call)]*4, True, True),
                         (None,)*4)
        self.assertEqual(s.receive([sealed] + [s.seal(call)]*4, True, True), raw)

    def test_contract_integrity(self):
        raw = s.PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "contract.json"
            with patch.object(s, "PATH", path):
                with self.assertRaises(FileNotFoundError):
                    s.run()
                path.write_bytes(raw + b" ")
                with self.assertRaisesRegex(ValueError, "contract changed"):
                    s.run()
            root = Path(tmp)
            parent = root / "research/tavi/defined_concept.py"
            parent.parent.mkdir(parents=True)
            parent.write_text("# changed\n", encoding="utf-8")
            with patch.object(s, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "parent changed"):
                    s.run()


if __name__ == "__main__":
    unittest.main()
