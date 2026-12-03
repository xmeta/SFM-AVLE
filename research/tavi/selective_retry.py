"""Selective retry and session failure concentration on registered erasure frames."""
from fractions import Fraction
from hashlib import sha256
from itertools import product
from math import comb
from pathlib import Path
import json

from . import erasure_recovery as e

require=e.require
PATH=Path(__file__).resolve().with_name("selective_retry_contract.json")
BLOB="61a8351bd4ee3d68dd2453a3639538f8bd336dd5"
MODES={"none":(), "definition":("definition",), "request":("request",),
       "both":("definition","request")}
K=16


def contract():
    raw=PATH.read_bytes()
    require(e.u.blob(raw)==BLOB,"contract changed")
    spec=json.loads(raw)
    require((spec["protocol"],spec["role"],spec["certification_effect"])==
            ("TAVI-SELECTIVE-RETRY/0.1.0","PUBLIC-DEVELOPMENT-FORMAL-CHANNEL","NONE"),
            "contract identity")
    for name,pin in spec["parents"].items():
        require(e.u.blob(PATH.with_name(name).read_bytes())==pin,"parent changed: "+name)
    require(Path(e.__file__).resolve()==PATH.with_name("erasure_recovery.py").resolve(),
            "parent module")
    e.contract()
    return spec,sha256(raw).hexdigest()


def distribution(n,s,r):
    survival=s**n
    return tuple(survival*comb(K,j)*r**j*(1-r)**(K-j)+(1-survival if j==0 else 0)
                 for j in range(K+1))


def independent_distribution(n,s,r):
    # Convolve independent request indicators, then enumerate all definition states.
    pmf=[Fraction(1)]
    for _ in range(K):
        new=[Fraction(0)]*(len(pmf)+1)
        for j,mass in enumerate(pmf):
            new[j]+=mass*(1-r)
            new[j+1]+=mass*r
        pmf=new
    out=[Fraction(0)]*(K+1)
    for states in product((False,True),repeat=n):
        mass=Fraction(1)
        for received in states:
            mass*=s if received else 1-s
        if all(states):
            for j,value in enumerate(pmf):
                out[j]+=mass*value
        else:
            out[0]+=mass
    return tuple(out)


def model(policy,mode,loss,base):
    require(policy in e.parent.POLICIES and mode in MODES,"policy")
    require(isinstance(loss,Fraction) and 0<=loss<=1,"loss probability")
    selected=MODES[mode]
    n=len(e.parent.POLICIES[policy])
    s=1-(loss**2 if "definition" in selected else loss)
    r=1-(loss**2 if "request" in selected else loss)
    survival=s**n
    pmf=distribution(n,s,r)
    require(pmf==independent_distribution(n,s,r) and sum(pmf)==1,"session distribution")
    mean=survival*K*r
    variance=survival*K*r*(1-r)+survival*(1-survival)*(K*r)**2
    require(mean==sum(j*v for j,v in enumerate(pmf)),"mean")
    require(variance==sum((j-mean)**2*v for j,v in enumerate(pmf)),"variance")
    zero=1-survival+survival*(1-r)**K
    require(zero==pmf[0],"zero-correct risk")
    correct=16*mean
    missing=256*(1-r)
    rejected=256-correct-missing
    costs={key:sum(base[kind][key]*(1+loss if kind in selected else 1)
                   for kind in ("definition","request")) for key in ("bytes","messages")}
    return {"policy":policy,"retry":mode,**costs,"unsuccessful":256-correct,
            "outcomes":{"correct":correct,"wrong":Fraction(0),"rejected":rejected,"missing":missing},
            "correct_probability":correct/256,
            "session":{"correct_count_pmf":pmf,"mean":mean,"variance":variance,
                       "zero_correct_probability":zero},
            "zero_correct_probability":zero}


def frontier(rows,axes):
    def dominates(a,b):
        return all(a[k]<=b[k] for k in axes) and any(a[k]<b[k] for k in axes)
    return [not any(dominates(other,row) for other in rows) for row in rows]


def run():
    spec,digest=contract()
    expected=spec["expected"]
    reports={}
    bases={}
    events=outcomes=0
    for policy in e.parent.POLICIES:
        strata={kind:{"events":0,"base":{"bytes":0,"messages":0},
                      "modes":{mode:{"counts":dict.fromkeys(e.OUTCOMES,0),
                                     "extra_bytes":0,"extra_messages":0}
                               for mode in MODES}}
                for kind in ("definition","request")}
        traces=[]
        for pair in e.mixed.PAIRS:
            seq=e.frames(pair,policy)
            size=sum(len(row[2].encode("ascii")) for row in seq)
            for lost,(kind,identity,msg,_) in enumerate(seq):
                row=strata[kind]
                extra=len(msg.encode("ascii"))
                row["events"]+=1
                row["base"]["bytes"]+=extra
                row["base"]["messages"]+=1
                traces_by_mode={}
                for mode,selected in MODES.items():
                    retry=kind in selected
                    trace=e.replay(seq,lost,retry)
                    want=({"correct":16,"wrong":0,"rejected":0,"missing":0} if retry else
                          {"correct":15,"wrong":0,"rejected":0,"missing":1} if kind=="request" else
                          {"correct":0,"wrong":0,"rejected":16,"missing":0})
                    require(trace["counts"]==want,"erasure outcomes")
                    require(trace["attempted_bytes"]==size+extra*retry and
                            trace["attempted_messages"]==len(seq)+retry,"attempted cost")
                    bucket=row["modes"][mode]
                    for key in e.OUTCOMES:
                        bucket["counts"][key]+=trace["counts"][key]
                    bucket["extra_bytes"]+=extra*retry
                    bucket["extra_messages"]+=int(retry)
                    outcomes+=K
                    traces_by_mode[mode]=trace
                events+=1
                traces.append({"pair":list(pair),"kind":kind,"identity":identity,
                               "frame_index":lost,"traces":traces_by_mode})
        bases[policy]={kind:row["base"] for kind,row in strata.items()}
        old=e.parent.expected(16,len(e.parent.POLICIES[policy]))
        require(all(sum(b[key] for b in bases[policy].values())==old[key]
                    for key in ("bytes","messages")),"parent base costs")
        reports[policy]={"strata":strata,"events":traces}
    require(events==expected["events"] and outcomes==expected["request_outcomes"],"census")
    scenarios=[]
    axes=("bytes","messages","unsuccessful")
    for loss in e.PROBABILITIES:
        rows=[model(policy,mode,loss,base) for policy,base in bases.items() for mode in MODES]
        first=frontier(rows,axes)
        risk=frontier(rows,axes+("zero_correct_probability",))
        for row,a,b in zip(rows,first,risk,strict=True):
            row["nondominated_expected"]=a
            row["nondominated_with_zero_risk"]=b
        scenarios.append({"per_attempt_erasure":str(loss),"rows":rows})
    require(sum(len(s["rows"]) for s in scenarios)==expected["scenario_rows"],"scenario census")
    for mode in ("definition","request"):
        row=next(r for s in scenarios if s["per_attempt_erasure"]=="1/10"
                 for r in s["rows"] if r["policy"]=="both" and r["retry"]==mode)
        require(all(str(row[k])==v for k,v in expected["p01_both_"+mode].items()),"registered witness")
    return {"protocol":spec["protocol"],"contract_blob":BLOB,"contract_sha256":digest,
            "role":spec["role"],"certification_effect":"NONE",
            "events":events,"request_outcomes":outcomes,"policies":reports,
            "hypothetical_scenarios":scenarios,"feedback":"IDEAL-ORACLE-NOT-MEASURED",
            "actual_channel":"NOT-MEASURED","runtime":"NOT-MEASURED",
            "learning":"NOT-MEASURED","audio":"NOT-MEASURED"}


if __name__=="__main__":
    print(json.dumps(run(),indent=2,default=e.json_fraction))
