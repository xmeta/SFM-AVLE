"""Exact acquisition fixture under declared, known hypothesis classes; no AI measurements."""
from fractions import Fraction
from hashlib import sha1, sha256
from pathlib import Path
import json

CONTRACT = Path(__file__).resolve().parents[1] / "fixtures/acquisition-identifiability-contract.json"
PIN = "75f96c9c50b8c9f3cdc2a439019cb0711e97df87"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def affine_span(points):
    """GF(2) affine hull, represented by integer bit vectors."""
    span = set()
    for x in points:
        if not span:
            span.add(x)
        elif x not in span:
            base = min(span)
            span |= {v ^ x ^ base for v in span}
    return span


def training_order(target, bits, order):
    require(type(bits) is int and 1 <= bits <= 5, "unsupported fixture dimension")
    require(type(target) is int and 0 <= target < 2**bits, "invalid target")
    pool = [x for x in range(2**bits) if x != target]
    if order == "ascending":
        return pool
    if order == "descending":
        return pool[::-1]
    require(order == "basis-first", "unknown order")
    chosen = []
    while pool:
        span = affine_span(chosen)
        index = next((i for i, x in enumerate(pool) if x not in span), 0)
        chosen.append(pool.pop(index))
    return chosen


def predictive_accuracy(bits, target, demos, family):
    """Expected MAP success, not an observed response or a confidence interval."""
    require(type(bits) is int and 1 <= bits <= 5, "unsupported fixture dimension")
    n = 2**bits
    require(type(target) is int and 0 <= target < n, "invalid target")
    require(type(demos) in (tuple,list) and all(type(x) is int and 0 <= x < n for x in demos),
            "invalid examples")
    require(len(set(demos)) == len(demos) and target not in demos, "target leakage or duplicate")
    if family == "opaque":
        return Fraction(1,n-len(demos))
    require(family == "affine", "unknown family")
    span = affine_span(demos)
    if target in span:
        return Fraction(1)
    return Fraction(1,n-len(span))


def fraction_record(value):
    return {"numerator":value.numerator,"denominator":value.denominator}


def thresholds(curve, levels=(90,95,99)):
    require(bool(curve),"empty acquisition grid")
    require(all(type(b) is int and b >= 0 and isinstance(v,Fraction) and 0 <= v <= 1
                for b,v in curve),"invalid curve")
    require(all(a[0] < b[0] for a,b in zip(curve,curve[1:])),"unordered or duplicate budgets")
    out={}
    for level in levels:
        require(type(level) is int and 0 < level <= 100,"invalid threshold")
        budget=next((b for b,v in curve if v >= Fraction(level,100)),None)
        out[f"B{level}"]={"budget":budget,
                         "status":"REACHED-ON-GRID" if budget is not None else "NOT-REACHED-ON-GRID"}
    return out


def run():
    raw=CONTRACT.read_bytes()
    require(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==PIN,
            "fixture contract changed")
    c=json.loads(raw)
    pop=c["population"]
    bits=pop["semantic_bits"]
    n=2**bits
    require(n==pop["meanings"]==pop["codewords"]==32,"population mismatch")
    require(pop["budgets"]==list(range(n)),"budget grid mismatch")
    result={}
    for order in pop["orders"]:
        sequences={q:training_order(q,bits,order) for q in range(n)}
        require(all(len(s)==n-1 and set(s)==set(range(n))-{q}
                    for q,s in sequences.items()),"cohort leakage")
        curves={family:[] for family in c["hypothesis_classes"]}
        rows=[]
        for b in pop["budgets"]:
            record={"budget":b,"n_cohorts":n,"n_affine_forced":0,"affine_span_histogram":{}}
            for q,seq in sequences.items():
                span=affine_span(seq[:b])
                record["n_affine_forced"]+=q in span
                key=str(len(span))
                record["affine_span_histogram"][key]=record["affine_span_histogram"].get(key,0)+1
            for family in curves:
                mean=sum((predictive_accuracy(bits,q,seq[:b],family)
                          for q,seq in sequences.items()),Fraction())/n
                curves[family].append((b,mean))
                record[family]=fraction_record(mean)
            rows.append(record)
        result[order]={"rows":rows,"thresholds":{k:thresholds(v,c["thresholds"])
                                                for k,v in curves.items()}}
    return {"protocol":c["protocol"],"contract_sha256":sha256(raw).hexdigest(),
            "evidence_role":c["role"],"certification_effect":"NONE",
            "unit":"LABELED-DEMONSTRATIONS","orders":result,
            "human":"NOT-MEASURED","ai":"NOT-MEASURED","instruction_cost":"NOT-MEASURED",
            "token_cost":"NOT-MEASURED","uncertainty":"EXACT-EXPECTATION-NOT-EMPIRICAL-INTERVAL"}


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
