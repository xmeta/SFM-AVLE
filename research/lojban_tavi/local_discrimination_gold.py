"""Independent explicit finite truth table for the public discrimination pilot.
No candidate encoder, parser, bitmask evaluator or world generator is imported.
The tables are stated as sets of ordered (agent,target) edges.
"""
from itertools import product

AXES = {f"scope-{i:02d}": a for i, a in enumerate(product(
    ("see", "help"), ("xy", "yx"), ("xy", "yx"), (False, True)))}
A = ("A0", "A1")
B = ("B0", "B1")
# Literal A-indexed/B-indexed pairs. Direction yx reverses the actual ordered edges.
ROW = frozenset((("A0", "B0"), ("A0", "B1")))
COLUMN = frozenset((("A0", "B0"), ("A1", "B0")))
CROSS = frozenset((("A0", "B1"), ("A1", "B0")))
DIAGONAL = frozenset((("A0", "B0"), ("A1", "B1")))
TABLES = {
    "w01": (ROW, ROW, ROW, ROW),
    "w02": (COLUMN, COLUMN, COLUMN, COLUMN),
    "w03": (CROSS, CROSS, CROSS, CROSS),
    "w04": (DIAGONAL, DIAGONAL, DIAGONAL, DIAGONAL),
    "w05": (COLUMN, COLUMN, ROW, ROW),
    "w06": (ROW, ROW, COLUMN, COLUMN),
    "w07": (COLUMN, ROW, COLUMN, ROW),
    "w08": (ROW, COLUMN, ROW, COLUMN),
}
RELATION_KEYS = (("see", "xy"), ("see", "yx"), ("help", "xy"), ("help", "yx"))

def axes(item_id):
    return AXES[item_id]

def edges(world_id, predicate, direction):
    table = TABLES[world_id][RELATION_KEYS.index((predicate, direction))]
    return table if direction == "xy" else frozenset((b, a) for a, b in table)

def truth(item_id, world_id):
    p, d, s, n = axes(item_id)
    relation = edges(world_id, p, d)
    def atom(a, b):
        return ((a, b) if d == "xy" else (b, a)) in relation
    value = (all(any(atom(a, b) for b in B) for a in A)
             if s == "xy" else any(all(atom(a, b) for a in A) for b in B))
    return not value if n else value
