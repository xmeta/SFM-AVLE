"""Development probes for #201. All worlds and queries here are public."""
from itertools import product
from typing import NamedTuple


class World(NamedTuple):
    present: int       # bitset of optional objects
    alias: int         # referent of a second name, first names agent 0
    edges: int         # two agents by two destinations, row major
    group: int         # subset of agents
    history: int       # lamp at ticks 0, 1, 2
    outcomes: int      # lamp after reset with switch off, on
    observation: int   # -1 absent, 0 negative, 1 positive
    grants: int        # agents explicitly permitted to reset


AXES = ("existence", "identity", "relation", "inclusion", "time",
        "causation", "observation", "permission")


def scope(edges):
    rows = (edges & 3, edges >> 2)
    return all(rows), bool(rows[0] & rows[1])


def answers(w):
    each_has_destination, common_destination = scope(w.edges)
    return (
        bool(w.present),
        w.alias == 0,
        each_has_destination and not common_destination,
        bool(w.group & (1 << w.alias)),
        w.history == 7,
        w.outcomes == 2,
        w.observation == 0,
        bool(w.grants & (1 << w.alias)),
    )


def audit():
    representatives = {}
    for w in product(range(4), range(2), range(16), range(4), range(8),
                     range(4), range(-1, 2), range(4)):
        world = World(*w)
        representatives.setdefault(answers(world), world)
    lost = {}
    for i, axis in enumerate(AXES):
        projected = {key[:i] + key[i + 1:] for key in representatives}
        lost[axis] = len(representatives) - len(projected)
    return representatives, lost


if __name__ == "__main__":
    worlds, loss = audit()
    print(len(worlds), loss)
    for i, axis in enumerate(AXES):
        print(axis, worlds[(False,) * 8], worlds[tuple(i == j for j in range(8))])
