"""Tavi Scope Join 0.1: two tests with zero, one or two shared binders."""
from typing import NamedTuple

from . import scope

LEVELS = ("separate", "group", "cell")
OPS = ("and", "or")
VALUES = (True, False, None)
CV = scope.COMPACT


class Join(NamedTuple):
    left: scope.Clause
    right: scope.Clause
    level: str
    op: str


def pack(expr: Join) -> str:
    """Rank syntax in mixed radix, then append a substitution check."""
    if expr.left[:2] != expr.right[:2]:
        raise ValueError("both clauses must use the same binder pattern")
    left = scope.pack(expr.left)
    right = scope.pack(expr.right)
    rank = CV.index(left[:2])
    for digit, base in ((CV.index(left[2:4]), 9), (CV.index(right[2:4]), 9),
                        (LEVELS.index(expr.level), 3), (OPS.index(expr.op), 2)):
        rank = rank * base + digit
    digits = (rank // 256, rank // 16 % 16, rank % 16)
    return "".join(CV[d] for d in (*digits, sum(digits) % 16))


def unpack(text: str) -> Join:
    if type(text) is not str or len(text) != 8:
        raise ValueError("expected four CV syllables")
    a, b, c, check = (CV.index(text[i:i + 2]) for i in range(0, 8, 2))
    rank = 256 * a + 16 * b + c
    if rank >= 3888 or (a + b + c) % 16 != check:
        raise ValueError("reserved syntax or bad check")
    rank, op = divmod(rank, 2)
    rank, level = divmod(rank, 3)
    rank, right = divmod(rank, 9)
    pair, left = divmod(rank, 9)

    def clause(atom):
        return scope.unpack(CV[pair] + CV[atom] + CV[(pair + atom) % 16])

    return Join(clause(left), clause(right), LEVELS[level], OPS[op])


def evaluate(text, table):
    expr = unpack(text)
    if not table or not table[0] or any(len(row) != len(table[0]) for row in table):
        raise ValueError("expected a nonempty rectangular context")
    for row in table:
        for cell in row:
            if type(cell) is not scope.Cell or any(v is not None and type(v) is not bool for v in cell):
                raise ValueError("invalid cell")

    outer = all if expr.left.outer.startswith("all") else any
    inner = all if expr.left.inner.startswith("all") else any
    combine = all if expr.op == "and" else any
    groups = table if expr.left.outer.endswith("rows") else tuple(zip(*table))
    tests = [(q.field, VALUES[scope.MODES.index(q.mode)]) for q in (expr.left, expr.right)]

    def match(cell, test):
        return getattr(cell, test[0]) is test[1]

    if expr.level == "cell":
        return outer(inner(combine(match(c, t) for t in tests) for c in row) for row in groups)
    if expr.level == "group":
        return outer(combine(inner(match(c, t) for c in row) for t in tests) for row in groups)
    return combine(outer(inner(match(c, t) for c in row) for row in groups) for t in tests)
