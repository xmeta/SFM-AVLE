"""Echo Stream 0.1 — 無区切りの非空列。公開開発用。

#172 の全単文を2音節、#173 の複合断定を3音節で運ぶ。
発話の種類は復号結果に含める。二形式の領域と否定作用域は統合しない。
単文なら必ずそこで切る。従って先頭2音節が単文となる64複合語は
即時復号のために全て変更が必要。末尾別に競合する4語をASCII順に
並べ、第2音節だけを隣同士または逆順に交換する（開発時の探索で選択）。
旧形式の外部指定付き資料は元の復号器で読む。自動移行はできない。

単独の3音節語への置換では、各位置以外の2音節で語を分類する。
組の大きさ r に対し未検出は r(r-1) 件。凸性から均等配置が最小。
第1・第2位置は各256組に2語ずつで各512件以上。第3位置は単文を
除く224組なので160組に2語、64組に3語で704件以上。合計1728件。
固定16記号、32+512語、即時復号、2/3音節固定、全置換等重みでの
単独語の下界。連続列では誤りで境界もずれ得る。訂正・再同期なし。
"""

from itertools import product

from . import echo, echo_compound
from .compact import ALPHABET


def _exceptions():
    simple = {echo.encode(*m) for m in product(
        echo.ACTS, echo.PREDICATES, echo.ORDERS, echo.ORDERS, (False, True))}
    changes = {}
    for index, last in enumerate(ALPHABET):
        group = []
        for prefix in sorted(simple):
            try:
                echo_compound.decode(prefix + last, checked=False)
            except ValueError:
                continue
            group.append(prefix)
        if len(group) != 4:
            raise ValueError("unexpected parent grammar")
        for i, prefix in enumerate(group):
            j = i ^ (1 if index < 8 else 3)
            changes[prefix + last] = prefix[:2] + group[j][2:] + last
    return changes


_FORWARD = _exceptions()
_BACK = {v: k for k, v in _FORWARD.items()}


def encode(messages):
    """Each item is (kind, parent meaning tuple)."""
    parts = []
    for kind, meaning in messages:
        if kind == "simple":
            if type(meaning) is not tuple or len(meaning) != 5:
                raise ValueError("invalid simple meaning")
            parts.append(echo.encode(*meaning))
        elif kind == "compound":
            word = echo_compound.encode(meaning, checked=False)
            parts.append(_FORWARD.get(word, word))
        else:
            raise ValueError("unknown kind")
    if not parts:
        raise ValueError("empty stream")
    return "".join(parts)


def decode(text):
    """Return all messages or reject the entire string on malformed input."""
    if not isinstance(text, str) or not text or len(text) % 2:
        raise ValueError("expected a nonempty CV stream")
    rows = []
    pos = 0
    while pos < len(text):
        try:
            simple = echo.decode(text[pos:pos+4])
        except ValueError:
            word = text[pos:pos+6]
            original = _BACK.get(word, word)
            rows.append(("compound", echo_compound.decode(original, checked=False)))
            pos += 6
        else:
            rows.append(("simple", simple))
            pos += 4
    return tuple(rows)
