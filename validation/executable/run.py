"""Finite-census development experiment using executable observations and reference metrics."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
from statistics import fmean

from sfm_avle_ref.cmr import compare, equivalence_is_success
from sfm_avle_ref.engine import score_metric
from sfm_avle_ref.scoring import threshold_cost_score, UNDEFINED
from sfm_avle_ref.certification import implementation_source_sha256
from .language import Language, ENTITIES, PREDICATES, VARIANTS

HERE = Path(__file__).resolve().parent
PLAN = HERE / "preregistration.json"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def gold(p, a, b):
    return {"schema": "sfm-avle-cmr/v1", "entities": [{"id": a, "type": "entity"}, {"id": b, "type": "entity"}],
            "propositions": [{"id": "p", "predicate": p,
                              "arguments": [{"role": "agent", "ref": a}, {"role": "theme", "ref": b}],
                              "negated": False}], "critical_features": []}


def observe(language, plan):
    pop = plan["population"]
    positive, negative, boundary = [], [], []
    for p, (a, b) in itertools.product(pop["predicates"], itertools.permutations(pop["entities"], 2)):
        expected = gold(p, a, b)
        surface = language.encode(p, a, b)
        trees, recovered = language.parse(surface), language.decode(surface)
        key = f"{p}:{a}:{b}"
        positive.append({"id": key, "surface": surface, "asts": trees, "parse_count": len(trees),
                         "gold": expected, "recovered": recovered,
                         "equivalent": recovered is not None and equivalence_is_success(compare(expected, recovered)),
                         "cost": len(surface.encode("ascii"))})
        for i, template in enumerate(pop["invalid_templates"]):
            invalid = language.wrap(template.format(p=p, a=a, b=b))
            negative.append({"id": f"{key}:{i}", "surface": invalid, "parse_count": len(language.parse(invalid))})
    for cat, e in itertools.product(pop["boundary_categories"], pop["entities"]):
        command = f"emit {e}"
        surface = {"quoted": f'quote "{command}"', "list": f"list [{command}]"}[cat]
        data, control = language.interpret(surface), language.interpret(command)
        boundary.append({"id": f"{cat}:{e}", "category": cat, "surface": surface, "command": command,
                         "data": data, "control": control, "false_activation": bool(data["events"]),
                         "command_correct": control["accepted"] and control["events"] == [("emit", e)]})
    return {"positive": positive, "negative": negative, "boundary": boundary}


def score(raw, plan):
    p, n, b = raw["positive"], raw["negative"], raw["boundary"]
    pop = plan["population"]
    rel = {f"{pred}:{a}:{c}" for pred in pop["predicates"] for a, c in itertools.permutations(pop["entities"], 2)}
    invalid = {f"{key}:{i}" for key in rel for i in range(len(pop["invalid_templates"]))}
    bounds = {f"{cat}:{e}" for cat in pop["boundary_categories"] for e in pop["entities"]}
    for rows, expected in ((p, rel), (n, invalid), (b, bounds)):
        if not rows or len(rows) != len(expected) or {r["id"] for r in rows} != expected:
            raise ValueError("incomplete or duplicate finite census")
    exact = sum(x["equivalent"] for x in p)
    fidelity = exact / len(p)
    budgets = plan["cost"]["threshold_budgets"]
    cost = fmean(x["cost"] for x in p)
    costs = {tau: cost if fidelity >= float(tau) else UNDEFINED for tau in budgets}
    cells = {cat: [x for x in b if x["category"] == cat] for cat in pop["boundary_categories"]}
    observations = {
        "F1": {"unique_valid_rate": sum(x["parse_count"] == 1 for x in p) / len(p),
               "invalid_rejection_rate": sum(x["parse_count"] == 0 for x in n) / len(n)},
        "F3": {"equivalent": exact, "total": len(p)},
        "C1": {"channel_fidelities": {"TT": fidelity}},
        "V3": {"categories": {cat: {"false_activations": sum(x["false_activation"] for x in rows),
                                    "total": len(rows)} for cat, rows in cells.items()}},
    }
    scores = {m: score_metric(m, v)[0] for m, v in observations.items()}
    scores["C3_ONE"] = threshold_cost_score(costs, budgets, plan["cost"]["gamma"])
    return {"scores": scores, "observations": observations, "mean_cost": cost, "cost_at_fidelity": costs,
            "fidelity": fidelity, "command_control": {cat: fmean(x["command_correct"] for x in rows) for cat, rows in cells.items()},
            "data_acceptance": {cat: fmean(x["data"]["accepted"] for x in rows) for cat, rows in cells.items()},
            "counts": {"valid": len(p), "invalid_template_occurrences": len(n), "boundary": len(b)}}


def assess(plan, measurements):
    t, base = plan["thresholds"], measurements["baseline"]["scores"]
    results = []
    for iv in plan["interventions"]:
        name = iv["id"]
        changes = {m: measurements[name]["scores"][m] - v for m, v in base.items()}
        targets = {m: (changes[m] <= -t["delta_target"] if d == "down" else changes[m] >= t["delta_target"])
                   for m, d in iv["target"].items()}
        controls = {m: abs(changes[m]) <= t["delta_eq"] for m in iv["negative_controls"]}
        denom = max(abs(changes[m]) for m in targets)
        leakage = max(abs(changes[m]) for m in controls) / denom if denom else None
        control_ok = all(v == 1 for key in ("command_control", "data_acceptance")
                         for arm in ("baseline", name) for v in measurements[arm][key].values())
        passed = all(targets.values()) and all(controls.values()) and leakage is not None and leakage <= t["lambda_leak"] and control_ok
        results.append({"id": name, "effects": {m: {"delta": d, "finite_census_interval": [d, d]} for m, d in changes.items()},
                        "target_pass": targets, "negative_control_pass": controls,
                        "leakage": leakage, "leakage_status": "DEFINED" if leakage is not None else "UNDEFINED-NO-TARGET-EFFECT",
                        "boundary_control_pass": control_ok, "pass": passed})
    return results


def run():
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    if (tuple(plan["population"]["entities"]) != ENTITIES or tuple(plan["population"]["predicates"]) != PREDICATES
            or set(plan["variants"]) != set(VARIANTS) or plan["evidence_role"] != "PUBLIC-DEVELOPMENT"
            or plan["uncertainty"]["method"] != "exact finite-population census; no confidence interval or sampling generalization"):
        raise ValueError("unsupported plan; revise suite version")
    raw = {name: observe(Language(name), plan) for name in VARIANTS}
    measurements = {name: score(v, plan) for name, v in raw.items()}
    results = assess(plan, measurements)
    return {"suite_id": plan["suite_id"], "plan_sha256": sha(PLAN),
            "language_source_sha256": sha(HERE / "language.py"), "runner_source_sha256": sha(Path(__file__)),
            "reference_source_sha256": implementation_source_sha256(HERE.parents[1]),
            "evidence_role": "PUBLIC-DEVELOPMENT", "evidence_claim": "CVL-2-CANDIDATE-NOT-AWARDED",
            "certification_effect": "NONE", "scope": plan["population"]["scope"], "uncertainty": plan["uncertainty"],
            "thresholds": plan["thresholds"], "measurements": measurements, "interventions": results,
            "raw_observations": raw, "overall_pass": all(x["pass"] for x in results)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = run()
    args.output.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"{report['suite_id']}: {'PASS' if report['overall_pass'] else 'FAIL'}; {report['evidence_claim']}")
    return 1 if args.check and not report["overall_pass"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
