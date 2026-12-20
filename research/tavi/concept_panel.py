"""Public compositional use probe. No training or hidden confirmation set."""
from itertools import product

from .concept_use import Object, select
from .semantic import analyze

HEADS = {"cup": "kopa", "box": "peko", "bag": "kaba"}
LEAVES = {"water": "pani", "coffee": "kafi", "rice": "riso", "tea": "tana"}
RELATIONS = (("da", "reka"), ("di", "noka"))


def build(path):
    """Construct stimulus and both utterances from an outside-in path."""
    *edges, leaf = path
    short = long = LEAVES[leaf]
    record = Object(leaf)
    for head, field in reversed(edges):
        op, predicate = RELATIONS[field]
        noun = HEADS[head]
        short = f"{op} {short} {noun}"
        long = f"ri {noun} {predicate} re {long}"
        record = (Object(head, purpose=(record,)) if field == 0
                  else Object(head, contents=(record,)))
    return record, "va " + short, "va " + long


def measure(depth):
    paths = [edges + (leaf,) for edges in product(product(HEADS, range(2)), repeat=depth)
             for leaf in LEAVES]
    rows = [build(path) for path in paths]
    scene = [row[0] for row in rows]
    short_cost = long_cost = 0
    for index, (_, short, long) in enumerate(rows):
        if analyze(short) != analyze(long):
            raise AssertionError(paths[index])
        # The unique gold position is fixed by enumeration, not by the decoder.
        if select(short, scene) != (index,) or select(long, scene[::-1]) != (len(scene)-1-index,):
            raise AssertionError(paths[index])
        short_cost += len(short.replace(" ", ""))//2
        long_cost += len(long.replace(" ", ""))//2
    return len(rows), short_cost, long_cost


if __name__ == "__main__":
    for depth in (1, 2):
        print(depth, *measure(depth))
