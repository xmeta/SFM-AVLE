from collections import Counter
import unittest

from research.tavi import common_panel as panel


class CommonPanel(unittest.TestCase):
    def test_results(self):
        rows = panel.report()
        for name, length, rejected in (("number", 11688, 198856), ("checked", 14352, 301392)):
            groups = [rows[name + "/" + k] for k in ("literal", "arithmetic", "comparison", "count")]
            self.assertEqual([g["recovered"] for g in groups], [16, 1008, 1536, 104])
            total = sum(groups, Counter())
            self.assertEqual(total["syllables"], length)
            self.assertEqual(total["mutations"], length * 21)
            self.assertEqual(total["rejected"], rejected)
            self.assertEqual(total["silent_tree_change"], 46592 if name == "number" else 0)
            self.assertEqual(total["silent_answer_change"], 31330 if name == "number" else 0)
        for key, row in rows.items():
            if key.startswith("scope/"):
                self.assertEqual(row["recovered"], 72)
            if key.startswith("shared/"):
                self.assertEqual(row["recovered"], 162)
            if key not in ("shared/number",) and not key.startswith("number/"):
                self.assertEqual(row["mutations"], row["rejected"])
