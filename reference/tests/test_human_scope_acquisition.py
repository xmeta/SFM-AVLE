import unittest
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sfm_avle_ref import human_scope_acquisition as h


def counts(c, m=0):
    return {"correct": c, "incorrect": 16-c-m, "missing": m}


def frac(n,d=1):
    return {"numerator":n,"denominator":d}


class HumanScopeAcquisitionTest(unittest.TestCase):
    def test_exact_auc_and_threshold(self):
        self.assertEqual(h.auc([Fraction(x,16) for x in (0,8,16,16)]),Fraction(2,3))
        self.assertEqual(h.auc([Fraction(x,16) for x in (0,4,8,12)]),Fraction(3,8))
        self.assertEqual(h.auc([Fraction(1)]*4),Fraction(1))
        self.assertEqual(h.auc([Fraction(0)]*4),Fraction(0))
        values=[h.wave(counts(x)) for x in (0,13,14,15)]
        self.assertEqual(h.threshold(values,Fraction(4,5)),{"status":"REACHED-ON-GRID","minutes":10})
        self.assertEqual(h.threshold(values,Fraction(9,10)),{"status":"REACHED-ON-GRID","minutes":30})
        self.assertEqual(h.threshold([h.wave(counts(12))]*4,Fraction(4,5)),
                         {"status":"NOT-REACHED-ON-GRID","minutes":None})
        self.assertEqual(h.threshold(values[:3]+[h.wave(None)],Fraction(4,5)),
                         {"status":"INCOMPLETE-CURVE","minutes":None})

    def test_allocated_denominator_and_bounds(self):
        a={"P0001":"tavi","P0002":"tavi","P0003":"lojban"}
        o={"P0001":{"waves":dict(zip(("0","10","20","30"),map(counts,(0,8,16,16)),strict=True)),
                    "retention":{"elapsed_hours":168,"counts":counts(12)}},
           "P0003":{"waves":dict(zip(("0","10","20","30"),map(counts,(0,4,8,12)),strict=True)),
                    "retention":{"elapsed_hours":193,"counts":counts(16)}}}
        report=h.summarize(a,o)
        self.assertEqual(report["contract_blob"],"f65424caae071ad480c473e90a01e0b7a1e69482")
        self.assertEqual(report["contract_sha256"],sha256(h.PATH.read_bytes()).hexdigest())
        self.assertEqual(report["execution_status"],"NOT-RUN")
        self.assertEqual(report["approved_participants"],0)
        self.assertEqual(report["h1_score"],"NOT-ASSESSED")
        t,l,j=(report["arms"][x] for x in ("tavi","lojban","ja"))
        self.assertEqual(t["allocated"],2)
        self.assertEqual(t["auc_bounds"],[frac(1,3),frac(5,6)])
        self.assertEqual(l["auc_bounds"],[frac(3,8),frac(3,8)])
        self.assertEqual(report["primary_tavi_minus_lojban_bounds"],[frac(-1,24),frac(11,24)])
        self.assertEqual(t["wave_counts"][2],{"minutes":20,"correct":16,"incorrect":0,"missing":16,
                                             "denominator":32})
        self.assertEqual(t["retention_bounds"],[frac(3,8),frac(7,8)])
        self.assertEqual(l["retention_bounds"],[frac(0),frac(1)])
        self.assertEqual(l["retention_status_counts"]["OUTSIDE-WINDOW"],1)
        self.assertEqual(t["threshold_counts"]["T90"],
                         {"REACHED-ON-GRID":1,"NOT-REACHED-ON-GRID":0,"INCOMPLETE-CURVE":1})
        self.assertEqual(t["threshold_minutes"]["T90"]["20"],1)
        self.assertEqual(j["status"],"NO-ALLOCATIONS")
        self.assertIsNone(j["auc_bounds"])

    def test_partial_and_empty(self):
        report=h.summarize({"P0001":"tavi"},{"P0001":{"waves":{"0":counts(8,8)}}})
        self.assertEqual(report["arms"]["tavi"]["auc_bounds"],[frac(1,12),frac(1)])
        self.assertIsNone(report["primary_tavi_minus_lojban_bounds"])
        self.assertEqual(h.summarize({}, {})["arms"]["ja"]["status"],"NO-ALLOCATIONS")
        for hours in (144,192):
            r=h.summarize({"P0001":"ja"},{"P0001":{"retention":{"elapsed_hours":hours,"counts":counts(8)}}})
            self.assertEqual(r["arms"]["ja"]["retention_bounds"],[frac(1,2),frac(1,2)])

    def test_reject_invalid_input(self):
        for obs in ({"P0002":{}},
                    {"P0001":{"waves":{"15":counts(16)}}},
                    {"P0001":{"waves":{"0":{"correct":True,"incorrect":15,"missing":0}}}},
                    {"P0001":{"waves":{"0":{"correct":10,"incorrect":1,"missing":0}}}},
                    {"P0001":{"retention":{"elapsed_hours":float("nan"),"counts":counts(16)}}},
                    {"P0001":{"name":"not allowed"}}):
            with self.subTest(obs=obs),self.assertRaises(ValueError):
                h.summarize({"P0001":"tavi"},obs)
        with self.assertRaises(ValueError):
            h.summarize({"P0001":"unknown"},{})

    def test_contract_change(self):
        raw=h.PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"contract.json"
            with patch.object(h,"PATH",p):
                with self.assertRaises(FileNotFoundError):
                    h.summarize({}, {})
                p.write_bytes(raw+b" ")
                with self.assertRaisesRegex(ValueError,"contract changed"):
                    h.summarize({}, {})


if __name__=="__main__":
    unittest.main()
