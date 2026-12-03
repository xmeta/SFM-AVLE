"""Bounded hybrid reuse policies and exact communication/work tradeoffs."""
from fractions import Fraction
from hashlib import sha256
from itertools import product
from pathlib import Path
import json

from . import coupled_concepts as c

p,u=c.p,c.u
require=c.require
PATH=Path(__file__).resolve().with_name("reuse_pareto_contract.json")
BLOB="94c544d7694f7eddb0c38329bb9cc1e1f702b5ca"
POLICIES={"neither":(), "nu":("nu",), "mu":("mu",), "both":("nu","mu")}
AXES=("bytes","messages","expansion_node_visits")
OVERHEADS=(0,1,4,7,16,32,64,128,256,300)


def contract():
    raw=PATH.read_bytes()
    require(u.blob(raw)==BLOB,"contract changed")
    spec=json.loads(raw)
    require((spec["protocol"],spec["role"],spec["certification_effect"])==
            ("TAVI-REUSE-PARETO/0.1.0","PUBLIC-DEVELOPMENT-FORMAL-TEXT","NONE"),
            "contract identity")
    for name,pin in spec["parents"].items():
        require(u.blob(PATH.with_name(name).read_bytes())==pin,"parent changed: "+name)
    require(Path(c.__file__).resolve()==PATH.with_name("coupled_concepts.py").resolve(),
            "parent module")
    c.contract()
    return spec,sha256(raw).hexdigest()


def node_count(ast):
    tag=ast[0]
    if tag=="q":
        return 1+node_count(ast[2])
    if tag=="not":
        return 1+node_count(ast[1])
    if tag in u.OP.values():
        return 1+node_count(ast[1])+node_count(ast[2])
    require(tag in ("p","s","r"),"invalid node")
    return 1


class HybridSession(p.Session):
    """Parent definition grammar; direct depth three, calls at depth one or two."""
    def request_with_work(self,message):
        words=self.words(message)
        require(words[0]=="da","request header")
        i=1
        visits=0
        def take():
            nonlocal i
            require(i<len(words),"truncated")
            word=words[i]
            i+=1
            return word
        def ref(depth):
            word=take()
            require(word in c.REFS[:depth],"unbound reference")
            return depth-1-c.REFS.index(word)
        def visit(depth):
            nonlocal visits
            word=take()
            if word in u.Q:
                require(depth<3,"surface binder depth")
                return ("q",u.Q[word],visit(depth+1))
            if word in u.OP:
                return (u.OP[word],visit(depth),visit(depth))
            if word=="no":
                return ("not",visit(depth))
            if word in p.NAMES:
                require(word in self._definitions and 1<=depth<=2,
                        "undefined or forbidden call")
                argument=ref(depth)
                ast=self._definitions[word]
                visits+=node_count(ast)
                return u.expand(ast,argument,depth)
            require(word in u.ATOM,"unknown atom")
            tag,n=u.ATOM[word]
            return (tag,*(ref(depth) for _ in range(n)))
        ast=visit(0)
        require(i==len(words),"trailing input")
        return ast,visits

    def request(self,message):
        return self.request_with_work(message)[0]


def stats():
    return {"bytes":0,"messages":0,"tokens":0,"expansion_node_visits":0}


def charge(row,message,visits=0):
    row["bytes"]+=len(message.encode("ascii"))
    row["messages"]+=1
    row["tokens"]+=len(message.split(" "))
    row["expansion_node_visits"]+=visits


def add(a,b):
    return {key:a[key]+b[key] for key in a}


def dominates(a,b):
    return all(a[key]<=b[key] for key in AXES) and any(a[key]<b[key] for key in AXES)


def frontier(rows):
    return [name for name,row in rows.items()
            if not any(dominates(other,row) for other in rows.values())]


def scalar_choices(rows,h):
    require(type(h) is int and h>=0,"nonnegative integer overhead")
    costs={name:row["bytes"]+h*row["messages"] for name,row in rows.items()}
    best=min(costs.values())
    return best,[name for name,cost in costs.items() if cost==best]


def expected(k,n):
    return {"messages":16*(k+n),"tokens":376*k+n*(156-92*k),
            "bytes":1112*k+n*(452-276*k),"expansion_node_visits":76*k*n}


def run():
    spec,digest=contract()
    pairs=list(product(("all","any"),("and","or"),("none","whole","p","r")))
    quant={"all":"ba","any":"bi"}
    qtag={"all":"forall","any":"exists"}
    ops={"and":"ke","or":"ko"}
    horizons={k:{name:stats() for name in POLICIES} for k in range(1,17)}
    sessions=[]
    requests=checks=0
    for q,op,neg in pairs:
        left=(q,op,"xy",neg)
        right=(q,op,"yx",neg)
        session_map={name:HybridSession() for name in POLICIES}
        totals={name:stats() for name in POLICIES}
        prefixes={}
        for name,selected in POLICIES.items():
            for concept,row in zip(p.NAMES,(left,right),strict=True):
                if concept in selected:
                    msg=" ".join(["di",concept]+p.body_words(row))
                    require(session_map[name].install(msg)==p.expected_body(row,0,1),
                            "definition structure")
                    charge(totals[name],msg)
        for k,(oq,iq,oo,swap) in enumerate(product(quant,quant,ops,(False,True)),1):
            a,b=(1,0) if swap else (0,1)
            prefix=["da",quant[oq],quant[iq],"ke","ro","tu","pu",ops[oo]]
            expected_ast=("q",qtag[oq],("q",qtag[iq],("and",("r",0,1),
                          (oo,p.expected_body(left,a,2),p.expected_body(right,b,2)))))
            asts={}
            for name,selected in POLICIES.items():
                words=prefix[:]
                for concept,row,arg in (("nu",left,a),("mu",right,b)):
                    words.extend([concept,("tu","pu")[arg]] if concept in selected
                                 else c.inline_body(row,arg))
                msg=" ".join(words)
                ast,visits=session_map[name].request_with_work(msg)
                require(ast==expected_ast,"structure")
                asts[name]=ast
                charge(totals[name],msg,visits)
                horizons[k][name]=add(horizons[k][name],totals[name])
            prefixes[k]={name:row.copy() for name,row in totals.items()}
            for mask in range(256):
                linked,_=c.gold_matrix(left,right,oo,a,b,mask)
                truth=c.close_matrix(linked,oq,iq)
                for ast in asts.values():
                    require(u.evaluate(ast,mask,"concept")==truth,"truth mismatch")
                    checks+=1
            requests+=1
        sessions.append({"pair":[q,op,neg],"prefixes":prefixes})
    require(requests==spec["expected"]["requests"] and
            checks==4*spec["expected"]["world_cells_per_policy"],"population")
    reports=[]
    for k,rows in horizons.items():
        for name,selected in POLICIES.items():
            require(rows[name]==expected(k,len(selected)),"cost formula")
        # All sessions independent: exact additive minimum with ties retained
        # as a Cartesian product of per-session minimizing choices.
        scenarios=[]
        for h in OVERHEADS:
            cost=0
            choices=[]
            for session in sessions:
                best,names=scalar_choices(session["prefixes"][k],h)
                cost+=best
                choices.append({"pair":session["pair"],"policies":names})
            scenarios.append({"overhead_bytes":h,"minimum_bytes":cost,
                              "session_choices":choices})
        reports.append({"requests_per_session":k,"fixed_policies":rows,
                        "fixed_policy_pareto":frontier(rows),
                        "aggregate_break_even_overhead":str(Fraction(276*k-452,16)),
                        "session_break_even_overhead":{"no_negation":15*k-26,
                                                       "negation":18*k-29},
                        "scalar_scenarios":scenarios})
    require(horizons[16]==spec["expected"]["full"],"full cost")
    return {"protocol":spec["protocol"],"contract_blob":BLOB,"contract_sha256":digest,
            "role":spec["role"],"certification_effect":"NONE","requests":requests,
            "truth_checks":checks,"horizons":reports,
            "expansion_work":"STRUCTURAL-NODE-VISITS-NOT-RUNTIME",
            "learning":"NOT-MEASURED","audio":"NOT-MEASURED","faults":"NOT-MEASURED",
            "runtime":"NOT-MEASURED"}


if __name__=="__main__":
    print(json.dumps(run(),indent=2))
