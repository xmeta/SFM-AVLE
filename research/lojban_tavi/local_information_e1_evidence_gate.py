"""Offline public-development admission boundary; never authorizes execution.

The fixed replay authenticates internal artifact consistency, not provenance.
Even a perfect public-panel result cannot establish independent generalization.
This module deliberately has no route that grants scientific credit.
"""
from pathlib import Path
import sys
import tempfile

from . import local_information_pilot as runner
from . import local_information_publication as pub
from . import local_information_e1_identifiability as design

TARGET = "\n\nAnswer only these targets, in this order: "
NOW = "2026-01-01T00:00:00+00:00"
BLOCKERS = (
    "flat-independent-placement", "independent-model", "full-static-closure",
    "initial-resources", "actual-flat-provider-identity",
    "explicit-provider-versioned-symbol-completeness",
)
PRIOR_PINS = {
    "local_information_gpu_e1_progress_v10.json":
        "22f8a28f8ddc5d0664791f95ce75849745c296576019afc1574ba756f55aa496",
    "local_information_gpu_e1_allocation_observation_v14.json":
        "b48bda2f05b48b430699c214adad6f2aeac28e552ad30632ef9f923ba145abe7",
    "local_information_e1_conditional_optimum_inventory_v15.json":
        "31b76bee91a6fde235c0f4f263ecc8928d79e8b1f1b5df7fadd2788a5b2808d6",
}


def require(ok):
    if not ok:
        raise ValueError("public development evidence contract mismatch")


def fixed():
    plan = runner.build()
    raw = runner.old.encoded(plan)
    require(runner.old.digest(raw) == design.PLAN_PIN)
    manifest = runner.build_manifest(design.PLAN_PIN)
    mraw = runner.old.encoded(manifest)
    require(runner.old.digest(mraw) == design.MANIFEST_PIN)
    require(len(plan["requests"]) == 180 and runner.EXECUTION_READY is False)
    require(sum(len(runner.old.encoded(q["wire"])) for q in plan["requests"]) == 442066)
    require(sum(q["wire"]["max_tokens"] for q in plan["requests"]) == 5760)
    return plan, raw, manifest, mraw


def target(prompt):
    require(type(prompt) is str and prompt.count(TARGET) == 1)
    return prompt.split(TARGET)[1], "[WITHHELD]" in prompt


def public_lookup(plan):
    lookup = {}
    for q in plan["requests"][:144]:
        key, masked = target(q["wire"]["messages"][0]["content"])
        require(not masked and (key not in lookup or lookup[key] == q["gold"]))
        lookup[key] = q["gold"]
    require(len(lookup) == 8)
    return lookup


def answer(prompt, lookup, flip):
    key, masked = target(prompt)
    gold = lookup[key]
    if masked and flip:
        alpha = "AB" if set(gold) <= set("AB") else "TF"
        return alpha[1-alpha.index(gold[0])] + gold[1:]
    return gold


def envelope(q, content):
    return pub.encoded({"model": q["wire"]["model"], "choices": [
        {"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 8, "total_tokens": 18}})


def fixture(root, *, flip=True, failure=None):
    """Only write a freshly created, empty, owned synthetic directory.

    No real requests, timestamps, model execution or runtime provenance.
    """
    require(failure in (None, "TRANSPORT", "HTTP_STATUS", "ENVELOPE"))
    require(root.is_dir() and not root.is_symlink() and not any(root.iterdir()))
    plan, raw, manifest, mraw = fixed()
    lookup = public_lookup(plan)
    start = {"protocol": runner.PROTOCOL, "plan_sha256": design.PLAN_PIN,
             "manifest_sha256": design.MANIFEST_PIN,
             "wrapper_sha256": runner.old.file_digest(Path(runner.__file__)),
             "started_utc": NOW,
             **{k: manifest[k] for k in ("model_sha256", "server_sha256", "runtime_dependencies")}}
    blobs = {"plan.json": raw, "runtime-manifest.json": mraw,
             "start.json": pub.encoded(start), "server-local.log": b"synthetic only",
             "models.json": b"{}", "health-00000.json": b"{}"}
    attempts = []
    for i, q in enumerate(plan["requests"]):
        blobs[f"{i:03d}-wire.json"] = pub.encoded(q["wire"])
        if failure and i > 19:
            continue
        failed = failure is not None and i == 19
        status = 200
        response = envelope(q, answer(q["wire"]["messages"][0]["content"], lookup, flip))
        if failure and i == 18:
            response = envelope(q, " " + q["gold"])
        if failed:
            if failure == "TRANSPORT":
                status, response = None, None
            elif failure == "HTTP_STATUS":
                status, response = 503, b"synthetic unavailable"
            else:
                response = b"{}"
        a = {"sequence": i, "arm": q["arm"], "task": q["task"],
             "wire_sha256": q["wire_sha256"], "state": "FAILED" if failed else "OBSERVED",
             "http_status": status, "failure_message": failure if failed else None,
             "response": pub.metadata(response) if response is not None else None,
             "elapsed_ns": 1, "started_utc": NOW, "ended_utc": NOW}
        attempts.append(a)
        blobs[f"{i:03d}-attempt.json"] = pub.encoded(a)
        if response is not None:
            blobs[f"{i:03d}-response.json"] = response
    blobs["end.json"] = pub.encoded({
        "run_status": "STOPPED" if failure else "COMPLETE",
        "failure_stage": "REQUEST" if failure else None, "failure_message": failure,
        "cleanup": {"status": "OWNED-LEADER-EXITED", "failure": None},
        "elapsed_seconds": 1, "ended_utc": NOW, "attempts": attempts,
        "artifacts": {k: pub.metadata(v) for k, v in blobs.items()}})
    for name, data in blobs.items():
        with (root / name).open("xb") as f:
            f.write(data)
    summary = runner.replay(root, design.PLAN_PIN, design.MANIFEST_PIN)
    with (root / "summary.json").open("xb") as f:
        f.write(pub.encoded(summary))


def assess(root):
    """Replay an explicitly supplied PUBLIC-DEVELOPMENT artifact, not a hidden sample.

    No caller-supplied summary, provenance assertion, replay callback or
    scientific acceptance flag is trusted. The current fixed draft cannot
    publish observations; this interface only grants descriptive diagnostics.
    """
    require(runner.EXECUTION_READY is False)
    replays = []
    def verified_replay(*args):
        report = runner.replay(*args)
        replays.append(report)
        return report
    publication, mapping = pub.build_publication(
        root, design.PLAN_PIN, design.MANIFEST_PIN, replay=verified_replay)
    require(len(replays)==2)
    full, public = replays
    plan = pub.strict_json(mapping["synthetic-only/local_information_v050_evidence/plan.json"])
    omitted = sorted(publication["omitted_records"])
    outcomes = design.compare_replays(plan, full, public)
    require(full["evidence_role"] == "PUBLIC-DEVELOPMENT" and
            full["certification_effect"] == "NONE" and
            publication["real_run_record"] is False)
    rows = full["rows"]
    lookup = public_lookup(plan)
    compatible = {}
    for flip in (False, True):
        tested = [r for r in rows if r["format_valid"] is True]
        compatible["marker-conditioned" if flip else "unmodified"] = (
            sum("".join(r["decisions"]) == answer(
                plan["requests"][r["sequence"]]["wire"]["messages"][0]["content"], lookup, flip)
                for r in tested) if tested else None)
    comparison = full["comparison"]
    def tally(items, score, denominator):
        observed = [r for r in items if r[score] is not None]
        return {"correct":sum(r[score] for r in observed) if observed else None,
                "observed_decisions":sum(r[denominator] for r in observed),
                "planned_decisions":sum(r[denominator] for r in items)}
    arm_scores = {}
    for arm in design.ARMS:
        semantic = [r for r in rows[:144] if r["arm"]==arm]
        masked = [r for r in rows[144:] if r["arm"]==arm]
        detail = [r for r in comparison["rows"] if r["arm"]==arm]
        arm_scores[arm] = {
            "semantic":tally(semantic,"correct","decision_denominator"),
            "latent":tally(masked,"latent_label_matches","decision_denominator"),
            "decode_axes":{axis:tally([r["axis_totals"][axis] for r in detail
                                       if axis in r["axis_totals"]],"correct","denominator")
                           for axis in ("predicate","direction","scope","negation")}}
    # A comparison may legitimately compute the registered descriptive
    # primary front even with a later failed request. Do not rewrite it.
    return {
        "public_panel": {
            "evidence_role": full["evidence_role"], "observed_requests": full["observed_batches"],
            "semantic": tally(rows[:144],"correct","decision_denominator"),
            "latent": tally(rows[144:],"latent_label_matches","decision_denominator"),
            "by_arm": arm_scores,
            "strong_supported_arms": sum(r["strong_development_evidence"] is True
                                         for r in comparison["strong_development_evidence"]),
            "frontier_status": comparison["frontier_status"],
            "descriptive_front": comparison["descriptive_front"],
            "fidelity_constrained_front": comparison["fidelity_constrained_front"],
            "lookup_compatible_valid_requests": compatible,
            "compatibility_is_not_strategy_identification": True,
            "outcomes": outcomes,
            "full_public_replay_equal": True, "original_bytes_preserved": True,
            "omitted_auxiliary_count": len(omitted),
        },
        "scientific_admission": {
            "status": "BLOCKED", "actual_model_measurements": 0,
            "actual_observed_cost": None, "frontier_status": "INCOMPLETE",
            "descriptive_front": None, "fidelity_constrained_front": None,
            "independent_holdout_verified": False, "independent_replication_verified": False,
            "public_panel_generalization_credit": False,
            "artifact_consistency_is_provenance": False,
            "missing": ["independent-secret-prospective-sample",
                        "independent-execution-and-scoring-provenance",
                        "independent-approval", "actual-model-observation"],
        },
    }


def evaluate():
    prior = {}
    for name, pin in PRIOR_PINS.items():
        with (Path(__file__).resolve().parent / name).open("rb") as f:
            raw = f.read(128*1024+1)
        require(len(raw)<=128*1024 and pub.metadata(raw)["sha256"]==pin)
        prior[name]=pub.strict_json(raw)
    admission=prior["local_information_gpu_e1_progress_v10.json"]["admission"]
    point=prior["local_information_gpu_e1_allocation_observation_v14.json"]["allocation_point"]
    require(admission["status"]=="BLOCKED" and admission["offline_blockers"]==list(BLOCKERS)
            and admission["gpu_startup_count"]==admission["evaluation_posts"]==0
            and all(point[k] is False for k in ("joint_resource_admission","sustained_io_verified",
                "prior_experiment_target_identity_verified","actual_attached_file_verified",
                "future_physical_allocation_verified")))
    result = {"schema": "E1-PUBLIC-DEVELOPMENT-EVIDENCE-GATE/1", "status": "BLOCKED",
              "fixed_plan_sha256": design.PLAN_PIN, "fixed_manifest_sha256": design.MANIFEST_PIN,
              "fixed_wire_count": 180, "fixed_wire_bytes": 442066, "max_generated_tokens": 5760,
              "gpu_startup_count": 0, "evaluation_posts": 0, "new_payload_read_bytes": 0,
              "new_payload_write_bytes": 0, "live_transfer_authorized": False,
              "startup_authorized": False, "evaluation_posts_authorized": False,
              "formal_scientific_acceptance_changed": False, "candidate_language_changed": False,
              "offline_blockers": list(BLOCKERS), "blockers_removed": 0,
              "prior_public_pins": PRIOR_PINS, "new_physical_observations":0,
              "synthetic_only": True, "cases": {}}
    for name, flip, failure in (("lookup", False, None), ("marker-conditioned", True, None),
                               ("transport", True, "TRANSPORT"), ("http", True, "HTTP_STATUS"),
                               ("envelope", True, "ENVELOPE")):
        with tempfile.TemporaryDirectory(prefix="e1-synthetic-") as tmp:
            root = Path(tmp)
            fixture(root, flip=flip, failure=failure)
            result["cases"][name] = assess(root)
    from . import local_information_holdout_candidate as candidate
    result["unadopted_candidate"] = candidate.evaluate()
    pub.privacy_scan("public-development-evidence-gate.json", pub.encoded(result))
    return result


if __name__ == "__main__":
    try:
        require(not sys.argv[1:])
        raw = pub.encoded(evaluate())
    except (ValueError, OSError, KeyError, TypeError):
        raw = pub.encoded({"schema": "E1-PUBLIC-DEVELOPMENT-EVIDENCE-GATE-FAILURE/1",
                           "status": "BLOCKED"})
    sys.stdout.buffer.write(raw)
    raise SystemExit(2)
