"""Detected erasure and ideal retry on the frozen coupled-concept frames."""
from fractions import Fraction
from hashlib import sha256
from itertools import product
from pathlib import Path
import json

from . import mixed_pareto as mixed

parent=mixed.parent
p,c,u=mixed.p,mixed.c,mixed.u
require=mixed.require
PATH=Path(__file__).resolve().with_name("erasure_recovery_contract.json")
BLOB="2d0da48d1442e775151121672168b97f02cab618"
OUTCOMES=("correct","wrong","rejected","missing")
PROBABILITIES=tuple(map(Fraction,("0","1/100","1/20","1/10","1/4","1/2","1")))


def contract():
    raw=PATH.read_bytes()
    require(u.blob(raw)==BLOB,"contract changed")
    spec=json.loads(raw)
    require((spec["protocol"],spec["role"],spec["certification_effect"])==
            ("TAVI-ERASURE-RECOVERY/0.1.0","PUBLIC-DEVELOPMENT-FORMAL-CHANNEL","NONE"),
            "contract identity")
    for name,pin in spec["parents"].items():
        require(u.blob(PATH.with_name(name).read_bytes())==pin,"parent changed: "+name)
    require(Path(mixed.__file__).resolve()==PATH.with_name("mixed_pareto.py").resolve(),
            "parent module")
    mixed.contract()
    return spec,sha256(raw).hexdigest()


def frames(pair,policy):
    q,op,neg=pair
    selected=parent.POLICIES[policy]
    left,right=(q,op,"xy",neg),(q,op,"yx",neg)
    result=[]
    for name,row in zip(p.NAMES,(left,right),strict=True):
        if name in selected:
            result.append(("definition",name," ".join(["di",name]+p.body_words(row)),
                           p.expected_body(row,0,1)))
    for i,(oq,iq,oo,swap) in enumerate(mixed.CONTEXTS):
        args=(1,0) if swap else (0,1)
        words=["da",oq,iq,"ke","ro","tu","pu",oo]
        for name,row,arg in zip(p.NAMES,(left,right),args,strict=True):
            words.extend([name,("tu","pu")[arg]] if name in selected
                         else c.inline_body(row,arg))
        gold=("q",u.Q[oq],("q",u.Q[iq],("and",("r",0,1),
              (u.OP[oo],p.expected_body(left,args[0],2),
               p.expected_body(right,args[1],2)))))
        result.append(("request",i," ".join(words),gold))
    return result


def replay(sequence,lost,retry):
    require(type(lost) is int and 0<=lost<len(sequence),"erasure index")
    require(type(retry) is bool,"retry flag")
    receiver=parent.HybridSession()
    outcomes=[]
    definitions=[]
    attempted_bytes=attempted_messages=0
    for index,(kind,identity,msg,gold) in enumerate(sequence):
        size=len(msg.encode("ascii"))
        attempted_bytes+=size
        attempted_messages+=1
        if index==lost:
            if not retry:
                if kind=="request":
                    outcomes.append({"request":identity,"outcome":"missing"})
                else:
                    definitions.append({"name":identity,"outcome":"missing"})
                continue
            attempted_bytes+=size
            attempted_messages+=1
        try:
            ast=receiver.install(msg) if kind=="definition" else receiver.request(msg)
        except ValueError:
            result="rejected"
        else:
            result="correct" if ast==gold else "wrong"
        if kind=="request":
            outcomes.append({"request":identity,"outcome":result})
        else:
            definitions.append({"name":identity,"outcome":result})
    require([row["request"] for row in outcomes]==list(range(16)),"request census")
    counts={key:sum(row["outcome"]==key for row in outcomes) for key in OUTCOMES}
    return {"counts":counts,"requests":outcomes,"definitions":definitions,
            "attempted_bytes":attempted_bytes,"attempted_messages":attempted_messages}


def probability(n,e):
    # Independent enumeration: first n positions are definitions, last is request.
    totals={key:Fraction(0) for key in OUTCOMES}
    for losses in product((False,True),repeat=n+1):
        weight=e**sum(losses)*(1-e)**(len(losses)-sum(losses))
        result="missing" if losses[-1] else "rejected" if any(losses[:-1]) else "correct"
        totals[result]+=weight
    require(sum(totals.values())==1,"probability census")
    return totals


def expected_row(policy,retry,loss,base_bytes,base_messages):
    require(policy in parent.POLICIES and type(retry) is bool,"policy")
    require(isinstance(loss,Fraction) and 0<=loss<=1,"loss probability")
    n=len(parent.POLICIES[policy])
    e=loss**2 if retry else loss
    correct=(1-e)**(n+1)
    probs={"correct":correct,"wrong":Fraction(0),
           "rejected":(1-e)*(1-(1-e)**n),"missing":e}
    require(probs==probability(n,e),"independent probability enumeration")
    factor=1+loss if retry else 1
    return {"policy":policy,"retry":retry,"bytes":base_bytes*factor,
            "messages":base_messages*factor,"unsuccessful":256*(1-correct),
            "outcomes":{key:256*value for key,value in probs.items()}}


def pareto(rows):
    keys=("bytes","messages","unsuccessful")
    def dominates(a,b):
        return all(a[k]<=b[k] for k in keys) and any(a[k]<b[k] for k in keys)
    return [not any(dominates(other,row) for other in rows) for row in rows]


def run():
    spec,digest=contract()
    expected=spec["expected"]
    reports={}
    event_count=outcome_count=0
    for policy in parent.POLICIES:
        strata={kind:{"events":0,"no_retry":dict.fromkeys(OUTCOMES,0),
                      "retry":dict.fromkeys(OUTCOMES,0),"extra_bytes":0,
                      "extra_messages":0} for kind in ("request","definition")}
        events=[]
        original_bytes=original_messages=0
        for pair in mixed.PAIRS:
            sequence=frames(pair,policy)
            size=sum(len(row[2].encode("ascii")) for row in sequence)
            original_bytes+=size
            original_messages+=len(sequence)
            for lost,(kind,identity,msg,_) in enumerate(sequence):
                no,yes=(replay(sequence,lost,retry) for retry in (False,True))
                want={"correct":15 if kind=="request" else 0,"wrong":0,
                      "rejected":0 if kind=="request" else 16,
                      "missing":1 if kind=="request" else 0}
                require(no["counts"]==want,"no-retry outcomes")
                require(yes["counts"]=={"correct":16,"wrong":0,"rejected":0,"missing":0},
                        "retry outcomes")
                require((no["attempted_bytes"],no["attempted_messages"])==(size,len(sequence)),
                        "original attempt cost")
                extra=len(msg.encode("ascii"))
                require((yes["attempted_bytes"],yes["attempted_messages"])==
                        (size+extra,len(sequence)+1),"retry attempt cost")
                row=strata[kind]
                row["events"]+=1
                row["extra_bytes"]+=extra
                row["extra_messages"]+=1
                for mode,trace in (("no_retry",no),("retry",yes)):
                    for key in OUTCOMES:
                        row[mode][key]+=trace["counts"][key]
                event_count+=1
                outcome_count+=32
                events.append({"pair":list(pair),"frame_index":lost,"kind":kind,
                               "identity":identity,"no_retry":no,"retry":yes})
        require(original_bytes==expected["original_bytes"][policy],"original bytes")
        require(original_messages==parent.expected(16,len(parent.POLICIES[policy]))["messages"],
                "original messages")
        for kind in strata:
            row=strata[kind]
            require(row["events"]==(expected["request_events_per_policy"] if kind=="request"
                                    else expected["definition_events"][policy]),"event census")
            require(row["extra_bytes"]==expected["extra_bytes_"+kind+"_stratum"][policy],
                    "extra bytes census")
        require(strata["request"]["no_retry"]==expected["request_no_retry"],"request outcomes")
        reports[policy]={"original_bytes":original_bytes,"original_messages":original_messages,
                         "strata":strata,"events":events}
    require(event_count==expected["total_events"] and
            outcome_count==expected["total_request_outcomes_both_recovery_modes"],"total census")
    scenarios=[]
    for loss in PROBABILITIES:
        rows=[expected_row(policy,retry,loss,report["original_bytes"],report["original_messages"])
              for policy,report in reports.items() for retry in (False,True)]
        flags=pareto(rows)
        scenarios.append({"per_attempt_erasure":str(loss),
                          "rows":[{**row,"nondominated":flag} for row,flag in zip(rows,flags,strict=True)]})
    return {"protocol":spec["protocol"],"contract_blob":BLOB,"contract_sha256":digest,
            "role":spec["role"],"certification_effect":"NONE",
            "events":event_count,"request_outcomes":outcome_count,"policies":reports,
            "hypothetical_scenarios":scenarios,"feedback":"IDEAL-ORACLE-NOT-MEASURED",
            "actual_channel":"NOT-MEASURED","runtime":"NOT-MEASURED",
            "learning":"NOT-MEASURED","audio":"NOT-MEASURED"}


def json_fraction(value):
    if isinstance(value,Fraction):
        return str(value)
    raise TypeError(type(value).__name__)


if __name__=="__main__":
    print(json.dumps(run(),indent=2,default=json_fraction))
