"""Echo Logic 0.3 — 閉じた命題の前置文法と列末検査。公開実験。

列 = 発話+ 検査音節。発話 = 命題 | 単独質問 | 概念定義。
連続要求の短縮語は発話境界でのみ受理し、decode は元の複数要求に展開する。
encode_requests は (概念, 文脈) の列を受け取り、必要時に定義を追加する。
命題には echo_lexicon の use / inline も含む。
命題 = 既存の断定 | nanana 命題 | tatata 命題 命題 | sasasi 命題 命題。
順に外側否定・連言・選言。#174 の語形を保ち、演算子は未使用の
3音節語を使う。量化子の変数は葉ごとに閉じ、葉間で共有しない。
例 nananakatama は kata 全体の否定。末尾 ma が検査音節。
API は発話ごとに前置順の平坦なトークン列を渡す。深さ制限は設けない。

列末は外部で既知。GF(16) で左から h ← 2h + 記号番号、初期値0。
最後に 2h を送ると検査音節を含む最終値は0。単置換の差は非零値に
2の冪を掛けたもの、異なる隣接音節の交換ならさらに (2+1) 倍で
共に非零。終端まで発話を確定しない。挿入・削除・多重誤り・
任意距離の交換・自動訂正・真正性は保証しない。旧列と自動判別しない。
"""

from . import echo, echo_stream, compound_scope
from . import echo_lexicon as lex, defined_concept
from . import echo_batch
from .compact import ALPHABET
from .scope_code import mul2

OPS = {"not": "nanana", "and": "tatata", "or": "sasasi"}
WORDS = {v: k for k, v in OPS.items()}


def _residue(text):
    value = 0
    for i in range(0, len(text), 2):
        value = mul2(value) ^ ALPHABET.index(text[i:i+2])
    return value


class _Batch(tuple):
    """Decoder-only marker for an indivisible group of complete requests."""


def _group(tokens):
    result = []
    current = []
    slots = 1
    for token in tokens:
        if isinstance(token, _Batch):
            if current:
                raise ValueError("embedded request batch")
            result.extend((item,) for item in token)
            continue
        if isinstance(token, str):
            if token not in OPS:
                raise ValueError("unknown operator")
            slots += int(token != "not")
        else:
            if (type(token) is not tuple or len(token) != 2
                    or type(token[1]) is not tuple
                    or (token[0] not in lex.KINDS and len(token[1]) != 5)):
                raise ValueError("expected a typed leaf")
            kind, meaning = token
            if kind == "simple" and meaning[0] == "ask" and current:
                raise ValueError("embedded question")
            slots -= 1
        current.append(token)
        if slots == 0:
            result.append(tuple(current))
            current = []
            slots = 1
    if current or not result:
        raise ValueError("empty or incomplete expression")
    return tuple(result)


def encode(messages):
    parts = []
    frames = tuple(tuple(message) for message in messages)
    for tokens in frames:
        if len(_group(tokens)) != 1:
            raise ValueError("expected one expression per message")
    lex.resolve(frames)
    for tokens in frames:
        for token in tokens:
            if isinstance(token, str):
                parts.append(OPS[token])
            elif token[0] in lex.KINDS:
                parts.append(lex.FORMS[token])
            else:
                parts.append(echo_stream.encode([token]))
    if not parts:
        raise ValueError("empty stream")
    body = "".join(parts)
    return body + ALPHABET[mul2(_residue(body))]


def encode_requests(requests):
    groups = echo_batch.plan(requests)
    codes, _ = echo_batch.tables(tuple(WORDS))
    body = "".join(lex.FORMS[g[0]] if len(g) == 1 else codes[g] for g in groups)
    return body + ALPHABET[mul2(_residue(body))]


def decode(text):
    if not isinstance(text, str) or len(text) < 6 or len(text) % 2 or _residue(text):
        raise ValueError("invalid frame")
    body = text[:-2]
    tokens = []
    pos = 0
    while pos < len(body):
        word = body[pos:pos+6]
        if word in lex.WORDS:
            tokens.append(lex.WORDS[word])
            pos += 6
            continue
        if word in WORDS:
            tokens.append(WORDS[word])
            pos += 6
            continue
        try:
            simple = echo.decode(body[pos:pos+4])
        except ValueError:
            try:
                tokens.append(echo_stream.decode(word)[0])
            except ValueError:
                _, groups = echo_batch.tables(tuple(WORDS))
                if word not in groups:
                    raise ValueError("unknown word") from None
                tokens.append(_Batch(groups[word]))
            pos += 6
        else:
            tokens.append(("simple", simple))
            pos += 4
    frames = _group(tokens)
    lex.resolve(frames)
    return frames


def interpret(text, domains, relations, mask, *, concept_mask=None):
    """Return (speech act, truth of proposition) for each non-definition."""
    result = []
    frames = decode(text)
    resolved = lex.resolve(frames)
    for tokens in frames:
        if tokens[0][0] in ("define", "join"):
            continue
        values = []
        act = "assert"
        for token in reversed(tokens):
            if token == "not":
                values.append(not values.pop())
            elif token in ("and", "or"):
                left, right = values.pop(), values.pop()
                values.append(left and right if token == "and" else left or right)
            else:
                kind, meaning = token
                if kind in ("use", "inline"):
                    truth = defined_concept.evaluate(resolved[token], concept_mask)
                elif kind == "simple":
                    act, truth = echo.interpret(echo.encode(*meaning), domains, relations)
                else:
                    truth = compound_scope.evaluate(meaning, mask)
                values.append(truth)
        result.append((act, values.pop()))
    return tuple(result)
