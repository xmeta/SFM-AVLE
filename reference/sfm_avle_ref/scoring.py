from __future__ import annotations

import math
from statistics import NormalDist
from typing import Iterable, Sequence

from .util import clip01, geometric_mean, mean

UNDEFINED = "UNDEFINED"
NA = "N/A"


def rate(successes: int, total: int) -> float:
    if total <= 0:
        raise ValueError("total must be > 0")
    return clip01(successes / total)


def f1_counts(tp: int, fp: int, fn: int, *, positive_gold_required: bool = False) -> float | None:
    if min(tp, fp, fn) < 0:
        raise ValueError("counts must be non-negative")
    if positive_gold_required and tp + fn == 0:
        return None
    if tp + fp == 0 or tp == 0:
        return 0.0
    precision = tp / (tp + fp)
    recall = tp / (tp + fn) if tp + fn else 0.0
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def f1_structural(unique_valid_rate: float, invalid_rejection_rate: float) -> float:
    return math.sqrt(clip01(unique_valid_rate) * clip01(invalid_rejection_rate))


def f2_roundtrip(matches: int, total: int) -> float:
    return rate(matches, total)


def f3_semantic(equivalent: int, total: int) -> float:
    return rate(equivalent, total)


def f4_implementation_agreement(agreements: int, total: int) -> float:
    return rate(agreements, total)


def semantic_fidelity(matched_weight: float, predicted_weight: float, gold_weight: float) -> float:
    if gold_weight <= 0:
        raise ValueError("empty/zero-weight gold is a benchmark error")
    if predicted_weight <= 0:
        return 0.0
    precision = clip01(matched_weight / predicted_weight)
    recall = clip01(matched_weight / gold_weight)
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def c1(channel_fidelities: dict[str, float]) -> float:
    return geometric_mean([channel_fidelities[k] for k in sorted(channel_fidelities)])


def c2_channel(expressibility: float, recoverability: float) -> float:
    return math.sqrt(clip01(expressibility) * clip01(recoverability))


def c2(channels: dict[str, tuple[float, float]]) -> float:
    return geometric_mean([c2_channel(*channels[k]) for k in sorted(channels)])


def novelty_generalization_ratio(
    open_fidelity: float, matched_known_fidelity: float | None, matched_known_count: int | None = None,
) -> dict[str, float | str | None]:
    """C2 diagnostic for a single preregistered novelty class, stratum and channel."""
    fidelities = [open_fidelity]
    if matched_known_fidelity is not None:
        fidelities.append(matched_known_fidelity)
    for fidelity in fidelities:
        if type(fidelity) not in (int, float) or not 0 <= fidelity <= 1:
            raise ValueError("NGR fidelity must be a finite number in [0, 1]")
    if matched_known_count is not None and (type(matched_known_count) is not int or matched_known_count < 0):
        raise ValueError("matched_known_count must be a non-negative integer")
    if matched_known_fidelity is None or matched_known_count is None or matched_known_count < 5:
        return {"status": "NGR-UNDEFINED", "value": None}
    if matched_known_fidelity == 0:
        return {"status": "NGR-UNDEFINED-ZERO-BASELINE", "value": None}
    return {"status": "DEFINED", "value": min(1.0, open_fidelity / matched_known_fidelity)}


def score_ngr_cells(cells: list[dict]) -> list[dict]:
    if not isinstance(cells, list):
        raise ValueError("ngr_cells must be an array")
    results = []
    seen = set()
    for cell in cells:
        if not isinstance(cell, dict):
            raise ValueError("each NGR cell must be an object")
        key = (cell.get("novelty_class"), cell.get("complexity_stratum"))
        if not all(isinstance(part, str) and part.strip() for part in key) or key in seen:
            raise ValueError("NGR cells require a unique, named novelty class and complexity stratum per channel")
        seen.add(key)
        matched_set = cell.get("matched_set_id")
        count = cell.get("matched_known_count")
        known = cell.get("matched_known_fidelity")
        if matched_set is None:
            if known is not None or count not in (None, 0):
                raise ValueError("NGR matched observations require matched_set_id")
        elif not isinstance(matched_set, str) or not matched_set.strip():
            raise ValueError("matched_set_id must name the preregistered set")
        if count == 0 and known is not None:
            raise ValueError("an empty matched set cannot have a mean fidelity")
        open_fidelity = cell.get("open_fidelity")
        diagnostic = novelty_generalization_ratio(open_fidelity, known, count)
        results.append({
            "novelty_class": key[0], "complexity_stratum": key[1], "matched_set_id": matched_set,
            "open_fidelity": open_fidelity, "matched_known_count": count, "matched_known_fidelity": known,
            "novelty_generalization_ratio": diagnostic["value"], "ngr_status": diagnostic["status"],
        })
    return results


def ngr_diagnostics(channel: dict) -> dict:
    rows = score_ngr_cells(channel.get("ngr_cells", []))
    supplied = "ngr_cells" in channel
    coverage = "UNKNOWN"
    missing = None
    if "registered_ngr_cells" in channel:
        registry = channel["registered_ngr_cells"]
        if not isinstance(registry, list):
            raise ValueError("registered_ngr_cells must be an array")
        expected = set()
        for entry in registry:
            if not isinstance(entry, dict):
                raise ValueError("invalid registered NGR cell")
            key = (entry.get("novelty_class"), entry.get("complexity_stratum"))
            if not all(isinstance(x, str) and x.strip() for x in key) or key in expected:
                raise ValueError("invalid or duplicate registered NGR cell")
            expected.add(key)
        observed = {(r["novelty_class"], r["complexity_stratum"]) for r in rows}
        if observed - expected:
            raise ValueError("unregistered NGR observations")
        missing = [{"novelty_class": n, "complexity_stratum": s,
                    "ngr_status": "NGR-UNDEFINED", "novelty_generalization_ratio": None}
                   for n, s in sorted(expected - observed)]
        coverage = "PARTIAL" if missing else "COMPLETE"
    return {
        "ngr_input_status": "OMITTED" if not supplied else ("PROVIDED" if rows else "EMPTY"),
        "ngr_coverage": coverage,
        "missing_ngr_cells": missing,
        "ngr_status": "BY-CELL" if rows else "NGR-UNDEFINED",
        "novelty_generalization_ratio": None,
        "ngr_cells": rows,
    }


def q_cost(cost: float | str | None, budget: float, gamma: float = 1.0) -> float:
    if cost in (None, UNDEFINED):
        return 0.0
    if budget <= 0 or gamma <= 0:
        raise ValueError("budget and gamma must be > 0")
    c = float(cost)
    if c < 0:
        raise ValueError("cost must be >= 0")
    return math.exp(-math.log(2) * (c / budget) ** gamma)


def threshold_cost_score(costs: dict[str, float | str | None], budgets: dict[str, float], gamma: float = 1.0) -> float:
    keys = sorted(budgets, key=float)
    if set(keys) != set(costs):
        raise ValueError("cost/budget threshold mismatch")
    return geometric_mean([q_cost(costs[k], budgets[k], gamma) for k in keys])


def _horizon_sort_key(value: str) -> tuple[int, str]:
    text = str(value)
    try:
        return (int(text[1:] if text.startswith("h") else text), text)
    except ValueError:
        return (10**9, text)


def c3_reuse(
    costs: dict[str, dict[str, float | str | None]],
    budgets: dict[str, dict[str, float]],
    gamma: float = 1.0,
    weights: dict[str, dict[str, float]] | None = None,
) -> dict[str, object]:
    """C3a aggregation introduced in SFM-AVLE 3.6.1 and retained in 3.8.0."""
    if set(costs) != set(budgets) or not budgets:
        raise ValueError("C3a cost/budget threshold grid mismatch")
    thresholds = sorted(budgets, key=float)
    first_horizons = set(budgets[thresholds[0]])
    if not first_horizons:
        raise ValueError("C3a requires at least one reuse horizon")
    for tau in thresholds:
        if set(budgets[tau]) != first_horizons or set(costs[tau]) != first_horizons:
            raise ValueError("C3a cost/budget horizon grid mismatch")
    horizons = sorted(first_horizons, key=_horizon_sort_key)

    if weights is None:
        per_cell = 1.0 / (len(thresholds) * len(horizons))
        cell_weights = {tau: {h: per_cell for h in horizons} for tau in thresholds}
        weight_rule = "EQUAL-OVER-REQUIRED-TAU-X-H"
    else:
        if set(weights) != set(thresholds):
            raise ValueError("C3a weight threshold grid mismatch")
        cell_weights = {}
        total = 0.0
        for tau in thresholds:
            if set(weights[tau]) != set(horizons):
                raise ValueError("C3a weight horizon grid mismatch")
            cell_weights[tau] = {}
            for h in horizons:
                w = float(weights[tau][h])
                if w <= 0:
                    raise ValueError("C3a required cell weights must be strictly positive")
                cell_weights[tau][h] = w
                total += w
        if not math.isclose(total, 1.0, rel_tol=0.0, abs_tol=1e-9):
            raise ValueError("C3a cell weights must sum to 1")
        weight_rule = "PREREGISTERED-POSITIVE-CELL-WEIGHTS"

    flat_q: list[float] = []
    flat_w: list[float] = []
    cells: dict[str, dict[str, dict[str, object]]] = {}
    for tau in thresholds:
        cells[tau] = {}
        for h in horizons:
            cost = costs[tau][h]
            budget = float(budgets[tau][h])
            q = q_cost(cost, budget, gamma)
            status = "UNDEFINED" if cost in (None, UNDEFINED) else "DEFINED"
            cells[tau][h] = {
                "cost": cost, "budget": budget, "q": q, "status": status,
                "weight": cell_weights[tau][h],
            }
            flat_q.append(q)
            flat_w.append(cell_weights[tau][h])

    q_reuse = geometric_mean(flat_q, flat_w)
    q_by_horizon: dict[str, float] = {}
    for h in horizons:
        vals = [float(cells[tau][h]["q"]) for tau in thresholds]
        ws = [cell_weights[tau][h] for tau in thresholds]
        q_by_horizon[h] = geometric_mean(vals, ws)
    return {
        "q": q_reuse,
        "cells": cells,
        "q_by_horizon": q_by_horizon,
        "aggregation": "WEIGHTED-GEOMETRIC-MEAN-OVER-TAU-X-H",
        "weight_rule": weight_rule,
    }


def c3_channel(one_shot: float, reuse: float | None) -> float:
    return clip01(one_shot) if reuse is None else math.sqrt(clip01(one_shot) * clip01(reuse))


def c3(channels: dict[str, tuple[float, float | None]]) -> float:
    return geometric_mean([c3_channel(*channels[k]) for k in sorted(channels)])


def c4_channel(clean: float, perturbed: Sequence[float]) -> dict[str, float | None]:
    if not perturbed:
        raise ValueError("perturbed conditions required")
    fpert = mean(clip01(x) for x in perturbed)
    if clean <= 0:
        return {"relative_retention": None, "perturbed_fidelity": fpert, "q": 0.0}
    rrel = mean(min(1.0, clip01(x) / clean) for x in perturbed)
    return {"relative_retention": rrel, "perturbed_fidelity": fpert, "q": math.sqrt(rrel * fpert)}


def c4(channels: dict[str, tuple[float, Sequence[float]]]) -> float:
    return geometric_mean([float(c4_channel(*channels[k])["q"]) for k in sorted(channels)])


def interactive_repair_gain(one_shot: float | str | None, interactive: float | str | None) -> dict[str, float | str | None]:
    one_defined = one_shot not in (None, UNDEFINED)
    int_defined = interactive not in (None, UNDEFINED)
    if one_defined and float(one_shot) == 0:
        return {"status": "IRG-UNDEFINED-ZERO-BASELINE", "value": None}
    if not one_defined and int_defined:
        return {"status": "ONE-SHOT-UNREACHABLE", "value": None}
    if one_defined and not int_defined:
        return {"status": "INTERACTIVE-UNREACHABLE", "value": None}
    if not one_defined and not int_defined:
        return {"status": "UNREACHABLE-BOTH", "value": None}
    return {"status": "DEFINED", "value": 1.0 - float(interactive) / float(one_shot)}


def c5(channels: dict[str, tuple[dict[str, float | str | None], dict[str, float], float]]) -> float:
    vals = [threshold_cost_score(costs, budgets, gamma) for costs, budgets, gamma in (channels[k] for k in sorted(channels))]
    return geometric_mean(vals)


def v1(categories: dict[str, dict[str, int]]) -> dict[str, object]:
    scores: dict[str, float | None] = {}
    for name, c in sorted(categories.items()):
        scores[name] = f1_counts(c["tp"], c["fp"], c["fn"], positive_gold_required=True)
    valid = [x for x in scores.values() if x is not None]
    if not valid:
        raise ValueError("no valid V1 categories")
    return {"by_category": scores, "q": mean(valid), "excluded_categories": [k for k, v in scores.items() if v is None]}


def v2(false_accept_critical: int, critical_total: int) -> float:
    if critical_total <= 0:
        raise ValueError("critical_total must be > 0")
    return clip01(1.0 - false_accept_critical / critical_total)


def v3(false_activations: dict[str, tuple[int, int]]) -> dict[str, object]:
    bfa: dict[str, float] = {}
    for key, (bad, total) in sorted(false_activations.items()):
        if total <= 0:
            raise ValueError("V3 category total must be > 0")
        bfa[key] = bad / total
    if not bfa:
        raise ValueError("V3 requires at least one boundary category")
    return {"bfa": bfa, "q": clip01(1.0 - max(bfa.values()))}


def h1(time_score_points: Sequence[tuple[float, float]], total_time: float | None = None) -> float:
    pts = sorted((float(t), clip01(s)) for t, s in time_score_points)
    if len(pts) < 2:
        raise ValueError("H1 requires at least two time points")
    T = float(total_time if total_time is not None else pts[-1][0] - pts[0][0])
    if T <= 0:
        raise ValueError("total time must be > 0")
    area = sum((t1 - t0) * (s0 + s1) / 2 for (t0, s0), (t1, s1) in zip(pts, pts[1:]))
    return clip01(area / T)


def h2(times: dict[str, float | str | None], budgets: dict[str, float]) -> float:
    keys = sorted(budgets, key=float)
    vals = []
    for k in keys:
        t = times.get(k, UNDEFINED)
        vals.append(0.0 if t in (None, UNDEFINED) else math.exp(-math.log(2) * float(t) / budgets[k]))
    return geometric_mean(vals)


def h3(hit_rate: float, false_alarm_rate: float, correction_n: int | None = None) -> dict[str, float]:
    def adjust(p: float) -> float:
        if 0 < p < 1:
            return p
        if not correction_n or correction_n <= 0:
            raise ValueError("extreme H/F rates require correction_n")
        return 0.5 / correction_n if p <= 0 else 1 - 0.5 / correction_n
    h, f = adjust(hit_rate), adjust(false_alarm_rate)
    dprime = NormalDist().inv_cdf(h) - NormalDist().inv_cdf(f)
    auc = NormalDist().cdf(dprime / math.sqrt(2))
    return {"d_prime": dprime, "auc": auc, "q": clip01(2 * auc - 1)}


def p1_formal(unique_segmentation_rate: float, homophone_collision_probability: float) -> float:
    return math.sqrt(clip01(unique_segmentation_rate) * clip01(1.0 - homophone_collision_probability))


def p1_cell(boundary_tp: int, boundary_fp: int, boundary_fn: int, lexical_recovery_accuracy: float) -> float:
    if boundary_tp + boundary_fn == 0:
        raise ValueError("INVALID-SPEECH-BENCHMARK-CELL")
    brf = f1_counts(boundary_tp, boundary_fp, boundary_fn) or 0.0
    return math.sqrt(brf * clip01(lexical_recovery_accuracy))


def p1_empirical(channels: dict[str, Sequence[float]]) -> float:
    channel_scores = [mean(channels[k]) for k in sorted(channels)]
    return geometric_mean(channel_scores)


def p1(q_formal: float, q_empirical: float) -> float:
    return math.sqrt(clip01(q_formal) * clip01(q_empirical))


def p2(group_scores: Sequence[float]) -> float:
    return mean(clip01(x) for x in group_scores)


def p3(channels: dict[str, Sequence[float]]) -> float:
    return geometric_mean([mean(clip01(x) for x in channels[k]) for k in sorted(channels)])


def x1(neutral_structure_agreement: float, semantic_correctness: float) -> float:
    return math.sqrt(clip01(neutral_structure_agreement) * clip01(semantic_correctness))


def x2(text_roundtrip: float, phonology_roundtrip: float) -> float:
    return math.sqrt(clip01(text_roundtrip) * clip01(phonology_roundtrip))


def x3(cells: dict[str, tuple[float, float]]) -> float:
    if not cells:
        raise ValueError("X3 requires at least one empirical cell")
    return geometric_mean([math.sqrt(clip01(cells[k][0]) * clip01(cells[k][1])) for k in sorted(cells)])


def x4(cost: float | str | None, budget: float, gamma: float = 1.0) -> float:
    return q_cost(cost, budget, gamma)


def m1(p95_time: float, peak_memory: float, time_budget: float, memory_budget: float) -> float:
    qt = math.exp(-math.log(2) * p95_time / time_budget)
    qm = math.exp(-math.log(2) * peak_memory / memory_budget)
    return math.sqrt(qt * qm)


def d1(fidelities: Iterable[float]) -> float:
    return mean(clip01(x) for x in fidelities)


def e1(group_means: Sequence[float]) -> dict[str, float]:
    vals = [float(x) for x in group_means]
    if not vals:
        raise ValueError("E1 requires groups")
    avg = mean(vals)
    worst = min(vals)
    gap = max(vals) - worst
    ratio = 0.0 if avg == 0 else worst / avg
    return {"worst": worst, "gap": gap, "ratio": ratio, "q": 0.0 if avg == 0 else clip01(ratio)}


SCORER_CAPABILITIES = {
    "F1": "automatic from parse-count observations",
    "F2": "automatic from canonical round-trip outcomes",
    "F3": "automatic once semantic-equivalence outcomes exist",
    "F4": "automatic from independent implementation outcomes",
    "C1": "automatic from channel semantic fidelities",
    "C2": "automatic from expressibility/recoverability observations",
    "C3": "automatic once one-shot and C3a (fidelity-threshold x reuse-horizon) cost observations are supplied",
    "C4": "automatic from clean/perturbation fidelities",
    "C5": "automatic from interactive fidelity-constrained cost observations",
    "V1": "automatic from TP/FP/FN counts",
    "V2": "automatic from critical false-accept counts; assurance level remains ordinal evidence",
    "V3": "automatic from boundary false-activation counts",
    "H1": "automatic aggregation; human acquisition experiment required",
    "H2": "automatic aggregation; human timing/fidelity experiment required",
    "H3": "automatic aggregation; human signal-detection experiment required",
    "P1": "automatic aggregation; empirical speech trials required for empirical component",
    "P2": "automatic aggregation; human articulatory experiment required",
    "P3": "automatic aggregation; empirical speech semantic-recovery trials required",
    "X1": "automatic once formal structure/semantic outcomes exist",
    "X2": "automatic once both formal round-trip outcomes exist",
    "X3": "automatic aggregation; acoustic/human/ASR/TTS trials may be required",
    "X4": "automatic if profile explicitly scores it; otherwise diagnostic",
    "M1": "automatic from benchmarked runtime/memory observations",
    "D1": "automatic aggregation from discourse fidelity observations",
    "E1": "automatic aggregation; population-stratified empirical measurements required",
}
