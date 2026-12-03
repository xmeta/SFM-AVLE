"""Supplemental accounting from a verified v050 replay, not a new score.

Planned bytes, attempted wire, captured response bytes, elapsed request
wall time, and server-reported usage are distinct. Missing is not zero.
"""
import argparse
from pathlib import Path

from . import local_information_pilot as pilot


def draft_lock(plan, manifest):
    """Compact, reproducible draft pin and planned comparison; no run implied."""
    require = pilot.require
    require(not pilot.EXECUTION_READY and manifest["execution_status"] == "DRAFT-NOT-AUTHORIZED"
            and manifest["ready_seconds"] is None, "draft only")
    raw, runtime = pilot.old.encoded(plan), pilot.old.encoded(manifest)
    require(manifest["plan_sha256"] == pilot.old.digest(raw), "draft pin")
    requests = plan["requests"]
    require(len(requests) == 180, "draft census")
    primary = []
    for arm in sorted({r["arm"] for r in requests}):
        rr = [r for r in requests[:144] if r["arm"] == arm and r["mode"] == "batch" and r["constraint"] == "free"]
        require(len(rr) == 2 and {r["task"] for r in rr} == {"decode", "world"}, "primary census")
        sums = {k: sum(r[k] for r in rr) for k in ("surface_utf8_bytes", "rule_utf8_bytes", "wire_utf8_bytes")}
        primary.append({"arm": arm, **sums, "planned_completion_token_cap": sum(r["wire"]["max_tokens"] for r in rr),
                        "planned_reuse": [{"episodes": n, "repeat_wire": n*sums["wire_utf8_bytes"],
                                           "rule_once_per_task": n*(sums["wire_utf8_bytes"]-sums["rule_utf8_bytes"])+sums["rule_utf8_bytes"]}
                                          for n in (1, 10, 100)],
                        "observed_semantic_correct": None, "observed_usage": None, "observed_elapsed_ns": None})
    require(len(primary) == 9, "arm census")
    return {"protocol": pilot.PROTOCOL, "status": "DRAFT-NOT-AUTHORIZED", "run_status": "NOT-RUN",
            "formal_preregistration": False, "evaluation_posts_authorized": False,
            "plan": {"sha256": pilot.old.digest(raw), "bytes": len(raw)},
            "manifest": {"sha256": pilot.old.digest(runtime), "bytes": len(runtime)},
            "source_pins": {k: v for k, v in plan.items() if k.endswith("_sha256")},
            "cost_accounting_sha256": pilot.old.file_digest(Path(__file__)),
            "planned_requests": len(requests), "planned_wire_utf8_bytes": sum(r["wire_utf8_bytes"] for r in requests),
            "completion_token_ceiling": sum(r["wire"]["max_tokens"] for r in requests),
            "ready_seconds": None, "planned_primary": primary,
            "frontier_status": "INCOMPLETE", "fidelity_constrained_front": None, "descriptive_front": None,
            "limits": "Planned comparison only, not model observations, preregistration or a language selection."}


def summarize(plan, replay):
    """Call with the output of pilot.replay; does not authenticate the runtime."""
    require = pilot.require
    reqs = plan["requests"]
    rows = replay["rows"]
    attempts = replay["attempts"]
    require(len(reqs) == len(rows) == 180, "v050 census")
    require([r["sequence"] for r in reqs] == [r["sequence"] for r in rows] == list(range(180)), "sequence census")
    require([a["sequence"] for a in attempts] == list(range(len(attempts))), "attempt prefix")
    require(sum(r["status"] == "OBSERVED" for r in rows) == replay["observed_batches"], "observation census")
    by_sequence = {a["sequence"]: a for a in attempts}
    for q, r in zip(reqs, rows, strict=True):
        a = by_sequence.get(q["sequence"])
        require(r["wire_sha256"] == q["wire_sha256"] and all(r[k] == q[k] for k in ("arm", "task", "mode", "constraint")), "row identity")
        require((r["status"] == "OBSERVED") == (a is not None and a["state"] == "OBSERVED"), "observation identity")
        if a is not None:
            require(a["wire_sha256"] == q["wire_sha256"], "attempt wire identity")
            require(type(a["elapsed_ns"]) is int and a["elapsed_ns"] >= 0, "attempt elapsed")
            captured = a["response"]
            require(captured is None or (type(captured["bytes"]) is int and captured["bytes"] >= 0), "response bytes")

    def account(indices):
        qs = [reqs[i] for i in indices]
        rr = [rows[i] for i in indices]
        aa = [by_sequence[i] for i in indices if i in by_sequence]
        obs = [r for r in rr if r["status"] == "OBSERVED"]
        valid = [r for r in obs if r["format_valid"] is True]
        usage_keys = ("prompt_tokens", "completion_tokens", "total_tokens")
        usage = []
        for r in obs:
            u = r["server_reported_usage"]
            # Never publish individually plausible counts from an inconsistent
            # usage tuple. This is independent of strict semantic scoring.
            if (isinstance(u, dict) and all(type(u.get(k)) is int and u[k] >= 0 for k in usage_keys)
                    and u["prompt_tokens"] + u["completion_tokens"] == u["total_tokens"]):
                usage.append(u)
            else:
                usage.append(None)
        def complete_sum(values):
            return sum(values) if values and all(type(v) is int and v >= 0 for v in values) else None
        totals = {k: complete_sum([u.get(k) if isinstance(u, dict) else None for u in usage]) for k in usage_keys}
        complete = len(obs) == len(rr)
        captured = [a["response"]["bytes"] if a["response"] is not None else None for a in aa]
        observed_aa = [a for a in aa if a["state"] == "OBSERVED"]
        observed_capture = [a["response"]["bytes"] if a["response"] is not None else None for a in observed_aa]
        withheld = all(i >= 144 for i in indices)
        require(withheld or all(i < 144 for i in indices), "mixed semantic and latent denominators")
        score_key = "latent_label_matches" if withheld else "correct"
        observed_score = complete_sum([r[score_key] for r in obs])
        valid_score = complete_sum([r[score_key] for r in valid])
        patterns = ["".join(r["decisions"]) for r in valid if len(r["decisions"]) > 1]
        return {
            "scoring_role": "latent-label-agreement" if withheld else "semantic-strict",
            "planned_requests": len(qs), "attempted_requests": len(aa),
            "observed_requests": len(obs), "missing_requests": len(rr)-len(obs),
            "format_valid_requests": len(valid), "format_invalid_observed_requests": len(obs)-len(valid),
            "planned_decisions": sum(len(q["gold"]) for q in qs),
            "observed_decisions": sum(r["decision_denominator"] for r in obs),
            "valid_decisions": sum(r["decision_denominator"] for r in valid),
            "observed_semantic_correct": observed_score if not withheld else None,
            "complete_semantic_correct": observed_score if complete and not withheld else None,
            "valid_subset_semantic_correct": valid_score if not withheld else None,
            "observed_latent_label_matches": observed_score if withheld else None,
            "complete_latent_label_matches": observed_score if complete and withheld else None,
            "valid_subset_latent_label_matches": valid_score if withheld else None,
            "format_valid_multi_decision_patterns": len(patterns),
            "constant_patterns": sum(len(set(s)) == 1 for s in patterns) if patterns else None,
            "alternating_patterns": sum(all(a != b for a, b in zip(s, s[1:])) for s in patterns) if patterns else None,
            "planned_wire_utf8_bytes": sum(q["wire_utf8_bytes"] for q in qs),
            "attempted_planned_wire_utf8_bytes": sum(reqs[a["sequence"]]["wire_utf8_bytes"] for a in aa) if aa else None,
            "actual_transmitted_wire_bytes": None,
            "planned_completion_token_cap": sum(q["wire"]["max_tokens"] for q in qs),
            "captured_response_bytes_for_attempts": complete_sum(captured),
            "captured_response_bytes_observed": complete_sum(observed_capture),
            "attempt_elapsed_ns": complete_sum([a["elapsed_ns"] for a in aa]),
            "observed_elapsed_ns": complete_sum([a["elapsed_ns"] for a in observed_aa]),
            "server_reported_usage_observed": totals,
            "observed_valid_usage_requests": sum(u is not None for u in usage),
            "server_reported_usage_complete": totals if complete else dict.fromkeys(usage_keys),
        }

    comparisons = replay["comparison"]
    arms = []
    for primary in comparisons["primary"]:
        arm = primary["arm"]
        indices = [i for i, q in enumerate(reqs[:144]) if q["arm"] == arm]
        main = [i for i in indices if reqs[i]["mode"] == "batch" and reqs[i]["constraint"] == "free"]
        masked = [i for i, q in enumerate(reqs[144:], 144) if q["arm"] == arm]
        require(len(indices) == 16 and len(main) == 2 and len(masked) == 4, "arm census")
        arms.append({"arm": arm, "primary": account(main), "informative": account(indices),
                     "withheld": account(masked),
                     "planned_primary_surface_utf8_bytes": primary["surface_utf8_bytes"],
                     "planned_primary_rule_utf8_bytes": primary["rule_utf8_bytes"],
                     "planned_reuse": primary["planned_reuse"]})
    require(len(arms) == 9 and len({a["arm"] for a in arms}) == 9, "arm census")
    return {"protocol": pilot.PROTOCOL, "plan_sha256": replay["plan_sha256"],
            "manifest_sha256": replay["manifest_sha256"],
            "cost_accounting_sha256": pilot.old.file_digest(Path(__file__)),
            "run_status": replay["run_status"], "artifact_verification": replay["artifact_verification"],
            "evidence_limit": "Replay accounting only; synthetic or runtime identity is not independently established by this function.",
            "informative": account(range(144)), "withheld": account(range(144, 180)),
            "arms": arms, "frontier_status": comparisons["frontier_status"],
            "fidelity_constrained_front": comparisons["fidelity_constrained_front"],
            "descriptive_front": comparisons["descriptive_front"],
            "limits": ["Attempted planned wire is not measured network transmission.",
                       "Elapsed request wall time includes transport and scoring, not isolated inference time.",
                       "Missing usage/response bytes are null; partial observed costs are not full-run costs.",
                       "Reuse is a planned byte-count hypothesis only, not measured learning, caching or reuse.",
                       "No withheld score enters semantic comparison or front.",
                       "Human learning, speech, new primitives, error tolerance and applied co-reasoning remain unmeasured."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--plan-pin", required=True)
    parser.add_argument("--manifest-pin", required=True)
    parser.add_argument("--omit", action="append", default=[])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = pilot.replay(args.evidence, args.plan_pin, args.manifest_pin, args.omit)
    plan = pilot.load_plan((args.evidence / "plan.json").read_bytes(), args.plan_pin)
    manifest = pilot.load_manifest((args.evidence / "runtime-manifest.json").read_bytes(), args.manifest_pin, args.plan_pin)
    result = summarize(plan, report)
    result["contract_execution_status"] = manifest.get("execution_status")
    result["empirical_claim"] = "WITHHELD; operator and independent evidence required"
    with args.output.open("xb") as out:
        out.write(pilot.old.encoded(result))


if __name__ == "__main__":
    main()
