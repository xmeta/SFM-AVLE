import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import single_symbol_correction as s


class SingleSymbolCorrectionTest(unittest.TestCase):
    def test_census(self):
        report = s.run()
        self.assertEqual(report["protocol"], "TAVI-SINGLE-SYMBOL-CORRECTION/0.1.0")
        self.assertEqual(report["contract_blob"], "03218de15d635cd597e1842beee30725d9df98a1")
        self.assertEqual(report["contract_sha256"], sha256(s.PATH.read_bytes()).hexdigest())
        self.assertEqual(report["certification_effect"], "NONE")
        self.assertEqual(report["verified_ast_vectors"], 128)
        self.assertEqual(report["syndrome_census"], {"7":108,"9":132,"10":144,"12":168,"13":192})
        self.assertEqual(report["empirical_error_probability"], "NOT-MEASURED")
        self.assertEqual(report["retransmission"], "NOT-MEASURED")
        keys = ("messages","tokens","ascii_bytes","events","request_slots","correct",
                "wrong","rejected","truth_mismatch_cells","corrected_frames")
        self.assertEqual(report["candidates"], {
            "inline": dict(zip(keys,(128,1984,5824,23808,95232,95232,0,0,0,23808),strict=True)),
            "reuse": dict(zip(keys,(160,1528,4424,18336,73344,73344,0,0,0,18336),strict=True))})

    def test_fixed_witness_and_all_positions(self):
        words = tuple("da ba ke so pu nu pu".split())
        frame = words + ("so","nu")
        self.assertEqual(s.encode(words), frame)
        self.assertEqual(s.decode(frame), (words,False))
        # Exercise every symbol value, including parity locations, on each length.
        for k in (7,9,10,12,13):
            data = tuple(s.ALPHABET[i % 13] for i in range(k))
            encoded = s.encode(data)
            for i, old in enumerate(encoded):
                for new in s.ALPHABET:
                    if new != old:
                        self.assertEqual(s.decode(encoded[:i]+(new,)+encoded[i+1:]), (data,True))

    def test_definition_and_call_correction(self):
        definition = tuple("di nu bi ke po tu ro pu tu".split())
        call = tuple("da ba ko so pu nu pu".split())
        frames = [s.encode(definition)] + [s.encode(call)]*4
        correct, count = s.receive(frames,True)
        self.assertEqual(count,0)
        self.assertTrue(all(a is not None for a in correct))
        for i, j in ((0,2),(0,len(frames[0])-1),(3,1)):
            f = frames[i]
            new = s.ALPHABET[(s.INDEX[f[j]]+1)%13]
            damaged = f[:j]+(new,)+f[j+1:]
            self.assertEqual(s.receive(frames[:i]+[damaged]+frames[i+1:],True),(correct,1))

    def test_outside_model_not_guaranteed(self):
        with self.assertRaises(ValueError):
            s.decode(("da",)*8)
        with self.assertRaises(ValueError):
            s.decode(("xx",)*9)
        # Two substitutions in the long frame produce syndrome (0,1,1),
        # which is not any single-column multiple.
        frame = s.encode(("da",)*13)
        with self.assertRaisesRegex(ValueError,"unrecognized syndrome"):
            s.decode(frame[:-2]+("di","di"))
        # A different double error on a short frame can be miscorrected.
        # e1+e2 equals the first data column (1,1).
        frame = s.encode(("da",)*7)
        restored, changed = s.decode(frame[:-2]+("di","di"))
        self.assertTrue(changed)
        self.assertNotEqual(restored,("da",)*7)

    def test_contract_and_parent_integrity(self):
        raw = s.PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"contract.json"
            with patch.object(s,"PATH",path):
                with self.assertRaises(FileNotFoundError):
                    s.run()
                path.write_bytes(raw+b" ")
                with self.assertRaisesRegex(ValueError,"contract changed"):
                    s.run()
            root = Path(tmp)
            parent = root/"research/tavi/single_symbol_check.py"
            parent.parent.mkdir(parents=True)
            parent.write_text("# changed\n",encoding="utf-8")
            with patch.object(s,"ROOT",root):
                with self.assertRaisesRegex(ValueError,"parent changed"):
                    s.run()


if __name__ == "__main__":
    unittest.main()
