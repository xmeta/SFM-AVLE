"""Tavi compact register for one externally framed eight-feature conjunction."""

ALPHABET = tuple(c + v for c in "ktpmnsrf" for v in "ai")
TERNARY = (0, 1, -1)


def meaning_index(states):
    states = tuple(states)
    if len(states) != 8 or any(type(s) is not int or s not in TERNARY for s in states):
        raise ValueError("expected eight integer states from {-1, 0, 1}")
    rank = sum(TERNARY.index(s) * 3**i for i, s in enumerate(states))
    if not rank:
        raise ValueError("empty conjunction")
    return rank - 1


def from_index(index):
    if not 0 <= index < 3**8 - 1:
        raise ValueError("unused meaning index")
    rank = index + 1
    return tuple(TERNARY[(rank // 3**i) % 3] for i in range(8))


def encode(states):
    index = meaning_index(states)
    digits = []
    while True:
        index, digit = divmod(index, 16)
        digits.append(ALPHABET[digit])
        if index == 0:
            return "".join(reversed(digits))
        index -= 1


def decode(text):
    if not isinstance(text, str) or len(text) not in (2, 4, 6, 8):
        raise ValueError("invalid compact message length")
    rank = 0
    for i in range(0, len(text), 2):
        rank = rank * 16 + ALPHABET.index(text[i:i + 2]) + 1
    return from_index(rank - 1)
