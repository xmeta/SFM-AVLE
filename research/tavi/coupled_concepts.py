"""Matched coupled-variable formulas: direct depth-three syntax vs named reuse."""
from itertools import product
from hashlib import sha256
from pathlib import Path
import json

from . import paired_concepts as p

u=p.u
d=p.d
require=p.require
PATH=Path(__file__).resolve().with_name("coupled_concepts_contract.json")
BLOB="609dcbe8e328c402e89c7015986fa8824e27d6c1"
REFS=("pu","tu","vu")


def contract():
    raw=PATH.read_bytes()
    require(u.blob(raw)==BLOB,"contract changed")
    c=json.loads(raw)
    require((c["protocol"],c["role"],c["certification_effect"])==
            ("TAVI-COUPLED-CONCEPTS/0.1.0","PUBLIC-DEVELOPMENT-FORMAL-TEXT","NONE"),
            "contract identity")
    for name,pin in c["parents"].items():
        require(u.blob(PATH.with_name(name).read_bytes())==pin,"parent changed: "+name)
    require(Path(p.__file__).resolve()==PATH.with_name("paired_concepts.py").resolve(),
            "parent module")
    p.contract()
    return c,sha256(raw).hexdigest()


def inline(message):
    """Definition-free prefix parser with at most three active binders."""
    words=p.Session.words(message)
    require(words[0]=="da","request header")
    i=1
    def take():
        nonlocal i
        require(i<len(words),"truncated")
        w=words[i]
        i+=1
        return w
    def ref(depth):
        w=take()
        require(w in REFS[:depth],"unbound reference")
        return depth-1-REFS.index(w)
    def visit(depth):
        w=take()
        if w in u.Q:
            require(depth<3,"surface binder depth")
            return ("q",u.Q[w],visit(depth+1))
        if w in u.OP:
            return (u.OP[w],visit(depth),visit(depth))
        if w=="no":
            return ("not",visit(depth))
        require(w in u.ATOM,"unknown atom")
        tag,n=u.ATOM[w]
        return (tag,*(ref(depth) for _ in range(n)))
    ast=visit(0)
    require(i==len(words),"trailing input")
    return ast


def inline_body(row,arg):
    # Parent body's tu names the free parameter, pu the local binder.
    # At depth three, caller slots 0/1 are vu/tu, respectively.
    require(arg in (0,1),"caller slot")
    return [("vu" if arg==0 else "tu") if w=="tu" else w for w in p.body_words(row)]


def gold_matrix(left,right,op,a,b,mask):
    """Independent direct-coordinate formula, before the caller quantifiers."""
    uncoupled=[]
    linked=[]
    for x in (0,1):
        row=[]
        linked_row=[]
        for z in (0,1):
            args=(x,z)
            v=p.gold_join(d.gold(left,mask,args[a]),d.gold(right,mask,args[b]),op)
            row.append(v)
            linked_row.append(v and bool(mask & (1<<(4+2*x+z))))
        uncoupled.append(tuple(row))
        linked.append(tuple(linked_row))
    return tuple(linked),tuple(uncoupled)


def rectangle(points):
    return points=={(x,z) for x in {a for a,_ in points} for z in {b for _,b in points}}


def nonseparable(matrix):
    """Neither a conjunction nor a disjunction of two arbitrary unary functions."""
    universe=set(product((0,1),repeat=2))
    true={(x,z) for x,z in universe if matrix[x][z]}
    return not rectangle(true) and not rectangle(universe-true)


def close_matrix(matrix,outer,inner):
    return p.gold_quant(outer,[p.gold_quant(inner,row) for row in matrix])


def run():
    c,digest=contract()
    pairs=list(product(("all","any"),("and","or"),("none","whole","p","r")))
    quant={"all":"ba","any":"bi"}
    qtag={"all":"forall","any":"exists"}
    opword={"and":"ke","or":"ko"}
    result={"pairs":len(pairs),"requests":0,"world_cells_per_mode":0,
            "inline":p.stats(),"reuse":p.stats()}
    diagnostic={"nonseparable_matrices":0,"linked_truth_changed":0,"true_cells":0}
    vectors=set()
    for q,op,neg in pairs:
        left=(q,op,"xy",neg)
        right=(q,op,"yx",neg)
        session=p.Session()
        for name,row in zip(p.NAMES,(left,right),strict=True):
            msg=" ".join(["di",name]+p.body_words(row))
            require(session.install(msg)==p.expected_body(row,0,1),"definition structure")
            u.charge(result["reuse"],msg)
        for oq,iq,oo,swap in product(quant,quant,opword,(False,True)):
            a,b=(1,0) if swap else (0,1)
            prefix=["da",quant[oq],quant[iq],"ke","ro","tu","pu",opword[oo]]
            imsg=" ".join(prefix+inline_body(left,a)+inline_body(right,b))
            refs=("tu","pu")
            rmsg=" ".join(prefix+["nu",refs[a],"mu",refs[b]])
            ia,ra=inline(imsg),session.request(rmsg)
            expected=("q",qtag[oq],("q",qtag[iq],("and",("r",0,1),
                       (oo,p.expected_body(left,a,2),p.expected_body(right,b,2)))))
            require(ia==ra==expected,"coupled structure")
            u.charge(result["inline"],imsg)
            u.charge(result["reuse"],rmsg)
            result["requests"]+=1
            values=[]
            for mask in range(256):
                linked,unlinked=gold_matrix(left,right,oo,a,b,mask)
                truth=close_matrix(linked,oq,iq)
                require(u.evaluate(ia,mask,"concept")==u.evaluate(ra,mask,"concept")==truth,
                        "coupled truth")
                result["world_cells_per_mode"]+=1
                diagnostic["nonseparable_matrices"]+=nonseparable(linked)
                diagnostic["linked_truth_changed"]+=truth!=close_matrix(unlinked,oq,iq)
                diagnostic["true_cells"]+=truth
                values.append(truth)
            vectors.add(tuple(values))
    require(result==c["expected"],"registered costs and census")
    diagnostic["distinct_truth_vectors"]=len(vectors)
    return {"protocol":c["protocol"],"contract_blob":BLOB,"contract_sha256":digest,
            "role":c["role"],"certification_effect":"NONE","results":result,
            "diagnostics":diagnostic,"surface_binder_depth":{"inline":3,"reuse":2},
            "learning":"NOT-MEASURED","audio":"NOT-MEASURED","faults":"NOT-MEASURED"}


if __name__=="__main__":
    print(json.dumps(run(),indent=2))
