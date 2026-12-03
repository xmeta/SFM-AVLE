"""Three distinct binders on A,A,B; named and positional research registers."""
from itertools import product

QUANTS={"ve":"forall","se":"exists"}
DOMAINS={"de":"A","di":"B"}
NAMES=("pu","tu","mu","nu")
BINDERS={"ba":("A","forall"),"bi":("A","exists"),
         "ca":("B","forall"),"ci":("B","exists")}
REFS=NAMES[:3]


def require(ok,detail):
    if not ok:
        raise ValueError(detail)


def validate(meaning):
    require(type(meaning) is tuple and len(meaning)==3,"invalid meaning")
    binders,args,neg=meaning
    require(type(binders) is tuple and len(binders)==3 and
            all(type(x) is tuple and len(x)==2 and x[0] in ("A","B")
                and x[1] in QUANTS.values() for x in binders),"invalid binders")
    require(sorted(d for d,q in binders)==["A","A","B"],"invalid domain census")
    require(type(args) is tuple and len(args)==3 and
            all(type(i) is int for i in args) and set(args)=={0,1,2}
            and type(neg) is bool,"invalid arguments/negation")
    return meaning


def encode(mode,meaning,names=None):
    binders,args,neg=validate(meaning)
    require(mode in ("named","position"),"invalid register")
    words=["da"]+["no"]*neg
    if mode=="named":
        names=REFS if names is None else names
        require(type(names) is tuple and len(names)==3 and
                all(x in NAMES for x in names) and len(set(names))==3,"invalid names")
        for (d,q),name in zip(binders,names,strict=True):
            words.extend((next(k for k,v in QUANTS.items() if v==q),
                          name,next(k for k,v in DOMAINS.items() if v==d)))
    else:
        require(names is None,"position register has no aliases")
        names=REFS
        words.extend(next(k for k,v in BINDERS.items() if v==b) for b in binders)
    return " ".join(words+["ro"]+[names[i] for i in args])


def decode(mode,text):
    require(mode in ("named","position") and type(text) is str,"invalid input")
    words=text.split(" ")
    require(all(words) and words[0]=="da" and words.count("ro")==1,"invalid message")
    neg=len(words)>1 and words[1]=="no"
    start=2 if neg else 1
    end=words.index("ro")
    prefix,body=words[start:end],words[end+1:]
    if mode=="named":
        require(len(prefix)==9,"invalid binder count")
        names=[]
        binders=[]
        for j in range(0,9,3):
            q,v,d=prefix[j:j+3]
            require(q in QUANTS and d in DOMAINS and v in NAMES and
                    v not in names,"invalid named binder")
            names.append(v)
            binders.append((DOMAINS[d],QUANTS[q]))
    else:
        require(len(prefix)==3 and all(x in BINDERS for x in prefix),"invalid position binder")
        binders=[BINDERS[x] for x in prefix]
        names=REFS
    require(all(v in names for v in body),"unbound argument")
    return validate((tuple(binders),tuple(names.index(v) for v in body),neg))


def interpret(mode,text,domains,relation):
    binders,args,neg=decode(mode,text)
    require(type(domains) is dict and set(domains)=={"A","B"},"invalid domains")
    require(all(type(v) is tuple and v and all(type(x) is str and x for x in v)
                and len(set(v))==len(v) for v in domains.values()),"invalid members")
    require(not set(domains["A"]) & set(domains["B"]),"overlapping domains")
    required=set(product(*(domains[binders[i][0]] for i in args)))
    require(type(relation) is dict and set(relation)==required and
            all(type(v) is bool for v in relation.values()),"invalid relation")
    env=[None]*3
    def rec(i):
        if i==3:
            return relation[tuple(env[j] for j in args)]
        d,q=binders[i]
        values=[]
        for v in domains[d]:
            env[i]=v
            values.append(rec(i+1))
        return all(values) if q=="forall" else any(values)
    return rec(0)!=neg
