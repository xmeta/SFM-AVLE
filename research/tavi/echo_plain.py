"""Echo Plain 0.1 — 基本概念要求に限定した公開実験用の別形式。

列 = (属性 内側 外側+)+ 検査音節。列終端と形式は外部指定。
属性の子音 p/m/n/s は否定なし・概念全体・P・R、母音 a/i は
R(x,y) / R(y,x)。内側・外側では k/t が全称/存在、a/i が連言/選言。
内側は D(x)=Qy OP(P(y), R(x,y))、外側は Qx OP(S(x), D(x))。
連続する外側は同じ D を使う。属性音節で D を更新する。
例 pa ta ki ka は D(x)=∃y(P(y)∧R(x,y)) に対する
∀x(S(x)∨D(x)) と ∀x(S(x)∧D(x))。空白と検査音節は説明用に省略。
#178 の他の文型を含めない。旧形式と自動判別しない。
"""

from . import echo_logic as logic, echo_lexicon as lex

NEGATIONS = ("none", "whole", "p", "r")
DIRECTIONS = ("xy", "yx")
CONTEXTS = ("ka", "ki", "ta", "ti")


def encode(requests):
    parts = []
    previous = None
    for concept, context in requests:
        if concept not in lex.CONCEPTS:
            raise ValueError("unknown concept")
        if concept != previous:
            q, op, direction, negation = concept
            parts.append("pmns"[NEGATIONS.index(negation)] + "ai"[DIRECTIONS.index(direction)])
            parts.append(CONTEXTS[lex.CONTEXTS.index((q, op))])
            previous = concept
        parts.append(CONTEXTS[lex.CONTEXTS.index(context)])
    if not parts:
        raise ValueError("empty requests")
    body = "".join(parts)
    return body + logic.ALPHABET[logic.mul2(logic._residue(body))]


def decode(text):
    if not isinstance(text, str) or len(text) < 8 or len(text) % 2 or logic._residue(text):
        raise ValueError("invalid frame")
    result = []
    concept = None
    needs_request = False
    i = 0
    end = len(text) - 2
    while i < end:
        cv = text[i:i+2]
        i += 2
        if cv in CONTEXTS:
            if concept is None:
                raise ValueError("missing concept")
            result.append((concept, lex.CONTEXTS[CONTEXTS.index(cv)]))
            needs_request = False
        else:
            if needs_request or i + 2 > end:
                raise ValueError("incomplete header")
            inner = lex.CONTEXTS[CONTEXTS.index(text[i:i+2])]
            i += 2
            current = inner + (DIRECTIONS["ai".index(cv[1])], NEGATIONS["pmns".index(cv[0])])
            if current == concept:
                raise ValueError("redundant header")
            concept = current
            needs_request = True
    if needs_request:
        raise ValueError("missing request")
    return tuple(result)


def interpret(text, mask):
    """Expand into the existing #176 explicit requests before evaluation."""
    rows = [(("inline", c + ctx),) for c, ctx in decode(text)]
    return logic.interpret(logic.encode(rows), None, None, None, concept_mask=mask)
