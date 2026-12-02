"""Tavi typed scope research extension; separate from the frozen 0.1 interpreter."""
from collections.abc import Mapping
from itertools import product

ACTS = {"da": "assert", "ke": "ask"}
QUANTS = {"ve": ("forall", "A"), "se": ("exists", "B")}
DOMAINS = {"de": "A", "di": "B"}
NAMES = ("pu", "tu", "mu", "nu")
PREDICATES = {"re": "see", "ru": "help"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def decode(text):
    """Parse tokens, resolve lexical binders, and return alpha-normalized axes."""
    require(isinstance(text, str), "expected text")
    words = text.split(" ")
    require(len(words) in (10, 11) and words[0] in ACTS, "invalid act or length")
    act = ACTS[words[0]]
    neg = len(words) == 11
    if neg:
        require(words[1] == "no", "invalid outer negation")
    body = words[2:] if neg else words[1:]
    bindings = {}
    order = []
    for offset in (0, 3):
        q, var, dom = body[offset:offset + 3]
        require(q in QUANTS and dom in DOMAINS and QUANTS[q][1] == DOMAINS[dom],
                "invalid quantifier/domain")
        canon = "x" if DOMAINS[dom] == "A" else "y"
        require(var in NAMES and var not in bindings and canon not in order,
                "invalid or duplicate binding")
        bindings[var] = canon
        order.append(canon)
    pred, left, right = body[6:]
    require(pred in PREDICATES and left in bindings and right in bindings and left != right,
            "invalid relation or arguments")
    return act, PREDICATES[pred], bindings[left] + bindings[right], "".join(order), neg


def encode(act, predicate, direction, scope, negated, names=("pu", "tu")):
    require(act in ACTS.values() and predicate in PREDICATES.values()
            and direction in ("xy", "yx") and scope in ("xy", "yx")
            and type(negated) is bool, "invalid semantic axes")
    require(isinstance(names, tuple) and len(names) == 2
            and all(v in NAMES for v in names) and names[0] != names[1], "invalid names")
    var = dict(zip("xy", names))
    binder = {"x": ("ve", var["x"], "de"), "y": ("se", var["y"], "di")}
    words = [next(k for k, v in ACTS.items() if v == act)]
    if negated:
        words.append("no")
    for v in scope:
        words.extend(binder[v])
    words.extend((next(k for k, v in PREDICATES.items() if v == predicate),
                  var[direction[0]], var[direction[1]]))
    return " ".join(words)


def interpret(text, domains, relations):
    """Evaluate over an explicit, complete directed binary relational world."""
    act, predicate, direction, scope, negated = decode(text)
    require(isinstance(domains, Mapping) and set(domains) == {"A", "B"},
            "invalid domain mapping")
    a, b = domains["A"], domains["B"]
    require(all(isinstance(d, tuple) and d and all(isinstance(v, str) and v for v in d)
                and len(set(d)) == len(d) for d in (a, b)) and not set(a).intersection(b),
            "domains must be nonempty, unique and disjoint")
    required = {(p, u, v) for p in PREDICATES.values()
                for left, right in ((a, b), (b, a)) for u, v in product(left, right)}
    require(isinstance(relations, Mapping) and set(relations) == required
            and all(type(v) is bool for v in relations.values()), "incomplete or invalid world")
    domain = {"x": a, "y": b}
    env = {}

    def rec(i):
        if i == 2:
            return relations[predicate, env[direction[0]], env[direction[1]]]
        var = scope[i]
        outcomes = []
        for value in domain[var]:
            env[var] = value
            outcomes.append(rec(i + 1))
        return all(outcomes) if var == "x" else any(outcomes)

    truth = rec(0)
    return act, not truth if negated else truth
