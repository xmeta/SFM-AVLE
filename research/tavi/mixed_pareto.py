"""Exact mixed-policy frontier for the frozen coupled-concept population."""
from collections import Counter
from hashlib import sha256
from itertools import product
from math import comb
from pathlib import Path
import json

from . import reuse_pareto as parent

p,c,u=parent.p,parent.c,parent.u
require=parent.require
PATH=Path(__file__).resolve().with_name("mixed_pareto_contract.json")
BLOB="cc18476448daee014645cbfa3b54abb91d489cce"
KEYS=("bytes","messages","expansion_node_visits","tokens")
PAIRS=tuple(product(("all","any"),("and","or"),("none","whole","p","r")))
CONTEXTS=tuple(product(("ba","bi"),("ba","bi"),("ke","ko"),(False,True)))


def contract():
    raw=PATH.read_bytes()
    require(u.blob(raw)==BLOB,"contract changed")
    spec=json.loads(raw)
    require((spec["protocol"],spec["role"],spec["certification_effect"])==
            ("TAVI-MIXED-PARETO/0.1.0","PUBLIC-DEVELOPMENT-FORMAL-TEXT","NONE"),
            "contract identity")
    for name,pin in spec["parents"].items():
        require(u.blob(PATH.with_name(name).read_bytes())==pin,"parent changed: "+name)
    require(Path(parent.__file__).resolve()==PATH.with_name("reuse_pareto.py").resolve(),
            "parent module")
    parent.contract()
    return spec,sha256(raw).hexdigest()


def vector(k,a,b):
    require(type(k) is int and 1<=k<=16 and type(a) is int and 0<=a<=8
            and type(b) is int and 0<=b<=24,"class bounds")
    return (1112*k+(26-15*k)*a+(29-18*k)*b,
            16*k+a+b,k*(4*a+5*b),376*k+(9-5*k)*a+(10-6*k)*b)


def add(a,b):
    return tuple(x+y for x,y in zip(a,b,strict=True))


def session_vectors(pair,k):
    """Independent template accounting, with actual parent parser and expansion."""
    q,op,neg=pair
    left=(q,op,"xy",neg)
    right=(q,op,"yx",neg)
    result=[]
    for selected in parent.POLICIES.values():
        session=parent.HybridSession()
        totals=parent.stats()
        for name,row in zip(p.NAMES,(left,right),strict=True):
            if name in selected:
                msg=" ".join(["di",name]+p.body_words(row))
                require(session.install(msg)==p.expected_body(row,0,1),"definition")
                parent.charge(totals,msg)
        for oq,iq,oo,swap in CONTEXTS[:k]:
            args=(1,0) if swap else (0,1)
            prefix=["da",oq,iq,"ke","ro","tu","pu",oo]
            for name,row,arg in zip(p.NAMES,(left,right),args,strict=True):
                prefix.extend([name,("tu","pu")[arg]] if name in selected
                              else c.inline_body(row,arg))
            msg=" ".join(prefix)
            ast,work=session.request_with_work(msg)
            expected=("q",u.Q[oq],("q",u.Q[iq],("and",("r",0,1),
                      (u.OP[oo],p.expected_body(left,args[0],2),
                       p.expected_body(right,args[1],2)))))
            require(ast==expected,"structure")
            parent.charge(totals,msg,work)
        result.append(tuple(totals[key] for key in KEYS))
    return result


def folded_distribution(k):
    counts=Counter({(0,0,0,0):1})
    for pair in PAIRS:
        choices=session_vectors(pair,k)
        new=Counter()
        for prior,count in counts.items():
            # nu and mu are distinct assignments even if their cost vectors coincide.
            for choice in choices:
                new[add(prior,choice)]+=count
        counts=new
    return counts


def dominates(a,b):
    return all(x<=y for x,y in zip(a[:3],b[:3],strict=True)) and a[:3]!=b[:3]


def classes(k):
    rows=[]
    for a,b in product(range(9),range(25)):
        rows.append({"a":a,"b":b,"vector":vector(k,a,b),
                     "assignments":comb(8,a)*comb(24,b)})
    return rows


def front(rows):
    return [row for row in rows if not any(dominates(other["vector"],row["vector"])
                                           for other in rows)]


def minima(rows,h):
    require(type(h) is int and h>=0,"nonnegative integer overhead")
    best=min(row["vector"][0]+h*row["vector"][1] for row in rows)
    winners=[row for row in rows if row["vector"][0]+h*row["vector"][1]==best]
    return {"overhead_bytes":h,"minimum_bytes":best,
            "classes":[[row["a"],row["b"]] for row in winners],
            "assignments":sum(row["assignments"] for row in winners)}


def run():
    spec,digest=contract()
    expected=spec["expected"]
    reports=[]
    for k in range(1,17):
        rows=classes(k)
        distribution=Counter({row["vector"]:row["assignments"] for row in rows})
        require(len(distribution)==len(rows)==expected["classes_per_horizon"],"distinct vectors")
        require(len({row["vector"][:3] for row in rows})==len(rows),"distinct objective vectors")
        require(sum(distribution.values())==expected["total_assignments"],"assignment census")
        require(distribution==folded_distribution(k),"independent folded cost distribution")
        frontier=front(rows)
        require(len(frontier)==expected["frontier_counts"][k-1],"frontier count")
        labels={(r["a"],r["b"]) for r in frontier}
        fixed={"neither":(0,0),"nu":(4,12),"mu":(4,12),"both":(8,24)}
        # Cross-check fixed vectors against the parent's analytic formula.
        for name,ab in fixed.items():
            old=parent.expected(k,len(parent.POLICIES[name]))
            require(vector(k,*ab)==tuple(old[key] for key in KEYS),"fixed policy")
        h0,h1=15*k-26,18*k-29
        grid=sorted(set(parent.OVERHEADS)|{h for h in (h0,h1) if h>=0})
        scenarios=[]
        for h in grid:
            report=minima(rows,h)
            expected_a=range(9) if h==h0 else (8,) if h<h0 else (0,)
            expected_b=range(25) if h==h1 else (24,) if h<h1 else (0,)
            require(report["classes"]==[list(x) for x in product(expected_a,expected_b)],
                    "scalar ties")
            require(report["minimum_bytes"]==1112*k+16*k*h+
                    8*min(0,h-h0)+24*min(0,h-h1),"scalar minimum")
            scenarios.append(report)
        reports.append({"k":k,"classes":[{**r,"vector":dict(zip(KEYS,r["vector"],strict=True)),
                                        "nondominated":(r["a"],r["b"]) in labels} for r in rows],
                        "frontier_count":len(frontier),
                        "frontier_assignments":sum(r["assignments"] for r in frontier),
                        "fixed_on_mixed_front":{name:ab in labels for name,ab in fixed.items()},
                        "scalar_scenarios":scenarios})
    return {"protocol":spec["protocol"],"contract_blob":BLOB,"contract_sha256":digest,
            "role":spec["role"],"certification_effect":"NONE",
            "scope":"REGISTERED-SESSION-POLICIES-ONLY",
            "labels":{group:[{"pair":list(pair),"name":name} for pair in PAIRS for name in p.NAMES
                             if (pair[2]=="none")== (group=="a")] for group in ("a","b")},
            "membership":"choose any a labels from group a and b labels from group b; selected labels define once",
            "horizons":reports,"runtime":"NOT-MEASURED","learning":"NOT-MEASURED",
            "audio":"NOT-MEASURED","faults_and_recovery":"NOT-MEASURED"}


if __name__=="__main__":
    print(json.dumps(run(),indent=2))
