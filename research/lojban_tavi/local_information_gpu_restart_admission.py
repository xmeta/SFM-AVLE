"""Offline admission of externally acknowledged supervisor restart evidence.

No live path, authorization, execution or resource refresh parameter.
The historical points are deliberately not treated as a joint sample.
"""
import argparse

from . import local_information_gpu_durable_admission as prior
from . import local_information_gpu_resolution_obligations as resolution
from . import local_information_gpu_backing_point as backing
from . import local_information_publication as pub

PIN = "905703ebe9b4a8da8b7c0143d4d8a5fa7cb929e43c9b9a648518e58a9c2875bb"
PARENT = "6ebbf6bcdf2123a432dc2d1791c85a4216fc2ca1"
require=prior.require


def _point_elapsed(point):
    seconds=point["elapsed_seconds"]
    require(type(seconds) in (int,float) and 0<=seconds<=12
            and point["within_observation_budget"] is True)


def assess(e):
    require(e["schema"]=="E1-SUPERVISOR-RESTART-OBSERVATION/1"
            and e["parent_main"]==PARENT
            and all(type(e[k]) is int and e[k]==0 for k in
                    ("fixture_exit_code","backing_exit_code","host_memory_exit_code")))
    f=e["fixture"]
    require(f["schema"]=="E1-SUPERVISOR-RESTART-FIXTURE/1"
            and all(f[k] is True for k in ("fixture_only","supervisor_restart_verified",
                "terminal_retry_refused","owned_cleanup_confirmed"))
            and all(f[k] is False for k in ("coordinator_restart_verified",
                "crash_during_write_verified","power_loss_verified",
                "live_executor_implemented","live_transfer_authorized")))
    counts={"acknowledged_supervisor_exits":3,"supervisor_dispatches":5,
            "supervisor_crash_before_dispatch_exit":79,"confirmed_generated_bytes":4096,
            "whole_verified_generated_files":1,"copy_logical_io":16384,
            "whole_hash_logical_io":8192,"successful_reauth_bytes_before_crash":2117666,
            "reauth_dispatch_reserved_bytes":10567850,"crash_new_credit_bytes":0,
            "actual_runtime_placement_credit":0,"gpu_startup_count":0,"evaluation_posts":0}
    require(all(type(f[k]) is int and f[k]==v for k,v in counts.items()))
    b=e["backing"]
    _point_elapsed(b)
    require(b["schema_version"]==1 and b["observation_kind"]=="windows_registry_volume_point"
            and b["status"] in backing.STATES
            and all(b[k] is False for k in ("physical_allocation_verified",
                "sustained_resource_stability_verified","target_placement_verified",
                "live_transfer_authorized","gpu_execution_authorized")))
    free=b["vhd_backing_volume_available_bytes"]
    require(b["vhd_mapping_verified"] is (b["status"]=="observed")
            and (type(free) is int and 0<=free<2**64 if b["status"]=="observed" else free is None))
    host=e["host_memory"]
    _point_elapsed(host)
    require(host["schema"]=="E1-WINDOWS-MEMORY-POINT/1" and host["required_mib"]==6144
            and host["joint_resource_admission"] is False and host["stability_verified"] is False)
    avail=host["available_mib"]
    require(avail is None or type(avail) is int and avail>=0)
    require(host["point_pass"] is (None if avail is None else avail>=6144))
    base=prior.evaluate()
    r=resolution.evaluate()
    p=base["placement_plan"]
    require(r["public_progress_sha256"]=={int(k):v for k,v in base["pinned_progress"].items()}
            and len(r["placement_plan"])==p["objects"]==44
            and all(x["credit_bytes"]==0 for x in r["placement_plan"])
            and r["status"]=="BLOCKED" and r["actual_loader_verified"] is False
            and r["actual_relocation_verified"] is False and r["fallback_authorized"] is False
            and r["startup_authorized"] is False and r["evaluation_posts"]==0
            and r["fixed_180_contract_unchanged"] is True and r["new_payload_read_bytes"]==0)
    rows=[x for root in r["roots"] for x in root["edges"]]
    require(len(rows)==114 and sum(x["version_labels"] for x in rows)==413
            and sum(x["direct_missing"] for x in rows)==173 and len(r["rela"])==22
            and all(x["selected_provider"] is None for x in rows+r["rela"]))
    require({x["name"]:x["pin"] for x in r["placement_plan"]}
            =={x["name"]:x["pin"] for x in base["dependencies"]["files"]})
    return {"schema":"E1-SUPERVISOR-RESTART-ADMISSION/1","status":"BLOCKED",
            "prior_admission":base,"supervisor_restart":f,"resolution":r,
            "new_windows_memory_point":host,"new_backing_point":b,
            "backing_point_meets_plan_floor":None if free is None else free>=p["minimum_free_bytes"],
            "historical_points_are_not_joint":True,"joint_resource_admission":False,
            "actual_target_physical_allocation_verified":False,"sustained_io_verified":False,
            "ready_trials_verified":0,"production_restart_verified":False,
            "production_budget":{"payload_bytes":p["payload_bytes"],
                "planned_logical_io_bytes":p["logical_io_bytes"],"minimum_free_bytes":p["minimum_free_bytes"],
                "reserve_bytes":p["minimum_free_bytes"]-p["payload_bytes"],
                "chunks":p["chunks"],"copy_calls_minimum":811,"whole_hash_calls_minimum":811,
                "external_seconds_per_call_max":20,"production_reauth_extra_bytes":None,
                "sustained_io_seconds":None,"total_elapsed_bound_verified":False},
            "offline_blockers":list(prior.BLOCKERS),"blockers_removed":0,
            "live_transfer_authorized":False,"startup_authorized":False,
            "evaluation_posts_authorized":False,"gpu_startup_count":0,"evaluation_posts":0,
            "new_payload_read_bytes":0,"new_payload_write_bytes":0,
            "actual_observed_cost":None,"frontier_status":"INCOMPLETE",
            "descriptive_front":None,"fidelity_constrained_front":None,
            "candidate_language_changed":False,"fixed_180_contract_unchanged":True}


def evaluate():
    result=assess(prior.read_pin("local_information_gpu_e1_restart_observation_v12.json",PIN))
    result["observation_sha256"]=PIN
    pub.privacy_scan("restart-admission.json",pub.encoded(result))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("inspect",))
    parser.parse_args()
    try:
        result=evaluate()
    except (OSError,ValueError,KeyError,TypeError):
        result={"schema":"E1-SUPERVISOR-RESTART-FAILURE/1","status":"BLOCKED",
                "live_transfer_authorized":False,"startup_authorized":False,
                "gpu_startup_count":0,"evaluation_posts":0}
    print(pub.encoded(result).decode(),end="")
    return 2


if __name__=="__main__":
    raise SystemExit(main())
