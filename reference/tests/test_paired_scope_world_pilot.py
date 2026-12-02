import copy
import json
from collections import Counter
from itertools import combinations
from unittest import TestCase

from sfm_avle_ref import paired_scope_world_pilot as p


class WorldPilotDesignTest(TestCase):
    def setUp(self):
        self.value=p.build()

    def test_minimal_signature_panel_and_pair_discrimination(self):
        v=self.value
        sig=v["signatures"]
        self.assertEqual(len(set(map(tuple,sig.values()))),16)
        self.assertEqual(min(sum(x!=y for x,y in zip(a,b))
                             for a,b in combinations(sig.values(),2)),1)
        self.assertGreater(16,2**3)
        for i,w in enumerate(v["panel"]):
            self.assertEqual(Counter(s[i] for s in sig.values()),{"true":8,"false":8})
        counts=Counter((r["axis"],r["expected_flip"]) for r in v["pairs"])
        for axis in ("predicate","direction","scope"):
            self.assertEqual(counts[axis,True],8)
            self.assertEqual(counts[axis,False],24)
        self.assertEqual(counts["negation",True],32)
        self.assertEqual(counts["negation",False],0)

    def test_matched_arms_wire_and_counterbalance(self):
        v=self.value
        parent=p.plan.build(p.choice.CONTRAST)
        originals={r["ordinal"]:r for r in parent["cases"]}
        items={i["id"]:i["ast"] for i in p.choice.scope.build()["items"]}
        positions=Counter()
        for i in range(0,len(v["rows"]),4):
            block=v["rows"][i:i+4]
            self.assertEqual(set(r["language"] for r in block),set(p.ARMS))
            self.assertEqual(len({(r["item_id"],r["world"],r["gold"]["truth"]) for r in block}),1)
            for pos,r in enumerate(block):
                positions[r["language"],pos]+=1
                self.assertEqual(r["sequence"],i+pos)
                self.assertEqual(p.plan.digest(r["payload_utf8"].encode()),r["payload_sha256"])
                payload=json.loads(r["payload_utf8"])
                self.assertTrue(payload["state"].endswith(p.worlds.world_text(r["world"])))
                self.assertEqual(payload["provider"],{"only":["perplexity"],
                    "allow_fallbacks":False,"max_price":{"prompt":0,"completion":0,"request":0}})
                self.assertEqual(set(payload),{"model","state","questions","provider"})
                if r["language"]!="ast":
                    original=originals[r["parent_ordinal"]]
                    self.assertEqual({k:x for k,x in r.items() if k not in ("sequence","parent_ordinal")},
                                     {k:x for k,x in original.items() if k!="ordinal"})
                else:
                    self.assertIsNone(r["parent_ordinal"])
                    formula=payload["state"].split("\nFormula:\n")[1].split("\nWorld:")[0]
                    self.assertEqual(json.loads(formula),items[r["item_id"]])
                    self.assertEqual(payload["questions"],json.loads(block[0]["payload_utf8"])["questions"])
                    self.assertEqual(r["option_mapping"],block[0]["option_mapping"])
        self.assertEqual(set(positions.values()),{16})
        self.assertEqual(len(positions),16)
        self.assertEqual(v["n_requests"],256)
        self.assertEqual(v["n_semantic_cells"],64)

    def test_rehashed_change_rejected(self):
        raw=p.plan.encoded(self.value)
        p.verify(raw,p.plan.digest(raw))
        for key in ("gold","payload_utf8","sequence"):
            v=copy.deepcopy(self.value)
            v["rows"][0][key]=None
            changed=p.plan.encoded(v)
            for pin in (p.plan.digest(raw),p.plan.digest(changed)):
                with self.assertRaises(ValueError):
                    p.verify(changed,pin)
