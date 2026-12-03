"""GPU environment proposal E1; offline only, not a scoring contract.

No executable path starts a server, changes system configuration, or sends
requests. Future actual diagnostics require an independently reviewed adapter
and separate approval. The diagnostic transcript classifier can be exercised
offline without calling a model.
"""
import argparse
from pathlib import Path

from . import local_information_pilot as pilot

ENVIRONMENT = "SFM-AVLE-LOCAL-GPU-E1-DRAFT"
ALIAS = "sfm-qwen25-3b-q4km"
MODEL_PIN = "626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d"
CPU_SERVER_PIN = "17b3abe5f9c5ef08cda41734faa7edf5a2d806bd91cd24ccfd1f99e07a87302a"
CPU_DIAGNOSTIC_SUMMARY_PIN = "a2011060b0f6c9efff2d3bd6e55f135fba8e0fc7fedefab1d76976d83e3207d4"
ATTEMPTS = 3
READY_DEADLINE_SECONDS = 300
POLL_SECONDS = 3
CLEANUP_SECONDS = 10
MIN_VRAM_FREE_MIB = 5120
MIN_VRAM_RESERVE_MIB = 1024
MAX_VRAM_DELTA_MIB = 4096
MIN_WSL_AVAILABLE_MIB = 4096
MIN_HOST_AVAILABLE_MIB = 6144
MIN_RUNNING_WSL_AVAILABLE_MIB = 1536
MIN_RUNNING_HOST_AVAILABLE_MIB = 2048
REQUIRE = pilot.require


def build():
    plan = pilot.build()
    _, cpu = pilot.parents()
    REQUIRE(cpu["model_sha256"] == MODEL_PIN and cpu["server_sha256"] == CPU_SERVER_PIN, "CPU identity")
    args = list(cpu["server_args"])
    REQUIRE(args[args.index("--device")+1] == "none" and args[args.index("--gpu-layers")+1] == "0", "CPU args")
    args[args.index("--device")+1] = "CUDA0"
    args[args.index("--gpu-layers")+1] = "all"
    args.extend(("--split-mode", "none", "--load-mode", "mmap",
                 "--cache-type-k", "f16", "--cache-type-v", "f16"))
    return {
        "environment": ENVIRONMENT, "status": "DRAFT-NOT-AUTHORIZED",
        "source_sha256": pilot.old.file_digest(Path(__file__)),
        "parent_cpu_diagnostic_summary_sha256": CPU_DIAGNOSTIC_SUMMARY_PIN,
        "parent_cpu_manifest_sha256": pilot.PARENT_MANIFEST_PIN,
        "draft_plan_sha256": pilot.old.digest(pilot.old.encoded(plan)),
        "wire_sha256_order": [q["wire_sha256"] for q in plan["requests"]],
        "model_sha256": MODEL_PIN, "candidate_server_sha256": CPU_SERVER_PIN,
        "server_args": args, "model_alias": ALIAS,
        "device_identity": None, "driver_runtime_identity": None,
        "verified_cuda_dependency_inventory": None, "runtime_ready": False,
        "model_location_requirement": "Linux ext4; no automatic copy, download or mount change",
        "diagnostic": {"attempts": ATTEMPTS, "ready_deadline_seconds": READY_DEADLINE_SECONDS,
                       "poll_interval_seconds": POLL_SECONDS, "cleanup_deadline_seconds": CLEANUP_SECONDS,
                       "ready_criterion": "3/3 READY, exact alias, verified full offload and owned cleanup",
                       "allowed_http": [["GET", "/health"], ["GET", "/v1/models"]],
                       "evaluation_posts": 0, "retry_after_failure": False},
        "resource_policy": {"min_vram_free_mib": MIN_VRAM_FREE_MIB,
                            "min_vram_reserve_mib": MIN_VRAM_RESERVE_MIB,
                            "max_vram_delta_mib": MAX_VRAM_DELTA_MIB,
                            "min_wsl_available_mib": MIN_WSL_AVAILABLE_MIB,
                            "min_host_available_mib": MIN_HOST_AVAILABLE_MIB,
                            "min_running_wsl_available_mib": MIN_RUNNING_WSL_AVAILABLE_MIB,
                            "min_running_host_available_mib": MIN_RUNNING_HOST_AVAILABLE_MIB},
        "formal_context_gate": "PENDING",
        "formal_registration": False, "evaluation_posts_authorized": False,
        "limitations": ["Proposed engineering limits, not measured sufficient resource bounds.",
                        "CUDA0 is a candidate selector, not observed runtime device identity.",
                        "Do not infer allocation from model bytes alone.",
                        "GPU changes numerical behavior, timing and resource use; not CPU replication.",
                        "No live adapter is authorized or implemented in this offline draft."]
    }


def assess_resources(observation, baseline=None):
    """Strictly assess a single point; missing measurements block, never pass."""
    fields = ("vram_total_mib", "vram_free_mib", "wsl_available_mib", "host_available_mib")
    if not isinstance(observation, dict) or not all(type(observation.get(k)) is int and observation[k] >= 0 for k in fields):
        return {"status": "BLOCKED", "reasons": ["missing-or-invalid-resources"]}
    o = observation
    reasons = []
    if o["vram_free_mib"] > o["vram_total_mib"] or o["vram_total_mib"] < 8192:
        reasons.append("device-capacity")
    if o.get("gpu_name") != "NVIDIA GeForce RTX 2070 SUPER" or o.get("compute_capability") != "7.5":
        reasons.append("device-identity")
    if o.get("dxg_present") is not True or o.get("model_filesystem") != "ext4":
        reasons.append("platform-or-placement")
    if baseline is None:
        if o["vram_free_mib"] < MIN_VRAM_FREE_MIB:
            reasons.append("vram-initial")
        if o["wsl_available_mib"] < MIN_WSL_AVAILABLE_MIB:
            reasons.append("wsl-initial")
        if o["host_available_mib"] < MIN_HOST_AVAILABLE_MIB:
            reasons.append("host-initial")
    else:
        if assess_resources(baseline)["status"] != "RESOURCE-PREFLIGHT-PASS":
            reasons.append("invalid-baseline")
        if o["vram_free_mib"] < MIN_VRAM_RESERVE_MIB:
            reasons.append("vram-reserve")
        if not isinstance(baseline, dict) or type(baseline.get("vram_free_mib")) is not int or baseline["vram_free_mib"]-o["vram_free_mib"] > MAX_VRAM_DELTA_MIB:
            reasons.append("vram-delta")
        if o["wsl_available_mib"] < MIN_RUNNING_WSL_AVAILABLE_MIB:
            reasons.append("wsl-reserve")
        if o["host_available_mib"] < MIN_RUNNING_HOST_AVAILABLE_MIB:
            reasons.append("host-reserve")
    return {"status": "BLOCKED" if reasons else "RESOURCE-PREFLIGHT-PASS",
            "reasons": reasons, "runtime_identity_verified": False,
            "startup_authorized": False, "evaluation_posts_authorized": False}


def classify_trials(trials):
    """Validate a fixed GET-only transcript, never turn synthetic into evidence."""
    REQUIRE(type(trials) is list and len(trials) <= ATTEMPTS, "trial census")
    ready = 0
    for i, t in enumerate(trials):
        REQUIRE(t["trial"] == i+1 and t["evaluation_posts"] == 0, "trial identity")
        REQUIRE(t["status"] in ("READY", "TIMEOUT", "STARTUP-ERROR", "RESOURCE-STOP", "CLEANUP-ERROR"), "trial status")
        REQUIRE(t.get("cleanup") in ("OWNED-EXIT-CONFIRMED", "NOT-STARTED", "UNCONFIRMED"), "cleanup status")
        REQUIRE(all(x in [["GET", "/health"], ["GET", "/v1/models"]] for x in t["http"]), "GET-only endpoints")
        if t["status"] == "READY":
            REQUIRE(type(t["ready_seconds"]) in (int, float) and 0 <= t["ready_seconds"] <= READY_DEADLINE_SECONDS, "readiness deadline")
            REQUIRE(t["alias"] == ALIAS and t["full_offload_verified"] is True and t["cleanup"] == "OWNED-EXIT-CONFIRMED", "ready evidence")
            REQUIRE(["GET", "/health"] in t["http"] and ["GET", "/v1/models"] in t["http"], "probe evidence")
            ready += 1
        else:
            REQUIRE(t["ready_seconds"] is None, "failed trial readiness")
            REQUIRE(i == len(trials)-1, "no additional startup after failure")
    return {"trial_count": len(trials), "ready_count": ready,
            "criterion_satisfied": len(trials) == ready == ATTEMPTS,
            "evidence_kind": "OFFLINE-TRANSCRIPT-CHECK", "actual_stability_verified": False,
            "startup_authorized": False, "evaluation_posts": 0}


def simulate_diagnostic(driver):
    """Exercise the bounded diagnostic controller with a synthetic driver.

    The driver is an in-memory test fixture, not a hardware adapter. It
    exposes snapshot(), launch(), elapsed(), get(path), advance(seconds),
    full_offload(), cleanup(seconds). No live driver/CLI is provided.
    """
    trials = []
    for i in range(ATTEMPTS):
        baseline = driver.snapshot()
        row = {"trial": i+1, "status": "STARTUP-ERROR", "ready_seconds": None,
               "evaluation_posts": 0, "cleanup": "NOT-STARTED", "alias": None,
               "full_offload_verified": False, "http": []}
        trials.append(row)
        if assess_resources(baseline)["status"] != "RESOURCE-PREFLIGHT-PASS":
            row["status"] = "RESOURCE-STOP"
            break
        started = False
        try:
            driver.launch()
            started = True
            row["status"] = "TIMEOUT"
            # Independent count bound even for a faulty synthetic clock.
            for _ in range(READY_DEADLINE_SECONDS // POLL_SECONDS + 1):
                elapsed = driver.elapsed()
                if type(elapsed) not in (int, float) or not 0 <= elapsed < READY_DEADLINE_SECONDS:
                    break
                if assess_resources(driver.snapshot(), baseline)["status"] != "RESOURCE-PREFLIGHT-PASS":
                    row["status"] = "RESOURCE-STOP"
                    break
                row["http"].append(["GET", "/health"])
                code, body = driver.get("/health")
                if code == 200 and body == {"status": "ok"}:
                    row["http"].append(["GET", "/v1/models"])
                    code, body = driver.get("/v1/models")
                    if code != 200 or not isinstance(body, dict) or not any(
                        isinstance(x, dict) and x.get("id") == ALIAS for x in body.get("data", [])
                    ) or driver.full_offload() is not True:
                        row["status"] = "STARTUP-ERROR"
                        break
                    elapsed = driver.elapsed()
                    if not 0 <= elapsed <= READY_DEADLINE_SECONDS:
                        break
                    row.update(status="READY", ready_seconds=elapsed, alias=ALIAS, full_offload_verified=True)
                    break
                if code not in (503, None):
                    row["status"] = "STARTUP-ERROR"
                    break
                driver.advance(POLL_SECONDS)
        except Exception:
            row.update(status="STARTUP-ERROR", ready_seconds=None)
        finally:
            if started:
                try:
                    confirmed = driver.cleanup(CLEANUP_SECONDS) is True
                except Exception:
                    confirmed = False
                row["cleanup"] = "OWNED-EXIT-CONFIRMED" if confirmed else "UNCONFIRMED"
                if not confirmed:
                    row.update(status="CLEANUP-ERROR", ready_seconds=None)
        if row["status"] != "READY":
            break
    return {"evidence_kind": "SYNTHETIC-ONLY", "trials": trials,
            "classification": classify_trials(trials)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare")
    prepare.add_argument("--output", required=True, type=Path)
    assess = sub.add_parser("assess")
    assess.add_argument("--observation", required=True, type=Path)
    assess.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        result = build()
    else:
        result = assess_resources(pilot.old.strict_json(args.observation.read_bytes()))
    with args.output.open("xb") as f:
        f.write(pilot.old.encoded(result))


if __name__ == "__main__":
    main()
