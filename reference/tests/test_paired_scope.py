import copy
import itertools
from unittest import TestCase

from sfm_avle_ref import paired_scope as s


class ScopeTests(TestCase):
    def test_census_and_independent_world_oracle(self):
        corpus=s.build()
        self.assertEqual(16,len(corpus["items"]))
        self.assertEqual(8,len(corpus["scope_pairs"]))
        self.assertEqual(8,len(corpus["negation_pairs"]))
        for item in corpus["items"]:
            p,d,order,n=s.axes(item["ast"])
            expected=[]
            for mask in range(16):
                # Independent bit-mask formula, not recursive evaluator.
                truth=(bool(mask&3) and bool(mask&12)) if order=="xy" else (
                    (mask&5)==5 or (mask&10)==10)
                expected.append(not truth if n else truth)
            self.assertEqual(expected,item["world_truth"])
            self.assertEqual((7 if n else 9) if order=="xy" else (9 if n else 7),sum(expected))
            for lang in s.LANGS:
                for surface in item["surfaces"][lang].values():
                    self.assertEqual(item["ast"],s.decode(lang,surface))
        by_id={i["id"]:i for i in corpus["items"]}
        for a,b in corpus["scope_pairs"]:
            x,y=by_id[a],by_id[b]
            self.assertEqual(2,sum(u!=v for u,v in zip(x["world_truth"],y["world_truth"])))
            self.assertNotEqual(x["world_truth"][9],y["world_truth"][9])
            self.assertNotEqual(x["world_truth"][6],y["world_truth"][6])
        for a,b in corpus["negation_pairs"]:
            self.assertEqual([not v for v in by_id[a]["world_truth"]],by_id[b]["world_truth"])

    def test_exact_examples(self):
        v=s.ast("see","xy","xy",False)
        self.assertEqual("all x A ex y B : x vek y",s.encode("mini",v))
        self.assertEqual("for every x in A, there exists y in B such that x sees y.",s.encode("en",v))
        self.assertEqual("Aの各xについて、Bの少なくとも一人yが存在し、xがyを見る。",s.encode("ja",v))
        self.assertTrue(s.evaluate(v,9))
        self.assertFalse(s.evaluate(s.ast("see","xy","yx",False),9))

    def test_invalid_ast_and_world(self):
        v=s.ast("help","yx","yx",True)
        for mutate in (lambda x:x.update(outer_negation=1),lambda x:x.update(arguments=["x","x"]),
                       lambda x:x["quantifiers"][0].update(domain="A"),
                       lambda x:x["quantifiers"][1].update(var="y"),
                       lambda x:x.update(extra=True)):
            x=copy.deepcopy(v)
            mutate(x)
            with self.assertRaises(ValueError):
                s.evaluate(x,0)
        for w in (-1,16,True,1.0):
            with self.assertRaises(ValueError):
                s.evaluate(v,w)

    def test_reject_surface_mutations(self):
        for lang,body in (
            ("mini","all x A ex x B : x vek y"),
            ("mini","all x B ex y A : x vek y"),
            ("mini","all x A ex y B : x vek x"),
            ("mini","all x A ex y B : u vek y"),
            ("mini","all x A ex y B : x vek y extra"),
            ("en","for every x in A, for every y in A, x sees y."),
            ("ja","Aの各xについて、Bの少なくとも一人xが存在し、xがyを見る。"),
        ):
            with self.subTest(lang=lang,body=body),self.assertRaises(ValueError):
                s.decode(lang,body)
