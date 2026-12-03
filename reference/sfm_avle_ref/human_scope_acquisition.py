"""Finite missingness diagnostic for a proposed human comprehension pilot.

This is not a participant data importer, allocation engine or H1 certification.
"""
from fractions import Fraction
from hashlib import sha1, sha256
from pathlib import Path
import json
import math
import re

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "reference/fixtures/human-scope-acquisition.json"
BLOB = "f65424caae071ad480c473e90a01e0b7a1e69482"
ARMS = ("ja", "lojban", "tavi")
TIMES = (0, 10, 20, 30)
N = 16


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def blob(raw):
    return sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def contract():
    raw = PATH.read_bytes()
    require(blob(raw) == BLOB, "contract changed")
    c = json.loads(raw)
    for path, pin in c["parents"].items():
        require(blob((ROOT / path).read_bytes()) == pin, "parent changed: " + path)
    require((c["protocol"], c["evidence_role"], c["certification_effect"]) ==
            ("HUMAN-SCOPE-ACQUISITION/0.1.0", "PUBLIC-DEVELOPMENT-DESIGN", "NONE"), "identity")
    require(tuple(c["arms"]) == ARMS and tuple(c["task"]["training_minutes"]) == TIMES
            and c["task"]["meanings"] == N, "registered population")
    require(c["execution"]["status"] == "NOT-RUN" and
            c["execution"]["approved_participants"] == 0, "execution boundary")
    return c, sha256(raw).hexdigest()


def wave(value):
    if value is None:
        return (0, 0, N)
    require(type(value) is dict and set(value) == {"correct", "incorrect", "missing"},
            "wave fields")
    counts = tuple(value[k] for k in ("correct", "incorrect", "missing"))
    require(all(type(v) is int and 0 <= v <= N for v in counts) and sum(counts) == N,
            "wave denominator")
    return counts


def bounds(counts):
    correct, _, missing = counts
    return Fraction(correct, N), Fraction(correct + missing, N)


def auc(values):
    require(len(values) == len(TIMES), "time grid")
    return sum((b-a)*(x+y)/2 for a,b,x,y in zip(TIMES[:-1],TIMES[1:],
                                               values[:-1],values[1:],strict=True))/TIMES[-1]


def mean(values):
    return sum(values, Fraction(0))/len(values)


def fraction(v):
    return {"numerator": v.numerator, "denominator": v.denominator}


def interval(lo, hi):
    return [fraction(lo), fraction(hi)]


def threshold(waves, level):
    if any(w[2] for w in waves):
        return {"status": "INCOMPLETE-CURVE", "minutes": None}
    time = next((t for t,w in zip(TIMES,waves,strict=True)
                 if Fraction(w[0],N) >= level),None)
    return {"status": "NOT-REACHED-ON-GRID" if time is None else "REACHED-ON-GRID",
            "minutes": time}


def summarize(allocations, observations):
    """Synthetic normalized counts only; allocated IDs remain in all denominators.

    No participant metadata, personal identifiers, raw responses or empirical
    attestation. Missing observations are not equivalent to observed failures.
    """
    c, digest = contract()
    require(type(allocations) is dict and
            all(type(k) is str and re.fullmatch(r"P[0-9]{4,8}",k) and a in ARMS
                for k,a in allocations.items()), "allocation IDs")
    require(type(observations) is dict and set(observations) <= set(allocations),
            "unknown observation ID")
    groups = {a: [] for a in ARMS}
    for pid, arm in allocations.items():
        obs = observations.get(pid, {})
        require(type(obs) is dict and set(obs) <= {"waves","retention"}, "observation fields")
        raw_waves = obs.get("waves", {})
        require(type(raw_waves) is dict and set(raw_waves) <= {str(t) for t in TIMES},
                "unknown wave")
        waves = [wave(raw_waves.get(str(t))) for t in TIMES]
        limits = [bounds(w) for w in waves]
        lo, hi = (auc([b[j] for b in limits]) for j in (0,1))
        retention = obs.get("retention")
        hours = None
        retained = wave(None)
        status = "MISSING"
        if retention is not None:
            require(type(retention) is dict and set(retention) == {"elapsed_hours","counts"},
                    "retention fields")
            hours = retention["elapsed_hours"]
            require(type(hours) in (int,float) and math.isfinite(hours) and hours >= 0,
                    "retention timing")
            observed = wave(retention["counts"])
            if 144 <= hours <= 192:
                retained = observed
                status = "INCOMPLETE" if retained[2] else "COMPLETE"
            else:
                status = "OUTSIDE-WINDOW"
        groups[arm].append({"lo":lo,"hi":hi,"waves":waves,"retained":retained,
                            "retention_status":status,"retention_hours":hours,
                            "thresholds":{"T80":threshold(waves,Fraction(80,100)),
                                          "T90":threshold(waves,Fraction(90,100))}})
    output, ranges = {}, {}
    for arm, people in groups.items():
        n = len(people)
        if not n:
            output[arm] = {"allocated":0,"status":"NO-ALLOCATIONS",
                           "auc_bounds":None,"wave_counts":None,"retention_bounds":None}
            continue
        lo,hi = mean([p["lo"] for p in people]),mean([p["hi"] for p in people])
        ranges[arm] = lo,hi
        totals = [tuple(sum(p["waves"][i][j] for p in people) for j in range(3))
                  for i in range(len(TIMES))]
        require(all(sum(w)==N*n for w in totals),"arm denominator")
        retention_totals = tuple(sum(p["retained"][j] for p in people) for j in range(3))
        require(sum(retention_totals)==N*n,"retention denominator")
        output[arm] = {
            "allocated":n,"status":"COMPLETE" if all(not w[2] for w in totals) else "INCOMPLETE",
            "auc_bounds":interval(lo,hi),
            "wave_counts":[{"minutes":t,"correct":w[0],"incorrect":w[1],"missing":w[2],
                            "denominator":N*n} for t,w in zip(TIMES,totals,strict=True)],
            "retention_counts":dict(zip(("correct","incorrect","missing"),retention_totals,strict=True)),
            "retention_bounds":interval(Fraction(retention_totals[0],N*n),
                                        Fraction(retention_totals[0]+retention_totals[2],N*n)),
            "retention_status_counts":{s:sum(p["retention_status"]==s for p in people)
                                       for s in ("MISSING","INCOMPLETE","COMPLETE","OUTSIDE-WINDOW")},
            "observed_retention_hours":sorted(p["retention_hours"] for p in people
                                             if p["retention_hours"] is not None),
            "threshold_counts":{key:{status:sum(p["thresholds"][key]["status"]==status for p in people)
                                     for status in ("REACHED-ON-GRID","NOT-REACHED-ON-GRID","INCOMPLETE-CURVE")}
                                for key in ("T80","T90")},
            "threshold_minutes":{key:{str(t):sum(p["thresholds"][key]["minutes"]==t for p in people)
                                      for t in TIMES} for key in ("T80","T90")}
        }
    contrast = None
    if "tavi" in ranges and "lojban" in ranges:
        a,b = ranges["tavi"],ranges["lojban"]
        contrast = interval(a[0]-b[1],a[1]-b[0])
    return {"protocol":c["protocol"],"contract_blob":BLOB,"contract_sha256":digest,
            "evidence_role":"NORMALIZED-COUNTS-DIAGNOSTIC-NOT-EXECUTION",
            "certification_effect":"NONE","execution_status":"NOT-RUN",
            "approved_participants":0,"arms":output,"primary_tavi_minus_lojban_bounds":contrast,
            "uncertainty":"FINITE-MISSINGNESS-BOUNDS-NOT-CONFIDENCE-INTERVAL",
            "h1_score":"NOT-ASSESSED","h2":"NOT-MEASURED","h3":"NOT-MEASURED",
            "speech":"NOT-MEASURED"}


if __name__ == "__main__":
    print(json.dumps(summarize({},{}),ensure_ascii=False,sort_keys=True,indent=2))
