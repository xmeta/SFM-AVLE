"""Frozen same-domain binding census and independent shared-world oracle."""
from itertools import permutations,product
from hashlib import sha1,sha256
from pathlib import Path
import json

from research.tavi import position_binding as candidate

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PIN="fd1c9e608ebe7f8776386f4dc016773e9d6ddfdf"


def require(ok,detail):
    if not ok:
        raise ValueError(detail)


def blob(raw):
    return sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def contract():
    raw=(HERE/"position_binding_contract.json").read_bytes()
    require(blob(raw)==PIN,"contract changed")
    c=json.loads(raw)
    for path,pin in c["parents"].items():
        require(blob((ROOT/path).read_bytes())==pin,"parent changed: "+path)
    return c,sha256(raw).hexdigest()


def structures(c):
    p=c["population"]
    for ds,qs,args,neg in product(p["binder_domain_orders"],
                                  product(p["quantifiers"],repeat=3),
                                  permutations(range(3)),p["negations"]):
        yield tuple(zip(ds,qs,strict=True)),args,neg


def surface(c,mode,meaning,names=None):
    binders,args,neg=meaning
    lex=c["representations"][mode]
    words=[lex["act"]]+([lex["negation"]] if neg else [])
    if mode=="named":
        refs=tuple(lex["variables"][:3]) if names is None else names
        for (d,q),v in zip(binders,refs,strict=True):
            words.extend((lex["quantifiers"][q],v,lex["domains"][d]))
    else:
        refs=lex["references"]
        words.extend(lex["binders"][d][q] for d,q in binders)
    return " ".join(words+[lex["relation"]]+[refs[i] for i in args])


def signature(meaning):
    binders,args,_=meaning
    return tuple(binders[i][0] for i in args)


def relation(sig,domains,mask):
    return {row:bool(mask&(1<<i))
            for i,row in enumerate(product(*(domains[d] for d in sig)))}


def gold(meaning,rel,domains):
    """Project satisfying relation tuples in argument order, not candidate env order."""
    binders,args,neg=meaning
    remaining=list(args)
    valid={row for row,truth in rel.items() if truth}
    for i in reversed(range(3)):
        d,q=binders[i]
        pos=remaining.index(i)
        counts={}
        for row in valid:
            key=row[:pos]+row[pos+1:]
            counts[key]=counts.get(key,0)+1
        valid={row for row,count in counts.items()
               if q=="exists" or count==len(domains[d])}
        remaining.pop(pos)
    return (() in valid)!=neg


def swap_a(meaning):
    binders,args,neg=meaning
    x,y=[i for i,(d,q) in enumerate(binders) if d=="A"]
    return binders,tuple(y if j==x else x if j==y else j for j in args),neg


def run():
    c,pin=contract()
    p=c["population"]
    domains={d:tuple(d+str(i) for i in range(p["domain_size"])) for d in p["domains"]}
    rows=list(structures(c))
    require(len(rows)==len(set(rows))==p["structures"],"structure census")
    worlds={sig:[relation(sig,domains,m) for m in range(p["worlds_per_structure"])]
            for sig in {signature(row) for row in rows}}
    modes={m:{"structures":0,"world_cells":0,"tokens":0,"ascii_bytes":0,
              "alpha_status":"TESTED-INCLUDES-CANONICAL" if m=="named" else "NOT-APPLICABLE",
              "alpha_matches":0 if m=="named" else None} for m in c["representations"]}
    seen={m:set() for m in modes}
    truth={}
    for meaning in rows:
        msgs={}
        for mode,stats in modes.items():
            msg=surface(c,mode,meaning)
            require(candidate.encode(mode,meaning)==msg,"registered surface mismatch")
            require(candidate.decode(mode,msg)==meaning,"structure mismatch")
            require(msg not in seen[mode],"surface collision")
            seen[mode].add(msg)
            msgs[mode]=msg
            stats["structures"]+=1
            stats["tokens"]+=len(msg.split())
            stats["ascii_bytes"]+=len(msg.encode("ascii"))
        for names in permutations(c["representations"]["named"]["variables"],3):
            msg=surface(c,"named",meaning,names)
            require(candidate.encode("named",meaning,names)==msg and
                    candidate.decode("named",msg)==meaning,"alpha mismatch")
            modes["named"]["alpha_matches"]+=1
        values=[]
        for rel in worlds[signature(meaning)]:
            expected=gold(meaning,rel,domains)
            values.append(expected)
            for mode,msg in msgs.items():
                require(candidate.interpret(mode,msg,domains,rel)==expected,"truth mismatch")
                modes[mode]["world_cells"]+=1
        truth[meaning]=tuple(values)
    pairs=changes=discriminated=0
    for meaning in rows:
        other=swap_a(meaning)
        require(other in truth and other!=meaning and signature(other)==signature(meaning)
                and swap_a(other)==meaning,"invalid contrast pair")
        if meaning<other:
            pairs+=1
            diff=sum(a!=b for a,b in zip(truth[meaning],truth[other],strict=True))
            changes+=diff
            discriminated+=bool(diff)
    for stats in modes.values():
        stats["with_one_byte_framing"]=stats["ascii_bytes"]+len(rows)
    return {"protocol":c["protocol"],"contract_sha256":pin,"role":c["role"],
            "certification_effect":"NONE","candidates":modes,
            "structures":len(rows),"worlds_per_structure":p["worlds_per_structure"],
            "same_signature_swap":{"structural_pairs":pairs,
                                   "pair_world_cells":pairs*p["worlds_per_structure"],
                                   "truth_changed":changes,
                                   "pairs_with_truth_change":discriminated},
            "learning":"NOT-MEASURED","audio":"NOT-MEASURED",
            "faults":"NOT-MEASURED","runtime_closure":"NOT-MEASURED"}


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
