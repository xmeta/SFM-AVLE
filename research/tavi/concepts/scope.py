"""Tavi Scope 0.1. One shared context, two finite nonempty domains."""
from typing import NamedTuple

COMPACT = tuple(c + v for c in "ktpmnsrf" for v in "ai")
CV = ("ka", "ti", "pa", "mi", "na", "si", "ra", "fi")
BINDERS = ("all_rows", "some_rows", "all_cols", "some_cols")
FIELDS = ("reported", "permitted", "feasible")
MODES = ("yes", "no", "missing")


class Clause(NamedTuple):
    outer: str
    inner: str
    field: str
    mode: str


class Cell(NamedTuple):
    reported: bool | None
    permitted: bool | None
    feasible: bool | None


def encode(clause):
    a = BINDERS.index(clause.outer)
    b = BINDERS.index(clause.inner)
    if a // 2 == b // 2:
        raise ValueError("each domain must be bound once")
    c = FIELDS.index(clause.field)
    d = MODES.index(clause.mode)
    return "".join(CV[i] for i in (a, b, c, d, (a + b + c + d) % 8))


def decode(text):
    if type(text) is not str or len(text) != 10:
        raise ValueError("expected five CV syllables")
    a, b, c, d, check = (CV.index(text[i:i + 2]) for i in range(0, 10, 2))
    if a >= 4 or b >= 4 or c >= 3 or d >= 3 or check != (a + b + c + d) % 8:
        raise ValueError("invalid field or check")
    clause = Clause(BINDERS[a], BINDERS[b], FIELDS[c], MODES[d])
    encode(clause)  # reject duplicate domains
    return clause


def pack(clause):
    encode(clause)
    pair = 2 * BINDERS.index(clause.outer) + BINDERS.index(clause.inner) % 2
    atom = 3 * FIELDS.index(clause.field) + MODES.index(clause.mode)
    return COMPACT[pair] + COMPACT[atom] + COMPACT[(pair + atom) % 16]


def unpack(text):
    if type(text) is not str or len(text) != 6:
        raise ValueError("expected three CV syllables")
    pair, atom, check = (COMPACT.index(text[i:i + 2]) for i in (0, 2, 4))
    if pair >= 8 or atom >= 9 or check != (pair + atom) % 16:
        raise ValueError("invalid compact form")
    outer = pair // 2
    inner = (2 if outer < 2 else 0) + pair % 2
    return Clause(BINDERS[outer], BINDERS[inner], FIELDS[atom // 3], MODES[atom % 3])


def evaluate(text, table, *, compact=False):
    clause = unpack(text) if compact else decode(text)
    if not table or not table[0] or any(len(row) != len(table[0]) for row in table):
        raise ValueError("expected a nonempty rectangular context")
    for row in table:
        for cell in row:
            if type(cell) is not Cell or any(v is not None and type(v) is not bool for v in cell):
                raise ValueError("expected three Boolean or absent values")
    target = (True, False, None)[MODES.index(clause.mode)]
    outer = all if clause.outer.startswith("all") else any
    inner = all if clause.inner.startswith("all") else any
    groups = table if clause.outer.endswith("rows") else zip(*table)
    return outer(inner(getattr(cell, clause.field) is target for cell in group)
                 for group in groups)
