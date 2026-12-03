import unittest
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import scope_selective_replay as s


class ScopeSelectiveReplayTest(unittest.TestCase):
    def test_census(self):
        a=s.run()
        self.assertEqual(a["contract_blob"],"0798d0ed34727eebedede5bd0a87ea01a92234a0")
        self.assertEqual(a["contract_sha256"],sha256(s.PATH.read_bytes()).hexdigest())
        self.assertEqual(a["execution_status"],"NOT-RUN")
        self.assertEqual(a["approved_audio_trials"],0)
        self.assertEqual((a["ambiguous_extra"],a["unambiguous_extra"]),(64,832))
        self.assertEqual(a["neighborhood_sizes"],
                         {"strict":1952,"phoneme":2336,"block":12704,"hybrid":11808,"selective":12640})
        self.assertEqual([a["faults"][g]["selective"] for g in s.STRATA],
                         [[2304,0,0],[10304,0,64],[0,864,61344]])

    def test_receiver(self):
        wanted=("assert","see","xy","xy",False)
        for z in ("kakakaka","aikakaka","tikakaka"):
            self.assertEqual(s.decode(list(z)),wanted)
        with self.assertRaises(ValueError):
            s.hybrid.decode(tuple("tikakaka"))
        with self.assertRaisesRegex(ValueError,"alternative distance-two"):
            s.decode(tuple("kakatika"))
        self.assertEqual(s.BLOCK.decode(tuple("kakatika")),wanted)
        self.assertEqual(s.decode(tuple("kikakika")),("assert","see","xy","xy",True))
        for z in ("kakakak","xakakaka"):
            with self.assertRaises(ValueError):
                s.decode(list(z))

    def test_risk(self):
        p=dict.fromkeys(s.STRATA,F(1,3))
        for w,expected in ((6,["block"]),(7,["block","selective"]),(8,["selective"])):
            a=s.risk(p,w,1)
            self.assertEqual(a["minimizers"],expected)
            self.assertEqual(a["block_minus_selective"],s.hybrid.fmt(F(w-7,2916)))
            self.assertEqual(a["contract_blob"],s.BLOB)
        self.assertEqual(s.risk(p,0,0)["minimizers"],list(s.MODES))
        with self.assertRaises(ValueError):
            s.risk(dict.fromkeys(s.STRATA,0),1,1)

    def test_paired_replay(self):
        a=s.replay({"stim-065":list("tikakaka"),"stim-066":list("kakikita"),
                    "stim-067":[],"stim-068":None})
        self.assertEqual(a["denominator"],32)
        self.assertEqual(a["role"],"SYNTHETIC-NORMALIZED-REPLAY-ONLY")
        self.assertEqual(a["acoustic_provenance"],"NOT-ASSESSED")
        self.assertEqual({k:v["n"] for k,v in a["strata"].items()},
                         {"clean":1,"single":0,"doubleSame":1,"doubleDifferent":0,
                          "other":0,"outside":1,"missing":29})
        t=a["totals"]
        self.assertEqual(t["selective"],{"correct":2,"wrong":0,"rejected":1,"missing":29,
                         "correct_bounds":[s.hybrid.fmt(F(1,16)),s.hybrid.fmt(F(31,32))]})
        self.assertEqual(t["hybrid"]["correct"],1)
        self.assertEqual(t["hybrid"]["rejected"],2)
        self.assertEqual(t["strict"]["correct"],2)
        self.assertEqual(s.replay({})["totals"]["selective"]["missing"],32)
        with self.assertRaises(ValueError):
            s.replay({"stim-064":[]})
        with self.assertRaises(ValueError):
            s.replay({"stim-065":"kakakaka"})
        with self.assertRaises(ValueError):
            s.replay({"stim-065":[True]})

    def test_contract(self):
        raw=s.PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"contract.json"
            with patch.object(s,"PATH",path):
                with self.assertRaises(FileNotFoundError):
                    s.replay({})
                path.write_bytes(raw+b" ")
                with self.assertRaisesRegex(ValueError,"contract changed"):
                    s.replay({})


if __name__=="__main__":
    unittest.main()
