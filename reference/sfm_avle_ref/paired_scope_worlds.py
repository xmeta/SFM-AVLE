"""Fixed finite worlds for contrastive truth judgments in PAIR-SCOPE."""
from __future__ import annotations

from typing import NamedTuple

from . import paired_scope as scope


class World(NamedTuple):
    contrast: str
    # Each 2 x 2 table is indexed by (A_i, B_j), including the B -> A tables.
    masks: tuple[int, int, int, int]


TABLES = (("see", "xy"), ("see", "yx"), ("help", "xy"), ("help", "yx"))
WORLDS = {
    "w01": World("control",   (3, 3, 3, 3)),
    "w02": World("control",   (5, 5, 5, 5)),
    "w03": World("scope",     (6, 6, 6, 6)),
    "w04": World("scope",     (9, 9, 9, 9)),
    "w05": World("predicate", (5, 5, 3, 3)),
    "w06": World("predicate", (3, 3, 5, 5)),
    "w07": World("direction", (5, 3, 5, 3)),
    "w08": World("direction", (3, 5, 3, 5)),
}


def get_world(world_id: str) -> World:
    if not isinstance(world_id, str) or world_id not in WORLDS:
        raise ValueError("unknown contrast world")
    return WORLDS[world_id]


def evaluate(value: dict, world_id: str) -> bool:
    predicate, direction, _, _ = scope.axes(value)
    mask = get_world(world_id).masks[TABLES.index((predicate, direction))]
    return scope.evaluate(value, mask)


def world_text(world_id: str) -> str:
    """Render all directed relations in a fixed order, independently of the sentence."""
    masks = dict(zip(TABLES, get_world(world_id).masks))
    lines = [
        "World: A={A0,A1}; B={B0,B1}. Each row gives both relations for the ordered",
        "pair (agent, target). 1 means true and 0 means false. Unlisted pairs are false.",
        "agent target sees helps",
    ]
    for direction in scope.ORDERS:
        for i in range(2):
            for j in range(2):
                a, b = f"A{i}", f"B{j}"
                agent, target = (a, b) if direction == "xy" else (b, a)
                bit = 1 << (2 * i + j)
                sees = int(bool(masks["see", direction] & bit))
                helps = int(bool(masks["help", direction] & bit))
                lines.append(f"{agent} {target} {sees} {helps}")
    return "\n".join(lines)


def minimal_pairs(items: list[dict], axis: str) -> list[tuple[str, str]]:
    """Hold the three other AST axes constant while changing the specified one."""
    index = ("predicate", "direction", "scope", "negation").index(axis)
    groups = {}
    for item in items:
        axes = scope.axes(item["ast"])
        key = axes[:index] + axes[index + 1:]
        groups.setdefault(key, []).append(item["id"])
    if len(groups) != 8 or any(len(pair) != 2 for pair in groups.values()):
        raise ValueError("incomplete minimal pairs in the frozen 16-form census")
    return [tuple(pair) for pair in groups.values()]
