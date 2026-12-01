"""Conformance vectors and reproducible pilot for the §22E diagnostic."""

from copy import deepcopy
from hashlib import sha256
import unittest

from research.lexgen.run import (ARTIFACTS, HERE, encoded_json, load, observe,
                                  recover_lojban_phrase, replay)
from sfm_avle_ref.lexgen import evaluate, load_design
from sfm_avle_ref.decoder_trial import parse_json


def attempt(state, message=None):
    return {"state": state, "message": message, "decoded": None, "segmentation": "NOT_RUN"}


class LexgenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = load()
        cls.observed = observe(cls.design)

    def setUp(self):
        self.observations = deepcopy(self.observed)
        self.trials = self.observations["candidates"]["lojban-phrase"]["attempts"]

    def score(self, design=None):
        return evaluate(design or self.design, self.observations)["candidates"]["lojban-phrase"]

    def rebuild_design(self, **patches):
        contents = {name: parse_json((HERE / f"{name}.json").read_bytes()) for name in ARTIFACTS}
        for name, patch in patches.items():
            patch(contents[name])
        reviewed_assets = [encoded_json(contents[name]) if name in patches
                           else (HERE / f"{name}.json").read_bytes() for name in ARTIFACTS[1:]]
        for name, raw in zip(ARTIFACTS[1:], reviewed_assets, strict=True):
            contents["contract"][f"{name}_sha256"] = sha256(raw).hexdigest()
        contract = encoded_json(contents["contract"])
        digest = sha256(contract).hexdigest()
        self.observations["contract_sha256"] = digest
        return load_design(contract, *reviewed_assets, digest)

    def assert_measure(self, measure, kind, unit, state, numerator, denominator, value):
        self.assertEqual(measure, {"kind": kind, "unit": unit, "state": state, "numerator": numerator,
                                   "denominator": denominator, "value": value})

    def test_frozen_pilot(self):
        results = replay(self.design, self.observations)
        self.assertEqual(encoded_json(results), (HERE / "results.json").read_bytes())
        for candidate in results["candidates"].values():
            self.assertEqual(candidate["cells"]["all"]["coverage"]["numerator"], 10)
            self.assertEqual(candidate["cells"]["all"]["coverage"]["denominator"], 10)
        self.assertEqual(results["gold_identifiability"]["cells"], 2560)
        self.assertEqual(len(results["lojban_syntax_evidence"]["rows"]), 10)
        self.assertEqual(results["pareto"]["all"]["compositional"]["front"], ["tavi-word"])

    def test_synonym_and_productive_class_deduplication(self):
        def synonym_item(benchmark):
            benchmark["items"]["n6"] = deepcopy(benchmark["items"]["n1"])

        design = self.rebuild_design(benchmark=synonym_item,
                                     gold=lambda gold: gold["items"].update(n6=gold["items"]["n1"]))
        for observation in self.observations["candidates"].values():
            observation["attempts"]["n6"] = deepcopy(observation["attempts"]["n1"])
        row = self.trials["n6"]
        first, second = row["message"][3:].split(" gi ")
        row["message"] = f"ge {second} gi {first}"
        row["decoded"] = recover_lojban_phrase(row["message"], design["shared"])
        result = self.score(design)
        self.assertEqual(result["rows"]["n6"]["outcome"], "SUCCESS")
        self.assertEqual(result["collision_groups"], [])
        self.assertEqual(result["cells"]["novel-combination"]["coverage"]["denominator"], 6)
        self.assertEqual(result["cells"]["novel-combination"]["productive_yield"]["value"], 5)

    def reexpress_known(self, pairs, missing_gold=None):
        def restage(benchmark):
            for novel, known in pairs.items():
                benchmark["items"][novel] = {**benchmark["items"][known], "stratum": "novel-combination"}

        def revise_gold(gold):
            for novel, known in pairs.items():
                gold["items"][novel] = gold["items"][known]
            if missing_gold is not None:
                del gold["items"][missing_gold]

        design = self.rebuild_design(benchmark=restage, gold=revise_gold)
        for observation in self.observations["candidates"].values():
            for novel, known in pairs.items():
                observation["attempts"][novel] = deepcopy(observation["attempts"][known])
        return design

    def test_known_concept_reexpression_is_not_novel_yield(self):
        design = self.reexpress_known({"n1": "k1"})
        trial = self.trials["n1"]
        first, second = trial["message"][3:].split(" gi ")
        trial["message"] = f"ge {second} gi {first}"
        trial["decoded"] = recover_lojban_phrase(trial["message"], design["shared"])
        result = evaluate(design, self.observations)
        candidate = result["candidates"]["lojban-phrase"]
        self.assertEqual(candidate["rows"]["n1"]["outcome"], "SUCCESS")
        self.assertFalse(candidate["rows"]["n1"]["novel_meaning_target"])
        self.assertEqual(result["concept_novelty"]["known_overlap_items"], ["n1"])
        cell = candidate["cells"]["novel-combination"]
        self.assertEqual(cell["coverage"]["denominator"], 5)
        self.assertEqual(cell["coverage"]["numerator"], 5)
        self.assert_measure(cell["productive_yield"], "count", "meaning-class", "OK", 4, 4, 4)

    def test_all_reexpressed_known_concepts_leave_novel_domain_empty(self):
        design = self.reexpress_known(self.design["benchmark"]["matched_known"])
        result = evaluate(design, self.observations)
        cell = result["candidates"]["lojban-phrase"]["cells"]["novel-combination"]
        self.assertEqual(cell["coverage"]["value"], 1)
        self.assert_measure(cell["productive_yield"], "count", "meaning-class", "EMPTY_DOMAIN", None, 0, None)
        self.assertNotIn("productive_yield", result["pareto"]["all"]["compositional"]["axes"])

    def assert_unverified_novelty(self, result):
        for group in ("all", "novel-combination"):
            cell = result["candidates"]["lojban-phrase"]["cells"][group]
            self.assert_measure(cell["productive_yield"], "count", "meaning-class",
                                "GOLD_MISSING", None, None, None)
            comparison = result["pareto"][group]["compositional"]
            self.assertIn("productive_yield", comparison["axes"])
            self.assertEqual(comparison["front"], [])
            self.assertEqual(comparison["excluded"]["lojban-phrase"], "GOLD_MISSING")

    def test_partial_known_overlap_requires_gold_for_the_reexpression(self):
        design = self.reexpress_known({"n1": "k1"}, missing_gold="n1")
        self.assert_unverified_novelty(evaluate(design, self.observations))

    def test_all_known_overlap_requires_gold_for_the_reexpression(self):
        design = self.reexpress_known(self.design["benchmark"]["matched_known"], missing_gold="n1")
        self.assert_unverified_novelty(evaluate(design, self.observations))

    def test_all_known_overlap_requires_complete_baseline_gold(self):
        design = self.reexpress_known(self.design["benchmark"]["matched_known"], missing_gold="k1")
        result = evaluate(design, self.observations)
        self.assert_unverified_novelty(result)
        cells = result["candidates"]["lojban-phrase"]["cells"]
        self.assertEqual(cells["novel-combination"]["coverage"]["value"], 1)
        self.assertEqual(cells["novel-combination"]["utf8_bytes"]["mean"]["state"], "OK")
        self.assert_measure(cells["novel-structure"]["productive_yield"],
                            "count", "meaning-class", "EMPTY_DOMAIN", None, 0, None)
        self.assertNotIn("productive_yield", result["pareto"]["novel-structure"]["compositional"]["axes"])

    def test_homonym_within_and_across_contexts(self):
        self.trials["k2"]["message"] = self.trials["k1"]["message"]
        result = self.score()
        self.assertEqual(result["collision_groups"][0]["item_ids"], ["k1", "k2"])
        self.assertEqual(result["rows"]["k1"]["outcome"], "CONTEXT_COLLISION")
        self.assertEqual(result["rows"]["k2"]["outcome"], "CONTEXT_COLLISION")
        self.assertEqual(result["cells"]["known"]["context_collision_items"]["value"], 0.4)

        def vary_context(benchmark):
            benchmark["contexts"]["other"] = "Second visibly distinct context."
            benchmark["items"]["k2"]["context"] = "other"

        result = self.score(self.rebuild_design(benchmark=vary_context))
        self.assertEqual(result["collision_groups"], [])
        self.assertEqual(result["rows"]["k2"]["outcome"], "SUCCESS")

    def test_partial_failures_keep_the_full_denominator(self):
        self.trials["k1"] = attempt("INVALID_FORM", "ge !")
        self.trials["k2"] = attempt("DECODE_FAILURE", "ge ti xamgu gi ti xlali")
        self.trials["k3"] = attempt("NO_OUTPUT")
        self.trials["k4"] = attempt("UNSUPPORTED")
        self.trials["n1"] = attempt("AMBIGUOUS", "ti cukla")
        result = self.score()
        cell = result["cells"]["all"]
        self.assertEqual(cell["coverage"], {"kind": "rate", "unit": "1", "state": "OK",
                                           "numerator": 5, "denominator": 10, "value": 0.5})
        self.assertEqual(cell["generation"]["numerator"], 7)
        self.assertEqual(cell["recoverability_given_generation"]["denominator"], 7)
        self.assert_measure(cell["utf8_bytes"]["mean"], "mean", "utf8-byte", "PARTIAL_FIDELITY", None, 10, None)
        self.assert_measure(cell["utf8_bytes"]["max"], "maximum", "utf8-byte", "PARTIAL_FIDELITY", None, 10, None)
        self.assertEqual(cell["utf8_bytes"]["attempted_total"]["denominator"], 8)
        self.assertEqual(cell["utf8_bytes"]["attempted_total"]["state"], "OK")
        self.assertEqual(result["rows"]["k2"]["outcome"], "DECODE_FAILURE")
        self.assertEqual(result["rows"]["n1"]["outcome"], "AMBIGUOUS")

    def test_over_budget_counts_utf8_bytes(self):
        self.trials["k1"]["message"] = "あ" * 43
        result = self.score()
        self.assertEqual(result["rows"]["k1"]["outcome"], "OVER_BUDGET")
        self.assertEqual(result["rows"]["k1"]["utf8_bytes"], 129)
        self.assertEqual(result["cells"]["all"]["coverage"]["denominator"], 10)

    def test_polarity_structure_and_argument_scores_are_independent(self):
        row = self.trials["k1"]
        row["message"] = row["message"].replace(" na ", " ")
        row["decoded"] = recover_lojban_phrase(row["message"], self.design["shared"])
        self.trials["k2"]["decoded"]["arguments"]["binding"] = "swapped-object"
        self.trials["k3"]["decoded"]["arguments"]["scope"] = "unregistered-scope"
        self.trials["k4"]["decoded"]["structure"] = {"equivalent_external_form": True}
        result = self.score()
        self.assertEqual(result["rows"]["k1"]["outcome"], "MEANING_MISMATCH")
        self.assertEqual(result["rows"]["k2"]["outcome"], "ARGUMENT_MISMATCH")
        self.assertEqual(result["rows"]["k3"]["outcome"], "ARGUMENT_MISMATCH")
        self.assertEqual(result["rows"]["k4"]["outcome"], "SUCCESS")
        self.assertFalse(result["rows"]["k4"]["structure_match"])
        cell = result["cells"]["known"]
        self.assertEqual(cell["argument_slots"]["numerator"], 19)
        self.assertEqual(cell["argument_slots"]["denominator"], 20)
        self.assertEqual(cell["argument_exact"]["numerator"], 3)
        self.assertEqual(cell["composition_extension"]["numerator"], 4)
        self.assertEqual(cell["composition_structure"]["numerator"], 3)

    def test_empty_missing_untested_and_observed_zero(self):
        empty = self.score()["cells"]["novel-structure"]
        self.assertEqual(empty["coverage"]["state"], "EMPTY_DOMAIN")
        self.assert_measure(empty["productive_yield"], "count", "meaning-class", "EMPTY_DOMAIN", None, 0, None)
        self.assert_measure(empty["utf8_bytes"]["attempted_total"], "total", "utf8-byte", "EMPTY_DOMAIN", None, 0, None)
        for key in self.trials:
            self.trials[key] = attempt("NOT_RUN")
        untested = self.score()["cells"]["all"]
        self.assertEqual(untested["coverage"]["state"], "NOT_RUN")
        self.assert_measure(untested["productive_yield"], "count", "meaning-class", "NOT_RUN", None, 5, None)
        self.assert_measure(untested["utf8_bytes"]["mean"], "mean", "utf8-byte", "NOT_RUN", None, 10, None)
        self.assert_measure(untested["utf8_bytes"]["attempted_total"], "total", "utf8-byte", "NOT_RUN", None, None, None)
        self.trials["n1"] = attempt("NO_OUTPUT")
        partial = self.score()["cells"]["all"]
        self.assertEqual(partial["coverage"]["state"], "INCOMPLETE")
        self.assert_measure(partial["productive_yield"], "count", "meaning-class", "INCOMPLETE", None, 5, None)
        for key in self.trials:
            self.trials[key] = attempt("NO_OUTPUT")
        cell = self.score()["cells"]["all"]
        self.assertEqual(cell["coverage"]["value"], 0)
        self.assert_measure(cell["recoverability_given_generation"], "rate", "1", "ZERO_DENOMINATOR", None, 0, None)
        self.assert_measure(cell["productive_yield"], "count", "meaning-class", "OK", 0, 5, 0)
        self.assert_measure(cell["utf8_bytes"]["attempted_total"], "total", "utf8-byte", "OK", 0, 0, 0)
        self.assert_measure(cell["utf8_bytes"]["attempted_max"], "maximum", "utf8-byte", "ZERO_DENOMINATOR", None, 0, None)

        design = self.rebuild_design(gold=lambda gold: gold["items"].pop("k1"))
        cell = self.score(design)["cells"]["all"]
        self.assertEqual(cell["coverage"]["state"], "GOLD_MISSING")
        self.assertEqual(cell["coverage"]["denominator"], 10)
        self.assertIsNone(cell["coverage"]["value"])
        self.assert_measure(cell["productive_yield"], "count", "meaning-class", "GOLD_MISSING", None, None, None)

    def test_measurement_types_and_acquisition_state(self):
        results = evaluate(self.design, self.observations)
        cells = results["candidates"]["lojban-phrase"]["cells"]
        full = cells["all"]
        self.assert_measure(full["productive_yield"], "count", "meaning-class", "OK", 5, 5, 5)
        self.assert_measure(cells["known"]["productive_yield"],
                            "count", "meaning-class", "NOT_APPLICABLE", None, None, None)
        cost = full["utf8_bytes"]
        self.assert_measure(cost["attempted_total"], "total", "utf8-byte", "OK", 272, 10, 272)
        self.assert_measure(cost["attempted_max"], "maximum", "utf8-byte", "OK", 29, 10, 29)
        self.assert_measure(cost["mean"], "mean", "utf8-byte", "OK", 272, 10, 27.2)
        self.assert_measure(cost["max"], "maximum", "utf8-byte", "OK", 29, 10, 29)
        for phase, unit in {"learning_time": "second", "learning_trials": "trial", "definition_cost": "utf8-byte",
                            "repair_cost": "utf8-byte", "reuse_cost": "utf8-byte"}.items():
            self.assert_measure(results["acquisition_and_reuse"][phase],
                                "total", unit, "NOT_RUN", None, None, None)

    def test_code_control_is_ineligible_for_composition(self):
        results = evaluate(self.design, self.observations)
        cell = results["candidates"]["tavi-code"]["cells"]["all"]
        self.assertEqual(cell["coverage"]["value"], 1)
        for key in ("composition_structure", "composition_extension", "productive_yield"):
            self.assertEqual(cell[key]["state"], "NOT_APPLICABLE")
            self.assertIsNone(cell[key]["value"])
        self.assert_measure(cell["productive_yield"],
                            "count", "meaning-class", "NOT_APPLICABLE", None, None, None)
        groups = results["pareto"]["all"]
        self.assertNotIn("tavi-code", groups["compositional"]["eligible"])
        self.assertNotIn("productive_yield", groups["code-control"]["axes"])

    def test_invalid_or_leaked_observations_are_rejected(self):
        candidate = self.observations["candidates"]["lojban-phrase"]
        candidate["receiver_inputs"] = ["message", "context", "item_id"]
        with self.assertRaisesRegex(ValueError, "undeclared receiver access"):
            self.score()
        candidate["receiver_inputs"] = ["message", "context"]
        candidate["shared_sha256"] = "late dictionary"
        with self.assertRaisesRegex(ValueError, "undeclared shared material"):
            self.score()
        candidate["shared_sha256"] = self.design["contract"]["shared_sha256"]
        self.trials["k1"]["decoded"]["signature"] = "0"
        with self.assertRaisesRegex(ValueError, "expected 256 binary world answers"):
            self.score()
        del self.trials["k1"]
        with self.assertRaisesRegex(ValueError, "unexpected or missing fields"):
            self.score()

    def test_contract_digest_is_required(self):
        artifacts = [(HERE / f"{name}.json").read_bytes() for name in ARTIFACTS]
        with self.assertRaisesRegex(ValueError, "contract: SHA-256 mismatch"):
            load_design(*artifacts, "0" * 64)

    def test_forged_equivalence_classes_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "disagree with registered meaning classes"):
            self.rebuild_design(gold=lambda gold: gold["items"].update(k2=gold["items"]["k1"]))


if __name__ == "__main__":
    unittest.main()
