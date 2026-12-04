import unittest
from research.lojban_tavi import local_information_holdout_candidate as c

class HoldoutCandidateTest(unittest.TestCase):
    def test_counterfactuals(self):
        rows=c.challenge()
        self.assertEqual(len(rows),72)
        for axis in c.AXES:
            rr=[r for r in rows if r["axis"]==axis]
            self.assertEqual(len({r["world"] for r in rr}),3 if axis=="scope" else 2)
            meanings=list({r["meaning"] for r in rr})
            self.assertEqual(len(meanings),2)
            self.assertEqual([i for i,(a,b) in enumerate(zip(*meanings)) if a!=b],
                             [c.AXES.index(axis)])
            for meaning in meanings:
                self.assertEqual({r["truth"] for r in rr if r["meaning"]==meaning},{False,True})
            for r in rr:
                self.assertEqual(c.truth(r["world"],r["meaning"]),c.bit_truth(r["world"],r["meaning"]))
    def test_exhaustive_single_table_oracle(self):
        for mask in range(16):
            for p,d,s,n in c.product(range(2),repeat=4):
                w=[0]*4
                w[2*p+d]=mask
                self.assertEqual(c.truth(w,(p,d,s,n)),c.bit_truth(w,(p,d,s,n)))
    def test_old_lookup_ceiling(self):
        r=c.evaluate()
        self.assertEqual(r["status"],"UNADOPTED")
        self.assertFalse(r["independent_holdout_verified"])
        for v in r["by_axis"].values():
            self.assertEqual(v["old_lookup_correct"]*2,v["decisions"])
            self.assertEqual(v["semantic_oracle_correct"],v["decisions"])
