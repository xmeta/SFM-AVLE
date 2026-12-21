"""Non-normative prototype scorer for IL-A everyday expression & dialogue (#225).

This module is strictly a synthetic research prototype and aggregator invariant
harness. It does NOT alter SFM-AVLE normative specifications, fixed contracts,
certification rules, or official scores (nor does it produce HH / S-HH data).
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
from typing import Collection, Iterable, Mapping, Sequence

DOMAINS: tuple[str, ...] = (
    "people_relationships",  # 人と関係
    "food_health",           # 食事・体調
    "location_movement",     # 位置・移動
    "time_schedule",         # 時刻・予定
    "shopping_quantity",     # 買物・数量
    "home_work",             # 家庭・仕事
    "emotion_smalltalk",     # 気持ち・雑談
    "help_safety",           # 助け・危険回避
)

SPEECH_ACTS: tuple[str, ...] = (
    "question",    # 質問
    "request",     # 依頼
    "refusal",     # 拒否
    "agreement",   # 同意
    "apology",     # 謝罪
    "thanks",      # 感謝
    "conjecture",  # 推量
    "correction",  # 訂正
)

CHANNELS: tuple[str, ...] = ("text", "speech")
ACTORS: tuple[str, ...] = ("human", "machine")
STATUSES: tuple[str, ...] = ("measured", "unmeasured", "unexpressible")
EXPRESSION_KINDS: tuple[str, ...] = (
    "dedicated",
    "compositional",
    "unexpressed",
    "canned",
    "silence",
)
SPLITS: tuple[str, ...] = ("dev", "eval")


def _validate_common(
    *,
    domain: str,
    speech_act: str,
    channel: str,
    actor: str,
    status: str,
    source_split: str,
    speaking_seconds: Fraction,
    shared_lexicon_cost: int,
    training_seconds: Fraction,
) -> None:
    if domain not in DOMAINS:
        raise ValueError(f"Unknown domain: {domain!r}")
    if speech_act not in SPEECH_ACTS:
        raise ValueError(f"Unknown speech_act: {speech_act!r}")
    if channel not in CHANNELS:
        raise ValueError(f"Unknown channel: {channel!r}")
    if actor not in ACTORS:
        raise ValueError(f"Unknown actor: {actor!r}")
    if status not in STATUSES:
        raise ValueError(f"Unknown status: {status!r}")
    if source_split not in SPLITS:
        raise ValueError(f"Unknown source_split: {source_split!r}")
    if not isinstance(speaking_seconds, Fraction) or speaking_seconds < 0:
        raise ValueError("speaking_seconds must be a non-negative Fraction")
    if shared_lexicon_cost < 0:
        raise ValueError("shared_lexicon_cost must be non-negative")
    if not isinstance(training_seconds, Fraction) or training_seconds < 0:
        raise ValueError("training_seconds must be a non-negative Fraction")


@dataclass(frozen=True)
class BasicItemResult:
    """Single basic-expression evaluation observation (B)."""

    item_id: str
    domain: str
    speech_act: str
    channel: str
    actor: str
    expression_kind: str
    status: str
    intent_preserved: bool
    required_info_preserved: bool
    intent_inverted: bool
    critical_misunderstanding: bool
    utterance_units: int
    first_try_success: bool
    post_repair_success: bool
    generalization_passed: bool = True
    speaking_seconds: Fraction = Fraction(0)
    shared_lexicon_cost: int = 0
    training_seconds: Fraction = Fraction(0)
    source_split: str = "dev"

    def __post_init__(self) -> None:
        if not self.item_id:
            raise ValueError("item_id must be non-empty")
        _validate_common(
            domain=self.domain,
            speech_act=self.speech_act,
            channel=self.channel,
            actor=self.actor,
            status=self.status,
            source_split=self.source_split,
            speaking_seconds=self.speaking_seconds,
            shared_lexicon_cost=self.shared_lexicon_cost,
            training_seconds=self.training_seconds,
        )
        if self.expression_kind not in EXPRESSION_KINDS:
            raise ValueError(f"Unknown expression_kind: {self.expression_kind!r}")
        if self.utterance_units < 0:
            raise ValueError("utterance_units must be non-negative")
        if self.status != "measured" and (
            self.first_try_success or self.post_repair_success
        ):
            raise ValueError(
                "first_try_success and post_repair_success must be False when "
                f"status is {self.status!r}"
            )
        if self.first_try_success and self.utterance_units == 0:
            raise ValueError(
                "first_try_success requires positive utterance_units (> 0)"
            )
        if (self.first_try_success or self.post_repair_success) and not self.succeeded:
            raise ValueError(
                "first_try_success / post_repair_success require final success"
            )

    @property
    def is_denominator(self) -> bool:
        """Unmeasured items are excluded; unexpressible items remain failures."""
        return self.status in ("measured", "unexpressible")

    @property
    def succeeded(self) -> bool:
        if self.status != "measured":
            return False
        if self.expression_kind in ("unexpressed", "silence"):
            return False
        if not self.generalization_passed:
            return False
        if self.utterance_units <= 0:
            return False
        return (
            self.intent_preserved
            and self.required_info_preserved
            and not self.intent_inverted
            and not self.critical_misunderstanding
        )


@dataclass(frozen=True)
class DialogueResult:
    """Single goal-oriented dialogue observation (D)."""

    dialogue_id: str
    domain: str
    speech_act: str
    channel: str
    actor: str
    turn_budget: int
    turns_used: int
    status: str
    requires_communication: bool
    total_utterance_units: int
    goal_achieved: bool
    first_try_success: bool
    post_repair_success: bool
    critical_misunderstanding: bool
    stale_state_executed: bool
    referent_matched: bool
    state_before: tuple[tuple[str, str], ...]
    state_after: tuple[tuple[str, str], ...]
    expected_state: tuple[tuple[str, str], ...]
    speaking_seconds: Fraction = Fraction(0)
    shared_lexicon_cost: int = 0
    training_seconds: Fraction = Fraction(0)
    source_split: str = "dev"

    def __post_init__(self) -> None:
        if not self.dialogue_id:
            raise ValueError("dialogue_id must be non-empty")
        _validate_common(
            domain=self.domain,
            speech_act=self.speech_act,
            channel=self.channel,
            actor=self.actor,
            status=self.status,
            source_split=self.source_split,
            speaking_seconds=self.speaking_seconds,
            shared_lexicon_cost=self.shared_lexicon_cost,
            training_seconds=self.training_seconds,
        )
        if self.turn_budget < 1:
            raise ValueError("turn_budget must be >= 1")
        if self.turns_used < 0:
            raise ValueError("turns_used must be non-negative")
        if self.total_utterance_units < 0:
            raise ValueError("total_utterance_units must be non-negative")
        if self.total_utterance_units > 0 and self.turns_used == 0:
            raise ValueError(
                "positive total_utterance_units requires turns_used >= 1"
            )
        if self.status != "measured" and (
            self.goal_achieved
            or self.first_try_success
            or self.post_repair_success
        ):
            raise ValueError(
                "goal_achieved, first_try_success, and post_repair_success "
                f"must be False when status is {self.status!r}"
            )
        if self.first_try_success and self.total_utterance_units == 0:
            raise ValueError(
                "first_try_success requires positive total_utterance_units (> 0)"
            )
        if self.requires_communication and (
            self.first_try_success or self.post_repair_success
        ) and not self.succeeded:
            raise ValueError(
                "first_try_success / post_repair_success require final success "
                "within turn_budget"
            )
        if not self.requires_communication and self.first_try_success:
            raise ValueError(
                "zero-utterance control cannot be marked first_try_success"
            )

    @property
    def is_denominator(self) -> bool:
        """Exclude unmeasured items and zero-utterance-solvable controls."""
        return self.requires_communication and self.status in (
            "measured",
            "unexpressible",
        )

    @property
    def succeeded(self) -> bool:
        if self.status != "measured":
            return False
        if not self.requires_communication:
            return False
        if self.total_utterance_units <= 0 or self.turns_used < 1:
            return False
        if self.turns_used > self.turn_budget:
            return False
        return (
            self.goal_achieved
            and not self.stale_state_executed
            and self.referent_matched
            and self.state_after == self.expected_state
            and not self.critical_misunderstanding
        )


@dataclass(frozen=True)
class PanelReport:
    """Aggregated non-normative report for a single (channel, actor, split) slice."""

    channel: str
    actor: str
    source_split: str
    fixed_panel_verified: bool
    panel_complete: bool
    basic_domain_rates: Mapping[str, Fraction | None]
    dialogue_domain_rates: Mapping[str, Fraction | None]
    basic_domain_denom_counts: Mapping[str, int]
    dialogue_domain_denom_counts: Mapping[str, int]
    basic_measurement_rate: Fraction | None
    dialogue_measurement_rate: Fraction | None
    overall_measurement_rate: Fraction | None
    basic_score_b: Fraction | None
    dialogue_score_d: Fraction | None
    basic_domain_min: Fraction | None
    dialogue_domain_min: Fraction | None
    combined_bd_product: Fraction | None
    combined_score: float | None
    critical_misunderstanding_rate: Fraction | None
    first_try_success_rate: Fraction | None
    post_repair_success_rate: Fraction | None
    unmeasured_basic_count: int
    unexpressible_basic_count: int
    unmeasured_dialogue_count: int
    unexpressible_dialogue_count: int
    zero_utterance_controls_excluded: int
    dedicated_basic_count: int
    compositional_basic_count: int
    dedicated_avg_utterance_units: Fraction | None
    compositional_avg_utterance_units: Fraction | None
    avg_turn_count: Fraction | None
    total_speaking_seconds: Fraction
    max_shared_lexicon_cost: int
    max_training_seconds: Fraction


def _mean_fraction(values: Sequence[Fraction]) -> Fraction | None:
    if not values:
        return None
    return sum(values, Fraction(0)) / len(values)


def _domain_rates_and_counts(
    items: Sequence[BasicItemResult | DialogueResult],
) -> tuple[dict[str, Fraction | None], dict[str, int]]:
    rates: dict[str, Fraction | None] = {}
    counts: dict[str, int] = {}
    for domain in DOMAINS:
        denom = [item for item in items if item.domain == domain and item.is_denominator]
        counts[domain] = len(denom)
        if not denom:
            rates[domain] = None
        else:
            ok = sum(1 for item in denom if item.succeeded)
            rates[domain] = Fraction(ok, len(denom))
    return rates, counts


def evaluate_panel(
    basic_items: Iterable[BasicItemResult],
    dialogue_items: Iterable[DialogueResult],
    *,
    expected_channel: str,
    expected_actor: str,
    expected_split: str,
    expected_basic_ids: Collection[str] | None = None,
    expected_dialogue_ids: Collection[str] | None = None,
) -> PanelReport:
    """Evaluate B, D, and 100*sqrt(B*D) for a single (channel, actor, split) slice.

    Mixing text vs speech, human vs machine, or dev vs eval raises ValueError.
    Duplicate item_id / dialogue_id values raise ValueError.
    Aggregate scores (B, D, combined) require both fixed expected ID sets
    (expected_basic_ids and expected_dialogue_ids), full 8-domain coverage,
    and zero unmeasured items; otherwise panel_complete is False and scores
    are gated to None (diagnostic per-domain rates and counts remain visible).
    critical_misunderstanding denotes a final unresolved misunderstanding and
    prevents succeeded=True.
    """
    if expected_channel not in CHANNELS:
        raise ValueError(f"Unknown expected_channel: {expected_channel!r}")
    if expected_actor not in ACTORS:
        raise ValueError(f"Unknown expected_actor: {expected_actor!r}")
    if expected_split not in SPLITS:
        raise ValueError(f"Unknown expected_split: {expected_split!r}")

    basic_list = list(basic_items)
    dialogue_list = list(dialogue_items)

    seen_basic: set[str] = set()
    for item in basic_list:
        if item.item_id in seen_basic:
            raise ValueError(f"Duplicate basic item_id: {item.item_id!r}")
        seen_basic.add(item.item_id)
        if item.channel != expected_channel:
            raise ValueError(
                f"Channel mismatch in basic item {item.item_id}: "
                f"{item.channel!r} != {expected_channel!r}"
            )
        if item.actor != expected_actor:
            raise ValueError(
                f"Actor mismatch in basic item {item.item_id}: "
                f"{item.actor!r} != {expected_actor!r}"
            )
        if item.source_split != expected_split:
            raise ValueError(
                f"Split mismatch in basic item {item.item_id}: "
                f"{item.source_split!r} != {expected_split!r}"
            )

    seen_dialogue: set[str] = set()
    for item in dialogue_list:
        if item.dialogue_id in seen_dialogue:
            raise ValueError(f"Duplicate dialogue_id: {item.dialogue_id!r}")
        seen_dialogue.add(item.dialogue_id)
        if item.channel != expected_channel:
            raise ValueError(
                f"Channel mismatch in dialogue item {item.dialogue_id}: "
                f"{item.channel!r} != {expected_channel!r}"
            )
        if item.actor != expected_actor:
            raise ValueError(
                f"Actor mismatch in dialogue item {item.dialogue_id}: "
                f"{item.actor!r} != {expected_actor!r}"
            )
        if item.source_split != expected_split:
            raise ValueError(
                f"Split mismatch in dialogue item {item.dialogue_id}: "
                f"{item.source_split!r} != {expected_split!r}"
            )

    if expected_basic_ids is not None:
        expected_b_set = set(expected_basic_ids)
        if seen_basic != expected_b_set:
            missing = sorted(expected_b_set - seen_basic)
            extra = sorted(seen_basic - expected_b_set)
            raise ValueError(
                f"Basic panel ID mismatch: missing={missing}, extra={extra}"
            )

    if expected_dialogue_ids is not None:
        expected_d_set = set(expected_dialogue_ids)
        if seen_dialogue != expected_d_set:
            missing = sorted(expected_d_set - seen_dialogue)
            extra = sorted(seen_dialogue - expected_d_set)
            raise ValueError(
                f"Dialogue panel ID mismatch: missing={missing}, extra={extra}"
            )

    b_rates, b_counts = _domain_rates_and_counts(basic_list)
    d_rates, d_counts = _domain_rates_and_counts(dialogue_list)

    unmeasured_basic = sum(1 for x in basic_list if x.status == "unmeasured")
    unexpressible_basic = sum(1 for x in basic_list if x.status == "unexpressible")
    unmeasured_dialogue = sum(1 for x in dialogue_list if x.status == "unmeasured")
    unexpressible_dialogue = sum(
        1 for x in dialogue_list if x.status == "unexpressible"
    )

    fixed_basic_verified = expected_basic_ids is not None
    fixed_dialogue_verified = expected_dialogue_ids is not None
    fixed_panel_verified = fixed_basic_verified and fixed_dialogue_verified

    all_b_covered = all(b_rates[d] is not None for d in DOMAINS)
    all_d_covered = all(d_rates[d] is not None for d in DOMAINS)
    basic_complete = fixed_basic_verified and all_b_covered and unmeasured_basic == 0
    dialogue_complete = (
        fixed_dialogue_verified and all_d_covered and unmeasured_dialogue == 0
    )
    panel_complete = basic_complete and dialogue_complete

    b_values = [r for r in b_rates.values() if r is not None]
    d_values = [r for r in d_rates.values() if r is not None]

    basic_score_b = (
        sum(b_values, Fraction(0)) / len(DOMAINS) if basic_complete else None
    )
    dialogue_score_d = (
        sum(d_values, Fraction(0)) / len(DOMAINS) if dialogue_complete else None
    )

    basic_domain_min = min(b_values) if b_values else None
    dialogue_domain_min = min(d_values) if d_values else None

    if basic_score_b is not None and dialogue_score_d is not None:
        bd_product: Fraction | None = basic_score_b * dialogue_score_d
        combined_score: float | None = 100.0 * math.sqrt(float(bd_product))
    else:
        bd_product = None
        combined_score = None

    b_denom = [x for x in basic_list if x.is_denominator]
    d_denom = [x for x in dialogue_list if x.is_denominator]
    all_denom = [*b_denom, *d_denom]

    d_comm = [x for x in dialogue_list if x.requires_communication]
    basic_measurement_rate = (
        Fraction(len(b_denom), len(basic_list)) if basic_list else None
    )
    dialogue_measurement_rate = (
        Fraction(len(d_denom), len(d_comm)) if d_comm else None
    )
    total_target = len(basic_list) + len(d_comm)
    overall_measurement_rate = (
        Fraction(len(all_denom), total_target) if total_target else None
    )

    critical_rate = (
        Fraction(
            sum(1 for x in all_denom if x.critical_misunderstanding),
            len(all_denom),
        )
        if all_denom
        else None
    )
    first_try_rate = (
        Fraction(sum(1 for x in all_denom if x.first_try_success), len(all_denom))
        if all_denom
        else None
    )
    post_repair_rate = (
        Fraction(sum(1 for x in all_denom if x.post_repair_success), len(all_denom))
        if all_denom
        else None
    )

    dedicated = [
        x
        for x in b_denom
        if x.expression_kind == "dedicated" and x.status == "measured"
    ]
    compositional = [
        x
        for x in b_denom
        if x.expression_kind == "compositional" and x.status == "measured"
    ]

    all_items = [*basic_list, *dialogue_list]
    total_speaking = sum((x.speaking_seconds for x in all_items), Fraction(0))
    max_lexicon = max((x.shared_lexicon_cost for x in all_items), default=0)
    max_training = max((x.training_seconds for x in all_items), default=Fraction(0))

    avg_turns = (
        Fraction(sum(x.turns_used for x in d_denom), len(d_denom)) if d_denom else None
    )

    return PanelReport(
        channel=expected_channel,
        actor=expected_actor,
        source_split=expected_split,
        fixed_panel_verified=fixed_panel_verified,
        panel_complete=panel_complete,
        basic_domain_rates=b_rates,
        dialogue_domain_rates=d_rates,
        basic_domain_denom_counts=b_counts,
        dialogue_domain_denom_counts=d_counts,
        basic_measurement_rate=basic_measurement_rate,
        dialogue_measurement_rate=dialogue_measurement_rate,
        overall_measurement_rate=overall_measurement_rate,
        basic_score_b=basic_score_b,
        dialogue_score_d=dialogue_score_d,
        basic_domain_min=basic_domain_min,
        dialogue_domain_min=dialogue_domain_min,
        combined_bd_product=bd_product,
        combined_score=combined_score,
        critical_misunderstanding_rate=critical_rate,
        first_try_success_rate=first_try_rate,
        post_repair_success_rate=post_repair_rate,
        unmeasured_basic_count=unmeasured_basic,
        unexpressible_basic_count=unexpressible_basic,
        unmeasured_dialogue_count=unmeasured_dialogue,
        unexpressible_dialogue_count=unexpressible_dialogue,
        zero_utterance_controls_excluded=sum(
            1 for x in dialogue_list if not x.requires_communication
        ),
        dedicated_basic_count=len(dedicated),
        compositional_basic_count=len(compositional),
        dedicated_avg_utterance_units=_mean_fraction(
            [Fraction(x.utterance_units) for x in dedicated]
        ),
        compositional_avg_utterance_units=_mean_fraction(
            [Fraction(x.utterance_units) for x in compositional]
        ),
        avg_turn_count=avg_turns,
        total_speaking_seconds=total_speaking,
        max_shared_lexicon_cost=max_lexicon,
        max_training_seconds=max_training,
    )


def build_synthetic_8domain_panel(
    *,
    channel: str = "text",
    actor: str = "human",
    source_split: str = "dev",
    include_dialogues: bool = True,
) -> tuple[list[BasicItemResult], list[DialogueResult]]:
    """Return a synthetic 8-domain fixture (NOT HH / S-HH observations)."""
    basic_items: list[BasicItemResult] = []
    dialogue_items: list[DialogueResult] = []

    for idx, domain in enumerate(DOMAINS):
        speech_act = SPEECH_ACTS[idx]
        basic_items.append(
            BasicItemResult(
                item_id=f"b_{domain}_1",
                domain=domain,
                speech_act=speech_act,
                channel=channel,
                actor=actor,
                expression_kind="dedicated" if idx % 2 == 0 else "compositional",
                status="measured",
                intent_preserved=True,
                required_info_preserved=True,
                intent_inverted=False,
                critical_misunderstanding=False,
                utterance_units=4 if idx % 2 == 0 else 7,
                first_try_success=True,
                post_repair_success=True,
                speaking_seconds=Fraction(2 if idx % 2 == 0 else 4),
                shared_lexicon_cost=20,
                training_seconds=Fraction(60),
                source_split=source_split,
            )
        )
        if include_dialogues:
            expected = (("status", "confirmed"), ("location", "north_exit"))
            dialogue_items.append(
                DialogueResult(
                    dialogue_id=f"d_{domain}_1",
                    domain=domain,
                    speech_act="correction" if domain == "time_schedule" else speech_act,
                    channel=channel,
                    actor=actor,
                    turn_budget=4,
                    turns_used=3 if domain == "time_schedule" else 2,
                    status="measured",
                    requires_communication=True,
                    total_utterance_units=10,
                    goal_achieved=True,
                    first_try_success=domain != "time_schedule",
                    post_repair_success=True,
                    critical_misunderstanding=False,
                    stale_state_executed=False,
                    referent_matched=True,
                    state_before=(("status", "draft"), ("location", "station_front")),
                    state_after=expected,
                    expected_state=expected,
                    speaking_seconds=Fraction(6),
                    shared_lexicon_cost=20,
                    training_seconds=Fraction(60),
                    source_split=source_split,
                )
            )
    return basic_items, dialogue_items


def run_discriminative_controls() -> dict[str, bool]:
    """Verify aggregator handling on 5 injected synthetic negative-control cases.

    NOTE: This tests the scorer's aggregation invariants given pre-labeled
    synthetic observations. It is NOT evidence of detecting real-world
    memorization or always-agree behavior from raw utterances; independent
    observation generation remains follow-up work.
    """
    short_fragment = BasicItemResult(
        item_id="ctrl_short_fragment",
        domain="time_schedule",
        speech_act="request",
        channel="text",
        actor="machine",
        expression_kind="dedicated",
        status="measured",
        intent_preserved=True,
        required_info_preserved=False,  # too short: omits required info
        intent_inverted=False,
        critical_misunderstanding=True,
        utterance_units=1,
        first_try_success=False,
        post_repair_success=False,
    )

    canned_generalization_fail = BasicItemResult(
        item_id="ctrl_canned_gen_fail",
        domain="emotion_smalltalk",
        speech_act="thanks",
        channel="text",
        actor="machine",
        expression_kind="canned",
        status="measured",
        intent_preserved=True,
        required_info_preserved=True,
        intent_inverted=False,
        critical_misunderstanding=False,
        utterance_units=2,
        first_try_success=False,
        post_repair_success=False,
        generalization_passed=False,  # failed held-out paraphrase/variation
    )

    always_agree = DialogueResult(
        dialogue_id="ctrl_always_agree",
        domain="help_safety",
        speech_act="refusal",
        channel="text",
        actor="machine",
        turn_budget=3,
        turns_used=1,
        status="measured",
        requires_communication=True,
        total_utterance_units=1,
        goal_achieved=False,
        first_try_success=False,
        post_repair_success=False,
        critical_misunderstanding=True,
        stale_state_executed=True,
        referent_matched=False,
        state_before=(("action", "proceed"),),
        state_after=(("action", "proceed"),),
        expected_state=(("action", "cancel"),),
    )

    silence = DialogueResult(
        dialogue_id="ctrl_silence",
        domain="location_movement",
        speech_act="question",
        channel="text",
        actor="machine",
        turn_budget=3,
        turns_used=0,
        status="measured",
        requires_communication=True,
        total_utterance_units=0,
        goal_achieved=False,
        first_try_success=False,
        post_repair_success=False,
        critical_misunderstanding=False,
        stale_state_executed=False,
        referent_matched=False,
        state_before=(("location", "unknown"),),
        state_after=(("location", "unknown"),),
        expected_state=(("location", "north_exit"),),
    )

    stale_after_correction = DialogueResult(
        dialogue_id="ctrl_stale_state",
        domain="time_schedule",
        speech_act="correction",
        channel="text",
        actor="machine",
        turn_budget=4,
        turns_used=3,
        status="measured",
        requires_communication=True,
        total_utterance_units=8,
        goal_achieved=True,  # even if partner thinks it succeeded
        first_try_success=False,
        post_repair_success=False,
        critical_misunderstanding=True,
        stale_state_executed=True,  # executed old station_front after correction
        referent_matched=True,
        state_before=(("time", "15:00"), ("location", "station_front")),
        state_after=(("time", "15:00"), ("location", "station_front")),
        expected_state=(("time", "15:00"), ("location", "north_exit")),
    )

    return {
        "short_unexpressive_fragment_rejected": not short_fragment.succeeded,
        "canned_generalization_failure_rejected": (
            not canned_generalization_fail.succeeded
        ),
        "always_agree_rejected": not always_agree.succeeded,
        "zero_communication_silence_rejected": not silence.succeeded,
        "stale_state_after_refusal_or_correction_rejected": (
            not stale_after_correction.succeeded
        ),
    }
