"""Optional externally framed Tavi registers. No auto-detection or fallback."""
from . import compact

SHORT = compact.ALPHABET
WIDE = tuple(c + v for c in "ktpmnsrf" for v in "aiueo")
TALK = tuple(c + v for c in "bcdfghjklmnpqrstvwxyz" for v in "aiueo")


def _digits(text, alphabet):
    if type(text) is not str or not text or len(text) % 2:
        raise ValueError("expected whole CV syllables")
    return [alphabet.index(text[i:i+2]) for i in range(0, len(text), 2)]


def protect(text, alphabet=TALK):
    """Append one CV so all indices sum to zero modulo the alphabet size."""
    return text + alphabet[-sum(_digits(text, alphabet)) % len(alphabet)]


def verify(frame, alphabet=TALK):
    digits = _digits(frame, alphabet)
    if len(digits) < 2 or sum(digits) % len(alphabet):
        raise ValueError("reject frame and request replay")
    return frame[:-2]


def encode(states, *, wide=False):
    if not wide:
        return protect(compact.encode(states), SHORT)
    rank = compact.meaning_index(states) + 1
    text = ""
    while rank:
        rank, digit = divmod(rank - 1, len(WIDE))
        text = WIDE[digit] + text
    return protect(text, WIDE)


def decode(frame, *, wide=False):
    if type(frame) is not str or len(frame) > (8 if wide else 10):
        raise ValueError("invalid predicate frame")
    text = verify(frame, WIDE if wide else SHORT)
    if not wide:
        return compact.decode(text)
    rank = 0
    for digit in _digits(text, WIDE):
        rank = rank * len(WIDE) + digit + 1
    return compact.from_index(rank - 1)
