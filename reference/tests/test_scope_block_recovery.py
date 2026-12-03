import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import scope_block_recovery as b


class ScopeBlockRecoveryTest(unittest.TestCase):
    def test_census(self):
        report=b.run()
        self.assertEqual(report["contract_blob"],"5b6b88210ae3c84237de78ad8282cedb883b6cbc")
        self.assertEqual(report["contract_sha256"],sha256(b.PATH.read_bytes()).hexdigest())
        self.assertEqual(report["execution_status"],"NOT-RUN")
        self.assertEqual(report["approved_audio_trials"],0)
        self.assertEqual(report["certification_effect"],"NONE")
        self.assertEqual(report["minimum_block_distance"],3)
        self.assertEqual(report["neighborhood_sizes"],{"strict":1952,"phoneme":2336,"block":12704})
        self.assertEqual(report["outcome_order"],["correct","wrong","rejected"])
        self.assertEqual(report["faults"],{
            "single":{"events":2304,"strict":[1024,0,1280],"phoneme":[2304,0,0],"block":[2304,0,0]},
            "doubleSame":{"events":10368,"strict":[896,0,9472],"phoneme":[0,0,10368],"block":[10368,0,0]},
            "doubleDifferent":{"events":62208,"strict":[0,928,61280],"phoneme":[0,864,61344],"block":[0,928,61280]},
            "block":{"events":12672,"strict":[1920,0,10752],"phoneme":[2304,0,10368],"block":[12672,0,0]},
        })

    def test_non_cv_pair_and_boundaries(self):
        wanted=("assert","see","xy","xy",False)
        for text in ("kakakaka","aikakaka","takakaka","tikakaka","fakakaka"):
            self.assertEqual(b.decode(tuple(text)),wanted)
        with self.assertRaises(ValueError):
            b.parent.strict_decode("scope-4",tuple("aikakaka"))
        with self.assertRaises(ValueError):
            b.parent.phoneme_decode("scope-4",tuple("aikakaka"))
        with self.assertRaises(ValueError):
            b.decode(tuple("kakakak"))
        with self.assertRaises(ValueError):
            b.decode(tuple("xakakaka"))
        # Errors in two distinct blocks may be miscorrected.
        self.assertEqual(b.decode(tuple("kikakika")),("assert","see","xy","xy",True))
        # Different-block errors violating both CV positions cannot be corrected.
        with self.assertRaises(ValueError):
            b.decode(tuple("aakaaaka"))

    def test_immutable_codebook_and_contract(self):
        book=b._book()
        with self.assertRaises(TypeError):
            book[tuple("aakakaka")]=("assert","see","xy","xy",False)
        raw=b.PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"contract.json"
            with patch.object(b,"PATH",path):
                with self.assertRaises(FileNotFoundError):
                    b.run()
                path.write_bytes(raw+b" ")
                with self.assertRaisesRegex(ValueError,"contract changed"):
                    b.run()


if __name__=="__main__":
    unittest.main()
