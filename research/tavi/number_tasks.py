"""NUMBER-DEV-1: language-neutral syntax trees and independent expected values."""
from fractions import Fraction
from itertools import product


def cases():
    for a in range(16):
        yield (a, None, Fraction(a))
    for a, b in product(range(16), repeat=2):
        for op, value in (("+", a+b), ("-", a-b), ("*", a*b), ("=", a == b),
                          ("!=", a != b), ("<", a < b), ("<=", a <= b),
                          (">", a > b), (">=", a >= b)):
            yield ((op, a, b), None, value if type(value) is bool else Fraction(value))
        if b:
            yield (("/", a, b), None, Fraction(a, b))
    for members in product((False, True), repeat=3):
        size = members.count(True)
        yield (("size",), members, Fraction(size))
        for n in range(4):
            for op, value in (("exact", size == n), ("min", size >= n), ("max", size <= n)):
                yield ((op, n), members, value)
