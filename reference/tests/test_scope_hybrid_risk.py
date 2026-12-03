import unittest
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import scope_hybrid_risk as h


class ScopeHybridRiskTest(unittest.TestCase):
    def test_census(self):
        a=h.run()
        self.assertEqual(a["contract_blob"],"efc2101a25a26b76b3a20288a298c468758d1f61")
        self.assertEqual(a["contract_sha256"],sha256(h.PATH.read_bytes()).hexdigest())
        self.assertEqual(a["execution_status"],"NOT-RUN")
        self.assertEqual(a["approved_audio_trials"],0)
        self.assertEqual(a["neighborhood_sizes"],
                         {"strict":1952,"phoneme":2336,"block":12704,"hybrid":11808})
        self.assertEqual(a["faults"],{
            "single":{"events":2304,"strict":[1024,0,1280],"phoneme":[2304,0,0],
                      "block":[2304,0,0],"hybrid":[2304,0,0]},
            "doubleSame":{"events":10368,"strict":[896,0,9472],"phoneme":[0,0,10368],
                          "block":[10368,0,0],"hybrid":[9472,0,896]},
            "doubleDifferent":{"events":62208,"strict":[0,928,61280],"phoneme":[0,864,61344],
                               "block":[0,928,61280],"hybrid":[0,864,61344]}})

    def test_receiver(self):
        wanted=("assert","see","xy","xy",False)
        for text in ("kakakaka","kikakaka","aikakaka"):
            self.assertEqual(h.decode(list(text)),wanted)
        with self.assertRaises(ValueError):
            h.decode(tuple("tikakaka"))
        self.assertEqual(h.block.decode(tuple("tikakaka")),wanted)
        self.assertEqual(h.decode(tuple("kikakika")),("assert","see","xy","xy",True))
        for text in ("kakakak","xakakaka"):
            with self.assertRaises(ValueError):
                h.decode(tuple(text))

    def test_loss_boundary(self):
        weights=dict.fromkeys(h.STRATA,F(1,3))
        self.assertEqual(h.risk(weights,84,1)["minimizers"],["block"])
        self.assertEqual(h.risk(weights,85,1)["minimizers"],["block","hybrid"])
        self.assertEqual(h.risk(weights,86,1)["minimizers"],["hybrid"])
        self.assertEqual(h.risk(weights,85,1)["block_minus_hybrid"],h.fmt(F(0)))
        self.assertEqual(h.risk(weights,86,1)["block_minus_hybrid"],h.fmt(F(1,2916)))
        self.assertEqual(h.risk(weights,0,0)["minimizers"],list(h.MODES))
        for g in h.STRATA:
            p={k:int(k==g) for k in h.STRATA}
            for w,r in ((0,1),(1,0),(1,1),(100,1)):
                result=h.risk(p,w,r)
                for v in result["results"].values():
                    def q(k):
                        return F(v[k]["numerator"],v[k]["denominator"])
                    self.assertEqual(sum(q(k) for k in ("correct","wrong","rejected")),1)
                    self.assertEqual(q("loss"),w*q("wrong")+r*q("rejected"))

    def test_invalid_and_contract(self):
        for p in ({"single":1},{"single":1,"doubleSame":1,"doubleDifferent":0},
                  {"single":True,"doubleSame":0,"doubleDifferent":0},
                  {"single":F(2),"doubleSame":F(-1),"doubleDifferent":0}):
            with self.assertRaises(ValueError):
                h.risk(p,1,1)
        with self.assertRaises(ValueError):
            h.risk(dict.fromkeys(h.STRATA,F(1,3)),-1,1)
        raw=h.PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"contract.json"
            with patch.object(h,"PATH",path):
                with self.assertRaises(FileNotFoundError):
                    h.run()
                path.write_bytes(raw+b" ")
                with self.assertRaisesRegex(ValueError,"contract changed"):
                    h.run()


if __name__=="__main__":
    unittest.main()
