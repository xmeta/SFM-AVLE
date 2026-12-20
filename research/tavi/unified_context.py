"""Interpret explicit turn-local references in Tavi Unified 0.1."""
from dataclasses import dataclass
from datetime import date, timedelta

from .dialogue_person import Frame
from .unified import WORDS
from .semantic import E, T, Meaning, analyze

# Only concrete bare nouns in this delivery exercise. Other words remain
# available for general grounding without implying an executable request.
ITEMS = frozenset("buka pena kasi teli kaba peko kopa pani pano riso tana kafi pomo sola".split())


def ground(frame, text, *, local_day=None):
    """Resolve mi and tu, optionally yesterday and tomorrow. Keep tags opaque."""
    if type(frame) is not Frame or (local_day is not None and type(local_day) is not date):
        raise ValueError("explicit A/B frame and optional local calendar date required")

    return _as_tuple(_resolve(frame.speaker, frame.listener, text, local_day))


def _as_tuple(value):
    """Public tuple view of the normalized IR, leaving embedded data opaque."""
    if not isinstance(value, Meaning):
        return value
    if value.op == "integer":
        return ("number", value.args[0])
    return (value.op, *map(_as_tuple, value.args))


def _resolve(speaker, listener, text, local_day=None):
    def visit(node):
        if not isinstance(node, Meaning):
            return node
        if node.op in ("i", "you"):
            return Meaning(E, "participant", (speaker if node.op == "i" else listener,))
        if local_day is not None and node.op in ("yesterday", "tomorrow"):
            try:
                day = local_day + timedelta(days=1 if node.op == "tomorrow" else -1)
            except OverflowError as error:
                raise ValueError("date outside calendar") from error
            return Meaning(T, "calendar_day", (day.isoformat(),))
        return Meaning(node.kind, node.op, tuple(map(visit, node.args)))

    return visit(analyze(text))


@dataclass(frozen=True)
class Transfer:
    giver: str
    recipient: str
    item: str
    count: int | None


def _transfer(frame, text, act):
    meaning = _resolve(frame.speaker, frame.listener, text)
    giver, recipient, item = _parts(meaning, act)
    expected = frame.speaker if act == "promise" else frame.listener
    other = frame.listener if act == "promise" else frame.speaker
    if (giver, recipient) != (participant(expected), participant(other)):
        raise ValueError("reversed or unresolved roles")
    return _delivery(expected, other, item)


def participant(name):
    return Meaning(E, "participant", (name,))


def _parts(meaning, act):
    if meaning.op != act or meaning.args[0].op != "give":
        raise ValueError("expected a normalized delivery with the requested speech act")
    return meaning.args[0].args


def _delivery(giver, recipient, item):
    count = None
    if item.op == "quantity":
        number, item = item.args
        if number.op != "integer" or number.args[0] <= 0:
            raise ValueError("expected a positive integer literal")
        count = number.args[0]
    if item not in OBJECTS:
        raise ValueError("expected a supported item")
    return Transfer(giver, recipient, item.op, count)


OBJECTS = frozenset(Meaning(E, WORDS[word][0]) for word in ITEMS)


def replay(turns):
    """One request, optional replacements/holds, at most one final reply."""
    pending = owner = result = None
    status = "empty"
    for frame, text in turns:
        if type(frame) is not Frame or status in ("promised", "refused"):
            raise ValueError("invalid frame or dialogue already closed")
        if owner is None:
            owner = frame
            pending = _transfer(frame, text, "request")
            status = "pending"
        elif frame == owner:
            pending = _transfer(frame, text, "correct")
            status = "pending"
        elif text == "va ho":
            status = "held"
        elif text == "va haku":
            status = "refused"
        else:
            result = _transfer(frame, text, "promise")
            if pending != result:
                raise ValueError("promise does not match current request")
            status = "promised"
    if owner is None:
        raise ValueError("empty dialogue")
    return status, result
