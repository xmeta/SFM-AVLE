"""Offline complete-panel scoring; synthetic or retained responses, no execution attestation."""
from itertools import combinations
from . import paired_scope_world_pilot as design
from . import paired_scope_choice as choice
from . import paired_scope_plan as plan

PROTOCOL = "PAIR-SCOPE-WORLD-PILOT-SCORING/0.1.0"
require = plan.require


def baselines(value):
    """Finite census oracle controls, not measured model baselines."""
    sig = value["signatures"]
    n = len(sig)*len(value["panel"])
    majority = sum(max(s.count("true"),s.count("false")) for s in sig.values())
    axes = {}
    for axis in design.AXES:
        pairs = [p for p in value["pairs"] if p["axis"]==axis]
        flips = sum(p["expected_flip"] for p in pairs)
        # Each axis partitions the cells into disjoint two-element classes.
        # An oracle unable to distinguish the changed axis loses at least
        # one endpoint per flip. Reversing that axis loses both.
        require(2*len(pairs)==n,"axis partition mismatch")
        axes[axis]={"ignoring_axis_best_correct":n-flips,
                    "reversing_axis_correct":n-2*flips,"n_cells":n}
    true_count = sum(s.count("true") for s in sig.values())
    return {"n_cells":n,"fixed_truth_best_correct":max(true_count,n-true_count),
            "world_ignoring_formula_majority_correct":majority,
            "axis_oracles":axes}


def summarize(raw_plan,pin,responses):
    design.verify(raw_plan,pin)
    value=design.build()
    require(type(responses) is dict and set(responses)=={r["case_id"] for r in value["rows"]},
            "complete response census required")
    require(all(type(raw) is bytes for raw in responses.values()),"raw response bytes required")
    scores=[]
    for row in value["rows"]:
        case={"mode":choice.CONTRAST,"case_id":row["case_id"],
              "language":row["language"],"item_id":row["item_id"],
              "variant":row["variant"],"world_id":row["world"],
              "option_mapping":row["option_mapping"]}
        scores.append(choice.score_response(responses[row["case_id"]],case,row["gold"]))
    base=baselines(value)
    arms={}
    lookups={}
    for arm in design.ARMS:
        rows=[r for r in scores if r["language"]==arm]
        lookup={(r["item_id"],r["world_id"]):r for r in rows}
        lookups[arm]=lookup
        require(len(rows)==len(lookup)==64,"arm coverage")
        diagnostics={}
        for axis in design.AXES:
            for flip in (True,False):
                pairs=[(lookup[(p["item_ids"][0],p["world"])],
                        lookup[(p["item_ids"][1],p["world"])])
                       for p in value["pairs"] if p["axis"]==axis and p["expected_flip"]==flip]
                if pairs:
                    diagnostics[axis+("_flip" if flip else "_invariance")]=choice.count_pairs(
                        pairs,{"truth"} if flip else set())
        # Holding a formula fixed across worlds directly probes sensitivity
        # to the supplied relation table. Do not count these as new trials.
        wp={True:[],False:[]}
        signatures_correct=0
        world_constant=0
        for item,truth in value["signatures"].items():
            rr=[lookup[(item,w)] for w in value["panel"]]
            selections=[r["fields"]["truth"]["selected"] for r in rr]
            signatures_correct+=selections==truth
            world_constant+=None not in selections and len(set(selections))==1
            for a,b in combinations(range(len(truth)),2):
                wp[truth[a]!=truth[b]].append((rr[a],rr[b]))
        overall=choice.group(rows)
        ceiling=overall["exact_cases"]>=61 and all(
            diagnostics[axis+"_flip"]["both_endpoints_correct"]>=7
            for axis in ("predicate","direction","scope"))
        arms[arm]={"overall":overall,
                   "world_strata":{w:choice.group([r for r in rows if r["world_id"]==w])
                                   for w in value["panel"]},
                   "axis_pairs":diagnostics,
                   "same_formula_world_pairs":{"flip":choice.count_pairs(wp[True],{"truth"}),
                                               "invariance":choice.count_pairs(wp[False],set())},
                   "complete_truth_signatures":signatures_correct,"n_signatures":16,
                   "constant_world_response_signatures":world_constant,
                   "ceiling_near":ceiling,
                   "at_or_below_fixed_truth_baseline":overall["exact_cases"]<=base["fixed_truth_best_correct"],
                   "at_or_below_world_ignoring_baseline":overall["exact_cases"]<=base["world_ignoring_formula_majority_correct"]}
    contrasts=[]
    for a,b in combinations(design.ARMS,2):
        aa,bb=lookups[a],lookups[b]
        require(set(aa)==set(bb),"matched arm mismatch")
        counts={"both_correct":0,"a_only_correct":0,"b_only_correct":0,"neither_correct":0}
        for k in aa:
            x,y=aa[k]["exact"],bb[k]["exact"]
            counts["both_correct" if x and y else "a_only_correct" if x else
                   "b_only_correct" if y else "neither_correct"]+=1
        contrasts.append({"a":a,"b":b,"n_cells":len(aa),**counts})
    return {"protocol":PROTOCOL,"design_sha256":pin,"n_responses":len(scores),
            "n_matched_semantic_cells":64,"baselines":base,"arms":arms,
            "matched_contrasts":contrasts,"all_arms_ceiling_near":all(v["ceiling_near"] for v in arms.values()),
            "evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE",
            "execution_attestation":"NONE",
            "scope":"Finite descriptive comparisons; reused formula/world pairs are dependent."}
