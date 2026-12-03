import json
import unittest

from research.lojban_tavi import local_world_pilot as p


class LocalWorldPilotTest(unittest.TestCase):
    def test_plan(self):
        v = p.build()
        self.assertEqual(len(v["requests"]), 9)
        self.assertEqual(len(v["cells"]), 8)
        self.assertEqual(len(v["pairs"]), 4)
        for r in v["requests"]:
            self.assertEqual(p.digest(p.encoded(r["wire"])), r["wire_sha256"])
            self.assertEqual(set(r["wire"]["messages"][0]), {"role", "content"})
            self.assertEqual(r["wire"]["messages"][0]["role"], "user")
            self.assertNotIn("scope-00", r["wire"]["messages"][0]["content"])
            self.assertIn("Direction xy means agent from A", r["wire"]["messages"][0]["content"])
            self.assertIn("Scope xy means universal A outermost", r["wire"]["messages"][0]["content"])

    def test_response_and_missing(self):
        plan = p.build()
        gold = "".join(c["gold"] for c in plan["cells"])
        def raw(content, finish="stop"):
            return p.encoded({"model": "sfm-qwen25-3b-q4km",
                "choices": [{"message": {"role": "assistant", "content": content}, "finish_reason": finish}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 3, "total_tokens": 13}})
        valid = p.score_response(raw(gold), "sfm-qwen25-3b-q4km", plan["cells"], plan["pairs"])
        self.assertEqual(valid["correct"], 8)
        self.assertTrue(all(valid["pair_both_correct"].values()))
        for invalid in ("T F T F T F T F", gold+" explanation"):
            self.assertEqual(p.score_response(raw(invalid), "sfm-qwen25-3b-q4km", plan["cells"], plan["pairs"])["correct"], 0)
        self.assertFalse(p.score_response(raw(gold, "length"), "sfm-qwen25-3b-q4km", plan["cells"], plan["pairs"])["format_valid"])
        self.assertEqual(p.summarize(plan, {})["frontier_status"], "INCOMPLETE")
        report = p.summarize(plan, {r["arm"]: raw(gold) for r in plan["requests"]})
        self.assertEqual(report["frontier_status"], "COMPUTED")
        self.assertEqual(report["fidelity_constrained_front"], ["scope-2"])


if __name__ == "__main__":
    unittest.main()
