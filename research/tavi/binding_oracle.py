"""Finite-world semantic evaluator for Tavi Unified Meaning trees (#244).

Evaluates a well-defined subset of `semantic.Meaning` trees over an explicit,
immutable finite world with De Bruijn environment stacks for generalized `ri`
relative clauses (multiple local gaps, self-relations, simultaneous inner/outer
refs) and `da`/`di` desugaring.

Performs a full pre-evaluation validation pass so short-circuit Boolean ops
(`and`/`but`/`or`) and empty-candidate `relative` heads cannot mask unknown
predicates, unbound gaps, or out-of-scope operators.
"""
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping

from .semantic import Meaning, analyze


@dataclass(frozen=True)
class FiniteWorld:
    entities: frozenset[str]
    constants: Mapping[str, str] = field(default_factory=dict)
    unary: Mapping[str, frozenset[str]] = field(default_factory=dict)
    binary: Mapping[str, frozenset[tuple[str, str]]] = field(default_factory=dict)
    props: Mapping[str, bool] = field(default_factory=dict)

    def __post_init__(self):
        entities = frozenset(self.entities)
        if not entities:
            raise ValueError("entities must be nonempty")
        if any(type(e) is not str for e in entities):
            raise ValueError("entities must be strings")

        constants = dict(self.constants)
        for name, ent in constants.items():
            if ent not in entities:
                raise ValueError(f"constant {name!r} maps to unknown entity {ent!r}")

        unary = {}
        for name, members in self.unary.items():
            frozen = frozenset(members)
            outside = frozen - entities
            if outside:
                raise ValueError(f"unary predicate {name!r} contains out-of-domain entities: {sorted(outside)}")
            unary[name] = frozen

        binary = {}
        for name, pairs in self.binary.items():
            frozen_pairs = set()
            for pair in pairs:
                if not isinstance(pair, tuple) or len(pair) != 2:
                    raise ValueError(f"binary predicate {name!r} expects 2-tuples")
                x, y = pair
                if x not in entities or y not in entities:
                    raise ValueError(f"binary predicate {name!r} contains out-of-domain pair: {pair!r}")
                frozen_pairs.add((x, y))
            binary[name] = frozenset(frozen_pairs)

        overlap = set(constants) & set(unary)
        if overlap:
            raise ValueError(f"ambiguous names in both constants and unary: {sorted(overlap)}")

        props = dict(self.props)
        for name, value in props.items():
            if type(value) is not bool:
                raise ValueError(f"proposition {name!r} must be a strict bool")

        object.__setattr__(self, "entities", entities)
        object.__setattr__(self, "constants", MappingProxyType(constants))
        object.__setattr__(self, "unary", MappingProxyType(unary))
        object.__setattr__(self, "binary", MappingProxyType(binary))
        object.__setattr__(self, "props", MappingProxyType(props))


def _validate_entity(node: Meaning, world: FiniteWorld, depth: int) -> None:
    if not isinstance(node, Meaning) or node.kind != "entity":
        raise ValueError(f"expected entity Meaning node, got {node!r}")
    if node.op == "gap":
        if len(node.args) != 1:
            raise ValueError("gap requires exactly one index")
        idx = node.args[0]
        if type(idx) is not int or idx < 0 or idx >= depth:
            raise ValueError(f"unbound gap index {idx} at depth {depth}")
        return
    if node.op == "relative":
        if len(node.args) != 2:
            raise ValueError("relative requires head and body")
        head_node, body_node = node.args
        _validate_entity(head_node, world, depth)
        _validate_prop(body_node, world, depth + 1)
        return
    if not node.args:
        if node.op in world.unary or node.op in world.constants:
            return
        raise ValueError(f"unknown entity/kind in world: {node.op!r}")
    raise ValueError(f"unsupported entity operator: {node.op!r}")


def _validate_prop(node: Meaning, world: FiniteWorld, depth: int) -> None:
    if not isinstance(node, Meaning) or node.kind != "proposition":
        raise ValueError(f"expected proposition Meaning node, got {node!r}")
    op = node.op
    if op == "not":
        if len(node.args) != 1:
            raise ValueError("not requires one proposition")
        _validate_prop(node.args[0], world, depth)
        return
    if op in ("and", "but", "or"):
        if len(node.args) != 2:
            raise ValueError(f"{op} requires two propositions")
        _validate_prop(node.args[0], world, depth)
        _validate_prop(node.args[1], world, depth)
        return
    if not node.args:
        if op not in world.props:
            raise ValueError(f"unknown proposition in world: {op!r}")
        return
    if len(node.args) == 1:
        if op not in world.unary:
            raise ValueError(f"unknown unary predicate in world: {op!r}")
        _validate_entity(node.args[0], world, depth)
        return
    if len(node.args) == 2:
        if op not in world.binary:
            raise ValueError(f"unknown binary predicate in world: {op!r}")
        _validate_entity(node.args[0], world, depth)
        _validate_entity(node.args[1], world, depth)
        return
    raise ValueError(f"unsupported proposition operator: {op!r}")


def validate_node(node: Meaning, world: FiniteWorld, depth: int = 0) -> None:
    """Validate the entire supported Meaning tree before any short-circuit evaluation."""
    if not isinstance(node, Meaning):
        raise ValueError("expected Meaning node")
    if node.kind == "entity":
        _validate_entity(node, world, depth)
        return
    if node.kind == "proposition":
        _validate_prop(node, world, depth)
        return
    if node.kind == "utterance" and node.op in ("assert", "question") and len(node.args) == 1:
        _validate_prop(node.args[0], world, depth)
        return
    raise ValueError(f"out-of-scope meaning kind/op for finite oracle: {node.kind}/{node.op}")


def _eval_entity(node: Meaning, world: FiniteWorld, env: tuple[str, ...]) -> frozenset[str]:
    if node.op == "gap":
        return frozenset((env[-1 - node.args[0]],))
    if node.op == "relative":
        head_node, body_node = node.args
        candidates = _eval_entity(head_node, world, env)
        return frozenset(
            x for x in candidates
            if _eval_prop(body_node, world, env + (x,))
        )
    if node.op in world.unary:
        return world.unary[node.op]
    return frozenset((world.constants[node.op],))


def _eval_prop(node: Meaning, world: FiniteWorld, env: tuple[str, ...]) -> bool:
    op = node.op
    if op == "not":
        return not _eval_prop(node.args[0], world, env)
    if op in ("and", "but"):
        return _eval_prop(node.args[0], world, env) and _eval_prop(node.args[1], world, env)
    if op == "or":
        return _eval_prop(node.args[0], world, env) or _eval_prop(node.args[1], world, env)
    if not node.args:
        return world.props[op]
    if len(node.args) == 1:
        arg_vals = _eval_entity(node.args[0], world, env)
        return any(x in world.unary[op] for x in arg_vals)
    left_vals = _eval_entity(node.args[0], world, env)
    right_vals = _eval_entity(node.args[1], world, env)
    rel = world.binary[op]
    return any((x, y) in rel for x in left_vals for y in right_vals)


def evaluate_node(node: Meaning, world: FiniteWorld, env: tuple[str, ...] = ()) -> Any:
    """Validate completely, then evaluate a supported `Meaning` node over `world`."""
    if not isinstance(env, tuple):
        raise ValueError("env must be a tuple of entity strings")
    for item in env:
        if type(item) is not str or item not in world.entities:
            raise ValueError(f"env contains out-of-domain entity: {item!r}")
    validate_node(node, world, len(env))
    if node.kind == "entity":
        return _eval_entity(node, world, env)
    if node.kind == "proposition":
        return _eval_prop(node, world, env)
    return (node.op, _eval_prop(node.args[0], world, env))


def evaluate(text: str, world: FiniteWorld) -> Any:
    """Parse, type-check via `semantic.analyze`, validate, and evaluate over `world`."""
    return evaluate_node(analyze(text), world)
