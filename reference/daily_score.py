"""Non-normative DAILY/0.1 point estimates for complete, prevalidated cells."""
from fractions import Fraction
from math import fsum, isfinite, sqrt

DOMAINS = ("people", "health", "travel", "plans", "shopping", "work", "social", "safety")


def require(ok):
    if not ok:
        raise ValueError("invalid DAILY/0.1 input")


def real(x):
    return type(x) in (int, float) and isfinite(x)


def mean(xs):
    return sum(xs, Fraction(0)) / len(xs)


def score(items, *, u, v, r, budget):
    """One channel and population. Raise on missing cells rather than imputing."""
    require(real(u) and real(v) and 0 < u <= 1 and 0 < v <= 1)
    require(real(r) and 0 <= r < 1 and real(budget) and budget > 0)
    u, v, r = (Fraction(str(x)) for x in (u, v, r))
    groups = {d: [] for d in DOMAINS}
    risks, costs, weights = [], [], []
    seen = set()
    for item in items:
        key, domain, p, cap, critical, basic, dialogues = item
        require(type(key) is str and key.strip() and key not in seen and domain in groups)
        seen.add(key)
        require(real(p) and 0 <= p <= 1 and real(cap) and cap > 0 and type(critical) is bool)
        require(basic and dialogues and all(type(x) is bool for x in basic))
        passed, charged = [], []
        for success, cost, severe in dialogues:
            require(type(success) is bool and type(severe) is bool and real(cost) and cost >= 0)
            require(not severe or (critical and not success))
            require(not success or 0 < cost <= cap)
            if critical:
                risks.append(severe)
            passed.append(success)
            charged.append(cost if success else cap)
        groups[domain].append((mean(basic), mean(passed)))
        costs.append(p * (fsum(charged) / len(charged)))
        weights.append(p)
    require(all(groups.values()) and risks and abs(fsum(weights) - 1) <= 1e-12)
    rates = {d: tuple(map(mean, zip(*rows))) for d, rows in groups.items()}
    b, a = map(mean, zip(*rates.values()))
    risk, cost = mean(risks), fsum(costs)
    eligible = risk <= r and all(x >= u and y >= v for x, y in rates.values())
    displayed = {d: (float(x), float(y)) for d, (x, y) in rates.items()}
    return dict(domains=displayed, B=float(b), D=float(a), S=100*sqrt(b*a), R=float(risk), L=cost,
                Q=100*2**(-cost/budget) if eligible else None,
                state="ELIGIBLE" if eligible else "INELIGIBLE")
