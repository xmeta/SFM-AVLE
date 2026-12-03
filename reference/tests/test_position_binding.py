import unittest
from itertools import product
from research.tavi import position_binding as p, position_binding_audit as audit


class PositionBindingTest(unittest.TestCase):
    def test_exhaustive(self):
        result=audit.run()
        self.assertEqual((result["structures"],result["worlds_per_structure"]),(288,256))
        for mode,tokens,bytes_,alpha in (("named",4176,12240,6912),
                                         ("position",2448,7056,None)):
            r=result["candidates"][mode]
            self.assertEqual((r["structures"],r["world_cells"]),(288,73728))
            self.assertEqual((r["tokens"],r["ascii_bytes"],r["alpha_matches"]),
                             (tokens,bytes_,alpha))
            self.assertEqual(r["with_one_byte_framing"],bytes_+288)
        self.assertEqual(result["candidates"]["position"]["alpha_status"],"NOT-APPLICABLE")
        self.assertEqual(result["same_signature_swap"],
                         {"structural_pairs":144,"pair_world_cells":36864,
                          "truth_changed":3744,"pairs_with_truth_change":84})

    def test_same_domain_references_on_unequal_domains(self):
        # A has three members, B has two. The same AAB relation table
        # distinguishes the two A-variable references in both registers.
        domains={"A":("A0","A1","A2"),"B":("B0","B1")}
        rel={(x,y,z):x=="A0" for x,y,z in product(domains["A"],domains["A"],domains["B"])}
        binders=(("A","forall"),("A","exists"),("B","forall"))
        for mode in ("named","position"):
            a=(binders,(0,1,2),False)
            b=(binders,(1,0,2),False)
            self.assertFalse(p.interpret(mode,p.encode(mode,a),domains,rel))
            self.assertTrue(p.interpret(mode,p.encode(mode,b),domains,rel))
            self.assertNotEqual(p.decode(mode,p.encode(mode,a)),p.decode(mode,p.encode(mode,b)))
            # Distinct binders may co-refer: equality in the world is not
            # an implicit inequality constraint imposed by the language.
            equal={(x,y,z):x==y for x,y,z in rel}
            self.assertTrue(p.interpret(mode,p.encode(mode,a),domains,equal))
            all_a=(tuple((d,"forall") for d,q in binders),(0,1,2),False)
            self.assertFalse(p.interpret(mode,p.encode(mode,all_a),domains,equal))
        self.assertEqual(p.decode("named","da ve nu de se mu de ve tu di ro mu nu tu"),
                         (binders,(1,0,2),False))

    def test_rejections(self):
        for mode,msg in (
            ("named","da ve pu de se pu de ve mu di ro pu tu mu"),
            ("named","da ve pu de se tu de ve mu di ro pu tu nu"),
            ("named","da ve pu de se tu de ve mu di ro pu pu mu"),
            ("named","da ve pu de se tu di ve mu di ro pu tu mu"),
            ("position","da ba bi ca ro pu pu mu"),
            ("position","da ba bi ca ro pu tu nu"),
            ("position","da ba ci ca ro pu tu mu"),
            ("position","da ba bi ro pu tu"),
            ("position","da ba  bi ca ro pu tu mu"),
            ("position","da ba bi ca ro pu tu mu ro"),
        ):
            with self.subTest(mode=mode,msg=msg),self.assertRaises(ValueError):
                p.decode(mode,msg)
        domains={"A":("A0",),"B":("B0",)}
        for relation in ({},{("A0","A0","B0"):1},
                         {("A0","A0","B0"):True,("B0","A0","A0"):False}):
            with self.assertRaises(ValueError):
                p.interpret("position","da ba bi ca ro pu tu mu",domains,relation)
        with self.assertRaises(ValueError):
            p.interpret("position","da ba bi ca ro pu tu mu",{"A":("x",),"B":("x",)},
                        {("x","x","x"):True})


if __name__=="__main__":
    unittest.main()
