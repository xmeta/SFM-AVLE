"""Closed-domain Tavi dynamic primitive register; independent of frozen Tavi 0.1."""
from dataclasses import dataclass

OBJECTS = ("duku", "dutu", "dutuku", "dututu")
NAMES = ("ze", "zu")
BITS = {"va": True, "vi": False}
ACTS = {"da": "assert", "ke": "ask"}
POLARITY = {"pa": True, "pi": False}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def tokens(message, count):
    require(isinstance(message, str), "expected text")
    words = message.split(" ")
    require(len(words) == count and all(words), "invalid token count or spacing")
    return words


def extension(words):
    require(len(words) == len(OBJECTS) and all(w in BITS for w in words),
            "invalid complete extension")
    return tuple(BITS[w] for w in words)


@dataclass(frozen=True)
class Meaning:
    act: str
    object: str
    name: str
    polarity: bool
    extension: tuple[bool, ...]
    truth: bool


def query_fields(words):
    act, obj, name, sign = words
    require(act in ACTS and obj in OBJECTS and name in NAMES and sign in POLARITY,
            "unregistered query token")
    return ACTS[act], obj, name, POLARITY[sign]


def resolve(fields, values):
    act, obj, name, sign = fields
    return Meaning(act, obj, name, sign, values, values[OBJECTS.index(obj)] == sign)


class Receiver:
    def __init__(self):
        self._definitions = {}

    def snapshot(self):
        return dict(self._definitions)

    def define(self, message):
        marker, name, *bits = tokens(message, 6)
        require(marker == "do" and name in NAMES, "invalid declaration")
        require(name not in self._definitions, "already defined")
        values = extension(bits)
        self._definitions[name] = values

    def query(self, message):
        fields = query_fields(tokens(message, 4))
        require(fields[2] in self._definitions, "undefined primitive")
        return resolve(fields, self._definitions[fields[2]])


def inline(message):
    words = tokens(message, 8)
    return resolve(query_fields(words[:4]), extension(words[4:]))
