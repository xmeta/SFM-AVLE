import copy
import json
from unittest import TestCase

from sfm_avle_ref import paired_scope_choice as c, paired_choice as old, local_decoder as local


def response(case,gold,ties=()):
    answers={}
    for q,m in case["option_mapping"].items():
        k=next(label for label,value in m.items() if value==gold[q])
        probs={label:float(label==k) for label in m}
        if q in ties:
            probs={label:.5 for label in m}
        answers[q]={"type":"choice","choice":k,"probabilities":probs}
    return {"model":old.MODEL_ECHO,"provider":old.PROVIDER,"answers":answers,
            "usage":{"input_tokens":100,"output_tokens":len(answers),"cost":0,"is_byok":False}}


def raw(case,gold,ties=()):
    return local.json_bytes(response(case,gold,ties))


class ScopeChoiceTests(TestCase):
    def test_frozen_cases_and_wire_independence(self):
        for mode,n in ((c.STRUCTURE,96),(c.TRUTH,384)):
            corpus,cases=c.frozen(mode)
            self.assertEqual(n,len(cases))
            for case,gold in cases:
                payload=case["payload"]
                self.assertEqual({"model","state","questions","provider"},set(payload))
                self.assertNotIn(case["item_id"],json.dumps(payload))
                self.assertEqual(cases[0][0]["payload"]["questions"],payload["questions"])
                self.assertEqual(cases[0][0]["option_mapping"],case["option_mapping"])
                self.assertEqual(len(c.contract(mode)),len(gold))
                if mode==c.TRUTH:
                    self.assertTrue(payload["state"].endswith(c.world_text(case["world_mask"])))
                else:
                    self.assertNotIn("World:",payload["state"])
            for lang in c.scope.LANGS:
                subset=[g for x,g in cases if x["language"]==lang]
                for q in c.contract(mode):
                    for v in cases[0][0]["option_mapping"][q].values():
                        self.assertEqual(len(subset)//2,sum(g[q]==v for g in subset))

    def test_perfect_complete_censuses(self):
        for mode in c.MODES:
            _,cases=c.frozen(mode)
            summary=c.summarize(mode,{x["case_id"]:raw(x,g) for x,g in cases})
            self.assertEqual(len(cases),summary["n_cases"])
            for a in summary["arms"].values():
                self.assertEqual(1,a["overall"]["exact_rate"])
                self.assertEqual(0,a["overall"]["mean_question_brier"])
                for stats in a["pair_diagnostics"].values():
                    self.assertEqual(stats["n_pairs"],stats["both_endpoints_correct"])
                    self.assertEqual(stats["n_pairs"],stats["expected_relation_correct"])
                if mode==c.TRUTH:
                    self.assertEqual(64,a["strata"]["scope_discriminating"]["n_cases"])
                    self.assertEqual(64,a["strata"]["scope_nondiscriminating"]["n_cases"])
                    self.assertEqual(32,a["pair_diagnostics"]["scope_discriminating_flip"]["n_pairs"])
                    self.assertEqual(32,a["pair_diagnostics"]["scope_nondiscriminating_invariance"]["n_pairs"])
                    self.assertEqual(64,a["pair_diagnostics"]["negation_flip"]["n_pairs"])
                else:
                    self.assertEqual(32,a["overall"]["n_cases"])
                    self.assertEqual(16,a["pair_diagnostics"]["scope_change"]["n_pairs"])
            if mode==c.STRUCTURE:
                self.assertTrue(all(r["reconstructed_ast"] is not None for r in summary["rows"]))

    def test_wrong_scope_hidden_in_controls(self):
        corpus,cases=c.frozen(c.TRUTH)
        items={i["id"]:i["ast"] for i in corpus["items"]}
        responses={}
        for case,g in cases:
            p,d,s,n=c.scope.axes(items[case["item_id"]])
            wrong=c.scope.ast(p,d,"yx" if s=="xy" else "xy",n)
            responses[case["case_id"]]=raw(case,c.gold_for(c.TRUTH,wrong,case["world_mask"]))
        report=c.summarize(c.TRUTH,responses)
        for a in report["arms"].values():
            self.assertEqual(.5,a["overall"]["exact_rate"])
            self.assertEqual(0,a["strata"]["scope_discriminating"]["exact_rate"])
            self.assertEqual(1,a["strata"]["scope_nondiscriminating"]["exact_rate"])
            p=a["pair_diagnostics"]["scope_discriminating_flip"]
            self.assertEqual(1,p["expected_relation_rate"])
            self.assertEqual(0,p["both_endpoints_correct_rate"])

    def test_tie_is_not_invariance_or_flip(self):
        _,cases=c.frozen(c.STRUCTURE)
        summary=c.summarize(c.STRUCTURE,{x["case_id"]:raw(x,g,("scope",)) for x,g in cases})
        for a in summary["arms"].values():
            self.assertEqual(.75,a["overall"]["field_accuracy"])
            self.assertEqual(0,a["overall"]["exact_rate"])
            for stats in a["pair_diagnostics"].values():
                self.assertEqual(0,stats["both_decided"])
                self.assertEqual(0,stats["expected_relation_correct"])
            self.assertEqual(32,a["overall"]["per_question"]["scope"]["ties"])
        self.assertTrue(all(r["reconstructed_ast"] is None for r in summary["rows"]))

    def test_missing_extra_invalid_raw_rejected(self):
        _,cases=c.frozen(c.STRUCTURE)
        responses={x["case_id"]:raw(x,g) for x,g in cases}
        key=cases[0][0]["case_id"]
        value=responses.pop(key)
        with self.assertRaisesRegex(ValueError,"complete response census"):
            c.summarize(c.STRUCTURE,responses)
        responses[key]=value
        responses["extra"]=value
        with self.assertRaisesRegex(ValueError,"complete response census"):
            c.summarize(c.STRUCTURE,responses)
        responses.pop("extra")
        responses[key]=b'{}'
        with self.assertRaisesRegex(ValueError,"model/provider"):
            c.summarize(c.STRUCTURE,responses)

    def test_response_contract(self):
        for mode in c.MODES:
            _,cases=c.frozen(mode)
            case,g=cases[0]
            q=next(iter(g))
            env=response(case,g)
            for mutate in (lambda x:x["answers"].pop(q),
                           lambda x:x["answers"][q].update(probabilities={"option_0":1}),
                           lambda x:x["answers"][q].update(choice="bad"),
                           lambda x:x["answers"][q].update(confidence=True),
                           lambda x:x["usage"].update(cost=.01),
                           lambda x:x["usage"].update(output_tokens=True),
                           lambda x:x.update(model=old.MODEL),
                           lambda x:x.update(provider="other")):
                bad=copy.deepcopy(env)
                mutate(bad)
                with self.assertRaises(ValueError):
                    c.score_response(local.json_bytes(bad),case,g)
            with self.assertRaises(ValueError):
                c.score_response(b'{"model":"x","model":"y"}',case,g)

    def test_world_contract_and_balanced_masks(self):
        self.assertEqual("A0: 0 1\nA1: 1 0",c.world_text(6).split("Columns: B0 B1.\n")[1])
        self.assertEqual("A0: 1 0\nA1: 0 1",c.world_text(9).split("Columns: B0 B1.\n")[1])
        for bad in (True,0,16,None):
            with self.assertRaises(ValueError):
                c.world_text(bad)
        self.assertIn("both R(Ai,Bj) and R(Bj,Ai)",c.world_text(3))
