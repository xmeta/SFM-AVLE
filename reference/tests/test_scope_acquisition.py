import json
from hashlib import sha256
import unittest

from sfm_avle_ref import scope_acquisition as a


class ScopeAcquisitionTest(unittest.TestCase):
    def test_design_coverage_and_no_target_example(self):
        plan=a.build()
        self.assertEqual(plan["n_requests"],1120)
        self.assertEqual(plan["execution_status"],"NOT-RUN")
        keys={}
        for r in plan["rows"]:
            wire=json.loads(r["wire_utf8"])
            self.assertEqual(set(wire),{"instruction","rules","examples","target"})
            self.assertEqual(sha256(r["wire_utf8"].encode()).hexdigest(),r["wire_sha256"])
            self.assertEqual(len(r["demo_ids"]),r["budget"])
            self.assertEqual(len(set(r["demo_ids"])),r["budget"])
            self.assertNotIn(r["target_id"],r["demo_ids"])
            self.assertEqual(int(r["target_id"].split("-")[1]).bit_count()%2,r["fold"])
            for demo in r["demo_ids"]:
                self.assertNotEqual(int(demo.split("-")[1]).bit_count()%2,r["fold"])
            self.assertEqual(len(wire["examples"]),r["budget"])
            for demo in wire["examples"]:
                self.assertEqual(set(demo),{"surface","meaning"})
                self.assertNotEqual(demo["meaning"],r["gold"])
                self.assertNotEqual(demo["surface"],wire["target"])
            self.assertEqual(bool(wire["rules"]),r["instruction"]=="rules")
            self.assertEqual(r["cost"]["wire_utf8_bytes"],len(r["wire_utf8"].encode()))
            self.assertEqual(r["cost"]["rules_bytes"],len(wire["rules"].encode()))
            self.assertEqual(r["cost"]["examples_json_bytes"],len(a.encoded(wire["examples"])))
            key=(r["arm"],r["instruction"],r["order"],r["budget"])
            keys.setdefault(key,set()).add(r["target_id"])
        self.assertEqual(len(keys),70)
        self.assertTrue(all(len(v)==16 for v in keys.values()))
        # Equal budgets compare the same meanings and demo order across arms.
        matched={}
        for r in plan["rows"]:
            key=(r["target_id"],r["instruction"],r["order"],r["budget"])
            signature=(r["demo_ids"],r["gold"])
            self.assertEqual(matched.setdefault(key,signature),signature)
        self.assertEqual(len(matched),224)

    def test_joint_selection_and_order(self):
        report=a.summarize({})
        diagnostics=report["schedule_diagnostics"]
        self.assertEqual(len(diagnostics),6)
        for d in diagnostics:
            b=d["budget"]
            self.assertEqual(d["intersection_count"],8 if b==8 else 0)
            self.assertEqual(d["same_set"],b==8)
            self.assertEqual(d["exact_reverse"],b==8)
            self.assertEqual(d["contrast"],"SAME-SET-REVERSE-ORDER" if b==8
                             else "JOINT-SELECTION-AND-ORDER")
            self.assertEqual(d["ascending_predicate_counts"],
                             {"see":4,"help":4} if b==8 else {"see":b,"help":0})
            self.assertEqual(d["descending_predicate_counts"],
                             {"see":4,"help":4} if b==8 else {"see":0,"help":b})
        self.assertEqual(report["schedule_interpretation"],
                         "JOINT-SELECTION-AND-ORDER; SAME-SET-REVERSE-ONLY-AT-BUDGET-8")

    def test_registered_threshold_crossings(self):
        rows=a.build()["rows"]
        # All 70 groups have complete answers, with exact counts 14,15,16,14
        # along the four budget points. The last drop must not move B values.
        correct={0:14,2:15,4:16,8:14}
        seen={}
        answers={}
        for r in rows:
            key=tuple(r[k] for k in ("arm","instruction","order","budget"))
            i=seen.get(key,0)
            seen[key]=i+1
            answers[r["id"]]=(r["gold"] if i<correct[r["budget"]]
                              else {**r["gold"],"negated":not r["gold"]["negated"]})
        report=a.summarize(answers)
        self.assertEqual(report["threshold_levels"],[90,95,99])
        expected={"B90":{"budget":2,"status":"REACHED-ON-GRID"},
                  "B95":{"budget":4,"status":"REACHED-ON-GRID"},
                  "B99":{"budget":4,"status":"REACHED-ON-GRID"}}
        self.assertTrue(all(c["thresholds"]==expected for c in report["curves"]))
        self.assertTrue(all(g["exact"]==correct[g["key"][3]] for g in report["groups"]))
        # Incomplete and complete curves use exactly the same registered levels.
        del answers[rows[0]["id"]]
        incomplete=a.summarize(answers)
        for c in incomplete["curves"]:
            self.assertEqual(set(c["thresholds"]),set(expected))

    def test_complete_perfect_and_missingness(self):
        rows=a.build()["rows"]
        answers={r["id"]:r["gold"] for r in rows}
        report=a.summarize(answers)
        self.assertEqual(len(report["curves"]),20)
        self.assertTrue(all(g["exact"]==16 and g["status"]=="COMPLETE" for g in report["groups"]))
        self.assertTrue(all(v=={"budget":0,"status":"REACHED-ON-GRID"}
                            for c in report["curves"] for v in c["thresholds"].values()))
        first=rows[0]
        del answers[first["id"]]
        second=next(r for r in rows if r["id"]!=first["id"]
                    and all(r[k]==first[k] for k in ("arm","instruction","order","budget")))
        answers[second["id"]]={**second["gold"],"negated":1}
        report=a.summarize(answers)
        key=[first[k] for k in ("arm","instruction","order","budget")]
        group=next(g for g in report["groups"] if g["key"]==key)
        self.assertEqual((group["n"],group["exact"],group["missing"],group["invalid"]),(16,14,1,1))
        self.assertEqual(group["exact_lower"],{"numerator":7,"denominator":8})
        self.assertEqual(group["exact_upper"],{"numerator":15,"denominator":16})
        affected=[c for c in report["curves"] if key in c["group_keys"]]
        self.assertEqual(len(affected),2)  # b=0 is shared, not two independent runs.
        self.assertTrue(all(v["status"]=="INCOMPLETE-CURVE" and v["budget"] is None
                            for c in affected for v in c["thresholds"].values()))

    def test_wrong_answers_and_unknown_ids(self):
        rows=a.build()["rows"]
        responses={r["id"]:{**r["gold"],"negated":not r["gold"]["negated"]} for r in rows}
        report=a.summarize(responses)
        self.assertTrue(all(g["exact"]==0 and g["field_correct"]["predicate"]==16
                            and g["field_correct"]["negated"]==0 for g in report["groups"]))
        self.assertTrue(all(v["status"]=="NOT-REACHED-ON-GRID"
                            for c in report["curves"] for v in c["thresholds"].values()))
        with self.assertRaises(ValueError):
            a.summarize({"not-a-registered-id":{}})


if __name__=="__main__":
    unittest.main()
