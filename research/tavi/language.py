"""Tavi 0.1: compositional core and interpreter for grounded utterances."""

import re
from collections.abc import Mapping

FEATURES = ("red", "round", "large", "heavy", "hard", "smooth", "moving", "luminous")
CONSONANTS = "ktpmnsrf"
LEXICON = {
    consonant + vowel: (index, polarity)
    for index, consonant in enumerate(CONSONANTS)
    for vowel, polarity in (("a", 1), ("i", -1))
}
REFERENCE = re.compile(r"du(?:ku|tu(?:ku|tu)*)")


def encode(states: tuple[int, ...]) -> str:
    """Return the canonical word for the given nonempty set of signed predicates."""
    if (not isinstance(states, tuple) or len(states) != len(FEATURES)
            or any(type(value) is not int or value not in (-1, 0, 1) for value in states)
            or not any(states)):
        raise ValueError("expected eight signed states and at least one literal")
    return "".join(
        consonant + ("a" if value == 1 else "i")
        for consonant, value in zip(CONSONANTS, states) if value
    )


def decode(text: str) -> tuple[int, ...]:
    """Decode one canonical word, rejecting duplicate or out-of-order features."""
    if not isinstance(text, str) or not text or len(text) % 2 or len(text) > 16:
        raise ValueError("invalid predicate word length")
    states = [0] * len(FEATURES)
    previous = -1
    for offset in range(0, len(text), 2):
        literal = LEXICON.get(text[offset:offset + 2])
        if literal is None:
            raise ValueError(f"unknown predicate syllable at offset {offset}")
        index, polarity = literal
        if index <= previous:
            raise ValueError(f"noncanonical predicate order at offset {offset}")
        states[index] = polarity
        previous = index
    return tuple(states)


def matches(states: tuple[int, ...], world: tuple[bool, ...]) -> bool:
    """Evaluate a decoded conjunction against one fully observed object."""
    encode(states)  # Applies the same domain as the surface grammar.
    if (not isinstance(world, tuple) or len(world) != len(FEATURES)
            or any(type(value) is not bool for value in world)):
        raise ValueError("expected eight Boolean observations")
    return all(value == 0 or (value == 1) == observed for value, observed in zip(states, world))


def interpret(text: str, objects: Mapping[str, tuple[bool, ...]]) -> tuple[str, bool]:
    """Return (speech act, truth value), using the supplied grounded references."""
    if not isinstance(text, str):
        raise ValueError("expected a canonical text utterance")
    words = text.split(" ")
    if len(words) < 3 or words[0] not in ("da", "ke") or not REFERENCE.fullmatch(words[1]):
        raise ValueError("expected speech act, canonical reference and predicate")
    ref = words[1]
    if ref not in objects:
        raise ValueError(f"unbound reference: {ref}")
    values: list[bool] = []
    for word in reversed(words[2:]):
        if word == "no":
            if not values:
                raise ValueError("no requires one operand")
            values.append(not values.pop())
        elif word in ("me", "vo"):
            if len(values) < 2:
                raise ValueError(f"{word} requires two operands")
            left, right = values.pop(), values.pop()
            values.append((left and right) if word == "me" else (left or right))
        else:
            values.append(matches(decode(word), objects[ref]))
    if len(values) != 1:
        raise ValueError("extra operand after complete predicate")
    return ("assert" if words[0] == "da" else "ask", values[0])
