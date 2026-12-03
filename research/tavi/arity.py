"""Compositional two/three-place scope registers; separate from frozen Tavi."""
from itertools import product

DOMAINS = ("A", "B", "C")
QUANTS = {"ve":"forall", "se":"exists"}
DOMAIN_TOKENS = {"de":"A", "di":"B", "du":"C"}
VARS = ("pu","tu","mu","nu")
FUSED = {"ba":("A","forall"),"bi":("A","exists"),
         "ca":("B","forall"),"ci":("B","exists"),
         "ga":("C","forall"),"gi":("C","exists")}
REFS = dict(zip(VARS[:3],DOMAINS))


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def validate(meaning):
    require(type(meaning) is tuple and len(meaning)==3,"invalid meaning")
    binders,args,neg=meaning
    require(type(binders) is tuple and len(binders) in (2,3),"invalid arity")
    require(all(type(b) is tuple and len(b)==2 and b[1] in QUANTS.values()
                for b in binders),"invalid quantifier")
    domains=tuple(d for d,q in binders)
    require(set(domains)==set(DOMAINS[:len(binders)])
            and len(set(domains))==len(binders),"invalid domain bindings")
    require(type(args) is tuple and len(args)==len(binders) and set(args)==set(domains)
            and type(neg) is bool,"invalid arguments/negation")
    return meaning


def encode(mode,meaning,names=None):
    binders,args,neg=validate(meaning)
    require(mode in ("explicit","fused"),"invalid register")
    words=["da"]+["no"]*neg
    if mode=="explicit":
        names=VARS[:len(binders)] if names is None else names
        require(type(names) is tuple and len(names)==len(binders)
                and len(set(names))==len(names) and all(v in VARS for v in names),
                "invalid variable names")
        name=dict(zip(DOMAINS,names))
        for d,q in binders:
            words.extend((next(k for k,v in QUANTS.items() if v==q),
                          name[d],next(k for k,v in DOMAIN_TOKENS.items() if v==d)))
        words.extend(("ro",*(name[d] for d in args)))
    else:
        require(names is None,"fused register has no variable aliases")
        words.extend(next(k for k,v in FUSED.items() if v==b) for b in binders)
        words.extend(("ro",*(next(k for k,v in REFS.items() if v==d) for d in args)))
    return " ".join(words)


def decode(mode,text):
    require(mode in ("explicit","fused") and type(text) is str,"invalid input")
    words=text.split(" ")
    require(words[0]=="da" and all(words) and words.count("ro")==1,"invalid message")
    neg=len(words)>1 and words[1]=="no"
    start=2 if neg else 1
    end=words.index("ro")
    require(end>start,"missing binders")
    prefix=words[start:end]
    body=words[end+1:]
    bindings={}
    binders=[]
    if mode=="explicit":
        require(len(prefix) in (6,9),"invalid binder count")
        for i in range(0,len(prefix),3):
            q,v,d=prefix[i:i+3]
            require(q in QUANTS and v in VARS and v not in bindings and d in DOMAIN_TOKENS,
                    "invalid explicit binder")
            bindings[v]=DOMAIN_TOKENS[d]
            binders.append((bindings[v],QUANTS[q]))
    else:
        require(len(prefix) in (2,3) and all(b in FUSED for b in prefix),
                "invalid fused binders")
        binders=[FUSED[b] for b in prefix]
        bindings={k:v for k,v in REFS.items() if v in {d for d,q in binders}}
    require(all(v in bindings for v in body),"unbound argument")
    return validate((tuple(binders),tuple(bindings[v] for v in body),neg))


def interpret(mode,text,domains,relation):
    binders,args,neg=decode(mode,text)
    require(type(domains) is dict and set(domains)==set(args),"invalid domains")
    require(all(type(v) is tuple and v and all(type(x) is str and x for x in v)
                and len(v)==len(set(v)) for v in domains.values()),"invalid members")
    members=[x for v in domains.values() for x in v]
    require(len(members)==len(set(members)),"overlapping domains")
    keys=set(product(*(domains[d] for d in args)))
    require(type(relation) is dict and set(relation)==keys
            and all(type(x) is bool for x in relation.values()),"invalid relation")
    env={}
    def rec(i):
        if i==len(binders):
            return relation[tuple(env[d] for d in args)]
        d,q=binders[i]
        values=[]
        for x in domains[d]:
            env[d]=x
            values.append(rec(i+1))
        return all(values) if q=="forall" else any(values)
    return rec(0)!=neg
