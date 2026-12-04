"""Fixed public E1 design discrimination and replay outcome separation.

Independently reconstruct the masked wires against their registered hashes.
The public label oracle is a negative-control construction, not inference.
Synthetic scores exercise existing analysis only; never publish them as data.
No runtime/model import, execution, private corpus, or network operation.
"""
from collections import Counter
from copy import deepcopy
from functools import lru_cache
import hashlib
from pathlib import Path
import random
import sys

from . import local_information_analysis as analysis
from . import local_information_publication as pub

HERE=Path(__file__).resolve().parent
PARENT_PIN="9dcbc9b35a6fa1158f669b8c409f5dfd543c2da25a4c3d9ba5302702b63ae770"
E1_PIN="ab2099682f4f338c1b45e6f110eb51f46aafc6aee5a3a11300752dc6f6dd670c"
LOCK_PIN="7005b49607259248413879fd94704f1bc60f2327fe6e25fae6653942b951c16a"
PLAN_PIN="dfda556b3153ae5b1da3b21e283f32c7005e471738d84017a21524285a88ce37"
MANIFEST_PIN="5f3173cae4385c967ed8c398bae4c5443e3226336038ca341450ad2a2ae2ca0f"
ARMS=("ast","en","ja","lojban","mini","scope-2","scope-3","scope-4","tavi")
CAP=512*1024


def _require(ok):
    if not ok:
        raise ValueError("fixed design or outcome contract mismatch")


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _fixed(raw,pin):
    _require(type(raw) is bytes and 0<len(raw)<=CAP and _digest(raw)==pin)
    obj=pub.strict_json(raw)
    _require(pub.encoded(obj)==raw)
    return obj


def _read(name):
    with (HERE/name).open("rb") as f:
        return f.read(CAP+1)


def _parent_bytes():
    return _read("local_axis_plan.json")


def _masked_wire(req):
    """Independent reconstruction checked by all registered wire digests."""
    wire=deepcopy(req["wire"])
    _require(len(wire["messages"])==1 and wire["messages"][0]["role"]=="user")
    prompt=wire["messages"][0]["content"]
    target_marker="\n\nAnswer only these targets, in this order: "
    _require(prompt.count(target_marker)==1)
    prefix,target=prompt.split(target_marker)
    if req["task"]=="decode":
        marker="\n\nAssertions and option labels:\n"
        _require(prefix.count(marker)==1)
        header,body=prefix.split(marker)
        lines=body.splitlines()
        _require(len(lines)==4 and lines[0].startswith("D1. ") and lines[2].startswith("D2. "))
        masked=header+marker+"\n".join(["D1. [WITHHELD]",lines[1],"D2. [WITHHELD]",lines[3]])
    elif req["task"]=="world":
        table_marker="\n\nWorld tables:\n"
        assertion_marker="\n\nAssertions:\n"
        _require(prefix.count(table_marker)==1 and prefix.count(assertion_marker)==1)
        header,body=prefix.split(table_marker)
        tables,assertions=body.split(assertion_marker)
        _require(bool(tables) and len(assertions.splitlines())==16)
        masked=header+table_marker+"[WITHHELD]"+assertion_marker+"\n".join(
            f"W{i}. [WITHHELD]" for i in range(1,17))
    else:
        raise ValueError("unknown task")
    wire["messages"][0]["content"]=masked+target_marker+target
    return wire


def load(parent_raw=None):
    # Verify the parent plan and every E1 wire, not the entire serialized v050
    # plan. PLAN_PIN is the declared reference jointly bound by GPU/lock pins.
    plan=_fixed(_parent_bytes() if parent_raw is None else parent_raw,PARENT_PIN)
    gpu=_fixed(_read("local_information_gpu_e1_draft.json"),E1_PIN)
    lock=_fixed(_read("local_information_draft_lock.json"),LOCK_PIN)
    _require(gpu["draft_plan_sha256"]==lock["plan"]["sha256"]==PLAN_PIN
             and lock["manifest"]["sha256"]==MANIFEST_PIN
             and gpu["runtime_ready"] is False and gpu["evaluation_posts_authorized"] is False
             and lock["formal_preregistration"] is False)
    for name,pin in (("local_axis_analysis.py",plan["analysis_sha256"]),
                     ("local_information_analysis.py",lock["source_pins"]["analysis_sha256"]),
                     ("local_information_panel.py",lock["source_pins"]["panel_sha256"])):
        _require(_digest(_read(name))==pin)
    original=plan["requests"]
    _require(len(original)==144 and [q["sequence"] for q in original]==list(range(144)))
    masks=[]
    for q in original:
        if q["mode"]!="batch":
            continue
        m=deepcopy(q)
        m["wire"]=_masked_wire(q)
        raw=pub.encoded(m["wire"])
        m.update(information="withheld",matched_sequence=q["sequence"],
                 scoring_role="latent-label-agreement",wire_sha256=_digest(raw),
                 wire_utf8_bytes=len(raw),surface_utf8_bytes=0)
        masks.append(m)
    _require(len(masks)==36)
    random.Random(2026120405).shuffle(masks)
    for seq,q in enumerate(masks,144):
        q["sequence"]=seq
    requests=original+masks
    for q in requests:
        raw=pub.encoded(q["wire"])
        _require(_digest(raw)==q["wire_sha256"] and len(raw)==q["wire_utf8_bytes"])
    _require([q["wire_sha256"] for q in requests]==gpu["wire_sha256_order"]
             and sum(q["wire_utf8_bytes"] for q in requests)==442066
             and sum(q["wire"]["max_tokens"] for q in requests)==5760
             and [q["sequence"] for q in requests]==list(range(180)))
    return {**plan,"requests":requests}


def _cell_keys(q):
    return tuple((i,a) for i in q["cell_indices"] for a in q["axis_indices"]) if q["task"]=="decode" else tuple((i,None) for i in q["cell_indices"])


def _design(plan):
    q=plan["requests"]
    primary=[r for r in q[:144] if r["mode"]=="batch" and r["constraint"]=="free"]
    _require([r["sequence"] for r in primary]==list(range(18)))
    _require(Counter(r["arm"] for r in q[:144])==dict.fromkeys(ARMS,16)
             and Counter(r["arm"] for r in q[144:])==dict.fromkeys(ARMS,4))
    # Across arms the same semantic cells are tested, not independent samples.
    keys_by_arm={a:{(r["task"],*k) for r in primary if r["arm"]==a for k in _cell_keys(r)} for a in ARMS}
    ref=keys_by_arm[ARMS[0]]
    _require(len(ref)==24 and all(v==ref for v in keys_by_arm.values()))
    axis=Counter(analysis.old.AXES[k[2]] for k in ref if k[0]=="decode")
    _require(axis==dict.fromkeys(analysis.old.AXES,2))
    # Candidate-blind, constraint-blind, information-blind public oracle:
    # memorize only the common task and ordered target identities. This is a
    # proof of non-identification by the fixed public labels, not a model.
    oracle={}
    for r in q[:144]:
        key=(r["task"],_cell_keys(r))
        if key in oracle:
            _require(oracle[key]==r["gold"])
        else:
            oracle[key]=r["gold"]
    oracle_exact=sum(oracle[(r["task"],_cell_keys(r))]==r["gold"] for r in q)
    _require(oracle_exact==180)
    # Identical position strings across complementary original/permuted orders
    # cannot exceed half; adding the masked duplicate allows two thirds.
    combined=[]
    for r in q[144:]:
        o=q[r["matched_sequence"]]
        matches=[p for p in q[:144] if p["arm"]==o["arm"] and p["task"]==o["task"]
                 and p["constraint"]==o["constraint"] and p["mode"]=="batch-permuted"]
        _require(len(matches)==1)
        p=matches[0]
        _require(len(p["gold"])==len(o["gold"]) and r["gold"]==o["gold"]
                 and all(a!=b for a,b in zip(o["gold"],p["gold"])))
        combined.append(len(o["gold"]))
    pairs=[tuple(x["indices"]) for x in plan["world_pairs"]]
    _require(len(pairs)==10 and all(len(p)==2 and p[0]!=p[1] and all(type(x) is int and 0<=x<16 for x in p) for p in pairs))
    @lru_cache(None)
    def disjoint(i,used):
        if i==len(pairs):
            return 0
        a,b=pairs[i]
        mask=(1<<a)|(1<<b)
        return max(disjoint(i+1,used),0 if used&mask else 1+disjoint(i+1,used|mask))
    # Exact rank deficiency: mask indicator equals fixed late-block indicator;
    # primary indicator equals fixed first-block indicator. No causal estimate.
    _require(all((i>=144)==(r.get("information")=="withheld") for i,r in enumerate(q)))
    n=sum(combined)
    return {"arms":len(ARMS),"primary_requests":18,"primary_decisions_across_arms":sum(len(r["gold"]) for r in primary),
            "shared_unique_primary_semantic_cells":len(ref),"primary_decode_cells_per_axis_per_arm":dict(axis),
            "primary_world_cells_per_arm":16,"public_oracle_distinct_target_keys":len(oracle),
            "public_oracle_exact_semantic_requests":144,"public_oracle_exact_masked_requests":36,
            "public_oracle_uses_candidate_surface":False,"public_oracle_is_model_observation":False,
            "position_only_original_permuted_ceiling":{"numerator":n,"denominator":2*n},
            "position_only_original_permuted_masked_ceiling":{"numerator":2*n,"denominator":3*n},
            "world_pair_relations":len(pairs),"world_pair_distinct_endpoints":len({v for p in pairs for v in p}),
            "max_vertex_disjoint_world_pairs":disjoint(0,0),"world_pairs_statistically_independent":False,
            "masked_late_indicator_design_rank":2,"masked_late_indicator_columns":3,
            "primary_early_indicator_design_rank":2,"primary_early_indicator_columns":3,
            "masked_order_effect_separately_identified":False,"independent_holdout_verified":False,
            "actual_model_semantic_identification_verified":False}


def classify_replay(plan,replay):
    """Supplement an already verified replay; this is not artifact verification."""
    _require(replay["plan_sha256"]==PLAN_PIN and replay["manifest_sha256"]==MANIFEST_PIN)
    reqs=plan["requests"]
    rows,attempts=replay["rows"],replay["attempts"]
    _require(len(reqs)==len(rows)==180 and len(attempts)<=180 and
             all(type(a["sequence"]) is int for a in attempts) and
             [a["sequence"] for a in attempts]==list(range(len(attempts))))
    categories=Counter()
    roles={"semantic-strict":Counter(),"latent-label-agreement":Counter()}
    for i,(q,r) in enumerate(zip(reqs,rows,strict=True)):
        _require(type(r["sequence"]) is int and r["sequence"]==q["sequence"]==i and
                 all(r[k]==q[k] for k in ("arm","task","mode","constraint","wire_sha256","cell_indices","axis_indices")))
        n=len(q["gold"])
        _require(type(r["decision_denominator"]) is int and r["decision_denominator"]==n)
        a=attempts[i] if i<len(attempts) else None
        masked=i>=144
        role="latent-label-agreement" if masked else "semantic-strict"
        if masked:
            _require(r["semantic_correct"] is None and "correct" not in r and r["scoring_role"]==role
                     and r["information"]=="withheld" and r["matched_sequence"]==q["matched_sequence"])
        score=r["latent_label_matches"] if masked else r["correct"]
        if a is not None:
            _require(a["wire_sha256"]==q["wire_sha256"] and a["arm"]==q["arm"] and a["task"]==q["task"])
        if a is not None and a["state"]=="OBSERVED":
            _require(r["status"]=="OBSERVED" and a["http_status"]==200 and a["failure_message"] is None
                     and a["response"] is not None
                     and type(r["format_valid"]) is bool and type(score) is int and 0<=score<=n)
            if r["format_valid"]:
                d=r["decisions"]
                _require(type(d) is list and len(d)==n and all(x in ("A","B") if q["task"]=="decode" else x in ("T","F") for x in d)
                         and score==sum(x==y for x,y in zip(d,q["gold"])))
                kind="OBSERVED-VALID"
            else:
                _require(score==0 and r["decisions"]==[None]*n)
                kind="OBSERVED-FORMAT-INVALID"
        else:
            _require(r["status"]=="MISSING" and r["format_valid"] is None and score is None and r["decisions"] is None)
            if a is None:
                kind="NOT-ATTEMPTED"
            else:
                _require(a["state"]=="FAILED" and i==len(attempts)-1 and replay["run_status"]=="STOPPED"
                         and replay["failure_stage"]=="REQUEST" and replay["failure_message"]==a["failure_message"])
                reason=a["failure_message"]
                _require(type(reason) is str and bool(reason))
                if reason=="ENVELOPE":
                    _require(a["http_status"]==200 and a["response"] is not None)
                if reason=="HTTP_STATUS":
                    _require(type(a["http_status"]) is int and a["http_status"]!=200 and a["response"] is not None)
                kind="FAILED-"+reason if reason in ("TRANSPORT","ENVELOPE","HTTP_STATUS","DEADLINE","INTERRUPTED") else "FAILED-OTHER"
        categories[kind]+=1
        roles[role][kind]+=1
    observed=categories["OBSERVED-VALID"]+categories["OBSERVED-FORMAT-INVALID"]
    _require(type(replay["observed_batches"]) is int and replay["observed_batches"]==observed and
             replay["run_status"] in ("COMPLETE","STOPPED") and
             (replay["run_status"]=="COMPLETE")== (observed==180))
    return {"categories":dict(categories),"by_scoring_role":{k:dict(v) for k,v in roles.items()},
            "observed_requests":observed,"not_observed_requests":180-observed,
            "masked_in_semantic_denominator":False,"artifact_authentication_performed":False}


def compare_replays(plan,full,public):
    omitted=public["omitted_artifacts"]
    _require(type(omitted) is list and len(set(omitted))==len(omitted) and all(pub.auxiliary(x) for x in omitted))
    pub.equivalent(full,public,omitted)
    a,b=classify_replay(plan,full),classify_replay(plan,public)
    _require(a==b)
    return a


def _synthetic_rows(plan, *, masks_correct=False, stop=None, invalid_arm=None, wrong_arm=None):
    """Generated in-memory decision rows; never actual response evidence."""
    out=[]
    for q in plan["requests"]:
        row={k:v for k,v in q.items() if k not in ("wire","gold")}
        n=len(q["gold"])
        row["decision_denominator"]=n
        masked=q["sequence"]>=144
        if stop is not None and q["sequence"]>=stop:
            row.update(status="MISSING",format_valid=None,correct=None,decisions=None,server_reported_usage=None)
        else:
            bad=q["sequence"]<18 and q["arm"]==invalid_arm
            wrong=(masked and not masks_correct) or (q["sequence"]<18 and q["arm"]==wrong_arm)
            alpha="AB" if q["task"]=="decode" else "TF"
            d=[alpha[1-alpha.index(x)] if wrong else x for x in q["gold"]]
            row.update(status="OBSERVED",format_valid=not bad,correct=0 if bad or wrong else n,
                       decisions=[None]*n if bad else d,
                       server_reported_usage={"prompt_tokens":100,"completion_tokens":1,"total_tokens":101})
        out.append(row)
    return out


def _synthetic_invariants(plan):
    empty=analysis.summarize(_synthetic_rows(plan,stop=0),plan)
    _require(empty["frontier_status"]=="INCOMPLETE" and empty["descriptive_front"] is None and empty["fidelity_constrained_front"] is None)
    a=analysis.summarize(_synthetic_rows(plan,invalid_arm="ast",wrong_arm="en"),plan)
    b=analysis.summarize(_synthetic_rows(plan,masks_correct=True,invalid_arm="ast",wrong_arm="en"),plan)
    _require(a["frontier_status"]==b["frontier_status"]=="COMPUTED" and
             a["descriptive_front"]==b["descriptive_front"] and
             a["fidelity_constrained_front"]==b["fidelity_constrained_front"] and
             "ast" not in a["descriptive_front"] and not {"ast","en"}&set(a["fidelity_constrained_front"]))
    _require(all(x["semantic_accuracy"] is None for x in a["masked_controls"]+b["masked_controls"]))
    return {"empty_front_remains_null":True,"masked_label_change_preserves_both_fronts":True,
            "format_invalid_excluded_from_both_fronts":True,"strict_semantic_error_excluded_from_constrained_front":True,
            "synthetic_only":True,"actual_observed_cost":None,"frontier_status":"INCOMPLETE",
            "descriptive_front":None,"fidelity_constrained_front":None}


def _synthetic_replay(plan,reason="TRANSPORT"):
    # Synthetic verified-report shape, not artifact replay or a real attempt.
    rows=_synthetic_rows(plan,stop=2)
    n=rows[1]["decision_denominator"]
    rows[1].update(format_valid=False,correct=0,decisions=[None]*n)
    for row in rows[144:]:
        row.update(semantic_correct=None,latent_label_matches=row.pop("correct"))
    attempts=[]
    for q in plan["requests"][:3]:
        i=q["sequence"]
        attempts.append({"sequence":i,"arm":q["arm"],"task":q["task"],"wire_sha256":q["wire_sha256"],
                         "state":"OBSERVED" if i<2 else "FAILED","failure_message":None if i<2 else reason,
                         "http_status":200 if i<2 or reason=="ENVELOPE" else 503 if reason=="HTTP_STATUS" else None,
                         "response":{"bytes":1,"sha256":"0"*64} if i<2 or reason in ("ENVELOPE","HTTP_STATUS") else None})
    return {"plan_sha256":PLAN_PIN,"manifest_sha256":MANIFEST_PIN,"rows":rows,"attempts":attempts,
            "observed_batches":2,"run_status":"STOPPED","failure_stage":"REQUEST","failure_message":reason,
            "omitted_artifacts":[],"artifact_verification":"ALL-LISTED-DIGESTS-MATCH"}


def _synthetic_replay_invariants(plan):
    for reason in ("TRANSPORT","ENVELOPE","HTTP_STATUS"):
        full=_synthetic_replay(plan,reason)
        public={**full,"omitted_artifacts":["server-local.log"],"artifact_verification":"PARTIAL-ORIGINALS-NOT-VERIFIED"}
        c=compare_replays(plan,full,public)["categories"]
        _require(c=={"OBSERVED-VALID":1,"OBSERVED-FORMAT-INVALID":1,"FAILED-"+reason:1,"NOT-ATTEMPTED":177})
    return {"synthetic_report_equivalence_scenarios":3,"observed_format_invalid_separate":True,
            "failed_transport_envelope_http_separate":True,"unattempted_suffix_separate":True,
            "actual_full_public_artifact_replay_performed":False,"artifact_authentication_performed":False}


def evaluate(parent_raw=None):
    plan=load(parent_raw)
    result={"schema":"E1-FIXED-DESIGN-IDENTIFIABILITY/1","status":"OFFLINE-DESIGN-ONLY",
            "parent_plan_sha256":PARENT_PIN,"fixed_plan_sha256":PLAN_PIN,"fixed_gpu_draft_sha256":E1_PIN,
            "fixed_wire_hashes_verified":180,"wire_bytes":442066,"completion_token_ceiling":5760,
            "design":_design(plan),"synthetic_analysis":_synthetic_invariants(plan),
            "synthetic_replay_reports":_synthetic_replay_invariants(plan),
            "actual_model_measurements":0,"actual_observed_cost":None,"frontier_status":"INCOMPLETE",
            "descriptive_front":None,"fidelity_constrained_front":None,"candidate_language_changed":False,
            "formal_preregistration":False,"independent_cvl4_verified":False,
            "gpu_startup_count":0,"evaluation_posts":0}
    pub.privacy_scan("fixed-design.json",pub.encoded(result))
    return result


if __name__=="__main__":
    try:
        _require(sys.argv[1:] in ([],["--parent-stdin"]))
        sys.stdout.buffer.write(pub.encoded(evaluate(sys.stdin.buffer.read(CAP+1) if len(sys.argv)==2 else None)))
    except (ValueError,KeyError,OSError,TypeError):
        sys.stdout.buffer.write(pub.encoded({"schema":"E1-FIXED-DESIGN-FAILURE/1","status":"BLOCKED",
                           "gpu_startup_count":0,"evaluation_posts":0}))
        raise SystemExit(2)
