"""Hybrid decoder and hypothetical exact conditional loss, not acoustic evidence."""
from fractions import Fraction
from hashlib import sha1, sha256
from itertools import product
from pathlib import Path
import json

from . import scope_block_recovery as block

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATH = HERE / "scope_hybrid_risk_contract.json"
BLOB = "efc2101a25a26b76b3a20288a298c468758d1f61"
STRATA = ("single", "doubleSame", "doubleDifferent")
MODES = ("strict", "phoneme", "block", "hybrid")
A = tuple("ktpmnsɾfai")


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def blob(raw):
    return sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def contract():
    raw = PATH.read_bytes()
    require(blob(raw)==BLOB,"contract changed")
    c = json.loads(raw)
    for path,pin in c["parents"].items():
        require(blob((ROOT/path).read_bytes())==pin,"parent changed: "+path)
    require(Path(block.__file__).resolve()==(HERE/"scope_block_recovery.py").resolve(),"parent module")
    block.contract()
    require((c["protocol"],c["role"],c["certification_effect"])==
            ("TAVI-SCOPE-HYBRID-RISK/0.1.0","PUBLIC-DEVELOPMENT-FORMAL-PHONOLOGY","NONE"),"identity")
    require(tuple(c["population"]["alphabet"])==A==block.A and
            tuple(c["population"]["strata"])==STRATA,"population")
    require(c["execution"]=={"status":"NOT-RUN","approved_audio_trials":0},"execution boundary")
    return c,sha256(raw).hexdigest()


def decode(tokens):
    require(type(tokens) in (tuple,list) and len(tokens)==8 and
            all(t in A for t in tokens),"phoneme input")
    tokens=tuple(tokens)
    if block.parent.legal_cv(tokens):
        return block.parent.phoneme_decode(block.REGISTER,tokens,block._book())
    return block.decode(tokens)


def independent_tables(book):
    tables={mode:{} for mode in MODES}
    for word,meaning in book.items():
        for i in range(4):
            start=2*i
            for pair in product(A,repeat=2):
                z=word[:start]+pair+word[start+2:]
                # Unchanged word occurs four times, with the same meaning.
                n=sum(a!=b for a,b in zip(pair,word[start:start+2],strict=True))
                legal=pair[0] in A[:8] and pair[1] in A[8:]
                included={"block":True,"strict":legal,"phoneme":n<=1,
                          "hybrid":not legal or n<=1}
                for mode,accept in included.items():
                    if accept:
                        require(z not in tables[mode] or tables[mode][z]==meaning,"ball collision")
                        tables[mode][z]=meaning
    require({k:len(v) for k,v in tables.items()}==
            {"strict":1952,"phoneme":2336,"block":12704,"hybrid":11808},"ball size")
    require(tables["phoneme"].items() <= tables["hybrid"].items() <= tables["block"].items(),
            "neighborhood inclusion")
    require(tables["strict"].items() <= tables["block"].items(),"strict inclusion")
    return tables


def run():
    c,digest=contract()
    book=block.parent.independent_book(block.REGISTER)
    require(len(book)==32 and dict(block._book())==book,"codebook")
    tables=independent_tables(book)
    rows={g:{"events":0,**{m:[0,0,0] for m in MODES}} for g in STRATA}
    def observe(z,meaning,group):
        actual=block.parent.attempt(lambda:decode(z))
        require(actual==tables["hybrid"].get(z),"hybrid mismatch")
        row=rows[group]
        row["events"]+=1
        for mode,table in tables.items():
            got=table.get(z)
            row[mode][0 if got==meaning else 2 if got is None else 1]+=1
    for w,m in book.items():
        require(decode(w)==m,"clean decode")
        for i in range(8):
            for a in A:
                if a==w[i]:
                    continue
                z=w[:i]+(a,)+w[i+1:]
                observe(z,m,"single")
                for j in range(i+1,8):
                    for b in A:
                        if b!=w[j]:
                            observe(z[:j]+(b,)+z[j+1:],m,
                                    "doubleSame" if i//2==j//2 else "doubleDifferent")
    require(rows==c["expected"] and sum(r["events"] for r in rows.values())==74880,"census")
    require(all(sum(row[m])==row["events"] for row in rows.values() for m in MODES),"denominator")
    return {"protocol":c["protocol"],"contract_blob":BLOB,"contract_sha256":digest,
            "evidence_role":c["role"],"certification_effect":"NONE","execution_status":"NOT-RUN",
            "approved_audio_trials":0,"faults":rows,"neighborhood_sizes":{m:len(t) for m,t in tables.items()},
            "parent_outcomes":"INDEPENDENT-REFERENCE-RECOUNT-NOT-PARENT-DECODER-RERUN",
            "acoustic_error_distribution":"NOT-MEASURED","official_scores":"NOT-ASSESSED"}


def rational(v):
    require(type(v) in (int,Fraction) and v>=0,"nonnegative exact rational required")
    return Fraction(v)


def fmt(v):
    return {"numerator":v.numerator,"denominator":v.denominator}


def risk(weights,wrong_cost,reject_cost):
    """Use registered conditional counts, not measured probabilities or costs."""
    c,_=contract()
    require(type(weights) is dict and set(weights)==set(STRATA),"strata weights")
    p={g:rational(weights[g]) for g in STRATA}
    require(sum(p.values())==1,"weights must sum to one")
    w,r=rational(wrong_cost),rational(reject_cost)
    results,losses={},{}
    for mode in MODES:
        probs=[sum(p[g]*Fraction(c["expected"][g][mode][i],c["expected"][g]["events"])
                   for g in STRATA) for i in range(3)]
        require(sum(probs)==1,"probability mass")
        losses[mode]=probs[1]*w+probs[2]*r
        results[mode]={**dict(zip(("correct","wrong","rejected"),map(fmt,probs),strict=True)),
                       "loss":fmt(losses[mode])}
    diff=-p["doubleSame"]*Fraction(7,81)*r+p["doubleDifferent"]*Fraction(1,972)*(w-r)
    require(losses["block"]-losses["hybrid"]==diff,"loss identity")
    best=min(losses.values())
    return {"role":"HYPOTHETICAL-CONDITIONAL-LOSS-NOT-EMPIRICAL",
            "weights":{g:fmt(v) for g,v in p.items()},"wrong_cost":fmt(w),"reject_cost":fmt(r),
            "results":results,"minimizers":[m for m in MODES if losses[m]==best],
            "block_minus_hybrid":fmt(diff),"compute_and_retry_cost":"NOT-MEASURED"}


if __name__=="__main__":
    print(json.dumps(run(),ensure_ascii=False,sort_keys=True,indent=2))
