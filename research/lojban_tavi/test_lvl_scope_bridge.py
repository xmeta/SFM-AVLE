"""Unit controls for the finite scope lowering; actual LVL execution is separate."""
import unittest

from research.lojban_tavi import lvl_scope_bridge as bridge


class FiniteScopeBridgeTest(unittest.TestCase):
    def test_distinct_scope_and_negation(self):
        w = bridge.world("see","xy",9)
        for s,n,gold in (("xy",False,True),("yx",False,False),
                         ("xy",True,False),("yx",True,True)):
            d = bridge.lower(("assert","see","xy",s,n),bridge.DOMAINS,w)
            self.assertEqual(bridge.local_fixed_point(d),gold)
            self.assertEqual(len(d["facts"]),16)
            self.assertEqual(d["query"],{"kind":"exists","atom":bridge.atom("sat","ok")})

    def test_complete_world_required(self):
        w = bridge.world("see","xy",9)
        axes = ("assert","see","xy","xy",False)
        key = next(iter(w))
        missing = dict(w)
        del missing[key]
        nonbool = dict(w)
        nonbool[key] = 1
        extra = dict(w)
        extra[("see","xy","a0","b9")] = False
        for invalid in (missing,nonbool,extra):
            with self.assertRaisesRegex(ValueError,"complete and Boolean"):
                bridge.lower(axes,bridge.DOMAINS,invalid)

    def test_reject_unsupported_inputs(self):
        w = bridge.world("see","xy",9)
        for axes in (("ask","see","xy","xy",False),
                     ("assert","unknown","xy","xy",False),
                     ("assert","see","xx","xy",False),
                     ("assert","see","xy","xx",False),
                     ("assert","see","xy","xy",1)):
            with self.assertRaisesRegex(ValueError,"unsupported axes"):
                bridge.lower(axes,bridge.DOMAINS,w)
        with self.assertRaisesRegex(ValueError,"unsupported domains"):
            bridge.lower(("assert","see","xy","xy",False),{"x":("a0",),"y":("b0",)},w)

    def test_explicit_dual_rails(self):
        w = bridge.world("help","yx",5)
        d = bridge.lower(("assert","help","yx","yx",True),bridge.DOMAINS,w)
        keys = {bridge.ground_key(d,a) for a in d["facts"]}
        for (p,e,a,b),truth in w.items():
            self.assertIn((bridge.rail(p,e,truth),a,b),keys)
            self.assertNotIn((bridge.rail(p,e,not truth),a,b),keys)
        self.assertEqual(len(keys),16)

    def test_unverified_status_is_not_verified(self):
        result = {"format_version":1,"status":"unverified_result",
                  "answer":{"kind":"exists","value":False},
                  "freshness":"not_checked","authorization":"not_checked"}
        bridge.check_result(result,False,"unverified_result")
        with self.assertRaisesRegex(ValueError,"LVL result mismatch"):
            bridge.check_result(result,False,"verified_complete")
        with self.assertRaisesRegex(ValueError,"LVL result mismatch"):
            bridge.check_result(result,True,"unverified_result")


if __name__ == "__main__":
    unittest.main()
