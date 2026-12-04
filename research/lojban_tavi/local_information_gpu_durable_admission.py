"""Offline binding of durable generated fixtures, pinned placement and resources.

No production paths, execution switch or authorization input. Historical
public observations are not a fresh resource sample or loader validation.
"""
import argparse
import hashlib
import json
from pathlib import Path

from . import local_information_gpu_placement_dependency_gate as dep
from . import local_information_gpu_resource_point as resource
from . import local_information_publication as pub

HERE = Path(__file__).resolve().parent
BRIDGE_LOCK_PIN = "6475826fa1cce5585140c4ee958388281c704681bd297b50562c3b9f2d17c1b0"
BRIDGE_BINDING = "872c2f10a3f88a5d648fc4d380516a88149044a5549551a044904cfb3ac409d4"
EVIDENCE_PIN = "078f469234527e09fd9e708702ee70055ae076062c6ce248d1daa86038db17ad"
BLOCKERS = ["flat-independent-placement","independent-model","full-static-closure",
            "initial-resources","actual-flat-provider-identity",
            "explicit-provider-versioned-symbol-completeness"]


def require(value):
    if not value:
        raise ValueError("durable admission evidence mismatch")


def read_pin(name,pin,cap=256*1024):
    with (HERE/name).open("rb") as stream:
        raw=stream.read(cap+1)
    require(len(raw)<=cap and hashlib.sha256(raw).hexdigest()==pin)
    return pub.strict_json(raw)


def point_assessment(point, minimum_free):
    require(point["schema_version"]==1 and point["observation_kind"]=="instantaneous_read_only"
            and point["thresholds_mib"]==resource.FLOORS)
    require(all(point[k] is False for k in ("vhd_mapping_verified","target_placement_verified",
        "physical_allocation_verified","sustained_resource_stability_verified",
        "live_transfer_authorized","gpu_execution_authorized")))
    require(point["vhd_backing_volume_available_bytes"] is None)
    metrics=point["metrics"]
    require(set(metrics)==set(resource.FLOORS)|{"vram_total_mib","ext4_root_available_bytes"})
    require(all(v is None or type(v) is int and v>=0 for v in metrics.values()))
    if metrics["vram_free_mib"] is not None:
        require(metrics["vram_total_mib"] is not None
                and metrics["vram_free_mib"]<=metrics["vram_total_mib"])
    status={k:None if metrics[k] is None else metrics[k]>=floor
            for k,floor in resource.FLOORS.items()}
    require(point["point_threshold_met"]==status)
    require(type(point["within_observation_budget"]) is bool
            and type(point["elapsed_seconds"]) in (int,float)
            and 0<=point["elapsed_seconds"]
            and point["within_observation_budget"]==(point["elapsed_seconds"]<=12))
    return {"observed_point":point,"point_deficits_mib":{
                k:None if metrics[k] is None else max(0,floor-metrics[k])
                for k,floor in resource.FLOORS.items()},
            "all_point_thresholds_met":point["within_observation_budget"] and all(v is True for v in status.values()),
            "ext4_root_point_sufficient":None if metrics["ext4_root_available_bytes"] is None
            else metrics["ext4_root_available_bytes"]>=minimum_free,
            "joint_current_resource_admission":False,"current_backing_verified":False,
            "sustained_io_verified":False,"ready_trials_verified":0}


def fixture_assessment(f):
    require(f["schema"]=="E1-DURABLE-GENERATED-FIXTURE/1"
            and all(f[k] is True for k in ("fixture_only","child_process_restart_verified",
                "prior_checkpoint_suffix_refused","terminal_retry_refused","owned_cleanup_confirmed"))
            and all(f[k] is False for k in ("supervisor_restart_verified","power_loss_verified",
                "live_transfer_authorized","live_executor_implemented"))
            and f["actual_runtime_placement_credit"]==f["gpu_startup_count"]==f["evaluation_posts"]==0)
    c,i=f["completed"],f["interrupted"]
    require(c["confirmed_bytes"]==1056785 and c["whole_verified_files"]==3
            and c["copy_logical_io"]==4227140 and c["whole_hash_logical_io"]==2113570
            and c["terminal"] is False and c["unconfirmed_reserved_bytes"]==0
            and i["terminal"] is True and i["confirmed_bytes"]==0
            and i["unconfirmed_reserved_bytes"]==1048576 and i["whole_verified_files"]==0)
    for x in (c,i):
        require(x["actual_runtime_placement_credit"]==x["evaluation_posts"]==0
                and x["fixture_only"] is True and x["real_transfer_authorized"] is False
                and x["physical_block_independence_verified"] is False
                and x["startup_authorized"] is False)
    return {"observed_generated_fixture":f,"cross_process_generated_checkpoint_verified":True,
            "production_durable_executor_verified":False,"production_credit_bytes":0}


def assess(point,fixture):
    v9=read_pin("local_information_gpu_e1_progress_v9.json",dep.PINS[9])
    v10=read_pin("local_information_gpu_e1_progress_v10.json",dep.PINS[10])
    a,b=v9["admission"],v10["admission"]
    lock=read_pin("local_information_gpu_e1_contract_bridge_lock.json",BRIDGE_LOCK_PIN)
    require(lock["sha256"]==a["binding_sha256"]==b["binding_sha256"]==BRIDGE_BINDING
            and lock["execution_ready"] is False and lock["formal_preregistration"] is False)
    require(hashlib.sha256((HERE/"local_information_gpu_e1_contract_bridge.py").read_bytes()).hexdigest()
            ==lock["bridge_source_sha256"])
    require(a["offline_blockers"]==b["offline_blockers"]==BLOCKERS)
    require(all(x["status"]=="BLOCKED" and x["gpu_startup_count"]==x["evaluation_posts"]==0
        and x["actual_observed_cost"] is None and x["frontier_status"]=="INCOMPLETE"
        and x["descriptive_front"] is None and x["fidelity_constrained_front"] is None
        and x["candidate_language_changed"] is False for x in (a,b)))
    p=a["placement"]
    require(p["fresh_layout_payload_bytes"]==3278668160 and p["fresh_layout_minimum_free_bytes"]==3815539072
            and p["future_total_logical_bytes"]==19672008960 and p["future_chunk_count"]==3147
            and p["existing_backend_lifetime_cap"]==16777216
            and p["existing_backend_remaining_authorized_bytes"]==0
            and p["existing_model_prefix_bytes"]==5242880 and p["existing_flat_count"]==8
            and p["existing_flat_bytes"]==3864768 and p["missing_flat_count"]==35
            and p["missing_flat_bytes"]==1169870624 and p["transfer_authorized"] is False
            and p["old_flat_restage_permitted"] is False and p["separate_target_cap_bypass_permitted"] is False)
    gguf=a["gguf_metadata_gap"]
    require(gguf["metadata_bytes_beyond_confirmed_prefix"]==688310
            and gguf["target_metadata_verified"] is False and gguf["actual_context_equivalence"] is None)
    return {"schema":"E1-DURABLE-OFFLINE-ADMISSION/1","status":"BLOCKED",
            "pinned_progress":{str(k):v for k,v in dep.PINS.items()},
            "fixed_bridge_binding_sha256":BRIDGE_BINDING,"fixed_180_contract_unchanged":True,
            "placement_plan":{"objects":44,"chunks":3147,"logical_io_bytes":19672008960,
                "minimum_free_bytes":3815539072,"payload_bytes":3278668160,
                "new_live_confirmed_bytes":0,"backend_cap_remaining_bytes":0,
                "backend_prefix_bytes":16777216,"model_prefix_bytes":5242880,
                "flat_count":8,"flat_bytes":3864768,"missing_flat_count":35,"missing_flat_bytes":1169870624},
            "dependencies":dep._join(v9,v10),"resources":point_assessment(point,p["fresh_layout_minimum_free_bytes"]),
            "fixture":fixture_assessment(fixture),"gguf_metadata_gap":gguf,"offline_blockers":list(BLOCKERS),
            "blockers_removed":0,"actual_loader_verified":False,"actual_cuda_abi_verified":False,
            "live_transfer_authorized":False,"startup_authorized":False,"evaluation_posts_authorized":False,
            "required_separate_approvals":["new-bounded-production-placement-not-cap-bypass",
                "gpu-startup-diagnostic","fixed-180-evaluation-posts"],
            "new_payload_copy_bytes":0,"new_payload_hash_bytes":0,"new_archive_payload_scan_bytes":0,
            "gpu_startup_count":0,"evaluation_posts":0,"actual_observed_cost":None,
            "frontier_status":"INCOMPLETE","descriptive_front":None,"fidelity_constrained_front":None,
            "candidate_language_changed":False}


def evaluate():
    evidence=read_pin("local_information_gpu_e1_durable_observation_v11.json",EVIDENCE_PIN)
    require(evidence["schema"]=="E1-DURABLE-OFFLINE-OBSERVATION/1"
            and evidence["parent_main"]=="7bdb3c0cadcf26282484ff03a6e482b6282860e1"
            and evidence["fixture_cli_exit_code"]==evidence["resource_cli_exit_code"]==0)
    result=assess(evidence["resource_point"],evidence["fixture"])
    result["observation_sha256"]=EVIDENCE_PIN
    pub.privacy_scan("durable-admission.json",pub.encoded(result))
    return result


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode",choices=("inspect",))
    cli.parse_args()
    try:
        result=evaluate()
    except (OSError,ValueError,TypeError,KeyError):
        result={"schema":"E1-DURABLE-OFFLINE-ADMISSION-FAILURE/1","status":"BLOCKED",
                "live_transfer_authorized":False,"startup_authorized":False,
                "evaluation_posts":0,"gpu_startup_count":0}
    print(pub.encoded(result).decode(),end="")
    return 2


if __name__=="__main__":
    raise SystemExit(main())
