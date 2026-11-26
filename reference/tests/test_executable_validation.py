import copy
import json
import unittest

from validation.executable.language import Language
from validation.executable.run import PLAN, assess, run, score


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
