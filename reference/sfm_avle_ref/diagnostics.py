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
IMPLEMENTATION = "0.2.0"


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


def _object(value, label):
    if not isinstance(value, dict):
        raise ValueError(f"{label}: object required")
    return value


def _digest(value, label):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError(f"{label}: lowercase SHA-256 required")
    return value


def _unique_ids(values, label):
    if not isinstance(values, list) or not values:
        raise ValueError(f"{label}: nonempty array required")
    ids = [_identifier(v, label) for v in values]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{label}: duplicate identifier")
    return ids


def _rows(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("nonempty rows required")
    ids = [_identifier(_object(row, "row")["cluster_id"], "cluster_id") for row in rows]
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
              "scope": "exploratory pointwise; assumes iid clusters",
              "inference_status": "EXPLORATORY-NO-COVERAGE-GUARANTEE",
              "direction_claim": "NOT-ASSESSABLE"}
    if n < 2:
        return {**result, "status": "NOT-ASSESSABLE", "reason": "fewer than two clusters",
                "difference": None, "interval": None, "descriptive_direction": None,
                "warnings": ["INSUFFICIENT-CLUSTERS"]}
    rng = random.Random(seed)
    draws = sorted(fmean(ds[rng.randrange(n)] for _ in range(n)) for _ in range(replicates))
    lo, hi = _percentile(draws, alpha / 2), _percentile(draws, 1 - alpha / 2)
    direction = "INTERVAL-ABOVE-ZERO" if lo > 0 else "INTERVAL-BELOW-ZERO" if hi < 0 else "INTERVAL-INCLUDES-ZERO"
    warnings = ["PERCENTILE-BOOTSTRAP-NO-FINITE-SAMPLE-COVERAGE-GUARANTEE"]
    if lo == hi:
        warnings.append("DEGENERATE-INTERVAL")
    return {**result, "status": "COMPUTED", "difference": fmean(ds),
            "interval": [lo, hi], "descriptive_direction": direction, "warnings": warnings}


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
    ids = [_identifier(_object(p, "policy")["policy_id"], "policy_id") for p in policies]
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
                         "mean_cost": best["mean_cost"] if best else None,
                         "minimum_clusters_if_perfect": (math.ceil((math.log(k) - math.log(alpha)) / (2 * (1 - tau)**2)) if tau < 1 else None)})
    return {"status": "COMPUTED", "method": "one-sided-hoeffding-union-bound",
            "alpha": alpha, "candidate_count": k, "cost_unit": cost_unit,
            "estimand": "equal-cluster-weight fidelity and cost",
            "scope": "simultaneous fidelity only; fixed policies and iid holdout clusters",
            "policies": out, "frontier": frontier}


def _measurement(value, label):
    obj = _object(value, label)
    for key in ("metric_id", "scale", "unit", "channel_id", "population_id",
                "cluster_summary_rule"):
        _identifier(obj[key], f"{label}.{key}")
    if obj["orientation"] not in ("HIGHER-BETTER", "LOWER-BETTER", "NEITHER"):
        raise ValueError(f"{label}: invalid orientation")
    if obj["cluster_weight_rule"] != "EQUAL":
        raise ValueError(f"{label}: only EQUAL cluster weights supported")
    return obj


def _target(value, label, meta):
    obj = _object(value, label)
    for key in ("target_id", "leu_id", "condition_id"):
        _identifier(obj[key], f"{label}.{key}")
    if obj["leu_id"] not in meta["leu_ids"]:
        raise ValueError(f"{label}: LEU not declared")
    if _digest(obj["report_sha256"], f"{label}.report_sha256") not in meta["base_report_sha256"]:
        raise ValueError(f"{label}: report digest not declared")
    if obj["benchmark_ids"] != meta["benchmark_ids"]:
        raise ValueError(f"{label}: benchmark context mismatch")
    for key in ("profile_id", "calibration_id"):
        if obj[key] != meta[key]:
            raise ValueError(f"{label}: {key} mismatch")
    _measurement(obj["measurement"], label + ".measurement")
    return obj


def _attestation(meta, key):
    value = meta.get(key)
    if value is not None and type(value) is not bool:
        raise ValueError(f"{key}: boolean or absent required")
    return value is True


def evaluate(document, *, input_sha256):
    document = _object(document, "document")
    if document.get("protocol_id") != PROTOCOL:
        raise ValueError("unsupported protocol_id")
    kind = document["kind"]
    if kind not in ("paired", "frontier"):
        raise ValueError("unsupported diagnostic kind")
    meta = _object(document["metadata"], "metadata")
    for key in ("leu_ids", "benchmark_ids"):
        _unique_ids(meta[key], key)
    for key in ("profile_id", "calibration_id", "preregistration_id", "evaluation_date",
                "sampling_unit", "estimand_scope", "missing_data_rule", "comparison_context_id"):
        _identifier(meta[key], key)
    for key in ("dependence_manifest_sha256", "preregistration_sha256"):
        _digest(meta[key], key)
    digests = _unique_ids(meta["base_report_sha256"], "base_report_sha256")
    for value in [*digests, input_sha256]:
        _digest(value, "report/input digest")
    iid = _attestation(meta, "iid_clusters_attested")
    if kind == "paired":
        targets = _object(meta["targets"], "targets")
        if set(targets) != {"A", "B"}:
            raise ValueError("targets must contain exactly A and B")
        a, b = (_target(targets[k], k, meta) for k in ("A", "B"))
        if a["target_id"] == b["target_id"] or (a["leu_id"], a["condition_id"]) == (b["leu_id"], b["condition_id"]):
            raise ValueError("A and B must identify distinct targets or conditions")
        if a["measurement"] != b["measurement"]:
            raise ValueError("A/B measurement mismatch")
        if {a["leu_id"], b["leu_id"]} != set(meta["leu_ids"]) or {a["report_sha256"], b["report_sha256"]} != set(digests):
            raise ValueError("A/B bindings must cover exactly the declared LEUs and reports")
        if meta["interval_method"] != "PAIRED-CLUSTER-PERCENTILE-BOOTSTRAP" or meta["contrast"] != "A-B":
            raise ValueError("unsupported interval method or contrast")
        if a["measurement"]["scale"] == "BOUNDED-0-1":
            for row in _rows(document["rows"]):
                for key in ("a", "b"):
                    _number(row[key], key, lo=0, hi=1)
        result = paired_comparison(document["rows"], alpha=document["alpha"],
                                   replicates=document["replicates"], seed=document["seed"])
        holdout = True
    else:
        target = _target(meta["target"], "target", meta)
        if set(meta["leu_ids"]) != {target["leu_id"]} or set(digests) != {target["report_sha256"]}:
            raise ValueError("frontier target must cover the declared LEU and report")
        metric = target["measurement"]
        if metric["metric_id"] not in ("C3", "C5") or metric["unit"] != "dimensionless" or metric["orientation"] != "HIGHER-BETTER" or metric["scale"] != "BOUNDED-0-1":
            raise ValueError("frontier requires C3/C5 fidelity on [0,1]")
        for key in ("fidelity_definition_id", "target_distribution_id", "cost_aggregation_rule", "failure_accounting_rule"):
            _identifier(meta[key], key)
        if meta["cost_aggregation_rule"] != "EQUAL-CLUSTER-MEAN-TOTAL-COST":
            raise ValueError("unsupported cost aggregation rule")
        if meta["cost_unit"] != document["cost_unit"]:
            raise ValueError("cost unit mismatch")
        _digest(meta["candidate_manifest_sha256"], "candidate_manifest_sha256")
        registered = _unique_ids(meta["registered_policy_ids"], "registered_policy_ids")
        result = conservative_frontier(document["policies"], thresholds=document["thresholds"],
                                       alpha=document["alpha"], cost_unit=document["cost_unit"])
        if set(registered) != {p["policy_id"] for p in result["policies"]}:
            raise ValueError("observed candidates do not match registered policy IDs")
        holdout = _attestation(meta, "fixed_policies_independent_holdout_attested")
    # Validate structure even when attestations are absent; malformed input is not missing evidence.
    if not iid:
        result = {"status": "NOT-ASSESSABLE", "reason": "iid clusters not attested"}
    elif not holdout:
        result = {"status": "NOT-ASSESSABLE", "reason": "independent holdout not attested"}
    return {"protocol_id": PROTOCOL, "implementation_version": IMPLEMENTATION,
            "kind": kind, "input_sha256": input_sha256, "metadata": meta,
            "evidence_status": "ASSUMPTIONS-NOT-INDEPENDENTLY-VERIFIED",
            "certification_effect": "NONE", "result": result}


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _finite_json_float(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("JSON number exceeds finite float range")
    return result


def _reject_constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input")
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    try:
        raw = Path(args.input).read_bytes()
        result = evaluate(json.loads(raw, object_pairs_hook=_unique_object, parse_constant=_reject_constant,
                                     parse_float=_finite_json_float),
                          input_sha256=hashlib.sha256(raw).hexdigest())
        encoded = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output:
            Path(args.output).write_text(encoded, encoding="utf-8")
        else:
            print(encoded, end="")
    except (KeyError, TypeError, ValueError, OverflowError, OSError, RecursionError) as exc:
        parser.error(str(exc))
    return 0 if result["result"]["status"] == "COMPUTED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
