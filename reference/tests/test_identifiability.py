import json
import unittest
from pathlib import Path
from sfm_avle_ref import identifiability as ident, paired_scope_choice as choice

ROOT = Path(__file__).resolve().parents[1]


class DesignTests(unittest.TestCase):
    def test_published_examples_match_source_gold_and_table(self):
        for mode, expected in ((choice.TRUTH, (4, 0, 48, 32)), (choice.CONTRAST, (16, 2, 80, 64))):
            raw = (ROOT / "examples" / f"ident-{mode.lower()}.json").read_bytes()
            plan = json.loads(raw)
            result = ident.audit(raw)
            self.assertEqual(expected, tuple(result[k] for k in (
                "distinct_signatures", "minimum_distance", "form_only_correct", "condition_only_correct")))
            census, cases = choice.frozen(mode)
            self.assertEqual([i["id"] for i in census["items"]], [r["id"] for r in plan["forms"]])
            for row in plan["forms"]:
                subset = [(c, g) for c, g in cases if c["item_id"] == row["id"]
                          and c["language"] == "en" and c["variant"] == "base"]
                self.assertEqual(row["answers"], [g["truth"] for _, g in subset])
                self.assertEqual(plan["condition_ids"], [str(c.get("world_id", c.get("world_mask"))) for c, _ in subset])
            self.assertEqual(result, ident.audit(raw, result["design_sha256"]))
            with self.assertRaisesRegex(ValueError, "digest"):
                ident.audit(raw + b" ", result["design_sha256"])

    def test_partial_collisions_and_multiclass(self):
        plan = {"protocol_id": ident.PROTOCOL, "design_id": "example", "condition_ids": ["w"],
                "forms": [{"id": str(i), "answers": [v]} for i, v in enumerate("aabc")]}
        result = ident.audit(json.dumps(plan).encode())
        self.assertEqual([["0", "1"]], result["collision_groups"])
        self.assertEqual(0.75, result["exact_identification_ceiling"])
        self.assertEqual(2, result["condition_only_correct"])
        for changes in ({"condition_ids": []}, {"condition_ids": ["w", "w"]}, {"forms": []},
                        {"forms": plan["forms"] * 2}, {"condition_ids": ["w", "v"]}):
            with self.assertRaises(ValueError):
                ident.audit(json.dumps({**plan, **changes}).encode())
