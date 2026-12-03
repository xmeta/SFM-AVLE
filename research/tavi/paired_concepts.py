"""Two immutable named unary concepts with relative binding; finite development study."""
from itertools import product
from hashlib import sha256
from pathlib import Path
import json

from . import unified_scope as u
from . import defined_concept as d

PATH=Path(__file__).resolve().with_name("paired_concepts_contract.json")
BLOB="5b479a94fd459534f71f53ded48e1382481b6442"
NAMES=("nu","mu")
require=u.require


def contract():
    raw=PATH.read_bytes()
    require(u.blob(raw)==BLOB,"contract changed")
    c=json.loads(raw)
    require((c["protocol"],c["role"],c["certification_effect"])==
            ("TAVI-PAIRED-CONCEPTS/0.1.0","PUBLIC-DEVELOPMENT-FORMAL-TEXT","NONE"),
            "contract identity")
    for name,pin in c["parents"].items():
        require(u.blob(PATH.with_name(name).read_bytes())==pin,"parent changed: "+name)
    for module,name in ((u,"unified_scope.py"),(d,"defined_concept.py")):
        require(Path(module.__file__).resolve()==PATH.with_name(name).resolve(),"parent module")
    u.contract()
    return c,sha256(raw).hexdigest()


class Session:
    def __init__(self):
        self._definitions={}

    def _parse(self,words,depth,allow_calls):
        i=0
        def take():
            nonlocal i
            require(i<len(words),"truncated")
            w=words[i]
            i+=1
            return w
        def ref(level):
            w=take()
            require(w in u.REF[:level],"unbound reference")
            return level-1-u.REF.index(w)
        def visit(level):
            w=take()
            if w in u.Q:
                require(level<2,"surface binder depth")
                return ("q",u.Q[w],visit(level+1))
            if w in u.OP:
                return (u.OP[w],visit(level),visit(level))
            if w=="no":
                return ("not",visit(level))
            if w in NAMES:
                require(allow_calls and w in self._definitions,"undefined or forbidden call")
                return u.expand(self._definitions[w],ref(level),level)
            require(w in u.ATOM,"unknown atom")
            tag,n=u.ATOM[w]
            return (tag,*(ref(level) for _ in range(n)))
        ast=visit(depth)
        require(i==len(words),"trailing input")
        return ast

    @staticmethod
    def words(message):
        require(type(message) is str,"message")
        words=message.split(" ")
        require(all(words) and len(words)<=64,"frame")
        return words

    def install(self,message):
        words=self.words(message)
        require(len(words)>=3 and words[0]=="di" and words[1] in NAMES,"definition header")
        name=words[1]
        require(name not in self._definitions,"already defined")
        ast=self._parse(words[2:],1,False)
        self._definitions[name]=ast
        return ast

    def request(self,message):
        words=self.words(message)
        require(words[0]=="da","request header")
        return self._parse(words[1:],0,True)


def expected_body(row,arg,local):
    q,op,orientation,neg=row
    p=("p",local)
    r=("r",arg,local) if orientation=="xy" else ("r",local,arg)
    if neg=="p":
        p=("not",p)
    if neg=="r":
        r=("not",r)
    ast=("q","forall" if q=="all" else "exists",(op,p,r))
    return ("not",ast) if neg=="whole" else ast


def body_words(row):
    q,op,orientation,neg=row
    words=["ba" if q=="all" else "bi","ke" if op=="and" else "ko"]
    if neg=="whole":
        words.insert(0,"no")
    if neg=="p":
        words.append("no")
    words.extend(("po","pu"))
    if neg=="r":
        words.append("no")
    words.extend(("ro","tu","pu") if orientation=="xy" else ("ro","pu","tu"))
    return words


def gold_join(a,b,op):
    return a and b if op=="and" else a or b


def gold_quant(q,values):
    return sum(values)==2 if q=="all" else sum(values)>0


def stats():
    return {"messages":0,"tokens":0,"ascii_bytes":0}


def run():
    c,digest=contract()
    pairs=list(product(("all","any"),("and","or"),("none","whole","p","r")))
    quant={"all":"ba","any":"bi"}
    qtag={"all":"forall","any":"exists"}
    opword={"and":"ke","or":"ko"}
    same={"requests":0,"world_cells_per_mode":0,"inline":stats(),"reuse":stats()}
    cross={"requests":0,"world_cells":0,"reuse":stats()}
    same_true=0
    cross_true=0
    for q,op,neg in pairs:
        left=(q,op,"xy",neg)
        right=(q,op,"yx",neg)
        reuse,probe,inline=Session(),Session(),Session()
        for name,row in zip(NAMES,(left,right),strict=True):
            msg=" ".join(["di",name]+body_words(row))
            for s,t in ((reuse,same["reuse"]),(probe,cross["reuse"])):
                require(s.install(msg)==expected_body(row,0,1),"definition structure")
                u.charge(t,msg)
        for oq,oo in product(quant,opword):
            prefix=["da",quant[oq],opword[oo]]
            a=" ".join(prefix+body_words(left)+body_words(right))
            b=" ".join(prefix+["nu","pu","mu","pu"])
            aa,bb=inline.request(a),reuse.request(b)
            expected=("q",qtag[oq],(oo,expected_body(left,0,1),expected_body(right,0,1)))
            require(aa==bb==expected,"same structure")
            u.charge(same["inline"],a)
            u.charge(same["reuse"],b)
            same["requests"]+=1
            for mask in range(256):
                gold=gold_quant(oq,[gold_join(d.gold(left,mask,x),d.gold(right,mask,x),oo)
                                    for x in (0,1)])
                require(u.evaluate(aa,mask,"concept")==u.evaluate(bb,mask,"concept")==gold,"same truth")
                same_true+=gold
                same["world_cells_per_mode"]+=1
        for oq,iq,oo,swap in product(quant,quant,opword,(False,True)):
            a,b=(1,0) if swap else (0,1)
            refs=("tu","pu")
            msg=" ".join(("da",quant[oq],quant[iq],opword[oo],"nu",refs[a],"mu",refs[b]))
            ast=probe.request(msg)
            expected=("q",qtag[oq],("q",qtag[iq],(oo,expected_body(left,a,2),
                                                      expected_body(right,b,2))))
            require(ast==expected,"cross structure")
            u.charge(cross["reuse"],msg)
            cross["requests"]+=1
            for mask in range(256):
                gold=gold_quant(oq,[gold_quant(iq,[gold_join(d.gold(left,mask,(x,z)[a]),
                                      d.gold(right,mask,(x,z)[b]),oo) for z in (0,1)])
                                      for x in (0,1)])
                require(u.evaluate(ast,mask,"concept")==gold,"cross truth")
                cross_true+=gold
                cross["world_cells"]+=1
    result={"pairs":len(pairs),"same":same,"cross":cross}
    require(result==c["expected"],"registered results")
    return {"protocol":c["protocol"],"contract_blob":BLOB,"contract_sha256":digest,
            "role":c["role"],"certification_effect":"NONE","results":result,
            "true_cells":{"same_per_mode":same_true,"cross":cross_true},
            "learning":"NOT-MEASURED","audio":"NOT-MEASURED","faults":"NOT-MEASURED"}


if __name__=="__main__":
    print(json.dumps(run(),indent=2))
