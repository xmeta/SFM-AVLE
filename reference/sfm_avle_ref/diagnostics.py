"""SFM-AVLE-COMPARE/1.0.0 draft diagnostics, not a certification engine."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
from pathlib import Path
from statistics import fmean

PROTOCOL = "SFM-AVLE-COMPARE/1.0.0"
IMPLEMENTATION = "0.1.0"


def _number(value, label, *, lo=None, hi=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label}: finite number required")
    if (lo is not None and value < lo) or (hi is not None and value > hi):
        raise ValueError(f"{label}: outside allowed range")
    return float(value)


def _identifier(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}: nonempty identifier required")
    return value


def _prob(value, label):
    value = _number(value, label)
    if not 0 < value < 1:
        raise ValueError(f"{label}: must be strictly between zero and one")
    return value


def _rows(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("nonempty rows required")
    ids = [_identifier(row["cluster_id"], "cluster_id") for row in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate cluster_id")
    return sorted(rows, key=lambda r: r["cluster_id"])


def _percentile(sorted_values, p):
    index = (len(sorted_values) - 1) * p
    low = math.floor(index)
    high = math.ceil(index)
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * (index - low)


def paired_comparison(rows, *, alpha=0.05, replicates=10000, seed=0):
    """Equal-cluster-weight paired difference, percentile bootstrap."""
    alpha = _prob(alpha, "alpha")
    if type(replicates) is not int or replicates < 1000:
        raise ValueError("replicates must be an integer >= 1000")
    if type(seed) is not int:
        raise ValueError("integer seed required")
    rows = _rows(rows)
    ds = [_number(r["a"], "a") - _number(r["b"], "b") for r in rows]
    if not all(math.isfinite(d) for d in ds):
        raise ValueError("nonfinite difference")
    n = len(ds)
    result = {"method": "paired-cluster-percentile-bootstrap",
              "estimand": "equal-cluster-weight mean(A-B)", "n_clusters": n,
              "alpha": alpha, "replicates": replicates, "seed": seed,
              "percentile": "linear-interpolation-(B-1)p",
              "scope": "pointwise; assumes iid clusters"}
    if n < 2:
        return {**result, "status": "NOT-ASSESSABLE", "reason": "fewer than two clusters",
                "difference": None, "interval": None, "direction": None}
    rng = random.Random(seed)
    draws = sorted(fmean(ds[rng.randrange(n)] for _ in range(n)) for _ in range(replicates))
    lo, hi = _percentile(draws, alpha / 2), _percentile(draws, 1 - alpha / 2)
    direction = "A-HIGHER" if lo > 0 else "B-HIGHER" if hi < 0 else "INCONCLUSIVE"
    return {**result, "status": "COMPUTED", "difference": fmean(ds),
            "interval": [lo, hi], "direction": direction}


def conservative_frontier(policies, *, thresholds, alpha=0.05, cost_unit):
    """Simultaneous Hoeffding lower bounds; no claim about cost uncertainty."""
    alpha = _prob(alpha, "alpha")
    _identifier(cost_unit, "cost_unit")
    if not isinstance(thresholds, list) or not thresholds:
        raise ValueError("nonempty thresholds required")
    taus = sorted(_number(t, "threshold", lo=0, hi=1) for t in thresholds)
    if taus[0] <= 0 or len(set(taus)) != len(taus):
        raise ValueError("thresholds must be distinct and > 0")
    if not isinstance(policies, list) or not policies:
        raise ValueError("nonempty policies required")
    ids = [_identifier(p["policy_id"], "policy_id") for p in policies]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate policy_id")
    k = len(policies)
    common = None
    out = []
    for p in sorted(policies, key=lambda p: p["policy_id"]):
        rows = _rows(p["rows"])
        cluster_ids = [r["cluster_id"] for r in rows]
        if common is None:
            common = cluster_ids
        elif cluster_ids != common:
            raise ValueError("all policies must contain identical cluster IDs")
        fs = [_number(r["fidelity"], "fidelity", lo=0, hi=1) for r in rows]
        costs = [_number(r["cost"], "cost", lo=0) for r in rows]
        n = len(rows)
        mean_f = fmean(fs)
        radius = math.sqrt((math.log(k) - math.log(alpha)) / (2 * n))
        out.append({"policy_id": p["policy_id"], "n_clusters": n,
                    "mean_fidelity": mean_f, "fidelity_lcb": max(0.0, mean_f - radius),
                    "mean_cost": fmean(costs)})
    frontier = []
    for tau in taus:
        eligible = [p for p in out if p["fidelity_lcb"] >= tau]
        best = min(eligible, key=lambda p: (p["mean_cost"], p["policy_id"])) if eligible else None
        frontier.append({"threshold": tau,
                         "status": "SUPPORTED" if best else "NO-SUPPORTED-POLICY",
                         "policy_id": best["policy_id"] if best else None,
                         "mean_cost": best["mean_cost"] if best else None})
    return {"status": "COMPUTED", "method": "one-sided-hoeffding-union-bound",
            "alpha": alpha, "candidate_count": k, "cost_unit": cost_unit,
            "estimand": "equal-cluster-weight fidelity and cost",
            "scope": "simultaneous fidelity only; fixed policies and iid holdout clusters",
            "policies": out, "frontier": frontier}


def evaluate(document, *, input_sha256):
    if document.get("protocol_id") != PROTOCOL:
        raise ValueError("unsupported protocol_id")
    kind = document["kind"]
    if kind not in ("paired", "frontier"):
        raise ValueError("unsupported diagnostic kind")
    meta = document["metadata"]
    for key in ("leu_ids", "benchmark_ids"):
        values = meta[key]
        if not isinstance(values, list) or not values:
            raise ValueError(f"{key}: nonempty list required")
        for value in values:
            _identifier(value, key)
    for key in ("profile_id", "calibration_id", "preregistration_id", "evaluation_date",
                "sampling_unit", "estimand_scope", "missing_data_rule"):
        _identifier(meta[key], key)
    digests = meta["base_report_sha256"]
    if not isinstance(digests, list) or not digests:
        raise ValueError("base_report_sha256: nonempty list required")
    for value in [*digests, input_sha256]:
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ValueError("lowercase SHA-256 required")
    if meta.get("iid_clusters_attested") is not True:
        result = {"status": "NOT-ASSESSABLE", "reason": "iid clusters not attested"}
    elif kind == "frontier" and meta.get("fixed_policies_independent_holdout_attested") is not True:
        result = {"status": "NOT-ASSESSABLE", "reason": "independent holdout not attested"}
    elif kind == "paired":
        result = paired_comparison(document["rows"], alpha=document["alpha"],
                                   replicates=document["replicates"], seed=document["seed"])
    else:
        result = conservative_frontier(document["policies"], thresholds=document["thresholds"],
                                       alpha=document["alpha"], cost_unit=document["cost_unit"])
    return {"protocol_id": PROTOCOL, "implementation_version": IMPLEMENTATION,
            "kind": kind, "input_sha256": input_sha256, "metadata": meta,
            "evidence_status": "ASSUMPTIONS-NOT-INDEPENDENTLY-VERIFIED",
            "certification_effect": "NONE", "result": result}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input")
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    raw = Path(args.input).read_bytes()
    try:
        result = evaluate(json.loads(raw), input_sha256=hashlib.sha256(raw).hexdigest())
        encoded = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        parser.error(str(exc))
    if args.output:
        Path(args.output).write_text(encoded, encoding="utf-8")
    else:
        print(encoded, end="")
    return 0 if result["result"]["status"] == "COMPUTED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
