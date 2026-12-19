"""Echo Lexicon 0.1 — 列内の単項概念。#116 と同じ二個体 P,S,R 世界。

define は D(x)=Qy OP(P(y),R(x,y)) の方向・否定位置を指定する。
join は同じ x に既定の二概念を適用して結合する。各 y は局所束縛。
定義順に 0..3 を割り当て、列の末尾で破棄。use は Qx OP(S(x),D(x))、
inline は同じ要求を定義なしで伝える。定義は発話として真偽を返さない。
既存単文や複合文とは別世界であり、混在時は閉じた真理値だけを結合する。

使用例（echo_logic.encode の入力）
    [(("define", ("any", "and", "xy", "none")),),
     (("use", (0, "all", "or")),)]
文脈・概念の直積順に3音節を割り当てる。194語分の対応規則を共有する
仮定で、語形を覚える費用は含まない。一般の造語や接地を保証しない。
"""

from itertools import product

from .compact import ALPHABET

CONTEXTS = tuple(product(("all", "any"), ("and", "or")))
CONCEPTS = tuple(ctx + (direction, neg) for ctx, direction, neg in product(
    CONTEXTS, ("xy", "yx"), ("none", "whole", "p", "r")))
# #175 の既存接頭語・演算子と衝突しない A A B の B 番号を固定。
_FREE = (
    "12345678abcdef",
    "012345789abcde",
    "01346789abdef",
    "012456789bcdef",
    "013456789acdef",
    "012356789abcef",
    "012345689bcdf",
    "02345679abdef",
    "01234679abdef",
    "012456789bcdef",
    "12345678acdef",
    "012345789abcde",
    "012345689abcdf",
    "02345679abcdef",
    "013456789acdef",
    "012356789abcef",
)
_FORMS = (a + a + ALPHABET[int(i, 16)] for a, row in zip(ALPHABET, _FREE) for i in row)
_TOKENS = ([("define", c) for c in CONCEPTS]
           + [("join", t) for t in product(("and", "or"), range(3), range(3))]
           + [("use", (i,) + ctx) for i in range(4) for ctx in CONTEXTS]
           + [("inline", c + ctx) for c in CONCEPTS for ctx in CONTEXTS])
FORMS = dict(zip(_TOKENS, _FORMS))
WORDS = {w: t for t, w in FORMS.items()}
KINDS = ("define", "join", "use", "inline")


def concept(fields):
    q, op, direction, neg = fields
    p = ("p", 1)
    r = ("r", 0, 1) if direction == "xy" else ("r", 1, 0)
    body = (op, ("not", p) if neg == "p" else p, ("not", r) if neg == "r" else r)
    node = ("q", q, body)
    return ("not", node) if neg == "whole" else node


def resolve(messages):
    """Map each lexical token to its closed request or open definition."""
    names = []
    resolved = {}

    def lookup(i):
        if i >= len(names):
            raise ValueError("undefined concept")
        return names[i]

    for message in messages:
        for token in message:
            if isinstance(token, str) or token[0] not in KINDS:
                continue
            kind, args = token
            if (type(args) is not tuple or any(type(v) not in (str, int) for v in args)
                    or token not in FORMS):
                raise ValueError("invalid lexical token")
            if kind in ("define", "join"):
                if len(message) != 1 or len(names) >= 4:
                    raise ValueError("embedded definition or full lexicon")
                if kind == "define":
                    node = concept(args)
                else:
                    op, i, j = args
                    node = (op, lookup(i), lookup(j))
                names.append(node)
            else:
                q, op = args[-2:]
                ref = lookup(args[0]) if kind == "use" else concept(args[:4])
                node = ("q", q, (op, ("s", 0), ref))
            resolved[token] = node
    return resolved
