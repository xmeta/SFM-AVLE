import unittest
from fractions import Fraction
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import erasure_recovery as e


class ErasureRecoveryTest(unittest.TestCase):
    def test_registered_census(self):
        result=e.run()
        expected=e.contract()[0]["expected"]
        self.assertEqual(result["events"],1088)
        self.assertEqual(result["request_outcomes"],34816)
        for policy,report in result["policies"].items():
            request,definition=(report["strata"][k] for k in ("request","definition"))
            self.assertEqual(request["no_retry"],expected["request_no_retry"])
            n=expected["definition_events"][policy]
            self.assertEqual(definition["events"],n)
            self.assertEqual(definition["no_retry"],
                             {"correct":0,"wrong":0,"rejected":16*n,"missing":0})
            self.assertEqual(definition["retry"],
                             {"correct":16*n,"wrong":0,"rejected":0,"missing":0})
            self.assertEqual(len(report["events"]),256+n)
        self.assertEqual(result["actual_channel"],"NOT-MEASURED")

    def test_named_definition_erasure_and_request_erasure(self):
        seq=e.frames(("all","and","none"),"both")
        for i in (0,1):
            no=e.replay(seq,i,False)
            self.assertEqual(no["definitions"][i]["outcome"],"missing")
            self.assertEqual(no["definitions"][1-i]["outcome"],"correct")
            self.assertEqual([x["outcome"] for x in no["requests"]],["rejected"]*16)
            yes=e.replay(seq,i,True)
            self.assertEqual([x["outcome"] for x in yes["requests"]],["correct"]*16)
            self.assertEqual(yes["attempted_bytes"]-no["attempted_bytes"],26)
        no=e.replay(seq,5,False)
        self.assertEqual(no["requests"][3],{"request":3,"outcome":"missing"})
        self.assertEqual(no["counts"]["correct"],15)
        with self.assertRaises(ValueError):
            e.replay(seq,len(seq),False)
        with self.assertRaises(ValueError):
            e.replay(seq,0,1)

    def test_independent_attempt_level_enumeration(self):
        # Each frame has one or two potential attempts. Unused second attempts
        # are integrated out by enumeration, not charged.
        for policy,selected in e.parent.POLICIES.items():
            n=len(selected)
            sizes=[26]*n+[35]
            for retry,loss in product((False,True),e.PROBABILITIES):
                width=2 if retry else 1
                total=dict.fromkeys(e.OUTCOMES,Fraction(0))
                messages=payload=Fraction(0)
                for bits in product((False,True),repeat=width*(n+1)):
                    weight=loss**sum(bits)*(1-loss)**(len(bits)-sum(bits))
                    lost=[]
                    for i,size in enumerate(sizes):
                        attempts=1+int(retry and bits[width*i])
                        messages+=weight*attempts
                        payload+=weight*attempts*size
                        lost.append(all(bits[width*i:width*i+width]))
                    outcome="missing" if lost[-1] else "rejected" if any(lost[:-1]) else "correct"
                    total[outcome]+=weight
                row=e.expected_row(policy,retry,loss,sum(sizes),len(sizes))
                self.assertEqual(row["outcomes"],{k:256*v for k,v in total.items()})
                self.assertEqual(row["bytes"],payload)
                self.assertEqual(row["messages"],messages)
                self.assertEqual(row["unsuccessful"],256*(1-total["correct"]))

    def test_frontier_strict_and_endpoints(self):
        rows=[e.expected_row(name,retry,loss,
                            e.parent.expected(16,len(names))["bytes"],
                            e.parent.expected(16,len(names))["messages"])
              for loss in (Fraction(0),) for name,names in e.parent.POLICIES.items()
              for retry in (False,True)]
        self.assertTrue(all(e.pareto(rows)))
        row=e.expected_row("both",True,Fraction(1),9864,288)
        self.assertEqual(row["outcomes"]["missing"],256)
        self.assertEqual(row["bytes"],19728)
        self.assertEqual(row["messages"],576)
        with self.assertRaises(ValueError):
            e.expected_row("both",True,Fraction(2),9864,288)

    def test_contract_change(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"contract.json"
            path.write_bytes(e.PATH.read_bytes()+b" ")
            with patch.object(e,"PATH",path),self.assertRaisesRegex(ValueError,"contract changed"):
                e.contract()


if __name__=="__main__":
    unittest.main()
