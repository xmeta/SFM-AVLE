"""Exact synthetic frequency-weighted communication cost evaluator (#226).

Uses `fractions.Fraction` for exact arithmetic across:
- `L = Σ p_i * E[c_i]` (frequency-weighted expected cost),
- uniform (equal-weight) baseline average,
- detected-error repair / bounded-retry expected cost keeping failed attempts in
  the denominator with an explicit `budget_penalty`,
- exact success probability `s_i = 1 - e_i^(max_retries + 1)` (0 if not achieved),
- critical rare-event misunderstanding rate (emergency/refusal/cancel/quantity/time),
- low-frequency expected-cost p95 quantile and effective achievement rate,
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
    misunderstand_prob: Fraction = Fraction(0)  # P(misunderstand | accepted)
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


def intent_success_prob(spec: IntentSpec) -> Fraction:
    """Exact probability of achieving an accepted delivery within `max_retries`."""
    if not spec.achieved:
        return Fraction(0)
    return Fraction(1) - (spec.error_prob ** (spec.max_retries + 1))


def expected_intent_cost(spec: IntentSpec) -> Fraction:
    """Exact expected cost for one intent with bounded retries and failure penalty.

    Unachieved intents (unexpressed, over-omitted, no-response) stay in the
    denominator and incur `budget_penalty` rather than being dropped.
    """
    if not spec.achieved:
        return spec.budget_penalty
    attempt = spec.base_cost + spec.check_cost
    e = spec.error_prob
    expected = Fraction(0)
    prob_reach = Fraction(1)
    for k in range(spec.max_retries + 1):
        expected += prob_reach * attempt
        if k < spec.max_retries:
            expected += prob_reach * e * spec.retry_cost
        prob_reach *= e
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
    """Compute frequency-weighted cost, uniform baseline, tail & critical metrics.

    Definitions:
    - `low_freq_achievement_rate`: weighted average of `s_i = achieved * (1 - e_i^(r_i + 1))`
      over intents with `p_i <= low_freq_threshold`.
    - `low_freq_expected_cost_p95`: weighted 95th percentile of *per-intent expected costs*
      (not realized single-attempt/retry outcome costs) over the low-frequency subset.
    - `critical_misunderstand_rate`: `Σ_{crit} p_i * s_i * misunderstand_prob_i / Σ_{crit} p_i`
      where `misunderstand_prob_i` is `P(misunderstand | accepted)`.
    """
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
        s_i = intent_success_prob(spec)
        weighted_cost += p * c
        uniform_sum += c
        if spec.category in CRITICAL_CATEGORIES:
            critical_mass += p
            critical_misunderstand += p * s_i * spec.misunderstand_prob
        if p <= low_freq_threshold:
            low_mass += p
            low_achieved += p * s_i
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
        "low_freq_expected_cost_p95": low_p95,
        "critical_misunderstand_rate": crit_rate,
    }


def _assert_shared_comparison_terms(candidates: Mapping[str, Sequence[IntentSpec]]) -> None:
    """Require identical `(category, budget_penalty, max_retries)` per intent across candidates."""
    baseline: dict[str, tuple[str, Fraction, int]] | None = None
    for name, specs in candidates.items():
        current: dict[str, tuple[str, Fraction, int]] = {}
        for s in specs:
            if s.intent_id in current:
                raise ValueError(f"candidate {name!r} has duplicate intent_id {s.intent_id!r}")
            current[s.intent_id] = (s.category, s.budget_penalty, s.max_retries)
        if baseline is None:
            baseline = current
        elif current != baseline:
            raise ValueError(
                f"candidate {name!r} does not share identical (intent_id, category, budget_penalty, max_retries)"
            )


def rank_candidates_by_split(
    dev_probs: Mapping[str, Fraction],
    eval_probs: Mapping[str, Fraction],
    candidates: Mapping[str, Sequence[IntentSpec]],
    *,
    overhead_by_candidate: Mapping[str, tuple[Fraction, Fraction, int]] | None = None,
    max_critical_misunderstand_rate: Fraction | None = None,
) -> dict[str, object]:
    """Select the lowest-cost eligible candidate on `dev_probs`, then evaluate on held-out `eval_probs`.

    Enforces shared `(category, budget_penalty, max_retries)` across all candidates,
    optionally filters by `critical_misunderstand_rate <= max_critical_misunderstand_rate`,
    accepts optional per-candidate `(def_cost_D, sync_cost, total_turns)` amortization,
    and distinguishes strict rank reversals from ties.
    """
    validate_distribution(dev_probs)
    validate_distribution(eval_probs)
    if not candidates:
        raise ValueError("candidates must be non-empty")
    _assert_shared_comparison_terms(candidates)
    if max_critical_misunderstand_rate is not None and (
        not isinstance(max_critical_misunderstand_rate, Fraction)
        or not (Fraction(0) <= max_critical_misunderstand_rate <= Fraction(1))
    ):
        raise ValueError("max_critical_misunderstand_rate must be a Fraction in [0, 1]")

    dev_results = {}
    eval_results = {}
    for name, specs in candidates.items():
        if overhead_by_candidate and name in overhead_by_candidate:
            def_d, sync_c, turns = overhead_by_candidate[name]
        else:
            def_d, sync_c, turns = Fraction(0), Fraction(0), 1
        dev_results[name] = evaluate_cost(
            specs, dev_probs, def_cost_D=def_d, sync_cost=sync_c, total_turns=turns
        )
        eval_results[name] = evaluate_cost(
            specs, eval_probs, def_cost_D=def_d, sync_cost=sync_c, total_turns=turns
        )

    def _eligible(res: dict[str, object]) -> bool:
        if max_critical_misunderstand_rate is None:
            return True
        crit = res["critical_misunderstand_rate"]
        return crit is None or crit <= max_critical_misunderstand_rate

    dev_eligible = {n: r["total_expected_cost"] for n, r in dev_results.items() if _eligible(r)}
    eval_eligible = {n: r["total_expected_cost"] for n, r in eval_results.items() if _eligible(r)}
    if not dev_eligible or not eval_eligible:
        raise ValueError("no candidates satisfy max_critical_misunderstand_rate")

    dev_best_score = min(dev_eligible.values())
    eval_best_score = min(eval_eligible.values())
    dev_winners = sorted(n for n, v in dev_eligible.items() if v == dev_best_score)
    eval_winners = sorted(n for n, v in eval_eligible.items() if v == eval_best_score)
    selected = dev_winners[0]

    # Strict reversal only if the dev-selected candidate is strictly worse on eval (not tied).
    rank_reversed = (selected not in eval_eligible) or (eval_eligible[selected] > eval_best_score)
    return {
        "selected_on_dev": selected,
        "best_on_eval": eval_winners[0],
        "dev_winners": dev_winners,
        "eval_winners": eval_winners,
        "tie_on_dev": len(dev_winners) > 1,
        "tie_on_eval": len(eval_winners) > 1,
        "rank_reversed": rank_reversed,
        "dev_scores": {n: r["total_expected_cost"] for n, r in dev_results.items()},
        "eval_scores": {n: r["total_expected_cost"] for n, r in eval_results.items()},
    }
