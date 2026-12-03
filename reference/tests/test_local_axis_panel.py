import unittest
from collections import Counter
from itertools import combinations
from research.lojban_tavi import local_axis_panel as p


class AxisPanelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = p.build_panel()

    def test_census_and_oracles(self):
        d = self.panel
        self.assertEqual(d, p.build_panel())
        self.assertEqual(d["seed"], 2026120404)
        cells = d["world_cells"]
        self.assertEqual(len(cells), 16)
        self.assertEqual(len({(c["item_id"],c["world"]) for c in cells}),16)
        self.assertEqual(len({c["id"] for c in cells}),16)
        self.assertEqual(Counter(c["gold"] for c in cells),{"T":8,"F":8})
        _,_,rows=p.matched.prepare()
        lookup={r["id"]:r for r in rows}
        for c in cells:
            r=lookup[c["item_id"]]
            expected=c["gold"]=="T"
            self.assertEqual(p.gold.truth(c["item_id"],c["world"]),expected)
            self.assertEqual(p.worlds.evaluate(r["ast"],c["world"]),expected)
            self.assertEqual(p.matched.independent_truth(r["meaning"][1:],c["world"]),expected)
        self.assertEqual({r["item_id"] for r in d["items"]},
                         {c["item_id"] for c in cells}|{"scope-00","scope-15"})

    def test_pairs(self):
        cells=self.panel["world_cells"]
        pairs=self.panel["world_pairs"]
        census=Counter()
        scope_worlds=set()
        for pair in pairs:
            i,j=pair["indices"]
            self.assertNotEqual(i,j)
            a,b=cells[i],cells[j]
            kind=pair["kind"]
            axis=pair["axis"]
            census[axis,kind]+=1
            self.assertEqual(a["gold"]!=b["gold"],kind in ("flip","world-change-flip"))
            if kind.startswith("world-change"):
                self.assertEqual(a["item_id"],b["item_id"])
                self.assertNotEqual(a["world"],b["world"])
            else:
                self.assertEqual(a["world"],b["world"])
                aa=p.gold.axes(a["item_id"])
                bb=p.gold.axes(b["item_id"])
                self.assertEqual([p.AXES[k] for k in range(4) if aa[k]!=bb[k]],[axis])
                if axis=="scope" and kind=="flip":
                    scope_worlds.add(a["world"])
        self.assertEqual(scope_worlds,{"w03","w04"})
        for axis in ("predicate","direction","scope"):
            self.assertGreaterEqual(census[axis,"flip"],1)
            self.assertEqual(census[axis,"nonflip"],1)
        self.assertEqual(census["negation","flip"],1)
        self.assertEqual(census["negation","nonflip"],0)
        self.assertEqual(census["negation","world-change-nonflip"],1)
        self.assertEqual(census["world","world-change-flip"],1)

    def test_permutation_and_position_controls(self):
        d=self.panel
        original="".join(c["gold"] for c in d["world_cells"])
        perm=d["permutation"]
        self.assertEqual(sorted(perm),list(range(16)))
        changed="".join(original[i] for i in perm)
        self.assertEqual(changed,original.translate(str.maketrans("TF","FT")))
        for answer in ("T"*16,"F"*16,"TF"*8,"FT"*8):
            self.assertEqual(sum(a==b for a,b in zip(answer,original)),8)
            self.assertEqual(sum(a==b for a,b in zip(answer,changed)),8)
        # Exact position complement proves the property for every fixed
        # binary string, without needing to enumerate 2**16 strings.
        self.assertTrue(all({a,b}=={"T","F"} for a,b in zip(original,changed)))

    def test_decode_options_and_gold(self):
        d=self.panel["decode_cells"]
        self.assertEqual([c["item_id"] for c in d],["scope-00","scope-15"])
        self.assertEqual([c["gold"] for c in d],["BAAB","ABBA"])
        self.assertEqual(d[0]["options"],d[1]["options"])
        for i in range(4):
            self.assertNotEqual(d[0]["meaning"][i],d[1]["meaning"][i])
            self.assertEqual({c["gold"][i] for c in d},{"A","B"})
            for c in d:
                self.assertEqual(c["options"][i]["AB".index(c["gold"][i])],c["meaning"][i])


if __name__=="__main__":
    unittest.main()
