"""Echo Revision 0.1 — 確定済みの Echo Refer 一列に対する訂正と撤回。

ma 名前 式 は導入時点の世界で一意な別記述に訂正する。mi 名前 は
その名前を撤回する。末尾に検査音節を付ける。訂正は同じ名前での
再確定にも使える。元の発言・回答を上書きせず、各断定の世界は不変。
撤回後は該当IDと依存する真偽に None を置く。偽とは区別する。

使用例
    base = start(text, worlds)
    edit = prepare(base, correction("ta", expr))
    current = apply(base, edit)
    original = current.previous

対象版は同期セッション内のオブジェクト同一性で指定。呼出側が最新の
版を渡す。語形単独に履歴IDや権限は含まない。並行書込制御・永続化・
外部の推論グラフの更新は対象外。別の列形式として明示的に扱う。
"""

from dataclasses import dataclass, field

from . import echo_refer as ref, echo_plain_join as join


@dataclass(frozen=True, eq=False)
class Version:
    text: str
    worlds: tuple
    rows: tuple
    trace: tuple
    previous: "Version | None" = field(default=None, repr=False)
    event: str | None = None
    affected: tuple = ()


@dataclass(frozen=True)
class Edit:
    base: Version
    text: str


def start(text, worlds, *, ask=None):
    rows = ref.decode(text)
    masks = tuple(mask for _, mask in zip(rows, worlds, strict=True))
    return Version(text, masks, rows, ref.interpret(text, masks, ask=ask))


def correction(name, expr):
    if name not in ref.NAMES:
        raise ValueError("unknown name")
    return ref._frame("ma" + name + join._header(expr))


def retract(name):
    if name not in ref.NAMES:
        raise ValueError("unknown name")
    return ref._frame("mi" + name)


def _read(text):
    if (not isinstance(text, str) or len(text) < 6 or len(text) % 2
            or ref.logic._residue(text) or text[2:4] not in ref.NAMES):
        raise ValueError("invalid revision frame")
    if text[:2] == "mi" and len(text) == 6:
        return text[2:4], None
    if text[:2] != "ma":
        raise ValueError("invalid operation")
    expr, end = join.read_expression(text[:-2], 4)
    if end != len(text)-2:
        raise ValueError("trailing expression")
    return text[2:4], expr


def prepare(base, text):
    _read(text)
    return Edit(base, text)


def apply(current, edit):
    """Return a new snapshot. affected uses one-based original sentence numbers."""
    if current is not edit.base:
        raise ValueError("wrong session or stale version")
    name, expr = _read(edit.text)
    ids = {row[1]: item[1][0] for row, item in zip(current.rows, current.trace)
           if row[0] == "bind"}
    if name not in ids:
        raise ValueError("undefined name")
    trace = list(current.trace)
    affected = []
    for i, (row, mask) in enumerate(zip(current.rows, current.worlds, strict=True)):
        op, *args = row
        if op == "bind":
            if args[0] != name:
                continue
            if expr is None:
                if ids[name] is None:
                    raise ValueError("already retracted")
                ids[name] = None
            else:
                bits = join._extension(expr, mask)
                if bits not in (1, 2):
                    raise ref.BindingError("ambiguous" if bits else "absent", i+1)
                ids[name] = bits - 1
            trace[i] = (op, (ids[name],), None)
        elif name in args:
            resolved = tuple(ids[key] for key in args)
            truth = None
            if None not in resolved:
                if op == "r":
                    bit = 4 + 2*resolved[0] + resolved[1]
                else:
                    bit = resolved[0] + (2 if op == "s" else 0)
                truth = bool(mask & (1 << bit))
            trace[i] = (op, resolved, truth)
        else:
            continue
        affected.append(i+1)
    return Version(current.text, current.worlds, current.rows, tuple(trace),
                   current, edit.text, tuple(affected))
