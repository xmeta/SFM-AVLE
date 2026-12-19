"""Echo Attribution 0.1 — #36 の公開形式実験。

形式 = 帰属音節+ fa 元の列 検査音節。元の列は #183 または #196 で
元の検査も保持。順に各文に帰属を対応させ、訂正列では一つだけ使う。
子音 k/t は話者0の出典0/1、p/m は話者1の出典0/1。a は表明、i は引用。
例 ta は話者0が出典1に基づき表明、ti は同じ内容を引用する。
引用は unpack で読めるが、この実験では一つでも含めば列全体を実行しない。

実験方針は表現と別。確認した話者、対象の現行版、委任の真正性と
有効性は呼び出し側が保証する。出典は自己申告。検査は認証ではない。
外部から受け取った権限主張を Grant として扱わない。Grant は現行版の
名前と操作に限定した外部入力で、次版に継承しない。並行更新は扱わない。
"""

from dataclasses import dataclass, field

from . import echo_refer as ref, echo_revision as rev, echo_derive as derive


@dataclass(frozen=True)
class Label:
    speaker: int
    source: int
    quoted: bool = False

    def __post_init__(self):
        for value in (self.speaker, self.source):
            if type(value) is not int or value not in (0, 1):
                raise ValueError("unknown participant")
        if type(self.quoted) is not bool:
            raise ValueError("invalid stance")


def pack(labels, text):
    header = "".join("ktpm"[2*t.speaker + t.source] + "ai"[t.quoted] for t in labels)
    if not header or not text:
        raise ValueError("empty attribution")
    return ref._frame(header + "fa" + text)


def unpack(wire):
    if (not isinstance(wire, str) or len(wire) < 8 or len(wire) % 2
            or ref.logic._residue(wire)):
        raise ValueError("invalid attribution")
    labels = []
    for pos in range(0, len(wire)-2, 2):
        if wire[pos:pos+2] == "fa":
            if not labels or pos+2 == len(wire)-2:
                break
            return tuple(labels), wire[pos+2:-2]
        speaker, source = divmod("ktpm".index(wire[pos]), 2)
        labels.append(Label(speaker, source, wire[pos+1] == "i"))
    raise ValueError("missing header or payload")


def _check(labels, speakers):
    for label, actor in zip(labels, speakers, strict=True):
        if type(actor) is not int or actor != label.speaker or label.quoted:
            raise PermissionError("unverified speaker or quotation")


@dataclass(frozen=True, eq=False)
class Record:
    state: derive.State
    labels: tuple
    bindings: tuple
    previous: "Record | None" = field(default=None, repr=False)
    event: str | None = None

    def evidence(self, number):
        # Preserve the original claim even if its binding was edited by another speaker.
        rows = self.state.version.rows
        by_name = dict(self.bindings)
        return {i: (trace, self.labels[i-1], tuple((name, by_name[name]) for name in rows[i-1][1:]))
                for i, trace in self.state.evidence(number).items()}


def start(wire, speakers, worlds, rules, *, ask=None):
    labels, text = unpack(wire)
    rows = ref.decode(text)
    if len(labels) != len(rows):
        raise ValueError("need one attribution per sentence")
    _check(labels, speakers)
    bindings = tuple((row[1], label) for row, label in zip(rows, labels) if row[0] == "bind")
    return Record(derive.start(rev.start(text, worlds, ask=ask), rules), labels, bindings)


@dataclass(frozen=True)
class Grant:
    base: Record
    owner: int
    delegate: int
    name: str
    operation: str

    def __post_init__(self):
        Label(self.owner, self.delegate)
        if self.name not in ref.NAMES or self.operation not in ("correct", "retract"):
            raise ValueError("invalid scope")


@dataclass(frozen=True)
class Request:
    base: Record
    wire: str


def apply(current, request, actor, *, grant=None):
    if current is not request.base:
        raise ValueError("stale or unrelated request")
    labels, text = unpack(request.wire)
    if len(labels) != 1:
        raise ValueError("one label required")
    _check(labels, (actor,))
    name, expr = rev._read(text)
    op = "retract" if expr is None else "correct"
    version = current.state.version
    owner = next((t.speaker for row, t in zip(version.rows, current.labels)
                  if row[0] == "bind" and row[1] == name), None)
    if owner is None:
        raise ValueError("undefined name")
    if actor != owner and (type(grant) is not Grant or
                           grant != Grant(current, owner, actor, name, op)):
        raise PermissionError("outside delegation")
    updated = rev.apply(version, rev.prepare(version, text))
    bindings = tuple((key, labels[0] if key == name else t) for key, t in current.bindings)
    return Record(derive.advance(current.state, updated), current.labels, bindings,
                  current, request.wire)
