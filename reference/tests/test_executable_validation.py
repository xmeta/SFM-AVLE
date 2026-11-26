import copy
import json
import unittest
import hashlib
import tempfile
from pathlib import Path

from validation.executable.language import Language
from validation.executable.run import (PLAN, REGISTERED_PLAN_COMMIT, REGISTERED_PLAN_SHA256,
                                       assess, load_plan, run, score)


class ExecutableValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = run()
        cls.plan = json.loads(PLAN.read_text())

    def test_language_interventions(self):
        base = Language()
        self.assertEqual(1, len(base.parse("give a b")))
        self.assertEqual(2, len(Language("ambiguity").parse("give a b")))
        self.assertIsNone(Language("ambiguity").decode("give a b"))
        self.assertEqual([], base.parse("give a a"))
        padded = Language("padding")
        self.assertEqual([], padded.parse("give a b"))
        self.assertEqual(base.decode("give a b"), padded.decode(padded.encode("give", "a", "b")))
        self.assertEqual([], base.interpret('quote "emit a"')["events"])
        self.assertEqual([("emit", "a")], Language("boundary").interpret('quote "emit a"')["events"])
        self.assertEqual([("emit", "a")], base.interpret("emit a")["events"])

    def test_census_and_boundary(self):
        report = self.report
        self.assertTrue(report["overall_pass"])
        self.assertEqual("CVL-2-CANDIDATE-NOT-AWARDED", report["evidence_claim"])
        self.assertEqual("NONE", report["certification_effect"])
        for m in report["measurements"].values():
            self.assertEqual({"valid": 24, "invalid_template_occurrences": 96, "boundary": 8}, m["counts"])
        self.assertEqual(report, run())

    def test_actual_observations_and_missing(self):
        raw = copy.deepcopy(self.report["raw_observations"]["baseline"])
        raw["positive"][0]["equivalent"] = False
        self.assertAlmostEqual(23/24, score(raw, self.plan)["scores"]["F3"])
        raw["positive"].pop()
        with self.assertRaisesRegex(ValueError, "finite census"):
            score(raw, self.plan)

    def test_failed_intervention(self):
        m = copy.deepcopy(self.report["measurements"])
        m["ambiguity"] = copy.deepcopy(m["baseline"])
        self.assertFalse(assess(self.plan, m)[0]["pass"])
        self.assertEqual("UNDEFINED-NO-TARGET-EFFECT", assess(self.plan, m)[0]["leakage_status"])
        m["boundary"]["command_control"]["list"] = 0
        self.assertFalse(assess(self.plan, m)[2]["pass"])

    def test_frozen_plan_bytes_and_mutations(self):
        plan, digest = load_plan()
        self.assertEqual(REGISTERED_PLAN_SHA256, hashlib.sha256(PLAN.read_bytes()).hexdigest())
        self.assertEqual(digest, REGISTERED_PLAN_SHA256)
        self.assertEqual(REGISTERED_PLAN_COMMIT, self.report["registered_plan_commit"])
        mutations = [
            lambda p: p.update(interventions=[]),
            lambda p: p["interventions"].pop(),
            lambda p: p["interventions"].append(copy.deepcopy(p["interventions"][0])),
            lambda p: p["interventions"][0]["target"].pop("F1"),
            lambda p: p["interventions"][1]["negative_controls"].pop(),
            lambda p: p["interventions"][0]["target"].update(F1="up"),
            lambda p: p["thresholds"].update(delta_target=0),
            lambda p: p["thresholds"].update(delta_eq=1),
            lambda p: p["thresholds"].update(lambda_leak=1),
            lambda p: p["population"]["invalid_templates"].pop(),
            lambda p: p.update(suite_id="EXEC-MINI/2.0.0"),
            lambda p: p.update(schema="unknown"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            path.write_bytes(PLAN.read_bytes())
            self.assertTrue(run(path)["overall_pass"])
            path.write_bytes(PLAN.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                run(path)
            for i, mutate in enumerate(mutations):
                changed = copy.deepcopy(plan)
                mutate(changed)
                with self.subTest(mutation=i):
                    path.write_text(json.dumps(changed), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "digest mismatch"):
                        run(path)
                    with self.assertRaisesRegex(ValueError, "frozen registered plan"):
                        assess(changed, self.report["measurements"])

    def test_scope_and_provenance(self):
        report = self.report
        scope = report["evidence_scope"]
        self.assertEqual(report["plan_sha256"], report["registered_plan_sha256"])
        self.assertEqual("exact-recovery-rate", scope["metric_scope"]["F3"]["statistic"])
        self.assertEqual(scope["metric_scope"]["F3"]["statistic"], scope["metric_scope"]["C1"]["statistic"])
        self.assertIn("excludes quote/list/emit", scope["metric_scope"]["F1"]["subspace"])
        effects = scope["dependent_effects"]["ambiguity"]
        self.assertEqual({"C1": "down", "C3_ONE": "down"}, effects["expected_dependent_not_targets_or_controls"])
        self.assertFalse(effects["count_as_independent_evidence"])
        self.assertIn("C3", scope["unmeasured_full_metrics"])
        self.assertIn("H", scope["unmeasured_domains"])
        self.assertTrue(report["execution"]["python_version"])
        self.assertEqual(64, len(report["reference_source_sha256"]))
        self.assertEqual(["ambiguity", "padding", "boundary"], [x["id"] for x in report["interventions"]])
