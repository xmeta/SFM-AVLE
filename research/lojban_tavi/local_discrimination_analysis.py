"""Preregistered descriptive comparison of the two diagnostic batches.
No empirical generalization, independent samples or normative score.
"""
from .local_world_pilot import nondominated, require

CONTRACT = {
    "purpose": "PUBLIC-DEVELOPMENT-DISCRIMINATION",
    "target_use": "diagnostic of controlled text assertions in two disjoint two-person domains, single fixed local model; applied-use transport WITHHELD",
    "split": "8 structures already public in 0.1.3; changed world assignment; no independent holdout or training; instruction-only, no examples or fine tuning",
    "exclusions": ["single-item versus batch", "new primitives", "human learning", "speech", "interactive repair", "independent replication"],
    "planned": {"arms": 9, "batches_per_arm": 2, "decode_attributes": 32, "decode_structures": 8, "truth": 16, "flip_pairs": 4, "nonflip_pairs": 4},
    "scoring": "Exact A/B or T/F output, no trimming or repair; valid envelope with wrong format = observed failure (zero correct); missing envelope/transport = stop, not zero",
    "statistics": "Descriptive counts only, same public cells and one batch per arm/task; no iid CI, p-value, equivalence or causal claim",
    "diagnostics": "Count distinct valid response strings per task; fixed-letter baselines 16/32 and 8/16. For both-format-valid arms, cross-tab exact decoded structure vs both world judgments correct on the same item. Association, not causal identification.",
    "costs": "surface and rule UTF-8 bytes counted separately for each batch; actual full wire bytes; server reported total tokens (not billing or uncached compute)",
    "fidelity_constraint": "both batches observed, exact format, all 32 attributes and all 16 truth judgments correct",
    "front": "Only on complete census with valid usage for all arms; minimize sum of surface bytes, full wire bytes, and server total tokens. Also report descriptive non-dominance maximizing decode correct and truth correct separately, minimizing the same 3 costs, for valid-format arms.",
    "definition_reuse": "Hypothetical byte-only single rule transmission for identical N repetitions of each batch: cost(N)=rule_bytes+N*(wire_bytes-rule_bytes) per task; compare with N*wire_bytes. Assumes identical UTF-8 rule bytes in wire and a free known reference, excludes cache/lookup/protocol overhead. If rule is escaped in JSON this is a conservative accounting scenario, not exact transmission saving. N=1,10,100; not measured tokens or learning.",
    "stopping": "one run, maximum 18 POST, stop on first missing transport/envelope or budget, no retries; format failures remain observed and do not stop",
    "claim": "No certification effect, no CVL increase, target population/coverage/transport not assessed; no language-wide ranking."
}


def summarize(rows, plan=None):
    grouped = {}
    for row in rows:
        require(row["task"] in ("decode","world"), "task")
        tasks = grouped.setdefault(row["arm"], {})
        require(row["task"] not in tasks, "duplicate arm/task")
        tasks[row["task"]] = row
    require(len(grouped) == 9 and all(set(t) == {"decode","world"} for t in grouped.values()), "comparison census")
    results = []
    for arm, pair in grouped.items():
        d, w = pair["decode"], pair["world"]
        both = (d,w)
        complete = all(r["status"] == "OBSERVED" for r in both)
        usage = complete and all(r["server_reported_usage"] is not None for r in both)
        valid = complete and all(r["format_valid"] for r in both)
        surface = sum(r["surface_utf8_bytes"] for r in both)
        rules = sum(r["rule_utf8_bytes"] for r in both)
        wire = sum(r["wire_utf8_bytes"] for r in both)
        require(0 <= rules <= wire and 0 <= surface <= wire, "costs")
        cross = None
        if valid and plan is not None:
            decoded = {c["item_index"]: m == c["meaning"]
                       for c,m in zip(plan["decode_cells"], d["decoded_meanings"], strict=True)}
            cross = {"both":0, "decode_only":0, "world_only":0, "neither":0}
            for p in w["pair_results"]:
                dc, wc = decoded[p["item_index"]], p["both_correct"]
                cross["both" if dc and wc else "decode_only" if dc else "world_only" if wc else "neither"] += 1
            require(sum(cross.values()) == 8, "cross census")
        results.append({
            "arm": arm, "decode_correct": d["correct"], "truth_correct": w["correct"],
            "decode_structure_correct": d["structure_correct"],
            "structure_world_cross": cross,
            "observed_both": complete, "format_valid_both": valid if complete else None,
            "surface_utf8_bytes": surface, "rule_utf8_bytes": rules, "wire_utf8_bytes": wire,
            "total_tokens": sum(r["server_reported_usage"]["total_tokens"] for r in both) if usage else None,
            "planned_rule_reuse_byte_scenario": [{"repetitions":n, "repeat_full":n*wire,
                "rule_once":rules+n*(wire-rules)} for n in (1,10,100)],
            "fidelity_qualified": valid and d["correct"]==32 and w["correct"]==16 if complete else None,
        })
    complete = all(r["observed_both"] and r["total_tokens"] is not None for r in results)
    feasible = [r for r in results if r["fidelity_qualified"]]
    eligible = [r for r in results if r["format_valid_both"]]
    cost = (("surface_utf8_bytes",1),("wire_utf8_bytes",1),("total_tokens",1))
    diagnostics = {}
    for task, baseline in (("decode",16),("world",8)):
        valid_rows = [r for r in rows if r["task"]==task and r["status"]=="OBSERVED" and r["format_valid"]]
        # Some synthetic unit tests supply counts but no raw decision vector.
        distinct = len({tuple(r["decisions"]) for r in valid_rows}) if all("decisions" in r for r in valid_rows) else None
        diagnostics[task] = {"valid_batches":len(valid_rows), "distinct_valid_response_strings":distinct,
                             "constant_letter_correct":baseline}
    return {"contract": CONTRACT, "rows": results, "diagnostics":diagnostics,
            "frontier_status": "INCOMPLETE" if not complete else "COMPUTED" if feasible else "NO-FEASIBLE-ARM",
            "fidelity_constrained_front": nondominated(feasible, cost) if complete else None,
            "descriptive_front": nondominated(eligible, (("decode_correct",-1),("truth_correct",-1))+cost) if complete else None}
