"""Synthetic X evidence separation and paired ecosystem drift; no audio."""
from datetime import date
from fractions import Fraction
from hashlib import sha1, sha256
from math import sqrt
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "reference/fixtures/cross-modal-evidence.json"
BLOB = "06e149b7e93bfb2d0e255b61ec041449356ad764"
DIRECTIONS = ("T->A", "A->T")
ITEMS = tuple(f"scope-{i:02d}" for i in range(16))
N = len(ITEMS)
FORMAL = ("neutral_agreement", "semantic_correctness", "text_roundtrip", "phonology_roundtrip")
SCOPE = ("language_version", "benchmark_id", "gold_id", "channel", "acoustic_condition")
SYSTEM = ("family", "provider", "model", "version", "settings_id")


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
    require((c["protocol"], c["role"], c["certification_effect"]) ==
            ("CROSS-MODAL-EVIDENCE/0.1.0", "SYNTHETIC-DIAGNOSTIC-ONLY", "NONE"), "identity")
    require(tuple(c["population"]["items"]) == ITEMS and
            tuple(c["population"]["directions"]) == DIRECTIONS and
            c["population"]["channel"] == "S-AA", "population")
    require(c["execution"]["status"] == "NOT-RUN" and
            c["execution"]["approved_audio_trials"] == 0, "execution boundary")
    return c, sha256(raw).hexdigest()


def fraction(v):
    return {"numerator": v.numerator, "denominator": v.denominator}


def interval(lo, hi):
    return [fraction(lo), fraction(hi)]


def synthetic_id(v):
    return type(v) is str and v.startswith("SYNTHETIC-") and len(v) > 10


def validate(s):
    require(type(s) is dict and set(s) == set(SCOPE) |
            {"speaker", "listener", "evaluation_date", "formal_counts", "directions"},
            "snapshot fields")
    require(s["channel"] == "S-AA" and all(synthetic_id(s[k]) for k in SCOPE if k != "channel"),
            "synthetic scope")
    for role in ("speaker", "listener"):
        system = s[role]
        require(type(system) is dict and set(system) == set(SYSTEM)
                and all(synthetic_id(v) for v in system.values()), "synthetic system identity")
    d = s["evaluation_date"]
    require(type(d) is str and date.fromisoformat(d).isoformat() == d, "date")
    f = s["formal_counts"]
    require(type(f) is dict and set(f) == set(FORMAL)
            and all(type(v) is int and 0 <= v <= N for v in f.values()), "formal counts")
    require(type(s["directions"]) is dict and set(s["directions"]) == set(DIRECTIONS),
            "directions")
    for direction, rows in s["directions"].items():
        require(type(rows) is dict and set(rows) == set(ITEMS), "item denominator")
        for row in rows.values():
            require(type(row) is dict and set(row) ==
                    ({"semantic", "literal"} if direction == "A->T" else {"semantic"}),
                    "item fields")
            require(all(v is None or type(v) is bool for v in row.values()), "outcome")
            if direction == "A->T" and row["semantic"] is None:
                require(row["literal"] is None, "missing semantic observation")
    return s


def counts(values):
    values = list(values)
    require(len(values) == N, "denominator")
    yes = sum(v is True for v in values)
    no = sum(v is False for v in values)
    missing = N - yes - no
    return {"correct": yes, "incorrect": no, "missing": missing, "denominator": N,
            "bounds": interval(Fraction(yes,N),Fraction(yes+missing,N)),
            "point": fraction(Fraction(yes,N)) if not missing else None}


def view(s):
    f = s["formal_counts"]
    directions = {}
    for d, rows in s["directions"].items():
        report = {"semantic": counts(r["semantic"] for r in rows.values())}
        if d == "A->T":
            report["literal_diagnostic"] = counts(r["literal"] for r in rows.values())
        directions[d] = report
    a,b = (directions[d]["semantic"] for d in DIRECTIONS)
    q = None if a["missing"] or b["missing"] else sqrt(a["correct"]*b["correct"])/N
    return {"identity": {k:s[k] for k in (*SCOPE,"speaker","listener","evaluation_date")},
            "intrinsic_formal_synthetic": {"denominator_per_component":N,
                 "counts": dict(f),
                 "x1_illustrative":sqrt(f["neutral_agreement"]*f["semantic_correctness"])/N,
                 "x2_illustrative":sqrt(f["text_roundtrip"]*f["phonology_roundtrip"])/N},
            "ecosystem_synthetic": {"directions":directions,"x3_illustrative":q,
                 "status":"INCOMPLETE" if q is None else "COMPLETE",
                 "model_coverage":"LIMITED-MODEL-COVERAGE"},
            "official_scores":"NOT-ASSESSED"}


def delta(before, after, direction):
    lo = hi = improved = worsened = unchanged = 0
    for i in ITEMS:
        a,b = (s["directions"][direction][i]["semantic"] for s in (before,after))
        al,au = (0,1) if a is None else (int(a),int(a))
        bl,bu = (0,1) if b is None else (int(b),int(b))
        lo += bl-au
        hi += bu-al
        if a is not None and b is not None:
            improved += int(b>a)
            worsened += int(b<a)
            unchanged += int(b==a)
    joint = improved+worsened+unchanged
    return {"denominator":N,"jointly_observed":joint,"improved":improved,
            "worsened":worsened,"unchanged":unchanged,"not_jointly_observed":N-joint,
            "delta_bounds":interval(Fraction(lo,N),Fraction(hi,N)),
            "point_delta":fraction(Fraction(lo,N)) if joint == N else None}


def compare(before,after):
    """Only synthetic snapshots of an unchanged comparison scope are admissible."""
    c,digest = contract()
    validate(before)
    validate(after)
    require(all(before[k]==after[k] for k in SCOPE), "scope mismatch")
    require(before["formal_counts"]==after["formal_counts"], "formal evidence mismatch")
    require(all(before[r][k]==after[r][k] for r in ("speaker","listener")
                for k in ("family","provider")), "system family/provider mismatch")
    require(before["evaluation_date"] < after["evaluation_date"], "snapshot order")
    a,b = view(before),view(after)
    x,y = (v["ecosystem_synthetic"]["x3_illustrative"] for v in (a,b))
    variance = None if x is None or y is None else (y-x)**2/4
    return {"protocol":c["protocol"],"contract_blob":BLOB,"contract_sha256":digest,
            "evidence_role":c["role"],"certification_effect":"NONE",
            "execution_status":"NOT-RUN","approved_audio_trials":0,
            "before":a,"after":b,
            "drift":{"directions":{d:delta(before,after,d) for d in DIRECTIONS},
                     "x3_delta":None if x is None or y is None else y-x,
                     "two_snapshot_population_variance":variance,
                     "uncertainty":"FINITE-MISSINGNESS-BOUNDS-NOT-CONFIDENCE-INTERVAL",
                     "interpretation":"DESCRIPTIVE-NOT-CAUSAL"},
            "p3_x3_overlap":"NOT-MEASURED","x4_cost_overlap":"NOT-MEASURED",
            "formal_empirical_aggregation":"NOT-PERFORMED","clqi":"NOT-ASSESSED"}


def fixture(formal_good=True):
    """Invented observations; not recordings, model outputs or candidate results."""
    f = dict.fromkeys(FORMAL,16 if formal_good else 8)
    def snapshot(version, day, success):
        def system(role):
            return {"family":"SYNTHETIC-"+role+"-family","provider":"SYNTHETIC-provider",
                    "model":"SYNTHETIC-"+role+"-model","version":"SYNTHETIC-"+version,
                    "settings_id":"SYNTHETIC-fixed-settings"}
        return {"language_version":"SYNTHETIC-language-v1","benchmark_id":"SYNTHETIC-benchmark",
                "gold_id":"SYNTHETIC-gold","channel":"S-AA","acoustic_condition":"SYNTHETIC-clean",
                "speaker":system("tts"),"listener":system("asr"),
                "evaluation_date":day,"formal_counts":dict(f),
                "directions":{d:{i:{"semantic":j<success,**({"literal":j<4} if d=="A->T" else {})}
                                 for j,i in enumerate(ITEMS)} for d in DIRECTIONS}}
    return (snapshot("v1","2000-01-01",4 if formal_good else 12),
            snapshot("v2","2000-01-02",8 if formal_good else 16))


if __name__=="__main__":
    print(json.dumps({"high_formal":compare(*fixture(True)),
                      "low_formal":compare(*fixture(False))},sort_keys=True,indent=2))
