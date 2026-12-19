"""Tavi Echo 0.1 — 二音節の量化文。公開開発用の独立した実験形式。

外部境界・形式指定は scope_code_contract.json と共通。A の全称 x と
B の存在 y を使う。語幹 k t p m n s r f の順に、述語 see/help、
引数 xy/yx、外側からの量化順 xy/yx の直積を割り当てる。
第2音節では語幹を上の巡回順で一つ進める。第一母音は a 肯定 / i 外側否定、第二母音は
a 断定 / i 質問。i の直前では k↔n, t↔s, p↔r, m↔f と交替する。
交替を戻した後に巡回順が合わなければ棄却。
逆順なら差は +1 から -1 (mod 8) になるため必ず棄却する。
例 kata は全ての A が何らかの B を見る、
nita はその否定、kasi は元の命題への質問。二母音の役割は位置で決まる。

32語を16×16の表に置くと、各行の語数 r に対し同じ行の別語に
変わる有向置換は r(r-1) 件。総和は Σ(r-2)²+32。列も同様なので
未検出は最低64件。本形式は全行全列に2語ずつで達成し、未検出は
否定または発話行為の反転に限られる。どちらも重大な意味変化である。
この下界は固定長・単射・正常時完全復号・全置換等重みの条件に限る。
最小記号距離は1。訂正能力、音声、人間やAIの習得容易性は未測定。
"""

from . import scope

STEMS = "ktpmnsrf"
PREDICATES = ("see", "help")
ORDERS = ("xy", "yx")
ACTS = ("assert", "ask")


def _syllable(stem, marked):
    return STEMS[stem ^ (4 if marked else 0)] + ("i" if marked else "a")


def encode(act, predicate, direction, order, negated):
    if type(negated) is not bool:
        raise ValueError("expected Boolean polarity")
    stem = (4 * PREDICATES.index(predicate) + 2 * ORDERS.index(direction)
            + ORDERS.index(order))
    return _syllable(stem, negated) + _syllable((stem + 1) % 8, ACTS.index(act))


def decode(text):
    if (not isinstance(text, str) or len(text) != 4
            or text[1] not in "ai" or text[3] not in "ai"):
        raise ValueError("expected two CV syllables")
    negated, question = text[1] == "i", text[3] == "i"
    stem = STEMS.index(text[0]) ^ (4 if negated else 0)
    if text[2:] != _syllable((stem + 1) % 8, question):
        raise ValueError("inconsistent stems")
    return (ACTS[question], PREDICATES[stem >> 2], ORDERS[(stem >> 1) & 1],
            ORDERS[stem & 1], negated)


def interpret(text, domains, relations):
    return scope.interpret(scope.encode(*decode(text)), domains, relations)
