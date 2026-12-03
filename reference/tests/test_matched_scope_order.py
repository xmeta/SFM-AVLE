import unittest
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sfm_avle_ref import matched_scope_order as order


class MatchedScopeOrderTest(unittest.TestCase):
    def test_order_and_costs(self):
        report = order.build()
        plan = order.parent.build()
        self.assertEqual(report["protocol"], "MATCHED-SCOPE-ORDER-CONTROL/0.1.1")
        self.assertEqual(report["contract_blob"], "b2457edb13fcd45a990f4b678710a60d74fe77f9")
        self.assertEqual(report["contract_sha256"], sha256(order.PATH.read_bytes()).hexdigest())
        self.assertEqual(report["parent_plan_sha256"], sha256(order.encoded(plan)).hexdigest())
        self.assertEqual(report["execution_status"], "NOT-RUN")
        self.assertEqual(report["approved_requests"], 0)
        self.assertEqual((report["n_requests"], report["n_blocks"], report["paired_blocks"],
                          report["position_cells"], report["joint_position_precedence_cells"]),
                         (1792,224,96,224,768))
        source = {r["id"]:r for r in plan["rows"]}
        ids = [e["row_id"] for e in report["entries"]]
        self.assertEqual(len(ids),len(set(ids)))
        self.assertEqual(set(ids),set(source))
        self.assertEqual(report["ordered_ids_sha256"],sha256(order.encoded(ids)).hexdigest())
        self.assertEqual(report["planned_cost_totals"]["wire_utf8_bytes"],
                         sum(len(r["wire_utf8"].encode("utf-8")) for r in source.values()))
        for e in report["entries"]:
            self.assertEqual(set(e),{"row_id","wire_sha256","block","position"})
            self.assertEqual(e["wire_sha256"],source[e["row_id"]]["wire_sha256"])
        self.assertEqual(ids,[i for b in report["blocks"] for i in b["row_ids"]])
        counts, paired, joint = defaultdict(Counter), defaultdict(list), defaultdict(Counter)
        for b in report["blocks"]:
            for pos,i in enumerate(b["row_ids"]):
                r=source[i]
                counts[r["fold"],r["instruction"],r["budget"],r["order"],r["arm"]][pos]+=1
            if b["budget"]:
                paired[b["fold"],b["target_id"],b["instruction"],b["budget"]].append(b)
        self.assertEqual(len(counts),224)
        self.assertTrue(all(c == Counter(range(8)) for c in counts.values()))
        first=defaultdict(Counter)
        for (fold,target,ins,budget),blocks in paired.items():
            self.assertEqual(len(blocks),2)
            self.assertEqual(blocks[0]["block"]+1,blocks[1]["block"])
            self.assertEqual({b["order"] for b in blocks},{"forward","reverse"})
            first[fold,ins,budget][blocks[0]["order"]]+=1
            for index,b in enumerate(blocks):
                for pos,i in enumerate(b["row_ids"]):
                    joint[ins,budget,b["order"],source[i]["arm"],pos][index]+=1
            self.assertEqual([source[i]["arm"] for i in blocks[0]["row_ids"]],
                             [source[i]["arm"] for i in blocks[1]["row_ids"]])
        self.assertEqual(len(first),12)
        self.assertTrue(all(c=={"forward":4,"reverse":4} for c in first.values()))
        self.assertEqual(len(joint),768)
        self.assertTrue(all(c=={0:1,1:1} for c in joint.values()))

    def test_all_complement_closed_alternatives(self):
        report=order.build()
        for s in report["selection_sensitivity"]:
            fold,budget=s["fold"],s["budget"]
            train=[i for i in range(16) if i.bit_count()%2!=fold]
            expected={tuple(f"scope-{i:02d}" for i in v)
                      for v in combinations(train,budget) if set(v)=={15-i for i in v}}
            self.assertEqual({tuple(a["ids"]) for a in s["alternatives"]},expected)
            self.assertEqual(sum(a["registered"] for a in s["alternatives"]),1)
            for a in s["alternatives"]:
                self.assertEqual((a["perfect_pairs"],a["uniform_pairs"]),
                                 {2:(6,0),4:(2,4),8:(0,6)}[budget])
                self.assertEqual(len(a["tables"]),6)
                for t in a["tables"]:
                    self.assertEqual(sum(t["counts_00_01_10_11"]),budget)
        selected=next(a for s in report["selection_sensitivity"]
                      if s["fold"]==0 and s["budget"]==4
                      for a in s["alternatives"] if a["registered"])
        tables={tuple(t["axes"]):t["counts_00_01_10_11"] for t in selected["tables"]}
        self.assertEqual(tables["predicate","direction"],[2,0,0,2])
        self.assertEqual(tables["scope","negated"],[0,2,2,0])

    def test_missing_or_changed_contract(self):
        raw=order.PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"contract.json"
            with patch.object(order,"PATH",path):
                with self.assertRaises(FileNotFoundError):
                    order.build()
                path.write_bytes(raw+b" ")
                with self.assertRaisesRegex(ValueError,"contract changed"):
                    order.build()


if __name__=="__main__":
    unittest.main()
