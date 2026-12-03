import unittest
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import selective_retry as s


BASE={"definition":{"bytes":904,"messages":32},
      "request":{"bytes":8960,"messages":256}}


class SelectiveRetryTest(unittest.TestCase):
    def test_registered_census(self):
        result=s.run()
        self.assertEqual(result["events"],1088)
        self.assertEqual(result["request_outcomes"],69632)
        self.assertEqual(sum(len(x["rows"]) for x in result["hypothetical_scenarios"]),112)
        for name,record in result["policies"].items():
            n=len(s.e.parent.POLICIES[name])
            for kind,row in record["strata"].items():
                count=256 if kind=="request" else 16*n
                self.assertEqual(row["events"],count)
                for mode,selected in s.MODES.items():
                    bucket=row["modes"][mode]
                    correct=16*count if kind in selected else 15*count if kind=="request" else 0
                    self.assertEqual(bucket["counts"]["correct"],correct)
                    self.assertEqual(bucket["counts"]["wrong"],0)
                    self.assertEqual(bucket["extra_messages"],count if kind in selected else 0)
                    self.assertEqual(bucket["extra_bytes"],row["base"]["bytes"] if kind in selected else 0)
        self.assertEqual(result["actual_channel"],"NOT-MEASURED")

    def test_selective_retry_dominance_witness(self):
        p=Fraction(1,10)
        d=s.model("both","definition",p,BASE)
        r=s.model("both","request",p,BASE)
        self.assertEqual((d["bytes"],d["messages"],d["correct_probability"]),
                         (Fraction("9954.4"),Fraction("291.2"),Fraction("0.88209")))
        self.assertEqual((r["bytes"],r["messages"],r["correct_probability"]),
                         (Fraction("10760"),Fraction("313.6"),Fraction("0.8019")))
        self.assertEqual(s.frontier([d,r],("bytes","messages","unsuccessful")),[True,False])
        self.assertLess(d["zero_correct_probability"],r["zero_correct_probability"])
        self.assertEqual(s.frontier([d,r],("bytes","messages","unsuccessful",
                                          "zero_correct_probability")),[True,False])

    def test_session_distribution_and_dependence(self):
        # Every request succeeds iff one shared definition arrives.
        dist=s.distribution(1,Fraction(1,2),Fraction(1))
        self.assertEqual(dist,(Fraction(1,2),)+(Fraction(0),)*15+(Fraction(1,2),))
        self.assertEqual(s.independent_distribution(1,Fraction(1,2),Fraction(1)),dist)
        self.assertEqual(sum((i-8)**2*v for i,v in enumerate(dist)),64)
        for n in range(3):
            self.assertEqual(s.distribution(n,Fraction(1),Fraction(0)),(Fraction(1),)+(Fraction(0),)*16)
            self.assertEqual(s.distribution(n,Fraction(1),Fraction(1)),(Fraction(0),)*16+(Fraction(1),))
        self.assertEqual(s.distribution(0,Fraction(0),Fraction(1)),(Fraction(0),)*16+(Fraction(1),))

    def test_parent_endpoints_and_equal_labels(self):
        for p in s.e.PROBABILITIES:
            for mode,retry in (("none",False),("both",True)):
                new=s.model("both",mode,p,BASE)
                old=s.e.expected_row("both",retry,p,9864,288)
                for k in ("bytes","messages","unsuccessful","outcomes"):
                    self.assertEqual(new[k],old[k])
        base={"definition":{"bytes":0,"messages":0},"request":{"bytes":17792,"messages":256}}
        rows=[s.model("neither",mode,Fraction(1,10),base) for mode in s.MODES]
        for a,b in ((0,1),(2,3)):
            for key in ("bytes","messages","unsuccessful","zero_correct_probability","session"):
                self.assertEqual(rows[a][key],rows[b][key])
        self.assertTrue(all(s.frontier(rows,("bytes","messages","unsuccessful","zero_correct_probability"))))
        with self.assertRaises(ValueError):
            s.model("both","definition",Fraction(-1),BASE)

    def test_contract_change(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"contract.json"
            path.write_bytes(s.PATH.read_bytes()+b" ")
            with patch.object(s,"PATH",path),self.assertRaisesRegex(ValueError,"contract changed"):
                s.contract()


if __name__=="__main__":
    unittest.main()
