"""Unadopted public synthetic counterfactual challenge, not a CVL-3 sample.

Only the first decision of the old public world-target lookup is evaluated.
Independent finite semantics and balanced worlds, label maps and positions
test a restricted target/marker-only class, not arbitrary learned strategies.
"""
from itertools import product
import random
from . import local_information_e1_evidence_gate as gate

AXES = ("predicate", "direction", "scope", "negation")
SEED = 2026120407


def truth(world, meaning):
    p, d, scope, neg = meaning
    edges = [(i, j) for i, j in product(range(2), repeat=2)
             if world[2*p+d] & (1 << (2*i+j))]
    if scope == 0:
        t = all(any((i,j) in edges for j in range(2)) for i in range(2))
    else:
        t = any(all((i,j) in edges for i in range(2)) for j in range(2))
    return t != bool(neg)


def bit_truth(world, meaning):
    p, d, s, n = meaning
    mask = world[2*p+d]
    t = bool(mask & 3) and bool(mask & 12) if not s else (
        (mask & 5) == 5 or (mask & 10) == 10)
    return t != bool(n)


def challenge():
    rng = random.Random(SEED)
    rows = []
    for axis in range(4):
        # Distinct meaning pair: exactly one changed semantic axis.
        a = tuple(rng.randrange(2) for _ in AXES)
        b = tuple(1-v if i==axis else v for i,v in enumerate(a))
        worlds = {}
        # Quantifier scope entailment prevents both opposing signatures
        # for a fixed unnegated pair. Use two equal-truth control worlds
        # plus one distinguishing world instead; balance remains exact.
        needed = 3 if axis == 2 else 2
        # Finite sample of public generated worlds; no secret sample.
        for _ in range(4096):
            w = tuple(rng.randrange(16) for _ in range(4))
            sig = (truth(w,a),truth(w,b))
            if axis == 2 or sig[0]!=sig[1]:
                worlds.setdefault(sig,w)
            if axis == 2 and (False,False) in worlds and (True,True) in worlds and any(x!=y for x,y in worlds):
                break
            if axis != 2 and len(worlds)==needed:
                break
        if axis == 2:
            gate.require(len(worlds)==3 and (False,False) in worlds and (True,True) in worlds)
        else:
            gate.require(set(worlds)=={(False,True),(True,False)})
        for sig,w in sorted(worlds.items()):
            for meaning in (a,b):
                value=truth(w,meaning)
                gate.require(value==bit_truth(w,meaning))
                # Counterbalance explicit truth-label map and presentation order.
                # Neither changes the underlying semantic question.
                for labels,position in product(("FT","TF"),range(2)):
                    rows.append({"axis":AXES[axis], "world":w, "meaning":meaning,
                                 "labels":labels, "position":position,
                                 "truth":value, "gold":labels[int(value)]})
    return rows


def evaluate():
    plan,_,_,_=gate.fixed()
    lookup=gate.public_lookup(plan)
    # Keep real public world suffixes, testing only their first answer symbol.
    keys=sorted(k for k,v in lookup.items() if set(v)<=set("TF"))
    gate.require(bool(keys))
    rows=challenge()
    by_axis={}
    for axis in AXES:
        subset=[r for r in rows if r["axis"]==axis]
        for key in keys:
            for mask in (False,True):
                for labels,position in product(("FT","TF"),range(2)):
                    group=[r for r in subset if r["labels"]==labels and r["position"]==position]
                    gate.require(len(group)==(6 if axis=="scope" else 4) and
                                 2*sum(r["gold"]=="T" for r in group)==len(group))
        # All rows are informative. Marker-conditioned branch is separately
        # tested as a hypothetical visible non-semantic bit, not a masked gold.
        old_correct=0
        for key in keys:
            for marker in (False,True):
                for r in subset:
                    fields=[f"World: {r['world']}",f"Meaning: {r['meaning']}"]
                    if r["position"]: fields.reverse()
                    prefix="\n".join(fields)+f"\nTruth labels (false,true): {r['labels']}"
                    if marker: prefix+="\n[WITHHELD] (synthetic nuisance bit only)"
                    prompt=prefix+gate.TARGET+key
                    pred=gate.answer(prompt,lookup,True)[0]
                    old_correct+=r["gold"]==pred
        n=len(subset)*len(keys)*2
        oracle=sum(r["labels"][int(bit_truth(r["world"],r["meaning"]))]==r["gold"]
                   for r in subset)*len(keys)*2
        gate.require(old_correct*2==n and oracle==n)
        by_axis[axis]={"decisions":n,"old_lookup_correct":old_correct,
                       "semantic_oracle_correct":oracle,"restricted_lookup_ceiling":n//2}
    return {"schema":"PUBLIC-SYNTHETIC-COUNTERFACTUAL-CANDIDATE/1",
            "status":"UNADOPTED", "seed":SEED, "public_world_target_keys":len(keys),
            "base_synthetic_rows":len(rows),"by_axis":by_axis,
            "independent_holdout_verified":False,"actual_model_measurements":0,
            "formal_contract_changed":False,"independent_adoption_required":True,
            "limitations":"First-decision projection only; abstract finite semantics, not nine language surfaces. Public synthetic challenge is itself learnable. Marker is a nuisance bit, not actual semantic masking."}
