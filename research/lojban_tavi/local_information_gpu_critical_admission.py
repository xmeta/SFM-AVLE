"""Join new metadata observation, conditional finite budget and design tests.

This is an offline rejection-only view over pinned public inputs. No loader,
live transfer, model startup, new data or authorization switch is exposed.
"""
import sys
from . import local_information_gpu_coordinator_admission as prior
from . import local_information_gpu_allocation_point as allocation
from . import local_information_gpu_finite_schedule as schedule
from . import local_information_e1_identifiability as science
from . import local_information_publication as pub

PIN="b48bda2f05b48b430699c214adad6f2aeac28e552ad30632ef9f923ba145abe7"
PARENT="6742f6dee329e649a580bda7af00f774a1d8f686"
require=prior.require


def _record(value,record,exit_code,canonical=False):
    raw=pub.encoded(value)
    key="canonical_" if canonical else ""
    require(type(record["exit"]) is int and record["exit"]==exit_code
            and type(record[key+"bytes"]) is int and record[key+"bytes"]==len(raw)
            and pub.metadata(raw)["sha256"]==record[key+"sha256"]
            and type(record["elapsed_seconds"]) in (int,float) and 0<=record["elapsed_seconds"]<=20)


def _allocation(a):
    require(a["schema"]=="E1-REGISTERED-ALLOCATION-POINT/1"
            and type(a["elapsed_seconds"]) in (int,float) and 0<=a["elapsed_seconds"]<=allocation.LIMIT
            and a["within_observation_budget"] is True and a["thresholds_mib"]==allocation.FLOORS)
    b,r=allocation._validate([[a["status"],a["scope"],a["registered_file_eof_bytes"],
                      a["registered_file_allocation_bytes"],a["registered_volume_min_observed_free_bytes"]],
                      [a["host_before_gpu_mib"],a["native_vram_total_mib"],a["native_vram_free_mib"],
                       a["host_after_gpu_mib"],a["resource_interval_seconds"]]])
    before,total,free,after,elapsed=r
    require(elapsed<=a["elapsed_seconds"] and a["registered_file_metadata_verified"] is (b[0]=="observed")
            and a["wsl_available_mib"] is None
            and a["host_endpoints_meet_floor"] is (None if before is None or after is None else min(before,after)>=6144)
            and a["native_vram_point_meets_floor"] is (None if free is None else free>=5120))
    require(all(a[k] is False for k in ("actual_attached_file_verified","prior_experiment_target_identity_verified",
                "future_physical_allocation_verified","joint_resource_admission","sustained_io_verified",
                "live_transfer_authorized")) and all(type(a[k]) is int and a[k]==0 for k in
                ("ready_trials_verified","vhd_content_read_bytes","gpu_startup_count","evaluation_posts")))
    return {"observation":a,"native_vram_deficit_mib":None if free is None else max(0,5120-free),
            "host_endpoint_min_mib":None if before is None or after is None else min(before,after),
            "guest_resource_missing":True,"current_registered_file_allocation_only":True,
            "native_gpu_identity_bound_to_prior_experiment":False,
            "experiment_target_mapping_verified":False,"future_physical_allocation_verified":False}


def _necessary_missing_subset(graph):
    """Lower bound for the exact-name missing subset, not a separate plan.

    These files are part of the original 44-object plan. No new layout or
    source alias receives credit. This is necessary work, not loader closure.
    """
    names=graph["missing_exact_names"]
    require(len(names)==len(set(names))==6 and graph["missing_edge_count"]==9)
    missing=[n for k,n in graph["nodes"].items() if k.startswith("edge:") and n["policy"]=="EXACT-LOCAL-ABSENT-NO-FALLBACK"]
    require(len(missing)==9 and {n["candidate_provider"] for n in missing}==set(names)
            and all(n["selected_provider"] is None and n["satisfied"] is False for n in missing))
    files=[graph["nodes"]["copy:"+n] for n in names]
    require(all(n["satisfied"] is False and type(n["pin"]["bytes"]) is int and n["pin"]["bytes"]>0 for n in files))
    payload=sum(n["pin"]["bytes"] for n in files)
    chunks=sum((n["pin"]["bytes"]+schedule.UNIT-1)//schedule.UNIT for n in files)
    calls=sum((n["chunks"]+schedule.UNITS-1)//schedule.UNITS for n in files)
    require(chunks==sum(n["chunks"] for n in files) and
            4*payload==sum(n["logical_bytes"] for n in files))
    return {"exact_names":len(names),"affected_edges":len(missing),"payload_bytes":payload,
            "copy_readback_and_whole_logical_io_bytes":6*payload,"chunks":chunks,
            "copy_calls":calls,"whole_hash_calls":calls,
            "included_in_fixed_44_not_additive":True,"actual_provider_verified":False,
            "actual_relocation_verified":False,"runtime_credit_bytes":0}


def assess(e,parent_raw=None):
    require(e["schema"]=="E1-ALLOCATION-FINITE-DESIGN-OBSERVATION/1" and e["parent_main"]==PARENT
            and e["prior_public_observation_sha256"]==prior.PIN
            and all(type(e[k]) is int and e[k]==0 for k in ("gpu_startup_count","evaluation_posts"))
            and e["targeted_tests"]=={"allocation":5,"finite_schedule":3,"identifiability":5})
    a=_allocation(e["allocation_point"])
    _record(e["allocation_point"],e["allocation_cli"],0,canonical=True)
    b=schedule.evaluate()
    _record(b,e["finite_schedule_cli"],2)
    c=science.evaluate(parent_raw)
    _record(c,e["identifiability_cli"],0)
    old=prior.evaluate()
    graph=old["critical_path"]
    v10=prior.previous.prior.read_pin("local_information_gpu_e1_progress_v10.json",prior.critical.PINS["progress_v10"])["admission"]
    d=v10["dependencies"]
    legacy=v10["legacy_symbol_observation"]
    require(d["direct_symbol_matches"]==3771 and d["direct_symbol_missing"]==173
            and d["direct_symbol_credit_added"]==0 and d["edge_count"]==114
            and d["version_labels_bound"]==413 and legacy["strong_missing"]==171
            and legacy["weak_missing"]==2 and legacy["direct_symbol_gate_unchanged"] is True)
    require(old["status"]==graph["status"]==b["status"]=="BLOCKED"
            and old["offline_blockers"]==prior.previous.prior.BLOCKERS
            and old["blockers_removed"]==0 and len(old["offline_blockers"])==6
            and b["base_logical_payload_io_bytes"]==graph["base_logical_bytes"]==19672008960
            and b["object_count"]==graph["object_count"]==44 and b["chunks"]==graph["base_chunks"]==3147
            and graph["direct_missing"]==173 and graph["rela_unique"]==22 and graph["missing_edge_count"]==9
            and sum(n.get("version_labels",0) for k,n in graph["nodes"].items() if k.startswith("edge:"))==413
            and all(n["satisfied"] is False for n in graph["nodes"].values())
            and b["metadata_gap_bytes"]==old["gguf_metadata_gap"]["metadata_bytes_beyond_confirmed_prefix"]==688310
            and old["production_restart_verified"] is False and b["actual_external_trust_root_verified"] is False
            and b["actual_total_elapsed_upper_bound_seconds"] is None and b["actual_total_io_upper_bound_bytes"] is None
            and b["production_executor_implemented"] is False and b["live_transfer_authorized"] is False
            and c["status"]=="OFFLINE-DESIGN-ONLY" and c["fixed_wire_hashes_verified"]==180
            and c["actual_model_measurements"]==0 and c["actual_observed_cost"] is None
            and c["frontier_status"]=="INCOMPLETE" and c["descriptive_front"] is None and c["fidelity_constrained_front"] is None
            and c["candidate_language_changed"] is False and c["independent_cvl4_verified"] is False
            and all(x["gpu_startup_count"]==x["evaluation_posts"]==0 for x in (old,b,c)))
    return {"schema":"E1-ALLOCATION-FINITE-DESIGN-ADMISSION/1","status":"BLOCKED",
            "prior_observation_sha256":prior.PIN,"fixed_bridge_binding_sha256":old["fixed_bridge_binding_sha256"],
            "placement_plan":old["placement_plan"],"gguf_metadata_gap":old["gguf_metadata_gap"],
            "new_allocation_point":a,"conditional_finite_schedule":b,
            "necessary_missing_name_subset":_necessary_missing_subset(graph),
            "scientific_design":c,"fixed_180_contract_unchanged":True,
            "full_v050_plan_serialization_verified_by_new_module":False,
            "offline_blockers":old["offline_blockers"],"blockers_removed":0,
            "direct_symbol_matches":d["direct_symbol_matches"],
            "direct_symbol_obligations":d["direct_symbol_matches"]+d["direct_symbol_missing"],
            "legacy_candidates":legacy["strong_missing"]+legacy["weak_missing"],
            "root_dependency_edges":114,"version_labels":413,"rela_unique":22,
            "actual_loader_verified":False,"actual_cuda_abi_verified":False,
            "actual_context_equivalence":None,"joint_resource_admission":False,
            "sustained_io_verified":False,"ready_trials_verified":0,
            "required_separate_approvals":old["required_separate_approvals"],
            "live_transfer_authorized":False,"startup_authorized":False,"evaluation_posts_authorized":False,
            "new_payload_read_bytes":0,"new_payload_write_bytes":0,"runtime_placement_credit":0,
            "gpu_startup_count":0,"evaluation_posts":0,"actual_observed_cost":None,
            "frontier_status":"INCOMPLETE","descriptive_front":None,"fidelity_constrained_front":None,
            "candidate_language_changed":False,"formal_scientific_acceptance_changed":False}


def evaluate(parent_raw=None):
    e=prior.previous.prior.read_pin("local_information_gpu_e1_allocation_observation_v14.json",PIN)
    result=assess(e,parent_raw)
    result["observation_sha256"]=PIN
    pub.privacy_scan("critical-admission.json",pub.encoded(result))
    return result


if __name__=="__main__":
    try:
        require(sys.argv[1:] in (["inspect"],["inspect","--parent-stdin"]))
        raw=pub.encoded(evaluate(sys.stdin.buffer.read(science.CAP+1) if len(sys.argv)==3 else None))
    except (OSError,ValueError,TypeError,KeyError):
        raw=pub.encoded({"schema":"E1-ALLOCATION-FINITE-DESIGN-FAILURE/1","status":"BLOCKED",
                         "live_transfer_authorized":False,"startup_authorized":False,
                         "evaluation_posts_authorized":False,"gpu_startup_count":0,"evaluation_posts":0})
    sys.stdout.buffer.write(raw)
    raise SystemExit(2)
