"""Check all 3,888 joins against coordinate sets and cardinality thresholds."""

import unittest
from collections import Counter
from itertools import product
from operator import and_, or_


def project(points, axis, threshold):
    counts = Counter(point[axis] for point in points)
    return {key for key, count in counts.items() if count >= threshold}


class ScopeJoinSemantics(unittest.TestCase):
    def test_all_joins(self):
        from research.tavi.concepts import join, scope

        values = {"Y": True, "N": False, "?": None}
        for records in (
            ("YYY NY? ?NN Y?N", "YNN N?? ?NY YNY", "NN? N?Y ?NY ?N?"),
            ("Y?N N?N", "YY? YNN", "NY? ??Y", "NYY NYY"),
        ):
            table = [[scope.Cell(*(values[s] for s in token)) for token in row.split()]
                     for row in records]
            shape = len(table), len(table[0])
            matches = {}
            for k, field in enumerate(("reported", "permitted", "feasible")):
                for mode, target in (("yes", True), ("no", False), ("missing", None)):
                    matches[field, mode] = {
                        (r, c) for r, row in enumerate(table)
                        for c, cell in enumerate(row) if cell[k] is target
                    }

            domains = ("rows", "cols")
            for axis, outer, inner in product((0, 1), ("all", "some"), ("all", "some")):
                binders = (outer + "_" + domains[axis], inner + "_" + domains[1-axis])
                required = shape[axis] if outer == "all" else 1
                width = shape[1-axis] if inner == "all" else 1
                groups = {a: project(points, axis, width) for a, points in matches.items()}
                clauses = {a: scope.Clause(*binders, *a) for a in matches}
                for a, b in product(matches, repeat=2):
                    for op, combine in (("and", and_), ("or", or_)):
                        expected = {
                            "separate": combine(len(groups[a]) >= required,
                                                len(groups[b]) >= required),
                            "group": len(combine(groups[a], groups[b])) >= required,
                            "cell": len(project(combine(matches[a], matches[b]),
                                                axis, width)) >= required,
                        }
                        for level, answer in expected.items():
                            expr = join.Join(clauses[a], clauses[b], level, op)
                            text = join.pack(expr)
                            self.assertIs(join.evaluate(text, table), answer, (shape, expr))


if __name__ == "__main__":
    unittest.main()
