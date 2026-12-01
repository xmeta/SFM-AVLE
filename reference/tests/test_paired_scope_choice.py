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
        for mode,n in ((c.STRUCTURE,96),(c.TRUTH,384),(c.CONTRAST,768)):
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
                elif mode==c.CONTRAST:
                    self.assertTrue(payload["state"].endswith(c.panel.world_text(case["world_id"])))
                    self.assertNotIn(case["world_id"], json.dumps(payload))
                    self.assertNotIn("world_mask", case)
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
                elif mode==c.STRUCTURE:
                    self.assertEqual(32,a["overall"]["n_cases"])
                    self.assertEqual(16,a["pair_diagnostics"]["scope_change"]["n_pairs"])
                else:
                    self.assertEqual(c.CONTRAST_PROTOCOL, summary["protocol_id"])
                    self.assertEqual(256,a["overall"]["n_cases"])
                    for axis in ("control", "predicate", "direction", "scope"):
                        self.assertEqual(64, a["strata"][axis]["n_cases"])
                    for axis in ("predicate", "direction", "scope"):
                        self.assertEqual(32, a["pair_diagnostics"][axis+"_flip"]["n_pairs"])
                        self.assertEqual(96, a["pair_diagnostics"][axis+"_invariance"]["n_pairs"])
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

    def test_gold_from_directed_edges_printed_on_wire(self):
        census, cases = c.frozen(c.CONTRAST)
        items = {item["id"]: item["ast"] for item in census["items"]}
        descriptions = {}
        for case, gold in cases:
            table = case["payload"]["state"].split("agent target sees helps\n")[1]
            self.assertEqual(descriptions.setdefault(case["world_id"], table), table)
            rows = [line.split() for line in table.splitlines()]
            a, b = ("A0", "A1"), ("B0", "B1")
            self.assertEqual({(x, y) for x in a for y in b} | {(y, x) for x in a for y in b},
                             {(agent, target) for agent, target, _, _ in rows})
            self.assertEqual(8, len(rows))
            self.assertEqual(8, sum(int(sees) + int(helps) for _, _, sees, helps in rows))
            predicate, direction, order, negative = c.scope.axes(items[case["item_id"]])
            relation = {(agent, target) for agent, target, sees, helps in rows
                        if (sees if predicate == "see" else helps) == "1"}
            # Direct existential/universal interpretation over the wire's named individuals.
            def holds(x, y):
                return ((x, y) if direction == "xy" else (y, x)) in relation

            if order == "xy":
                truth = all(any(holds(x, y) for y in b) for x in a)
            else:
                truth = any(all(holds(x, y) for x in a) for y in b)
            self.assertEqual(truth != negative, gold["truth"] == "true")
        self.assertEqual(8, len(set(descriptions.values())))

        base = [(case, gold["truth"]) for case, gold in cases
                if case["language"] == "en" and case["variant"] == "base"]
        for world in c.panel.WORLDS:
            self.assertEqual(8, sum(truth == "true" for case, truth in base if case["world_id"] == world))
        for item in census["items"]:
            truths = [truth == "true" for case, truth in base if case["item_id"] == item["id"]]
            self.assertEqual(5, max(sum(truths), len(truths) - sum(truths)))
            self.assertEqual([c.gold_for(c.TRUTH, item["ast"], m)["truth"] == "true" for m in c.MASKS],
                             truths[:4])

    def test_single_axis_misreadings_and_design_bounds(self):
        audit = c.world_design()
        self.assertEqual(4, audit[c.TRUTH]["distinct_truth_signatures"])
        self.assertEqual(0, audit[c.TRUTH]["minimum_hamming_distance"])
        self.assertEqual(16, audit[c.CONTRAST]["distinct_truth_signatures"])
        self.assertEqual(2, audit[c.CONTRAST]["minimum_hamming_distance"])
        census, cases = c.frozen(c.CONTRAST)
        items = {item["id"]: item["ast"] for item in census["items"]}
        for axis in ("predicate", "direction", "scope"):
            flips = audit[c.CONTRAST]["minimal_pair_truth_changes"][axis]
            self.assertEqual({"changed": 16, "total": 64}, flips)
            responses = {}
            for case, _ in cases:
                p, d, s, n = c.scope.axes(items[case["item_id"]])
                if axis == "predicate":
                    p = {"see": "help", "help": "see"}[p]
                elif axis == "direction":
                    d = d[::-1]
                else:
                    s = s[::-1]
                other = c.scope.ast(p, d, s, n)
                wrong = c.gold_for(c.CONTRAST, other, world_id=case["world_id"])
                responses[case["case_id"]] = raw(case, wrong)
            for arm in c.summarize(c.CONTRAST, responses)["arms"].values():
                self.assertEqual(0.75, arm["overall"]["exact_rate"])
                self.assertEqual(0, arm["strata"][axis]["exact_rate"])
                self.assertEqual(1, arm["pair_diagnostics"][axis + "_flip"]["expected_relation_rate"])
                self.assertEqual(0, arm["pair_diagnostics"][axis + "_flip"]["both_endpoints_correct_rate"])
        for axis in ("predicate", "direction"):
            self.assertEqual({"changed": 0, "total": 32}, audit[c.TRUTH]["minimal_pair_truth_changes"][axis])
        self.assertEqual({"changed": 64, "total": 64}, audit[c.CONTRAST]["minimal_pair_truth_changes"]["negation"])

    def test_mode_and_world_ids_are_not_interchangeable(self):
        value = c.scope.ast("see", "yx", "xy", False)
        for mode, kwargs in [(c.TRUTH, {"world_id": "w01"}), (c.STRUCTURE, {"world_id": "w01"}),
                             (c.CONTRAST, {"mask": 3}), (c.CONTRAST, {"world_id": "w99"}),
                             (c.CONTRAST, {"world_id": "w01", "mask": 3})]:
            with self.subTest(mode=mode, kwargs=kwargs):
                with self.assertRaises(ValueError):
                    c.gold_for(mode, value, **kwargs)
                with self.assertRaises(ValueError):
                    c.case_for(mode, "en", "scope-00", "base", "sample", **kwargs)
