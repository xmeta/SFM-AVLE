import unittest
from research.tavi import arity, arity_audit as audit


class ArityTest(unittest.TestCase):
    def test_exhaustive(self):
        result=audit.run()
        for n,structures,cells,alpha,costs in (
            (2,32,512,384,((336,976),(208,592))),
            (3,576,147456,13824,((8352,24480),(4896,14112))),
        ):
            row=result["arities"][str(n)]
            self.assertEqual(row["structures"],structures)
            for mode,(tokens,byte_count) in zip(("explicit","fused"),costs):
                r=row["candidates"][mode]
                self.assertEqual((r["structures"],r["world_cells"]),(structures,cells))
                self.assertEqual((r["tokens"],r["ascii_bytes"]),(tokens,byte_count))
                self.assertEqual(r["with_one_byte_framing"],byte_count+structures)
            self.assertEqual(row["candidates"]["explicit"]["alpha_matches"],alpha)

    def test_scope_and_arity_witnesses(self):
        # For all A there exists B with R(A,B), but no one B works for all A.
        domains={"A":("A0","A1"),"B":("B0","B1")}
        rel={("A0","B0"):True,("A0","B1"):False,
             ("A1","B0"):False,("A1","B1"):True}
        self.assertTrue(arity.interpret("fused","da ba ci ro pu tu",domains,rel))
        self.assertFalse(arity.interpret("fused","da ci ba ro pu tu",domains,rel))
        self.assertTrue(arity.interpret("fused","da no ci ba ro pu tu",domains,rel))
        self.assertEqual(arity.decode("explicit","da se nu du ve mu de se pu di ro pu nu mu"),
                         ((("C","exists"),("A","forall"),("B","exists")),("B","C","A"),False))
        # New arity uses same grammar; non-census unequal domain sizes.
        d={**domains,"C":("C0",)}
        rel3={(a,b,"C0"):v for (a,b),v in rel.items()}
        self.assertTrue(arity.interpret("fused","da ba ci ga ro pu tu mu",d,rel3))
        self.assertFalse(arity.interpret("fused","da ci ba ga ro pu tu mu",d,rel3))

    def test_rejections(self):
        cases=[
            ("explicit","da ve pu de se pu di ro pu tu"),
            ("explicit","da ve pu de se tu de ro pu tu"),
            ("explicit","da ve pu de se tu di ro pu mu"),
            ("explicit","da ve pu de se tu di ro pu pu"),
            ("explicit","da ze pu de se tu di ro pu tu"),
            ("explicit","da ve pu de ro pu"),
            ("explicit","da ve pu de se tu di ve mu du se nu de ro pu tu mu nu"),
            ("fused","da ba bi ro pu tu"),
            ("fused","da ba ci ro pu mu"),
            ("fused","da ba ci ro pu pu"),
            ("fused","da ba ci ro pu"),
            ("fused","da ba ci ro pu tu mu"),
            ("fused","da ba ci gi ga ro pu tu mu"),
            ("fused","da  ba ci ro pu tu"),
            ("fused","da ba zz ro pu tu"),
        ]
        for mode,msg in cases:
            with self.subTest(msg=msg),self.assertRaises(ValueError):
                arity.decode(mode,msg)
        d={"A":("A0",),"B":("B0",)}
        for rel in ({},{("A0","B0"):1},{("A0","B0"):True,("B0","A0"):False}):
            with self.assertRaises(ValueError):
                arity.interpret("fused","da ba ci ro pu tu",d,rel)


if __name__=="__main__":
    unittest.main()
