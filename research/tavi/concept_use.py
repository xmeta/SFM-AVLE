"""Interpret relational descriptions against complete finite object records."""
from dataclasses import dataclass

from .semantic import analyze, Meaning, E, P


@dataclass(frozen=True)
class Object:
    kind: str
    purpose: tuple = ()
    contents: tuple = ()


def _predicate(term):
    if term.kind != E:
        raise ValueError("expected an entity description")
    if not term.args and term.op in KINDS:
        return lambda item: item.kind == term.op
    if term.op != "relative":
        raise ValueError("specify the relation explicitly")
    head, clause = term.args
    if (clause.kind != P or clause.op not in ("designed_for", "contains")
            or clause.args[0] != Meaning(E, "gap", (0,))):
        raise ValueError("expected a relation with a subject gap")
    base = _predicate(head)
    modifier = _predicate(clause.args[1])
    field = "purpose" if clause.op == "designed_for" else "contents"
    return lambda item: base(item) and any(modifier(x) for x in getattr(item, field))


# Public ground vocabulary. The grammar itself permits broader entity terms.
KINDS = frozenset("cup box bag water coffee rice tea".split())


def _validate(item, depth=0):
    if (type(item) is not Object or type(item.kind) is not str or item.kind not in KINDS
            or depth > 48 or type(item.purpose) is not tuple or type(item.contents) is not tuple):
        raise ValueError("invalid object record")
    for child in item.purpose + item.contents:
        _validate(child, depth+1)


def select(text, scene):
    """Return all matching positions. No presumption of a unique referent."""
    return _find(scene, _predicate(analyze(text)))


def _find(scene, *predicates):
    matches = []
    for i, item in enumerate(scene):
        _validate(item)
        if all(test(item) for test in predicates):
            matches.append(i)
    return tuple(matches)


def resolve_request(text, scene, *, clarification=None):
    """Resolve one delivery request with optional additional descriptive constraint."""
    request = analyze(text)
    if request.op != "request" or request.args[0].op != "give":
        raise ValueError("expected a delivery request")
    giver, recipient, item = request.args[0].args
    if (giver, recipient) != (Meaning(E, "you"), Meaning(E, "i")):
        raise ValueError("expected listener to give to speaker")
    predicates = [_predicate(item)]
    if clarification is not None:
        predicates.append(_predicate(analyze(clarification)))
    return _find(scene, *predicates)
