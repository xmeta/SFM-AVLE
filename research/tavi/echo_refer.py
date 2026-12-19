"""Echo Refer 0.2 — 説明を満たす個体を導入し、別の文でも参照する。

#116 の二個体に時点を通じて固定した ID 0,1 を仮定する。
形式・列末と各文に対応する世界は外部指定。#182 の概念名とは別形式。
ka/ki + #180の式で名前 ta/ti を導入。pa/sa + 名前は P/S の断定、
ra + 名前 + 名前は順序付き R の断定。文頭と式内で ra を区別する。
例 ka pa ka sa ta は D(x)=∀y(P(y)∧R(x,y)) で ta を導入し S(ta) を述べる。
空白と列末検査は説明用に省略。世界63では D の該当者は0、世界207では1。
二文目でも ta は0を指す。対象の対応付け自体を推定する機能はない。
"""

from dataclasses import dataclass

from . import echo_lexicon as lex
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


def _frame(body):
    return body + logic.ALPHABET[logic.mul2(logic._residue(body))]


def answer(value):
    """同期回答。ta は肯定、ti は否定。回答不能なら呼出側は None を返す。"""
    if type(value) is not bool:
        raise ValueError("expected Boolean reply")
    return _frame("ta" if value else "ti")


@dataclass(frozen=True)
class Question:
    """導入時点の質問。世界・正解・候補IDは質問に付けない。"""
    sentence: int
    name: str
    condition: str | tuple

    @property
    def text(self):
        # fi + 名前 + pa/sa または基本概念2音節 + 検査音節
        body = (PRED[self.condition] if isinstance(self.condition, str)
                else join._header((self.condition,)))
        return _frame("fi" + self.name + body)

    @property
    def prompt(self):
        if isinstance(self.condition, str):
            formula = self.condition.upper() + "(x)"
        else:
            q, op, direction, neg = self.condition
            left = "¬P(y)" if neg == "p" else "P(y)"
            right = ("¬" if neg == "r" else "") + "R(" + ",".join(direction) + ")"
            quantifier = "∀" if q == "all" else "∃"
            connective = "∧" if op == "and" else "∨"
            formula = f"{quantifier}y({left} {connective} {right})"
            if neg == "whole":
                formula = f"¬({formula})"
        return f"第{self.sentence}文で {self.name} と呼びたい対象 x は {formula} を満たしますか？"


def read_question(text, sentence):
    """質問の文番号は同期対話の呼び出し側が保持する。"""
    if type(sentence) is not int or sentence < 1:
        raise ValueError("invalid sentence")
    if (not isinstance(text, str) or len(text) not in (8, 10)
            or not text.startswith("fi") or text[2:4] not in NAMES or logic._residue(text)):
        raise ValueError("invalid question")
    body = text[4:-2]
    if body in ("pa", "sa"):
        condition = REVERSE[body]
    else:
        expr, end = join.read_expression(body, 0)
        if end != len(body) or len(expr) != 1:
            raise ValueError("invalid question condition")
        condition = expr[0]
    return Question(sentence, text[2:4], condition)


def _clarify(number, name, mask, ask):
    for condition in ("p", "s", *lex.CONCEPTS):
        if condition == "p":
            bits = mask & 3
        elif condition == "s":
            bits = (mask >> 2) & 3
        else:
            bits = join._extension((condition,), mask)
        if bits not in (1, 2):
            continue
        reply = ask(Question(number, name, condition))
        if reply is None:
            raise BindingError("unanswered", number)
        if type(reply) is not str or reply not in (answer(True), answer(False)):
            raise BindingError("invalid reply", number)
        return bits if reply == answer(True) else 3 ^ bits
    raise BindingError("indistinguishable", number)


def interpret(text, worlds, *, ask=None):
    """Return the complete trace or raise without returning partial bindings.

    ask(question) はその場で answer(bool) または None を返す。
    省略時は旧版と同じく曖昧な導入を拒否。各導入への質問は最大1回。
    列と世界を先に検査する。後続の意味エラーで既に行った質問は取り消せない。
    同期的な一問一答のみを想定し、誤答や別の回答の流用は検出しない。
    """
    rows = decode(text)
    masks = tuple(mask for _, mask in zip(rows, worlds, strict=True))
    if any(type(mask) is not int or not 0 <= mask < 256 for mask in masks):
        raise ValueError("invalid world")
    names = {}
    result = []
    for number, (row, mask) in enumerate(zip(rows, masks), 1):
        op, *args = row
        if op == "bind":
            bits = join._extension(args[1], mask)
            if bits == 3 and ask is not None:
                bits = _clarify(number, args[0], mask, ask)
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
