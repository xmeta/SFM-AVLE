"""Unit controls independent of external parser; integration is the audit itself."""
import json
import unittest
from itertools import permutations

from research.lojban_tavi import scope_compare as audit


class ScopeComparisonTest(unittest.TestCase):
    def setUp(self):
        self.contract = json.loads((audit.HERE / "scope_contract.json").read_bytes())

    def test_canonical_surface(self):
        self.assertEqual(audit.surface(self.contract, "see", "xy", "xy", False, ("da","de")),
                         "ro da poi ke'a cmima ko'a ku'o su'o de poi ke'a cmima ko'e ku'o zo'u da viska de")
        self.assertEqual(audit.surface(self.contract, "help", "yx", "yx", True, ("di","da")),
                         "na ku su'o da poi ke'a cmima ko'e ku'o ro di poi ke'a cmima ko'a ku'o zo'u da sidju di")

    def test_cost(self):
        self.assertEqual(audit.cost(["poi","su'o","ku'o","da"]), {
            "denominator":4,"syllables_total":6,"ascii_bytes_total":13})
        messages = [audit.surface(self.contract,p,d,s,n,("da","de"))
                    for p in ("see","help") for d in ("xy","yx")
                    for s in ("xy","yx") for n in (False,True)]
        self.assertEqual(audit.cost(messages), {
            "denominator":16,"syllables_total":480,"ascii_bytes_total":1328})
        tc = json.loads((audit.ROOT / self.contract["tavi"]["path"]).read_bytes())
        tavi_messages = [audit.scope_audit.registered_surface(tc,"assert",p,d,s,n,("pu","tu"))
                         for p in ("see","help") for d in ("xy","yx")
                         for s in ("xy","yx") for n in (False,True)]
        self.assertEqual(audit.cost(tavi_messages), {
            "denominator":16,"syllables_total":168,"ascii_bytes_total":488})

    def test_all_registered_name_pairs(self):
        messages = [audit.surface(self.contract,"see","xy","xy",False,pair)
                    for pair in permutations(self.contract["lexicon"]["variables"],2)]
        self.assertEqual(len(set(messages)),6)

    def test_distinct_scope_witness(self):
        world = audit.scope_audit.world("see","xy",9)
        base = dict(act="assert",predicate="see",direction="xy",scope="xy",negated=False)
        self.assertTrue(audit.evaluate(base,audit.scope_audit.DOMAINS,world))
        self.assertFalse(audit.evaluate(dict(base,scope="yx"),audit.scope_audit.DOMAINS,world))


if __name__ == "__main__":
    unittest.main()
