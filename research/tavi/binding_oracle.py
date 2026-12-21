"""Finite-world semantic evaluator for Tavi Unified Meaning trees (#244).

Evaluates a well-defined subset of `semantic.Meaning` trees over an explicit
finite world with De Bruijn environment stacks for generalized `ri` relative
clauses (multiple local gaps, self-relations, simultaneous inner/outer refs)
and `da`/`di` desugaring.

Explicitly rejects (raises ValueError) unsupported operators, missing predicates,
unbound De Bruijn indices, and open-world/temporal/modal constructs rather than
guessing or coercing missing values to False.
"""
from dataclasses import dataclass, field
from typing import Any

from .semantic import Meaning, analyze


@dataclass(frozen=True)
class FiniteWorld:
    entities: frozenset[str]
    constants: dict[str, str] = field(default_factory=dict)
    unary: dict[str, frozenset[str]] = field(default_factory=dict)
    binary: dict[str, frozenset[tuple[str, str]]] = field(default_factory=dict)
    props: dict[str, bool] = field(default_factory=dict)

    def __post_init__(self):
        if not self.entities:
            raise ValueError("entities must be nonempty")
        for name, ent in self.constants.items():
            if ent not in self.entities:
                raise ValueError(f"constant {name!r} maps to unknown entity {ent!r}")


def _eval_entity(node: Meaning, world: FiniteWorld, env: tuple[str, ...]) -> frozenset[str]:
    if node.op == "gap":
        idx = node.args[0]
        if type(idx) is not int or idx < 0 or idx >= len(env):
            raise ValueError(f"unbound gap index {idx} at depth {len(env)}")
        return frozenset((env[-1 - idx],))
    if node.op == "relative":
        head_node, body_node = node.args
        candidates = _eval_entity(head_node, world, env)
        return frozenset(
            x for x in candidates
            if _eval_prop(body_node, world, env + (x,))
        )
    if not node.args:
        if node.op in world.unary:
            return frozenset(world.unary[node.op])
        if node.op in world.constants:
            return frozenset((world.constants[node.op],))
        raise ValueError(f"unknown entity/kind in world: {node.op!r}")
    raise ValueError(f"unsupported entity operator: {node.op!r}")


def _eval_prop(node: Meaning, world: FiniteWorld, env: tuple[str, ...]) -> bool:
    op = node.op
    if op == "not":
        return not _eval_prop(node.args[0], world, env)
    if op in ("and", "but"):
        return _eval_prop(node.args[0], world, env) and _eval_prop(node.args[1], world, env)
    if op == "or":
        return _eval_prop(node.args[0], world, env) or _eval_prop(node.args[1], world, env)
    if not node.args:
        if op not in world.props:
            raise ValueError(f"unknown proposition in world: {op!r}")
        return bool(world.props[op])
    if len(node.args) == 1:
        if op not in world.unary:
            raise ValueError(f"unknown unary predicate in world: {op!r}")
        arg_vals = _eval_entity(node.args[0], world, env)
        return any(x in world.unary[op] for x in arg_vals)
    if len(node.args) == 2:
        if op not in world.binary:
            raise ValueError(f"unknown binary predicate in world: {op!r}")
        left_vals = _eval_entity(node.args[0], world, env)
        right_vals = _eval_entity(node.args[1], world, env)
        rel = world.binary[op]
        return any((x, y) in rel for x in left_vals for y in right_vals)
    raise ValueError(f"unsupported proposition operator: {op!r}")


def evaluate_node(node: Meaning, world: FiniteWorld, env: tuple[str, ...] = ()) -> Any:
    """Evaluate a supported `Meaning` node over `world` under De Bruijn `env`."""
    if not isinstance(node, Meaning):
        raise ValueError("expected Meaning node")
    if node.kind == "entity":
        return _eval_entity(node, world, env)
    if node.kind == "proposition":
        return _eval_prop(node, world, env)
    if node.kind == "utterance" and node.op in ("assert", "question") and len(node.args) == 1:
        return (node.op, _eval_prop(node.args[0], world, env))
    raise ValueError(f"out-of-scope meaning kind/op for finite oracle: {node.kind}/{node.op}")


def evaluate(text: str, world: FiniteWorld) -> Any:
    """Parse, type-check via `semantic.analyze`, and evaluate over `world`."""
    return evaluate_node(analyze(text), world)
