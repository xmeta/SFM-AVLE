"""Exploratory 6+2 numerals. Separate wire profile. Operators stay unchanged."""
from . import common_panel as base
from . import numbers

FINAL = ("ga", "gi", "gu", "ge", "bu", "be")
MORE = ("ba", "bi")
END = {word: i for i, word in enumerate(FINAL)}


def literal(n):
    if type(n) is not int or n < 0 or n.bit_length() > 131:
        raise ValueError("invalid integer")
    high, low = divmod(n, 6)
    parts = [FINAL[low]]
    while high:
        high, digit = divmod(high - 1, 2)
        parts.append(MORE[digit])
    if len(parts) > numbers.LIMIT:
        raise ValueError("too long")
    return "".join(reversed(parts))


def encode(tree):
    if type(tree) is int:
        return literal(tree)
    text = base.OPS[tree[0]] + "".join(encode(child) for child in tree[1:])
    if len(text) > 2 * numbers.LIMIT:
        raise ValueError("too long")
    return text


def decode(text):
    """Parse syntax only, as in common_panel.decode."""
    if type(text) is not str or not 2 <= len(text) <= 256 or len(text) % 2:
        raise ValueError("length")
    stack = []
    i = len(text)
    while i:
        token = text[i-2:i]
        i -= 2
        if token in END:
            low = END[token]
            place = 6
            while i and text[i-2:i] in MORE:
                low += place * (1 if text[i-2:i] == "ba" else 2)
                place *= 2
                i -= 2
            stack.append(low)
        elif token in base.NAMES:
            op = base.NAMES[token]
            arity = 0 if op == "size" else 1 if op in ("exact", "min", "max") else 2
            if len(stack) < arity:
                raise ValueError("missing operand")
            stack.append((op, *(stack.pop() for _ in range(arity))))
        else:
            raise ValueError("unexpected syllable")
    if len(stack) != 1:
        raise ValueError("extra operand")
    return stack[0]
