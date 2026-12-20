"""Fresh 3 x 4 transfer cases for Tavi Scope 0.1, derived from SCOPE.md."""

import unittest

# Rows are teams, columns are sites. Y = yes, N = explicit no, ? = absent.
# Reported: one yes per team, and site 4 has no affirmative report.
# Permitted: site 2 is denied to every team. No team is denied every site.
# Feasible: team 3 lacks all records. Every site has a recorded assessment.
RECORDS = (
    ("YNN?", "?YN?", "N?Y?"),
    ("YN?Y", "?NYY", "YN?Y"),
    ("YN?Y", "NYY?", "????"),
)

# For each outer domain (teams first, then sites), the order is
# all/all, all/some, some/all, some/some. Hand-set truth vectors.
EXPECTED = {
    (0, 0): "0101" "0001",
    (0, 1): "0101" "0001",
    (0, 2): "0101" "0011",
    (1, 0): "0101" "0011",
    (1, 1): "0101" "0011",
    (1, 2): "0101" "0001",
    (2, 0): "0001" "0101",
    (2, 1): "0001" "0001",
    (2, 2): "0111" "0101",
}


def wires(index, field, state):
    # Independent transcription of the two wire tables.
    long = "ka ti pa mi na si ra fi".split()
    short = "ka ki ta ti pa pi ma mi na ni sa si ra ri fa fi".split()
    outer, inner = ((0, 2), (0, 3), (1, 2), (1, 3),
                    (2, 0), (2, 1), (3, 0), (3, 1))[index]
    body = (outer, inner, field, state)
    yield False, "".join(long[i] for i in (*body, sum(body) % 8))
    value = 3 * field + state
    yield True, short[index] + short[value] + short[(index + value) % 16]


class ScopeTransfer(unittest.TestCase):
    def test_team_site_records(self):
        from research.tavi.concepts.scope import Cell, evaluate

        # Rotate record types and state labels together for two more
        # scenarios. Each original truth vector follows its matching cells.
        for shift in range(3):
            def read(row, column, field):
                symbol = RECORDS[(field - shift) % 3][row][column]
                return (True, False, None)[("YN?".index(symbol) + shift) % 3]

            table = [[Cell(*(read(r, c, f) for f in range(3)))
                      for c in range(4)] for r in range(3)]
            for (field, state), bits in EXPECTED.items():
                for index, bit in enumerate(bits):
                    for compact, text in wires(index, (field + shift) % 3,
                                               (state + shift) % 3):
                        with self.subTest(shift=shift, text=text):
                            self.assertIs(evaluate(text, table, compact=compact),
                                          bit == "1")


if __name__ == "__main__":
    unittest.main()
