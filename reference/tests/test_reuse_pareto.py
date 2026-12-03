import unittest
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import reuse_pareto as p


class ReuseParetoTest(unittest.TestCase):
    def test_registered_comparison(self):
        result=p.run()
        self.assertEqual(result["truth_checks"],262144)
        self.assertEqual(result["requests"],256)
        self.assertEqual(len(result["horizons"]),16)
        self.assertEqual(result["horizons"][-1]["fixed_policies"],p.contract()[0]["expected"]["full"])
        self.assertEqual(result["horizons"][0]["fixed_policy_pareto"],["neither"])
        for k,row in enumerate(result["horizons"][1:],2):
            self.assertEqual(row["fixed_policy_pareto"],list(p.POLICIES))
            for scenario in row["scalar_scenarios"]:
                h=scenario["overhead_bytes"]
                want=0
                for session in scenario["session_choices"]:
                    neg=session["pair"][2]!="none"
                    base=k*(71 if neg else 65)+h*k
                    marginal=(29 if neg else 26)-(18 if neg else 15)*k+h
                    want+=base+2*min(marginal,0)
                    names=(["both"] if marginal<0 else ["neither"] if marginal>0
                           else list(p.POLICIES))
                    self.assertEqual(session["policies"],names)
                self.assertEqual(scenario["minimum_bytes"],want)
        self.assertEqual(result["horizons"][-1]["aggregate_break_even_overhead"],"991/4")

    def test_hybrid_scope_and_work(self):
        s=p.HybridSession()
        s.install("di nu bi ro tu pu")
        s.install("di mu no po pu")
        ast,work=s.request_with_work("da ba bi ke nu tu ba ro vu pu")
        self.assertEqual(ast,("q","forall",("q","exists",("and",
            ("q","exists",("r",0,2)),("q","forall",("r",0,2))))))
        self.assertEqual(work,2)
        ast,work=s.request_with_work("da ba bi ke nu tu mu pu")
        self.assertEqual(ast,("q","forall",("q","exists",("and",
            ("q","exists",("r",0,2)),("not",("p",1))))))
        self.assertEqual(work,4)
        for msg in ("da ba bi ba nu vu","da ba bi ba ba po pu",
                    "da ba po tu","da nu pu","da ba bi ke ba ro vu pu po vu",
                    "da ba nu pu extra"):
            with self.subTest(msg=msg),self.assertRaises(ValueError):
                s.request(msg)
        with self.assertRaises(ValueError):
            p.HybridSession().request("da ba nu pu")
        with self.assertRaises(ValueError):
            p.HybridSession().install("di mu nu pu")

    def test_frontier_preserves_equal_vectors(self):
        rows={"a":{"bytes":2,"messages":1,"expansion_node_visits":0},
              "b":{"bytes":1,"messages":2,"expansion_node_visits":3},
              "c":{"bytes":1,"messages":2,"expansion_node_visits":3},
              "d":{"bytes":3,"messages":1,"expansion_node_visits":0}}
        self.assertEqual(p.frontier(rows),["a","b","c"])
        self.assertEqual(p.scalar_choices(rows,1),(3,["a","b","c"]))
        for h in (-1,True,0.5):
            with self.assertRaises(ValueError):
                p.scalar_choices(rows,h)

    def test_contract_change(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"contract.json"
            path.write_bytes(p.PATH.read_bytes()+b" ")
            with patch.object(p,"PATH",path),self.assertRaisesRegex(ValueError,"contract changed"):
                p.contract()


if __name__=="__main__":
    unittest.main()
