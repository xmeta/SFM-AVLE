import copy
import json
import unittest
from collections import Counter

from sfm_avle_ref import paired_choice as c, paired_study as paired, decoder_trial as trial, local_decoder as local


class PairedChoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases=c.frozen_cases()
        cls.gold={x["id"]:x["cmr"] for x in trial.parse_json(paired.frozen_composition()["benchmark.json"])["items"]}

    def envelope(self,case):
        gold=c.gold_fields(self.gold[case["item_id"]])
        answers={}
        for q,m in case["option_mapping"].items():
            label=next(k for k,v in m.items() if v==gold[q])
            answers[q]={"type":"choice","choice":label,
                        "probabilities":{k:float(k==label) for k in m},"confidence":.9}
        return {"model":c.MODEL_ECHO,"provider":c.PROVIDER,
                "answers":answers,"usage":{"input_tokens":100,"output_tokens":8,"cost":0,"is_byok":False}}

    def test_frozen_census_and_balanced_labels(self):
        for lang,cases in self.cases.items():
            self.assertEqual(96,len(cases))
            for q in c.QUESTIONS:
                counts=Counter((k,v) for case in cases for k,v in case["option_mapping"][q].items())
                self.assertEqual({96//len(cases[0]["option_mapping"][q])},set(counts.values()))
            for case in cases:
                wire=case["payload"]
                self.assertEqual({"model","state","questions","provider"},set(wire))
                self.assertNotIn(case["item_id"],json.dumps(wire))
                self.assertEqual(self.cases["en"][c.IDS.index(case["item_id"])]["option_mapping"],case["option_mapping"])
                # Request builder sees only surface/grammar and item ID.
                self.assertEqual(set(c.QUESTIONS),set(wire["questions"]))

    def test_gold_roundtrip_all_288(self):
        for cases in self.cases.values():
            for case in cases:
                score=c.score_response(local.json_bytes(self.envelope(case)),case,self.gold[case["item_id"]])
                self.assertEqual("EXACT-MATCH",score["cmr_status"])
                self.assertTrue(score["field_exact"])
                self.assertEqual(8,score["n_correct"])
                self.assertEqual(0,score["mean_question_brier"])

    def test_wrong_selection_not_repaired(self):
        case=self.cases["mini"][0]
        env=self.envelope(case)
        a=env["answers"]["p1_modality"]
        a["choice"]=next(k for k in a["probabilities"] if k!=a["choice"])
        a["probabilities"]={k:float(k==a["choice"]) for k in a["probabilities"]}
        r=c.score_response(local.json_bytes(env),case,self.gold[case["item_id"]])
        self.assertEqual(7,r["n_correct"])
        self.assertFalse(r["field_exact"])
        self.assertEqual("NONMATCH",r["cmr_status"])
        self.assertEqual(.25,r["mean_question_brier"])

    def test_tie_not_resolved_with_gold(self):
        case=self.cases["en"][0]
        env=self.envelope(case)
        a=env["answers"]["p2_negated"]
        a["probabilities"]={k:.5 for k in a["probabilities"]}
        r=c.score_response(local.json_bytes(env),case,self.gold[case["item_id"]])
        self.assertEqual("AMBIGUOUS",r["cmr_status"])
        self.assertIsNone(r["reconstructed_cmr"])
        self.assertEqual(7,r["n_correct"])
        self.assertTrue(r["fields"]["p2_negated"]["tie"])

    def test_malformed_response_rejected(self):
        case=self.cases["ja"][0]
        env=self.envelope(case)
        for mutate in (
            lambda x:x.update(model=c.MODEL),
            lambda x:x.update(provider="Other"),
            lambda x:x["usage"].update(cost=.1),
            lambda x:x["usage"].update(is_byok=True),
            lambda x:x["usage"].update(input_tokens=True),
            lambda x:x["answers"].pop("p1_agent"),
            lambda x:x["answers"]["p1_agent"].update(type="refusal"),
            lambda x:x["answers"]["p1_agent"].update(choice="unknown"),
            lambda x:x["answers"]["p1_agent"].update(probabilities={"option_0":1}),
            lambda x:x["answers"]["p1_agent"]["probabilities"].update(option_0=True),
            lambda x:x["answers"]["p1_agent"]["probabilities"].update(option_0=-1),
            lambda x:x["answers"]["p1_agent"]["probabilities"].update(option_0=.2),
            lambda x:x["answers"]["p1_agent"].update(choice=next(k for k,v in x["answers"]["p1_agent"]["probabilities"].items() if not v)),
        ):
            modified=copy.deepcopy(env)
            mutate(modified)
            with self.assertRaises(ValueError):
                c.validate_response(local.json_bytes(modified),case)
        with self.assertRaises(ValueError):
            c.validate_response(b'{"model":"x","model":"y"}',case)
