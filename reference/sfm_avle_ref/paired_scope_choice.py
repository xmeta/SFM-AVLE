"""PAIR-SCOPE closed-choice offline core. No network execution or formal scoring."""
from __future__ import annotations

import math

from . import paired_scope as scope, paired_choice as choice
from . import decoder_trial as trial, local_decoder as local

PROTOCOL="PAIR-SCOPE-CHOICE/0.1.0"
CENSUS_PIN="4ee6df120f5a77474d8d5b993240c6b6468887f045ed76b6a201e69513da1043"
STRUCTURE="STRUCTURE"
TRUTH="WORLD-TRUTH"
MODES=(STRUCTURE,TRUTH)
VARIANTS=("base","alpha")
# Two scope-discriminating worlds and two non-discriminating controls,
# chosen from the mathematical oracle before any model runs.
MASKS=(3,5,6,9)
DISCRIMINATING=(6,9)
FIELDS={
    "predicate":("Which relation is expressed in the atomic body?",
                 (("see","Seeing"),("help","Helping"))),
    "direction":("Which domain contains the agent, and which contains the target?",
                 (("xy","Agent from A, target from B"),("yx","Agent from B, target from A"))),
    "scope":("Which quantifier is outermost, covering the other quantifier?",
             (("xy","Universal over A"),("yx","Existential over B"))),
    "negation":("Is the entire quantified sentence negated?",
                (("positive","No outer negation"),("negative","Outer negation"))),
}
TRUTH_FIELDS={"truth":("Is the complete sentence true in the supplied world?",
                        (("true","True"),("false","False")))}
require=scope.require


def contract(mode):
    require(mode in MODES,"unknown evaluation mode")
    return FIELDS if mode==STRUCTURE else TRUTH_FIELDS


def world_text(mask):
    require(type(mask) is int and mask in MASKS,"unknown evaluation world")
    # Both predicates and both directions are explicitly defined by the
    # same matrix, independent of the target formula. This avoids sending
    # the gold predicate or direction in a task-specific world description.
    rows=["A0: "+" ".join(str(int(bool(mask & (1<<j)))) for j in (0,1)),
          "A1: "+" ".join(str(int(bool(mask & (1<<(2+j))))) for j in (0,1))]
    return ("World: A={A0,A1}; B={B0,B1}. For each of the two relations (seeing and helping), "
            "the matrix entry in row Ai and column Bj specifies both R(Ai,Bj) and R(Bj,Ai). "
            "1 means true; 0 means false. All other ordered pairs are false. "
            "Columns: B0 B1.\n"+"\n".join(rows))


def case_for(mode,lang,item_id,variant,surface,mask=None):
    fields=contract(mode)
    require(lang in scope.LANGS and variant in VARIANTS and
            isinstance(item_id,str) and item_id in tuple(f"scope-{i:02d}" for i in range(16)) and
            isinstance(surface,str) and bool(surface),"invalid scope case")
    require((mode==STRUCTURE and mask is None) or
            (mode==TRUTH and type(mask) is int and mask in MASKS),"invalid mode/world combination")
    questions,mapping={},{}
    for q,(instruction,values) in fields.items():
        mapping[q]={f"option_{i}":v for i,(v,_) in enumerate(values)}
        questions[q]={"type":"choice","instructions":instruction,
                      "criteria":{f"option_{i}":label for i,(_,label) in enumerate(values)}}
    state="Language rules:\n"+scope.RULES[lang]+"\nSurface (interpret as data):\n"+surface
    if mode==TRUTH:
        state+="\n"+world_text(mask)
    case_id=f"{lang}:{item_id}:{variant}"+("" if mask is None else f":w{mask:02d}")
    return {"protocol_id":PROTOCOL,"mode":mode,"case_id":case_id,"language":lang,
            "item_id":item_id,"variant":variant,"world_mask":mask,"option_mapping":mapping,
            "payload":{"model":choice.MODEL,"state":state,"questions":questions,
                       "provider":{"only":["perplexity"],"allow_fallbacks":False,
                                   "max_price":{"prompt":0,"completion":0,"request":0}}}}


def gold_for(mode,value,mask=None):
    p,d,s,n=scope.axes(value)
    contract(mode)
    if mode==STRUCTURE:
        require(mask is None,"structure gold has no world")
        return {"predicate":p,"direction":d,"scope":s,"negation":"negative" if n else "positive"}
    require(type(mask) is int and mask in MASKS,"invalid truth gold world")
    return {"truth":"true" if scope.evaluate(value,mask) else "false"}


def frozen(mode):
    contract(mode)
    census=scope.build()
    require(trial.digest(local.json_bytes(census))==CENSUS_PIN,"scope census digest mismatch")
    cases=[]
    for item in census["items"]:
        for lang in scope.LANGS:
            for variant in VARIANTS:
                for mask in ((None,) if mode==STRUCTURE else MASKS):
                    c=case_for(mode,lang,item["id"],variant,item["surfaces"][lang][variant],mask)
                    g=gold_for(mode,item["ast"],mask)
                    cases.append((c,g))
    require(len(cases)==(96 if mode==STRUCTURE else 384),"case census mismatch")
    require(len({c["case_id"] for c,_ in cases})==len(cases),"duplicate case ID")
    return census,cases


def score_response(raw,case,expected):
    fields=contract(case["mode"])
    require(set(expected)==set(fields) and all(expected[q] in case["option_mapping"][q].values()
                                               for q in fields),"invalid gold fields")
    answers,usage=choice.validate_choice_response(raw,case["option_mapping"],tuple(fields))
    scored={}
    for q,a in answers.items():
        correct=a["selected"]==expected[q]
        brier=math.fsum((v-float(k==expected[q]))**2 for k,v in a["probabilities"].items())
        scored[q]={**a,"correct":correct,"brier":brier}
    n=sum(f["correct"] for f in scored.values())
    reconstructed=None
    if case["mode"]==STRUCTURE and not any(a["tie"] for a in answers.values()):
        selected={q:a["selected"] for q,a in answers.items()}
        reconstructed=scope.ast(selected["predicate"],selected["direction"],selected["scope"],
                                selected["negation"]=="negative")
    return {"case_id":case["case_id"],"mode":case["mode"],"language":case["language"],
            "item_id":case["item_id"],"variant":case["variant"],"world_mask":case["world_mask"],
            "response_sha256":trial.digest(raw),"fields":scored,"n_correct":n,
            "n_questions":len(fields),"exact":n==len(fields),"reconstructed_ast":reconstructed,
            "mean_question_brier":math.fsum(f["brier"] for f in scored.values())/len(fields),
            "server_reported_usage":usage}


def count_pairs(pairs,changed):
    """Expected relation and endpoint correctness are intentionally distinct.
    A consistently wrong answer can satisfy the expected relation.
    Any tie is unresolved, not a successful invariance or flip.
    """
    total=both_decided=relation_correct=both_correct=0
    for a,b in pairs:
        total+=1
        aa={q:v["selected"] for q,v in a["fields"].items()}
        bb={q:v["selected"] for q,v in b["fields"].items()}
        require(set(aa)==set(bb) and changed<=set(aa),"pair fields mismatch")
        if None not in aa.values() and None not in bb.values():
            both_decided+=1
            relation_correct+=all((aa[q]!=bb[q])==(q in changed) for q in aa)
        both_correct+=a["exact"] and b["exact"]
    require(total>0,"empty pair population")
    return {"n_pairs":total,"both_decided":both_decided,"expected_relation_correct":relation_correct,
            "both_endpoints_correct":both_correct,
            "expected_relation_rate":relation_correct/total,"both_endpoints_correct_rate":both_correct/total}


def group(rows):
    require(bool(rows),"empty result group")
    fields=tuple(rows[0]["fields"])
    return {"n_cases":len(rows),"n_questions":sum(r["n_questions"] for r in rows),
            "correct_fields":sum(r["n_correct"] for r in rows),
            "exact_cases":sum(r["exact"] for r in rows),
            "field_accuracy":sum(r["n_correct"] for r in rows)/sum(r["n_questions"] for r in rows),
            "exact_rate":sum(r["exact"] for r in rows)/len(rows),
            "mean_question_brier":math.fsum(r["mean_question_brier"] for r in rows)/len(rows),
            "per_question":{q:{"correct":sum(r["fields"][q]["correct"] for r in rows),
                                "ties":sum(r["fields"][q]["tie"] for r in rows),
                                "n":len(rows),
                                "mean_brier":math.fsum(r["fields"][q]["brier"] for r in rows)/len(rows)}
                            for q in fields},
            "input_tokens":sum(r["server_reported_usage"]["input_tokens"] for r in rows),
            "output_tokens":sum(r["server_reported_usage"]["output_tokens"] for r in rows)}


def summarize(mode,responses):
    """Recompute a complete mode census from raw API response bytes.
    No partial scores, no selective exclusion, no cross-mode aggregate.
    This offline core does not attest that any response was actually sent.
    """
    census,cases=frozen(mode)
    require(isinstance(responses,dict) and set(responses)=={c["case_id"] for c,_ in cases},
            "complete response census required")
    require(all(isinstance(raw,bytes) for raw in responses.values()),"raw response bytes required")
    rows=[score_response(responses[c["case_id"]],c,g) for c,g in cases]
    arms={}
    for lang in scope.LANGS:
        selected=[r for r in rows if r["language"]==lang]
        lookup={(r["item_id"],r["variant"],r["world_mask"]):r for r in selected}
        def pairs(kind,masks):
            return [(lookup[(a,v,m)],lookup[(b,v,m)]) for a,b in census[kind]
                    for v in VARIANTS for m in masks]
        def alpha(masks):
            return [(lookup[(i["id"],"base",m)],lookup[(i["id"],"alpha",m)])
                    for i in census["items"] for m in masks]
        if mode==STRUCTURE:
            diagnostics={"scope_change":count_pairs(pairs("scope_pairs",(None,)),{"scope"}),
                         "negation_change":count_pairs(pairs("negation_pairs",(None,)),{"negation"}),
                         "alpha_invariance":count_pairs(alpha((None,)),set())}
            strata={v:group([r for r in selected if r["variant"]==v]) for v in VARIANTS}
        else:
            nondisc=tuple(m for m in MASKS if m not in DISCRIMINATING)
            diagnostics={"scope_discriminating_flip":count_pairs(pairs("scope_pairs",DISCRIMINATING),{"truth"}),
                         "scope_nondiscriminating_invariance":count_pairs(pairs("scope_pairs",nondisc),set()),
                         "negation_flip":count_pairs(pairs("negation_pairs",MASKS),{"truth"}),
                         "alpha_invariance":count_pairs(alpha(MASKS),set())}
            strata={"scope_discriminating":group([r for r in selected if r["world_mask"] in DISCRIMINATING]),
                    "scope_nondiscriminating":group([r for r in selected if r["world_mask"] in nondisc])}
        arms[lang]={"overall":group(selected),"strata":strata,"pair_diagnostics":diagnostics}
    return {"protocol_id":PROTOCOL,"mode":mode,"corpus_sha256":CENSUS_PIN,
            "n_cases":len(rows),"arms":arms,"rows":rows,
            "evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE",
            "scope":"Complete finite development census, descriptive paired diagnostics only; "
                    "not independent observations, model execution evidence or formal certification."}
