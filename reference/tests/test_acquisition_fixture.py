import unittest
from fractions import Fraction
from itertools import permutations

from sfm_avle_ref import acquisition_fixture as a


class AcquisitionFixtureTest(unittest.TestCase):
    def test_small_exhaustive_posterior(self):
        # Independent enumeration of all 8! permutations and the affine subset.
        perms=list(permutations(range(8)))
        def affine(f):
            # f(x)^f(0) must equal the XOR of the indicated basis images.
            for x in range(8):
                y=f[0]
                for bit in (1,2,4):
                    if x & bit:
                        y ^= f[bit] ^ f[0]
                if f[x]!=y:
                    return False
            return True
        families={"opaque":perms,"affine":[f for f in perms if affine(f)]}
        self.assertEqual(len(families["affine"]),1344)
        for name,fs in families.items():
            for target,demos in ((7,()),(7,(0,)),(3,(0,1,2)),(7,(0,1,2)),
                                 (7,(0,1,2,4)),(7,tuple(range(7)))):
                # Identity demonstrations are sufficient: output relabeling by
                # the inverse true mapping preserves either hypothesis family.
                consistent=[f for f in fs if all(f[x]==x for x in demos)]
                counts=[sum(f[target]==y for f in consistent) for y in range(8)]
                self.assertEqual(a.predictive_accuracy(3,target,demos,name),
                                 Fraction(max(counts),len(consistent)))

    def test_curves_and_order_sensitivity(self):
        r=a.run()
        self.assertEqual(r["ai"],"NOT-MEASURED")
        for order,expected in (("basis-first",6),("ascending",17),("descending",17)):
            arm=r["orders"][order]
            self.assertEqual(len(arm["rows"]),32)
            for family,budget in (("affine",expected),("opaque",31)):
                values=[Fraction(v[family]["numerator"],v[family]["denominator"])
                        for v in arm["rows"]]
                self.assertEqual((values[0],values[-1]),(Fraction(1,32),Fraction(1)))
                self.assertEqual(values,sorted(values))
                self.assertTrue(all(v=={"budget":budget,"status":"REACHED-ON-GRID"}
                                    for v in arm["thresholds"][family].values()))
            self.assertEqual(arm["rows"][expected]["n_affine_forced"],32)
        for target in range(32):
            seq=a.training_order(target,5,"basis-first")
            self.assertEqual(len(seq),31)
            self.assertEqual(set(seq),set(range(32))-{target})
            self.assertEqual(len(a.affine_span(seq[:6])),32)

    def test_threshold_nonmonotonic_and_unreached(self):
        # Measured curves need not be monotone. Crossing is only the first
        # observed grid point, not a guarantee of stable performance.
        self.assertEqual(a.thresholds([(0,Fraction(0)),(3,Fraction(9,10)),
                                       (6,Fraction(4,5))]),
                         {"B90":{"budget":3,"status":"REACHED-ON-GRID"},
                          "B95":{"budget":None,"status":"NOT-REACHED-ON-GRID"},
                          "B99":{"budget":None,"status":"NOT-REACHED-ON-GRID"}})
        for invalid in ([],[(1,Fraction(0)),(1,Fraction(1))],[(0,Fraction(2))]):
            with self.assertRaises(ValueError):
                a.thresholds(invalid)
        for demos in ((0,0),(7,),(8,),(True,)):
            with self.assertRaises(ValueError):
                a.predictive_accuracy(3,7,demos,"affine")


if __name__=="__main__":
    unittest.main()
