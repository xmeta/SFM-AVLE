"""Synthetic controls. No language or participant is scored here."""
import unittest
from reference.daily_score import DOMAINS, score


def panel(costs=(2, 6), weights=(0.9, 0.1)):
    return [(d, d, (weights + (0,)*6)[i], 10, d == "safety", [True],
             [(True, (costs + (4,)*6)[i], False)]) for i, d in enumerate(DOMAINS)]


def run(items):
    return score(items, u=0.8, v=0.8, r=0, budget=4)


class DailyScore(unittest.TestCase):
    def test_frequency_repair_and_swap(self):
        for costs, target in [((2, 6), 2.4), ((6, 2), 5.6), ((2, 2), 2), ((6, 6), 6)]:
            row = run(panel(costs))
            self.assertAlmostEqual(row["L"], target)
            self.assertAlmostEqual(row["Q"], 100*2**(-target/4))
        self.assertAlmostEqual(run(panel(weights=(0.1, 0.9)))["L"], 5.6)
        self.assertEqual(run(panel((4, 4)))["Q"], 50)

    def test_refusal_and_rare_failure(self):
        rows = panel()
        rows[-1][-1][:] = [(True, 1, False)] * 9 + [(False, 0, True)]
        result = run(rows)
        self.assertAlmostEqual(result["R"], 0.1)
        self.assertIsNone(result["Q"])
        self.assertEqual(result["state"], "INELIGIBLE")
        for row in rows:
            row[-1][:] = [(False, 0, False)]
        self.assertEqual(run(rows)["L"], 10)
        self.assertEqual(run(rows)["S"], 0)

    def test_equal_scene_weights(self):
        rows = panel()
        rows.append(("extra", "work", 0, 10, False, [False]*25, [(True, 2, False)]))
        self.assertEqual(run(rows)["B"], 15/16)
        self.assertIsNone(run(rows)["Q"])

    def test_incomplete_and_invalid(self):
        for rows in (panel()[:-1], panel(weights=(1, 1)), panel(weights=(float("nan"), 0)),
                     panel() + panel(), panel((11, 2)), panel((0, 2))):
            with self.assertRaises(ValueError):
                run(rows)
