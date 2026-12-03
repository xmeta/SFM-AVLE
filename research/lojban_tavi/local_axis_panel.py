"""Fixed public axis panel; no inference or private holdout."""
from itertools import combinations
import random

from . import local_discrimination_gold as gold
from . import matched_scope as matched
from sfm_avle_ref import paired_scope_worlds as worlds

SEED = 2026120404
AXES = ("predicate", "direction", "scope", "negation")
OPTIONS = (("help", "see"), ("xy", "yx"), ("xy", "yx"), (True, False))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def build_panel():
    """Select disjoint cells by a deterministic, gold-only constrained search.

    Negation cannot be nonflipping in a same-world minimal pair. Its
    nonflip control is a fixed proposition across distinct worlds, not a
    negation contrast. Two explicit scope flip witnesses use w03 and w04.
    Overlapping comparisons are descriptive, not independent observations.
    """
    rng = random.Random(SEED)
    _, _, census = matched.prepare()
    rows = {r["id"]: r for r in census}
    ids = sorted(rows)
    require(len(ids) == 16 and set(ids) == set(gold.AXES), "structure census")
    meanings = {i: tuple(rows[i]["meaning"][1:]) for i in ids}
    truth = {}
    for i in ids:
        require(meanings[i] == gold.axes(i), "semantic oracle disagreement")
        for w in worlds.WORLDS:
            t = gold.truth(i, w)
            require(t == matched.independent_truth(meanings[i], w)
                    == worlds.evaluate(rows[i]["ast"], w), "truth oracle disagreement")
            truth[i,w] = t

    # Eight disjoint pairs with four flips and four nonflips can balance
    # exactly. Additional contrasts reuse existing cells, never requests.
    specs = [
        ("predicate", "flip", None), ("predicate", "nonflip", None),
        ("direction", "flip", None), ("direction", "nonflip", None),
        ("scope", "flip", "w03"), ("scope", "nonflip", None),
        ("negation", "flip", None), ("negation", "world-change-nonflip", None),
    ]

    def candidates(axis, kind, world):
        if kind == "world-change-nonflip":
            out = [((a,w),(a,v)) for a in ids for w,v in combinations(sorted(worlds.WORLDS),2)
                   if truth[a,w] == truth[a,v]]
            rng.shuffle(out)
            return out
        k = AXES.index(axis)
        out = []
        for a,b in combinations(ids,2):
            if [j for j in range(4) if meanings[a][j] != meanings[b][j]] != [k]:
                continue
            for w in sorted(worlds.WORLDS):
                if world is not None and w != world:
                    continue
                x,y = (a,w),(b,w)
                if (truth[x] != truth[y]) == (kind == "flip"):
                    out.append((x,y))
        rng.shuffle(out)
        return out

    pools = [candidates(*spec) for spec in specs]
    scope_extra = candidates("scope", "flip", "w04")

    def world_controls(used):
        out = {}
        for a,b in combinations(sorted(used),2):
            if a[0] == b[0] and a[1] != b[1]:
                kind = "world-change-flip" if truth[a] != truth[b] else "world-change-nonflip"
                out.setdefault(kind, (a,b))
        return out

    # Bounded seeded search: reserve the two w04 cells in distinct primary
    # pairs, so that the extra scope contrast requires no extra cell.
    selected = None
    for _ in range(20000):
        extra = rng.choice(scope_extra)
        used, picked = set(), []
        positives = 0
        for j,pool in enumerate(pools):
            eligible = [(a,b) for a,b in pool if a not in used and b not in used
                        and positives+truth[a]+truth[b] <= 8
                        and positives+truth[a]+truth[b]+2*(len(specs)-j-1)>=8]
            if not eligible:
                break
            # Prefer coverage of reserved cells, retaining seeded variation.
            if rng.random() < .85:
                best = max(len(set(pair)&set(extra)) for pair in eligible)
                eligible = [pair for pair in eligible if len(set(pair)&set(extra))==best]
            a,b = rng.choice(eligible)
            used.update((a,b))
            picked.append((a,b))
            positives += truth[a]+truth[b]
        if len(picked)==len(specs) and positives==8 and set(extra)<=used:
            controls = world_controls(used)
            if "world-change-flip" in controls:
                selected = picked, extra, controls["world-change-flip"]
                break
    require(selected is not None,"balanced panel not found")
    picked, extra, world_flip = selected
    order = [cell for pair in picked for cell in pair]
    # A single alternating positional strategy gets exactly half credit
    # in each order, not merely on average.
    while True:
        rng.shuffle(order)
        if sum(truth[cell] == (i%2==0) for i,cell in enumerate(order)) == 8:
            break
    index = {cell:i for i,cell in enumerate(order)}
    positives = [i for i,c in enumerate(order) if truth[c]]
    negatives = [i for i,c in enumerate(order) if not truth[c]]
    rng.shuffle(positives)
    rng.shuffle(negatives)
    permutation = [None]*len(order)
    for i,j in zip(positives, negatives, strict=True):
        permutation[i],permutation[j] = j,i
    pairs = [{"axis":axis,"kind":kind,"indices":[index[a],index[b]]}
             for (axis,kind,_),(a,b) in zip(specs,picked,strict=True)]
    # Nonflip is explicitly a world-change control, NOT a negation pair.
    pairs.append({"axis":"scope","kind":"flip","indices":[index[c] for c in extra]})
    pairs.append({"axis":"world","kind":"world-change-flip","indices":[index[c] for c in world_flip]})
    decode = []
    for i in ("scope-00","scope-15"):
        options = [list(x) for x in OPTIONS]
        answer = "".join("AB"[o.index(v)] for o,v in zip(options,meanings[i],strict=True))
        decode.append({"item_id":i,"meaning":list(meanings[i]),"options":options,"gold":answer})
    require([c["gold"] for c in decode] == ["BAAB","ABBA"],"decode gold")
    return {
        "seed":SEED,
        "items":[{"item_id":i,"meaning":list(meanings[i])}
                 for i in sorted({c[0] for c in order}|{"scope-00","scope-15"})],
        "decode_cells":decode,
        "world_cells":[{"id":f"axis-{i:02d}","item_id":a,"world":w,"gold":"T" if truth[a,w] else "F"}
                       for i,(a,w) in enumerate(order)],
        "world_pairs":pairs,
        "permutation":permutation,
        "limits":"Public development panel. Negation nonflip is a fixed-proposition world-change control, not a same-world negation contrast. Overlapping pairs are not independent.",
    }
