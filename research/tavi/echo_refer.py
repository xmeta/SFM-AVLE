"""Echo Refer 0.1 — 説明を満たす個体を導入し、別の文でも参照する。

#116 の二個体に時点を通じて固定した ID 0,1 を仮定する。
形式・列末と各文に対応する世界は外部指定。#182 の概念名とは別形式。
ka/ki + #180の式で名前 ta/ti を導入。pa/sa + 名前は P/S の断定、
ra + 名前 + 名前は順序付き R の断定。文頭と式内で ra を区別する。
例 ka pa ka sa ta は D(x)=∀y(P(y)∧R(x,y)) で ta を導入し S(ta) を述べる。
空白と列末検査は説明用に省略。世界63では D の該当者は0、世界207では1。
二文目でも ta は0を指す。対象の対応付け自体を推定する機能はない。
"""

from . import echo_logic as logic, echo_plain_join as join

NAMES = ("ta", "ti")
BIND = ("ka", "ki")
PRED = {"p": "pa", "s": "sa", "r": "ra"}
REVERSE = {v: k for k, v in PRED.items()}


class BindingError(ValueError):
    def __init__(self, reason, sentence):
        self.reason = reason
        self.sentence = sentence
        super().__init__(f"{reason} at sentence {sentence}")


def _validate(rows):
    bound = set()
    for number, (op, *args) in enumerate(rows, 1):
        if op == "bind":
            if len(args) != 2 or args[0] not in NAMES:
                raise ValueError("invalid binding")
            if args[0] in bound:
                raise BindingError("redefinition", number)
            bound.add(args[0])
        else:
            if op not in PRED or len(args) != (2 if op == "r" else 1):
                raise ValueError("invalid predicate or arity")
            if any(name not in bound for name in args):
                raise BindingError("undefined", number)
    if not rows:
        raise ValueError("empty frame")


def encode(messages):
    rows = tuple(tuple(row) for row in messages)
    _validate(rows)
    parts = []
    for op, *args in rows:
        if op == "bind":
            parts.append(BIND[NAMES.index(args[0])] + join._header(args[1]))
        else:
            parts.append(PRED[op] + "".join(args))
    body = "".join(parts)
    return body + logic.ALPHABET[logic.mul2(logic._residue(body))]


def decode(text):
    if not isinstance(text, str) or len(text) < 8 or len(text) % 2 or logic._residue(text):
        raise ValueError("invalid frame")
    body, pos, rows = text[:-2], 0, []
    while pos < len(body):
        cv = body[pos:pos+2]
        pos += 2
        if cv in BIND:
            expr, pos = join.read_expression(body, pos)
            rows.append(("bind", NAMES[BIND.index(cv)], expr))
        elif cv in REVERSE:
            op = REVERSE[cv]
            end = pos + (4 if op == "r" else 2)
            if end > len(body):
                raise ValueError("truncated arguments")
            rows.append((op, *(body[i:i+2] for i in range(pos, end, 2))))
            pos = end
        else:
            raise ValueError("unknown sentence")
    _validate(rows)
    return tuple(rows)


def interpret(text, worlds):
    """Return (operation, resolved IDs, truth or None) per sentence, atomically."""
    rows = decode(text)
    names = {}
    result = []
    for number, (row, mask) in enumerate(zip(rows, worlds, strict=True), 1):
        if type(mask) is not int or not 0 <= mask < 256:
            raise ValueError("invalid world")
        op, *args = row
        if op == "bind":
            bits = join._extension(args[1], mask)
            if bits not in (1, 2):
                raise BindingError("ambiguous" if bits else "absent", number)
            names[args[0]] = bits - 1
            result.append((op, (bits - 1,), None))
        else:
            ids = tuple(names[name] for name in args)
            if op == "r":
                bit = 4 + 2*ids[0] + ids[1]
            else:
                bit = ids[0] + (2 if op == "s" else 0)
            result.append((op, ids, bool(mask & (1 << bit))))
    return tuple(result)
