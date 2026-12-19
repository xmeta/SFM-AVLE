"""Echo Compound 0.1 — #114 の二束縛・二原子断定専用の実験形式。

外部で境界と形式を指定する。#172 の単文とは領域と否定位置が異なる。
最初の音節は量化子列と R の引数、次は否定位置と S の引数。
各音節の上位2ビットを属性、下位2ビットを参照対に使う。
第3音節は GF(16) で 2x + 4y。選言ならさらに 9 を反転マスクに使う。
例 kakaka（ka ka ka）は ∀x∀y(R(x,x) ∧ S(x,x))。
whole は量化子の内側の行列式を否定する。

16² < 512 より3音節が最短。位置ごとに残り2音節で256組に
分けると、組の大きさ r に対する別語への置換は r(r−1) 件。
合計は Σ(r−2)²+512 なので3位置で最低1536件。本方式は各組が
連言と選言の2語で達成する。各位置の差13,15,9は子音と母音を共に変える。
全置換を検出するには1位置を除いても単射が必要なので最低4音節。
第4音節は GF(16) の異なる非零係数 2,4,8 による検査記号。
検査式の第4係数は1。全係数が異なるため異なる音節の交換でも
差分と係数差の積が非零になり必ず検出する。
固定長・単射・16記号・正常時完全復元に限定。音声・習得は未測定。
"""

from itertools import product

from .compact import ALPHABET
from .scope_code import mul2
from . import compound_scope as base

QUANTS = tuple(product(("forall", "exists"), repeat=2))
ARGS = tuple(product((0, 1), repeat=2))
NEG = ("none", "whole", "left", "right")
OPS = ("and", "or")


def _check(x, y, z):
    return mul2(x) ^ mul2(mul2(y)) ^ mul2(mul2(mul2(z)))


def encode(meaning, *, checked):
    if type(checked) is not bool or type(meaning) is not tuple or len(meaning) != 5:
        raise ValueError("expected mode and compound structure")
    qs, left, right, op, neg = meaning
    if any(type(pair) is not tuple or any(type(i) is not int for i in pair)
           for pair in (left, right)):
        raise ValueError("invalid references")
    x = 4 * QUANTS.index(qs) + ARGS.index(left)
    y = 4 * NEG.index(neg) + ARGS.index(right)
    z = mul2(x) ^ mul2(mul2(y)) ^ (9 * OPS.index(op))
    word = (x, y, z, _check(x, y, z)) if checked else (x, y, z)
    return "".join(ALPHABET[i] for i in word)


def decode(text, *, checked):
    if (type(checked) is not bool or not isinstance(text, str)
            or len(text) != (8 if checked else 6)):
        raise ValueError("wrong mode or length")
    x, y, z, *tail = (ALPHABET.index(text[i:i+2]) for i in range(0, len(text), 2))
    if checked and tail != [_check(x, y, z)]:
        raise ValueError("check syllable mismatch")
    op = (0, 9).index(mul2(x) ^ mul2(mul2(y)) ^ z)
    return QUANTS[x >> 2], ARGS[x & 3], ARGS[y & 3], OPS[op], NEG[y >> 2]


def interpret(text, mask, *, checked):
    if type(mask) is not int or not 0 <= mask < 256:
        raise ValueError("expected an eight-bit world")
    return base.evaluate(decode(text, checked=checked), mask)
