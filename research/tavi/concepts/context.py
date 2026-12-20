"""Scope Context 0.1: transport a batch and its exact referenced records."""
from typing import NamedTuple

from . import join, scope

CV = scope.COMPACT
STATES = (True, False, None)


class Packet(NamedTuple):
    queries: tuple[join.Join, ...]
    rows: int
    cols: int
    fields: tuple[str, ...]
    records: tuple[tuple[bool | None, ...], ...]  # row-major cells


def _fields(queries):
    used = {q.field for expr in queries for q in (expr.left, expr.right)}
    return tuple(f for f in scope.FIELDS if f in used)


def _width(count):
    return ((3 ** count - 1).bit_length() + 3) // 4


def pack(queries, table):
    if not 1 <= len(queries) <= 16 or not 1 <= len(table) <= 4:
        raise ValueError("invalid batch or row count")
    cols = len(table[0])
    if not 1 <= cols <= 4 or any(len(row) != cols for row in table):
        raise ValueError("invalid columns")
    body = CV[4 * (len(table) - 1) + cols - 1] + CV[len(queries) - 1]
    body += "".join(join.pack(expr)[:6] for expr in queries)
    fields = _fields(queries)
    rank = 0
    for row in table:
        for cell in row:
            if type(cell) is not scope.Cell or any(v is not None and type(v) is not bool for v in cell):
                raise ValueError("invalid record")
            for field in fields:
                rank = 3 * rank + STATES.index(getattr(cell, field))
    width = _width(len(table) * cols * len(fields))
    body += "".join(CV[(rank >> (4 * i)) & 15] for i in reversed(range(width)))
    return body + CV[sum(CV.index(body[i:i+2]) for i in range(0, len(body), 2)) % 16]


def unpack(text):
    if type(text) is not str or len(text) % 2 or not 14 <= len(text) <= 142:
        raise ValueError("invalid packet length")
    digits = [CV.index(text[i:i+2]) for i in range(0, len(text), 2)]
    if sum(digits[:-1]) % 16 != digits[-1]:
        raise ValueError("incorrect check")
    rows, cols = digits[0] // 4 + 1, digits[0] % 4 + 1
    end = 2 + 3 * (digits[1] + 1)
    if len(digits) < end + 2:
        raise ValueError("truncated packet")
    queries = tuple(join.unpack(text[2*i:2*i+6] + CV[sum(digits[i:i+3]) % 16])
                    for i in range(2, end, 3))
    fields = _fields(queries)
    count = rows * cols * len(fields)
    if len(digits) != end + _width(count) + 1:
        raise ValueError("unexpected record length")
    rank = 0
    for digit in digits[end:-1]:
        rank = 16 * rank + digit
    values = []
    for _ in range(count):
        rank, state = divmod(rank, 3)
        values.append(STATES[state])
    if rank:
        raise ValueError("unused record code")
    records = tuple(tuple(values.pop() for _ in fields) for _ in range(rows * cols))
    return Packet(queries, rows, cols, fields, records)


def evaluate(text):
    packet = unpack(text)
    # Only fields read by the enclosed queries are populated. Never export
    # padding as evidence of a missing record.
    cells = [scope.Cell(**{**dict.fromkeys(scope.FIELDS), **dict(zip(packet.fields, record))})
             for record in packet.records]
    table = [cells[i:i+packet.cols] for i in range(0, len(cells), packet.cols)]
    return tuple(join.evaluate(join.pack(expr), table) for expr in packet.queries)
