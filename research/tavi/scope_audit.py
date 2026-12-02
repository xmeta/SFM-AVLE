"""Replay the registered typed-scope extension against the independent parent."""
import json
from hashlib import sha1, sha256
from itertools import permutations
from pathlib import Path

from research.tavi import scope
from sfm_avle_ref import paired_scope

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PIN = "c72f017471e2d0cf55b489b8687b5803303921ec"
DOMAINS = {"A": ("A0", "A1"), "B": ("B0", "B1")}


def blob(data):
    return sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def world(predicate, direction, mask):
    return {(p, u, v): bool(mask & (1 << (2*i+j))) ^ ((p, d) != (predicate, direction))
            for p in ("see", "help") for d in ("xy", "yx")
            for i, a in enumerate(DOMAINS["A"]) for j, b in enumerate(DOMAINS["B"])
            for u, v in ((a, b) if d == "xy" else (b, a),)}


def oracle(order, negated, mask):
    if order == "xy":
        truth = bool(mask & 3) and bool(mask & 12)
    else:
        truth = (mask & 5 == 5) or (mask & 10 == 10)
    return not truth if negated else truth


def reject(call, name):
    try:
        call()
    except ValueError:
        return
    raise ValueError("accepted invalid control: " + name)


def registered_names(contract):
    """Derive the census population from the pinned specification, not the candidate."""
    registered = tuple(contract["lexicon"]["variables"])
    require(len(registered) == len(set(registered)) == 4, "invalid registered variables")
    require(len(scope.NAMES) == len(registered) and set(scope.NAMES) == set(registered),
            "candidate variable inventory differs from contract")
    return list(permutations(registered, 2))


def registered_surface(contract, act, predicate, direction, order, negated, names):
    """Independent surface witness for the exact registered spelling and binding."""
    lex = contract["lexicon"]
    def token(category, meaning):
        return next(k for k, v in lex[category].items() if v == meaning)
    var = dict(zip("xy", names, strict=True))
    words = [token("acts", act)]
    if negated:
        words.append(lex["negation"])
    for v in order:
        quant, domain = ("forall", "A") if v == "x" else ("exists", "B")
        words.extend((token("quantifiers", quant), var[v], token("domains", domain)))
    words.extend((token("predicates", predicate), var[direction[0]], var[direction[1]]))
    return " ".join(words)


def invalid_domain_cases():
    # Complete relation maps *for these inputs* isolate each invalid-domain condition.
    return {
        "overlapping domains": ({"A": ("a",), "B": ("a",)},
                                {("see", "a", "a"): True, ("help", "a", "a"): True}),
        "empty domain": ({"A": (), "B": ("b",)}, {}),
    }


def run():
    raw = (HERE / "scope_contract.json").read_bytes()
    require(blob(raw) == PIN, "contract changed")
    contract = json.loads(raw)
    parent = contract["parent"]
    require(blob((ROOT / parent["path"]).read_bytes()) == parent["git_blob"], "parent changed")
    census = paired_scope.build()
    require(census["protocol_id"] == parent["protocol"], "parent protocol changed")
    names = registered_names(contract)
    surfaces = set()
    assertions = set()
    cells = 0
    costs = []
    contrasts = dict.fromkeys(("scope", "direction", "predicate", "negation", "act"), 0)
    contrast_checks = dict.fromkeys(contrasts, 0)
    for row in census["items"]:
        p, d, s, n = paired_scope.axes(row["ast"])
        gold = row["world_truth"]
        require(gold == [oracle(s, n, m) for m in range(16)], "independent oracle disagreement")
        for act in contract["census"]["acts"]:
            for pair in names:
                msg = registered_surface(contract, act, p, d, s, n, pair)
                require(scope.encode(act, p, d, s, n, pair) == msg, "registered surface mismatch")
                require(msg not in surfaces, "surface collision")
                surfaces.add(msg)
                require(scope.decode(msg) == (act, p, d, s, n), "structural mismatch")
                if act == "assert":
                    assertions.add(msg)
                    if pair == ("pu", "tu"):
                        costs.append((len(msg.split(" ")), len(msg.encode("ascii"))))
                for mask in range(16):
                    require(scope.interpret(msg, DOMAINS, world(p, d, mask)) == (act, gold[mask]),
                            "runtime mismatch")
                    cells += 1
        flips = {
            "scope": ("assert", p, d, s[::-1], n),
            "direction": ("assert", p, d[::-1], s, n),
            "predicate": ("assert", "help" if p == "see" else "see", d, s, n),
            "negation": ("assert", p, d, s, not n),
            "act": ("ask", p, d, s, n),
        }
        for kind, axes in flips.items():
            msg = scope.encode(*axes)
            require(scope.decode(msg) == axes and axes != ("assert", p, d, s, n),
                    "mutation did not change intended structure/act")
            act2, p2, d2, s2, n2 = axes
            for mask in range(16):
                alt = mask if (p2, d2) == (p, d) else mask ^ 15
                observed = scope.interpret(msg, DOMAINS, world(p, d, mask))
                require(observed == (act2, oracle(s2, n2, alt)), "mutation interpretation mismatch")
                contrasts[kind] += observed[1] != gold[mask]
                contrast_checks[kind] += 1
    require((len(census["items"]), len(names), len(assertions), len(surfaces), cells)
            == (16, 12, 192, 384, 6144), "unexpected denominator")
    good = "da ve pu de se tu di re pu tu"
    invalid = {
        "duplicate binder": good.replace("se tu", "se pu"),
        "wrong quantifier/domain": good.replace("ve pu", "se pu"),
        "duplicate domain": good.replace("se tu di", "ve tu de"),
        "unbound argument": good[:-2] + "mu",
        "repeated argument": good[:-2] + "pu",
        "unknown predicate": good.replace(" re ", " ra "),
        "missing token": good[:-3],
        "extra token": good + " pu",
        "invalid whitespace": good.replace(" ve ", "  ve "),
        "unknown act": "za" + good[2:],
        "unregistered first binder": "da ve zu de se tu di re zu tu",
        "unregistered second binder": "da ve pu de se zu di re pu zu",
    }
    require("zu" not in contract["lexicon"]["variables"], "invalid control is registered")
    for name, msg in invalid.items():
        reject(lambda: scope.decode(msg), name)
    for pair in (("zu", "tu"), ("pu", "zu")):
        reject(lambda: scope.encode("assert", "see", "xy", "xy", False, pair),
               "encode unregistered binder")
    complete = world("see", "xy", 9)
    incomplete = dict(complete)
    incomplete.pop(next(iter(incomplete)))
    nonbool = dict(complete)
    nonbool[next(iter(nonbool))] = 1
    for name, domains, relations in (
        ("incomplete world", DOMAINS, incomplete),
        ("nonboolean relation value", DOMAINS, nonbool),
        *((name, domains, relations) for name, (domains, relations) in invalid_domain_cases().items()),
    ):
        reject(lambda: scope.interpret(good, domains, relations), name)
    # Unequal cardinalities: the interpreter is not a census-only decoder.
    unequal = {"A": ("a0", "a1", "a2"), "B": ("b0",)}
    rel = {(p, u, v): True for p in ("see", "help")
           for left, right in ((unequal["A"], unequal["B"]), (unequal["B"], unequal["A"]))
           for u in left for v in right}
    require(scope.interpret(good, unequal, rel) == ("assert", True), "unequal domain failure")
    rel["see", "a2", "b0"] = False
    require(scope.interpret(good, unequal, rel) == ("assert", False), "unequal domain witness failure")
    return {"contract_sha256": sha256(raw).hexdigest(),
            "protocol": contract["id"], "evidence": contract["role"],
            "structures": 16, "registered_variables": contract["lexicon"]["variables"],
            "alpha_name_pairs": len(names), "assertion_surfaces": len(assertions),
            "surfaces": len(surfaces), "matching_cells": cells, "worlds_per_surface": 16,
            "contrast_checks": contrast_checks, "contrast_truth_changes": contrasts,
            "invalid_rejected": sorted([*invalid, "incomplete world", "nonboolean relation value",
                                        "overlapping domains", "empty domain"]),
            "unregistered_encoder_rejections": 2,
            "unequal_domain_controls": 2,
            "canonical_assertion_cost": {"denominator": len(costs),
                                         "syllables_total": sum(a for a,b in costs),
                                         "ascii_bytes_total": sum(b for a,b in costs)},
            "candidate_status": {"tavi_extension": "REPLAY-MATCH", "lojban": "NOT-RUN",
                                 "lojban_verified_logic": "NOT-RUN"},
            "learning": "NOT-MEASURED", "audio": "NOT-MEASURED", "certification_effect": "NONE"}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
