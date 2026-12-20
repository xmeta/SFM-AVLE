"""Shared-context length diagnostics. Run as python -m research.lojban_tavi.integrated."""
from itertools import combinations
import json
from pathlib import Path

from ..tavi import scope_oracle
from ..tavi.concepts import scope
from . import number_compare

FORMULAS = ("AE_xy", "EA_xy", "AE_yx", "EA_yx")
LANGS = ("tavi", "lojban")


def clause(name):
    # x is universally bound, y existentially bound.
    universal_first = name.startswith("AE")
    rows_first = universal_first == name.endswith("xy")
    first, second = ("rows", "cols") if rows_first else ("cols", "rows")
    a, b = ("all_", "some_") if universal_first else ("some_", "all_")
    return scope.Clause(a + first, b + second, "reported", "yes")


def lojban(name):
    first = name.startswith("AE")
    predicate = "broda" if first == name.endswith("xy") else "se broda"
    return ("ro da " if first else "da ") + predicate + (" de" if first else " ro de")


def parse_lojban(text):
    parts = text.split(" ")
    if parts[:2] == ["ro", "da"] and parts[-1:] == ["de"]:
        order, pred = "AE", parts[2:-1]
    elif parts[:1] == ["da"] and parts[-2:] == ["ro", "de"]:
        order, pred = "EA", parts[1:-2]
    else:
        raise ValueError("quantifiers")
    if pred not in (["broda"], ["se", "broda"]):
        raise ValueError("predicate")
    x_first = (order == "AE") != (len(pred) == 2)
    return order + ("_xy" if x_first else "_yx")


def interpret(text, matrix):
    """Evaluate Lojban in textual binder order using counts."""
    reverse = " se " in text
    needed = 1 if text.startswith("ro ") else len(matrix)
    hits = sum(sum(row) >= needed for row in (zip(*matrix) if reverse else matrix))
    return hits == len(matrix) if needed == 1 else hits > 0


def gold(matrix):
    if len(matrix) == 2:
        mask = sum(v << (4 + 2*i + j) for i, row in enumerate(matrix) for j, v in enumerate(row))
        return scope_oracle.formulas(mask)
    rows, cols = list(map(set, matrix)), list(map(set, zip(*matrix)))
    return {"AE_xy": all(True in r for r in rows), "EA_xy": {True} in cols,
            "AE_yx": all(True in c for c in cols), "EA_yx": {True} in rows}


def relations():
    messages = {n: (scope.pack(clause(n)), lojban(n)) for n in FORMULAS}
    for name, (t, l) in messages.items():
        if scope.unpack(t) != clause(name) or parse_lojban(l) != name:
            raise ValueError("syntax mismatch")
    checks = {}
    for size in (2, 3):
        signatures = {n: [] for n in FORMULAS}
        for mask in range(1 << (size * size)):
            matrix = [[bool(mask & (1 << (size*i+j))) for j in range(size)] for i in range(size)]
            table = [[scope.Cell(v, None, None) for v in row] for row in matrix]
            expected = gold(matrix)
            for n, (t, l) in messages.items():
                if not (scope.evaluate(t, table, compact=True) == expected[n] == interpret(l, matrix)):
                    raise ValueError((size, mask, n))
                signatures[n].append(expected[n])
        distances = {" ".join((a, b)): sum(x != y for x, y in zip(signatures[a], signatures[b]))
                     for a, b in combinations(FORMULAS, 2)}
        if min(distances.values()) == 0:
            raise ValueError("indistinguishable formulas")
        checks[size] = distances
    return messages, checks


def archived(candidates, keys):
    lengths = []
    for key in keys:
        row = candidates[key]
        if (row["status"], row["success"], row["meaning_count"],
                row["matching_world_cells"]) != ("ELIGIBLE", 6560, 6560, 1679360):
            raise ValueError("incomplete archived evidence")
        lengths.append(row["successful_message_cost"]["syllables"]["total"])
    return [6560, *lengths]


def balanced(rows):
    return sum(t/n for n, t, l in rows) / sum(l/n for n, t, l in rows)


def report():
    candidates = json.loads(Path(__file__).with_name("results.json").read_text("utf8"))["candidates"]
    groups = {"property": archived(candidates, ("tavi-literal-payload", "lojban-short-payload"))}
    control = archived(candidates, ("tavi-compact", "lojban-compact"))
    numeric = number_compare.compare()
    for key in ("literal", "arithmetic", "comparison", "count"):
        a, b = [numeric[lang][key] for lang in LANGS]
        if not a["common"] == b["common"] == a["cases"] == b["cases"]:
            raise ValueError("incomplete numeric coverage")
        groups[key] = [a["common"], a["syllables"], b["syllables"]]
    messages, checks = relations()
    groups["relation"] = [len(messages), sum(len(t)//2 for t, _ in messages.values()),
                          sum(sum(2 if w == "broda" else 1 for w in l.split())
                              for _, l in messages.values())]
    totals = list(map(sum, zip(*groups.values())))
    return dict(groups=groups, totals=totals, pooled=totals[1]/totals[2],
                balanced=balanced(list(groups.values())),
                without={k: balanced([row for name, row in groups.items() if name != k])
                         for k in groups}, control=control, messages=messages, differences=checks)


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
