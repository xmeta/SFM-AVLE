"""Nine-request no-surface control; each response scored against the same 12 golds."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone, timedelta
import http.client
import math
from pathlib import Path
import time

from . import decoder_trial as trial, local_decoder as local, paired_study as paired
from . import paired_choice as choice, openrouter_study as remote, choice_pilot as pilot

PROTOCOL="PAIR-COMP-CHOICE-NO-SURFACE/1.0.0"
PARENT_PLAN="fd419f2f23f3f112b02c41d524f2e3d3985e9f750253b2cef89225ebbc857c8c"
PARENT_SUMMARY="ca67f8af75f747dc3d7b1b6119c2add2a81709485ea0aaca5f2da99144666093"
ARCHIVE="validation/empirical/openrouter-decider-choice-pilot-001"
MISSING="[SURFACE OMITTED]"
GAP,TIMEOUT,LANGS,ITEMS=pilot.GAP,pilot.TIMEOUT,pilot.LANGS,pilot.ITEMS
MAX_REQUESTS=9
REPETITIONS=3
POLICY=dict(pilot.POLICY,max_requests=MAX_REQUESTS,
            comparison="COMPLETE-CONTROL-ONLY",repetitions_per_language=REPETITIONS,
            golds_per_response=len(ITEMS),surface_replacement=MISSING)
require=choice.require
now,parse_time,identity=pilot.now,pilot.parse_time,pilot.identity
exchange,name,capture,equal=pilot.exchange,pilot.name,pilot.capture,pilot.equal
WindowError=pilot.WindowError


def frozen():
    archive=Path(__file__).resolve().parents[2]/ARCHIVE
    parent=(archive/"or-decider-choice-pilot-001-plan.json").read_bytes()
    summary=(archive/"or-decider-choice-pilot-001.results/summary.json").read_bytes()
    require(trial.digest(parent)==PARENT_PLAN and trial.digest(summary)==PARENT_SUMMARY,
            "parent pilot pin mismatch")
    parent_plan=trial.parse_json(parent)
    original=pilot.frozen()
    require([trial.digest(w) for _,_,w in original]==
            [r["request_sha256"] for r in parent_plan["execution_order"]],"parent wire mismatch")
    gold={c["item_id"]:g for c,g,_ in original}
    require(set(gold)==set(ITEMS),"gold coverage mismatch")
    expected={i:choice.gold_fields(gold[i]) for i in ITEMS}
    for q in choice.QUESTIONS:
        values=choice.FIELDS[q.split("_")[1]][1]
        require(all(sum(v[q]==x for v in expected.values())==len(ITEMS)//len(values)
                    for x in values),"unbalanced control target")
    require(len({tuple(v[q] for q in choice.QUESTIONS) for v in expected.values()})==len(ITEMS),
            "duplicate gold vectors")
    result=[]
    for i in range(REPETITIONS):
        for lang in LANGS[i:]+LANGS[:i]:
            case=choice.case_for(lang,ITEMS[0],MISSING)
            # Local repetition identifier is not sent.
            case["item_id"]=f"repeat-{i+1}"
            wire=local.canonical_json(case["payload"]).encode("utf-8")
            result.append((case,expected,wire))
    return result


def prepare(study_id,preregistration_id):
    trial.identifier(study_id,"study_id")
    trial.identifier(preregistration_id,"preregistration_id")
    rows=frozen()
    return {"protocol_id":PROTOCOL,"choice_protocol":choice.PROTOCOL,
        "study_id":study_id,"preregistration_id":preregistration_id,
        "reference":identity(),"corpus_id":"PAIR-COMP/1.0.0","corpus_manifest_sha256":paired.COMP_PIN,
        "model":choice.MODEL,"model_echo":choice.MODEL_ECHO,"provider":choice.PROVIDER,
        "policy":POLICY,"items":list(ITEMS),"parent_plan_sha256":PARENT_PLAN,
        "parent_summary_sha256":PARENT_SUMMARY,"execution_order":[
            {"language":c["language"],"item_id":c["item_id"],"request_sha256":trial.digest(w)}
            for c,g,w in rows],
        "evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE"}


def verify(plan_path,pin):
    require(plan_path.is_file() and not plan_path.is_symlink(),"regular plan required")
    raw=plan_path.read_bytes()
    require(trial.digest(raw)==pin,"external plan pin mismatch")
    p=trial.parse_json(raw)
    require(raw==local.json_bytes(prepare(p["study_id"],p["preregistration_id"])),"plan reconstruction mismatch")
    cases=frozen()
    require([trial.digest(w) for _,_,w in cases]==[r["request_sha256"] for r in p["execution_order"]],
            "request reconstruction mismatch")
    return p,cases,raw


def score_control(body,case,expected):
    answers,usage=choice.validate_response(body,case)
    rows=[]
    for item in ITEMS:
        g=expected[item]
        fields={q:{"correct":a["selected"]==g[q],
                   "brier":math.fsum((v-float(k==g[q]))**2 for k,v in a["probabilities"].items())}
                for q,a in answers.items()}
        n=sum(v["correct"] for v in fields.values())
        rows.append({"item_id":item,"n_correct":n,"field_exact":n==len(choice.QUESTIONS),
                     "fields":fields})
    n_correct=sum(r["n_correct"] for r in rows)
    exact=sum(r["field_exact"] for r in rows)
    ties=sum(a["tie"] for a in answers.values())
    # Balanced marginal targets imply this exact count for a fixed vector.
    require(n_correct==sum(len(ITEMS)//len(a["probabilities"])
                            for a in answers.values() if not a["tie"]) and exact<=1,
            "control arithmetic invariant failed")
    return {"answers":answers,"server_reported_usage":usage,"gold_scores":rows,
            "correct_fields":n_correct,"exact_items":exact,"tied_questions":ties,
            "mean_question_brier":math.fsum(f["brier"] for r in rows for f in r["fields"].values())/
                                  (len(ITEMS)*len(choice.QUESTIONS))}


def classify(code,body,case,gold,absence=None):
    if body is None or code!=200:
        return pilot.classify(code,body,case,None,absence)
    require(absence is None and type(code) is int and len(body)<=local.MAX_HTTP_BYTES,
            "invalid retained response")
    try:
        score=score_control(body,case,gold)
    except (ValueError,TypeError,KeyError,RecursionError,OverflowError):
        return {"outcome":"RESPONSE-CONTRACT","score":None}
    return {"outcome":"SCORED","score":score}


def replay(plan,pin,cases,files):
    require("start.json" in files,"missing run start")
    start=trial.parse_json(files["start.json"])
    require(set(start)=={"plan_sha256","quota","quota_requested_at","started_at","ack_public_cloud"} and
        start["plan_sha256"]==pin and start["ack_public_cloud"] is True,"start contract mismatch")
    q=remote.quota_fields(start["quota"])
    require(equal(q,start["quota"]) and q["remaining"]>=MAX_REQUESTS,"quota contract mismatch")
    qr,st=parse_time(start["quota_requested_at"]),parse_time(start["started_at"])
    require(qr<=st<=qr+timedelta(seconds=60) and qr.date()==st.date(),"start window mismatch")
    allowed={"start.json"}
    scores={l:[] for l in LANGS}
    attempted=0
    stopped=None
    previous=None
    pending=False
    for i,(case,gold,wire) in enumerate(cases):
        m,r=name(i,"attempt"),name(i,"observation")
        if m not in files:
            break
        require(stopped is None and not pending,"attempt after stop")
        allowed.add(m)
        marker=trial.parse_json(files[m])
        require(set(marker)=={"sequence","plan_sha256","language","item_id","request_sha256","started_at"}
                and equal({k:v for k,v in marker.items() if k!="started_at"},
                {"sequence":i,"plan_sha256":pin,"language":case["language"],"item_id":case["item_id"],
                 "request_sha256":trial.digest(wire)}),"attempt binding mismatch")
        mt=parse_time(marker["started_at"])
        require(mt>=st and mt.date()==st.date() and (previous is None or mt>=previous+timedelta(seconds=GAP))
                and (i!=0 or mt<=qr+timedelta(seconds=60)),"attempt time mismatch")
        attempted+=1
        if r not in files:
            pending=True
            break
        allowed.add(r)
        obs=trial.parse_json(files[r])
        require(set(obs)=={"attempt_sha256","completed_at","elapsed_seconds","http_status","response_hex",
            "response_sha256","response_bytes","absence","outcome","score"},"observation fields mismatch")
        require(obs["attempt_sha256"]==trial.digest(files[m]),"observation attempt mismatch")
        ct=parse_time(obs["completed_at"])
        elapsed=obs["elapsed_seconds"]
        require(ct>=mt and type(elapsed) in (int,float) and 0<=elapsed and math.isfinite(elapsed),
                "observation time mismatch")
        previous=ct
        h=obs["response_hex"]
        body=None if h is None else bytes.fromhex(h)
        require(body is None or h==body.hex(),"noncanonical retained hex")
        require(obs["response_sha256"]==(None if body is None else trial.digest(body)) and
                equal(obs["response_bytes"],None if body is None else len(body)),"response digest mismatch")
        derived=classify(obs["http_status"],body,case,gold,obs["absence"])
        require(equal(derived,{k:obs[k] for k in ("outcome","score")}),"observation score mismatch")
        if derived["outcome"]!="SCORED":
            stopped={"sequence":i,"reason":derived["outcome"]}
            break
        scores[case["language"]].append(derived["score"])
    # Reject skipped/extra artifacts, also after an observed stop or pending attempt.
    final=files.get("summary.json")
    if final is not None:
        allowed.add("summary.json")
    require(set(files)==allowed,"unexpected or out-of-order evidence")
    n=REPETITIONS
    complete=not pending and stopped is None and all(len(x)==n for x in scores.values())
    terminal=complete or stopped is not None
    arms={}
    for lang,rows in scores.items():
        fields=len(ITEMS)*len(choice.QUESTIONS)
        vectors=[tuple(r["answers"][q]["selected"] for q in choice.QUESTIONS) for r in rows]
        arms[lang]={"scored_responses":len(rows),"planned_responses":n,
            "observed_correct_fields":sum(r["correct_fields"] for r in rows),
            "observed_exact_items":sum(r["exact_items"] for r in rows),
            "observed_tied_questions":sum(r["tied_questions"] for r in rows),
            "observed_input_tokens":sum(r["server_reported_usage"]["input_tokens"] for r in rows),
            "observed_output_tokens":sum(r["server_reported_usage"]["output_tokens"] for r in rows),
            "distinct_selected_vectors":len(set(vectors)),
            "field_accuracy":sum(r["correct_fields"] for r in rows)/(fields*n) if len(rows)==n else None,
            "field_exact_rate":sum(r["exact_items"] for r in rows)/(len(ITEMS)*n) if len(rows)==n else None,
            "mean_question_brier":math.fsum(r["mean_question_brier"] for r in rows)/n if len(rows)==n else None}
    summary={"protocol_id":PROTOCOL,"plan_sha256":pin,"status":"COMPUTED" if complete else "NOT-ASSESSABLE",
        "attempted":attempted,"scored":sum(len(x) for x in scores.values()),"pending_attempt":pending,
        "stop":stopped,"arms":arms,"paired_comparisons":None,
        "scope":"Each response evaluated against the same 12 fixed golds; not independent item observations.",
        "evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE"}
    if final is not None:
        require(terminal and equal(trial.parse_json(final),summary),"final summary mismatch")
    return summary,terminal


def audit(plan_path,pin,output):
    plan,cases,raw=verify(plan_path,pin)
    files=capture(output)
    summary,_=replay(plan,pin,cases,files)
    require(capture(output)==files and plan_path.read_bytes()==raw and identity()==plan["reference"],
            "evidence changed during replay")
    return {"final_report_present":"summary.json" in files,
        "snapshot_sha256":trial.digest(local.json_bytes({k:trial.digest(v) for k,v in sorted(files.items())})),
        "summary":summary,"scope":"Captured-byte offline replay; no independent model execution or billing proof."}


def run(plan_path,pin,output,*,ack_public_cloud=False):
    remote.require_consent(ack_public_cloud)
    plan,cases,raw=verify(plan_path,pin)
    require(not output.exists() and not output.is_symlink(),"fresh result directory required")
    require(not output.resolve().is_relative_to(Path(__file__).resolve().parents[2]),
            "result directory must be outside reference checkout")
    key=remote.api_key()
    # Reserve a unique directory before any network operation; never resume it.
    output.mkdir()
    requested=now()
    quota=remote.fetch_free_quota(TIMEOUT)
    st=now()
    require(quota["remaining"]>=MAX_REQUESTS and requested<=st<=requested+timedelta(seconds=60)
            and requested.date()==st.date(),"insufficient or stale free quota")
    trial.publish_report(output/"start.json",{"plan_sha256":pin,"quota":quota,
        "quota_requested_at":requested.isoformat(),"started_at":st.isoformat(),"ack_public_cloud":True})
    previous=None
    for i,(case,gold,wire) in enumerate(cases):
        if previous is not None:
            time.sleep(GAP)
        require(plan_path.read_bytes()==raw and identity()==plan["reference"],"plan or source changed")
        mt=now()
        require(mt.date()==st.date() and mt>=st and (previous is None or mt>=previous+timedelta(seconds=GAP))
                and (i!=0 or mt<=requested+timedelta(seconds=60)),"attempt window expired")
        marker=output/name(i,"attempt")
        trial.publish_report(marker,{"sequence":i,"plan_sha256":pin,"language":case["language"],
            "item_id":case["item_id"],"request_sha256":trial.digest(wire),"started_at":mt.isoformat()})
        def check_send():
            t=now()
            if t.date()!=st.date() or t<mt or (i==0 and t>requested+timedelta(seconds=60)):
                raise WindowError()
        code,body,absence=None,None,None
        t0=time.monotonic()
        try:
            code,body=exchange(wire,key,check_send)
        except WindowError:
            absence="SEND-WINDOW"
        except (OSError,http.client.HTTPException,local.AdapterFailure):
            absence="TRANSPORT-OR-FRAMING"
        if body is not None and (key.encode() in body or key.encode().hex().encode() in body):
            body,absence=None,"SECRET-WITHHELD"
        derived=classify(code,body,case,gold,absence)
        previous=now()
        trial.publish_report(output/name(i,"observation"),{
            "attempt_sha256":trial.digest(marker.read_bytes()),"completed_at":previous.isoformat(),
            "elapsed_seconds":time.monotonic()-t0,"http_status":code,
            "response_hex":None if body is None else body.hex(),
            "response_sha256":None if body is None else trial.digest(body),
            "response_bytes":None if body is None else len(body),"absence":absence,**derived})
        if derived["outcome"]!="SCORED":
            break
    require(plan_path.read_bytes()==raw and identity()==plan["reference"],"plan or source changed")
    summary,terminal=replay(plan,pin,cases,capture(output))
    require(terminal,"missing terminal outcome")
    trial.publish_report(output/"summary.json",summary)
    return summary


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    prep=sub.add_parser("prepare")
    prep.add_argument("--study-id",required=True)
    prep.add_argument("--preregistration-id",required=True)
    prep.add_argument("--plan",type=Path,required=True)
    for cmd in ("verify","run","summarize"):
        s=sub.add_parser(cmd)
        s.add_argument("--plan",type=Path,required=True)
        s.add_argument("--pin",required=True)
        if cmd!="verify":
            s.add_argument("--output",type=Path,required=True)
        if cmd=="run":
            s.add_argument("--ack-public-cloud",action="store_true")
    a=p.parse_args(argv)
    try:
        if a.command=="prepare":
            value=prepare(a.study_id,a.preregistration_id)
            trial.publish_report(a.plan,value)
            print(trial.digest(a.plan.read_bytes()))
            return 0
        if a.command=="verify":
            verify(a.plan,a.pin)
            print("VERIFIED")
            return 0
        if a.command=="run":
            value=run(a.plan,a.pin,a.output,ack_public_cloud=a.ack_public_cloud)
        else:
            value=audit(a.plan,a.pin,a.output)
        print(local.json_bytes(value).decode(),end="")
        return 2 if a.command=="run" and value["status"]!="COMPUTED" else 0
    except (ValueError,OSError,TypeError,KeyError,RecursionError,OverflowError,local.AdapterFailure,http.client.HTTPException):
        # Never print arbitrary remote bodies, secrets or exception strings.
        print("NO-SURFACE CONTROL FAILED: inspect retained local evidence")
        return 2


if __name__=="__main__":
    raise SystemExit(main())
