"""Typed, non-recursive dynamic concept definitions with lexicon-state sync (#245).

Additive research module complementing `definitions.py`, `spoken.py`, and
`unified_context.py` without modifying fixed contracts or official scores.
All definitions compile to `semantic.Meaning` as the common IR, strictly
separated from De Bruijn `gap` bindings, and carry a deterministic SHA-256
lexicon-state digest so missing, mismatched, or reordered definitions are
explicitly rejected across spoken and dialogue boundaries.
"""
from dataclasses import dataclass
import hashlib
import json
import re
from typing import Any

from . import spoken
from .dialogue_person import Frame
from .semantic import E, Meaning, analyze
from .unified import parse, render


_NAME = re.compile(r"(?:[bcdfghjklmnpqrstvwxyz][aiueo]){1,4}")
ALLOWED_KINDS = frozenset({"entity", "proposition", "time", "number"})
ALLOWED_CATEGORIES = frozenset({"entity", "unary_predicate", "binary_relation", "function"})
MAX_DEFS = 64
MAX_NODES = 256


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


def _validate_body(node: Meaning, params: tuple[str, ...], depth: int, budget: list[int]) -> None:
    if not isinstance(node, Meaning):
        raise ValueError(f"expected Meaning node, got {node!r}")
    budget[0] += 1
    if budget[0] > MAX_NODES:
        raise ValueError(f"definition body exceeds max node limit ({MAX_NODES})")
    if node.op == "param":
        if len(node.args) != 1 or type(node.args[0]) is not int:
            raise ValueError("param requires exactly one integer index")
        idx = node.args[0]
        if idx < 0 or idx >= len(params):
            raise ValueError(f"param index {idx} out of range for arity {len(params)}")
        if node.kind != params[idx]:
            raise ValueError(f"param({idx}) kind {node.kind!r} does not match declared {params[idx]!r}")
        return
    if node.op == "gap":
        if len(node.args) != 1 or type(node.args[0]) is not int:
            raise ValueError("gap requires exactly one integer index")
        idx = node.args[0]
        if idx < 0 or idx >= depth:
            raise ValueError(f"unbound gap index {idx} at depth {depth}")
        return
    for i, arg in enumerate(node.args):
        if isinstance(arg, Meaning):
            next_depth = depth + 1 if (node.op == "relative" and i == 1) else depth
            _validate_body(arg, params, next_depth, budget)
        elif type(arg) not in (str, int, bool):
            raise ValueError(f"unsupported IR argument {arg!r} in {node.op!r}")


def _check_closed_gaps(node: Meaning, depth: int = 0) -> None:
    if node.op == "gap":
        if len(node.args) != 1 or type(node.args[0]) is not int or node.args[0] >= depth or node.args[0] < 0:
            raise ValueError("cannot substitute open gap into definition call (capture risk)")
        return
    for i, arg in enumerate(node.args):
        if isinstance(arg, Meaning):
            _check_closed_gaps(arg, depth + 1 if (node.op == "relative" and i == 1) else depth)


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
        """Synchronize strictly ordered definitions from a verified snapshot."""
        if not isinstance(snapshot, LexiconSnapshot):
            raise ValueError("expected LexiconSnapshot")
        if snapshot.session_id != self.session_id:
            raise ValueError(f"cross-session sync rejected: {snapshot.session_id!r} != {self.session_id!r}")
        recomputed = _compute_digest(snapshot.session_id, snapshot.entries)
        if snapshot.state_digest != recomputed:
            raise ValueError("snapshot digest mismatch")
        if len(snapshot.entries) < len(self._entries):
            raise ValueError("snapshot is missing existing definitions")
        for existing, incoming in zip(self._entries, snapshot.entries):
            if existing != incoming:
                raise ValueError("lexicon history order or content mismatch")
        for entry in snapshot.entries[len(self._entries):]:
            self.define(
                entry.name,
                entry.category,
                entry.params,
                entry.return_kind,
                entry.body,
                def_id=entry.def_id,
                origin=entry.origin,
            )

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

        resolved_id = def_id if def_id is not None else f"def-{len(self._entries) + 1}-{name}"
        if type(resolved_id) is not str or not resolved_id or resolved_id in self._by_id:
            raise ValueError(f"invalid or duplicate def_id: {resolved_id!r}")

        _validate_body(body, params, depth=0, budget=[0])
        entry = Definition(
            def_id=resolved_id,
            name=name,
            category=category,
            params=params,
            return_kind=return_kind,
            body=body,
            origin=origin,
        )
        self._entries.append(entry)
        self._by_name[name] = entry
        self._by_id[resolved_id] = entry
        return entry

    def expand_text(self, text: str) -> str:
        """Substitute whole @words outside JSON-quoted strings using 0-arg text definitions.

        This helper only expands literal Unified surface tokens stored by
        `define_from_text`. Quoted payloads like `"A @mi B"` are never touched.
        """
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
                surface = self._text_surfaces.get(target)
                if surface is None:
                    raise ValueError(f"term {target!r} has no surface Unified expansion")
                word = surface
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

    @property
    def _text_surfaces(self) -> dict[str, str]:
        if not hasattr(self, "_surfaces_map"):
            self._surfaces_map: dict[str, str] = {}
        return self._surfaces_map

    def define_from_text(self, name: str, text: str, *, def_id: str | None = None) -> Definition:
        """Define a 0-arg entity from a closed Unified text turn (non-recursive)."""
        _validate_name(name)
        if name in self._by_name:
            raise ValueError(f"redefinition rejected: {name!r} already defined")
        expanded = self.expand_text(text)
        meaning = analyze(expanded)
        if meaning.kind != "entity":
            raise ValueError("define_from_text requires an entity-typed Unified expression")
        entry = self.define(name, "entity", (), "entity", meaning, def_id=def_id)
        self._text_surfaces[name] = expanded[3:]
        return entry

    def call(self, name: str, *args: Meaning) -> Meaning:
        """Instantiate a typed definition into a common `Meaning` IR tree."""
        if name not in self._by_name:
            raise ValueError(f"undefined term: {name!r}")
        entry = self._by_name[name]
        if len(args) != len(entry.params):
            raise ValueError(f"{name!r} expects {len(entry.params)} args, got {len(args)}")
        for i, (arg, expected_kind) in enumerate(zip(args, entry.params)):
            if not isinstance(arg, Meaning):
                raise ValueError(f"argument {i} must be a Meaning node")
            if arg.kind != expected_kind:
                raise ValueError(f"argument {i} expected kind {expected_kind!r}, got {arg.kind!r}")
            _check_closed_gaps(arg, depth=0)
        return _instantiate(entry.body, args, budget=[0])


def encode_synced_turn(session: Session, speaker: str, listener: str, text: str) -> TypedTurnFrame:
    """Expand session terms (outside quotes), enforce canonical Unified, and seal with state digest."""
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
    """Evaluate `n * (L - l) > D + sync_cost + repair_cost` for dynamic definitions."""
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
