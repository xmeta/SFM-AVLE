"""Unified relative references and capture-free unary definitions (public development)."""
from hashlib import sha1, sha256
from itertools import product
from pathlib import Path
import json

from . import lexical_scope as scope
from . import defined_concept as concept

PATH=Path(__file__).resolve().with_name("unified_scope_contract.json")
BLOB="c33c0b7099738e008862d5ea15d1a6d9b40d0d3b"
Q={"ba":"forall","bi":"exists"}
OP={"ke":"and","ko":"or"}
ATOM={"po":("p",1),"so":("s",1),"ro":("r",2)}
REF=("pu","tu")


def require(ok,detail):
    if not ok:
        raise ValueError(detail)


def blob(raw):
    return sha1(b"blob "+str(len(raw)).encode("ascii")+b"\0"+raw).hexdigest()


def contract():
    raw=PATH.read_bytes()
    require(blob(raw)==BLOB,"contract changed")
    c=json.loads(raw)
    for name,pin in c["parents"].items():
        require(blob(PATH.with_name(name).read_bytes())==pin,"parent changed: "+name)
    return c,sha256(raw).hexdigest()


def expand(node,argument,depth):
    """Map definition level zero to argument; local level one to fresh caller depth."""
    tag=node[0]
    if tag=="q":
        return ("q",node[1],expand(node[2],argument,depth))
    if tag=="not":
        return ("not",expand(node[1],argument,depth))
    if tag in OP.values():
        return (tag,expand(node[1],argument,depth),expand(node[2],argument,depth))
    require(tag in ("p","s","r"),"definition atom")
    require(all(i in (0,1) for i in node[1:]),"definition level")
    return (tag,*(argument if i==0 else depth for i in node[1:]))


class Session:
    def __init__(self):
        self._definition=None

    def _parse(self,message,definition):
        require(type(message) is str,"message")
        words=message.split(" ")
        header=["di","nu"] if definition else ["da"]
        require(all(words) and words[:len(header)]==header and len(words)<=64,"frame")
        i=len(header)
        def take():
            nonlocal i
            require(i<len(words),"truncated")
            token=words[i]
            i+=1
            return token
        def ref(depth):
            word=take()
            require(word in REF[:depth],"unbound reference")
            return depth-1-REF.index(word)
        def visit(depth):
            word=take()
            if word in Q:
                require(depth<2,"surface binder depth")
                return ("q",Q[word],visit(depth+1))
            if word in OP:
                return (OP[word],visit(depth),visit(depth))
            if word=="no":
                return ("not",visit(depth))
            if word=="nu":
                require(not definition and self._definition is not None,"undefined or recursive call")
                return expand(self._definition,ref(depth),depth)
            require(word in ATOM,"unknown atom")
            tag,n=ATOM[word]
            return (tag,*(ref(depth) for _ in range(n)))
        result=visit(1 if definition else 0)
        require(i==len(words),"trailing input")
        return result

    def install(self,message):
        require(self._definition is None,"already defined")
        result=self._parse(message,True)
        self._definition=result
        return result

    def request(self,message):
        return self._parse(message,False)


def evaluate(ast,mask,world,env=()):
    require(world in ("scope","concept") and type(mask) is int and
            0<=mask<(64 if world=="scope" else 256),"world")
    def visit(node,bindings):
        tag=node[0]
        if tag=="q":
            vals=[visit(node[2],bindings+(x,)) for x in (0,1)]
            return all(vals) if node[1]=="forall" else any(vals)
        if tag=="not":
            return not visit(node[1],bindings)
        if tag in OP.values():
            a,b=visit(node[1],bindings),visit(node[2],bindings)
            return a and b if tag=="and" else a or b
        if tag=="p":
            bit=bindings[node[1]]
        elif tag=="s":
            require(world=="concept","S outside scope world")
            bit=2+bindings[node[1]]
        elif tag=="r":
            bit=(2 if world=="scope" else 4)+2*bindings[node[1]]+bindings[node[2]]
        else:
            raise ValueError("atom")
        return bool((mask>>bit)&1)
    return visit(ast,env)


def normalized(node):
    """Adapt parent structural gold labels, not candidate parser output."""
    tag=node[0]
    if tag=="q":
        return ("q",{"all":"forall","any":"exists"}[node[1]],normalized(node[2]))
    if tag=="not":
        return ("not",normalized(node[1]))
    if tag in OP.values():
        return (tag,normalized(node[1]),normalized(node[2]))
    return node


def concept_surface(c,row,context=None,mode="definition"):
    msg=concept.surface(c,row,context,mode)
    words=msg.split(" ")
    start=2 if mode=="definition" else 5
    if mode!="reuse":
        words[start:]=[{"pu":"tu","tu":"pu"}.get(w,w) for w in words[start:]]
    return " ".join(words)


def charge(stats,msg):
    stats["messages"]+=1
    stats["tokens"]+=len(msg.split(" "))
    stats["ascii_bytes"]+=len(msg.encode("ascii"))


def run():
    c,digest=contract()
    cs,_=scope.contract()
    cc,_=concept.contract()
    p=cs["population"]
    rows=list(product(p["quantifiers"],p["quantifiers"],p["shapes"],
                      map(tuple,p["argument_pairs"]),p["connectives"],p["negations"]))
    sr={"messages":0,"tokens":0,"ascii_bytes":0}
    worlds=0
    seen=set()
    for row in rows:
        msg=scope.surface(cs,"relative",row)
        require(msg not in seen,"scope collision")
        seen.add(msg)
        ast=Session().request(msg)
        require(ast==scope.tree(row),"scope structure")
        charge(sr,msg)
        for mask in range(64):
            require(evaluate(ast,mask,"scope")==scope.gold(row,mask),"scope truth")
            worlds+=1
    scoped={"structures":sr["messages"],"world_cells":worlds,
            "tokens":sr["tokens"],"ascii_bytes":sr["ascii_bytes"]}
    p=cc["population"]
    concepts=list(product(p["quantifiers"],p["connectives"],p["orientations"],p["negations"]))
    contexts=list(product(p["quantifiers"],p["connectives"]))
    counts={m:{"messages":0,"tokens":0,"ascii_bytes":0} for m in ("inline","reuse")}
    opens=requests=worlds=0
    definitions=set()
    inlines=set()
    for row in concepts:
        session=Session()
        msg=concept_surface(cc,row)
        require(msg not in definitions,"definition collision")
        definitions.add(msg)
        body=session.install(msg)
        expected=normalized(concept.expected_ast(row))
        require(body==expected,"definition structure")
        charge(counts["reuse"],msg)
        for mask,x in product(range(256),(0,1)):
            require(evaluate(body,mask,"concept",(x,))==concept.gold(row,mask,x),"open truth")
            opens+=1
        for ctx in contexts:
            q,op=ctx
            gold_ast=("q",{"all":"forall","any":"exists"}[q],(op,("s",0),expected))
            for mode in counts:
                msg=concept_surface(cc,row,ctx,mode)
                if mode=="inline":
                    require(msg not in inlines,"inline collision")
                    inlines.add(msg)
                ast=session.request(msg)
                require(ast==gold_ast,"request structure")
                charge(counts[mode],msg)
                for mask in range(256):
                    require(evaluate(ast,mask,"concept")==concept.gold_request(row,ctx,mask),"request truth")
            requests+=1
            worlds+=256
    defined={"concepts":len(definitions),"open_cells":opens,"requests":requests,
             "world_cells_per_mode":worlds,**counts}
    session=Session()
    session.install("di nu bi ro tu pu")
    probes=checks=0
    for outer,inner,arg in product(Q,Q,REF):
        msg=" ".join(("da",outer,inner,"nu",arg))
        ast=session.request(msg)
        slot=0 if arg=="tu" else 1
        require(ast==("q",Q[outer],("q",Q[inner],("q","exists",("r",slot,2)))),"capture structure")
        for mask in range(256):
            # Independent coordinate formula: R is at offset four.
            outer_values=[]
            for x in (0,1):
                inner_values=[]
                for z in (0,1):
                    value=(x,z)[slot]
                    inner_values.append(any(bool(mask & (1<<(4+2*value+y))) for y in (0,1)))
                outer_values.append(sum(inner_values)==2 if inner=="ba" else sum(inner_values)>0)
            gold=sum(outer_values)==2 if outer=="ba" else sum(outer_values)>0
            require(evaluate(ast,mask,"concept")==gold,"capture truth")
            checks+=1
        probes+=1
    results={"scope":scoped,"concept":defined,"capture":{"structures":probes,"world_cells":checks}}
    require(results==c["expected"],"registered results")
    return {"protocol":c["protocol"],"contract_sha256":digest,"contract_blob":BLOB,
            "evidence_role":c["role"],"certification_effect":"NONE","results":results,
            "learning":"NOT-MEASURED","audio":"NOT-MEASURED","faults":"NOT-MEASURED"}


if __name__=="__main__":
    print(json.dumps(run(),indent=2))
