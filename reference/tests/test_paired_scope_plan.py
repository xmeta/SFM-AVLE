import copy
import json
import unittest

from sfm_avle_ref import paired_scope_plan as plan
from sfm_avle_ref import paired_scope_choice as choice


class ScopePlanTest(unittest.TestCase):
    def test_all_modes(self):
        for mode,n in ((choice.STRUCTURE,96),(choice.TRUTH,384),(choice.CONTRAST,768)):
            with self.subTest(mode=mode):
                value=plan.build(mode)
                raw=plan.encoded(value)
                self.assertEqual(raw,plan.encoded(plan.build(mode)))
                self.assertEqual(plan.verify(raw,plan.digest(raw),mode)["n_cases"],n)
                self.assertEqual([r["ordinal"] for r in value["cases"]],list(range(n)))
                for row in value["cases"]:
                    body=row["payload_utf8"].encode("utf-8")
                    self.assertEqual(plan.digest(body),row["payload_sha256"])
                    payload=json.loads(body)
                    self.assertEqual(list(payload["questions"]),row["question_order"])
                    self.assertEqual({k:list(v["criteria"]) for k,v in payload["questions"].items()},row["option_order"])
                    self.assertEqual(set(payload),{"model","state","questions","provider"})
                    self.assertEqual(payload["provider"]["max_price"],{"prompt":0,"completion":0,"request":0})
                    self.assertNotIn("gold",payload)
                    self.assertNotIn("case_id",payload)

    def test_tampering_and_rehash(self):
        original=plan.build(choice.CONTRAST)
        raw=plan.encoded(original)
        def change_payload(value):
            row=value["cases"][0]
            row["payload_utf8"]+=" "
            row["payload_sha256"]=plan.digest(row["payload_utf8"].encode())
        for mutate in (
            lambda v:v["worlds"][0]["masks"].__setitem__(0,15),
            lambda v:v["worlds"][0].__setitem__("text","altered"),
            lambda v:v["cases"][0]["gold"].__setitem__("truth","false" if v["cases"][0]["gold"]["truth"]=="true" else "true"),
            lambda v:v["cases"][0]["option_mapping"]["truth"].__setitem__("option_0","false"),
            lambda v:v["cases"][0]["option_order"]["truth"].reverse(),
            lambda v:v["cases"].reverse(),
            lambda v:v["cases"].pop(),
            change_payload,
        ):
            bad=copy.deepcopy(original)
            mutate(bad)
            altered=plan.encoded(bad)
            self.assertNotEqual(altered,raw)
            with self.assertRaisesRegex(ValueError,"digest mismatch"):
                plan.verify(altered,plan.digest(raw),choice.CONTRAST)
            with self.assertRaisesRegex(ValueError,"frozen design"):
                plan.verify(altered,plan.digest(altered),choice.CONTRAST)

    def test_order_and_registration(self):
        value=plan.build(choice.STRUCTURE)
        value["cases"][0]["question_order"].reverse()
        raw=plan.encoded(value)
        with self.assertRaises(ValueError):
            plan.verify(raw,plan.digest(raw),choice.STRUCTURE)
        good=plan.encoded(plan.build(choice.STRUCTURE))
        for bad in (None,"",plan.digest(good).upper(),"0"*64):
            with self.assertRaises(ValueError):
                plan.verify(good,bad,choice.STRUCTURE)
        with self.assertRaises(ValueError):
            plan.verify(good,plan.digest(good),choice.TRUTH)
        with self.assertRaisesRegex(ValueError,"raw bytes"):
            plan.verify(good.decode("utf-8"),plan.digest(good),choice.STRUCTURE)


if __name__=="__main__":
    unittest.main()
