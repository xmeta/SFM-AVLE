"""Bind generated coordinator recovery, registered-volume point and obligation DAG.

Only pinned public evidence is read. No production path, execution or
authorization parameter. A registration point is not a target volume proof.
"""
import argparse

from . import local_information_gpu_restart_admission as previous
from . import local_information_gpu_critical_path as critical
from . import local_information_gpu_vhd_binding_point as backing
from . import local_information_publication as pub

PIN="a7b5dbffaa34ed4396900bc5f97134e6884d235688c46adc298a5eb67d9a1d55"
PARENT="c0c37289ca1ef06a0e9fdb747f6a0fe3087f18db"
require=previous.require


def assess(e):
    require(e["schema"]=="E1-COORDINATOR-RECOVERY-OBSERVATION/1"
            and e["parent_main"]==PARENT
            and all(type(e[k]) is int and e[k]==0 for k in ("fixture_exit_code","vhd_exit_code")))
    f=e["fixture"]
    require(f["schema"]=="E1-COORDINATOR-RECOVERY-FIXTURE/1"
            and all(f[k] is True for k in ("fixture_only","coordinator_receipt_manager_restart_verified",
                  "owned_cleanup_confirmed"))
            and all(f[k] is False for k in ("anchor_restart_verified","arbitrary_kill_verified",
                  "power_loss_verified","live_executor_implemented","live_transfer_authorized")))
    expected={"acknowledged_coordinator_exits":3,"anchor_dispatches":4,
              "confirmed_generated_bytes":4096,"whole_verified_generated_files":1,
              "copy_logical_io":16384,"whole_hash_logical_io":8192,
              "reauth_reserved_bytes":8454280,"actual_runtime_placement_credit":0,
              "gpu_startup_count":0,"evaluation_posts":0}
    require(all(type(f[k]) is int and f[k]==v for k,v in expected.items()))
    b=e["backing"]
    require(b["schema"]=="E1-VHD-BINDING-POINT/1" and b["status"] in backing.STATES
            and type(b["elapsed_seconds"]) in (int,float) and 0<=b["elapsed_seconds"]<=backing.LIMIT
            and b["within_observation_budget"] is True
            and all(b[k] is False for k in ("prior_experiment_target_identity_verified",
                "physical_allocation_verified","joint_resource_admission","sustained_io_verified",
                "live_transfer_authorized")))
    free=b["available_bytes"]
    observed=b["status"]=="observed"
    require(b["registered_running_volume_point_verified"] is observed
            and (b["scope"] in ("sole-running","registered-running-default")
                and type(free) is int and 0<=free<2**64 if observed
                else b["scope"] is None and free is None))
    base=previous.evaluate()
    p=base["production_budget"]
    graph=critical.evaluate()
    nodes=graph["nodes"]
    require(graph["public_sha256"]==critical.PINS
            and graph["status"]=="BLOCKED" and graph["object_count"]==44
            and graph["base_chunks"]==p["chunks"]==3147
            and graph["base_logical_bytes"]==p["planned_logical_io_bytes"]==19672008960
            and graph["additional_reauth_logical_bytes"] is None
            and graph["total_upper_bound_bytes"] is None
            and graph["actual_loader_verified"] is False
            and graph["startup_authorized"] is False
            and graph["fallback_authorized"] is False
            and graph["runtime_placement_credit"]==graph["new_payload_read_bytes"]==graph["evaluation_posts"]==0
            and all(n["satisfied"] is False for n in nodes.values())
            and graph["fixed_180_contract_unchanged"] is True)
    require(len(nodes)==258 and sum(len(n["requires"]) for n in nodes.values())==2071
            and len(graph["dependency_layers"])==11
            and graph["rela_unique"]==22 and graph["root_rela_count"]==25
            and len(graph["missing_exact_names"])==6 and graph["missing_edge_count"]==9
            and graph["direct_missing"]==173)
    require({k[5:]:v["pin"] for k,v in nodes.items() if k.startswith("copy:")}
            =={x["name"]:x["pin"] for x in base["resolution"]["placement_plan"]})
    require(base["offline_blockers"]==previous.prior.BLOCKERS and base["blockers_removed"]==0
            and base["fixed_180_contract_unchanged"] is True
            and base["actual_observed_cost"] is None and base["frontier_status"]=="INCOMPLETE"
            and base["descriptive_front"] is None and base["fidelity_constrained_front"] is None
            and base["candidate_language_changed"] is False)
    return {"schema":"E1-COORDINATOR-RECOVERY-ADMISSION/1","status":"BLOCKED",
            "prior_observation_sha256":previous.PIN,
            "fixed_bridge_binding_sha256":base["prior_admission"]["fixed_bridge_binding_sha256"],
            "placement_plan":base["prior_admission"]["placement_plan"],
            "gguf_metadata_gap":base["prior_admission"]["gguf_metadata_gap"],
            "historical_resource_point":base["prior_admission"]["resources"]["observed_point"],
            "historical_windows_memory_point":base["new_windows_memory_point"],
            "new_registered_running_volume_point":b,
            "registered_volume_point_meets_plan_floor":None if free is None else free>=p["minimum_free_bytes"],
            "experiment_target_backing_capacity_verified":False,
            "historical_points_are_not_joint":True,"joint_resource_admission":False,
            "physical_allocation_verified":False,"sustained_io_verified":False,"ready_trials_verified":0,
            "coordinator_fixture":f,"production_restart_verified":False,
            "production_budget":p,"critical_path":graph,
            "offline_blockers":list(previous.prior.BLOCKERS),"blockers_removed":0,
            "actual_loader_verified":False,"live_transfer_authorized":False,
            "startup_authorized":False,"evaluation_posts_authorized":False,
            "required_separate_approvals":base["prior_admission"]["required_separate_approvals"],
            "new_payload_read_bytes":0,"new_payload_write_bytes":0,
            "gpu_startup_count":0,"evaluation_posts":0,"actual_observed_cost":None,
            "frontier_status":"INCOMPLETE","descriptive_front":None,"fidelity_constrained_front":None,
            "candidate_language_changed":False,"fixed_180_contract_unchanged":True}


def evaluate():
    result=assess(previous.prior.read_pin("local_information_gpu_e1_coordinator_observation_v13.json",PIN))
    result["observation_sha256"]=PIN
    pub.privacy_scan("coordinator-admission.json",pub.encoded(result))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("inspect",))
    parser.parse_args()
    try:
        result=evaluate()
    except (OSError,ValueError,KeyError,TypeError):
        result={"schema":"E1-COORDINATOR-RECOVERY-FAILURE/1","status":"BLOCKED",
                "live_transfer_authorized":False,"startup_authorized":False,
                "gpu_startup_count":0,"evaluation_posts":0}
    print(pub.encoded(result).decode(),end="")
    return 2


if __name__=="__main__":
    raise SystemExit(main())
