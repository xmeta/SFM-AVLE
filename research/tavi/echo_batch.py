"""Echo Batch 0.1 — 同一概念への連続要求を3音節にまとめる。

直接2件は32×4²、定義参照2〜4件は4×(4²+4³+4⁴)。
計1856語を旧形式で未使用の3音節から ALPHABET 順に割り当てる。
語彙表は共有規則から生成する。この費用・習得費は表層長に含めない。
列全体を事前に読める場合の基本概念要求専用。文脈順や重複を保存する。

長さ n の同一概念区間は、直接なら ceil(n/2) 語、定義済みなら
ceil(n/4) 語が必要十分。定義1語を引いた節約数を概念ごとに求め、
正の上位4件を採用する。区間をまたいで1語にできず、定義枠は
列内で再割当しないので、この形式内では総語数が最小になる。
"""

from functools import lru_cache
from itertools import groupby, product

from . import echo, echo_stream, echo_lexicon as lex
from .compact import ALPHABET


@lru_cache(maxsize=1)
def tables(operators):
    """Allocate only unused words, excluding all two-CV leaf prefixes."""
    free = []
    for a, b in product(ALPHABET, repeat=2):
        try:
            echo.decode(a + b)
        except ValueError:
            pass
        else:
            continue
        for c in ALPHABET:
            word = a + b + c
            if word in lex.WORDS or word in operators:
                continue
            try:
                echo_stream.decode(word)
            except ValueError:
                free.append(word)

    groups = []
    for concept, first, second in product(lex.CONCEPTS, lex.CONTEXTS, lex.CONTEXTS):
        groups.append((("inline", concept + first), ("inline", concept + second)))
    for size in (2, 3, 4):
        for index in range(4):
            for contexts in product(lex.CONTEXTS, repeat=size):
                groups.append(tuple(("use", (index,) + ctx) for ctx in contexts))
    if len(free) < len(groups):
        raise ValueError("insufficient unused syllable triples")
    return dict(zip(groups, free)), dict(zip(free, groups))


def plan(requests):
    """Return definitions and ordered groups for (concept, context) pairs."""
    runs = []
    gain = {}
    for concept, rows in groupby(requests, key=lambda row: row[0]):
        if concept not in lex.CONCEPTS:
            raise ValueError("unknown concept")
        contexts = tuple(ctx for _, ctx in rows)
        if any(ctx not in lex.CONTEXTS for ctx in contexts):
            raise ValueError("unknown context")
        n = len(contexts)
        gain[concept] = gain.get(concept, -1) + (n+1)//2 - (n+3)//4
        runs.append((concept, contexts))
    if not runs:
        raise ValueError("empty request list")
    chosen = sorted((c for c in gain if gain[c] > 0), key=lambda c: -gain[c])[:4]
    groups = [(("define", c),) for c in chosen]
    for concept, contexts in runs:
        if concept in chosen:
            kind, head, width = "use", (chosen.index(concept),), 4
        else:
            kind, head, width = "inline", concept, 2
        for i in range(0, len(contexts), width):
            groups.append(tuple((kind, head + ctx) for ctx in contexts[i:i+width]))
    return groups
