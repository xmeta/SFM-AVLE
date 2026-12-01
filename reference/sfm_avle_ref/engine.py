from __future__ import annotations

from .aggregation import clqi3, domain_score
from .scoring import (
    SCORER_CAPABILITIES, c1, c2, c3, c3_channel, c3_reuse, c4, c5, d1, e1, f1_structural,
    f2_roundtrip, f3_semantic, f4_implementation_agreement, h1, h2, h3, m1, p1,
    p1_cell, p1_empirical, p1_formal, p2, p3, score_ngr_cells, threshold_cost_score, v1, v2, v3,
    x1, x2, x3, x4,
)

DOMAIN_OF = {
    **{m: "formal_integrity" for m in ("F1", "F2", "F3", "F4")},
    **{m: "semantic_communication" for m in ("C1", "C2", "C3", "C4", "C5")},
    **{m: "verification" for m in ("V1", "V2", "V3")},
    **{m: "human_usability" for m in ("H1", "H2", "H3")},
    **{m: "speech_accessibility" for m in ("P1", "P2", "P3")},
    **{m: "modality_interoperability" for m in ("X1", "X2", "X3", "X4")},
    "M1": "machine_efficiency", "D1": "discourse_coherence", "E1": "equity",
}


def score_metric(metric: str, p: dict) -> tuple[float, dict]:
    if metric == "F1":
        q = f1_structural(p["unique_valid_rate"], p["invalid_rejection_rate"]); return q, {}
    if metric == "F2":
        q = f2_roundtrip(p["matches"], p["total"]); return q, {}
    if metric == "F3":
        q = f3_semantic(p["equivalent"], p["total"]); return q, {}
    if metric == "F4":
        q = f4_implementation_agreement(p["agreements"], p["total"]); return q, {}
    if metric == "C1":
        q = c1(p["channel_fidelities"]); return q, {}
    if metric == "C2":
        channels = {k: (v["expressibility"], v["recoverability"]) for k, v in p["channels"].items()}
        by_channel = {
            name: {
                "expressibility": obs["expressibility"],
                "open_world_recoverability": obs["recoverability"],
                "ngr_cells": score_ngr_cells(obs.get("ngr_cells", [])),
            }
            for name, obs in p["channels"].items()
        }
        return c2(channels), {"by_channel": by_channel}
    if metric == "C3":
        channels = {}
        detail = {}
        for name, val in p["channels"].items():
            one = threshold_cost_score(val["one_shot"]["costs"], val["one_shot"]["budgets"], val["one_shot"].get("gamma", 1.0))
            reuse_spec = val.get("reuse")
            reuse_detail = None
            if reuse_spec is None:
                reuse = None
            else:
                reuse_detail = c3_reuse(
                    reuse_spec["costs"], reuse_spec["budgets"],
                    reuse_spec.get("gamma", val["one_shot"].get("gamma", 1.0)),
                    reuse_spec.get("weights"),
                )
                reuse = float(reuse_detail["q"])
            channels[name] = (one, reuse)
            detail[name] = {
                "q_one": one, "q_reuse": reuse, "q": c3_channel(one, reuse),
                "reuse_cell_aggregation": None if reuse_detail is None else reuse_detail["aggregation"],
                "reuse_cell_weight_rule": None if reuse_detail is None else reuse_detail["weight_rule"],
                "reuse_cells": {} if reuse_detail is None else reuse_detail["cells"],
                "q_reuse_by_horizon": {} if reuse_detail is None else reuse_detail["q_by_horizon"],
            }
        return c3(channels), {"by_channel": detail}
    if metric == "C4":
        channels = {k: (v["clean"], v["perturbed"]) for k, v in p["channels"].items()}
        q = c4(channels); return q, {}
    if metric == "C5":
        channels = {k: (v["interactive_costs"], v["budgets"], v.get("gamma", 1.0)) for k, v in p["channels"].items()}
        q = c5(channels); return q, {}
    if metric == "V1":
        out = v1(p["categories"]); return float(out["q"]), out
    if metric == "V2":
        q = v2(p["false_accept_critical"], p["critical_total"]); return q, {"assurance_level": p.get("assurance_level")}
    if metric == "V3":
        data = {k: (v["false_activations"], v["total"]) for k, v in p["categories"].items()}
        out = v3(data); return float(out["q"]), out
    if metric == "H1":
        q = h1([(x["time"], x["score"]) for x in p["points"]], p.get("total_time")); return q, {}
    if metric == "H2":
        q = h2(p["times"], p["budgets"]); return q, {}
    if metric == "H3":
        out = h3(p["hit_rate"], p["false_alarm_rate"], p.get("correction_n")); return float(out["q"]), out
    if metric == "P1":
        formal = p1_formal(p["unique_segmentation_rate"], p["homophone_collision_probability"])
        ch = {}
        for name, cells in p["empirical_channels"].items():
            ch[name] = [p1_cell(c["boundary_tp"], c["boundary_fp"], c["boundary_fn"], c["lexical_recovery_accuracy"]) for c in cells]
        empirical = p1_empirical(ch)
        q = p1(formal, empirical); return q, {"q_formal": formal, "q_empirical": empirical}
    if metric == "P2":
        q = p2(p["group_scores"]); return q, {}
    if metric == "P3":
        q = p3(p["channels"]); return q, {}
    if metric == "X1":
        q = x1(p["neutral_structure_agreement"], p["semantic_correctness"]); return q, {}
    if metric == "X2":
        q = x2(p["text_roundtrip"], p["phonology_roundtrip"]); return q, {}
    if metric == "X3":
        cells = {k: (v["text_to_acoustic"], v["acoustic_to_text"]) for k, v in p["cells"].items()}
        q = x3(cells); return q, {}
    if metric == "X4":
        q = x4(p.get("cost"), p["budget"], p.get("gamma", 1.0)); return q, {"status": p.get("status", "SCORED")}
    if metric == "M1":
        q = m1(p["p95_time"], p["peak_memory"], p["time_budget"], p["memory_budget"]); return q, {}
    if metric == "D1":
        q = d1(p["fidelities"]); return q, {}
    if metric == "E1":
        out = e1(p["group_means"]); return float(out["q"]), out
    raise KeyError(f"unsupported metric: {metric}")


def score_evaluation(doc: dict) -> dict:
    profile = doc["profile"]
    observations = doc["observations"]
    required = profile["required_metrics"]
    metric_scores: dict[str, float] = {}
    metric_details: dict[str, dict] = {}
    for metric in required:
        if metric not in observations:
            raise ValueError(f"missing required observation: {metric}")
        payload = observations[metric]
        if payload.get("status") == "N/A":
            raise ValueError(f"required metric cannot be N/A: {metric}")
        q, detail = score_metric(metric, payload)
        metric_scores[metric] = q
        metric_details[metric] = detail

    grouped: dict[str, dict[str, float]] = {}
    for metric, q in metric_scores.items():
        grouped.setdefault(DOMAIN_OF[metric], {})[metric] = q
    domain_scores = {}
    for domain, scores in sorted(grouped.items()):
        configured = profile.get("metric_weights", {}).get(domain)
        domain_scores[domain] = domain_score(scores, configured)
    overall = clqi3(domain_scores, profile.get("domain_weights"))
    empirical = [m for m in required if "required" in SCORER_CAPABILITIES[m] or "empirical" in SCORER_CAPABILITIES[m]]
    return {
        "metric_scores": metric_scores,
        "metric_details": metric_details,
        "domains": domain_scores,
        "clqi3": overall,
        "manual_or_empirical_requirements": [{"metric": m, "note": SCORER_CAPABILITIES[m]} for m in empirical],
    }
