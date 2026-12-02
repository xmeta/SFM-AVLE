"""Non-normative target-use scenario arithmetic; not a transport estimator."""
import argparse
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

PROTOCOL = "SFM-AVLE-TARGET-USE/0.1.0"
UNIT = 1_000_000
SCOPE_FIELDS = {"intended_use","population","environment","channel","task_domain",
                "sampling_frame","stratification_rule","criticality_rule",
                "preregistration_id","benchmark_id","measurement_id"}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def unique(pairs):
    obj = {}
    for key,value in pairs:
        require(key not in obj,"duplicate JSON key")
        obj[key] = value
    return obj


def no_float(token):
    raise ValueError("expected integers, not JSON number: "+token)


def load(raw):
    return json.loads(raw,object_pairs_hook=unique,parse_float=no_float,parse_constant=no_float)


def fields(value,keys,label):
    require(type(value) is dict and set(value)==keys,label+" fields")


def label(value):
    return type(value) is str and bool(value.strip())


def count(value):
    return type(value) is int and value>=0


def ratio(value):
    return None if value is None else str(value)


def weights(value,ids):
    fields(value,set(ids),"weights")
    require(all(count(v) and v<=UNIT for v in value.values())
            and sum(value.values())==UNIT,"weight total or type")
    return {h:Fraction(value[h],UNIT) for h in ids}


def calculate(raw):
    data = load(raw)
    fields(data,{"protocol","scope","candidates","strata","target_weights","weight_basis",
                 "alternatives"},"manifest")
    require(data["protocol"]==PROTOCOL,"protocol")
    fields(data["scope"],SCOPE_FIELDS,"scope")
    require(all(label(v) for v in data["scope"].values()) and label(data["weight_basis"]),"scope or weight basis")
    candidates = data["candidates"]
    require(type(candidates) is list and len(candidates)>=2 and all(label(k) for k in candidates)
            and len(set(candidates))==len(candidates),"candidate IDs")
    strata = data["strata"]
    require(type(strata) is list and len(strata)>0,"strata")
    rows = {}
    for row in strata:
        fields(row,{"id","description","criticality","benchmark_n","successes"},"stratum")
        h = row["id"]
        require(label(h) and h not in rows and label(row["description"])
                and label(row["criticality"]),"stratum identity")
        n = row["benchmark_n"]
        require(count(n),"benchmark count")
        fields(row["successes"],set(candidates),"successes")
        for s in row["successes"].values():
            require(s is None or (n>0 and count(s) and s<=n),"success count")
        rows[h]=row
    total = sum(row["benchmark_n"] for row in strata)
    rates = {k:{h:(None if row["successes"][k] is None else
                   Fraction(row["successes"][k],row["benchmark_n"]))
                for h,row in rows.items()} for k in candidates}
    baseline = {}
    for k in candidates:
        complete = all(row["benchmark_n"]==0 or row["successes"][k] is not None
                       for row in strata)
        baseline[k] = ratio(Fraction(sum(row["successes"][k] or 0 for row in strata),total)
                            if total and complete else None)

    def scenario(w):
        results = {}
        bounds = {}
        for k in candidates:
            observed = [h for h in rows if rates[k][h] is not None]
            missing = [h for h in rows if rates[k][h] is None]
            covered = sum((w[h] for h in observed),Fraction(0))
            lo = sum((w[h]*rates[k][h] for h in observed),Fraction(0))
            hi = lo+1-covered
            bounds[k]=(lo,hi)
            results[k] = {"observed_weight":ratio(covered),"unmeasured_weight":ratio(1-covered),
                          "conditional_range":[ratio(lo),ratio(hi)],
                          "unmeasured_strata":missing,
                          "status":"INCOMPLETE-COVERAGE" if covered<1 else "DESCRIPTIVE-ONLY"}
        contrasts = []
        for a,b in combinations(candidates,2):
            lo,hi = bounds[a][0]-bounds[b][1],bounds[a][1]-bounds[b][0]
            contrasts.append({"a":a,"b":b,"a_minus_b":[ratio(lo),ratio(hi)],
                              "conditional_direction":"A" if lo>0 else "B" if hi<0 else "UNRESOLVED",
                              "higher_candidate":a if lo>0 else b if hi<0 else None})
        tv = sum((abs(w[h]-Fraction(rows[h]["benchmark_n"],total)) for h in rows),Fraction(0))/2 if total else None
        return {"weights":{h:ratio(v) for h,v in w.items()},"design_frequency_tv":ratio(tv),
                "candidates":results,"contrasts":contrasts}

    base = data["target_weights"]
    require(type(data["alternatives"]) is dict and all(label(k) for k in data["alternatives"]),"alternative IDs")
    return {"protocol":PROTOCOL,"input_sha256":sha256(raw).hexdigest(),"scope":data["scope"],
            "weight_basis":data["weight_basis"],"benchmark_n":total,
            "benchmark_mean":baseline,
            "strata":[{"id":h,"description":row["description"],"criticality":row["criticality"],
                       "benchmark_n":row["benchmark_n"],
                       "rates":{k:ratio(rates[k][h]) for k in candidates}} for h,row in rows.items()],
            "target_status":"UNKNOWN-TARGET-DISTRIBUTION" if base is None else "SCENARIO-ONLY",
            "target":None if base is None else scenario(weights(base,rows)),
            "alternatives":{k:scenario(weights(v,rows)) for k,v in data["alternatives"].items()},
            "assumption":"OBSERVED-STRATUM-TARGET-RATE-EQUALS-BENCHMARK-RATE",
            "applied_use_claim":"NOT-ASSESSED","certification_effect":"NONE"}


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    a = p.parse_args()
    print(json.dumps(calculate(a.manifest.read_bytes()),indent=2,sort_keys=True,allow_nan=False))
