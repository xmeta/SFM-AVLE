"""Fail-closed E1 execution preflight and separate generated-fixture CLI.

The real-evidence path reads pinned records and bounded ELF metadata only.
The fixture path uses internally generated files in a newly owned root.
There is no production transfer API or switch, loader execution or HTTP.
Use an external wall-clock supervisor for either mode.
"""
import argparse
from pathlib import Path
from . import local_information_gpu_completion_preflight as pre
from . import local_information_gpu_execution_dependencies as deps
from . import local_information_gpu_fixture_executor as fixture

a=pre.a
r=pre.r
V9="84895964a8ea740e8d7485cd31d7c32c6b0fc51a1959d75a9dc2940ed145c40b"
ADMISSION="b29fd101d5d7b644f0a9f8531333f1b2f55c62308116df77be05c4933102a225"


def placement_admission(placement,resources,gguf):
    """Separate actual historical observations from missing permission/proof."""
    r.require(placement["status"]=="BLOCKED" and placement["fresh_layout_confirmed_bytes"]==0
              and placement["existing_backend_remaining_authorized_bytes"]==0
              and placement["transfer_authorized"] is False and placement["future_protocol_implemented"] is False,
              "prior placement boundary")
    r.require(resources["actual_stability_verified"] is False
              and resources["physical_allocation_verified"] is False
              and resources["sustained_io_verified"] is False
              and gguf["target_metadata_verified"] is False
              and gguf["actual_context_equivalence"] is None,"prior resource/context boundary")
    return {"schema":"E1-LIVE-PLACEMENT-REFUSAL/1","status":"BLOCKED",
            "existing_backend_remaining_authorized_bytes":0,
            "existing_flat_restage_permitted":False,"alternate_target_cap_bypass_permitted":False,
            "required_payload_bytes":placement["fresh_layout_payload_bytes"],
            "required_logical_io_bytes":placement["future_total_logical_bytes"],
            "minimum_free_bytes":placement["fresh_layout_minimum_free_bytes"],
            "new_live_confirmed_bytes":0,"fixture_protocol_implemented":True,
            "live_executor_implemented":False,
            "live_transfer_authorized":False,"required_additional_conditions":[
                "separate-user-approved-new-bounded-placement-protocol-not-a-cap-bypass",
                "independent-review-of-live-executor-and-durable-restart-contract",
                "fresh-authenticated-source-and-target-root-ownership-and-census",
                "explicit-aggregate-and-per-call-logical-io-time-and-payload-budget",
                "current-ext4-and-backing-volume-capacity-and-physical-allocation",
                "sustained-io-and-resource-stability",
                "complete-independent-source-and-target-whole-sha256",
                "independent-loader-and-runtime-admission"],
            "historical_resource_deficits_mib":resources["assessment"]["deficits_mib"],
            "resource_point_reused_not_current":True,
            "current_resource_point_verified":False,
            "current_backing_capacity_verified":False,
            "vhd_physical_allocation_verified":False,"sustained_io_verified":False,
            "gguf_target_metadata_verified":False,
            "gguf_metadata_bytes_beyond_confirmed_prefix":gguf["metadata_bytes_beyond_confirmed_prefix"],
            "startup_authorized":False,"evaluation_posts":0}


def evaluate(config):
    r.require(set(config)=={"flat_admission"},"execution preflight config")
    v7,_=a.old.pinned_record(pre.HERE/"local_information_gpu_e1_progress_v7.json",pre.V7)
    v8,_=a.old.pinned_record(pre.HERE/"local_information_gpu_e1_progress_v8.json",pre.V8)
    v9,_=a.old.pinned_record(pre.HERE/"local_information_gpu_e1_progress_v9.json",V9)
    prior=v7["admission"]
    old=v9["admission"]
    r.require(v9["prior_progress_sha256"]==pre.V8 and v9["admission_sha256"]==ADMISSION
              and r.digest(r.encoded(old))==ADMISSION
              and old["prior_progress_v7_sha256"]==pre.V7 and old["prior_progress_v8_sha256"]==pre.V8
              and old["offline_blockers"]==prior["offline_blockers"]
              and old["fixed_180_contract_unchanged"] is True
              and old["binding_sha256"]==prior["binding_sha256"]
              and old["status"]=="BLOCKED" and old["gpu_startup_count"]==old["evaluation_posts"]==0
              and old["actual_observed_cost"] is None and old["frontier_status"]=="INCOMPLETE"
              and old["fidelity_constrained_front"] is None and old["descriptive_front"] is None,
              "v9 scientific boundary")
    flat_cfg=a.pinned(config["flat_admission"])
    cfg=a.pinned(flat_cfg["placement"])
    inv=a.pinned(cfg["inventory"])
    report=a.pinned(cfg["provider"])
    current=a.evaluate(cfg)
    r.require(all(prior[k]==v for k,v in current.items() if k!="schema"),"placement evidence continuity")
    legacy=pre.flat.check_legacy(a.pinned(flat_cfg["legacy"]),report,cfg["provider"]["sha256"],cfg["inventory"]["sha256"])
    r.require(legacy==prior["legacy_symbol_observation"]==old["legacy_symbol_observation"],"legacy boundary")
    spec=flat_cfg["stage"]
    root=Path(spec["root"])
    staged=pre.flat.stage.validate_stage(Path(cfg["inventory"]["path"]),cfg["inventory"]["sha256"],
                                        root,spec["report_sha256"])
    r.require(staged==prior["partial_flat"],"stage continuity")
    sr,_=a.old.pinned_record(root/"evidence/report.json",spec["report_sha256"])
    obs=deps.observe_local(inv,report,root,sr,v8,old)
    result=deps.assess(inv,report,v8,old,obs,staged["verified_names"])
    r.require(pre.flat.stage.validate_stage(Path(cfg["inventory"]["path"]),cfg["inventory"]["sha256"],
                                         root,spec["report_sha256"])==staged,"stage continuity after metadata")
    r.require(current["binding_sha256"]==old["binding_sha256"],"fixed 180 binding")
    return {"schema":"E1-EXECUTION-PREFLIGHT/1","status":"BLOCKED","prior_progress_sha256":V9,
            "prior_admission_sha256":ADMISSION,"binding_sha256":current["binding_sha256"],
            "placement_refusal":placement_admission(old["placement"],old["resources"],old["gguf_metadata_gap"]),
            "dependencies":result,"offline_blockers":list(old["offline_blockers"]),
            "prior_prefixes":current["prefixes"],"prior_partial_flat":staged,
            "legacy_symbol_observation":legacy,"prior_unversioned_rela_count":old["symbol_observation"]["rela_referenced_obligation_count"],
            "fixed_180_contract_unchanged":True,"actual_loader_verified":False,"actual_cuda_abi_verified":False,
            "actual_runtime_identity_verified":False,"actual_server_context_equivalence":None,
            "actual_stability_verified":False,"readiness_verified":False,
            "new_payload_copy_bytes":0,"new_payload_hash_bytes":0,"new_archive_payload_scan_bytes":0,
            "startup_authorized":False,"gpu_startup_count":0,"evaluation_posts_authorized":False,
            "evaluation_posts":0,"actual_observed_cost":None,"frontier_status":"INCOMPLETE",
            "fidelity_constrained_front":None,"descriptive_front":None,"candidate_language_changed":False}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest="mode",required=True)
    sub.add_parser("fixture",help="generated fixture only; no path arguments")
    real=sub.add_parser("inspect",help="read-only actual evidence preflight")
    real.add_argument("--config",type=Path,required=True)
    real.add_argument("--config-sha256",required=True)
    args=cli.parse_args()
    try:
        if args.mode=="fixture":
            result=fixture.exercise()
            result["schema"]="E1-FIXTURE-EXERCISE/1"
            code=0
        else:
            cfg,_=a.old.pinned_record(args.config,args.config_sha256)
            result=evaluate(cfg)
            result["external_config_sha256"]=args.config_sha256
            code=2
        raw=r.encoded(result)
        pre.flat.p.pub.privacy_scan("execution-preflight.json",raw)
    except (OSError,ValueError,TypeError,KeyError,ImportError) as exc:
        raw=r.encoded({"schema":"E1-EXECUTION-PREFLIGHT-FAILURE/1","status":"BLOCKED",
                       "failure_type":type(exc).__name__,"startup_authorized":False,
                       "evaluation_posts":0,"live_transfer_authorized":False})
        code=2
    print(raw.decode(),end="")
    return code


if __name__=="__main__":
    raise SystemExit(main())
