import unittest
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import coupled_concepts as c


class CoupledConceptsTest(unittest.TestCase):
    def test_registered_population(self):
        result=c.run()
        self.assertEqual(result["results"],c.contract()[0]["expected"])
        self.assertGreater(result["diagnostics"]["nonseparable_matrices"],0)
        self.assertGreater(result["diagnostics"]["linked_truth_changed"],0)
        self.assertEqual(result["certification_effect"],"NONE")

    def test_rectangle_classifier_exhaustive(self):
        # Independent enumeration of all Boolean functions of each variable.
        unary=list(product((False,True),repeat=2))
        separable={tuple(tuple((a[x] and b[z]) if op==0 else (a[x] or b[z])
                               for z in (0,1)) for x in (0,1))
                   for a,b,op in product(unary,unary,(0,1))}
        for bits in product((False,True),repeat=4):
            m=(bits[:2],bits[2:])
            self.assertEqual(c.nonseparable(m),m not in separable)

    def test_coupled_witness(self):
        left=("any","or","xy","none")
        right=("any","or","yx","none")
        mask=3+(1<<4)+(1<<7)
        for op,swap in product(("and","or"),(False,True)):
            a,b=(1,0) if swap else (0,1)
            linked,unlinked=c.gold_matrix(left,right,op,a,b,mask)
            self.assertEqual(linked,((True,False),(False,True)))
            self.assertEqual(unlinked,((True,True),(True,True)))
            self.assertTrue(c.nonseparable(linked))
            self.assertFalse(c.nonseparable(unlinked))
            self.assertFalse(c.close_matrix(linked,"all","all"))
            self.assertTrue(c.close_matrix(unlinked,"all","all"))

    def test_three_levels_and_scope_exit(self):
        self.assertEqual(c.inline("da ba bi ba ro vu pu"),
                         ("q","forall",("q","exists",("q","forall",("r",0,2)))))
        self.assertEqual(c.inline("da ba bi ke ba ro vu pu ro tu pu"),
                         ("q","forall",("q","exists",("and",
                            ("q","forall",("r",0,2)),("r",0,1)))))
        for msg in ("da ba ro vu pu","da ba bi ro vu pu",
                    "da ba bi ba ba po pu","da ba nu pu","di nu po pu",
                    "da ba bi ke ba po pu po vu","da  ba po pu",
                    "da ba po pu trailing"):
            with self.subTest(msg=msg),self.assertRaises(ValueError):
                c.inline(msg)

    def test_contract_change(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"contract.json"
            path.write_bytes(c.PATH.read_bytes()+b" ")
            with patch.object(c,"PATH",path),self.assertRaisesRegex(ValueError,"contract changed"):
                c.contract()


if __name__=="__main__":
    unittest.main()
