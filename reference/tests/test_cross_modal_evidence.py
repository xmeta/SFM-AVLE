import copy
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sfm_avle_ref import cross_modal_evidence as x


def frac(n,d=1):
    return {"numerator":n,"denominator":d}


class CrossModalEvidenceTest(unittest.TestCase):
    def test_high_formal_low_ecosystem(self):
        result=x.compare(*x.fixture())
        self.assertEqual(result["contract_blob"],"06e149b7e93bfb2d0e255b61ec041449356ad764")
        self.assertEqual(result["contract_sha256"],sha256(x.PATH.read_bytes()).hexdigest())
        self.assertEqual(result["execution_status"],"NOT-RUN")
        self.assertEqual(result["approved_audio_trials"],0)
        self.assertEqual(result["certification_effect"],"NONE")
        self.assertEqual(result["clqi"],"NOT-ASSESSED")
        for key,q in (("before",.25),("after",.5)):
            v=result[key]
            self.assertEqual(v["intrinsic_formal_synthetic"]["x1_illustrative"],1)
            self.assertEqual(v["intrinsic_formal_synthetic"]["x2_illustrative"],1)
            self.assertEqual(v["ecosystem_synthetic"]["x3_illustrative"],q)
            self.assertEqual(v["ecosystem_synthetic"]["directions"]["A->T"]["literal_diagnostic"]["point"],
                             frac(1,4))
        self.assertEqual(result["drift"]["x3_delta"],.25)
        self.assertEqual(result["drift"]["two_snapshot_population_variance"],1/64)
        for v in result["drift"]["directions"].values():
            self.assertEqual(v["point_delta"],frac(1,4))
            self.assertEqual((v["improved"],v["worsened"],v["unchanged"]),(4,0,12))

    def test_low_formal_high_ecosystem(self):
        result=x.compare(*x.fixture(False))
        self.assertEqual(result["after"]["intrinsic_formal_synthetic"]["x1_illustrative"],.5)
        self.assertEqual(result["after"]["intrinsic_formal_synthetic"]["x2_illustrative"],.5)
        self.assertEqual(result["after"]["ecosystem_synthetic"]["x3_illustrative"],1)
        self.assertEqual(result["formal_empirical_aggregation"],"NOT-PERFORMED")

    def test_missingness_and_direction(self):
        a,b=x.fixture()
        a["directions"]["T->A"]["scope-00"]["semantic"]=None
        b["directions"]["T->A"]["scope-04"]["semantic"]=None
        b["directions"]["T->A"]["scope-09"]["semantic"]=True
        b["directions"]["T->A"]["scope-01"]["semantic"]=False
        result=x.compare(a,b)
        q=result["drift"]["directions"]["T->A"]
        # 3 improvements + one additional improvement, one worsening;
        # missing a at item 0 can add 0 or 1, missing b at item 4 can add 0 or 1.
        self.assertEqual((q["improved"],q["worsened"],q["unchanged"],q["not_jointly_observed"]),
                         (4,1,9,2))
        self.assertEqual(q["delta_bounds"],[frac(3,16),frac(5,16)])
        self.assertIsNone(q["point_delta"])
        self.assertEqual(result["drift"]["directions"]["A->T"]["point_delta"],frac(1,4))
        self.assertIsNone(result["before"]["ecosystem_synthetic"]["x3_illustrative"])
        self.assertIsNone(result["drift"]["two_snapshot_population_variance"])

    def test_invalid_comparison(self):
        a,b=x.fixture()
        for key,value in (("channel","S-TT"),("gold_id","SYNTHETIC-other"),
                          ("evaluation_date","2000-01-01"),("language_version","SYNTHETIC-v2")):
            v=copy.deepcopy(b)
            v[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                x.compare(a,v)
        v=copy.deepcopy(b)
        v["speaker"]["provider"]="SYNTHETIC-other"
        with self.assertRaisesRegex(ValueError,"system family/provider mismatch"):
            x.compare(a,v)
        v=copy.deepcopy(b)
        v["formal_counts"]["neutral_agreement"]=15
        with self.assertRaisesRegex(ValueError,"formal evidence mismatch"):
            x.compare(a,v)
        v=copy.deepcopy(b)
        del v["directions"]["A->T"]["scope-00"]
        with self.assertRaisesRegex(ValueError,"item denominator"):
            x.compare(a,v)
        v=copy.deepcopy(b)
        v["directions"]["A->T"]["scope-00"]["semantic"]=None
        with self.assertRaisesRegex(ValueError,"missing semantic"):
            x.compare(a,v)
        v=copy.deepcopy(b)
        v["directions"]["T->A"]["scope-00"]["semantic"]=1
        with self.assertRaisesRegex(ValueError,"outcome"):
            x.compare(a,v)

    def test_contract_change(self):
        raw=x.PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"contract.json"
            with patch.object(x,"PATH",path):
                with self.assertRaises(FileNotFoundError):
                    x.compare(*x.fixture())
                path.write_bytes(raw+b" ")
                with self.assertRaisesRegex(ValueError,"contract changed"):
                    x.compare(*x.fixture())


if __name__=="__main__":
    unittest.main()
