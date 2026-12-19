"""Echo Derive 0.1 — #196 の履歴に閉じた命題の導出列を重ねる。

na i = ¬i、ra i j = i∧j、ri i j = i∨j。元の文番号は1始まり。
導出番号は元の総文数の次から順に付ける。導入文や未来は指せない。
番号は8進、上位から ktpmnsrf、母音 i は続き、a は末尾。
例 ra ma na は3番と4番の連言（空白・列末検査は省略）。
形式と対象の履歴は外部指定。閉じた断定の強Kleene三値演算であり、
一般の定理証明や話者の確信度ではない。P∨¬P も P が未確定なら未確定。

    state = start(version, encode([("or", 3, 4), ("not", 5)]))
    newer = advance(state, revised_version)  # 元の文が4件の場合
    roots = newer.evidence(6)

根拠は現在の判定を支える全経路の葉の和集合。独立な証拠数ではない。
未確定の場合は未確定の原因となる葉を返す。依存の追跡には短絡で
省かれた枝も含める。版間で真偽が同じでも参照IDや根拠は変わり得る。
"""

from dataclasses import dataclass

from . import echo_revision as revision, echo_refer as ref

OPS = {"not": "na", "and": "ra", "or": "ri"}
BY_WORD = {v: k for k, v in OPS.items()}
DIGITS = "ktpmnsrf"


def encode(rules):
    parts = []
    for op, *parents in rules:
        if op not in OPS or len(parents) != (1 if op == "not" else 2):
            raise ValueError("invalid rule")
        parts.append(OPS[op])
        for parent in parents:
            if type(parent) is not int or parent < 1:
                raise ValueError("invalid reference")
            digits = format(parent, "o")
            parts.extend(DIGITS[int(d)] + ("a" if i == len(digits)-1 else "i")
                         for i, d in enumerate(digits))
    if not parts:
        raise ValueError("empty derivation")
    return ref._frame("".join(parts))


def _decode(text, version):
    if not isinstance(text, str) or len(text) < 6 or len(text) % 2 or ref.logic._residue(text):
        raise ValueError("invalid frame")
    end, pos = len(text)-2, 0
    rules = []
    size = len(version.rows)
    while pos < end:
        op = BY_WORD.get(text[pos:pos+2])
        pos += 2
        if op is None:
            raise ValueError("unknown operator")
        parents = []
        for _ in range(1 if op == "not" else 2):
            n = 0
            while True:
                if pos >= end:
                    raise ValueError("missing reference")
                n = n*8 + DIGITS.index(text[pos])
                pos += 2
                if not 1 <= n <= size + len(rules):
                    raise ValueError("zero, leading zero or forward reference")
                if text[pos-1] == "a":
                    break
            if n <= size and version.rows[n-1][0] == "bind":
                raise ValueError("expected an assertion")
            parents.append(n)
        rules.append((op, tuple(parents)))
    return tuple(rules)


@dataclass(frozen=True)
class Result:
    truth: bool | None
    reasons: tuple


@dataclass(frozen=True)
class State:
    version: revision.Version
    rules: tuple
    results: tuple
    affected: tuple

    def evidence(self, number):
        size = len(self.version.rows)
        if type(number) is not int or not size < number <= size + len(self.rules):
            raise ValueError("expected a derived number")
        todo, seen, roots = [number], set(), {}
        while todo:
            i = todo.pop()
            if i in seen:
                continue
            seen.add(i)
            if i <= size:
                roots[i] = self.version.trace[i-1]
            else:
                todo.extend(self.results[i-size-1].reasons)
        return roots


def _evaluate(op, parents, values):
    if op == "not":
        value = values[0]
        return Result(None if value is None else not value, parents)
    decisive = op == "or"
    if decisive in values:
        value = decisive
    elif None in values:
        value = None
    else:
        value = not decisive
    return Result(value, tuple(i for i, v in zip(parents, values) if v is value))


def _build(version, rules, prior=None):
    size = len(version.rows)
    dirty = set(version.affected)
    results, affected = [], []
    for j, (op, parents) in enumerate(rules):
        if prior is not None and dirty.isdisjoint(parents):
            results.append(prior.results[j])
            continue
        values = tuple(version.trace[i-1][2] if i <= size else results[i-size-1].truth
                       for i in parents)
        results.append(_evaluate(op, parents, values))
        dirty.add(size+j+1)
        affected.append(size+j+1)
    return State(version, rules, tuple(results), tuple(affected))


def start(version, text):
    return _build(version, _decode(text, version))


def advance(state, version):
    """Scan all edges once and recompute only descendants of the edit."""
    if version.previous is not state.version:
        raise ValueError("expected the immediate successor of this snapshot")
    return _build(version, state.rules, state)
