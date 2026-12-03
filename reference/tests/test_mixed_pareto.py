import unittest
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import mixed_pareto as m


class MixedParetoTest(unittest.TestCase):
    def test_complete_distribution_and_frontiers(self):
        report=m.run()
        expected=m.contract()[0]["expected"]
        self.assertEqual([r["frontier_count"] for r in report["horizons"]],
                         expected["frontier_counts"])
        self.assertEqual({k:len(v) for k,v in report["labels"].items()},{"a":8,"b":24})
        for row in report["horizons"]:
            self.assertEqual(sum(c["assignments"] for c in row["classes"]),4**16)
            self.assertEqual(len(row["classes"]),225)
        self.assertFalse(report["horizons"][1]["fixed_on_mixed_front"]["nu"])
        self.assertFalse(report["horizons"][1]["fixed_on_mixed_front"]["mu"])
        self.assertEqual(report["horizons"][-1]["frontier_assignments"],4**16)
        self.assertEqual(report["faults_and_recovery"],"NOT-MEASURED")

    def test_dominance_witness(self):
        expected=m.contract()[0]["expected"]["k2_fixed_single_dominated"]
        a=m.vector(2,expected["a"],expected["b"])
        witness=expected["witness"]
        b=m.vector(2,witness["a"],witness["b"])
        self.assertEqual(a[:3],tuple(expected[k] for k in m.KEYS[:3]))
        self.assertEqual(b[:3],tuple(witness[k] for k in m.KEYS[:3]))
        self.assertTrue(all(x<y for x,y in zip(b[:3],a[:3],strict=True)))
        self.assertTrue(m.dominates(b,a))
        self.assertFalse(m.dominates(a,a))

    def test_exact_boundaries(self):
        rows=m.classes(16)
        expected=m.contract()[0]["expected"]["k16_boundary"]
        for h,classes,n in (
            (213,[[8,24]],1),
            (214,[[a,24] for a in range(9)],2**8),
            (235,[[0,24]],1),
            (259,[[0,b] for b in range(25)],2**24),
            (260,[[0,0]],1),
        ):
            v=m.minima(rows,h)
            self.assertEqual(v["classes"],classes)
            self.assertEqual(v["assignments"],n)
        interior=expected["interior"]
        self.assertEqual(m.vector(16,interior["a"],interior["b"])[:3],
                         tuple(interior[k] for k in m.KEYS[:3]))
        self.assertEqual(m.minima(rows,235)["minimum_bytes"],11576+280*235)
        for h in (True,-1,0.5):
            with self.assertRaises(ValueError):
                m.minima(rows,h)

    def test_small_independent_assignment_census(self):
        # Two labeled sessions: brute-force sixteen choices, including equal-cost names.
        first=m.session_vectors(("all","and","none"),2)
        second=m.session_vectors(("all","and","whole"),2)
        direct=m.Counter(m.add(a,b) for a,b in product(first,second))
        self.assertEqual(sum(direct.values()),16)
        self.assertEqual(len(direct),9)
        self.assertEqual(sorted(direct.values()),[1,1,1,1,2,2,2,2,4])
        for args in ((0,0,0),(17,0,0),(1,9,0),(1,0,25),(True,0,0)):
            with self.assertRaises(ValueError):
                m.vector(*args)

    def test_contract_change(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"contract.json"
            path.write_bytes(m.PATH.read_bytes()+b" ")
            with patch.object(m,"PATH",path),self.assertRaisesRegex(ValueError,"contract changed"):
                m.contract()


if __name__=="__main__":
    unittest.main()
