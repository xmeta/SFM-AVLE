"""Frozen descriptive scoring for the public short-answer pilot."""
from .local_world_pilot import nondominated, require

CONTRACT = {
    "role":"PUBLIC-DEVELOPMENT-DISCRIMINATION",
    "target_use":"Controlled two-person domains and instruction-only local model; transport to applied use WITHHELD",
    "split":"scope-00 previously presented, scope-15 previously not presented in local pilots but public census; no independent holdout, training or novel primitive",
    "primary":"All nine arms: identical two single decode items and four single world cells for scope-00, strict free responses only. Anchor controls excluded from primary front.",
    "controls":"en, ast, scope-2 fixed before observations. Matched short batches (8 decode letters, 4 truth letters), permuted world batch, grammar-constrained single decode/world and grammar-constrained batch decode/world. Grammar admits every response of the prescribed length and alphabet. Single world sees one table, batch sees four; batching is not a pure output-length intervention. Mode/order/cache effects not fully controlled.",
    "format":"Exact ASCII A/B or T/F length and stop; no repair, whitespace trimming, truncation or imputation. Bad format is observed zero credit, transport/envelope failure is missing and stops run.",
    "statistics":"Descriptive counts only, no independent sample, p-value, equivalence, causal or generalized superiority claim. Fixed-letter baselines on balanced primary data: 4/8 decode and 2/4 world. Alternation, world pair relations and both-endpoint accuracy are separate diagnostics.",
    "fidelity":"For all six primary requests per arm, observed + strict format + 8/8 attributes and 4/4 world judgments. Front only if all 54 primary responses observed with valid usage; costs are surface bytes, full wire bytes and server total tokens (minimize). Descriptive front among all-format-valid arms additionally maximizes decode and world accuracy separately.",
    "reuse":"Hypothetical byte accounting only, N=1,10,100 primary episodes: N*wire - N*sum(rule_bytes) + sum(one rule per task). Rules repeated identically within task. Free reference, no lookup, cache, JSON escaping or learned memory overhead; not measured successful reuse or learning.",
    "stopping":"75 sequential POST maximum, no retry, first transport/envelope/deadline failure stops; observed format failures do not stop. Record missing suffix; never infer missing decisions.",
    "limitations":"Single model and CPU; one run; only one structure for world inference; public development. No independent scientific replication, CVL/CLQI/certification effect, human, speech, acquisition curve or generalization."
}

def _complete(rs):
    return all(r["status"]=="OBSERVED" for r in rs)

def _valid(rs):
    return _complete(rs) and all(r["format_valid"] for r in rs)

def _indexed(rs, task):
    width=4 if task=="decode" else 1
    values={}
    for r in rs:
        decisions=r.get("decisions")
        for j, idx in enumerate(r["cell_indices"]):
            require(idx not in values,"overlapping cells")
            values[idx]=None if not r.get("format_valid") else tuple(decisions[j*width:(j+1)*width])
    return values

def _score_map(values, cells):
    return {idx:None if val is None else sum(a==b for a,b in zip(val,cells[idx]["gold"],strict=True)) for idx,val in values.items()}

def _pattern(values, order):
    if any(values.get(i) is None for i in order):
        return None
    return "".join("".join(values[i]) for i in order)

def _alternating(s):
    return None if s is None else all(a!=b for a,b in zip(s,s[1:]))

def _pair_summary(values, pairs):
    out=[]
    for p in pairs:
        i,j=p["positions"]
        a,b=values.get(i),values.get(j)
        observed=a is not None and b is not None
        pred=a[0]+b[0] if observed else None
        out.append({"positions":[i,j],"gold":p["pattern"],"prediction":pred,
                    "both_correct":pred==p["pattern"] if observed else None,
                    "relation_correct":(pred[0]!=pred[1])==(p["pattern"][0]!=p["pattern"][1]) if observed else None})
    return out

def summarize(rows,plan):
    require(len(rows)==len(plan["requests"])==75,"request census")
    arms=list(dict.fromkeys(r["arm"] for r in rows))
    require(len(arms)==9,"arm census")
    primary=[]; controls=[]
    for arm in arms:
        rr=[r for r in rows if r["arm"]==arm]
        base=[r for r in rr if r["mode"]=="single" and r["constraint"]=="free"]
        d=[r for r in base if r["task"]=="decode"]
        w=[r for r in base if r["task"]=="world"]
        require(len(d)==2 and len(w)==4,"primary census")
        dv,wv=_indexed(d,"decode"),_indexed(w,"world")
        require(set(dv)==set(range(2)) and set(wv)==set(range(4)),"cell census")
        ds,ws=_score_map(dv,plan["decode_cells"]),_score_map(wv,plan["world_cells"])
        dc=sum(r["correct"] for r in d) if _complete(d) else None
        wc=sum(r["correct"] for r in w) if _complete(w) else None
        valid=_valid(base)
        obs=_complete(base)
        usage=obs and all(r["server_reported_usage"] is not None for r in base)
        surface=sum(r["surface_utf8_bytes"] for r in base)
        rule=sum(r["rule_utf8_bytes"] for r in base)
        wire=sum(r["wire_utf8_bytes"] for r in base)
        require(len({r["rule_utf8_bytes"] for r in d})==len({r["rule_utf8_bytes"] for r in w})==1,"rule accounting")
        rule_once=d[0]["rule_utf8_bytes"]+w[0]["rule_utf8_bytes"]
        pairs=_pair_summary(wv,plan["world_pairs"])
        wo=[i for r in w for i in r["cell_indices"]]
        pat=_pattern(wv,wo)
        a={"arm":arm,"observed_requests":sum(r["status"]=="OBSERVED" for r in base),
            "valid_decode_requests":sum(r.get("format_valid") is True for r in d),
            "valid_world_requests":sum(r.get("format_valid") is True for r in w),
            "decode_correct":dc,"world_correct":wc,
            "attribute_correct":{k:sum(r["attribute_correct"][k] for r in d) for k in ("predicate","direction","scope","negation")} if _complete(d) else None,
            "structure_correct":sum(r["structure_correct"] for r in d) if _complete(d) else None,
            "decode_cell_correct":ds,"world_cell_correct":ws,
            "world_pairs":pairs,"world_prediction_in_order":pat,"world_alternating":_alternating(pat),
            "world_constant":len(set(pat))==1 if pat else None,
            "world_flip_both_correct":sum(p["both_correct"] is True for p in pairs if p["gold"][0]!=p["gold"][1]) if _complete(w) else None,
            "world_nonflip_both_correct":sum(p["both_correct"] is True for p in pairs if p["gold"][0]==p["gold"][1]) if _complete(w) else None,
            "world_flip_relation_correct":sum(p["relation_correct"] is True for p in pairs if p["gold"][0]!=p["gold"][1]) if _complete(w) else None,
            "world_nonflip_relation_correct":sum(p["relation_correct"] is True for p in pairs if p["gold"][0]==p["gold"][1]) if _complete(w) else None,
            "surface_utf8_bytes":surface,"rule_utf8_bytes":rule,"wire_utf8_bytes":wire,
            "total_tokens":sum(r["server_reported_usage"]["total_tokens"] for r in base) if usage else None,
            "planned_reuse":[{"episodes":n,"repeat_wire":n*wire,"rule_once_per_task":n*(wire-rule)+rule_once} for n in (1,10,100)],
            "all_observed":obs,"all_format_valid":valid if obs else None,
            "fidelity_qualified":valid and dc==8 and wc==4 if obs else None}
        # Cross only for scope-00, not a causal identification.
        di=next(i for i,c in enumerate(plan["decode_cells"]) if plan["items"][c["item_index"]]["item_id"]=="scope-00")
        a["scope00_decode_world_cross"]={"decode_complete":ds[di]==4,"all_world_correct":wc==4} if valid else None
        primary.append(a)
        for r in rr:
            if r in base:
                continue
            task=r["task"]; cells=plan["decode_cells" if task=="decode" else "world_cells"]
            source=dv if task=="decode" else wv
            target=_indexed([r],task)
            indices=r["cell_indices"]
            common=[i for i in indices if source[i] is not None and target[i] is not None]
            single_rows=[q for q in base if q["task"]==task and q["cell_indices"][0] in indices]
            base_observed=_complete(single_rows)
            pred=_pattern(target,indices)
            row={"arm":arm,"sequence":r["sequence"],"task":task,"mode":r["mode"],"constraint":r["constraint"],
                 "indices":indices,"observed":r["status"]=="OBSERVED","format_valid":r.get("format_valid"),
                 "correct":r["correct"],"denominator":r["decision_denominator"],
                 "matched_free_single_correct":sum(q["correct"] for q in single_rows) if base_observed else None,
                 "matched_free_single_valid":sum(q.get("format_valid") is True for q in single_rows),
                 "matched_free_single_observed":sum(q["status"]=="OBSERVED" for q in single_rows),
                 "matched_cells_both_valid":len(common),
                 "matched_cell_agreement":sum(source[i]==target[i] for i in common),
                 "answer_in_presentation_order":pred,
                 "alternating":_alternating(pred) if task=="world" and len(indices)>1 else None,
                 "wire_utf8_bytes":r["wire_utf8_bytes"],
                 "total_tokens":r["server_reported_usage"]["total_tokens"] if r.get("server_reported_usage") else None}
            if r["constraint"]=="grammar" and r["mode"]=="batch":
                q=next(q for q in rr if q["task"]==task and q["mode"]=="batch" and q["constraint"]=="free")
                qv=_indexed([q],task)
                both=[i for i in indices if qv[i] is not None and target[i] is not None]
                row["matched_free_batch"]={"sequence":q["sequence"],"correct":q["correct"],"format_valid":q.get("format_valid"),
                                           "both_valid_cells":len(both),"cell_agreement":sum(qv[i]==target[i] for i in both)}
            if r["mode"]=="batch-permuted":
                q=next(q for q in rr if q["task"]==task and q["mode"]=="batch" and q["constraint"]=="free")
                qv=_indexed([q],task)
                both=[i for i in indices if qv[i] is not None and target[i] is not None]
                row["matched_original_order"]={"sequence":q["sequence"],"correct":q["correct"],"format_valid":q.get("format_valid"),
                                                "both_valid_cells":len(both),"cell_agreement":sum(qv[i]==target[i] for i in both),
                                                "same_raw_position_string":pred==_pattern(qv,q["cell_indices"]) if pred is not None and q.get("format_valid") else None}
            controls.append(row)
    require(len(controls)==21,"control census")
    complete=all(a["all_observed"] and a["total_tokens"] is not None for a in primary)
    feasible=[a for a in primary if a["fidelity_qualified"]]
    eligible=[a for a in primary if a["all_format_valid"]]
    costs=(("surface_utf8_bytes",1),("wire_utf8_bytes",1),("total_tokens",1))
    return {"contract":CONTRACT,"primary":primary,"controls":controls,
            "frontier_status":"INCOMPLETE" if not complete else "COMPUTED" if feasible else "NO-FEASIBLE-ARM",
            "fidelity_constrained_front":nondominated(feasible,costs) if complete else None,
            "descriptive_front":nondominated(eligible,(("decode_correct",-1),("world_correct",-1))+costs) if complete else None,
            "distinct_primary_world_strings":len({a["world_prediction_in_order"] for a in primary if a["world_prediction_in_order"] is not None}),
            "complete_primary_world_strings":sum(a["world_prediction_in_order"] is not None for a in primary)}
