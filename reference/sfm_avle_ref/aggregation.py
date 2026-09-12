from __future__ import annotations

from .util import geometric_mean


def domain_score(metric_scores: dict[str, float], weights: dict[str, float] | None = None) -> float:
    keys = sorted(metric_scores)
    vals = [metric_scores[k] for k in keys]
    ws = None if weights is None else [weights[k] for k in keys]
    return geometric_mean(vals, ws)


def clqi3(domain_scores: dict[str, float], weights: dict[str, float] | None = None) -> float:
    keys = sorted(domain_scores)
    vals = [domain_scores[k] for k in keys]
    ws = None if weights is None else [weights[k] for k in keys]
    return 100.0 * geometric_mean(vals, ws)


def pareto_relation(a: dict[str, float], b: dict[str, float]) -> str:
    shared = sorted(set(a) & set(b))
    if not shared:
        return "NO-SHARED-DOMAINS"
    a_ge = all(a[k] >= b[k] for k in shared)
    b_ge = all(b[k] >= a[k] for k in shared)
    a_gt = any(a[k] > b[k] for k in shared)
    b_gt = any(b[k] > a[k] for k in shared)
    if a_ge and a_gt:
        return "A-DOMINATES-B"
    if b_ge and b_gt:
        return "B-DOMINATES-A"
    if not a_gt and not b_gt:
        return "EQUAL-ON-SHARED-DOMAINS"
    return "NON-DOMINATED"


def sensitivity(base: dict[str, float], alternatives: dict[str, dict[str, float]]) -> dict[str, float]:
    out = {"base": clqi3(base)}
    for name, scores in sorted(alternatives.items()):
        out[name] = clqi3(scores)
    return out
