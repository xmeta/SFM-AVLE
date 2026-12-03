import json
import unittest
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sfm_avle_ref import matched_scope_acquisition as a


class MatchedScopeAcquisitionTest(unittest.TestCase):
    def test_schedule(self):
        expected = {0: {2: [1,14], 4: [1,2,13,14], 8: [1,2,4,7,8,11,13,14]},
                    1: {2: [0,15], 4: [0,3,12,15], 8: [0,3,5,6,9,10,12,15]}}
        for fold, budgets in expected.items():
            self.assertEqual(a.schedule(fold,0), [])
            for budget, chosen in budgets.items():
                self.assertEqual(a.schedule(fold,budget), chosen)
                self.assertTrue(all(i.bit_count()%2 != fold for i in chosen))
                self.assertEqual([sum((i>>k)&1 for i in chosen) for k in range(4)],
                                 [budget//2]*4)
        with self.assertRaises(ValueError):
            a.schedule(2,2)

    def test_plan(self):
        plan = a.build()
        self.assertEqual(plan["contract_blob"], "a9b4fb286484cc3d6b1c7f63f11f15d233140de4")
        self.assertEqual(plan["contract_sha256"], sha256(a.PATH.read_bytes()).hexdigest())
        self.assertEqual(plan["execution_status"], "NOT-RUN")
        self.assertEqual(plan["approved_requests"], 0)
        self.assertIsNone(plan["model"])
        self.assertEqual(plan["n_requests"], 1792)
        groups = Counter()
        by_condition = {}
        for row in plan["rows"]:
            wire = json.loads(row["wire_utf8"])
            self.assertEqual(set(wire), {"instruction","rules","examples","target"})
            self.assertEqual(row["wire_sha256"], sha256(a.encoded(wire)).hexdigest())
            self.assertEqual(row["cost"]["wire_utf8_bytes"], len(a.encoded(wire)))
            self.assertEqual(len(wire["examples"]), row["budget"])
            self.assertNotIn(row["target_id"],row["demo_ids"])
            self.assertEqual(wire["rules"] == "", row["instruction"] == "none")
            groups[(row["arm"],row["instruction"],row["budget"],row["order"])] += 1
            key = (row["fold"],row["target_id"],row["instruction"],row["budget"],row["arm"])
            by_condition.setdefault(key,{})[row["order"]] = row
        self.assertEqual(len(groups),112)
        self.assertEqual(set(groups.values()),{16})
        for key, orders in by_condition.items():
            if key[3]:
                f,r = orders["forward"],orders["reverse"]
                self.assertEqual(f["demo_ids"],r["demo_ids"][::-1])
                fw,rw = json.loads(f["wire_utf8"]),json.loads(r["wire_utf8"])
                self.assertEqual(fw["examples"],rw["examples"][::-1])
                self.assertEqual(fw["target"],rw["target"])
                self.assertEqual(f["cost"],r["cost"])
            else:
                self.assertEqual(set(orders),{"shared"})
        self.assertEqual(len({r["id"] for r in plan["rows"]}),1792)

    def test_missing_invalid_and_unknown(self):
        plan = a.build()
        first = plan["rows"][0]
        key = (first["arm"],first["instruction"],first["budget"],first["order"])
        group = [r for r in plan["rows"] if (r["arm"],r["instruction"],r["budget"],r["order"]) == key]
        report = a.summarize({group[0]["id"]:group[0]["gold"],group[1]["id"]:{"negated":0}})
        selected = next(g for g in report["groups"] if tuple(g["key"]) == key)
        self.assertEqual((selected["n"],selected["exact"],selected["invalid"],selected["missing"]),
                         (16,1,1,14))
        self.assertEqual(selected["exact_count_bounds"],[1,15])
        self.assertEqual(report["thresholds"],"NOT-ASSESSED")
        self.assertEqual(report["empirical_cost"],"NOT-MEASURED")
        with self.assertRaisesRegex(ValueError,"unknown response"):
            a.summarize({"nonexistent":{}})

    def test_contract_change(self):
        raw = a.PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"contract.json"
            with patch.object(a,"PATH",path):
                with self.assertRaises(FileNotFoundError):
                    a.build()
                path.write_bytes(raw+b" ")
                with self.assertRaisesRegex(ValueError,"contract changed"):
                    a.build()


if __name__ == "__main__":
    unittest.main()
