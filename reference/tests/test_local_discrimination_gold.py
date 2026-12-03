import unittest
from research.lojban_tavi import local_discrimination_gold as g
from sfm_avle_ref import paired_scope as scope, paired_scope_worlds as worlds
from research.lojban_tavi import matched_scope

class IndependentDiscriminationGoldTest(unittest.TestCase):
    def test_all_128_cells_and_visible_relation_tables(self):
        _, _, rows = matched_scope.prepare()
        self.assertEqual(set(g.AXES), {r["id"] for r in rows})
        self.assertEqual(set(g.TABLES), set(worlds.WORLDS))
        for row in rows:
            self.assertEqual(g.axes(row["id"]), tuple(row["meaning"][1:]))
            for w in g.TABLES:
                self.assertEqual(g.truth(row["id"], w), worlds.evaluate(row["ast"], w))
                self.assertEqual(g.truth(row["id"], w), matched_scope.independent_truth(row["meaning"][1:], w))
        for w in g.TABLES:
            visible = worlds.world_text(w).splitlines()[3:]
            self.assertEqual(len(visible), 8)
            for line in visible:
                a, b, sees, helps = line.split()
                d = "xy" if a.startswith("A") else "yx"
                for p, v in (("see", sees), ("help", helps)):
                    self.assertEqual((a,b) in g.edges(w,p,d), v == "1")
