"""Finite conformance and communication comparison for compositional arity."""
from hashlib import sha1,sha256
from itertools import permutations,product
from pathlib import Path
import json

from research.tavi import arity

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PIN="2baaaab57d6384b5b03ab3a5acef1cd2d8498302"


def require(ok,detail):
    if not ok:
        raise ValueError(detail)


def blob(raw):
    return sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def contract():
    raw=(HERE/"arity_contract.json").read_bytes()
    require(blob(raw)==PIN,"contract changed")
    c=json.loads(raw)
    parent=c["parent"]
    require(blob((ROOT/parent["path"]).read_bytes())==parent["blob"],"parent changed")
    return c,sha256(raw).hexdigest()


def structures(c,n):
    ds=c["semantics"]["domains"][:n]
    for order,args,qs,neg in product(permutations(ds),permutations(ds),
                                    product(c["semantics"]["quantifiers"],repeat=n),
                                    (False,True)):
        yield tuple(zip(order,qs)),args,neg


def surface(c,mode,meaning,names=None):
    lex=c["representations"][mode]
    binders,args,neg=meaning
    words=[lex["act"]]+([lex["negation"]] if neg else [])
    if mode=="explicit":
        mapping=dict(zip(c["semantics"]["domains"],names or lex["variables"][:len(args)]))
        for d,q in binders:
            words.extend((lex["quantifiers"][q],mapping[d],lex["domains"][d]))
    else:
        mapping=lex["arguments"]
        words.extend(lex["binders"][d][q] for d,q in binders)
    return " ".join(words+[lex["relation"]]+[mapping[d] for d in args])


def gold(meaning,mask,ds):
    """Relational projection and fiber counts, independent of recursive interpreter."""
    binders,_,neg=meaning
    remaining=list(ds)
    valid={v for i,v in enumerate(product((0,1),repeat=len(ds))) if mask & (1<<i)}
    for d,q in reversed(binders):
        k=remaining.index(d)
        counts={}
        for row in valid:
            key=row[:k]+row[k+1:]
            counts[key]=counts.get(key,0)+1
        valid={row for row,count in counts.items() if q=="exists" or count==2}
        remaining.pop(k)
    return (() in valid)!=neg


def relation(args,ds,mask):
    # The mask indexes the canonical coordinate order of this signature.
    return {tuple(d+str(dict(zip(ds,coords))[d]) for d in args):bool(mask&(1<<i))
            for i,coords in enumerate(product((0,1),repeat=len(ds)))}


def run():
    c,pin=contract()
    results={}
    for n in c["semantics"]["arities"]:
        ds=c["semantics"]["domains"][:n]
        domains={d:(d+"0",d+"1") for d in ds}
        rows=list(structures(c,n))
        modes={m:{"structures":0,"world_cells":0,"tokens":0,"ascii_bytes":0,
                  "alpha_matches":0} for m in c["representations"]}
        seen={m:set() for m in modes}
        for meaning in rows:
            _,args,_=meaning
            messages={}
            for mode,stats in modes.items():
                msg=surface(c,mode,meaning)
                require(arity.encode(mode,meaning)==msg,"registered spelling mismatch")
                require(msg not in seen[mode],"surface collision")
                seen[mode].add(msg)
                require(arity.decode(mode,msg)==meaning,"structural mismatch")
                messages[mode]=msg
                stats["structures"]+=1
                stats["tokens"]+=len(msg.split())
                stats["ascii_bytes"]+=len(msg.encode("ascii"))
            for names in permutations(c["representations"]["explicit"]["variables"],n):
                msg=surface(c,"explicit",meaning,names)
                require(arity.encode("explicit",meaning,names)==msg and
                        arity.decode("explicit",msg)==meaning,"alpha mismatch")
                modes["explicit"]["alpha_matches"]+=1
            for mask in range(1<<(2**n)):
                expected=gold(meaning,mask,ds)
                rel=relation(args,ds,mask)
                for mode,msg in messages.items():
                    require(arity.interpret(mode,msg,domains,rel)==expected,"truth mismatch")
                    modes[mode]["world_cells"]+=1
        for stats in modes.values():
            stats["with_one_byte_framing"]=stats["ascii_bytes"]+len(rows)
        results[str(n)]={"structures":len(rows),"worlds_per_structure":1<<(2**n),
                         "candidates":modes}
    return {"protocol":c["protocol"],"contract_sha256":pin,
            "evidence_role":c["evidence_role"],"certification_effect":"NONE",
            "arities":results,"learning":"NOT-MEASURED","audio":"NOT-MEASURED",
            "runtime_closure":"NOT-MEASURED","faults":"NOT-MEASURED",
            "scope":"Formal finite census, no class-optimality or participant generalization."}


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
