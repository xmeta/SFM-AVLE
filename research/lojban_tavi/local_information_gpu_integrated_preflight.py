"""E1 integration preflight: fixed parent bytes and offline replay only.

No live adapter, process creation, network call or activation path. Synthetic
diagnostic/replay success never establishes runtime or scientific validity.
"""
import argparse
from collections import Counter
from pathlib import Path

from . import local_information_pilot as pilot
from . import local_information_gpu_environment as env
from . import local_information_costs as costs
from . import local_information_publication as publication
from . import local_information_gpu_resume as resume
from . import local_information_gpu_archive as archive
from . import local_information_gpu_materialize as materialize
from . import local_information_gpu_digest as digest

EXECUTION_READY = False
PLAN_PIN = "dfda556b3153ae5b1da3b21e283f32c7005e471738d84017a21524285a88ce37"
MANIFEST_PIN = "5f3173cae4385c967ed8c398bae4c5443e3226336038ca341450ad2a2ae2ca0f"
E1_PIN = "ab2099682f4f338c1b45e6f110eb51f46aafc6aee5a3a11300752dc6f6dd670c"
ARMS = ("ast", "en", "ja", "lojban", "mini", "scope-2", "scope-3", "scope-4", "tavi")
require = pilot.require


def parents():
    plan = pilot.build()
    raw = pilot.old.encoded(plan)
    require(pilot.old.digest(raw) == PLAN_PIN, "fixed v050 plan")
    manifest = pilot.build_manifest(PLAN_PIN)
    require(pilot.old.digest(pilot.old.encoded(manifest)) == MANIFEST_PIN, "fixed v050 manifest")
    draft = costs.draft_lock(plan, manifest)
    require(Path(costs.__file__).with_name("local_information_draft_lock.json").read_bytes()
            == pilot.old.encoded(draft), "cost lock")
    gpu = env.build()
    gpu_raw = pilot.old.encoded(gpu)
    require(Path(env.__file__).with_name("local_information_gpu_e1_draft.json").read_bytes()
            == gpu_raw and pilot.old.digest(gpu_raw) == E1_PIN, "fixed E1 draft")
    return plan, manifest, draft, gpu


def build():
    plan, manifest, draft, gpu = parents()
    reqs = plan["requests"]
    old, _ = pilot.parents()
    require(reqs[:144] == old["requests"] and len(reqs) == 180, "exact old requests")
    require([q["sequence"] for q in reqs] == list(range(180)), "sequence")
    require(dict(Counter(q["arm"] for q in reqs)) == dict.fromkeys(ARMS, 20), "arm census")
    require(sum(q["wire_utf8_bytes"] for q in reqs) == 442066 and
            sum(q["wire"]["max_tokens"] for q in reqs) == 5760, "fixed budget")
    require(gpu["wire_sha256_order"] == [q["wire_sha256"] for q in reqs], "E1 wire binding")
    require(gpu["server_args"][gpu["server_args"].index("--ctx-size")+1] == "4096" and
            gpu["model_sha256"] == manifest["model_sha256"] == resume.MODEL_PIN and
            gpu["candidate_server_sha256"] == manifest["server_sha256"] == resume.CPU_SERVER_PIN,
            "identity/context pins")
    require(manifest["request_timeout_seconds"] == 90 and manifest["total_execution_seconds"] == 3600,
            "fixed proposed execution deadline")
    require(gpu["diagnostic"]["attempts"] == 3 and gpu["diagnostic"]["ready_deadline_seconds"] == 300
            and gpu["diagnostic"]["retry_after_failure"] is False, "diagnostic contract")
    masks = {}
    context = []
    for i, q in enumerate(reqs):
        b = pilot.old.encoded(q["wire"])
        require(q["wire_sha256"] == pilot.old.digest(b) and q["wire_utf8_bytes"] == len(b), "wire bytes")
        if i >= 144:
            j = q["matched_sequence"]
            require(type(j) is int and 0 <= j < 144 and q["information"] == "withheld"
                    and q["scoring_role"] == pilot.panel.ROLE, "latent role")
            p = reqs[j]
            require(all(q[k] == p[k] for k in ("arm", "task", "mode", "constraint", "gold", "cell_indices", "axis_indices")),
                    "matched latent gold")
            require({k: v for k, v in q["wire"].items() if k != "messages"}
                    == {k: v for k, v in p["wire"].items() if k != "messages"}, "mask-only wire change")
            key = (q["arm"], q["task"], q["constraint"])
            require(key not in masks, "mask uniqueness")
            masks[key] = q["wire"]
        context.append({"sequence": i, "wire_sha256": q["wire_sha256"],
                        "completion_cap": q["wire"]["max_tokens"],
                        "rendered_prompt_sha256": None, "server_prompt_tokens": None,
                        "special_token_equivalent": None, "grammar_equivalent": None,
                        "context_verified": False})
    require(len(masks) == 36, "masked census")
    for (arm, task, constraint), wire in masks.items():
        if constraint == "grammar":
            require({k: v for k, v in wire.items() if k != "grammar"} == masks[arm, task, "free"],
                    "grammar-only contrast")
    empty = pilot.summarize(plan, {})
    require(empty["comparison"]["frontier_status"] == "INCOMPLETE"
            and empty["comparison"]["fidelity_constrained_front"] is None
            and empty["comparison"]["descriptive_front"] is None, "missing front")
    require(not EXECUTION_READY and not pilot.EXECUTION_READY and not gpu["runtime_ready"],
            "draft execution denied")
    evidence_raw = Path(__file__).with_name("local_information_gpu_e1_progress_v2.json").read_bytes()
    publication.privacy_scan("engineering-progress.json", evidence_raw)
    evidence = pilot.old.strict_json(evidence_raw)
    require(evidence["schema"] == "E1-OFFLINE-PROGRESS/2"
            and evidence["evidence_kind"] == "OBSERVED-NON-INFERENCE-ENGINEERING"
            and evidence["model"]["expected_sha256"] == resume.MODEL_PIN
            and evidence["model"]["final_sha256"] is None
            and evidence["full_runtime_identity_verified"] is False
            and evidence["physical_isolation_verified"] is False
            and evidence["gpu_startup_count"] == evidence["evaluation_posts"] == 0
            and evidence["execution_ready"] is False, "engineering evidence boundary")
    result = {
        "schema": "E1-INTEGRATED-OFFLINE-PREFLIGHT/1", "evidence_kind": "OFFLINE-CONTRACT",
        "source_pins": {m.__name__.split(".")[-1]: pilot.old.file_digest(Path(m.__file__))
                        for m in (pilot, env, costs, publication, resume, archive, materialize, digest)},
        "preflight_source_sha256": pilot.old.file_digest(Path(__file__)),
        "engineering_evidence_sha256": pilot.old.digest(evidence_raw),
        "engineering_evidence_bytes": len(evidence_raw),
        "engineering_evidence_status": "PARTIAL-NOT-EXECUTABLE",
        "parent_plan_sha256": PLAN_PIN, "parent_manifest_sha256": MANIFEST_PIN,
        "parent_gpu_draft_sha256": E1_PIN, "model_expected_sha256": resume.MODEL_PIN,
        "server_expected_sha256": resume.CPU_SERVER_PIN, "arms": list(ARMS),
        "requests": 180, "semantic_requests": 144, "latent_requests": 36,
        "planned_wire_utf8_bytes": 442066, "completion_token_ceiling": 5760,
        "context_limit": 4096, "request_timeout_seconds": 90, "total_execution_seconds": 3600,
        "readiness_deadline_seconds_for_evaluation": None,
        "diagnostic": {"attempts": 3, "deadline_seconds": 300,
                       "required_ready": 3, "actual_trials": None,
                       "allowed_get_ids": ["health", "models"], "retry_after_failure": False,
                       "cleanup_seconds": gpu["diagnostic"]["cleanup_deadline_seconds"],
                       "actual_owned_cleanup_verified": False},
        "resource_policy": gpu["resource_policy"], "context": context,
        "gates": dict.fromkeys(("full_model_identity", "full_runtime_identity", "physical_isolation",
                                "official_member_inventory", "loader_closure", "actual_cuda_abi_and_sm75",
                                "sustained_resources", "actual_owned_diagnostic_adapter",
                                "individual_diagnostic_approval", "actual_three_ready",
                                "formal_context_equivalence", "issue_95_98_acceptance",
                                "formal_preregistration", "independent_experiment_preapproval",
                                "experiment_head_required_ci", "individual_evaluation_approval"), False),
        "formal_preregistration": False, "execution_ready": False,
        "gpu_startup_count": 0, "evaluation_posts": 0, "actual_observed_cost": None,
        "frontier_status": "INCOMPLETE", "fidelity_constrained_front": None, "descriptive_front": None,
        "planned_primary": draft["planned_primary"],
        "limits": "Existing draft replay contract only. No GPU server, tokenizer equivalence, HTTP envelope or observed inference is certified."
    }
    publication.privacy_scan("offline-preflight.json", pilot.old.encoded(result))
    return result


def lock():
    report = build()
    raw = pilot.old.encoded(report)
    return {"schema": "E1-OFFLINE-PREFLIGHT-LOCK/1", "sha256": pilot.old.digest(raw),
            "bytes": len(raw), "source_pins": report["source_pins"],
            "preflight_source_sha256": report["preflight_source_sha256"],
            "engineering_evidence_sha256": report["engineering_evidence_sha256"],
            "parent_plan_sha256": PLAN_PIN, "parent_manifest_sha256": MANIFEST_PIN,
            "parent_gpu_draft_sha256": E1_PIN, "execution_ready": False,
            "formal_preregistration": False}


def replay_synthetic(source):
    """Exercise existing exact replay, cost and publication rules; never publish."""
    require(not EXECUTION_READY and not pilot.EXECUTION_READY, "draft only")
    source = Path(source)
    for name in ("start.json", "end.json"):
        require(pilot.old.strict_json((source / name).read_bytes()).get("evidence_kind") == "SYNTHETIC-ONLY",
                "explicit synthetic fixture required")
    plan, _, _, _ = parents()
    full = pilot.replay(source, PLAN_PIN, MANIFEST_PIN)
    accounting = costs.summarize(plan, full)
    pub, mapping = publication.build_publication(source, PLAN_PIN, MANIFEST_PIN,
                                                  evidence_kind="SYNTHETIC", replay=pilot.replay)
    require(pub["publication_status"] == "SYNTHETIC-NOT-FOR-PUBLICATION" and
            pub["full_replay_summary_equal"] and pub["public_replay_equal_except_omission_metadata"],
            "synthetic publication boundary")
    require(accounting["informative"]["planned_requests"] == 144
            and accounting["withheld"]["planned_requests"] == 36
            and accounting["withheld"]["observed_semantic_correct"] is None
            and accounting["informative"]["observed_latent_label_matches"] is None,
            "separate denominators")
    return {"evidence_kind": "SYNTHETIC-ONLY", "publishable": False,
            "synthetic_observed_batches": full["observed_batches"],
            "synthetic_attempts": len(full["attempts"]), "synthetic_run_status": full["run_status"],
            "synthetic_accounting": accounting, "synthetic_public_records": len(mapping),
            "full_replay_equal": True, "public_replay_equal": True,
            "actual_observed_batches": None, "actual_observed_cost": None,
            "execution_ready": False, "gpu_startup_count": 0, "evaluation_posts": 0}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--synthetic-replay", type=Path)
    a = p.parse_args()
    result = build() if a.synthetic_replay is None else replay_synthetic(a.synthetic_replay)
    resume.exclusive(a.output, result)


if __name__ == "__main__":
    main()
