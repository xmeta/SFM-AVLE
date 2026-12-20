"""DAILY/0.1 partial-observation audit. Never issues a certificate."""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path

from .daily_score import DOMAINS, real, require


def fields(obj, keys):
    require(type(obj) is dict and set(obj) == set(keys.split()))


def identifier(x):
    require(type(x) is str and x.strip() == x and x)


def average(values):
    return sum(values, Fraction()) / len(values)


def macro(data):
    means = {d: average(items) if items and None not in items else None
             for d, items in data.items()}
    return means, None if None in means.values() else average(means.values())


def audit(plan, observations):
    fields(plan, "id channel u v r budget scenes")
    identifier(plan["id"])
    require(plan["channel"] in ("HH", "S-HH", "HA", "AH", "S-HA", "S-AH"))
    speech = plan["channel"].startswith("S-")
    u, v, r, budget = (plan[k] for k in ("u", "v", "r", "budget"))
    require(all(real(x) for x in (u, v, r, budget)))
    require(0 < u <= 1 and 0 < v <= 1 and 0 <= r < 1 and budget > 0)
    fields(observations, "id channel trials")
    require(all(observations[k] == plan[k] for k in ("id", "channel")))
    seen, missing, costs, weights, risks = set(), {}, [], [], []
    basic, dialogue, initial = ({d: [] for d in DOMAINS} for _ in range(3))
    require(type(observations["trials"]) is dict and type(plan["scenes"]) is list)
    trials = observations["trials"]

    def collect(ids, is_basic, cap, critical):
        require(type(ids) is list and ids)
        values, first, charges = [], [], []
        for key in ids:
            identifier(key)
            require(key not in seen)
            seen.add(key)
            if key not in trials:
                missing[key] = "unrecorded"
                continue
            entry = trials[key]
            if type(entry) is dict and "missing" in entry:
                fields(entry, "missing")
                require(entry["missing"] in ("withdrawn", "lost", "unjudged", "not_run"))
                missing[key] = entry["missing"]
                continue
            if is_basic:
                require(type(entry) is bool)
                values.append(entry)
                continue
            fields(entry, "first final severe cost")
            start, end, severe, cost = (entry[k] for k in ("first", "final", "severe", "cost"))
            require(all(type(x) is bool for x in (start, end, severe)))
            require(real(cost) and cost >= 0 and (speech or type(cost) is int))
            require(not start or cost > 0)
            require(not end or 0 < cost <= cap)
            require(not severe or (critical and not end))
            if critical:
                risks.append(severe)
            values.append(end)
            first.append(start)
            charges.append(Fraction(str(cost if end else cap)))
        if len(values) != len(ids):
            return None, None, None
        return average(values), average(first) if first else None, average(charges) if charges else None

    risk_missing = False
    for scene in plan["scenes"]:
        fields(scene, "domain weight cap critical basic dialogue")
        d, p, cap, critical = (scene[k] for k in ("domain", "weight", "cap", "critical"))
        require(type(d) is str and d in DOMAINS and type(critical) is bool)
        require(real(cap) and cap > 0 and (speech or type(cap) is int))
        require(p is None or (real(p) and 0 <= p <= 1))
        weights.append(p)
        basic[d].append(collect(scene["basic"], True, cap, critical)[0])
        final, first, charge = collect(scene["dialogue"], False, cap, critical)
        dialogue[d].append(final)
        initial[d].append(first)
        risk_missing |= critical and final is None
        costs.append(charge)
    require(set(trials) <= seen)
    require(all(p is None for p in weights) or
            (None not in weights and abs(math.fsum(weights)-1) <= 1e-12))
    b, B = macro(basic)
    a, D = macro(dialogue)
    _, first = macro(initial)
    R = None if risk_missing or not risks else average(risks)
    L = None
    if D is not None and None not in weights:
        L = sum(Fraction(str(p))*c for p, c in zip(weights, costs))
    S = None if B is None or D is None else 100 * math.sqrt(B * D)
    state, sensitivity = "UNDEFINED", {}
    if None not in (B, D, R, L):
        eligible = (min(b.values()) >= Fraction(str(u)) and min(a.values()) >= Fraction(str(v))
                    and R <= Fraction(str(r)))
        state = "ELIGIBLE" if eligible else "INELIGIBLE"
        if eligible:
            ratio = float(L) / budget
            for gamma, exponent in (("0.5", math.sqrt(ratio)), ("1", ratio), ("2", ratio*ratio)):
                sensitivity[gamma] = 100 * 2**(-exponent)
    return dict(id=plan["id"], channel=plan["channel"], unit="seconds" if speech else "graphemes",
                state=state, missing=missing, domains={d: [b[d], a[d]] for d in DOMAINS},
                B=B, D=D, first=first, S=S, R=R, L=L, Q=sensitivity.get("1"),
                sensitivity=sensitivity, certification="NOT_ISSUED")


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("observations", type=Path)
    args = parser.parse_args()
    try:
        data = [json.loads(p.read_text(encoding="utf8"), object_pairs_hook=unique)
                for p in (args.plan, args.observations)]
        print(json.dumps(audit(*data), default=float, allow_nan=False, indent=2))
    except (ValueError, TypeError, OverflowError, OSError):
        parser.exit(2, '{"state":"INVALID"}\n')
