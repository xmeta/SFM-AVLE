"""Interpret explicit turn-local references in Tavi Unified 0.1."""
from dataclasses import dataclass
from datetime import date, timedelta

from .dialogue_person import Frame
from .unified import TAGS, WORDS, parse

# Only concrete bare nouns in this delivery exercise. Other words remain
# available for general grounding without implying an executable request.
ITEMS = frozenset("buka pena kasi teli kaba peko kopa pani pano riso tana kafi pomo sola".split())


def ground(frame, text, *, local_day=None):
    """Resolve mi and tu, optionally yesterday and tomorrow. Keep tags opaque."""
    if type(frame) is not Frame or (local_day is not None and type(local_day) is not date):
        raise ValueError("explicit A/B frame and optional local calendar date required")

    return _resolve(frame.speaker, frame.listener, text, local_day)


def _resolve(speaker, listener, text, local_day=None):
    def visit(node):
        if node.form in TAGS:
            return node.meaning()
        if node.form in ("mi", "tu"):
            return ("participant", speaker if node.form == "mi" else listener)
        if local_day is not None and node.form in ("nani", "natu"):
            try:
                day = local_day + timedelta(days=1 if node.form == "natu" else -1)
            except OverflowError as error:
                raise ValueError("date outside calendar") from error
            return ("calendar_day", day.isoformat())
        return (WORDS[node.form][0], *(visit(child) for child in node.children))

    return visit(parse(text))


@dataclass(frozen=True)
class Transfer:
    giver: str
    recipient: str
    item: str
    count: int | None


def _transfer(frame, text, act):
    meaning = ground(frame, text)
    giver, recipient, item = _parts(meaning, act)
    expected = frame.speaker if act == "promise" else frame.listener
    other = frame.listener if act == "promise" else frame.speaker
    if (giver, recipient) != (("participant", expected), ("participant", other)):
        raise ValueError("reversed or unresolved roles")
    return _delivery(expected, other, item)


def _parts(meaning, act):
    if meaning[0] != act:
        raise ValueError("wrong speech act")
    event = meaning[1]
    if event[0] not in ("give", "receive"):
        raise ValueError("expected give or receive")
    verb, source, target, item = event
    if verb == "receive":
        source, target = target, source
    return source, target, item


def _delivery(giver, recipient, item):
    count = None
    if item[0] == "quantity":
        _, number, item = item
        if number[0] != "number" or type(number[1]) is not int or number[1] <= 0:
            raise ValueError("expected a positive integer literal")
        count = number[1]
    if item not in OBJECTS:
        raise ValueError("expected a supported item")
    return Transfer(giver, recipient, item[0], count)


OBJECTS = frozenset((WORDS[word][0],) for word in ITEMS)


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
