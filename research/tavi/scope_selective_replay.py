"""Selective aligned-block recovery and synthetic normalized paired replay."""
from fractions import Fraction
from hashlib import sha1, sha256
from pathlib import Path
from collections import Counter, defaultdict
import json

from . import scope_hybrid_risk as hybrid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATH = HERE / "scope_selective_replay_contract.json"
BLOB = "0798d0ed34727eebedede5bd0a87ea01a92234a0"
A = tuple("ktpmnsɾfai")
STRATA = ("single", "doubleSame", "doubleDifferent")
MODES = ("strict", "phoneme", "block", "hybrid", "selective")
BLOCK = hybrid.block
PHI = BLOCK.parent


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
        require(blob((ROOT/path).read_bytes()) == pin, "parent changed: " + path)
    require(Path(hybrid.__file__).resolve() == (HERE/"scope_hybrid_risk.py").resolve(),
            "parent module")
    pc,_ = hybrid.contract()
    require((c["protocol"], c["role"], c["certification_effect"]) ==
            ("TAVI-SCOPE-SELECTIVE-REPLAY/0.1.0","PUBLIC-DEVELOPMENT-FORMAL-PHONOLOGY","NONE"),
            "identity")
    p = c["population"]
    require(tuple(p["alphabet"]) == A == hybrid.A and tuple(p["strata"]) == STRATA
            and tuple(p["modes"]) == MODES and p["meanings"] == 32 and p["phonemes"] == 8,
            "population")
    require(c["execution"] == {"status":"NOT-RUN","approved_audio_trials":0}, "execution boundary")
    for g in STRATA:
        require({k:v for k,v in c["expected"][g].items() if k!="selective"} == pc["expected"][g],
                "parent counts")
    return c, sha256(raw).hexdigest()


def valid(tokens):
    return type(tokens) in (list,tuple) and len(tokens)==8 and all(t in A for t in tokens)


def decode(tokens):
    require(valid(tokens), "phoneme input")
    tokens = tuple(tokens)
    answer = PHI.attempt(lambda:hybrid.decode(tokens))
    if answer is not None:
        return answer
    answer = BLOCK.decode(tokens)
    require(not any(m!=answer and PHI.distance(w,tokens)==2
                    for w,m in BLOCK._book().items()), "alternative distance-two origin")
    return answer


def events(word):
    for i, old in enumerate(word):
        for a in A:
            if a==old:
                continue
            z = word[:i]+(a,)+word[i+1:]
            yield "single", z
            for j in range(i+1,8):
                for b in A:
                    if b!=word[j]:
                        yield ("doubleSame" if i//2==j//2 else "doubleDifferent",
                               z[:j]+(b,)+z[j+1:])


def run():
    c,digest = contract()
    book = PHI.independent_book("scope-4")
    require(dict(BLOCK._book())==book and len(book)==32,"codebook")
    tables = hybrid.independent_tables(book)
    extra = tables["block"].keys()-tables["hybrid"].keys()
    require(len(extra)==896,"extra block words")
    # Enumerated distance-two origins rather than the candidate's distance test.
    alternatives = defaultdict(set)
    for w,m in book.items():
        for g,z in events(w):
            if g!="single" and z in extra and tables["block"][z]!=m:
                alternatives[z].add(m)
    require(len(alternatives)==64 and all(len(v)==1 for v in alternatives.values()),
            "ambiguity census")
    tables["selective"] = {**tables["hybrid"],
                           **{z:tables["block"][z] for z in extra-alternatives.keys()}}
    require(len(tables["selective"])==12640,"selective ball size")
    rows = {g:{"events":0,**{mode:[0,0,0] for mode in MODES}} for g in STRATA}
    for w,m in book.items():
        require(decode(w)==m,"clean recovery")
        for g,z in events(w):
            row = rows[g]
            row["events"] += 1
            require(PHI.attempt(lambda:decode(z))==tables["selective"].get(z),"selective mismatch")
            for mode,t in tables.items():
                got=t.get(z)
                row[mode][0 if got==m else 2 if got is None else 1]+=1
    require(rows==c["expected"] and sum(v["events"] for v in rows.values())==74880,"census")
    return {"protocol":c["protocol"],"contract_blob":BLOB,"contract_sha256":digest,
            "evidence_role":c["role"],"certification_effect":"NONE","execution_status":"NOT-RUN",
            "approved_audio_trials":0,"faults":rows,"ambiguous_extra":len(alternatives),
            "unambiguous_extra":len(extra)-len(alternatives),
            "neighborhood_sizes":{m:len(t) for m,t in tables.items()},
            "parent_outcomes":"REFERENCE-RECOUNT-NOT-DECODER-RERUN",
            "audio":"NOT-MEASURED","official_scores":"NOT-ASSESSED"}


def risk(weights,wrong_cost,reject_cost):
    c,digest=contract()
    require(type(weights) is dict and set(weights)==set(STRATA),"weights")
    p={g:hybrid.rational(weights[g]) for g in STRATA}
    require(sum(p.values())==1,"weights sum")
    w,r=hybrid.rational(wrong_cost),hybrid.rational(reject_cost)
    losses={}
    results={}
    for mode in MODES:
        probs=[sum(p[g]*Fraction(c["expected"][g][mode][i],c["expected"][g]["events"])
                   for g in STRATA) for i in range(3)]
        require(sum(probs)==1,"mass")
        losses[mode]=w*probs[1]+r*probs[2]
        results[mode]={**dict(zip(("correct","wrong","rejected"),map(hybrid.fmt,probs),strict=True)),
                       "loss":hybrid.fmt(losses[mode])}
    delta=-p["doubleSame"]*r/162+p["doubleDifferent"]*(w-r)/972
    require(losses["block"]-losses["selective"]==delta,"loss identity")
    best=min(losses.values())
    return {"protocol":c["protocol"],"contract_blob":BLOB,"contract_sha256":digest,
            "role":"HYPOTHETICAL-CONDITIONAL-LOSS-NOT-EMPIRICAL","certification_effect":"NONE",
            "weights":{g:hybrid.fmt(v) for g,v in p.items()},"wrong_cost":hybrid.fmt(w),
            "reject_cost":hybrid.fmt(r),"results":results,
            "minimizers":[m for m in MODES if losses[m]==best],
            "block_minus_selective":hybrid.fmt(delta),"compute_and_retry_cost":"NOT-MEASURED"}


def classify(origin,tokens):
    if not valid(tokens):
        return "outside"
    changed=[i for i,(a,b) in enumerate(zip(origin,tokens,strict=True)) if a!=b]
    if not changed:
        return "clean"
    if len(changed)==1:
        return "single"
    if len(changed)==2:
        return "doubleSame" if changed[0]//2==changed[1]//2 else "doubleDifferent"
    return "other"


def replay(observations):
    """Normalized synthetic token lists; not audio extraction or empirical attestation."""
    c,digest=contract()
    book=PHI.independent_book("scope-4")
    # Same independent x-then-y ordering as #125 stimulus list.
    stimuli={f"stim-{65+i:03d}":(w,m) for i,(w,m) in enumerate(book.items())}
    require(type(observations) is dict and set(observations)<=set(stimuli),"unknown stimulus")
    require(all(v is None or (type(v) is list and all(type(t) is str for t in v))
                for v in observations.values()),"normalized token list")
    funcs={"strict":lambda z:PHI.strict_decode("scope-4",z),
           "phoneme":lambda z:PHI.phoneme_decode("scope-4",z,BLOCK._book()),
           "block":BLOCK.decode,"hybrid":hybrid.decode,"selective":decode}
    groups=("clean",*STRATA,"other","outside","missing")
    outcomes=("correct","wrong","rejected","missing")
    totals={m:dict.fromkeys(outcomes,0) for m in MODES}
    strata={g:{"n":0,**{m:dict.fromkeys(outcomes,0) for m in MODES}} for g in groups}
    for sid,(origin,meaning) in stimuli.items():
        obs=observations.get(sid)
        if obs is None:
            labels=dict.fromkeys(MODES,"missing")
            group="missing"
        else:
            z=tuple(obs)
            # Apply all decoders to the same received tokens. No gold passed.
            answers={m:PHI.attempt(lambda f=f:f(z)) if valid(z) else None
                     for m,f in funcs.items()}
            group=classify(origin,z)
            labels={m:PHI.label(v,meaning) for m,v in answers.items()}
        strata[group]["n"]+=1
        for m,label in labels.items():
            strata[group][m][label]+=1
            totals[m][label]+=1
    require(sum(g["n"] for g in strata.values())==32 and
            all(sum(v.values())==32 for v in totals.values()),"replay denominator")
    for v in totals.values():
        v["correct_bounds"]=[hybrid.fmt(Fraction(v["correct"],32)),
                             hybrid.fmt(Fraction(v["correct"]+v["missing"],32))]
    return {"protocol":c["protocol"],"contract_blob":BLOB,"contract_sha256":digest,
            "role":"SYNTHETIC-NORMALIZED-REPLAY-ONLY","certification_effect":"NONE",
            "execution_status":"NOT-RUN","approved_audio_trials":0,"denominator":32,
            "strata":strata,"totals":totals,"acoustic_provenance":"NOT-ASSESSED",
            "uncertainty":"FINITE-MISSINGNESS-BOUNDS-NOT-CONFIDENCE-INTERVAL",
            "official_scores":"NOT-ASSESSED"}


if __name__=="__main__":
    print(json.dumps(run(),ensure_ascii=False,sort_keys=True,indent=2))
