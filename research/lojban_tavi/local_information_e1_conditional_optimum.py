"""Minimax clean-restart ordering and a stronger public-panel negative control.

No production data read or execution. Both results are conditional on fixed
public inputs, not new model observations or production authorizations.
"""
import sys
from . import local_information_gpu_finite_schedule as schedule
from . import local_information_e1_identifiability as design
from . import local_information_gpu_durable_admission as admission
from . import local_information_publication as pub

SOURCE_PINS={
    "local_information_e1_identifiability.py":"d96034a16956b28905b6547856cce8b35ca1dd4cb42a6ac23e007377700fee50",
    "local_information_gpu_finite_schedule.py":"95d8b107cffd0b1e9b2a1d45f27fee717ea54d5d0c57cde53334daccc7381cfc",
    "local_information_analysis.py":"ccc821e80c7187b7fa79ec4758f650ccfcce9962a6af0fc97042ea554c0fcb6c",
    "local_axis_analysis.py":"8429462d495203beefb7c0e54466cbb0dd562cdf50cf78ef57da5248af93899f",
}
BLOCK=schedule.UNIT*schedule.UNITS
require=design._require
V14_PIN="b48bda2f05b48b430699c214adad6f2aeac28e552ad30632ef9f923ba145abe7"
V10_PIN="22f8a28f8ddc5d0664791f95ce75849745c296576019afc1574ba756f55aa496"


def _tail(n):
    require(type(n) is int and 0<n<=2104932768)
    return (n-1)//BLOCK


def optimize(sizes):
    """For serial file-complete orders, minimize both restart ceilings.

    A job of size n has volatile tail BLOCK*floor((n-1)/BLOCK).
    At its worst clean boundary, completed copy prefix C incurs 2*(C+tail).
    Sorting by decreasing tail is optimal by adjacent interchange: if
    t_i<t_j, swapping i,j cannot increase max(C_i+t_i,C_j+t_j).
    The same argument applies in batch-count units, where tail is k-1.
    The final all-copied boundary contributes the invariant total.
    """
    require(type(sizes) is list and 0<len(sizes)<=44)
    for n in sizes:
        _tail(n)
    order=sorted(range(len(sizes)),key=lambda i:(-_tail(sizes[i]),i))
    base=schedule._envelope(sizes)
    best=schedule._envelope([sizes[i] for i in order])
    # A separate closed-form check of the exhaustive boundary evaluator.
    prefix=calls=0
    byte_peak=sum(sizes)
    call_peak=sum(_tail(n)+1 for n in sizes)
    for i in order:
        n=sizes[i]; t=_tail(n)
        prefix+=n; calls+=t+1
        byte_peak=max(byte_peak,prefix+t*BLOCK)
        call_peak=max(call_peak,calls+t)
    require(best["one_clean_restart_extra_payload_io_ceiling_bytes"]==2*byte_peak
            and best["one_clean_restart_extra_calls_ceiling"]==call_peak)
    return order,base,best


def _placement():
    p=admission.read_pin("local_information_gpu_e1_progress_v9.json",schedule.PARENT_PIN)["admission"]["placement"]
    rows=p["hypothetical_new_layout_files"]
    require(len(rows)==44 and len({r["name"] for r in rows})==44
            and all(r["fresh_target_confirmed_bytes"]==0 and r["current_transfer_authorized"] is False for r in rows)
            and p["existing_backend_remaining_authorized_bytes"]==0 and p["transfer_authorized"] is False)
    sizes=[r["pin"]["bytes"] for r in rows]
    order,base,best=optimize(sizes)
    for r in (base,best):
        require(r["payload_bytes"]==3278668160 and r["base_logical_payload_io_bytes"]==19672008960
                and r["copy_calls"]==r["whole_calls"]==811 and r["acknowledged_boundaries"]==1622)
    require(sum(r["future_chunk_count"] for r in rows)==3147 and p["fresh_layout_minimum_free_bytes"]==3815539072
            and base["one_clean_restart_extra_payload_io_ceiling_bytes"]==10760028928
            and base["one_clean_restart_extra_calls_ceiling"]==1312)
    # Independent single-job lower bound, plus invariant terminal bound.
    byte_lb=2*max(sum(sizes),max(n+BLOCK*_tail(n) for n in sizes))
    call_lb=max(sum(_tail(n)+1 for n in sizes),max(2*_tail(n)+1 for n in sizes))
    require(best["one_clean_restart_extra_payload_io_ceiling_bytes"]==byte_lb
            and best["one_clean_restart_extra_calls_ceiling"]==call_lb)
    return {"fixed_plan_sha256":schedule.PARENT_PIN,"objects":44,"chunks":3147,
            "order_sha256":pub.metadata(pub.encoded([{"name":rows[i]["name"],"pin":rows[i]["pin"]} for i in order]))["sha256"],
            "serial_order_minimax_verified":True,"single_job_lower_bound_bytes":byte_lb,
            "single_job_lower_bound_calls":call_lb,"canonical_order":base,"conditional_optimal_order":best,
            "extra_payload_io_reduction_bytes":base["one_clean_restart_extra_payload_io_ceiling_bytes"]-byte_lb,
            "extra_calls_reduction":base["one_clean_restart_extra_calls_ceiling"]-call_lb,
            "dispatch_window_reduction_seconds":base["one_clean_restart_dispatch_window_ceiling_seconds"]-best["one_clean_restart_dispatch_window_ceiling_seconds"],
            "actual_external_root_verified":False,"actual_total_elapsed_upper_bound_seconds":None,
            "actual_total_io_upper_bound_bytes":None,"actual_sustained_io_verified":False,
            "production_executor_implemented":False,"production_transfer_authorized":False,
            "existing_backend_cap_remaining_bytes":0,"runtime_credit_bytes":0}


def _target(prompt):
    marker="\n\nAnswer only these targets, in this order: "
    require(type(prompt) is str and prompt.count(marker)==1)
    return prompt.split(marker)[1],"[WITHHELD]" in prompt


def _science(plan):
    # Constructed lookup trained on the public labels, not on semantics.
    # At response time it receives only the literal target suffix and the
    # presence of the fixed mask marker, never arm, assertion or world data.
    lookup={}
    for q in plan["requests"][:144]:
        k,masked=_target(q["wire"]["messages"][0]["content"])
        require(not masked and (k not in lookup or lookup[k]==q["gold"]))
        lookup[k]=q["gold"]
    require(len(lookup)==8)
    def run(flip):
        rows=[]; changed=0; errors=0
        for q in plan["requests"]:
            k,masked=_target(q["wire"]["messages"][0]["content"])
            require(masked==(q["sequence"]>=144))
            d=list(lookup[k]); alpha="AB" if set(d)<=set("AB") else "TF"
            if masked and flip:
                d[0]=alpha[1-alpha.index(d[0])]; changed+=1
            n=len(d); correct=sum(a==b for a,b in zip(d,q["gold"],strict=True))
            errors+=n-correct
            row={k:v for k,v in q.items() if k not in ("wire","gold")}
            row.update(status="OBSERVED",format_valid=True,decisions=d,correct=correct,
                       decision_denominator=n,server_reported_usage=None)
            rows.append(row)
        result=design.analysis.summarize(rows,plan)
        supported=sum(r["strong_development_evidence"] is True for r in result["strong_development_evidence"])
        require(result["frontier_status"]=="INCOMPLETE" and result["descriptive_front"] is None
                and result["fidelity_constrained_front"] is None)
        return {"supported_arms":supported,"changed_masked_decisions":changed,"total_errors":errors,
                "semantic_decisions":sum(r["decision_denominator"] for r in rows[:144]),
                "semantic_correct":sum(r["correct"] for r in rows[:144]),
                "latent_decisions":sum(r["decision_denominator"] for r in rows[144:]),
                "latent_matches":sum(r["correct"] for r in rows[144:]),
                "all_world_pair_checks_pass":all(all(x["both_correct"]==x["relation_correct"]==10
                    for x in d["world_pairs"].values()) for d in result["information_diagnostics"] if d["world_pairs"]),
                "all_order_checks_pass":all(d["order_following"] is True for d in result["information_diagnostics"])}
    baseline=run(False); adversary=run(True)
    require(baseline["supported_arms"]==0 and adversary["supported_arms"]==9
            and adversary["semantic_correct"]==adversary["semantic_decisions"]
            and adversary["changed_masked_decisions"]==adversary["total_errors"]==36
            and adversary["all_world_pair_checks_pass"] and adversary["all_order_checks_pass"])
    # Each of four masked conditions per arm must exhibit positive excess;
    # with perfect informative responses, at least one wrong latent label
    # in each distinct masked request is necessary. The construction attains it.
    return {"public_target_lookup_keys":len(lookup),"response_uses_candidate_surface":False,
            "response_uses_world_or_assertion_semantics":False,"mask_indicator_only_adaptation":True,
            "unmodified_lookup":baseline,"mask_conditioned_lookup":adversary,
            "minimum_masked_bit_changes_for_all_nine_supported_given_perfect_informative":36,
            "strong_development_evidence_identifies_general_semantic_ability":False,
            "synthetic_only":True,"actual_model_measurements":0,"actual_observed_cost":None,
            "frontier_status":"INCOMPLETE","descriptive_front":None,"fidelity_constrained_front":None}


def evaluate(parent_raw=None):
    for name,pin in SOURCE_PINS.items():
        require(design._digest(design._read(name))==pin)
    point=admission.read_pin("local_information_gpu_e1_allocation_observation_v14.json",V14_PIN)["allocation_point"]
    v10=admission.read_pin("local_information_gpu_e1_progress_v10.json",V10_PIN)["admission"]
    require(v10["status"]=="BLOCKED" and v10["offline_blockers"]==admission.BLOCKERS
            and len(v10["offline_blockers"])==6 and v10["actual_loader_verified"] is False
            and v10["startup_authorized"] is False and v10["evaluation_posts_authorized"] is False
            and v10["gpu_startup_count"]==v10["evaluation_posts"]==0
            and v10["actual_observed_cost"] is None and v10["descriptive_front"] is None
            and v10["fidelity_constrained_front"] is None and v10["frontier_status"]=="INCOMPLETE"
            and point["joint_resource_admission"] is False and point["sustained_io_verified"] is False
            and point["prior_experiment_target_identity_verified"] is False
            and point["actual_attached_file_verified"] is False and point["future_physical_allocation_verified"] is False
            and point["native_vram_free_mib"]==4264 and point["wsl_available_mib"] is None
            and point["gpu_startup_count"]==point["evaluation_posts"]==0)
    plan=design.load(parent_raw)
    r={"schema":"E1-CONDITIONAL-OPTIMUM-AND-IDENTIFICATION-LIMIT/1","status":"BLOCKED",
       "fixed_wire_count":180,"fixed_plan_sha256":design.PLAN_PIN,"source_pins":SOURCE_PINS,
       "placement":_placement(),"scientific_negative_control":_science(plan),
       "prior_v14_observation_sha256":V14_PIN,"prior_v10_progress_sha256":V10_PIN,
       "prior_native_vram_deficit_mib":5120-point["native_vram_free_mib"],
       "prior_resource_point_is_not_current_admission":True,
       "blockers_removed":0,"offline_blockers_remaining":6,"offline_blockers":v10["offline_blockers"],"actual_loader_verified":False,
       "actual_target_identity_verified":False,"joint_resource_admission":False,
       "new_payload_read_bytes":0,"new_payload_write_bytes":0,"gpu_startup_count":0,"evaluation_posts":0,
       "live_transfer_authorized":False,"startup_authorized":False,"evaluation_posts_authorized":False,
       "candidate_language_changed":False,"formal_scientific_acceptance_changed":False}
    pub.privacy_scan("conditional-optimum.json",pub.encoded(r))
    return r


if __name__=="__main__":
    try:
        require(sys.argv[1:] in ([],["--parent-stdin"]))
        raw=pub.encoded(evaluate(sys.stdin.buffer.read(design.CAP+1) if len(sys.argv)==2 else None))
    except (ValueError,OSError,KeyError,TypeError):
        raw=pub.encoded({"schema":"E1-CONDITIONAL-OPTIMUM-FAILURE/1","status":"BLOCKED",
                         "gpu_startup_count":0,"evaluation_posts":0,"live_transfer_authorized":False})
    sys.stdout.buffer.write(raw)
    raise SystemExit(2)
