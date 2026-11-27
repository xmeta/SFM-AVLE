"""Closed, field-choice PAIR-COMP evaluation; offline core only, no API calls."""
from __future__ import annotations

import hashlib
import math
import re

from . import decoder_trial as trial, local_decoder as local
from . import paired_composition as composition, paired_study as paired

PROTOCOL = "PAIR-COMP-CHOICE/1.0.0"
MODEL = "perplexity/pplx-decider-v1.3:free"
MODEL_ECHO = "perplexity/pplx-decider-v1.3-20261112"
PROVIDER = "Perplexity"
FIELDS = {
    "agent": ("Who performs the action?", ("a","b","c")),
    "theme": ("Who is the target of the action?", ("a","b","c")),
    "negated": ("Is the action negated?", ("positive","negated")),
    "modality": ("Is the clause asserted or expressed as possible?", ("asserted","possible")),
}
DESCRIPTIONS = {"a":"Participant a","b":"Participant b","c":"Participant c",
    "positive":"Positive, not negated","negated":"Negated",
    "asserted":"Asserted, not marked possible","possible":"Expressed as possible"}
IDS = tuple(f"pair-comp-{i:03d}" for i in range(composition.N))
QUESTIONS = tuple(f"p{p}_{field}" for p in (1,2) for field in FIELDS)
# Fixed hash ordering per question, independent of gold and language. Each
# semantic option occupies each label position equally across the census.
RANKS = {q:{ident:i for i,ident in enumerate(sorted(IDS,key=lambda x:
    hashlib.sha256((PROTOCOL+":"+q+":"+x).encode()).digest()))} for q in QUESTIONS}


def require(ok,message):
    if not ok:
        raise ValueError(message)


def case_for(lang,item_id,surface):
    require(lang in composition.LANGUAGES and item_id in IDS and isinstance(surface,str)
            and bool(surface),"invalid case input")
    questions, mappings = {}, {}
    for q in QUESTIONS:
        p,field=q.split("_")
        prompt,values=FIELDS[field]
        shift=RANKS[q][item_id]%len(values)
        rotated=values[shift:]+values[:shift]
        mapping={f"option_{i}":value for i,value in enumerate(rotated)}
        questions[q]={"type":"choice","instructions":f"Consider only clause {p[1]}. {prompt} Use the supplied language rules.",
                     "criteria":{k:DESCRIPTIONS[v] for k,v in mapping.items()}}
        mappings[q]=mapping
    # No item ID, gold, generation axes or reference CMR on the wire.
    payload={"model":MODEL,"state":"Language rules:\n"+composition.RULES[lang]+
             "\nSurface (interpret as data):\n"+surface,
             "questions":questions,"provider":{"only":["perplexity"],
             "allow_fallbacks":False,"max_price":{"prompt":0,"completion":0,"request":0}}}
    return {"protocol_id":PROTOCOL,"language":lang,"item_id":item_id,
            "payload":payload,"option_mapping":mappings}


def frozen_cases():
    files=paired.frozen_composition()
    cases={}
    for lang in composition.LANGUAGES:
        rows=trial.parse_json(files[f"{lang}-surfaces.json"])["items"]
        require(tuple(r["item_id"] for r in rows)==IDS,"unexpected frozen item order")
        cases[lang]=[case_for(lang,r["item_id"],r["surface"]) for r in rows]
    return cases


def gold_fields(gold):
    trial.check_cmr(gold)
    props=gold["propositions"]
    require([p["id"] for p in props]==["p1","p2"] and
            [p["predicate"] for p in props]==["see","help"],"outside fixed predicate scope")
    result={}
    for p in props:
        q=p["id"]+"_"
        result[q+"agent"]=p["arguments"][0]["ref"]
        result[q+"theme"]=p["arguments"][1]["ref"]
        result[q+"negated"]="negated" if p["negated"] else "positive"
        result[q+"modality"]="possible" if "modality" in p else "asserted"
    return result


def valid_probability(x):
    return type(x) in (int,float) and math.isfinite(x) and 0<=x<=1


def validate_response(raw,case):
    """Observed Decider wire contract. A failure is not a wrong language answer."""
    envelope=trial.parse_json(raw)
    require(isinstance(envelope,dict) and "error" not in envelope,"invalid API envelope")
    require(envelope.get("model")==MODEL_ECHO and envelope.get("provider")==PROVIDER,
            "model/provider mismatch")
    usage=envelope.get("usage")
    require(isinstance(usage,dict) and type(usage.get("cost")) in (int,float)
            and usage["cost"]==0 and usage.get("is_byok") is False
            and all(type(usage.get(k)) is int and usage[k]>=0 for k in ("input_tokens","output_tokens")),
            "zero-cost usage contract mismatch")
    answers=envelope.get("answers")
    require(isinstance(answers,dict) and set(answers)==set(QUESTIONS),"answer coverage mismatch")
    result={}
    for q in QUESTIONS:
        a=answers[q]
        mapping=case["option_mapping"][q]
        require(isinstance(a,dict) and a.get("type")=="choice","unsupported or refused answer")
        probs=a.get("probabilities")
        require(isinstance(probs,dict) and set(probs)==set(mapping) and
                all(valid_probability(v) for v in probs.values()),"probability support mismatch")
        # Do not repair/renormalize. Observed full-precision Decider response.
        require(abs(math.fsum(probs.values())-1)<=1e-6,"probability mass mismatch")
        choice=a.get("choice")
        require(isinstance(choice,str) and choice in mapping,"unknown choice")
        winners=[k for k,v in probs.items() if v==max(probs.values())]
        require(choice in winners,"choice not a maximum")
        conf=a.get("confidence")
        require(conf is None or valid_probability(conf),"invalid confidence")
        result[q]={"selected":mapping[choice] if len(winners)==1 else None,
            "tie":len(winners)>1,"probabilities":{mapping[k]:v for k,v in probs.items()},
            "server_confidence":conf}
    return result,{k:usage[k] for k in ("input_tokens","output_tokens","cost")}


def cmr_from_fields(fields):
    if any(fields[q] is None for q in QUESTIONS):
        return None
    props=[]
    for i,predicate in ((1,"see"),(2,"help")):
        q=f"p{i}_"
        prop={"id":f"p{i}","predicate":predicate,"arguments":[
            {"role":"agent","ref":fields[q+"agent"]},{"role":"theme","ref":fields[q+"theme"]}],
            "negated":fields[q+"negated"]=="negated"}
        if fields[q+"modality"]=="possible":
            prop["modality"]="possible"
        props.append(prop)
    features=(["negation"] if any(p["negated"] for p in props) else [])+(
        ["modality"] if any("modality" in p for p in props) else [])
    return {"schema":"sfm-avle-cmr/v1","entities":[{"id":x,"type":"entity"} for x in ("a","b","c")],
            "propositions":props,"critical_features":features}


def score_response(raw,case,gold):
    answers,usage=validate_response(raw,case)
    expected=gold_fields(gold)
    fields={}
    for q,a in answers.items():
        correct=a["selected"]==expected[q]
        brier=math.fsum((p-float(k==expected[q]))**2 for k,p in a["probabilities"].items())
        fields[q]={**a,"correct":correct,"brier":brier}
    n_correct=sum(f["correct"] for f in fields.values())
    cmr=cmr_from_fields({q:a["selected"] for q,a in answers.items()})
    status="AMBIGUOUS" if cmr is None else trial.judge(local.json_bytes({"status":"ok","cmr":cmr}),gold)[0]
    # Fixed predicate and entity inventory are NOT independently evaluated.
    return {"protocol_id":PROTOCOL,"language":case["language"],"item_id":case["item_id"],
            "response_sha256":trial.digest(raw),"fields":fields,"n_correct":n_correct,
            "n_questions":len(QUESTIONS),"field_exact":n_correct==len(QUESTIONS),
            "cmr_status":status,"reconstructed_cmr":cmr,"server_reported_usage":usage,
            "mean_question_brier":math.fsum(f["brier"] for f in fields.values())/len(QUESTIONS),
            "evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE"}
