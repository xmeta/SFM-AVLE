"""DAILY pilot planning examples, independent dyads only.

One binary endpoint per disjoint dyad, common success probability, fixed n.
No repeated trials as new dyads, sequential stopping or joint coverage claim.
Adjust alpha for the study design before use. No certification defaults.
"""

from fractions import Fraction
from math import expm1, log, log1p
from typing import NamedTuple


class Plan(NamedTuple):
    dyads: int
    required_successes: int
    size: Fraction
    power: Fraction


def _prob(value):
    if type(value) not in (float, int, Fraction):
        raise ValueError("expected probability")
    p = Fraction(str(value)) if type(value) is float else Fraction(value)
    if not 0 <= p <= 1:
        raise ValueError("expected probability in [0, 1]")
    return p


def _count(n):
    if type(n) is not int or not 1 <= n <= 1024:
        raise ValueError("pilot search supports 1..1024 independent dyads")


def _weights(n, p):
    """Binomial probabilities from n successes to zero, scaled by denominator**n."""
    a, b = p.numerator, p.denominator - p.numerator
    mass = a**n
    for k in range(n, 0, -1):
        yield mass
        mass = mass * k * b // ((n - k + 1) * a)
    yield mass


def plan(null, alternative, alpha, target_power, max_dyads=512):
    """Smallest n for a nonrandomized upper-tail test of p <= null.

    Decimal spellings of floats are used exactly. Search every n because
    the critical success count changes discretely and power can decrease.
    """
    _count(max_dyads)
    p0, p1, level, target = map(_prob, (null, alternative, alpha, target_power))
    if not (0 < p0 < p1 <= 1 and 0 < level < 1 and 0 < target <= 1):
        raise ValueError("invalid design")
    for n in range(1, max_dyads + 1):
        d0, d1 = p0.denominator**n, p1.denominator**n
        cap = level.numerator * d0 // level.denominator
        size = power = 0
        for offset, (w0, w1) in enumerate(zip(_weights(n, p0), _weights(n, p1))):
            if size + w0 > cap:
                break
            size += w0
            power += w1
            cutoff = n - offset
        if power * target.denominator >= target.numerator * d1:
            return Plan(n, cutoff, Fraction(size, d0), Fraction(power, d1))
    raise ValueError("no qualifying design in search range")


def zero_error_upper(n, alpha):
    """One-sided confidence bound after zero critical errors, confidence 1-alpha."""
    _count(n)
    level = _prob(alpha)
    if not 0 < level < 1:
        raise ValueError("alpha must lie strictly between 0 and 1")
    # Use log1p for levels that round to 1 in binary floating point.
    log_level = log1p(float(level - 1)) if level > Fraction(1, 2) else (
        log(level.numerator) - log(level.denominator))
    upper = -expm1(log_level / n)
    if not 0 < upper < 1:
        raise ValueError("bound outside floating-point resolution")
    return upper


if __name__ == "__main__":
    demo = plan(0.80, 0.90, 0.05, 0.80)
    print("Illustrative independent dyads, one endpoint, not certification")
    print(demo.dyads, demo.required_successes, float(demo.size), float(demo.power))
    for count in (30, 100, 299):
        print(count, zero_error_upper(count, 0.05))
