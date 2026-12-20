import json
from pathlib import Path
import unittest

from reference.daily_study import audit, unique
from reference.daily_score import score


class DailyStudy(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1] / "fixtures/daily"
        self.plan, self.obs = [json.loads((root / (name + ".json")).read_text(encoding="utf8"),
                                          object_pairs_hook=unique)
                               for name in ("plan", "observations")]
        self.t = self.obs["trials"]

    def test_replay(self):
        rows = [(s["domain"], s["domain"], s["weight"], s["cap"], s["critical"],
                 [self.t[k] for k in s["basic"]],
                 [(self.t[k]["final"], self.t[k]["cost"], self.t[k]["severe"])
                  for k in s["dialogue"]]) for s in self.plan["scenes"]]
        prior = score(rows, u=.8, v=.8, r=.05, budget=4)
        result = audit(self.plan, self.obs)
        for k in ("B", "D", "R", "L", "S", "Q"):
            self.assertAlmostEqual(result[k], prior[k])
        self.assertEqual(result["first"], 7/8)
        self.assertEqual(result["sensitivity"], {"0.5": 50, "1": 50, "2": 50})
        self.assertEqual(result["certification"], "NOT_ISSUED")

    def test_missing_and_refusal(self):
        self.t["health-b"] = {"missing": "withdrawn"}
        result = audit(self.plan, self.obs)
        self.assertEqual((result["B"], result["D"], result["S"], result["L"]), (None, 1, None, 4))
        del self.t["safety-d"]
        result = audit(self.plan, self.obs)
        self.assertEqual(result["state"], "UNDEFINED")
        self.assertEqual(result["missing"]["safety-d"], "unrecorded")
        for k in ("D", "R", "Q", "L"):
            self.assertIsNone(result[k])

    def test_no_response_and_critical_error(self):
        self.t["safety-d"].update(final=False, first=False, severe=True, cost=0)
        result = audit(self.plan, self.obs)
        self.assertAlmostEqual(float(result["L"]), 4.45)
        self.assertEqual(result["R"], 1)
        self.assertEqual(result["state"], "INELIGIBLE")
        self.assertIsNone(result["Q"])

    def test_first_requires_communication(self):
        row = self.t["safety-d"]
        row.update(first=True, final=False, severe=False, cost=0)
        with self.assertRaises(ValueError):
            audit(self.plan, self.obs)
        row.update(first=False)
        silent = audit(self.plan, self.obs)
        row.update(first=True, cost=2)
        spoken = audit(self.plan, self.obs)
        self.assertEqual(spoken["first"] - silent["first"], 1/8)
        self.assertEqual(spoken["D"], silent["D"])
        self.assertEqual(spoken["L"], silent["L"])

    def test_unknown_frequency(self):
        for scene in self.plan["scenes"]:
            scene["weight"] = None
        result = audit(self.plan, self.obs)
        self.assertEqual((result["S"], result["L"], result["Q"]), (100, None, None))

    def test_invalid(self):
        for mutate in (lambda: self.t.update(extra=True),
                       lambda: self.plan["scenes"][1]["basic"].append("people-b"),
                       lambda: self.obs.update(channel="HH"),
                       lambda: self.t["safety-d"].update(severe=True),
                       lambda: self.t["plans-d"].update(cost=float("nan")),
                       lambda: self.plan["scenes"][1].update(weight=None)):
            self.setUp()
            mutate()
            with self.assertRaises(ValueError):
                audit(self.plan, self.obs)
        with self.assertRaises(ValueError):
            json.loads('{"a":1,"a":2}', object_pairs_hook=unique)
