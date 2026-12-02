"""Experimental fixed-block scope register; not the normal Tavi grammar."""
from .compact import ALPHABET

LENGTHS = {"scope-2": 2, "scope-3": 3, "scope-4": 4}
ACTS = ("assert", "ask")
PREDICATES = ("see", "help")
ORDERS = ("xy", "yx")


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def mul2(x):
    require(type(x) is int and 0 <= x < 16, "GF(16) element")
    return ((x << 1) & 15) ^ (3 if x & 8 else 0)


def word(length, x, y):
    require(type(length) is int and length in (2, 3, 4), "block length")
    require(type(x) is int and 0 <= x < 16 and type(y) is int and 0 <= y < 2,
            "unregistered data")
    return (x, y, x ^ y, x ^ mul2(y))[:length]


def axes(x, y):
    require(type(x) is int and 0 <= x < 16 and type(y) is int and 0 <= y < 2,
            "unregistered data")
    return (ACTS[y], PREDICATES[x >> 3], ORDERS[(x >> 2) & 1],
            ORDERS[(x >> 1) & 1], bool(x & 1))


def encode(register, act, predicate, direction, order, negated):
    require(isinstance(register, str) and register in LENGTHS, "unknown register")
    require(act in ACTS and predicate in PREDICATES and direction in ORDERS
            and order in ORDERS and type(negated) is bool, "unregistered meaning")
    x = 8*PREDICATES.index(predicate)+4*ORDERS.index(direction)+2*ORDERS.index(order)+negated
    y = ACTS.index(act)
    return "".join(ALPHABET[i] for i in word(LENGTHS[register], x, y))


def distance(a, b):
    require(len(a) == len(b), "different lengths")
    return sum(u != v for u, v in zip(a, b))


def decode(register, message):
    require(isinstance(register, str) and register in LENGTHS, "unknown register")
    length = LENGTHS[register]
    require(isinstance(message, str) and len(message) == 2*length, "invalid block length")
    received = tuple(ALPHABET.index(message[i:i+2]) for i in range(0, len(message), 2))
    radius = 1 if length == 4 else 0
    matches = [(x,y) for x in range(16) for y in range(2)
               if distance(received, word(length,x,y)) <= radius]
    require(len(matches)==1,"unrecognized or ambiguous block")
    return axes(*matches[0])
