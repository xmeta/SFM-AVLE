from graphlib import CycleError
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from research.tavi.concepts.wordnet_audit import audit


class Hierarchy(unittest.TestCase):
    def test_shortest_path_and_invalid_graphs(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "data.noun"
            rows = (
                "  header\n"
                "00000001 03 n 01 One 0 000 | root\n"
                "00000002 03 n 01 one 1 001 @ 00000001 n 0000\n"
                "00000003 03 n 01 leaf 0 001 @i 00000002 n 0000\n"
                "00000004 03 n 01 both 0 002 @ 00000001 n 0000 @ 00000003 n 0000\n"
            )
            path.write_text(rows, encoding="ascii")
            result = audit(path, "n")
            self.assertEqual(result["depth_counts"], {0: 1, 1: 2, 2: 1})
            self.assertEqual(result["multiple_parents"], 1)
            self.assertEqual(result["shared_top_labels"], ["one"])
            self.assertEqual([c["offset"] for c in result["candidates"]],
                             ["00000001", "00000002", "00000004"])
            for target, error in (("00000000 n", ValueError), ("00000001 v", ValueError),
                                  ("00000003 n", CycleError)):
                path.write_text(rows.replace("@i 00000002 n", "@i " + target), encoding="ascii")
                with self.assertRaises(error):
                    audit(path, "n")
