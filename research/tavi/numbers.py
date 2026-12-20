"""Tavi Number 0.1: exact closed arithmetic over one finite predicate."""
from fractions import Fraction
import operator

DIGITS = "aiue"
LIMIT = 128
ARITH = {"la": operator.add, "li": operator.sub, "lu": operator.mul, "le": operator.truediv}
COMPARE = {"za": operator.eq, "zi": operator.ne, "zu": operator.lt,
           "ze": operator.le, "zo": operator.gt, "lo": operator.ge}
COUNT = {"hi": operator.eq, "hu": operator.ge, "he": operator.le}


def literal(n):
    if type(n) is not int or n < 0 or n.bit_length() > 2 * LIMIT:
        raise ValueError("expected an unsigned integer of at most 256 bits")
    digits = ["g" + DIGITS[n % 4]]
    n //= 4
    while n:
        digits.append("b" + DIGITS[n % 4])
        n //= 4
    return "".join(reversed(digits))


def evaluate(text, members=None):
    """Consume exactly one expression and return Fraction or bool, or raise ValueError."""
    if type(text) is not str or not 2 <= len(text) <= 2 * LIMIT or len(text) % 2:
        raise ValueError("expected 1..128 syllables")
    total = None
    if members is not None:
        if type(members) is not tuple or any(type(v) is not bool for v in members):
            raise ValueError("membership must be a tuple of definite Booleans")
        total = Fraction(sum(members))
    pos = 0

    def take():
        nonlocal pos
        if pos >= len(text):
            raise ValueError("missing operand")
        pos += 2
        return text[pos-2:pos]

    def expression():
        token = take()
        if token[0] in "bg":
            if token == "ba":
                raise ValueError("leading zero")
            n = 0
            while True:
                if token[0] not in "bg" or token[1] not in DIGITS:
                    raise ValueError("invalid digit")
                n = 4 * n + DIGITS.index(token[1])
                if token[0] == "g":
                    return Fraction(n)
                token = take()
        if token == "ha" or token in COUNT:
            if total is None:
                raise ValueError("missing domain")
            if token == "ha":
                return total
            threshold = number()
            if threshold < 0 or threshold.denominator != 1:
                raise ValueError("expected a natural threshold")
            return COUNT[token](total, threshold)
        if token in ARITH or token in COMPARE:
            left, right = number(), number()
            if token in COMPARE:
                return COMPARE[token](left, right)
            if token == "le" and right == 0:
                raise ValueError("division by zero")
            return ARITH[token](left, right)
        raise ValueError("unknown token")

    def number():
        value = expression()
        if type(value) is not Fraction:
            raise ValueError("expected number, got truth value")
        return value

    result = expression()
    if pos != len(text):
        raise ValueError("trailing input")
    return result
