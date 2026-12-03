"""Proposed order manifest for a frozen, unexecuted acquisition design."""
from collections import Counter, defaultdict
from hashlib import sha1, sha256
from itertools import combinations
from pathlib import Path
import json

from . import matched_scope_acquisition as parent

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "reference/fixtures/matched-scope-order-control.json"
BLOB = "b2457edb13fcd45a990f4b678710a60d74fe77f9"
AXES = ("predicate", "direction", "scope", "negated")


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def blob(raw):
    return sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def contract():
    raw = PATH.read_bytes()
    require(blob(raw) == BLOB, "contract changed")
    c = json.loads(raw)
    for path, pin in c["parents"].items():
        require(blob((ROOT / path).read_bytes()) == pin, "parent changed: " + path)
    require(Path(parent.__file__).resolve() ==
            (ROOT / "reference/sfm_avle_ref/matched_scope_acquisition.py").resolve(),
            "parent module path")
    require((c["protocol"], c["evidence_role"], c["certification_effect"]) ==
            ("MATCHED-SCOPE-ORDER-CONTROL/0.1.1", "PUBLIC-DEVELOPMENT-DESIGN", "NONE"),
            "identity")
    require(c["execution"]["status"] == "NOT-RUN" and c["execution"]["approved_requests"] == 0,
            "execution boundary")
    return c, sha256(raw).hexdigest()


def selection_report(c, parent_plan):
    cfg = c["selection_diagnostic"]
    require(tuple(cfg["axis_order"]) == AXES, "axes")
    registered = {(s["fold"], s["budget"]): tuple(int(x.split("-")[1]) for x in s["forward"])
                  for s in parent_plan["schedules"]}
    result = []
    for fold in c["schedule"]["folds"]:
        # Enumerate unions of complement pairs without using the parent selector.
        train = {i for i in range(16) if i.bit_count() % 2 != fold}
        pairs = sorted((i, 15-i) for i in train if i < 15-i)
        for budget in c["schedule"]["budgets"][1:]:
            alternatives = []
            for choice in combinations(pairs, budget // 2):
                selected = tuple(sorted(i for pair in choice for i in pair))
                require(len(selected) == len(set(selected)) == budget and set(selected) <= train,
                        "selection census")
                require(all(sum((i >> b) & 1 for i in selected)*2 == budget for b in range(4)),
                        "marginal balance")
                tables = []
                for a, b in combinations(range(4), 2):
                    cells = [0]*4
                    for i in selected:
                        cells[2*((i >> (3-a)) & 1) + ((i >> (3-b)) & 1)] += 1
                    tables.append({"axes": [AXES[a], AXES[b]], "counts_00_01_10_11": cells,
                                   "perfect_association": cells[0]+cells[3] in (0,budget),
                                   "uniform": len(set(cells)) == 1})
                perfect = sum(t["perfect_association"] for t in tables)
                uniform = sum(t["uniform"] for t in tables)
                require(perfect == cfg["expected_perfect_pairs"][str(budget)] and
                        uniform == cfg["expected_uniform_pairs"][str(budget)], "pairwise census")
                alternatives.append({"ids": [f"scope-{i:02d}" for i in selected],
                                     "registered": selected == registered[fold,budget],
                                     "perfect_pairs": perfect, "uniform_pairs": uniform,
                                     "tables": tables})
            require(len(alternatives) == cfg["expected_sets_per_fold"][str(budget)] and
                    sum(a["registered"] for a in alternatives) == 1, "alternative census")
            result.append({"fold": fold, "budget": budget, "alternatives": alternatives})
    return result


def build():
    c, digest = contract()
    cfg = c["schedule"]
    plan = parent.build()
    require(plan["execution_status"] == "NOT-RUN" and plan["approved_requests"] == 0,
            "parent execution boundary")
    arms = cfg["arms"]
    by_key = {}
    for row in plan["rows"]:
        key = (row["fold"], row["target_id"], row["instruction"], row["budget"],
               row["order"], row["arm"])
        require(key not in by_key, "duplicate parent key")
        require(sha256(row["wire_utf8"].encode("utf-8")).hexdigest() == row["wire_sha256"],
                "parent wire digest")
        by_key[key] = row
    entries, blocks = [], []
    positions, first_counts, joint = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    costs = {a: Counter() for a in arms}
    for fold in cfg["folds"]:
        targets = [f"scope-{i:02d}" for i in range(16) if i.bit_count()%2 == fold]
        for rank, target in enumerate(targets):
            for ii, instruction in enumerate(cfg["instructions"]):
                for bi, budget in enumerate(cfg["budgets"]):
                    offset = (rank + fold + ii + bi) % len(arms)
                    orders = (["shared"] if budget == 0 else
                              ["reverse", "forward"] if (rank+ii+bi)%2 else ["forward", "reverse"])
                    if budget:
                        first_counts[fold,instruction,budget][orders[0]] += 1
                    for order in orders:
                        block = len(blocks)
                        row_ids = []
                        for pos, arm in enumerate(arms[offset:] + arms[:offset]):
                            row = by_key[fold,target,instruction,budget,order,arm]
                            positions[fold,instruction,budget,order,arm][pos] += 1
                            if budget:
                                joint[instruction,budget,order,arm,pos]["first" if order == orders[0] else "second"] += 1
                            row_ids.append(row["id"])
                            entries.append({"row_id": row["id"], "wire_sha256": row["wire_sha256"],
                                            "block": block, "position": pos})
                            costs[arm].update(row["cost"])
                        blocks.append({"block": block, "fold": fold, "target_id": target,
                                       "instruction": instruction, "budget": budget, "order": order,
                                       "row_ids": row_ids})
    ids = [r["row_id"] for r in entries]
    require(len(ids) == len(set(ids)) == cfg["rows"] == len(by_key)
            and set(ids) == {r["id"] for r in plan["rows"]}, "row coverage")
    require(len(blocks) == cfg["blocks"] and
            sum(b["order"] == "shared" for b in blocks) == cfg["shared_blocks"] and
            len(first_counts) == 12 and sum(sum(v.values()) for v in first_counts.values())
            == cfg["paired_blocks"], "block census")
    require(len(positions) == 224 and all(v == Counter(range(8)) for v in positions.values()),
            "condition position balance")
    require(all(v == {"forward":4,"reverse":4} for v in first_counts.values()),
            "first order balance")
    require(len(joint) == 768 and all(v == {"first":1,"second":1} for v in joint.values()),
            "cross-fold joint balance")
    # Verify actual pair positions and exact wire equivalence except demo order.
    pairs = defaultdict(dict)
    for b in blocks:
        if b["budget"]:
            key = (b["fold"],b["target_id"],b["instruction"],b["budget"])
            pairs[key][b["order"]] = b
    require(len(pairs) == cfg["paired_blocks"], "pair census")
    by_id = {r["id"]:r for r in plan["rows"]}
    for pair in pairs.values():
        f, r = pair["forward"], pair["reverse"]
        require(abs(f["block"]-r["block"]) == 1, "pair adjacency")
        for a, b in zip(f["row_ids"],r["row_ids"],strict=True):
            aa, bb = by_id[a], by_id[b]
            require(aa["arm"] == bb["arm"] and aa["cost"] == bb["cost"]
                    and aa["demo_ids"] == bb["demo_ids"][::-1], "matched pair")
            wa, wb = json.loads(aa["wire_utf8"]), json.loads(bb["wire_utf8"])
            wb["examples"].reverse()
            require(wa == wb, "paired wire")
    total = Counter()
    for row in plan["rows"]:
        total.update(row["cost"])
    combined = Counter()
    for a in costs.values():
        combined.update(a)
    require(total == combined, "cost coverage")
    return {"protocol": c["protocol"], "contract_blob": BLOB, "contract_sha256": digest,
            "parent_plan_sha256": sha256(encoded(plan)).hexdigest(),
            "ordered_ids_sha256": sha256(encoded(ids)).hexdigest(),
            "evidence_role": c["evidence_role"], "certification_effect": "NONE",
            "execution_status": "NOT-RUN", "approved_requests": 0, "model": None,
            "provider": None, "n_requests": len(entries), "n_blocks": len(blocks),
            "position_cells": len(positions), "paired_blocks": len(pairs),
            "joint_position_precedence_cells": len(joint),
            "first_order_counts": [{"fold":k[0],"instruction":k[1],"budget":k[2],**v}
                                   for k,v in sorted(first_counts.items())],
            "planned_cost_totals": dict(total),
            "planned_cost_by_arm": {a:dict(v) for a,v in costs.items()},
            "selection_sensitivity": selection_report(c,plan),
            "entries": entries, "blocks": blocks}


if __name__ == "__main__":
    print(encoded(build()).decode("utf-8"))
