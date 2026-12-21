"""Typed, non-recursive dynamic concept definitions with lexicon-state sync (#245).

Additive research module complementing `definitions.py`, `spoken.py`, and
`unified_context.py` without modifying fixed contracts or official scores.
All definitions compile to `semantic.Meaning` as the common IR, strictly
separated from De Bruijn `gap` bindings, and carry a deterministic SHA-256
lexicon-state digest (including optional canonical Unified `surface` strings)
so missing, mismatched, or reordered definitions are explicitly rejected across
spoken and dialogue boundaries.
"""
from dataclasses import dataclass
import hashlib
import json
import re
from typing import Any

from . import spoken
from .dialogue_person import Frame
from .semantic import E, Meaning, RULES, analyze
from .unified import WORDS, parse, render


_NAME = re.compile(r"(?:[bcdfghjklmnpqrstvwxyz][aiueo]){1,4}")
ALLOWED_KINDS = frozenset({"entity", "proposition", "time", "number"})
ALLOWED_CATEGORIES = frozenset({"entity", "unary_predicate", "binary_relation", "function"})
MAX_DEFS = 64
MAX_NODES = 256


def _build_op_signatures() -> dict[str, tuple[str, tuple[tuple[str, ...], ...]]]:
    sigs: dict[str, tuple[str, tuple[tuple[str, ...], ...]]] = {}
    for form, (res, inputs) in RULES.items():
        if form in ("da", "di"):
            # `semantic._visit` desugars da/di directly to `relative` with `designed_for`/`contains`.
            continue
        op = WORDS[form][0]
        if op == "receive":
            # `semantic._visit` normalizes `receive` to `give`.
            continue
        norm_inputs = tuple(t if isinstance(t, tuple) else (t,) for t in inputs)
        sigs[op] = (res, norm_inputs)
    sigs["relative"] = ("entity", (("entity",), ("proposition",)))
    sigs["designed_for"] = ("proposition", (("entity",), ("entity",)))
    sigs["contains"] = ("proposition", (("entity",), ("entity",)))
    return sigs


_OP_SIGNATURES = _build_op_signatures()


class UnknownAtomError(ValueError):
    """Raised when a definition tries to introduce an ungrounded atomic concept."""


def _validate_session_id(session_id: str) -> str:
    if (
        type(session_id) is not str
        or not 1 <= len(session_id) <= 23
        or "#" in session_id
        or not all("!" <= c <= "~" for c in session_id)
    ):
        raise ValueError("session_id must be 1..23 printable ASCII chars without '#'")
    return session_id


def _validate_name(name: str) -> str:
    if type(name) is not str or not _NAME.fullmatch(name):
        raise ValueError("expected a name of one to four CV syllables")
    return name


def _serialize_arg(value: Any) -> Any:
    if isinstance(value, Meaning):
        return _serialize_meaning(value)
    if type(value) in (str, int, bool):
        return value
    if isinstance(value, tuple):
        return [_serialize_arg(v) for v in value]
    raise ValueError(f"unsupported IR leaf value: {value!r}")


def _serialize_meaning(node: Meaning) -> dict[str, Any]:
    return {
        "kind": node.kind,
        "op": node.op,
        "args": [_serialize_arg(a) for a in node.args],
    }


def _count_nodes(node: Meaning) -> int:
    total = 1
    for arg in node.args:
        if isinstance(arg, Meaning):
            total += _count_nodes(arg)
    return total


def _validate_ir(
    node: Meaning,
    params: tuple[str, ...],
    depth: int,
    budget: list[int],
) -> None:
    """Recursively validate operator registration, arity, child kinds, and bindings."""
    if not isinstance(node, Meaning):
        raise ValueError(f"expected Meaning node, got {node!r}")
    if type(node.args) is not tuple:
        raise ValueError(f"Meaning.args must be a tuple, got {type(node.args).__name__}")
    budget[0] += 1
    if budget[0] > MAX_NODES:
        raise ValueError(f"IR exceeds max node limit ({MAX_NODES})")

    op = node.op
    if op == "param":
        if len(node.args) != 1 or type(node.args[0]) is not int:
            raise ValueError("param requires exactly one integer index")
        idx = node.args[0]
        if idx < 0 or idx >= len(params):
            raise ValueError(f"param index {idx} out of range for arity {len(params)}")
        if node.kind != params[idx]:
            raise ValueError(f"param({idx}) kind {node.kind!r} does not match declared {params[idx]!r}")
        return

    if op == "gap":
        if len(node.args) != 1 or type(node.args[0]) is not int:
            raise ValueError("gap requires exactly one integer index")
        idx = node.args[0]
        if idx < 0 or idx >= depth:
            raise ValueError(f"unbound gap index {idx} at depth {depth}")
        if node.kind != "entity":
            raise ValueError(f"gap kind must be 'entity', got {node.kind!r}")
        return

    if op == "integer":
        if node.kind != "number" or len(node.args) != 1 or type(node.args[0]) is not int:
            raise ValueError("integer requires kind 'number' and one int arg")
        return

    if op == "participant":
        if node.kind != "entity" or len(node.args) != 1 or type(node.args[0]) is not str:
            raise ValueError("participant requires kind 'entity' and one str arg")
        return

    if op == "calendar_day":
        if node.kind != "time" or len(node.args) != 1 or type(node.args[0]) is not str:
            raise ValueError("calendar_day requires kind 'time' and one str arg")
        return

    if op in ("name", "loan"):
        if node.kind != "entity" or len(node.args) != 1 or type(node.args[0]) is not str:
            raise ValueError(f"{op} requires kind 'entity' and one str arg")
        return

    sig = _OP_SIGNATURES.get(op)
    if sig is None:
        raise ValueError(f"unknown or unregistered IR operator: {op!r}")
    expected_result, expected_args = sig
    if node.kind != expected_result:
        raise ValueError(f"operator {op!r} requires kind {expected_result!r}, got {node.kind!r}")
    if len(node.args) != len(expected_args):
        raise ValueError(f"operator {op!r} expects {len(expected_args)} args, got {len(node.args)}")
    for i, (arg, allowed_kinds) in enumerate(zip(node.args, expected_args)):
        if not isinstance(arg, Meaning):
            raise ValueError(f"operator {op!r} arg {i} must be a Meaning node, got {arg!r}")
        next_depth = depth + 1 if (op == "relative" and i == 1) else depth
        _validate_ir(arg, params, next_depth, budget)
        if arg.kind not in allowed_kinds:
            raise ValueError(
                f"operator {op!r} arg {i} expected kind in {allowed_kinds}, got {arg.kind!r}"
            )


def _freeze_ir(node: Meaning) -> Meaning:
    """Return a fresh deep copy with strict `tuple` args to isolate stored/returned IR."""
    new_args = tuple(
        _freeze_ir(a) if isinstance(a, Meaning) else a
        for a in node.args
    )
    return Meaning(node.kind, node.op, new_args)


def _instantiate(node: Meaning, args: tuple[Meaning, ...], budget: list[int]) -> Meaning:
    if node.op == "param":
        chosen = args[node.args[0]]
        budget[0] += _count_nodes(chosen)
        if budget[0] > MAX_NODES:
            raise ValueError(f"expanded IR exceeds max node limit ({MAX_NODES})")
        return chosen
    budget[0] += 1
    if budget[0] > MAX_NODES:
        raise ValueError(f"expanded IR exceeds max node limit ({MAX_NODES})")
    new_args = tuple(
        _instantiate(a, args, budget) if isinstance(a, Meaning) else a
        for a in node.args
    )
    return Meaning(node.kind, node.op, new_args)


def param(index: int, kind: str = E) -> Meaning:
    """Create a typed parameter placeholder distinct from De Bruijn `gap`."""
    if type(index) is not int or index < 0:
        raise ValueError("param index must be a non-negative int")
    if kind not in ALLOWED_KINDS:
        raise ValueError(f"unsupported param kind: {kind!r}")
    return Meaning(kind, "param", (index,))


@dataclass(frozen=True)
class Definition:
    def_id: str
    name: str
    category: str
    params: tuple[str, ...]
    return_kind: str
    body: Meaning
    origin: str = "composition"
    surface: str | None = None


@dataclass(frozen=True)
class LexiconSnapshot:
    session_id: str
    state_digest: str
    entries: tuple[Definition, ...]


@dataclass(frozen=True)
class TypedTurnFrame:
    session_id: str
    state_digest: str
    frame: str


def _compute_digest(session_id: str, entries: tuple[Definition, ...]) -> str:
    payload = {
        "session_id": session_id,
        "entries": [
            {
                "def_id": e.def_id,
                "name": e.name,
                "category": e.category,
                "params": list(e.params),
                "return_kind": e.return_kind,
                "origin": e.origin,
                "surface": e.surface,
                "body": _serialize_meaning(e.body),
            }
            for e in entries
        ],
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _spoken_session_tag(session_id: str, state_digest: str) -> str:
    return f"{session_id}#{state_digest[:8]}"


class Session:
    """Ordered session of typed, non-recursive dynamic definitions."""

    def __init__(self, session_id: str = "default"):
        self.session_id = _validate_session_id(session_id)
        self._entries: list[Definition] = []
        self._by_name: dict[str, Definition] = {}
        self._by_id: dict[str, Definition] = {}

    def state_digest(self) -> str:
        return _compute_digest(self.session_id, tuple(self._entries))

    def snapshot(self) -> LexiconSnapshot:
        entries = tuple(self._entries)
        return LexiconSnapshot(
            session_id=self.session_id,
            state_digest=_compute_digest(self.session_id, entries),
            entries=entries,
        )

    def assert_state(self, session_id: str, state_digest: str) -> None:
        if session_id != self.session_id:
            raise ValueError(f"session mismatch: expected {self.session_id!r}, got {session_id!r}")
        expected = self.state_digest()
        if state_digest != expected:
            raise ValueError(f"lexicon state mismatch: expected {expected[:12]}, got {str(state_digest)[:12]}")

    def sync_from(self, snapshot: LexiconSnapshot) -> None:
        """Atomically validate and apply ordered definitions from a verified snapshot."""
        if not isinstance(snapshot, LexiconSnapshot):
            raise ValueError("expected LexiconSnapshot")
        if snapshot.session_id != self.session_id:
            raise ValueError(f"cross-session sync rejected: {snapshot.session_id!r} != {self.session_id!r}")
        if not isinstance(snapshot.entries, tuple):
            raise ValueError("snapshot.entries must be a tuple")
        recomputed = _compute_digest(snapshot.session_id, snapshot.entries)
        if snapshot.state_digest != recomputed:
            raise ValueError("snapshot digest mismatch")
        if len(snapshot.entries) < len(self._entries):
            raise ValueError("snapshot is missing existing definitions")
        for existing, incoming in zip(self._entries, snapshot.entries):
            if existing != incoming:
                raise ValueError("lexicon history order or content mismatch")

        # Validate all incoming entries in an isolated staging session before committing.
        staging = Session(self.session_id)
        for existing in self._entries:
            staging._entries.append(existing)
            staging._by_name[existing.name] = existing
            staging._by_id[existing.def_id] = existing

        for entry in snapshot.entries[len(self._entries):]:
            if not isinstance(entry, Definition):
                raise ValueError(f"expected Definition entry, got {entry!r}")
            staging.define(
                entry.name,
                entry.category,
                entry.params,
                entry.return_kind,
                entry.body,
                def_id=entry.def_id,
                origin=entry.origin,
                surface=entry.surface,
            )

        # Atomic commit after full validation succeeds.
        self._entries = staging._entries
        self._by_name = staging._by_name
        self._by_id = staging._by_id

    def define(
        self,
        name: str,
        category: str,
        params: tuple[str, ...],
        return_kind: str,
        body: Meaning,
        *,
        def_id: str | None = None,
        origin: str = "composition",
        surface: str | None = None,
    ) -> Definition:
        if origin != "composition":
            raise UnknownAtomError(
                f"ungrounded atomic concept {name!r} requires external acquisition (origin={origin!r})"
            )
        _validate_name(name)
        if name in self._by_name:
            raise ValueError(f"redefinition rejected: {name!r} already defined")
        if len(self._entries) >= MAX_DEFS:
            raise ValueError(f"session reached max definitions ({MAX_DEFS})")
        if category not in ALLOWED_CATEGORIES:
            raise ValueError(f"unsupported definition category: {category!r}")
        if return_kind not in ALLOWED_KINDS:
            raise ValueError(f"unsupported return kind: {return_kind!r}")
        if not isinstance(params, tuple) or any(k not in ALLOWED_KINDS for k in params):
            raise ValueError("params must be a tuple of allowed kinds")
        if category == "entity" and (params != () or return_kind != "entity"):
            raise ValueError("entity definition requires () -> entity")
        if category == "unary_predicate" and (params != ("entity",) or return_kind != "proposition"):
            raise ValueError("unary_predicate requires (entity,) -> proposition")
        if category == "binary_relation" and (params != ("entity", "entity") or return_kind != "proposition"):
            raise ValueError("binary_relation requires (entity, entity) -> proposition")
        if category == "function" and not params:
            raise ValueError("function definition requires at least one parameter")
        if not isinstance(body, Meaning) or body.kind != return_kind:
            raise ValueError(f"body kind must match return_kind {return_kind!r}")

        if surface is not None:
            if type(surface) is not str or not surface or category != "entity":
                raise ValueError("surface is only supported for non-empty 0-arg entity definitions")
            full_turn = f"va {surface}"
            if render(parse(full_turn)) != full_turn:
                raise ValueError("surface must be canonical Unified spelling")
            if analyze(full_turn) != body:
                raise ValueError("surface does not match definition IR body")

        resolved_id = def_id if def_id is not None else f"def-{len(self._entries) + 1}-{name}"
        if type(resolved_id) is not str or not resolved_id or resolved_id in self._by_id:
            raise ValueError(f"invalid or duplicate def_id: {resolved_id!r}")

        _validate_ir(body, params, depth=0, budget=[0])
        frozen_body = _freeze_ir(body)
        entry = Definition(
            def_id=resolved_id,
            name=name,
            category=category,
            params=params,
            return_kind=return_kind,
            body=frozen_body,
            origin=origin,
            surface=surface,
        )
        self._entries.append(entry)
        self._by_name[name] = entry
        self._by_id[resolved_id] = entry
        return entry

    def expand_text(self, text: str) -> str:
        """Substitute whole @words outside JSON-quoted strings using 0-arg text definitions."""
        if type(text) is not str or len(text) > 8192 or not text.startswith("va "):
            raise ValueError("expected a Unified turn starting with 'va '")
        pos = 0
        pieces: list[str] = []
        length = 0
        while pos < len(text):
            if text[pos] == '"':
                _, end = json.JSONDecoder().raw_decode(text, pos)
            else:
                end = text.find(" ", pos)
                if end == -1:
                    end = len(text)
            word = text[pos:end]
            if word.startswith("@"):
                target = word[1:]
                if target not in self._by_name:
                    raise ValueError(f"undefined term: {target!r}")
                entry = self._by_name[target]
                if entry.params:
                    raise ValueError(f"term {target!r} requires {len(entry.params)} arguments")
                if entry.surface is None:
                    raise ValueError(f"term {target!r} has no surface Unified expansion")
                word = entry.surface
            if not word or (end < len(text) and (text[end] != " " or end + 1 == len(text))):
                raise ValueError("invalid word boundary")
            length += len(word) + bool(pieces)
            if length > 8192:
                raise ValueError("expanded turn too long")
            pieces.append(word)
            pos = end + 1
        expanded = " ".join(pieces)
        analyze(expanded)
        return expanded

    def define_from_text(self, name: str, text: str, *, def_id: str | None = None) -> Definition:
        """Define a 0-arg entity from a closed Unified text turn (non-recursive)."""
        _validate_name(name)
        if name in self._by_name:
            raise ValueError(f"redefinition rejected: {name!r} already defined")
        expanded = self.expand_text(text)
        if render(parse(expanded)) != expanded:
            raise ValueError("canonical Unified spelling required")
        meaning = analyze(expanded)
        if meaning.kind != "entity":
            raise ValueError("define_from_text requires an entity-typed Unified expression")
        return self.define(
            name,
            "entity",
            (),
            "entity",
            meaning,
            def_id=def_id,
            surface=expanded[3:],
        )

    def call(self, name: str, *args: Meaning) -> Meaning:
        """Instantiate a typed definition into a validated common `Meaning` IR tree."""
        if name not in self._by_name:
            raise ValueError(f"undefined term: {name!r}")
        entry = self._by_name[name]
        if len(args) != len(entry.params):
            raise ValueError(f"{name!r} expects {len(entry.params)} args, got {len(args)}")
        frozen_args = []
        for i, (arg, expected_kind) in enumerate(zip(args, entry.params)):
            if not isinstance(arg, Meaning):
                raise ValueError(f"argument {i} must be a Meaning node")
            # Validate recursively with params=(), depth=0 to reject unbound param/gap and unknown ops.
            _validate_ir(arg, params=(), depth=0, budget=[0])
            if arg.kind != expected_kind:
                raise ValueError(f"argument {i} expected kind {expected_kind!r}, got {arg.kind!r}")
            frozen_args.append(_freeze_ir(arg))
        return _instantiate(entry.body, tuple(frozen_args), budget=[0])


def encode_synced_turn(session: Session, speaker: str, listener: str, text: str) -> TypedTurnFrame:
    """Expand session terms (outside quotes), enforce canonical Unified, and seal with state digest.

    Note: The current spoken path expands references before transmission rather
    than sending compressed `@name` tokens over the wire.
    """
    expanded = session.expand_text(text)
    if render(parse(expanded)) != expanded:
        raise ValueError("canonical Unified spelling required")
    digest = session.state_digest()
    tag = _spoken_session_tag(session.session_id, digest)
    frame = spoken.spell(tag, speaker, listener, expanded)
    return TypedTurnFrame(session_id=session.session_id, state_digest=digest, frame=frame)


def decode_synced_turn(typed_frame: TypedTurnFrame, receiver: Session) -> tuple[str, str, str, Meaning]:
    """Verify session ID, full lexicon digest, and spoken checksum before returning common IR."""
    if not isinstance(typed_frame, TypedTurnFrame):
        raise ValueError("expected TypedTurnFrame")
    receiver.assert_state(typed_frame.session_id, typed_frame.state_digest)
    tag = _spoken_session_tag(receiver.session_id, receiver.state_digest())
    speaker, listener, body = spoken.hear(typed_frame.frame, session=tag)
    return speaker, listener, body, analyze(body)


def _ground_participants(node: Meaning, speaker: str, listener: str) -> Meaning:
    if node.op in ("i", "you"):
        return Meaning(E, "participant", (speaker if node.op == "i" else listener,))
    new_args = tuple(
        _ground_participants(a, speaker, listener) if isinstance(a, Meaning) else a
        for a in node.args
    )
    return Meaning(node.kind, node.op, new_args)


def resolve_synced_turn(
    frame: Frame,
    speaker_session: Session,
    listener_session: Session,
    text: str,
) -> Meaning:
    """Verify both dialogue endpoints share identical lexicon state, then ground into common IR."""
    if type(frame) is not Frame:
        raise ValueError("explicit A/B Frame required")
    listener_session.assert_state(speaker_session.session_id, speaker_session.state_digest())
    expanded = speaker_session.expand_text(text)
    return _ground_participants(analyze(expanded), frame.speaker, frame.listener)


def breakeven_report(
    def_cost_D: int,
    normal_len_L: int,
    ref_len_l: int,
    *,
    uses_n: int = 0,
    sync_cost: int = 0,
    repair_cost: int = 0,
) -> dict[str, Any]:
    """Evaluate hypothetical arithmetic break-even `n * (L - l) > D + sync_cost + repair_cost`.

    This is an analytical cost model over caller-supplied parameters, not a
    measured compression result for `encode_synced_turn` (which currently sends
    fully expanded text over `spoken.py`).
    """
    for label, val in (
        ("def_cost_D", def_cost_D),
        ("normal_len_L", normal_len_L),
        ("ref_len_l", ref_len_l),
        ("uses_n", uses_n),
        ("sync_cost", sync_cost),
        ("repair_cost", repair_cost),
    ):
        if type(val) is not int or val < 0:
            raise ValueError(f"{label} must be a non-negative int")
    overhead = def_cost_D + sync_cost + repair_cost
    per_use_saving = normal_len_L - ref_len_l
    net_saving = uses_n * per_use_saving - overhead
    min_uses = (overhead // per_use_saving) + 1 if per_use_saving > 0 else None
    return {
        "overhead": overhead,
        "per_use_saving": per_use_saving,
        "uses_n": uses_n,
        "net_saving": net_saving,
        "profitable": net_saving > 0,
        "min_uses_to_break_even": min_uses,
    }
