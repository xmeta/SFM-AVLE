"""Tavi Binding 0.1. Attach a typed Tier 0 predicate to a Scope Context."""
import json
from pathlib import Path
from typing import NamedTuple

from ..scope_code import mul2
from . import context

CV = context.CV
LEXICON = Path(__file__).resolve().parents[1] / "roots" / "roots_tier0.json"
ROOTS = {root["id"]: root for root in json.loads(LEXICON.read_text("utf8"))["roots"]}
FORMS = {root["form"]: key for key, root in ROOTS.items()}


class Argument(NamedTuple):
    role: str
    kind: str
    index: int


class Bound(NamedTuple):
    predicate: str
    arguments: tuple[tuple[Argument, ...], ...]  # row-major cells
    packet: context.Packet
    answers: tuple[bool, ...]


def _check(key, body):
    state = sorted(ROOTS).index(key)
    for i in range(0, len(body), 2):
        state = mul2(state) ^ CV.index(body[i:i+2])
    return CV[mul2(state)]


def _sizes(arity, rows, cols):
    if arity == 1 and cols != 1:
        raise ValueError("unary predicate needs exactly one column")
    return (rows, cols, 1)[:arity]


def _validate(axes, sizes):
    if tuple(map(len, axes)) != sizes:
        raise ValueError("argument lengths do not match predicate and table")
    for axis in axes:
        if any(type(i) is not int or not 0 <= i < 16 for i in axis):
            raise ValueError("expected local indices 0..15")
        if len(set(axis)) != len(axis):
            raise ValueError("duplicate index within an axis")


def pack(key, axes, queries, table):
    if key not in ROOTS:
        raise ValueError("unknown predicate")
    root = ROOTS[key]
    payload = context.pack(queries, table)
    axes = tuple(tuple(axis) for axis in axes)
    _validate(axes, _sizes(root["arity"], len(table), len(table[0])))
    ids = "".join(CV[i] for axis in axes for i in axis)
    body = payload[:2] + ids + payload[2:-2]
    return root["form"] + body + _check(key, body)


def unpack(text):
    if type(text) is not str or len(text) % 2 or not 20 <= len(text) <= 164:
        raise ValueError("invalid frame length")
    key = FORMS.get(text[:4])
    body = text[4:-2]
    if key is None or _check(key, body) != text[-2:]:
        raise ValueError("unknown root or invalid check")
    root = ROOTS[key]
    shape = CV.index(body[:2])
    rows, cols = shape // 4 + 1, shape % 4 + 1
    sizes = _sizes(root["arity"], rows, cols)
    pos = 2
    axes = []
    for size in sizes:
        axes.append(tuple(CV.index(body[i:i+2]) for i in range(pos, pos + 2*size, 2)))
        pos += 2 * size
    _validate(axes, sizes)
    raw = body[:2] + body[pos:]
    payload = raw + CV[sum(CV.index(raw[i:i+2]) for i in range(0, len(raw), 2)) % 16]
    packet = context.unpack(payload)
    arguments = []
    for row in range(rows):
        for col in range(cols):
            arguments.append(tuple(
                Argument(arg["role"], arg["type"], axis[offset])
                for arg, axis, offset in zip(root["args"], axes, (row, col, 0))
            ))
    return Bound(key, tuple(arguments), packet, context.evaluate(payload))
