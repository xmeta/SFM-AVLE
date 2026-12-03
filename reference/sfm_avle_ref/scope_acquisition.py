"""Offline design for scope acquisition; no API, model or execution attestation."""
from collections import Counter
from fractions import Fraction
from hashlib import sha1, sha256
from pathlib import Path
import json

from . import paired_scope as scope
from research.tavi import scope as tavi, scope_code as code

ROOT=Path(__file__).resolve().parents[2]
CONTRACT=ROOT/"reference/fixtures/scope-acquisition-design.json"
PIN="4156acc5dcc745a2301fb72c0376e0c9b8452be5"
FIELDS=("predicate","direction","scope","negated")


def require(ok,detail):
    if not ok:
        raise ValueError(detail)


def blob(raw):
    return sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def encoded(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),
                      allow_nan=False).encode("utf-8")


def contract():
    raw=CONTRACT.read_bytes()
    require(blob(raw)==PIN,"contract changed")
    c=json.loads(raw)
    for path,pin in c["parents"].items():
        require(blob((ROOT/path).read_bytes())==pin,"parent changed: "+path)
    cc=json.loads((ROOT/"research/tavi/scope_code_contract.json").read_bytes())
    require(tuple(cc["channel"]["alphabet"])==code.ALPHABET,"runtime alphabet changed")
    return c,sha256(raw).hexdigest()


def build():
    c,pin=contract()
    pop=c["population"]
    arms=pop["arms"]
    items=[]
    for item in scope.build()["items"]:
        p,d,s,n=scope.axes(item["ast"])
        bits=(int(p=="help"),int(d=="yx"),int(s=="yx"),int(n))
        meaning=dict(zip(FIELDS,(p,d,s,n),strict=True))
        surfaces={a:item["surfaces"][a]["base"] for a in ("en","ja","mini")}
        surfaces["tavi"]=tavi.encode("assert",p,d,s,n)
        surfaces["scope-2"]=code.encode("scope-2","assert",p,d,s,n)
        require(tavi.decode(surfaces["tavi"])==("assert",p,d,s,n)
                and code.decode("scope-2",surfaces["scope-2"])==("assert",p,d,s,n),
                "candidate conformance failure")
        items.append({"id":item["id"],"parity":sum(bits)%2,"meaning":meaning,
                      "surfaces":surfaces})
    require(len(items)==16 and all(len({i["surfaces"][a] for i in items})==16 for a in arms),
            "population mismatch")
    schedules=[(0,"shared")]+[(b,o) for b in pop["budgets"] if b for o in pop["orders"]]
    rows=[]
    for fold in pop["folds"]:
        test=[i for i in items if i["parity"]==fold]
        train=[i for i in items if i["parity"]!=fold]
        require(len(test)==len(train)==8,"unbalanced fold")
        for target in test:
            for instruction in pop["instructions"]:
                for budget,order in schedules:
                    pool=train[::-1] if order=="descending" else train
                    demos=pool[:budget]
                    offset=(len(rows)//len(arms))%len(arms)
                    for arm in arms[offset:]+arms[:offset]:
                        wire={"instruction":c["common_instruction"],
                              "rules":c["rules"][arm] if instruction=="rules" else "",
                              "examples":[{"surface":d["surfaces"][arm],"meaning":d["meaning"]}
                                          for d in demos],
                              "target":target["surfaces"][arm]}
                        raw=encoded(wire)
                        row_id=":".join(map(str,(fold,target["id"],instruction,budget,order,arm)))
                        rows.append({"id":row_id,"fold":fold,"target_id":target["id"],"arm":arm,
                                     "instruction":instruction,"budget":budget,"order":order,
                                     "demo_ids":[d["id"] for d in demos],
                                     "gold":target["meaning"],"wire_utf8":raw.decode("utf-8"),
                                     "wire_sha256":sha256(raw).hexdigest(),
                                     "cost":{"common_instruction_bytes":len(wire["instruction"].encode()),
                                             "rules_bytes":len(wire["rules"].encode()),
                                             "examples_json_bytes":len(encoded(wire["examples"])),
                                             "target_utf8_bytes":len(wire["target"].encode()),
                                             "wire_utf8_bytes":len(raw)}})
    require(len(rows)==pop["expected_requests"]==len({r["id"] for r in rows}),"row census")
    return {"protocol":c["protocol"],"contract_sha256":pin,"execution_status":"NOT-RUN",
            "certification_effect":"NONE","evidence_role":c["evidence_role"],
            "rows":rows,"n_requests":len(rows)}


def valid(value):
    return (type(value) is dict and set(value)==set(FIELDS)
            and value["predicate"] in ("see","help")
            and value["direction"] in ("xy","yx") and value["scope"] in ("xy","yx")
            and type(value["negated"]) is bool)


def fraction_record(value):
    return {"numerator":value.numerator,"denominator":value.denominator}


def threshold_report(curve,levels):
    """First crossing on the registered grid; no interpolation or imputation."""
    require(bool(curve) and all(type(b) is int and b>=0 and isinstance(v,Fraction)
                               and 0<=v<=1 for b,v in curve),"invalid curve")
    require(all(a[0]<b[0] for a,b in zip(curve,curve[1:])),"invalid budget order")
    require(bool(levels) and all(type(x) is int and 0<x<=100 for x in levels)
            and len(set(levels))==len(levels),"invalid threshold levels")
    result={}
    for level in levels:
        budget=next((b for b,v in curve if v>=Fraction(level,100)),None)
        result[f"B{level}"]={"budget":budget,
                             "status":"REACHED-ON-GRID" if budget is not None else "NOT-REACHED-ON-GRID"}
    return result


def schedule_diagnostics(rows,pop):
    """Describe actual example selection and order, not a pure order effect."""
    schedules={}
    for r in rows:
        key=(r["fold"],r["budget"],r["order"])
        examples=json.loads(r["wire_utf8"])["examples"]
        value=(tuple(r["demo_ids"]),tuple(e["meaning"]["predicate"] for e in examples))
        require(schedules.setdefault(key,value)==value,"unmatched example schedule")
    result=[]
    for fold in pop["folds"]:
        for budget in pop["budgets"]:
            if not budget:
                continue
            asc,ap=schedules[fold,budget,"ascending"]
            desc,dp=schedules[fold,budget,"descending"]
            intersection=len(set(asc)&set(desc))
            same_set=set(asc)==set(desc)
            result.append({"fold":fold,"budget":budget,
                           "ascending_demo_ids":list(asc),"descending_demo_ids":list(desc),
                           "intersection_count":intersection,
                           "ascending_predicate_counts":{p:ap.count(p) for p in ("see","help")},
                           "descending_predicate_counts":{p:dp.count(p) for p in ("see","help")},
                           "same_set":same_set,"exact_reverse":asc==desc[::-1],
                           "contrast":"SAME-SET-REVERSE-ORDER" if same_set and asc==desc[::-1]
                                      else "JOINT-SELECTION-AND-ORDER"})
    return result


def summarize(responses):
    """Normalized synthetic/offline answers only. No raw-response or execution claim."""
    plan=build()
    c,_=contract()
    pop=c["population"]
    rows=plan["rows"]
    require(type(responses) is dict and set(responses)<= {r["id"] for r in rows},
            "unknown response ID")
    groups={}
    for r in rows:
        key=(r["arm"],r["instruction"],r["order"],r["budget"])
        g=groups.setdefault(key,{"n":0,"missing":0,"invalid":0,"exact":0,
                                 "field_correct":dict.fromkeys(FIELDS,0),
                                 "cost_totals":Counter()})
        g["n"]+=1
        g["cost_totals"].update(r["cost"])
        if r["id"] not in responses:
            g["missing"]+=1
        elif not valid(responses[r["id"]]):
            g["invalid"]+=1
        else:
            v=responses[r["id"]]
            g["exact"]+=v==r["gold"]
            for field in FIELDS:
                g["field_correct"][field]+=v[field]==r["gold"][field]
    for g in groups.values():
        require(g["n"]==16,"group denominator")
        # Invalid returned answers are failures, absent observations are unknown.
        g["exact_lower"]=fraction_record(Fraction(g["exact"],g["n"]))
        g["exact_upper"]=fraction_record(Fraction(g["exact"]+g["missing"],g["n"]))
        g["status"]="INCOMPLETE" if g["missing"] else "COMPLETE"
        g["cost_totals"]=dict(g["cost_totals"])
    levels=c["report"]["thresholds"]
    curves=[]
    for arm in pop["arms"]:
        for ins in pop["instructions"]:
            for order in pop["orders"]:
                curve=[(b,groups[arm,ins,order if b else "shared",b]) for b in pop["budgets"]]
                thresholds=(threshold_report([(b,Fraction(g["exact"],g["n"])) for b,g in curve],levels)
                            if all(not g["missing"] for b,g in curve) else
                            {f"B{x}":{"budget":None,"status":"INCOMPLETE-CURVE"}
                             for x in levels})
                curves.append({"arm":arm,"instruction":ins,"order":order,
                               "group_keys":[[arm,ins,order if b else "shared",b] for b,g in curve],
                               "thresholds":thresholds})
    return {"protocol":plan["protocol"],"plan_sha256":sha256(encoded(plan)).hexdigest(),
            "evidence_role":"NORMALIZED-ANSWERS-DIAGNOSTIC-NOT-EXECUTION",
            "certification_effect":"NONE","n_requests":len(rows),"n_supplied":len(responses),
            "groups":[{"key":list(k),**v} for k,v in groups.items()],"curves":curves,
            "schedule_diagnostics":schedule_diagnostics(rows,pop),
            "schedule_interpretation":"JOINT-SELECTION-AND-ORDER; SAME-SET-REVERSE-ONLY-AT-BUDGET-8",
            "threshold_levels":levels,
            "token_cost":"NOT-MEASURED","uncertainty":"FINITE-MISSINGNESS-BOUNDS-NOT-CONFIDENCE-INTERVAL"}


if __name__=="__main__":
    print(encoded(build()).decode("utf-8"))
