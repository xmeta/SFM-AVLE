from unittest import TestCase

from sfm_avle_ref import paired_scope_world_score as s
from sfm_avle_ref import paired_choice as old
from sfm_avle_ref import local_decoder as local


class WorldPanelScoreTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.value=s.design.build()
        cls.raw=s.plan.encoded(cls.value)
        cls.pin=s.plan.digest(cls.raw)

    def responses(self,select):
        result={}
        for row in self.value["rows"]:
            answer=select(row)
            mapping=row["option_mapping"]["truth"]
            probs={key:(0.5 if answer is None else float(val==answer))
                   for key,val in mapping.items()}
            # Ties use a valid server choice; the scoring core resolves ties to None.
            key=next(k for k,v in mapping.items() if v==answer) if answer is not None else next(iter(mapping))
            result[row["case_id"]]=local.json_bytes({
                "model":old.MODEL_ECHO,"provider":old.PROVIDER,
                "answers":{"truth":{"type":"choice","choice":key,"probabilities":probs}},
                "usage":{"input_tokens":100,"output_tokens":1,"cost":0,"is_byok":False}})
        return result

    def score(self,select):
        return s.summarize(self.raw,self.pin,self.responses(select))

    def test_oracle_baselines_and_perfect_responses(self):
        x=self.score(lambda row:row["gold"]["truth"])
        base=x["baselines"]
        self.assertEqual(base["fixed_truth_best_correct"],32)
        self.assertEqual(base["world_ignoring_formula_majority_correct"],44)
        for axis in ("predicate","direction","scope"):
            self.assertEqual(base["axis_oracles"][axis]["ignoring_axis_best_correct"],56)
            self.assertEqual(base["axis_oracles"][axis]["reversing_axis_correct"],48)
        self.assertEqual(base["axis_oracles"]["negation"]["ignoring_axis_best_correct"],32)
        self.assertEqual(base["axis_oracles"]["negation"]["reversing_axis_correct"],0)
        self.assertTrue(x["all_arms_ceiling_near"])
        for arm in x["arms"].values():
            self.assertEqual(arm["overall"]["exact_cases"],64)
            self.assertEqual(arm["complete_truth_signatures"],16)
            self.assertEqual(arm["constant_world_response_signatures"],2)
            self.assertEqual(arm["same_formula_world_pairs"]["flip"]["n_pairs"],48)
            self.assertEqual(arm["same_formula_world_pairs"]["flip"]["both_endpoints_correct"],48)
            for d in arm["axis_pairs"].values():
                self.assertEqual(d["expected_relation_correct"],d["n_pairs"])
        self.assertEqual(len(x["matched_contrasts"]),6)
        self.assertTrue(all(d["both_correct"]==64 for d in x["matched_contrasts"]))

    def test_world_ignoring_strategy(self):
        def majority(row):
            truth=self.value["signatures"][row["item_id"]]
            return "true" if truth.count("true")>=2 else "false"
        x=self.score(majority)
        self.assertFalse(x["all_arms_ceiling_near"])
        for arm in x["arms"].values():
            self.assertEqual(arm["overall"]["exact_cases"],44)
            self.assertEqual(arm["complete_truth_signatures"],2)
            self.assertEqual(arm["constant_world_response_signatures"],16)
            self.assertEqual(arm["same_formula_world_pairs"]["flip"]["expected_relation_correct"],0)
            self.assertTrue(arm["at_or_below_world_ignoring_baseline"])

    def test_axis_reversal_and_matched_contrasts(self):
        def reversed_predicate(row):
            if row["language"]=="mini" and row["world"]=="w05":
                return "false" if row["gold"]["truth"]=="true" else "true"
            return row["gold"]["truth"]
        x=self.score(reversed_predicate)
        arm=x["arms"]["mini"]
        self.assertEqual(arm["overall"]["exact_cases"],48)
        self.assertEqual(arm["world_strata"]["w05"]["exact_cases"],0)
        self.assertEqual(arm["axis_pairs"]["predicate_flip"]["both_endpoints_correct"],0)
        self.assertEqual(arm["axis_pairs"]["predicate_flip"]["expected_relation_correct"],8)
        pair=next(p for p in x["matched_contrasts"] if (p["a"],p["b"])==("en","mini"))
        self.assertEqual((pair["both_correct"],pair["a_only_correct"],pair["b_only_correct"],pair["neither_correct"]),(48,16,0,0))

    def test_ties_and_complete_census_required(self):
        x=self.score(lambda row:None)
        for arm in x["arms"].values():
            self.assertEqual(arm["overall"]["exact_cases"],0)
            self.assertEqual(arm["overall"]["per_question"]["truth"]["ties"],64)
            self.assertEqual(arm["overall"]["mean_question_brier"],0.5)
            self.assertEqual(arm["constant_world_response_signatures"],0)
            self.assertEqual(arm["axis_pairs"]["predicate_flip"]["both_decided"],0)
        responses=self.responses(lambda row:row["gold"]["truth"])
        k=next(iter(responses))
        with self.assertRaises(ValueError):
            s.summarize(self.raw,"0"*64,responses)
        raw=responses.pop(k)
        with self.assertRaises(ValueError):
            s.summarize(self.raw,self.pin,responses)
        responses[k]=raw.decode()
        with self.assertRaises(ValueError):
            s.summarize(self.raw,self.pin,responses)
