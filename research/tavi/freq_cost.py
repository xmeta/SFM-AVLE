"""Exact synthetic frequency-weighted communication cost evaluator (#226).

Uses `fractions.Fraction` for exact arithmetic across:
- `L = Σ p_i * E[c_i]` (frequency-weighted expected cost),
- uniform (equal-weight) baseline average,
- detected-error repair / bounded-retry expected cost keeping failed attempts in
  the denominator with an explicit `budget_penalty`,
- critical rare-event misunderstanding rate (emergency/refusal/cancel/quantity/time),
- low-frequency tail cost (p95) and achievement rate,
- amortized dynamic-definition overhead linking to #245 (`typed_definitions.breakeven_report`).

Important: All inputs in this module are synthetic sensitivity-analysis controls.
Real-world conversational frequency distributions (e.g., CEJC / Switchboard) are
NOT bundled or measured here, so no claim of everyday real-world superiority is made.
"""
from dataclasses import dataclass
from fractions import Fraction
from typing import Mapping, Sequence


CRITICAL_CATEGORIES = frozenset({"emergency", "refusal", "cancel", "quantity", "time"})


@dataclass(frozen=True)
class IntentSpec:
    intent_id: str
    category: str
    base_cost: Fraction
    check_cost: Fraction = Fraction(0)
    error_prob: Fraction = Fraction(0)
    misunderstand_prob: Fraction = Fraction(0)
    retry_cost: Fraction = Fraction(0)
    budget_penalty: Fraction = Fraction(20)
    max_retries: int = 1
    achieved: bool = True

    def __post_init__(self):
        if type(self.intent_id) is not str or not self.intent_id:
            raise ValueError("intent_id must be a non-empty string")
        if type(self.max_retries) is not int or self.max_retries < 0:
            raise ValueError("max_retries must be a non-negative int")
        for label in ("base_cost", "check_cost", "retry_cost", "budget_penalty"):
            val = getattr(self, label)
            if not isinstance(val, Fraction) or val < 0:
                raise ValueError(f"{label} must be a non-negative Fraction")
        for label in ("error_prob", "misunderstand_prob"):
            val = getattr(self, label)
            if not isinstance(val, Fraction) or not (Fraction(0) <= val <= Fraction(1)):
                raise ValueError(f"{label} must be a Fraction in [0, 1]")
        if type(self.achieved) is not bool:
            raise ValueError("achieved must be a strict bool")


def validate_distribution(probs: Mapping[str, Fraction]) -> dict[str, Fraction]:
    """Validate that `probs` is a non-empty exact probability distribution summing to 1."""
    if not probs:
        raise ValueError("probability distribution must be non-empty")
    total = Fraction(0)
    checked: dict[str, Fraction] = {}
    for k, v in probs.items():
        if type(k) is not str or not k:
            raise ValueError("intent key must be a non-empty string")
        if not isinstance(v, Fraction) or v < 0:
            raise ValueError(f"probability for {k!r} must be a non-negative Fraction")
        checked[k] = v
        total += v
    if total != Fraction(1):
        raise ValueError(f"probabilities must sum to 1, got {total}")
    return checked


def expected_intent_cost(spec: IntentSpec) -> Fraction:
    """Exact expected cost for one intent with bounded retries and failure penalty.

    Unachieved intents (unexpressed, over-omitted, no-response) stay in the
    denominator and incur `budget_penalty` rather than being dropped.
    """
    if not spec.achieved:
        return spec.budget_penalty
    attempt = spec.base_cost + spec.check_cost
    e = spec.error_prob
    # Probability of failing on each of `max_retries + 1` attempts.
    expected = Fraction(0)
    prob_reach = Fraction(1)
    for k in range(spec.max_retries + 1):
        expected += prob_reach * attempt
        if k < spec.max_retries:
            # Detected error triggers retry_cost + next attempt.
            expected += prob_reach * e * spec.retry_cost
        prob_reach *= e
    # Residual failure after exhausting retries incurs budget_penalty.
    expected += prob_reach * spec.budget_penalty
    return expected


def _weighted_quantile(items: Sequence[tuple[Fraction, Fraction]], q: Fraction) -> Fraction:
    """Exact weighted quantile over `(cost, prob)` pairs sorted by cost ascending."""
    ordered = sorted(items, key=lambda pair: pair[0])
    cum = Fraction(0)
    for cost, prob in ordered:
        cum += prob
        if cum >= q:
            return cost
    return ordered[-1][0]


def evaluate_cost(
    specs: Sequence[IntentSpec],
    probs: Mapping[str, Fraction],
    *,
    def_cost_D: Fraction = Fraction(0),
    sync_cost: Fraction = Fraction(0),
    total_turns: int = 1,
    low_freq_threshold: Fraction = Fraction(1, 10),
) -> dict[str, object]:
    """Compute frequency-weighted cost, uniform baseline, tail & critical metrics."""
    dist = validate_distribution(probs)
    if type(total_turns) is not int or total_turns <= 0:
        raise ValueError("total_turns must be a positive int")
    if not isinstance(def_cost_D, Fraction) or def_cost_D < 0:
        raise ValueError("def_cost_D must be a non-negative Fraction")
    if not isinstance(sync_cost, Fraction) or sync_cost < 0:
        raise ValueError("sync_cost must be a non-negative Fraction")

    by_id: dict[str, IntentSpec] = {}
    for s in specs:
        if s.intent_id in by_id:
            raise ValueError(f"duplicate intent_id: {s.intent_id!r}")
        by_id[s.intent_id] = s

    missing = set(dist.keys()) - set(by_id.keys())
    if missing:
        raise ValueError(f"missing IntentSpec for: {sorted(missing)}")

    weighted_cost = Fraction(0)
    uniform_sum = Fraction(0)
    critical_mass = Fraction(0)
    critical_misunderstand = Fraction(0)
    low_mass = Fraction(0)
    low_achieved = Fraction(0)
    low_items: list[tuple[Fraction, Fraction]] = []

    for intent_id, p in dist.items():
        spec = by_id[intent_id]
        c = expected_intent_cost(spec)
        weighted_cost += p * c
        uniform_sum += c
        if spec.category in CRITICAL_CATEGORIES:
            critical_mass += p
            critical_misunderstand += p * spec.misunderstand_prob
        if p <= low_freq_threshold:
            low_mass += p
            if spec.achieved:
                low_achieved += p
            low_items.append((c, p))

    amortized_overhead = (def_cost_D + sync_cost) / total_turns
    uniform_cost = uniform_sum / len(dist)
    low_p95 = _weighted_quantile(low_items, Fraction(95, 100) * low_mass) if low_mass > 0 else None
    low_achieve_rate = (low_achieved / low_mass) if low_mass > 0 else None
    crit_rate = (critical_misunderstand / critical_mass) if critical_mass > 0 else None

    return {
        "weighted_cost": weighted_cost,
        "amortized_overhead": amortized_overhead,
        "total_expected_cost": weighted_cost + amortized_overhead,
        "uniform_cost": uniform_cost,
        "low_freq_achievement_rate": low_achieve_rate,
        "low_freq_p95_cost": low_p95,
        "critical_misunderstand_rate": crit_rate,
    }


def rank_candidates_by_split(
    dev_probs: Mapping[str, Fraction],
    eval_probs: Mapping[str, Fraction],
    candidates: Mapping[str, Sequence[IntentSpec]],
) -> dict[str, object]:
    """Select the lowest-cost candidate on `dev_probs`, then report held-out `eval_probs`."""
    validate_distribution(dev_probs)
    validate_distribution(eval_probs)
    if not candidates:
        raise ValueError("candidates must be non-empty")

    dev_scores = {
        name: evaluate_cost(specs, dev_probs)["total_expected_cost"]
        for name, specs in candidates.items()
    }
    selected = min(sorted(dev_scores.keys()), key=lambda n: dev_scores[n])
    eval_scores = {
        name: evaluate_cost(specs, eval_probs)["total_expected_cost"]
        for name, specs in candidates.items()
    }
    eval_best = min(sorted(eval_scores.keys()), key=lambda n: eval_scores[n])
    return {
        "selected_on_dev": selected,
        "best_on_eval": eval_best,
        "rank_reversed": selected != eval_best,
        "dev_scores": dev_scores,
        "eval_scores": eval_scores,
    }
