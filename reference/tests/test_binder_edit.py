import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from research.tavi import binder_edit as b


class BinderEditTest(unittest.TestCase):
    def test_census(self):
        report = b.run()
        self.assertEqual(report["protocol"], "TAVI-BINDER-EDIT/0.1.0")
        self.assertEqual(report["evidence_role"], "PUBLIC-DEVELOPMENT-FORMAL-TEXT")
        self.assertEqual(report["certification_effect"], "NONE")
        self.assertEqual(report["contract_blob"], "5e83798c7ea099003ec8c970b9ab6f3c9cd3a482")
        self.assertEqual(report["contract_sha256"], sha256(b.CONTRACT_PATH.read_bytes()).hexdigest())
        self.assertEqual(report["slot_counts"], [1152] * 4)
        result = report["candidates"]
        for mode, before, after, insert, subs, slots in (
            ("named", 154368, 182016, 9216, 0, [0, 0, 0, 0]),
            ("absolute", 112896, 126720, 4608, 6912, [3456, 2304, 1152, 0]),
            ("relative", 112896, 126720, 4608, 6912, [0, 1152, 2304, 3456]),
        ):
            self.assertEqual(result[mode], {
                "episodes": 4608, "before_bytes": before, "after_bytes": after,
                "insert_tokens": insert, "substitutions": subs,
                "by_slot": slots, "aligned_edits": insert + subs})

    def test_contract_missing_or_changed(self):
        raw = b.CONTRACT_PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "binder_edit_contract.json"
            with patch.object(b, "CONTRACT_PATH", file):
                with self.assertRaisesRegex(ValueError, "contract unavailable"):
                    b.run()
                file.write_bytes(raw + b" ")
                with self.assertRaisesRegex(ValueError, "contract changed"):
                    b.run()
                file.write_bytes(raw.replace(b"4608", b"4609"))
                with self.assertRaisesRegex(ValueError, "contract changed"):
                    b.run()
                file.write_bytes(raw)
                self.assertEqual(b.contract()[1], sha256(raw).hexdigest())

    def test_registered_vocabulary_drift(self):
        swapped = dict(b.BINDERS)
        swapped["ba"], swapped["bi"] = swapped["bi"], swapped["ba"]
        with patch.object(b, "BINDERS", swapped):
            with self.assertRaisesRegex(ValueError, "binder vocabulary changed"):
                b.run()
        with patch.object(b, "NAMES", ("tu", "pu", "mu", "nu")):
            with self.assertRaisesRegex(ValueError, "vocabulary or modes changed"):
                b.run()
        with patch.object(b, "MODES", ("named", "absolute")):
            with self.assertRaisesRegex(ValueError, "vocabulary or modes changed"):
                b.run()

    def test_standalone_surface_oracle(self):
        original = b.encode
        def altered(*args, **kwargs):
            return original(*args, **kwargs).replace("da", "xx", 1)
        with patch.object(b, "encode", altered):
            with self.assertRaisesRegex(AssertionError, "registered surface mismatch"):
                b.run()

    def test_fixed_witness(self):
        # Insertion before all old binders: absolute renumbers all references,
        # relative renumbers none. Names keep stable identities, not positions.
        original = (("A", "forall"), ("A", "exists"), ("B", "forall"))
        before = list(enumerate(original))
        after = [(3, ("B", "exists"))] + before
        expected = (("B", "exists"),) + original, (3, 1, 2), False
        for mode, a, z in (
            ("named", "da ba pu bi tu ca mu ro mu pu tu",
             "da ci nu ba pu bi tu ca mu ro mu pu tu"),
            ("absolute", "da ba bi ca ro mu pu tu",
             "da ci ba bi ca ro nu tu mu"),
            ("relative", "da ba bi ca ro pu mu tu",
             "da ci ba bi ca ro pu mu tu"),
        ):
            self.assertEqual(b.encode(mode, before, (2, 0, 1), False), a)
            self.assertEqual(b.encode(mode, after, (2, 0, 1), False), z)
            self.assertEqual(b.decode(mode, z), expected)

    def test_reject(self):
        for mode, text in (
            ("named", "da ba pu bi pu ca mu ro pu tu mu"),
            ("named", "da ba pu bi tu ca mu ci nu ro pu tu nu"),
            ("absolute", "da ba bi ca ro pu tu nu"),
            ("relative", "da ba bi ca ro pu pu mu"),
            ("absolute", "da ba bi ca  ro pu tu mu"),
        ):
            with self.subTest(mode=mode, text=text), self.assertRaises(ValueError):
                b.decode(mode, text)


if __name__ == "__main__":
    unittest.main()
