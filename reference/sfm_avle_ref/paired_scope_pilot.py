"""48-request public-development STRUCTURE pilot; explicit opt-in, no retries."""
import argparse
from datetime import timedelta
import http.client
from pathlib import Path
import time

from . import choice_pilot as pilot, openrouter_study as remote
from . import paired_choice as old, paired_scope_choice as scope
from . import paired_scope_plan as plan, decoder_trial as trial, local_decoder as local

PROTOCOL = "PAIR-SCOPE-STRUCTURE-PILOT/0.1.0"
N = 48
LANGS = ("en", "mini", "ja")
POLICY = dict(pilot.POLICY, max_requests=N, questions_per_request=4,
              comparison="COMPLETE-PILOT-ONLY")
require = plan.require


def registered_output(output):
    require(isinstance(output, (str, Path)) and bool(str(output)), "output path required")
    p = Path(output)
    require(p.is_absolute() and p == p.resolve(), "canonical absolute output required")
    require(not p.is_relative_to(Path(__file__).resolve().parents[2]),
            "output must be outside checkout")
    return p


def prepare(study_id, registration_id, output):
    trial.identifier(study_id,"study_id")
    trial.identifier(registration_id,"registration_id")
    output = registered_output(output)
    full = plan.build(scope.STRUCTURE)
    by_id = {r["case_id"]:r for r in full["cases"] if r["variant"]=="base"}
    rows = []
    for i in range(16):
        for lang in LANGS[i%3:]+LANGS[:i%3]:
            key = f"{lang}:scope-{i:02d}:base"
            rows.append({"sequence":len(rows), **by_id[key]})
    require(len(rows)==len(by_id)==N, "pilot coverage")
    return {"protocol":PROTOCOL, "study_id":study_id,"registration_id":registration_id,
            "registered_output":str(output),"source":pilot.identity(),"parent_plan_sha256":plan.digest(plan.encoded(full)),
            "model":old.MODEL,"model_echo":old.MODEL_ECHO,"provider":old.PROVIDER,
            "policy":POLICY,"rows":rows,"evidence_role":"PUBLIC-DEVELOPMENT",
            "certification_effect":"NONE"}


def verify(path,pin):
    require(path.is_file() and not path.is_symlink(),"regular plan required")
    raw=path.read_bytes()
    require(type(pin) is str and len(pin)==64 and plan.digest(raw)==pin,"external plan pin mismatch")
    value=trial.parse_json(raw)
    require(raw==plan.encoded(prepare(value["study_id"],value["registration_id"],value["registered_output"])),
            "plan reconstruction mismatch")
    return value,raw


def require_output(value, output):
    require(registered_output(output)==Path(value["registered_output"]),
            "output differs from registered location")


def classify(code,body,row,absence):
    if body is None or code!=200:
        return pilot.classify(code,body,None,None,absence)
    require(type(code) is int and absence is None and len(body)<=local.MAX_HTTP_BYTES,
            "invalid retained response")
    case={"mode":scope.STRUCTURE,"case_id":row["case_id"],"language":row["language"],
          "item_id":row["item_id"],"variant":"base","world_mask":None,
          "option_mapping":row["option_mapping"]}
    try:
        result=scope.score_response(body,case,row["gold"])
    except (ValueError,TypeError,KeyError,RecursionError,OverflowError):
        return {"outcome":"RESPONSE-CONTRACT","score":None}
    return {"outcome":"SCORED","score":result}


def marker(row,pin,started):
    return {"sequence":row["sequence"],"case_id":row["case_id"],"plan_sha256":pin,
            "request_sha256":row["payload_sha256"],"started_at":started}


def replay(value,pin,files):
    require("start.json" in files,"missing start")
    start=trial.parse_json(files["start.json"])
    require(set(start)=={"plan_sha256","ack_public_cloud","quota","quota_requested_at","started_at"}
            and start["plan_sha256"]==pin and start["ack_public_cloud"] is True,"start contract")
    q=remote.quota_fields(start["quota"])
    require(pilot.equal(q,start["quota"]) and q["remaining"]>=N,"quota contract")
    qr,st=map(pilot.parse_time,(start["quota_requested_at"],start["started_at"]))
    require(qr<=st<=qr+timedelta(seconds=60) and qr.date()==st.date(),"start window")
    allowed={"start.json"}
    scored=[]
    attempted=0
    stopped=None
    pending=False
    previous=None
    for row in value["rows"]:
        i=row["sequence"]
        m,r=pilot.name(i,"attempt"),pilot.name(i,"observation")
        if m not in files:
            break
        allowed.add(m)
        a=trial.parse_json(files[m])
        require(pilot.equal(a,marker(row,pin,a["started_at"])),"attempt binding")
        mt=pilot.parse_time(a["started_at"])
        require(mt>=st and mt.date()==st.date() and
                (previous is None or mt>=previous+timedelta(seconds=pilot.GAP)) and
                (i!=0 or mt<=qr+timedelta(seconds=60)),"attempt window")
        attempted+=1
        if r not in files:
            pending=True
            break
        allowed.add(r)
        obs=trial.parse_json(files[r])
        require(set(obs)=={"attempt_sha256","completed_at","http_status","absence",
                          "response_hex","response_sha256","outcome","score"} and
                obs["attempt_sha256"]==plan.digest(files[m]),"observation binding")
        previous=pilot.parse_time(obs["completed_at"])
        require(previous>=mt,"completion time")
        h=obs["response_hex"]
        body=None if h is None else bytes.fromhex(h)
        require(h==(None if body is None else body.hex()) and
                obs["response_sha256"]==(None if body is None else plan.digest(body)),
                "retained response hash")
        derived=classify(obs["http_status"],body,row,obs["absence"])
        require(pilot.equal(derived,{k:obs[k] for k in ("outcome","score")}),"derived score mismatch")
        if derived["outcome"]!="SCORED":
            stopped={"sequence":i,"reason":derived["outcome"]}
            break
        scored.append(derived["score"])
    complete=len(scored)==N and not pending and stopped is None
    terminal=complete or stopped is not None
    if "summary.json" in files:
        allowed.add("summary.json")
    require(set(files)==allowed,"unexpected or skipped evidence")
    arms=None
    if complete:
        census=scope.scope.build()
        arms={}
        for lang in LANGS:
            rows=[r for r in scored if r["language"]==lang]
            lookup={r["item_id"]:r for r in rows}
            require(len(rows)==len(lookup)==16,"arm coverage")
            arms[lang]={"overall":scope.group(rows),"minimal_pairs":{
                axis:scope.count_pairs([(lookup[a],lookup[b])
                                         for a,b in scope.panel.minimal_pairs(census["items"],axis)],{axis})
                for axis in ("predicate","direction","scope","negation")}}
    summary={"protocol":PROTOCOL,"plan_sha256":pin,"status":"COMPUTED" if complete else "NOT-ASSESSABLE",
             "attempted":attempted,"scored":len(scored),"pending_attempt":pending,"stop":stopped,
             "planned":N,"arms":arms,"evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE"}
    if "summary.json" in files:
        require(terminal and pilot.equal(trial.parse_json(files["summary.json"]),summary),"summary mismatch")
    return summary,terminal


def audit(path,pin,output):
    value,raw=verify(path,pin)
    require_output(value,output)
    files=pilot.capture(output)
    summary,_=replay(value,pin,files)
    require(pilot.capture(output)==files and path.read_bytes()==raw and
            pilot.identity()==value["source"],"evidence changed")
    return summary


def run(path,pin,output,*,ack_public_cloud=False):
    remote.require_consent(ack_public_cloud)
    value,raw=verify(path,pin)
    require_output(value,output)
    require(not output.exists() and not output.is_symlink(),"registered output already consumed")
    key=remote.api_key()
    # Exclusive reservation before quota/network activity. Never remove on failure.
    output.mkdir(mode=0o700)
    qr=pilot.now()
    try:
        q=remote.quota_fields(remote.fetch_free_quota(pilot.TIMEOUT))
    except (ValueError,TypeError,KeyError,OSError,RecursionError,OverflowError,
            http.client.HTTPException,local.AdapterFailure):
        trial.publish_report(output/"preflight-failure.json",{"plan_sha256":pin,
            "status":"NOT-STARTED","reason":"QUOTA-CHECK-FAILED"})
        raise
    st=pilot.now()
    if not (q["remaining"]>=N and qr<=st<=qr+timedelta(seconds=60) and qr.date()==st.date()):
        trial.publish_report(output/"preflight-failure.json",{"plan_sha256":pin,
            "status":"NOT-STARTED","reason":"INSUFFICIENT-OR-STALE-QUOTA"})
        raise ValueError("insufficient or stale quota")
    trial.publish_report(output/"start.json",{"plan_sha256":pin,"ack_public_cloud":True,
        "quota":q,"quota_requested_at":qr.isoformat(),"started_at":st.isoformat()})
    previous=None
    for row in value["rows"]:
        if previous is not None:
            time.sleep(pilot.GAP)
        require(path.read_bytes()==raw and pilot.identity()==value["source"],"plan or source changed")
        mt=pilot.now()
        i=row["sequence"]
        require(mt>=st and mt.date()==st.date() and
                (previous is None or mt>=previous+timedelta(seconds=pilot.GAP)) and
                (i!=0 or mt<=qr+timedelta(seconds=60)),"attempt window")
        body_bytes=row["payload_utf8"].encode("utf-8")
        require(plan.digest(body_bytes)==row["payload_sha256"],"wire mismatch")
        m=output/pilot.name(i,"attempt")
        trial.publish_report(m,marker(row,pin,mt.isoformat()))
        def before_send():
            t=pilot.now()
            if t.date()!=st.date() or t<mt or (i==0 and t>qr+timedelta(seconds=60)):
                raise pilot.WindowError()
        code,body,absence=None,None,None
        try:
            code,body=pilot.exchange(body_bytes,key,before_send)
        except pilot.WindowError:
            absence="SEND-WINDOW"
        except (OSError,http.client.HTTPException,local.AdapterFailure):
            absence="TRANSPORT-OR-FRAMING"
        if body is not None and (key.encode() in body or key.encode().hex().encode() in body):
            body,absence=None,"SECRET-WITHHELD"
        derived=classify(code,body,row,absence)
        previous=pilot.now()
        trial.publish_report(output/pilot.name(i,"observation"),{
            "attempt_sha256":plan.digest(m.read_bytes()),"completed_at":previous.isoformat(),
            "http_status":code,"absence":absence,"response_hex":None if body is None else body.hex(),
            "response_sha256":None if body is None else plan.digest(body),**derived})
        if derived["outcome"]!="SCORED":
            break
    require(path.read_bytes()==raw and pilot.identity()==value["source"],"plan or source changed")
    summary,terminal=replay(value,pin,pilot.capture(output))
    require(terminal,"missing terminal outcome")
    trial.publish_report(output/"summary.json",summary)
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="command",required=True)
    prep=s.add_parser("prepare")
    prep.add_argument("--study-id",required=True)
    prep.add_argument("--registration-id",required=True)
    prep.add_argument("--plan",type=Path,required=True)
    prep.add_argument("--output",type=Path,required=True)
    for cmd in ("verify","run","audit"):
        a=s.add_parser(cmd)
        a.add_argument("--plan",type=Path,required=True)
        a.add_argument("--pin",required=True)
        if cmd!="verify":
            a.add_argument("--output",type=Path,required=True)
        if cmd=="run":
            a.add_argument("--ack-public-cloud",action="store_true")
    a=p.parse_args()
    try:
        if a.command=="prepare":
            raw=plan.encoded(prepare(a.study_id,a.registration_id,a.output))
            with a.plan.open("xb") as f:
                f.write(raw)
            print(plan.digest(raw))
            return 0
        if a.command=="verify":
            verify(a.plan,a.pin)
            print("VERIFIED")
            return 0
        result=(run(a.plan,a.pin,a.output,ack_public_cloud=a.ack_public_cloud)
                if a.command=="run" else audit(a.plan,a.pin,a.output))
        print(local.json_bytes(result).decode(),end="")
        return 0 if result["status"]=="COMPUTED" else 2
    except (ValueError,TypeError,KeyError,OSError,RecursionError,OverflowError,
            http.client.HTTPException,local.AdapterFailure):
        print("STRUCTURE PILOT FAILED: inspect retained local evidence")
        return 2


if __name__=="__main__":
    raise SystemExit(main())
