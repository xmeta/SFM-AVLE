"""Echo Batch 0.1 の綴りを保ったまま要求群と番号を相互変換する。

文脈は all-and, all-or, any-and, any-or の順に 0..3。
文脈列を左から4進数として読むと、直接要求は概念番号×16＋文脈列、
定義参照は長さ別の開始位置＋定義番号×4^長さ＋文脈列となる。
例えば基本概念0の all-and, any-or は 03（4進）で通し番号3。
実際の綴りは従来の予約語を飛ばすため、番号だけでは直接読めない。
保持するのは空き綴りの16進番号と少数の直近の変換結果。
"""

from array import array
from bisect import bisect_left
from functools import lru_cache
from itertools import product

from . import echo, echo_compound as compound, echo_lexicon as lex, echo_stream
from .compact import ALPHABET

_DIGIT = {cv: i for i, cv in enumerate(ALPHABET)}
_START = {2: 512, 3: 576, 4: 832}
_COUNT = 1856


def _number(word):
    if not isinstance(word, str) or len(word) != 6:
        raise ValueError("expected three CV syllables")
    try:
        return 256*_DIGIT[word[:2]] + 16*_DIGIT[word[2:4]] + _DIGIT[word[4:]]
    except KeyError:
        raise ValueError("invalid CV syllable") from None


@lru_cache(maxsize=1)
def _free(operators):
    # Enumerate the old encoders rather than probing every possible decoder.
    used = bytearray(4096)
    for m in product(echo.ACTS, echo.PREDICATES, echo.ORDERS, echo.ORDERS, (False, True)):
        start = _number(echo.encode(*m) + ALPHABET[0])
        used[start:start+16] = bytes([1])*16
    for m in product(compound.QUANTS, compound.ARGS, compound.ARGS, compound.OPS, compound.NEG):
        used[_number(echo_stream.encode([("compound", m)]))] = 1
    for word in (*lex.WORDS, *operators):
        used[_number(word)] = 1
    numbers = array("H")
    for i, taken in enumerate(used):
        if not taken:
            numbers.append(i)
            if len(numbers) == _COUNT:
                return numbers
    raise ValueError("insufficient unused triples")


def encode_group(group, operators):
    """Internal input is a validated group produced by echo_batch.plan."""
    size = len(group)
    if size not in _START:
        raise ValueError("invalid group size")
    kind, args = group[0]
    if any(k != kind or fields[:-2] != args[:-2] for k, fields in group):
        raise ValueError("mixed request group")
    if kind == "use" and any(len(fields) != 3 or type(fields[0]) is not int
                             or not 0 <= fields[0] < 4 for _, fields in group):
        raise ValueError("invalid definition index")
    return encode_planned(group, operators)


@lru_cache(maxsize=64)
def encode_planned(group, operators):
    """Fast path only for groups validated by plan or encode_group."""
    kind, args = group[0]
    size = len(group)
    if kind == "inline" and size == 2:
        offset = 16 * lex.CONCEPTS.index(args[:-2])
    elif kind == "use":
        offset = _START[size] + args[0] * 4**size
    else:
        raise ValueError("invalid batch header")
    digits = 0
    for _, fields in group:
        digits = 4*digits + lex.CONTEXTS.index(fields[-2:])
    i = _free(operators)[offset + digits]
    return ALPHABET[i >> 8] + ALPHABET[(i >> 4) & 15] + ALPHABET[i & 15]


@lru_cache(maxsize=64)
def decode_group(word, operators):
    n = _number(word)
    free = _free(operators)
    rank = bisect_left(free, n)
    if rank == len(free) or free[rank] != n:
        raise ValueError("unknown batch word")
    if rank < _START[2]:
        index, digits = divmod(rank, 16)
        kind, head, size = "inline", lex.CONCEPTS[index], 2
    else:
        size = 4 if rank >= _START[4] else 3 if rank >= _START[3] else 2
        index, digits = divmod(rank - _START[size], 4**size)
        kind, head = "use", (index,)
    return tuple((kind, head + lex.CONTEXTS[(digits >> (2*i)) & 3])
                 for i in reversed(range(size)))
