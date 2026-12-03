"""Offline matched-scope acquisition design; no provider or execution."""
from collections import Counter
from hashlib import sha1, sha256
from pathlib import Path
import json

from research.lojban_tavi import matched_scope as matched

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "reference/fixtures/matched-scope-acquisition-v2.json"
BLOB = "a9b4fb286484cc3d6b1c7f63f11f15d233140de4"
FIELDS = ("predicate", "direction", "scope", "negated")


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
    for path, pin in c["parent_blobs"].items():
        require(blob((ROOT / path).read_bytes()) == pin, "parent changed: " + path)
    require(Path(matched.__file__).resolve() ==
            (ROOT / "research/lojban_tavi/matched_scope.py").resolve(), "parent module path")
    require((c["protocol"], c["evidence_role"], c["certification_effect"]) ==
            ("MATCHED-SCOPE-ACQUISITION/0.2.0", "PUBLIC-DEVELOPMENT-DESIGN", "NONE"), "identity")
    require(c["execution"]["status"] == "NOT-RUN" and
            c["execution"]["approved_requests"] == 0, "execution boundary")
    return c, sha256(raw).hexdigest()


def schedule(fold, budget):
    require(fold in (0, 1) and budget in (0, 2, 4, 8), "schedule")
    train = [i for i in range(16) if i.bit_count() % 2 != fold]
    pairs = [(i, i ^ 15) for i in train if i < (i ^ 15)]
    require(len(pairs) == 4, "complement pairs")
    chosen = sorted(i for pair in pairs[:budget // 2] for i in pair)
    require(len(chosen) == budget and len(set(chosen)) == budget
            and set(chosen) <= set(train), "selection")
    require(all(sum((i >> k) & 1 for i in chosen) * 2 == budget for k in range(4)),
            "axis balance")
    return chosen


def build():
    c, digest = contract()
    pop = c["population"]
    pc, parent_digest, source = matched.prepare()
    arms = pop["arms"]
    require(arms == pc["candidates"], "registered arms")
    previous = json.loads((ROOT / "reference/fixtures/scope-acquisition-design.json").read_bytes())
    rules = {**previous["rules"], **c["additional_rules"]}
    require(set(rules) == set(arms), "rules coverage")
    items = {}
    for i, row in enumerate(source):
        expected = ("assert", "help" if i & 8 else "see", "yx" if i & 4 else "xy",
                    "yx" if i & 2 else "xy", bool(i & 1))
        require(row["id"] == f"scope-{i:02d}" and row["meaning"] == expected, "registered meaning")
        require(set(row["surfaces"]) == set(arms), "surface coverage")
        items[i] = {"id": row["id"], "gold": dict(zip(FIELDS, expected[1:], strict=True)),
                    "surfaces": row["surfaces"]}
    require(len(items) == pop["meanings"] == 16, "population")
    require(all(len({row["surfaces"][a] for row in items.values()}) == 16 for a in arms),
            "surface collision")
    rows, schedules = [], []
    conditions = [(0, "shared")] + [(b, o) for b in pop["budgets"] if b for o in pop["orders"]]
    for fold in pop["folds"]:
        for b in pop["budgets"]:
            selected = schedule(fold, b)
            schedules.append({"fold": fold, "budget": b,
                              "forward": [items[i]["id"] for i in selected],
                              "reverse": [items[i]["id"] for i in reversed(selected)],
                              "axis_one_counts": [sum((i >> k) & 1 for i in selected)
                                                  for k in (3, 2, 1, 0)]})
        for i in items:
            if i.bit_count() % 2 != fold:
                continue
            target = items[i]
            for instruction in pop["instructions"]:
                for budget, order in conditions:
                    selected = schedule(fold, budget)
                    if order == "reverse":
                        selected.reverse()
                    demos = [items[j] for j in selected]
                    offset = (len(rows) // len(arms)) % len(arms)
                    for arm in arms[offset:] + arms[:offset]:
                        wire = {"instruction": previous["common_instruction"],
                                "rules": rules[arm] if instruction == "rules" else "",
                                "examples": [{"surface": d["surfaces"][arm], "meaning": d["gold"]}
                                             for d in demos],
                                "target": target["surfaces"][arm]}
                        raw = encoded(wire)
                        rows.append({
                            "id": ":".join(map(str, (fold, target["id"], instruction, budget, order, arm))),
                            "fold": fold, "target_id": target["id"], "arm": arm,
                            "instruction": instruction, "budget": budget, "order": order,
                            "demo_ids": [d["id"] for d in demos], "gold": target["gold"],
                            "wire_utf8": raw.decode("utf-8"), "wire_sha256": sha256(raw).hexdigest(),
                            "cost": {"common_instruction_bytes": len(wire["instruction"].encode("utf-8")),
                                     "rules_bytes": len(wire["rules"].encode("utf-8")),
                                     "examples_json_bytes": len(encoded(wire["examples"])),
                                     "target_utf8_bytes": len(wire["target"].encode("utf-8")),
                                     "wire_utf8_bytes": len(raw)}})
    groups = Counter((r["arm"], r["instruction"], r["budget"], r["order"]) for r in rows)
    require(len(rows) == len({r["id"] for r in rows}) == pop["expected_requests"]
            and len(groups) == 112 and set(groups.values()) == {16}, "row census")
    return {"protocol": c["protocol"], "contract_blob": BLOB, "contract_sha256": digest,
            "matched_scope_contract_sha256": parent_digest,
            "evidence_role": c["evidence_role"], "certification_effect": "NONE",
            "execution_status": "NOT-RUN", "approved_requests": 0,
            "model": None, "provider": None, "n_requests": len(rows),
            "schedules": schedules, "rows": rows}


def valid(v):
    return (type(v) is dict and set(v) == set(FIELDS)
            and v["predicate"] in ("see", "help") and v["direction"] in ("xy", "yx")
            and v["scope"] in ("xy", "yx") and type(v["negated"]) is bool)


def summarize(responses):
    """Normalized answers only, not raw-response validation or execution evidence."""
    plan = build()
    require(type(responses) is dict and set(responses) <= {r["id"] for r in plan["rows"]},
            "unknown response ID")
    groups = {}
    for r in plan["rows"]:
        key = (r["arm"], r["instruction"], r["budget"], r["order"])
        g = groups.setdefault(key, {"n": 0, "missing": 0, "invalid": 0, "exact": 0,
                                   "field_correct": dict.fromkeys(FIELDS, 0),
                                   "planned_cost_totals": Counter()})
        g["n"] += 1
        g["planned_cost_totals"].update(r["cost"])
        if r["id"] not in responses:
            g["missing"] += 1
        elif not valid(responses[r["id"]]):
            g["invalid"] += 1
        else:
            v = responses[r["id"]]
            g["exact"] += v == r["gold"]
            for field in FIELDS:
                g["field_correct"][field] += v[field] == r["gold"][field]
    for g in groups.values():
        require(g["n"] == 16, "group denominator")
        g["exact_count_bounds"] = [g["exact"], g["exact"] + g["missing"]]
        g["status"] = "INCOMPLETE" if g["missing"] else "COMPLETE"
        g["planned_cost_totals"] = dict(g["planned_cost_totals"])
    return {"protocol": plan["protocol"], "plan_sha256": sha256(encoded(plan)).hexdigest(),
            "evidence_role": "NORMALIZED-ANSWERS-DIAGNOSTIC-NOT-EXECUTION",
            "certification_effect": "NONE", "n_requests": len(plan["rows"]),
            "n_supplied": len(responses), "groups": [{"key": list(k), **v} for k,v in groups.items()],
            "thresholds": "NOT-ASSESSED", "empirical_cost": "NOT-MEASURED",
            "uncertainty": "FINITE-MISSINGNESS-BOUNDS-NOT-CONFIDENCE-INTERVAL"}


if __name__ == "__main__":
    print(encoded(build()).decode("utf-8"))
