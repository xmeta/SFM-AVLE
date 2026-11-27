"""PAIR-SCOPE/0.1.0: finite typed scope development census, not formal CMR."""
from __future__ import annotations

import argparse
import itertools
import re
from pathlib import Path

from . import decoder_trial as trial, local_decoder as local

PROTOCOL="PAIR-SCOPE/0.1.0"
LANGS=("ja","en","mini")
PREDICATES=("see","help")
ORDERS=("xy","yx")
NAMES=(("x","y"),("u","v"))
# Each world is a relation on A x B for the fixed predicate/direction.
# For direction yx, bit (i,j) asserts R(B_j,A_i), not R(A_i,B_j).
RULES={
    "ja":"A、Bは互いに素な非空の領域（各2人）。各量化表現は後続全体を束縛する。外側の否定は文全体に作用する。記号は束縛変数であり固有名ではない。",
    "en":"A and B are disjoint nonempty domains of two people each. Quantifiers bind the entire following expression. Outer negation negates the whole sentence. Variables are bound, not proper names.",
    "mini":"A and B are disjoint domains of two people each. all VAR DOMAIN and ex VAR DOMAIN are universal and existential quantifiers, in outer-to-inner prefix order. : starts the atomic body. vek=see, lum=help; subject precedes predicate and object follows it. not negates the whole expression. Variables are bound, not names.",
}


def require(ok,message):
    if not ok:
        raise ValueError(message)


def ast(predicate,direction,scope,negated):
    require(predicate in PREDICATES and direction in ORDERS and scope in ORDERS
            and type(negated) is bool,"invalid scope AST")
    return {"schema":"sfm-avle-scope-ast/v1","predicate":predicate,
            "arguments":list(direction),
            "quantifiers":[{"kind":"forall" if v=="x" else "exists","var":v,
                            "domain":"A" if v=="x" else "B"} for v in scope],
            "outer_negation":negated}


def axes(value):
    require(isinstance(value,dict) and set(value)=={"schema","predicate","arguments",
            "quantifiers","outer_negation"} and value["schema"]=="sfm-avle-scope-ast/v1",
            "invalid AST fields")
    require(isinstance(value["arguments"],list) and len(value["arguments"])==2 and
            all(isinstance(v,str) for v in value["arguments"]),"invalid arguments")
    qs=value["quantifiers"]
    require(isinstance(qs,list) and len(qs)==2 and all(isinstance(q,dict)
            and isinstance(q.get("var"),str) for q in qs),"invalid quantifiers")
    p,d,s,n=value["predicate"],"".join(value["arguments"]),"".join(q["var"] for q in qs),value["outer_negation"]
    require(value==ast(p,d,s,n),"invalid binding, type or quantifier")
    return p,d,s,n


def evaluate(value,mask):
    """Explicit recursive quantifier evaluation over two-element domains."""
    p,d,s,n=axes(value)
    require(type(mask) is int and 0<=mask<16,"invalid world mask")
    env={}
    def rec(i):
        if i==2:
            return bool(mask & (1<<(2*env["x"]+env["y"])))
        v=s[i]
        results=[]
        for k in range(2):
            env[v]=k
            results.append(rec(i+1))
        return all(results) if v=="x" else any(results)
    result=rec(0)
    return not result if n else result


def encode(lang,value,names=("x","y")):
    p,d,s,n=axes(value)
    require(lang in LANGS and names in NAMES,"unsupported rendering")
    x,y=names
    rename={"x":x,"y":y}
    a,b=(rename[v] for v in d)
    if lang=="mini":
        qs={"x":f"all {x} A","y":f"ex {y} B"}
        return ("not " if n else "")+" ".join(qs[v] for v in s)+" : "+a+" "+("vek" if p=="see" else "lum")+" "+b
    if lang=="en":
        qs={"x":f"for every {x} in A, ","y":f"there exists {y} in B such that "}
        text="".join(qs[v] for v in s)+a+" "+("sees" if p=="see" else "helps")+" "+b+"."
        return ("It is not the case that: " if n else "")+text
    qs={"x":f"Aの各{x}について、","y":f"Bの少なくとも一人{y}が存在し、"}
    return ("次の文は成り立たない：" if n else "")+"".join(qs[v] for v in s)+a+"が"+b+"を"+("見る" if p=="see" else "助ける")+"。"


def decode(lang,surface):
    """Grammar recognizer, not a lookup by corpus row or encode()."""
    require(lang in LANGS and isinstance(surface,str),"invalid surface input")
    patterns={
        "mini":r"(?P<n>not )?(?P<q1>(?:all|ex) [xyuv] [AB]) (?P<q2>(?:all|ex) [xyuv] [AB]) : (?P<a>[xyuv]) (?P<p>vek|lum) (?P<b>[xyuv])",
        "en":r"(?P<n>It is not the case that: )?(?P<q1>(?:for every [xyuv] in A, |there exists [xyuv] in B such that ))(?P<q2>(?:for every [xyuv] in A, |there exists [xyuv] in B such that ))(?P<a>[xyuv]) (?P<p>sees|helps) (?P<b>[xyuv])\.",
        "ja":r"(?P<n>次の文は成り立たない：)?(?P<q1>(?:Aの各[xyuv]について、|Bの少なくとも一人[xyuv]が存在し、))(?P<q2>(?:Aの各[xyuv]について、|Bの少なくとも一人[xyuv]が存在し、))(?P<a>[xyuv])が(?P<b>[xyuv])を(?P<p>見る|助ける)。",
    }
    m=re.fullmatch(patterns[lang],surface)
    require(m is not None,"invalid surface grammar")
    bindings={}
    order=[]
    for key in ("q1","q2"):
        q=m[key]
        if lang=="mini":
            quant,var,domain=q.split()
            require((quant,domain) in (("all","A"),("ex","B")),"invalid quantifier type")
        elif lang=="en":
            parts=q.split()
            domain="A" if q.startswith("for every ") else "B"
            var=parts[2]
        else:
            domain=q[0]
            var=q[3] if domain=="A" else q[len("Bの少なくとも一人")]
        canon="x" if domain=="A" else "y"
        require(var not in bindings and canon not in order,"duplicate binding")
        bindings[var]=canon
        order.append(canon)
    require(tuple(next(k for k,v in bindings.items() if v==c) for c in ("x","y")) in NAMES,
            "unsupported variable naming")
    require(m["a"] in bindings and m["b"] in bindings,"unbound argument")
    direction=bindings[m["a"]]+bindings[m["b"]]
    p="see" if m["p"] in ("vek","sees","見る") else "help"
    return ast(p,direction,"".join(order),m["n"] is not None)


def build():
    items=[]
    for i,(p,d,s,n) in enumerate(itertools.product(PREDICATES,ORDERS,ORDERS,(False,True))):
        value=ast(p,d,s,n)
        surfaces={}
        for lang in LANGS:
            surfaces[lang]={"base":encode(lang,value),"alpha":encode(lang,value,NAMES[1])}
            require(all(decode(lang,v)==value for v in surfaces[lang].values()),"roundtrip mismatch")
        items.append({"id":f"scope-{i:02d}","ast":value,"surfaces":surfaces,
                      "cluster":f"{p}-{d}","world_truth":[evaluate(value,w) for w in range(16)]})
    require(len(items)==16,"population mismatch")
    for lang in LANGS:
        require(len({s for r in items for s in r["surfaces"][lang].values()})==32,
                "surface collision")
    return {"protocol_id":PROTOCOL,"evidence_role":"PUBLIC-DEVELOPMENT",
            "purpose":"SYNTHETIC-CONFORMANCE","certification_effect":"NONE",
            "world_contract":"mask bit 2*i+j describes predicate(A_i,B_j) for xy and predicate(B_j,A_i) for yx; domain indices 0,1",
            "rules":RULES,"items":items,
            "scope_pairs":[[f"scope-{i:02d}",f"scope-{i+2:02d}"] for i in range(16) if i%4<2],
            "negation_pairs":[[f"scope-{i:02d}",f"scope-{i+1:02d}"] for i in range(0,16,2)]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=("generate","verify"))
    p.add_argument("--file",type=Path,required=True)
    a=p.parse_args()
    value=build()
    if a.command=="generate":
        trial.publish_report(a.file,value)
    else:
        require(a.file.is_file() and not a.file.is_symlink() and
                a.file.read_bytes()==local.json_bytes(value),"frozen census mismatch")
    print(trial.digest(a.file.read_bytes()))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
