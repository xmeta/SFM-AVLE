#!/usr/bin/env python3
"""Deterministic synthetic construct-ablation runner for SFM-AVLE.

Passing supports CVL-1 evidence only; it does not establish empirical
human/AI/speech construct validity.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def score_fixture(f):
    return {
        "F1": math.sqrt(f["formal_unique_valid_rate"] * f["formal_invalid_rejection_rate"]),
        "F3": f["semantic_exact_fidelity"],
        "C1": f["known_world_fidelity"],
        "C2": math.sqrt(f["open_expressibility"] * f["open_recoverability"]),
        "C3": 2.0 ** (-f["transmission_cost_ratio"]),
        "C5": 2.0 ** (-f["interactive_cost_ratio"]),
        "V3": 1.0 - f["boundary_false_activation"],
        "H1": f["acquisition_auc"],
        "P1": math.sqrt(f["phonological_usr"] * (1.0 - f["homophone_collision_probability"])),
        "X1": math.sqrt(f["crossmodal_neutral_agreement"] * f["crossmodal_semantic_correctness"]),
        "X2": math.sqrt(f["crossmodal_rt_tpt"] * f["crossmodal_rt_ptp"]),
        "M1": math.sqrt((2.0 ** (-f["machine_time_ratio"])) * (2.0 ** (-f["machine_memory_ratio"]))),
        "D1": f["discourse_recovery"],
        "E1": f["equity_ratio"],
    }


def seed_int(seed, *parts):
    raw = ":".join([str(seed), *parts]).encode("utf-8")
    return int.from_bytes(hashlib.sha256(raw).digest()[:8], "big")


def paired_differences(p0, p1, n, seed, key):
    rng = random.Random(seed_int(seed, key, "observations"))
    out = []
    for _ in range(n):
        u = rng.random()
        out.append((1 if u < p1 else 0) - (1 if u < p0 else 0))
    return out


def percentile(values, q):
    xs = sorted(values)
    pos = (len(xs) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    if lo == hi:
        return xs[lo]
    frac = pos - lo
    return xs[lo] * (1.0 - frac) + xs[hi] * frac


def bootstrap_ci(diffs, reps, seed, key, alpha):
    rng = random.Random(seed_int(seed, key, "bootstrap"))
    n = len(diffs)
    means = [sum(diffs[rng.randrange(n)] for _ in range(n)) / n for _ in range(reps)]
    return percentile(means, alpha / 2.0), percentile(means, 1.0 - alpha / 2.0)


def analyze(p0, p1, n, reps, seed, key, alpha):
    diffs = paired_differences(p0, p1, n, seed, key)
    delta = sum(diffs) / len(diffs)
    lo, hi = bootstrap_ci(diffs, reps, seed, key, alpha)
    return {
        "control_score": round(p0, 6),
        "variant_score": round(p1, 6),
        "delta_q": round(delta, 6),
        "ci95": [round(lo, 6), round(hi, 6)],
    }


def run(prereg_path):
    prereg = load_json(prereg_path)
    base_doc = load_json(ROOT / prereg["baseline_fixture"])
    base_features = base_doc["features"]
    base_scores = score_fixture(base_features)
    n = prereg["trials_per_metric"]
    reps = prereg["bootstrap_replicates"]
    seed = prereg["seed"]
    alpha = 1.0 - prereg["confidence_level"]
    min_target = prereg["thresholds"]["target_min_abs_delta"]
    eq_margin = prereg["thresholds"]["stable_equivalence_margin"]
    max_leakage = prereg["thresholds"]["max_leakage_ratio"]
    rows = []
    overall = True

    for iv in prereg["interventions"]:
        doc = load_json(ROOT / iv["fixture"])
        f = dict(base_features)
        f.update(doc["overrides"])
        variant_scores = score_fixture(f)
        target_results = {}
        stable_results = {}

        for metric, direction in iv["targets"].items():
            r = analyze(base_scores[metric], variant_scores[metric], n, reps, seed, f"{iv['id']}:{metric}", alpha)
            d, (lo, hi) = r["delta_q"], r["ci95"]
            passed = (d <= -min_target and hi < 0.0) if direction == "down" else (d >= min_target and lo > 0.0)
            r["expected_direction"] = direction
            r["pass"] = passed
            target_results[metric] = r

        for metric in iv["stable"]:
            r = analyze(base_scores[metric], variant_scores[metric], n, reps, seed, f"{iv['id']}:{metric}", alpha)
            lo, hi = r["ci95"]
            r["pass"] = lo >= -eq_margin and hi <= eq_margin
            stable_results[metric] = r

        max_target = max(abs(x["delta_q"]) for x in target_results.values())
        max_stable = max([abs(x["delta_q"]) for x in stable_results.values()] or [0.0])
        leakage = None if max_target == 0.0 else max_stable / max_target
        leakage_pass = leakage is not None and leakage <= max_leakage
        stable_pass = all(x["pass"] for x in stable_results.values())
        row_pass = all(x["pass"] for x in target_results.values()) and stable_pass and leakage_pass
        overall = overall and row_pass
        rows.append({
            "id": iv["id"],
            "domain": iv["domain"],
            "targets": target_results,
            "stable_controls": {
                "metrics": iv["stable"],
                "all_equivalent": stable_pass,
                "max_abs_delta_q": round(max_stable, 6),
                "equivalence_margin": eq_margin,
            },
            "cross_metric_leakage_ratio": None if leakage is None else round(leakage, 6),
            "leakage_threshold": max_leakage,
            "pass": row_pass,
        })

    return {
        "suite_id": prereg["suite_id"],
        "standard_target": prereg["standard_target"],
        "evidence_claim": prereg["evidence_claim"],
        "thresholds": prereg["thresholds"],
        "baseline_scores": {k: round(v, 6) for k, v in base_scores.items()},
        "interventions": rows,
        "overall_pass": overall,
        "interpretation": "Passing supports CVL-1 synthetic evidence only; not empirical or independent validation.",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preregistration", default="validation/preregistration.json")
    ap.add_argument("--output", default="validation/results/reference-report.json")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    report = run(ROOT / args.preregistration)
    out = Path(args.output)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{report['suite_id']}: {'PASS' if report['overall_pass'] else 'FAIL'} ({len(report['interventions'])} interventions)")
    return 1 if args.check and not report["overall_pass"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
