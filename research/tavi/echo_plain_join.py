"""Echo Plain Join 0.3 — 同一対象に対する条件を前置記法で合成する。

列 = (式 外側+)+ 検査音節。式 = 基本概念 | ra 式 式 | ri 式 式。
#179 の a（かつ）と i（または）を踏襲する。基本概念は従来の2音節。
例 ra pa ka ma ka ta は ∃x(S(x) ∧ (D(x) ∧ ¬D(x)))。
D(x) = ∀y(P(y) ∧ R(x,y))。空白・末尾検査音節は例から省略した。
x は共有、各 y は局所。同じ式が続く場合は外側だけを送る。
n 葉の式は 3n−1 音節。終端・形式は外部指定。既定は従来の連続共有。

recall=True では、現在を含む最近の異なる式を最大3個、列内で保持する。
同じ式は外側だけ、直前の別の式は fa、さらに一つ前は fi で再開する。
例 A B C fa fi は A B C B A。各記号の後に外側が必要。
等しさは語順・括弧を含む構造で判定する。個体や真理値への参照はない。
明示的な再提示も受理するので旧列はそのまま読める。旧復号器は短縮語を拒否。
正しい検査音節を伴う合法な参照の言い間違いは検出できない。
fixed=True は先頭の fa を標識とし、最初の異なる2式を列内で fa, fi に
固定する。A B C fa fi は A B C A B。呼び出しても対応は動かない。
現在の式は外側だけで繰り返すので、その部分には選択誤りが伝播する。
他の方式と同時に指定できない。終端検査は標識も含む。
API の式は前置順の平坦なタプル。例 ("and", D, E)。葉は #179 の4項組。
"""

from . import defined_concept, echo_lexicon as lex, echo_logic as logic, echo_plain as base

OPS = {"and": "ra", "or": "ri"}
WORDS = {word: op for op, word in OPS.items()}


def _header(expr):
    if type(expr) is not tuple:
        raise ValueError("expected a prefix tuple")
    parts = []
    slots = 1
    for token in expr:
        if slots == 0:
            raise ValueError("extra operand")
        if isinstance(token, str) and token in OPS:
            parts.append(OPS[token])
            slots += 1
        elif token in lex.CONCEPTS:
            # Strip the dummy context and check symbol from a canonical leaf.
            parts.append(base.encode([(token, lex.CONTEXTS[0])])[:-4])
            slots -= 1
        else:
            raise ValueError("invalid operand")
    if slots:
        raise ValueError("incomplete expression")
    return "".join(parts)


_REFERENCES = ("fa", "fi")


def _remember(history, expr):
    if expr in history:
        history.remove(expr)
    history.insert(0, expr)
    del history[3:]


def _bind(names, expr):
    if len(names) < 2 and expr not in names:
        names.append(expr)


def encode(requests, *, recall=False, fixed=False):
    if fixed and recall:
        raise ValueError("conflicting reference modes")
    names = []
    history = []
    parts = []
    for expr, context in requests:
        if not history or expr != history[0]:
            if fixed and expr in names:
                parts.append(_REFERENCES[names.index(expr)])
            elif recall and expr in history:
                parts.append(_REFERENCES[history.index(expr) - 1])
            else:
                parts.append(_header(expr))
            if fixed:
                _bind(names, expr)
            if recall:
                _remember(history, expr)
            else:
                history[:] = [expr]
        parts.append(base.CONTEXTS[lex.CONTEXTS.index(context)])
    if not parts:
        raise ValueError("empty frame")
    body = ("fa" if fixed else "") + "".join(parts)
    return body + logic.ALPHABET[logic.mul2(logic._residue(body))]


def read_expression(body, pos):
    """Read one prefix expression at a validated CV boundary."""
    tokens = []
    slots = 1
    while slots:
        cv = body[pos:pos+2]
        pos += 2
        if cv in WORDS:
            tokens.append(WORDS[cv])
            slots += 1
        else:
            if len(cv) != 2 or pos+2 > len(body):
                raise ValueError("missing operand")
            inner = lex.CONTEXTS[base.CONTEXTS.index(body[pos:pos+2])]
            pos += 2
            tokens.append(inner + (base.DIRECTIONS["ai".index(cv[1])],
                                   base.NEGATIONS["pmns".index(cv[0])]))
            slots -= 1
    return tuple(tokens), pos


def decode(text, *, recall=False, fixed=False):
    if fixed and recall:
        raise ValueError("conflicting reference modes")
    if not isinstance(text, str) or len(text) < 8 or len(text) % 2 or logic._residue(text):
        raise ValueError("invalid frame")
    body = text[:-2]
    if fixed:
        if not body.startswith("fa") or len(body) == 2:
            raise ValueError("missing fixed frame")
        body = body[2:]
    names = []
    rows = []
    history = []
    pos = 0
    while pos < len(body):
        first = body[pos:pos+2]
        if fixed and first in _REFERENCES:
            index = _REFERENCES.index(first)
            if index >= len(names):
                raise ValueError("undefined fixed reference")
            expr = names[index]
            pos += 2
        elif recall and first in _REFERENCES:
            index = _REFERENCES.index(first) + 1
            if index >= len(history):
                raise ValueError("missing antecedent")
            expr = history[index]
            pos += 2
        else:
            expr, pos = read_expression(body, pos)
        if rows and expr == rows[-1][0]:
            raise ValueError("redundant expression")
        if body[pos:pos+2] not in base.CONTEXTS:
            raise ValueError("missing outer context")
        if fixed:
            _bind(names, expr)
        if recall:
            _remember(history, expr)
        while body[pos:pos+2] in base.CONTEXTS:
            rows.append((expr, lex.CONTEXTS[base.CONTEXTS.index(body[pos:pos+2])]))
            pos += 2
    return tuple(rows)


def _extension(expr, mask):
    stack = []
    for token in reversed(expr):
        if isinstance(token, str):
            a, b = stack.pop(), stack.pop()
            stack.append(a & b if token == "and" else a | b)
        else:
            node = lex.concept(token)
            stack.append(sum(1 << x for x in range(2)
                             if defined_concept.evaluate(node, mask, (x,))))
    return stack.pop()


def interpret(text, mask, *, recall=False, fixed=False):
    if type(mask) is not int or not 0 <= mask < 256:
        raise ValueError("invalid world")
    s = (mask >> 2) & 3
    previous = None
    result = []
    for expr, (q, op) in decode(text, recall=recall, fixed=fixed):
        if expr != previous:
            d = _extension(expr, mask)
            previous = expr
        values = s & d if op == "and" else s | d
        result.append(("assert", values == 3 if q == "all" else bool(values)))
    return tuple(result)
