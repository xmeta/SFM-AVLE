"""Tavi Unified: addressed requests with numbered, revision-bound replies."""
from dataclasses import dataclass, replace

from .dialogue import literal
from .protected import protect, verify
from .registers import number
from .unified_context import participant, Transfer, _delivery, _parts, _resolve


@dataclass(frozen=True)
class Request:
    owner: str
    revision: int
    terms: Transfer
    status: str = "pending"


def say(key, revision, text):
    """Protect both identifiers as one header. The body remains plain Unified."""
    if type(key) is not int or key <= 0 or type(text) is not str or not text.startswith("va "):
        raise ValueError("positive request number and Unified turn required")
    first, second = literal(key), literal(revision)
    check = protect(first + second)[-2:]
    return f"vo {first} {second} {check} {text}"


def _read(text):
    if type(text) is not str or len(text) > 8710:
        raise ValueError("invalid turn")
    marker, first, second, check, body = text.split(" ", 4)
    if marker != "vo" or len(check) != 2:
        raise ValueError("expected vo and a header check")
    verify(first + second + check)
    key, revision = number(first), number(second)
    if say(key, revision, body) != text:
        raise ValueError("noncanonical header")
    return key, revision, body


def _terms(speaker, listener, body, act, people):
    source, target, item = _parts(_resolve(speaker, listener, body), act)
    giver = speaker if act == "promise" else listener
    if source != participant(giver):
        raise ValueError("giver must be the person asked")
    if target.op not in ("participant", "name") or target.args[0] not in people or target.args[0] == giver:
        raise ValueError("unknown or self recipient")
    return _delivery(giver, target.args[0], item)


def _id(value):
    return type(value) is str and len(value) == 1 and "A" <= value <= "Z"


def replay(people, turns):
    """Replay one ordered session. A closed request number cannot be reused."""
    people = tuple(people)
    if (not all(map(_id, people)) or len(people) < 2 or len(set(people)) != len(people)):
        raise ValueError("unique participant IDs A-Z required")
    book = {}
    for speaker, listener, text in turns:
        if (not _id(speaker) or not _id(listener) or speaker == listener
                or speaker not in people or listener not in people):
            raise ValueError("invalid conversation partners")
        key, rev, body = _read(text)
        current = book.get(key)
        if current is None:
            if rev:
                raise ValueError("new requests start at revision zero")
            terms = _terms(speaker, listener, body, "request", people)
            book[key] = Request(speaker, 0, terms)
            continue
        if current.status not in ("pending", "held") or current.revision != rev:
            raise ValueError("closed request or stale revision")
        pair = current.owner, current.terms.giver
        if (speaker, listener) == pair:
            if body == "va te haku":
                book[key] = replace(current, status="cancelled")
            else:
                terms = _terms(speaker, listener, body, "correct", people)
                literal(rev + 1)  # The next revision must still be expressible.
                book[key] = Request(speaker, rev + 1, terms)
        elif (listener, speaker) == pair:
            if body in ("va ho", "va haku"):
                status = "held" if body == "va ho" else "refused"
            else:
                if _terms(speaker, listener, body, "promise", people) != current.terms:
                    raise ValueError("promise does not match current terms")
                status = "promised"
            book[key] = replace(current, status=status)
        else:
            raise ValueError("wrong participants for this request")
    return book
