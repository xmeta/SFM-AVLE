"""Exact synthetic frequency-weighted communication cost evaluator (#226).

Uses `fractions.Fraction` for exact arithmetic across:
- `L = Σ p_i * E[c_i]` (frequency-weighted expected cost),
- uniform (equal-weight) baseline average,
- detected-error repair / bounded-retry expected cost keeping failed attempts in
  the denominator with an explicit `budget_penalty`,
- exact success probability `s_i = achieved * (1 - e_i^(max_retries + 1))` and
  correct-delivery probability `s_i * (1 - misunderstand_prob_i)`,
- critical rare-event metrics (emergency/refusal/cancel/quantity/time),
- low-frequency expected-cost p95 quantile, achievement rate, and correct rate,
- shared-horizon amortized dynamic-definition overhead linking to #245.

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


def intent_correct_prob(spec: IntentSpec) -> Fraction:
    """Exact probability of an accepted AND correctly understood delivery: `s_i * (1 - m_i)`."""
    return intent_success_prob(spec) * (Fraction(1) - spec.misunderstand_prob)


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
    """Compute frequency-weighted cost, uniform baseline, correct-delivery & tail metrics."""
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
    overall_correct = Fraction(0)
    critical_mass = Fraction(0)
    critical_correct = Fraction(0)
    critical_misunderstand = Fraction(0)
    low_mass = Fraction(0)
    low_achieved = Fraction(0)
    low_correct = Fraction(0)
    low_items: list[tuple[Fraction, Fraction]] = []

    for intent_id, p in dist.items():
        spec = by_id[intent_id]
        c = expected_intent_cost(spec)
        s_i = intent_success_prob(spec)
        ok_i = intent_correct_prob(spec)
        weighted_cost += p * c
        uniform_sum += c
        overall_correct += p * ok_i
        if spec.category in CRITICAL_CATEGORIES:
            critical_mass += p
            critical_correct += p * ok_i
            critical_misunderstand += p * s_i * spec.misunderstand_prob
        if p <= low_freq_threshold:
            low_mass += p
            low_achieved += p * s_i
            low_correct += p * ok_i
            low_items.append((c, p))

    amortized_overhead = (def_cost_D + sync_cost) / total_turns
    uniform_cost = uniform_sum / len(dist)
    low_p95 = _weighted_quantile(low_items, Fraction(95, 100) * low_mass) if low_mass > 0 else None
    low_achieve_rate = (low_achieved / low_mass) if low_mass > 0 else None
    low_correct_rate = (low_correct / low_mass) if low_mass > 0 else None
    crit_correct_rate = (critical_correct / critical_mass) if critical_mass > 0 else None
    crit_misunderstand_rate = (critical_misunderstand / critical_mass) if critical_mass > 0 else None

    return {
        "weighted_cost": weighted_cost,
        "amortized_overhead": amortized_overhead,
        "total_expected_cost": weighted_cost + amortized_overhead,
        "uniform_cost": uniform_cost,
        "overall_correct_rate": overall_correct,
        "low_freq_achievement_rate": low_achieve_rate,
        "low_freq_correct_rate": low_correct_rate,
        "low_freq_expected_cost_p95": low_p95,
        "critical_correct_rate": crit_correct_rate,
        "critical_misunderstand_rate": crit_misunderstand_rate,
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


def _check_prob_bound(value: Fraction | None, label: str) -> None:
    if value is not None and (
        not isinstance(value, Fraction) or not (Fraction(0) <= value <= Fraction(1))
    ):
        raise ValueError(f"{label} must be a Fraction in [0, 1]")


def rank_candidates_by_split(
    dev_probs: Mapping[str, Fraction],
    eval_probs: Mapping[str, Fraction],
    candidates: Mapping[str, Sequence[IntentSpec]],
    *,
    overhead_by_candidate: Mapping[str, tuple[Fraction, Fraction]] | None = None,
    total_turns: int = 1,
    max_critical_misunderstand_rate: Fraction | None = None,
    min_critical_correct_rate: Fraction | None = None,
    min_low_freq_correct_rate: Fraction | None = None,
    min_overall_correct_rate: Fraction | None = None,
    low_freq_threshold: Fraction = Fraction(1, 10),
) -> dict[str, object]:
    """Select the lowest-cost eligible candidate on `dev_probs`, then evaluate on held-out `eval_probs`.

    Notes:
    - Calling without fidelity lower bounds (`min_*_correct_rate`) performs a
      cost-only diagnostic ranking where unachieved candidates can still compete.
    - When a subset (`critical` or `low_freq`) has zero probability mass, its
      rate is `None` and the corresponding bound is vacuously satisfied.
    - `overhead_by_candidate` maps candidate name to `(def_cost_D, sync_cost)`,
      amortized over the single shared `total_turns` horizon for fair comparison.
    - `rank_reversed` is True ONLY when `dev` had a unique winner that remains
      eligible on `eval` yet scores strictly worse than `eval`'s best eligible candidate.
    """
    validate_distribution(dev_probs)
    validate_distribution(eval_probs)
    if not candidates:
        raise ValueError("candidates must be non-empty")
    if type(total_turns) is not int or total_turns <= 0:
        raise ValueError("total_turns must be a positive int")
    _assert_shared_comparison_terms(candidates)
    _check_prob_bound(max_critical_misunderstand_rate, "max_critical_misunderstand_rate")
    _check_prob_bound(min_critical_correct_rate, "min_critical_correct_rate")
    _check_prob_bound(min_low_freq_correct_rate, "min_low_freq_correct_rate")
    _check_prob_bound(min_overall_correct_rate, "min_overall_correct_rate")
    _check_prob_bound(low_freq_threshold, "low_freq_threshold")

    dev_results = {}
    eval_results = {}
    for name, specs in candidates.items():
        if overhead_by_candidate and name in overhead_by_candidate:
            entry = overhead_by_candidate[name]
            if not isinstance(entry, tuple) or len(entry) != 2:
                raise ValueError(f"overhead for {name!r} must be a 2-tuple (def_cost_D, sync_cost)")
            def_d, sync_c = entry
        else:
            def_d, sync_c = Fraction(0), Fraction(0)
        dev_results[name] = evaluate_cost(
            specs, dev_probs, def_cost_D=def_d, sync_cost=sync_c, total_turns=total_turns,
            low_freq_threshold=low_freq_threshold,
        )
        eval_results[name] = evaluate_cost(
            specs, eval_probs, def_cost_D=def_d, sync_cost=sync_c, total_turns=total_turns,
            low_freq_threshold=low_freq_threshold,
        )

    def _eligible(res: dict[str, object]) -> bool:
        if max_critical_misunderstand_rate is not None:
            crit_m = res["critical_misunderstand_rate"]
            if crit_m is not None and crit_m > max_critical_misunderstand_rate:
                return False
        if min_critical_correct_rate is not None:
            crit_ok = res["critical_correct_rate"]
            if crit_ok is not None and crit_ok < min_critical_correct_rate:
                return False
        if min_low_freq_correct_rate is not None:
            low_ok = res["low_freq_correct_rate"]
            if low_ok is not None and low_ok < min_low_freq_correct_rate:
                return False
        if min_overall_correct_rate is not None:
            if res["overall_correct_rate"] < min_overall_correct_rate:
                return False
        return True

    dev_eligible = {n: r["total_expected_cost"] for n, r in dev_results.items() if _eligible(r)}
    if not dev_eligible:
        raise ValueError("no candidates satisfy fidelity constraints on dev_probs")

    dev_best_score = min(dev_eligible.values())
    dev_winners = sorted(n for n, v in dev_eligible.items() if v == dev_best_score)
    tie_on_dev = len(dev_winners) > 1
    selected = dev_winners[0]

    eval_eligible = {n: r["total_expected_cost"] for n, r in eval_results.items() if _eligible(r)}
    if not eval_eligible:
        return {
            "selected_on_dev": selected,
            "best_on_eval": None,
            "dev_winners": dev_winners,
            "eval_winners": [],
            "tie_on_dev": tie_on_dev,
            "tie_on_eval": False,
            "selected_eval_ineligible": True,
            "selected_worse_on_eval": False,
            "rank_reversed": False,
            "dev_scores": {n: r["total_expected_cost"] for n, r in dev_results.items()},
            "eval_scores": {n: r["total_expected_cost"] for n, r in eval_results.items()},
        }

    eval_best_score = min(eval_eligible.values())
    eval_winners = sorted(n for n, v in eval_eligible.items() if v == eval_best_score)
    tie_on_eval = len(eval_winners) > 1
    selected_eval_ineligible = selected not in eval_eligible
    selected_worse_on_eval = (not selected_eval_ineligible) and (eval_eligible[selected] > eval_best_score)
    rank_reversed = (not tie_on_dev) and selected_worse_on_eval

    return {
        "selected_on_dev": selected,
        "best_on_eval": eval_winners[0],
        "dev_winners": dev_winners,
        "eval_winners": eval_winners,
        "tie_on_dev": tie_on_dev,
        "tie_on_eval": tie_on_eval,
        "selected_eval_ineligible": selected_eval_ineligible,
        "selected_worse_on_eval": selected_worse_on_eval,
        "rank_reversed": rank_reversed,
        "dev_scores": {n: r["total_expected_cost"] for n, r in dev_results.items()},
        "eval_scores": {n: r["total_expected_cost"] for n, r in eval_results.items()},
    }
