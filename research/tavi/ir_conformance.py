"""Cross-format IR conformance & layer separation for Tavi (#239).

Connects `semantic.analyze` and `semantic.selection_warnings` with the #244
finite-world oracle (`binding_oracle.evaluate_node`) and #245 typed dynamic
definitions (`typed_definitions.Session`), while strictly separating:
- Lowering origin (`lowered_common_ir` vs `opaque_legacy`),
- Type/expansion errors (`type_error`),
- Advisory selectional warnings (`selection_warnings`, never rejects),
- Optional finite-world evaluation (`world_status`/`world_error_kind`).
"""
from dataclasses import dataclass
from typing import Any

from .binding_oracle import FiniteWorld, evaluate_node
from .semantic import Meaning, RULES, analyze, selection_warnings
from .typed_definitions import Session as TypedSession
from .unified import WORDS


# Explicit mapping of every embedded tag in `unified.TAGS`.
EMBEDDING_STATUS: dict[str, str] = {
    # Lowered into typed common IR nodes.
    "physical": "lowered_common_ir",
    "compact": "lowered_common_ir",
    "checked16": "lowered_common_ir",
    "checked40": "lowered_common_ir",
    "number": "lowered_common_ir",
    "name": "lowered_common_ir",
    "loan": "lowered_common_ir",
    "scope": "lowered_common_ir",
    "join": "lowered_common_ir",
    "context": "lowered_common_ir",
    # Preserved verbatim as opaque legacy values (not lowered to #244/#245 evaluation).
    "binding": "opaque_legacy",
    "chain": "opaque_legacy",
    "refer": "opaque_legacy",
    "daily": "opaque_legacy",
}

NUMBER_ARITH_OPS = frozenset({"integer", "+", "-", "*", "/", "size"})
NUMBER_PROP_OPS = frozenset({"=", "!=", "<", "<=", ">", ">=", "exact", "min", "max"})

OPAQUE_LEGACY_OPS = frozenset(
    op for op, status in EMBEDDING_STATUS.items() if status == "opaque_legacy"
)

# Unary proposition operators (tense/aspect/modal/degree/wish) excluded from #244 oracle.
UNSUPPORTED_ORACLE_OPS = frozenset(
    WORDS[form][0]
    for form, (res, args) in RULES.items()
    if res == "proposition" and args == ("proposition",) and WORDS[form][0] != "not"
)


@dataclass(frozen=True)
class LayerReport:
    """Strict separation of type errors, advisory warnings, and world evaluation."""

    text: str
    meaning: Meaning | None
    type_error: str | None
    selection_warnings: tuple[tuple[tuple[int, ...], str], ...]
    world_status: str  # "skipped" | "evaluated" | "out_of_scope" | "not_applicable"
    world_value: Any
    world_reason: str | None
    world_error_kind: str | None  # None | "opaque_legacy" | "unsupported_operator" | "unknown_symbol" | "evaluation_error"
    opaque_legacy_ops: tuple[str, ...]


def find_unsupported_oracle_ops(node: Meaning) -> tuple[str, ...]:
    """Return sorted tense/aspect/modal/degree operators unsupported by the #244 oracle."""
    found: set[str] = set()

    def visit(cur: Meaning) -> None:
        if not isinstance(cur, Meaning):
            return
        if cur.op in UNSUPPORTED_ORACLE_OPS:
            found.add(cur.op)
        for arg in cur.args:
            if isinstance(arg, Meaning):
                visit(arg)

    visit(node)
    return tuple(sorted(found))


def find_opaque_legacy_ops(node: Meaning) -> tuple[str, ...]:
    """Return sorted opaque legacy operator names found anywhere inside `node`."""
    found: set[str] = set()

    def visit(cur: Meaning) -> None:
        if not isinstance(cur, Meaning):
            return
        if cur.op in OPAQUE_LEGACY_OPS:
            found.add(cur.op)
        for arg in cur.args:
            if isinstance(arg, Meaning):
                visit(arg)

    visit(node)
    return tuple(sorted(found))


def classify_embedding(node: Meaning) -> str:
    """Classify an embedded `Meaning` node by lowering origin (independent of oracle support).

    Returns `"lowered_common_ir"` or `"opaque_legacy"`. Note that lowered forms
    such as `number` expressions, `scope`, `join`, and `context` are still
    outside the #244 finite-world oracle's evaluation scope.
    """
    if not isinstance(node, Meaning):
        raise ValueError(f"expected Meaning node, got {node!r}")
    if node.op in EMBEDDING_STATUS:
        return EMBEDDING_STATUS[node.op]
    if node.op == "physical8" and node.kind == "property":
        return "lowered_common_ir"
    if node.op in NUMBER_ARITH_OPS and node.kind == "number":
        return "lowered_common_ir"
    if node.op in NUMBER_PROP_OPS and node.kind == "proposition":
        return "lowered_common_ir"
    raise ValueError(f"unclassified embedding operator: {node.kind}/{node.op}")


def _classify_world_error(message: str) -> str:
    lowered = message.lower()
    if "out-of-scope" in lowered or "unsupported" in lowered:
        return "unsupported_operator"
    if "unknown " in lowered:
        return "unknown_symbol"
    return "evaluation_error"


def inspect_layers(
    text: str,
    *,
    world: FiniteWorld | None = None,
    session: TypedSession | None = None,
) -> LayerReport:
    """Analyze a turn while strictly separating:
    1. Hard type/syntax rejection (`type_error`),
    2. Advisory selectional warnings (`selection_warnings`, never rejects),
    3. Optional finite-world evaluation (`world_status`/`world_value`/`world_reason`/`world_error_kind`).
    """
    expanded = text
    if session is not None:
        if not isinstance(session, TypedSession):
            raise ValueError("expected typed_definitions.Session")
        try:
            expanded = session.expand_text(text)
        except ValueError as exc:
            return LayerReport(
                text=text,
                meaning=None,
                type_error=str(exc),
                selection_warnings=(),
                world_status="not_applicable",
                world_value=None,
                world_reason="skipped due to expansion/type error",
                world_error_kind=None,
                opaque_legacy_ops=(),
            )

    try:
        meaning = analyze(expanded)
    except ValueError as exc:
        return LayerReport(
            text=expanded,
            meaning=None,
            type_error=str(exc),
            selection_warnings=(),
            world_status="not_applicable",
            world_value=None,
            world_reason="skipped due to type error",
            world_error_kind=None,
            opaque_legacy_ops=(),
        )

    warnings = selection_warnings(expanded)
    opaque = find_opaque_legacy_ops(meaning)

    if world is None:
        return LayerReport(
            text=expanded,
            meaning=meaning,
            type_error=None,
            selection_warnings=warnings,
            world_status="skipped",
            world_value=None,
            world_reason=None,
            world_error_kind=None,
            opaque_legacy_ops=opaque,
        )

    if opaque:
        return LayerReport(
            text=expanded,
            meaning=meaning,
            type_error=None,
            selection_warnings=warnings,
            world_status="out_of_scope",
            world_value=None,
            world_reason=f"opaque legacy embedding(s) not lowered into #244 oracle: {', '.join(opaque)}",
            world_error_kind="opaque_legacy",
            opaque_legacy_ops=opaque,
        )

    unsupported = find_unsupported_oracle_ops(meaning)
    if unsupported:
        return LayerReport(
            text=expanded,
            meaning=meaning,
            type_error=None,
            selection_warnings=warnings,
            world_status="out_of_scope",
            world_value=None,
            world_reason=f"unsupported operator(s) in #244 oracle: {', '.join(unsupported)}",
            world_error_kind="unsupported_operator",
            opaque_legacy_ops=(),
        )

    try:
        value = evaluate_node(meaning, world)
    except ValueError as exc:
        reason = str(exc)
        return LayerReport(
            text=expanded,
            meaning=meaning,
            type_error=None,
            selection_warnings=warnings,
            world_status="out_of_scope",
            world_value=None,
            world_reason=reason,
            world_error_kind=_classify_world_error(reason),
            opaque_legacy_ops=(),
        )

    return LayerReport(
        text=expanded,
        meaning=meaning,
        type_error=None,
        selection_warnings=warnings,
        world_status="evaluated",
        world_value=value,
        world_reason=None,
        world_error_kind=None,
        opaque_legacy_ops=(),
    )
